from locations import RES, DATA
import cv2 as cv
import numpy as np
import openvino as ov
import time, sys, itertools

def tensor(im):
    x=(im.astype(np.float32)-np.float32([103.53,116.28,123.675]))/np.float32([57.375,57.12,58.395])
    return np.ascontiguousarray(x.transpose(2,0,1)[None])

core=ov.Core()
core.set_property({'CACHE_DIR':str(DATA/'cache')})
def compile_net(name,s,device):
    m=core.read_model(str(RES/(name+'.onnx')))
    m.reshape([1,3,s,{'body':192,'yunet':640}.get(name,s)])
    if name=='det':
        for op in m.get_ordered_ops():
            if op.get_type_name()=='NonMaxSuppression':
                m=ov.Model([op.input_value(0),op.input_value(1)],m.get_parameters())
                break
    net=core.compile_model(m,device,{'PERFORMANCE_HINT':'LATENCY'})
    print(name,net.get_property('EXECUTION_DEVICES'),net.outputs,flush=True)
    return net

preference=DATA/'device.txt'
devices=[d for d in ('GPU','NPU') if any(x.split('.')[0]==d for x in core.available_devices)]

HYBRID='GPU+NPU'
if len(devices)==2:
    devices.insert(0,HYBRID)

def prepare(device):
    if device==HYBRID:
        plan=[('pose',256,'GPU'),('det',320,'GPU'),('body',256,'NPU'),
              ('yunet',384,'NPU'),('sface',112,'NPU')]
    else:
        plan=[('pose',256,device),('det',320,device),('body',256,device)]
    nets=tuple(compile_net(*entry) for entry in plan)
    for net in nets:
        net([np.zeros(list(net.input().shape),np.float32)])
    return nets

def activate(device,nets):
    global active_device,pose,det,body,face_nets
    pose,det,body=nets[:3]
    face_nets=nets[3:]
    active_device=device

preferred=preference.read_text().strip() if preference.exists() else HYBRID
if not devices:
    raise RuntimeError('OpenVINO needs an Intel GPU or NPU')
for candidate in sorted(devices,key=lambda d:d!=preferred):
    try:
        activate(candidate,prepare(candidate))
        break
    except Exception as e:
        failure=e
else:
    raise failure


def detect_all(im,limit=2):
    h,w=im.shape[:2]
    scale=320/max(h,w)
    pad=np.full((320,320,3),114,np.uint8)
    small=cv.resize(im,(round(w*scale),round(h*scale)))
    pad[:small.shape[0],:small.shape[1]]=small
    boxes,scores=det([tensor(pad)]).values()
    scores=scores.ravel()
    boxes=boxes.reshape(-1,4)/scale
    rects=boxes.copy()
    rects[:,2:]-=rects[:,:2]
    keep=cv.dnn.NMSBoxes(rects.tolist(),scores.tolist(),.32,.4)
    return [boxes[i] for i in np.asarray(keep).flatten()[:limit]]

def landmarks(im,box):
    center=(box[:2]+box[2:])/2
    side=max(box[2:]-box[:2])*1.25
    if side<12:return None
    origin=center-side/2
    mat=np.float32([[1,0,-origin[0]],[0,1,-origin[1]]])*(256/side)
    crop=cv.warpAffine(im,mat,(256,256))
    x,y=pose([tensor(crop)[:,::-1].copy()]).values()
    conf=np.minimum(x.max(-1),y.max(-1)).mean()
    if conf<.35:return None
    return np.stack([x.argmax(-1),y.argmax(-1)],-1)[0]*side/512+origin

def palm(p):
    return p[[0,5,9,13,17]].mean(0)

def track(im,old):
    points=[]
    for box in detect_all(im):
        p=landmarks(im,box)
        if p is None:continue
        if any(np.linalg.norm(palm(p)-palm(q))<.3*np.linalg.norm(p[0]-p[9]) for q in points):continue
        points.append(p)
    # Match both palms jointly against predicted positions in the mirrored frame.
    def cost(pair):
        total=0
        for side,p in zip(pair,points):
            if side in old:
                q,v,age=old[side]
                total+=np.linalg.norm(palm(p)-palm(q)-v*min(age+1,3))
            else:
                x=palm(p)[0]/im.shape[1]
                total+=im.shape[1]*(.22+.28*(x if side=='Left' else 1-x))
        return total
    labels=min(itertools.permutations(('Left','Right'),len(points)),key=cost)
    result={k:(q,v,a+1) for k,(q,v,a) in old.items() if a<6}
    for side,p in zip(labels,points):
        v=np.zeros(2)
        if side in old:
            q,velocity,age=old[side]
            if age==0:
                v=.65*(palm(p)-palm(q))+.35*velocity
                p=.75*p+.25*q
        result[side]=(p,v,0)
    return result

def draw(im,p,side):
    color=(60,235,130) if side=='Left' else (255,175,65)
    pos=(max(0,int(p[:,0].min())),max(55,int(p[:,1].min())-8))
    cv.putText(im,side,pos,0,.75,color,2)
    q=np.rint(p).astype(int)
    for start in [1,5,9,13,17]:
        cv.polylines(im,[q[[0,*range(start,start+4)]].astype(np.int32)],False,color,2)
    for i,v in enumerate(q):cv.circle(im,tuple(v),7 if i==8 else 3,(0,165,255),-1)

def main():
    cap=cv.VideoCapture(int(sys.argv[1]) if len(sys.argv)>1 else 0,cv.CAP_DSHOW)
    cap.set(3,1280)
    cap.set(4,720)
    tracks={}
    t=time.perf_counter()
    fps=0
    try:
        for i in range(10**9):
            ok,im=cap.read()
            if not ok:raise RuntimeError('Camera unavailable. Try run.cmd 1')
            im=cv.flip(im,1)
            tracks=track(im,tracks)
            count=0
            for side,(p,_,age) in tracks.items():
                if age==0:
                    draw(im,p,side)
                    count+=1
            now=time.perf_counter()
            fps=.9*fps+.1/max(now-t,.0001)
            t=now
            cv.putText(im,f'{active_device}   {fps:.1f} FPS   '+f'Hands: {count}/2'+'   ESC to exit',(15,35),0,.75,(0,235,255),2)
            cv.imshow('GestureDesk',im)
            if cv.waitKey(1) in (27,113) or cv.getWindowProperty('GestureDesk',cv.WND_PROP_VISIBLE)<1:break
    finally:
        cap.release()
        cv.destroyAllWindows()

if __name__=='__main__':main()
