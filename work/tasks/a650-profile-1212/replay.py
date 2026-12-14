"""Apply and undo the plan on disposable copies using the WDK offline hive library only."""
import ctypes as c
from contextlib import contextmanager
from tempfile import TemporaryDirectory
from profile import (HERE, SOURCE, PINS, DEVICE, require, checked, profile, run, delta, Registry)
import json

DLL = r"C:\Program Files (x86)\Windows Kits\10\Redist\10.0.26100.0\offreg\x64\offreg.dll"
lib=c.WinDLL(DLL)
H=c.c_void_p
D=c.c_uint32
W=c.c_wchar_p
PH=c.POINTER(H)

def api(name,*args):
    fn=getattr(lib,"OR"+name)
    fn.argtypes=args
    fn.restype=D
    def call(*values):
        rc=fn(*values)
        if rc:
            raise OSError(rc,name+" "+c.FormatError(rc))
    return call

open_hive=api("OpenHive",W,PH)
close_hive=api("CloseHive",H)
save=api("SaveHive",H,W,D,D)
open_key=api("OpenKey",H,W,PH)
close_key=api("CloseKey",H)
create_key=api("CreateKey",H,W,W,D,H,PH,c.POINTER(D))
delete_key=api("DeleteKey",H,W)
set_value=api("SetValue",H,W,D,H,D)

@contextmanager
def key(h,path,new=False):
    k=H()
    if new:
        disposition=D()
        create_key(h,path,None,0,None,c.byref(k),c.byref(disposition))
    else:
        open_key(h,path,c.byref(k))
    try:
        if new:
            require(disposition.value==1,"key already existed")
        yield k
    finally:
        close_key(k)

def neighbors(p):
    reg=Registry.Registry(str(p))
    def walk(k):
        return ({v.name():(v.value_type(),v.raw_data()) for v in k.values()},
                {s.name():walk(s) for s in k.subkeys()})
    vals,keys=walk(reg.open(DEVICE))
    del keys["PGCM"],keys["SubsystemLoad"]
    return vals,keys

def transform(src,dst,ops,before,after):
    require(ops==delta(before,after) and profile(src)==before,"plan or source drift")
    require(not dst.exists() and src.parent==dst.parent and src.parent.parent==HERE,"temp path")
    h=H()
    open_hive(str(src),c.byref(h))
    try:
        with key(h,DEVICE) as device:
            for op in ops:
                old,new=op["from"],op["to"]
                path=op["path"]
                if new is None:
                    delete_key(device,path)
                    continue
                require(old is None or old.keys()==new.keys(),"unexpected schema")
                with key(device,path,old is None) as k:
                    for field,value in new.items():
                        if old is None or old[field]!=value:
                            set_value(k,field,4,c.byref(D(value)),4)
        save(h,str(dst),10,0)
    finally:
        close_hive(h)
    require(profile(dst)==after and neighbors(src)==neighbors(dst),"readback failed")

def test():
    before,after=run()
    plan=json.loads((HERE/"pil-plan.json").read_text(encoding="utf8"))
    with TemporaryDirectory(dir=HERE,prefix="offline-") as folder:
        original,trial,restored=[HERE/folder/name for name in ("original.hiv","trial.hiv","undo.hiv")]
        original.write_bytes(checked(SOURCE,PINS[SOURCE]))
        transform(original,trial,plan["forward"],before,after)
        transform(trial,restored,plan["undo"],after,before)
        require(profile(restored)==profile(original),"rollback mismatch")
        for bad in [plan["forward"][:-1],plan["undo"]]:
            try:
                transform(original,trial.with_name("rejected.hiv"),bad,before,after)
            except ValueError as exc:
                require(str(exc)=="plan or source drift","wrong rejection")
            else:
                raise ValueError("bad journal accepted")
        require(not trial.with_name("rejected.hiv").exists(),"unexpected save")
    checked(SOURCE,PINS[SOURCE])
    print("PASS WDK Offreg forward + inverse, DWORD data, keys and adjacent settings. Original intact.")
    print("PASS incomplete and reversed plans rejected before opening the writable copy.")

if __name__=="__main__":
    test()
