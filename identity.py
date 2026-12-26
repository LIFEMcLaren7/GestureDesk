from locations import RES, DATA
from tracker import cv,np,core,tensor,detect_all,landmarks
import profiles

fd=cv.FaceDetectorYN.create(str(RES/'yunet.onnx'),'',(640,360),.8)
fr=cv.FaceRecognizerSF.create(str(RES/'sface.onnx'),'')
import tracker,face_npu
def faces(im):
    h,w=im.shape[:2]
    if tracker.face_nets and h*640<=384*w:
        return face_npu.recognize(im,fr,tracker.face_nets)
    r=640/w
    small=cv.resize(im,(640,round(h*r)))
    fd.setInputSize((640,small.shape[0]))
    rows=fd.detect(small)[1]
    if tracker.face_nets:
        if rows is None:return []
        rows[:,:14]/=r
        return face_npu.recognize(im,fr,tracker.face_nets,rows)
    out=[]
    if rows is not None:
        for f in rows:
            f[:14]/=r
            v=fr.feature(fr.alignCrop(im,f)).flatten()
            out.append((f,v/max(np.linalg.norm(v),1e-6)))
    return out

def body_pose(im,f):
    x,y,w,h=f[:4]
    size=max(w,h)
    origin=np.array([x+w/2-2.25*size,y-1.5*size])
    scale=192/(4.5*size)
    mat=np.float32([[1,0,-origin[0]],[0,1,-origin[1]]])*scale
    crop=cv.warpAffine(im,mat,(192,256))
    a,b=tracker.body([tensor(crop)[:,::-1].copy()]).values()
    conf=np.minimum(a.max(-1),b.max(-1))[0]
    p=np.stack([a.argmax(-1),b.argmax(-1)],-1)[0]/(2*scale)+origin
    return p,conf,size

def wrists(im,f,shoulders=None,points=(),pose=None):
    p,conf,size=pose if pose is not None else body_pose(im,f)
    if conf[0]<.35 or np.linalg.norm(p[0]-f[8:10])>.4*size:return {}
    out={}
    for j,side in [(9,'Right'),(10,'Left')]:
        if min(conf[j-2],conf[j-4])<.35:continue
        # Borderline wrists require tight agreement with the independent hand model.
        if conf[j]<.30:continue
        if conf[j]<.35 and not any(np.linalg.norm(hand[0]-p[j])<.14*size for hand in points):continue
        if np.linalg.norm(p[j-4]-p[0])>2*size:continue
        if max(np.linalg.norm(p[j]-p[j-2]),np.linalg.norm(p[j-2]-p[j-4]))>2.6*size:continue
        out[side]=(p[j],size)
        if shoulders is not None:shoulders[side]=p[j-4].copy()
    return out

def bind(points,people,owner):
    if owner is None:return {}
    if any(not arms for arms in people):return {}
    pairs={}
    for p in points:
        dist=sorted((np.linalg.norm(p[0]-w)/s,i,side) for i,arms in enumerate(people) for side,(w,s) in arms.items())
        if not dist or dist[0][0]>.55 or dist[0][1]!=owner:continue
        if len(dist)>1 and dist[1][0]-dist[0][0]<.22:continue
        pairs.setdefault(dist[0][2],[]).append(p)
    return {side:ps[0] for side,ps in pairs.items() if len(ps)==1}

def hand_points(im):
    points=[landmarks(im,b) for b in detect_all(im,6)]
    return [p for p in points if p is not None]

def owned(im,rows,owner,points=None,shoulders=None,poses=None):
    if owner is None:return {}
    if points is None:points=hand_points(im)
    arms=[wrists(im,f,shoulders if j==owner else None,points,poses[j] if poses is not None else None) for j,(f,v) in enumerate(rows)]
    return bind(points,arms,owner)
