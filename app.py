from locations import RES, DATA
import tkinter as tk
from tkinter import messagebox,simpledialog
from desktop import layout, make_window, GREEN, MUTED
from identity import faces,owned,profiles,cv,np,hand_points,body_pose
from continuity import Continuity
from tracker import draw
import tracker
from concurrent.futures import ThreadPoolExecutor
import sys, time, json
from pathlib import Path
from gestures import cursor_position
from pointer import Pointer, EscapeGuard, user32, ct

class App:
    def __init__(self,root):
        self.root=root
        self.pool=ThreadPoolExecutor(max_workers=2)
        self.switching=None
        root.title('GestureDesk   ·   手势控制台')
        self.pointer=Pointer()
        self.pointer.ray_mode=True
        self.settings_path=DATA/'motion_settings.json'
        self.settings_changed=False
        gain,stability,lag=self.read_motion()
        self.pointer.motion.stability=stability/100
        self.pointer.motion.lag_ms=lag
        self.memory=Continuity()
        self.guard=EscapeGuard()
        self.db=profiles.load()
        self.pending=None
        self.samples=[]
        self.streak=0
        self.prev={}
        layout(self,gain,stability,lag)
        name,side=profiles.preferred(self.db)
        if name:
            self.pick.set(name)
            self.side.current(side)
            self.reset_pointer()
            self.toggle()
        self.cap=cv.VideoCapture(int(sys.argv[1]) if len(sys.argv)>1 else 0,cv.CAP_DSHOW)
        self.cap.set(3,1280)
        self.cap.set(4,720)
        root.protocol('WM_DELETE_WINDOW',self.close)
        report=root.report_callback_exception
        def release_on_error(*args):
            try:
                self.pointer.pause()
            finally:
                report(*args)
        root.report_callback_exception=release_on_error
        self.frame()

    def change_device(self):
        target=self.device.get()
        if self.switching or target==tracker.active_device:return
        self.device.configure(state='disabled')
        self.device_status.configure(text=f'{tracker.active_device} 运行中 · 正在加载 {target}')
        self.switching=self.pool.submit(tracker.prepare,target)
        self.root.after(80,self.finish_device)

    def finish_device(self):
        if not self.switching.done():
            self.root.after(80,self.finish_device)
            return
        target=self.device.get()
        try:
            nets=self.switching.result()
            tracker.activate(target,nets)
            self.pointer.cancel_gesture()
            self.memory.reset()
            self.prev={}
            self.streak=0
            tracker.preference.write_text(target,encoding='ascii')
            self.frames=0
            self.clock=time.monotonic()
            self.feedback(f'已切换至 {target}')
        except Exception as e:
            self.pause()
            messagebox.showerror('切换失败',f'当前设备 {tracker.active_device}\n{str(e)[:240]}')
        finally:
            self.switching=None
            self.device.set(tracker.active_device)
            self.device.configure(state='normal')
            self.device_status.configure(text='推理设备')

    def pause(self,notice=''):
        self.pointer.pause()
        self.guard.armed.clear()
        self.toggle_btn.configure(text='启用鼠标   F8',fg_color=GREEN,hover_color='#94f5d7')
        self.notice=notice
        self.until=time.monotonic()+1.8

    def reset_pointer(self):
        self.memory.reset()
        self.pause()
        self.pointer.reset('Right' if self.side.current()==0 else 'Left')

    def select_side(self):
        self.reset_pointer()
        if self.pick.get():
            profiles.remember(self.pick.get(),self.side.current())

    def change_mode(self,event=None):
        self.pointer.ray_mode=self.mode.current()==0
        self.pointer.joystick=self.mode.current()==2
        self.reset_pointer()
        self.settings_changed=True
        self.feedback('已切换映射 · 按 F8 启用')

    def change_pinch(self,value):
        self.pointer.cancel_gesture()
        self.pointer.pinch.set_sensitivity(float(value))
        self.settings_changed=True
        self.pinch_label.configure(text=f'幅度 {self.pointer.pinch.stroke:.1%}')

    DEFAULT_MOTION=(1.8,65,65)

    def read_motion(self):
        try:
            cfg=json.loads(self.settings_path.read_text(encoding='utf-8'))
            if isinstance(cfg,dict) and cfg.get('mapping') in ('ray','position','speed'):
                self.pointer.ray_mode=cfg['mapping']=='ray'
                self.pointer.joystick=cfg['mapping']=='speed'
            if isinstance(cfg,dict) and .26<=float(cfg.get('pinch',.4))<=.52:
                self.pointer.pinch.set_sensitivity(float(cfg.get('pinch',.4)))
            values=tuple(float(cfg[k]) for k in ('gain','stability','lag_ms'))
            g,s,l=values
            if .75<=g<=3.5 and 0<=s<=100 and 0<=l<=240:
                return values
        except (OSError,KeyError,ValueError,TypeError):
            pass
        return self.DEFAULT_MOTION

    def restore_motion(self):
        for slider,value,callback in zip((self.gain,self.stability,self.lag,self.sensitivity),
                                          (*self.DEFAULT_MOTION,.4),
                                          (self.change_gain,self.change_stability,self.change_lag,self.change_pinch)):
            slider.set(value)
            callback(value)

    def change_stability(self,value):
        level=round(float(value))
        self.pointer.motion.stability=level/100
        self.stability_text.configure(text=f'{level}%')
        self.settings_changed=True

    def change_lag(self,value):
        lag=round(float(value))
        self.pointer.motion.lag_ms=lag
        self.lag_text.configure(text=f'{lag} ms')
        self.settings_changed=True

    def change_gain(self,value):
        self.gain_text.configure(text=f'{float(value):.2f}×')
        self.settings_changed=True
        self.pointer.cancel_gesture()
        self.pointer.sent=None
        span=self.span()
        if self.pointer.joystick or self.pointer.ray_mode:return
        self.pointer.center=np.clip(self.pointer.center,span/2,1-span/2)

    def span(self):
        return np.array([.40,.43])/self.gain.get()

    def center(self):
        if self.pointer.calibrate(self.span()):
            self.feedback('已重新校准中心')
        else:
            self.feedback('请先锁定用户并举起控制手')

    def feedback(self,text):
        self.notice=text
        self.until=time.monotonic()+.85

    def toggle(self):
        if self.pointer.active:
            self.pause()
        elif not self.pick.get() or self.pending:
            self.feedback('请先选择主控用户')
        elif self.pointer.enable():
            self.guard.stop.clear()
            self.guard.armed.set()
            self.notice=''
            self.toggle_btn.configure(text='暂停鼠标   F8',fg_color='#ffd199',hover_color='#ffe1ba')

    def mapping(self,im,raw,shoulders):
        p=self.pointer
        if self.guard.stop.is_set():
            self.pause()
            self.guard.stop.clear()
        h,w=im.shape[:2]
        size=np.array([w,h])
        screen=(user32.GetSystemMetrics(0),user32.GetSystemMetrics(1))
        span=self.span()
        now=time.monotonic()
        try:
            target=p.update(raw.get(p.side),size,screen,span,now,shoulder=shoulders.get(p.side))
            actual=cursor_position()
            if p.action:
                self.feedback({'left':'已发送左键','right':'已发送右键','cancel':'操作已取消','drop':'已松开左键'}[p.action])
        except OSError:
            actual=None
            self.pause('系统鼠标操作失败，已暂停')
            target=None
        controlling=p.active and p.hits>=3
        color=(110,235,100) if controlling else ((255,190,80) if p.active else (15,195,255))
        if p.held:color=(235,130,255)
        lo,hi=[tuple(np.rint((p.center+d*span)*size).astype(int)) for d in (-.5,.5)]
        if p.ray_mode:
            # Keep the projected screen visible even when the hand is near
            # the camera boundary. The reticle represents the desktop hit.
            box=np.array([w*.25,w*.25*screen[1]/screen[0]])
            start=np.array([w-18-box[0],18.])
            roi=im[18:18+int(box[1]),int(start[0]):w-18]
            roi[:]=roi*.32
            cv.rectangle(im,tuple(start.astype(int)),tuple((start+box).astype(int)),color,2)
            cv.drawMarker(im,tuple((start+box*.5).astype(int)),(160,160,160),cv.MARKER_CROSS,16,1)
            if target is not None:
                start_ray=tuple(np.rint(p.ray.origin[:2]*size).astype(int))
                hit=tuple(np.rint(start+box*target/(np.array(screen)-1)).astype(int))
                cv.line(im,start_ray,hit,color,1,cv.LINE_AA)
                cv.circle(im,start_ray,5,color,-1)
                cv.circle(im,hit,9,color,2,cv.LINE_AA)
                cv.circle(im,hit,2,(255,255,255),-1)
        elif p.joystick:
            origin=tuple(np.rint(p.center*size).astype(int))
            radius=round(h*span[1]/2)
            cv.circle(im,origin,radius,color,2,cv.LINE_AA)
            cv.circle(im,origin,round(radius*p.DEAD_ZONE),color,2,cv.LINE_AA)
        else:
            cv.rectangle(im,lo,hi,color,2)
        if not p.ray_mode:cv.drawMarker(im,tuple((p.center*size).astype(int)),color,cv.MARKER_CROSS,20,2)
        if target is not None and not p.ray_mode:
            loc=p.center+span*(target/(np.array(screen)-1)-.5) if p.pinch.lock is not None and not p.joystick else p.filtered
            pt=tuple(np.rint(loc*size).astype(int))
            cv.circle(im,pt,11,(30,30,30),5,cv.LINE_AA)
            cv.circle(im,pt,11,color,3,cv.LINE_AA)
            cv.circle(im,pt,3,color,-1)
        mode='系统鼠标控制中' if controlling else ('已启用 · 等待识别' if p.active else '仅预览 · 按 F8 启用系统鼠标')
        if p.held:mode='拖拽中'
        if controlling and (p.pinch.lock is not None or p.held):
            fingers=raw[p.side]
            cv.line(im,tuple(fingers[4].astype(int)),tuple(fingers[8].astype(int)),(255,90,230),5)
        hint='请将控制手移入画面' if target is None or p.hits<3 else f'主屏位置  {target[0]} × {target[1]}'
        if p.active and not controlling:
            hint='等待主控用户和控制手 · 识别后自动恢复'
        if controlling:
            hint=f'真实光标 {actual[0]}, {actual[1]}'
            if p.pinch.ratio is not None:
                hint+=f'    指尖间距 {p.pinch.ratio:.0%}'
            if p.held:hint='保持捏合移动 · 松开两指放下'
            elif p.pinch.down is not None and p.pinch.deadline is None:
                hint=f'松开点按 · 继续捏住 {max(0,p.pinch.HOLD-now+p.pinch.down):.1f} 秒拖动'
            elif p.pinch.deadline is not None:hint='再捏一次触发右键'
        if self.notice and now<self.until and p.pinch.lock is None and not p.held:hint=self.notice
        guide='回内圈停下 · 越靠外越快' if p.joystick else '操作框对应整个主屏'
        if p.ray_mode:guide='自然指向屏幕中央 · F6 校准'
        self.state_tag.configure(text='●  '+('拖拽中' if p.held else '控制中' if controlling else '等待识别' if p.active else '仅预览'),
                                 text_color=GREEN if controlling else '#ffd199' if p.active else MUTED)
        self.guide_label.configure(text=guide)
        self.info.configure(text=f'{self.side.get()}    ·    {hint}')

    def close(self):
        self.guard.closed.set()
        self.pointer.pause()
        if self.settings_changed:
            cfg=dict(pinch=self.sensitivity.get(),mapping=('ray','position','speed')[self.mode.current()],gain=self.gain.get(),stability=round(self.stability.get()),lag_ms=round(self.lag.get()))
            try:
                self.settings_path.write_text(json.dumps(cfg),encoding='utf-8')
            except OSError as error:
                print('Cannot save motion settings:',error)
        self.pool.shutdown(wait=False,cancel_futures=True)
        self.cap.release()
        self.root.quit()

    def reset(self,name=''):
        self.reset_pointer()
        self.pending=None
        self.samples=[]
        self.prev={}
        self.streak=0
        self.pick.configure(values=list(self.db))
        self.pick.set(name)
        if name:
            profiles.remember(name,self.side.current())

    def register(self):
        self.reset()
        name=(simpledialog.askstring('登记用户','请输入名字，仅本人入镜。将加密保存本机人脸特征，不保存照片。',parent=self.root) or '').strip()
        if not name:return
        if name in self.db or len(name)>24:
            messagebox.showinfo('登记','名字已存在或超过 24 字。')
            return
        self.pending=name
        self.feedback("点击清除选择可取消登记")

    def remove(self):
        name=self.pick.get()
        self.reset()
        if name and messagebox.askyesno('删除用户',f'删除 {name} 的本机登记资料？'):
            del self.db[name]
            profiles.save(self.db)
            self.reset()

    def enroll(self,rows):
        if len(rows)!=1 or min(rows[0][0][2:4])<100:
            self.samples=[]
            return '请单独入镜，靠近镜头并正视摄像头'
        v=rows[0][1]
        if self.samples and v@self.samples[0]<.55:self.samples=[]
        self.samples.append(v)
        if len(self.samples)<16:return f'正在登记 {self.pending} · 请轻微转头   {len(self.samples)}/16'
        ref=np.mean(self.samples,axis=0)
        ref/=np.linalg.norm(ref)
        for name,old in self.db.items():
            if old@ref>=.48:
                self.reset()
                messagebox.showinfo('登记',f'已有相似用户 {name}，未重复登记。')
                return '请选择主控用户'
        name=self.pending
        self.db[name]=ref
        profiles.save(self.db)
        self.reset(name)
        return '登记完成'

    def frame(self):
        ok,im=self.cap.read()
        if not ok:
            self.memory.reset()
            self.pointer.update(None,None,None,None,time.monotonic())
            self.prev={}
            self.streak=0
            self.status.configure(text='无法读取摄像头，请关闭占用摄像头的程序后重试')
            self.root.after(500,self.frame)
            return
        im=cv.flip(im,1)
        # Overlap hand inference with face processing on the same frame.
        # No result can drive the pointer before current ownership is checked.
        job=self.pool.submit(hand_points,im) if self.pick.get() and self.streak>=2 else None
        rows=faces(im)
        names=[profiles.identify(v,self.db) for f,v in rows]
        selected=self.pick.get()
        owner=names.index(selected) if selected and names.count(selected)==1 else None
        now=time.monotonic()
        follow=bool(selected) and self.memory.can_follow(now,rows,names,owner)
        if owner is None:
            self.streak=0
        elif follow:
            self.streak=3
        else:
            self.streak+=1
        verified=owner is not None and self.streak>=3
        poses=[body_pose(im,f) for f,_ in rows] if verified and job is not None and tracker.face_nets else None
        points=job.result() if job is not None else (hand_points(im) if verified or follow else [])
        shoulders={}
        bound=owned(im,rows,owner,points,shoulders,poses) if verified else {}
        face=rows[owner][0] if verified else None
        hands=self.memory.update(now,face,bound,points,follow and len(rows)<=1)
        if self.pending:msg=self.enroll(rows)
        elif not selected:msg='已暂停 · 请选择主控用户或登记新用户'
        elif self.pointer.side in self.memory.inferred:
            age=now-self.memory.verified[self.pointer.side]
            msg=f'{selected} · 沿用手部轨迹 {age:.1f} 秒 · 等待重新确认'
        elif self.streak<3:msg=f'等待确认 {selected} · 已暂停手部输出'
        else:msg=f'已锁定 {selected} · 已绑定 {len(hands)} 只手'
        for i,(f,v) in enumerate(rows):
            x,y,w,h=map(int,f[:4])
            color=(70,230,130) if i==owner and self.streak>=3 else (170,170,170)
            cv.rectangle(im,(x,y),(x+w,y+h),color,2)
            cv.putText(im,str(i+1),(x,max(22,y-6)),0,.8,color,2)
        raw=hands.copy()
        for side,p in hands.items():
            p=.75*p+.25*self.prev.get(side,p)
            hands[side]=p
            draw(im,p,side)
        self.mapping(im,raw,shoulders)
        self.prev=hands
        visible='   '.join(f'{i+1} · {n or "未登记"}' for i,n in enumerate(names[:3]))
        self.status.configure(text=msg+('    '+visible[:28] if len(names)>1 else ''))
        self.frames+=1
        if now-self.clock>.7:
            self.fps_label.configure(text=f'{self.frames/(now-self.clock):.0f} FPS')
            self.frames=0
            self.clock=now
        if self.root.state()=='iconic':
            self.root.after(1,self.frame)
            return
        scale=min(self.view.winfo_width()/im.shape[1],self.view.winfo_height()/im.shape[0])
        preview=cv.resize(im,(max(1,round(im.shape[1]*scale)),max(1,round(im.shape[0]*scale))))
        self.img=tk.PhotoImage(data=cv.imencode('.ppm',preview)[1].tobytes(),format='PPM')
        self.view.configure(image=self.img)
        self.root.after(1,self.frame)

if __name__=='__main__':
    user32.SetProcessDpiAwarenessContext(ct.c_void_p(-4))
    root=make_window()
    root.iconify()
    root.update()
    def show_minimized():
        # Initial Tk WM_STATE can be iconic but hidden on Windows.
        hwnd=user32.GetAncestor(root.winfo_id(),2)
        if hwnd and user32.IsIconic(hwnd) and not user32.IsWindowVisible(hwnd):
            user32.ShowWindow(hwnd,7)
    root.after(300,show_minimized)
    app=App(root)
    try:
        root.mainloop()
    finally:
        app.pointer.pause()
        root.destroy()

