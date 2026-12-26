"""YuNet decoding and SFace embeddings for fixed-size NPU inference."""
import cv2 as cv
import numpy as np


def detect(im,net):
    h,w=im.shape[:2]
    scale=min(640/w,384/h)
    small=cv.resize(im,(max(1,round(w*scale)),max(1,round(h*scale))))
    frame=np.zeros((384,640,3),dtype=np.uint8)
    frame[:small.shape[0],:small.shape[1]]=small
    pred=net([cv.dnn.blobFromImage(frame)])
    rows=[]
    for stride in (8,16,32):
        cls=pred[f'cls_{stride}'].ravel()
        obj=pred[f'obj_{stride}'].ravel()
        score=np.sqrt(np.clip(cls,0,1)*np.clip(obj,0,1))
        for k in np.flatnonzero(score>=.8):
            y,x=divmod(int(k),640//stride)
            grid=np.array([x,y])
            b=pred[f'bbox_{stride}'][0,k]
            size=np.exp(b[2:])*stride
            corner=(grid+b[:2])*stride-size/2
            marks=(grid+pred[f'kps_{stride}'][0,k].reshape(5,2))*stride
            row=np.r_[corner,size,marks.ravel(),score[k]].astype(np.float32)
            row[:14]/=scale
            rows.append(row)
    if not rows:return []
    boxes=np.stack(rows)
    keep=cv.dnn.NMSBoxes(boxes[:,:4].tolist(),boxes[:,14].tolist(),.8,.3)
    return [rows[k] for k in np.asarray(keep).flatten()]


def recognize(im,aligner,nets,rows=None):
    detector,recognizer=nets
    result=[]
    for face in (detect(im,detector) if rows is None else rows):
        crop=aligner.alignCrop(im,face)
        feature=recognizer([cv.dnn.blobFromImage(crop,swapRB=True)])[0].flatten()
        result.append((face,feature/max(np.linalg.norm(feature),1e-6)))
    return result
