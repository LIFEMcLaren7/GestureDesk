import app,identity as i, tkinter as tk
from pathlib import Path
import tempfile
im=i.cv.imread('hands.jpg')
class Mock:
    def set(self,*args):pass
    def read(self):return True,i.cv.flip(im,1)
    def release(self):pass
with tempfile.TemporaryDirectory(dir='.') as tmp:
    i.profiles.path=Path(tmp)/'profiles.dat'
    app.cv.VideoCapture=lambda *a:Mock()
    root=app.make_window()
    root.withdraw()
    a=app.App(root)
    moves=[]
    a.pointer.button=lambda *args:False
    a.pointer.send_click=lambda *args:False
    a.pointer.move=lambda x,y:moves.append((x,y))
    a.settings_path=Path(tmp)/'settings.json'
    a.mode.current(0)
    a.change_mode()
    assert a.pointer.ray_mode
    a.pending='Test'
    for _ in range(20):a.frame()
    print(a.status.cget('text'))
    assert len(a.prev)==2 and 'Test' in i.profiles.load()
    for _ in range(4):a.frame()
    assert not moves and a.pointer.hits>=3
    a.center()
    a.toggle()
    a.frame()
    assert len(moves)==1
    print('center',moves)
    a.guard.stop.set()
    a.frame()
    assert not a.pointer.active
    a.side.current(1)
    a.reset_pointer()
    a.toggle()
    assert a.pointer.active
    for _ in range(4):a.frame()
    assert a.pointer.active and len(moves)==2
    original=im.copy()
    # Occlude the middle of the face in the public fixture, retaining the hand.
    im[460:606,226:385]=0
    assert not i.faces(im)
    a.pointer.sent=None
    for _ in range(8):
        a.frame()
        assert 'Left' in a.memory.inferred and a.pointer.hits>=3
    assert len(moves)>2
    im=original
    a.frame()
    assert a.pointer.hits>=3 and not a.memory.inferred
    before_loss=len(moves)
    im=i.np.hstack([im,im])
    a.frame()
    print(a.status.cget('text'))
    assert not a.prev
    assert len(moves)==before_loss
    im[:]=0
    a.frame()
    assert not a.prev
    assert a.pointer.active and len(moves)==before_loss
    im=original
    for _ in range(6):a.frame()
    assert a.pointer.active and len(moves)>before_loss
    a.change_pinch('0.47')
    assert a.pointer.pinch.close==.47
    a.pause()
    previous=len(moves)
    for _ in range(6):a.frame()
    assert len(moves)==previous
    a.mode.current(2)
    a.change_mode()
    assert a.pointer.joystick and not a.pointer.ray_mode
    a.mode.current(0)
    a.change_mode()
    a.close()
    root.destroy()
    a.pointer.ray_mode=False
    a.read_motion()
    assert a.pointer.ray_mode
p=i.np.zeros((21,2))
q=p+200
arms=[{'Left':(p[0],100)},{'Right':(q[0],100)}]
assert list(i.bind([p,q],arms,0))==['Left']
assert not i.bind([p],arms,None)
assert not i.bind([p],arms*2,0)
print('ok')
