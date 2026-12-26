import tracker as t, identity as i
import numpy as np,time
from concurrent.futures import ThreadPoolExecutor
im=i.cv.imread('hands.jpg')
im=i.cv.copyMakeBorder(i.cv.resize(im,(480,720)),0,0,400,400,i.cv.BORDER_CONSTANT)
with ThreadPoolExecutor(1) as pool:
 nets={d:t.prepare(d) for d in t.devices}
 order=t.devices[::-1]
 for d in order+order[1:]+order[:1]+order[2:]+order[:2]:
    t.activate(d,nets[d])
    def run():
        job=pool.submit(i.hand_points,im)
        rows=i.faces(im)
        poses=[i.body_pose(im,f) for f,_ in rows] if t.face_nets else None
        points=job.result()
        hands=i.owned(im,rows,0,points,poses=poses)
        return len(rows),len(points),len(hands)
    for _ in range(8):run()
    start=time.perf_counter()
    res=[run() for _ in range(80)]
    sec=time.perf_counter()-start
    print('RESULT',d,set(res),round(80/sec,1),'fps',round(sec*1000/80,1),'ms',flush=True)
