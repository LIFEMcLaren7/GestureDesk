from locations import RES, DATA
import ctypes as c, json
from pathlib import Path
import numpy as np

class Blob(c.Structure):
    _fields_=[('size',c.c_uint32),('ptr',c.c_void_p)]

def crypt(data,encrypt):
    buf=c.create_string_buffer(data)
    src=Blob(len(data),c.addressof(buf))
    dst=Blob()
    api=c.windll.crypt32
    fn=api.CryptProtectData if encrypt else api.CryptUnprotectData
    if not fn(c.byref(src),None,None,None,None,1,c.byref(dst)): raise c.WinError()
    try:return c.string_at(dst.ptr,dst.size)
    finally:c.windll.kernel32.LocalFree(c.c_void_p(dst.ptr))

path=DATA/'profiles.dat'
def load():
    if not path.exists():return {}
    return {k:np.array(v,np.float32) for k,v in json.loads(crypt(path.read_bytes(),False)).items()}

def save(db):
    data=json.dumps({k:v.tolist() for k,v in db.items()}).encode()
    tmp=path.with_suffix('.tmp')
    tmp.write_bytes(crypt(data,True))
    tmp.replace(path)

def identify(v,db):
    scores=sorted([(float(v@ref),name) for name,ref in db.items()],reverse=True)
    if not scores or scores[0][0]<.48:return None
    if len(scores)>1 and scores[0][0]-scores[1][0]<.08:return None
    return scores[0][1]

def preferred(db):
    """Return only an existing enrollment. Don't guess between profiles."""
    selected=path.with_name('controller.dat')
    if not selected.exists():
        return (next(iter(db)),0) if len(db)==1 else ('',0)
    try:
        name,side=json.loads(crypt(selected.read_bytes(),False))
        if name in db and side in (0,1):
            return name,side
    except (OSError,ValueError,TypeError):
        pass
    return '',0


def remember(name,side):
    selected=path.with_name('controller.dat')
    temp=selected.with_suffix('.tmp')
    temp.write_bytes(crypt(json.dumps([name,side]).encode(),True))
    temp.replace(selected)
