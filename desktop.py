"""GestureDesk desktop controls. Dimensions are logical pixels."""
import time
import tracker
import tkinter as tk
import customtkinter as ui
from PIL import Image
from locations import RES

BG='#0c1016'
PANEL='#151b24'
BOX='#202936'
LINE='#2b3543'
LIGHT='#eff4fa'
MUTED='#9baabd'
GREEN='#62e5bd'
TEAL='#20564e'
FONT='Microsoft YaHei UI'
ui.set_appearance_mode('dark')


def text(parent,caption,size=14,color=LIGHT,bold=False,**kw):
    return ui.CTkLabel(parent,text=caption,text_color=color,height=size+7,
                       font=(FONT,size,'bold' if bold else 'normal'),**kw)


def button(parent,caption,cmd,accent=False,**kw):
    return ui.CTkButton(parent,text=caption,command=cmd,font=(FONT,14,'bold'),
        corner_radius=9,fg_color=GREEN if accent else BOX,
        text_color='#07291e' if accent else LIGHT,hover_color='#94f5d7' if accent else '#2f3e50',**kw)


def row(parent,top=0,bottom=0,pad=0):
    r=ui.CTkFrame(parent,fg_color='transparent')
    r.pack(fill='x',pady=(top,bottom),padx=pad)
    return r


class Segments(ui.CTkSegmentedButton):
    def __init__(self,area,labels,index,cmd):
        self.labels=labels
        super().__init__(area,values=labels,command=lambda _:cmd(),height=34,corner_radius=8,
            font=(FONT,13),fg_color=BOX,unselected_color=BOX,unselected_hover_color=LINE,
            selected_color=TEAL,selected_hover_color='#29675d',dynamic_resizing=False)
        self.current(index)

    def current(self,index=None):
        if index is not None:self.set(self.labels[index])
        return self.labels.index(self.get())


def slider(parent,title,caption,minimum,maximum,value,command):
    line=row(parent,9,1,20)
    text(line,title,14).pack(side='left')
    number=text(line,caption,13,GREEN,True)
    number.pack(side='right')
    scale=ui.CTkSlider(parent,from_=minimum,to=maximum,height=16,button_length=0,
        border_width=5,fg_color='#334153',progress_color=GREEN,button_color='#d8fff2',
        button_hover_color=GREEN,command=command)
    scale.set(value)
    scale.pack(fill='x',padx=18,pady=(1,3))
    return scale,number


def make_window():
    root=ui.CTk(fg_color=BG)
    scale=root.winfo_fpixels('1i')/96
    factor=min(1,root.winfo_screenwidth()/(1170*scale),root.winfo_screenheight()/(860*scale))
    if factor<1:
        ui.set_widget_scaling(factor)
        ui.set_window_scaling(factor)
    x=max(0,round((root.winfo_screenwidth()-1130*scale*factor)/2))
    y=max(0,round((root.winfo_screenheight()-750*scale*factor)*.45))
    root.geometry(f'1130x750+{x}+{y}')
    root.minsize(1070,708)
    root.after(260,lambda:root.iconbitmap(str(RES/'gesture.ico')))
    return root


