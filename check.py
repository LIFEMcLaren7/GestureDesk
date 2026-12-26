from tracker import *
im=cv.imread('hands.jpg')
print(detect_all(im))
tracks={}
start=time.perf_counter()
for i in range(30):
    tracks=track(im,tracks)
    assert len(tracks)==2 and all(a==0 for _,_,a in tracks.values())
print(30/(time.perf_counter()-start))
for side,(p,_,_) in tracks.items():
    assert p.shape==(21,2)
    draw(im,p,side)
print('OK')