def layout(a,gain,stability,lag):
    root=a.root
    top=row(root,17,17,24)
    a.logo=ui.CTkImage(Image.open(RES/'mark.png'),size=(40,40))
    ui.CTkLabel(top,text='',image=a.logo).pack(side='left')
    ui.CTkLabel(top,text='GestureDesk',font=('Segoe UI',24,'bold'),text_color=LIGHT).pack(side='left',padx=(10,14))
    text(top,'手势控制台',14,MUTED).pack(side='left')
    a.device=Segments(top,tracker.devices,tracker.devices.index(tracker.active_device),a.change_device)
    a.device.configure(width=285)
    a.device.pack(side='right')
    a.device_status=text(top,'推理设备',13,MUTED)
    a.device_status.pack(side='right',padx=(8,12))
    a.fps_label=text(top,'— FPS',13,MUTED,True)
    a.fps_label.pack(side='right',padx=16)
    a.clock=time.monotonic()
    a.frames=0

    main=ui.CTkFrame(root,fg_color='transparent')
    main.pack(fill='both',expand=True,padx=24,pady=(0,22))
    main.grid_columnconfigure(0,weight=1)
    main.grid_rowconfigure(0,weight=1)
    left=ui.CTkFrame(main,fg_color=PANEL,corner_radius=17)
    left.grid(row=0,column=0,sticky='nsew',padx=(0,16))
    left.grid_columnconfigure(0,weight=1)
    left.grid_rowconfigure(1,weight=1)
    statusbar=ui.CTkFrame(left,fg_color='transparent')
    statusbar.grid(row=0,column=0,sticky='ew',padx=18,pady=(14,12))
    text(statusbar,'实时预览',17,LIGHT,True).pack(side='left')
    a.state_tag=text(statusbar,'●  待机',13,GREEN,True)
    a.state_tag.pack(side='right')
    viewport=ui.CTkFrame(left,fg_color='#080c11',corner_radius=0)
    viewport.grid(row=1,column=0,sticky='nsew',padx=14)
    a.view=tk.Label(viewport,bg='#080c11',bd=0,highlightthickness=0)
    a.view.place(relwidth=1,relheight=1)
    under=ui.CTkFrame(left,fg_color='transparent')
    under.grid(row=2,column=0,sticky='ew',padx=20,pady=(13,16))
    a.status=text(under,'正在连接摄像头…',14,LIGHT,True,anchor='w')
    a.status.pack(fill='x')
    a.info=text(under,'',13,MUTED,anchor='w')
    a.info.pack(fill='x',pady=(3,10))
    actions=row(under)
    a.toggle_btn=button(actions,'启用鼠标   F8',a.toggle,True,height=42,width=166)
    a.toggle_btn.pack(side='left')
    button(actions,'校准中心   F6',a.center,height=42,width=144).pack(side='left',padx=10)
    text(actions,'Esc  暂停',13,MUTED).pack(side='right')
    guide=ui.CTkFrame(left,fg_color='#10151d',corner_radius=10)
    guide.grid(row=3,column=0,sticky='ew',padx=16,pady=(0,16))
    for n,(glyph,action,label) in enumerate([('●','捏合一次','左键'),('● ●','连续捏两次','右键'),('● ━','捏住 0.4 秒','拖拽')]):
        guide.grid_columnconfigure(n,weight=1,uniform='gesture')
        cell=ui.CTkFrame(guide,fg_color='transparent')
        cell.grid(row=0,column=n,pady=10)
        text(cell,glyph,11,GREEN).pack(side='left',padx=(0,9))
        text(cell,action,12,MUTED).pack(side='left')
        text(cell,label,13,LIGHT,True).pack(side='left',padx=(8,0))

    right=ui.CTkFrame(main,fg_color=PANEL,width=345,corner_radius=17)
    right.grid(row=0,column=1,sticky='ns')
    right.pack_propagate(False)
    head=row(right,16,9,20)
    text(head,'主控用户',16,LIGHT,True).pack(side='left')
    button(head,'清除选择',a.reset,width=72,height=28).pack(side='right')
    account=row(right,0,12,20)
    a.pick=ui.CTkComboBox(account,values=list(a.db),state='readonly',
        command=lambda name:a.reset(name),font=(FONT,14),dropdown_font=(FONT,14),
        border_width=0,corner_radius=8,fg_color=BOX,button_color=BOX,
        button_hover_color=LINE,dropdown_fg_color=BOX,height=36,width=165)
    a.pick.set('')
    a.pick._entry.bind('<Button-1>',lambda event:a.pick._open_dropdown_menu())
    a.pick.pack(side='left',fill='x',expand=True)
    button(account,'登记',a.register,width=57,height=36).pack(side='left',padx=(8,6))
    button(account,'删除',a.remove,width=55,height=36).pack(side='left')
    sidebar=row(right,1,12,20)
    text(sidebar,'控制手',14,MUTED).pack(side='left')
    a.side=Segments(sidebar,['右手','左手'],0,a.select_side)
    a.side.pack(side='right')
    text(right,'映射方式',14,MUTED).pack(padx=20,anchor='w')
    a.mode=Segments(right,['射线指向','绝对位置','手柄速度'],0 if a.pointer.ray_mode else 1+int(a.pointer.joystick),a.change_mode)
    a.mode.pack(fill='x',padx=20,pady=(6,15))
    ui.CTkFrame(right,fg_color=LINE,height=1).pack(fill='x',padx=20)
    adjust=row(right,12,0,20)
    text(adjust,'控制手感',16,LIGHT,True).pack(side='left')
    button(adjust,'恢复默认',a.restore_motion,width=72,height=28).pack(side='right')
    a.gain,a.gain_text=slider(right,'移动灵敏度',f'{gain:.2f}×',.75,3.5,gain,a.change_gain)
    a.stability,a.stability_text=slider(right,'防抖力度',f'{stability:.0f}%',0,100,stability,a.change_stability)
    a.lag,a.lag_text=slider(right,'跟随延迟',f'{lag:.0f} ms',0,240,lag,a.change_lag)
    a.sensitivity,a.pinch_label=slider(right,'捏合灵敏度',f'幅度 {a.pointer.pinch.stroke:.1%}',.26,.52,a.pointer.pinch.close,a.change_pinch)
    text(right,'向右调节可减小点按幅度',12,MUTED).pack(anchor='w',padx=20,pady=5)
    a.guide_label=text(right,'',13,GREEN,True,anchor='w')
    a.guide_label.pack(side='bottom',fill='x',padx=20,pady=(6,18))
    root.bind('<F6>',lambda e:a.center())
    root.bind('<F8>',lambda e:a.toggle())
    root.bind('<Escape>',lambda e:a.pause())
    a.notice=''
    a.until=0
