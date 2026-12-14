"""Local only: one new COM engine, no attach/connect/process target functions.
Optional input is a synthetic file generated here; no pre-existing dump opened.
"""
from pathlib import Path
import sys, os, ctypes as C, json, hashlib
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base/'python-libs'))
import comtypes, comtypes.client
comtypes.client.gen_dir=str(base/'python-libs/comtypes/gen')
D=comtypes.client.GetModule(str(base/'dbgeng.tlb'))
engine=base/'dbgeng.dll'
os.environ['_NT_SYMBOL_PATH']=''
os.environ['_NT_ALT_SYMBOL_PATH']=''
os.environ['_NT_DEBUGGER_EXTENSION_PATH']=''
os.add_dll_directory(str(engine.parent))
dll=C.WinDLL(str(engine))
create=dll.DebugCreate
create.restype=C.c_long
create.argtypes=[C.POINTER(comtypes.GUID),C.POINTER(C.POINTER(D.IDebugClient))]
client=C.POINTER(D.IDebugClient)()
hr=create(C.byref(D.IDebugClient._iid_),C.byref(client))
print('DebugCreate',hex(hr&0xffffffff),flush=True)
control=client.QueryInterface(D.IDebugControl)
records=[]
def call(name, fn, *a):
    try:
        r=fn(*a); records.append({'operation':name,'hresult':'0x00000000','return':r}); print(name,repr(r),flush=True); return r
    except comtypes.COMError as e:
        records.append({'operation':name,'hresult':f'0x{e.hresult&0xffffffff:08x}'}); print(name,hex(e.hresult&0xffffffff),flush=True); return None
if len(sys.argv)>1:
    call('OpenDumpFile',client.OpenDumpFile,str(base/'synthetic-arm64.dmp').encode())
    call('WaitForEvent',control.WaitForEvent,0,1000)
t=C.c_ulong()
call('GetActualProcessorType',control.GetActualProcessorType,C.byref(t)); print('actual',hex(t.value),flush=True); records[-1]['value']=hex(t.value)
call('GetEffectiveProcessorType',control.GetEffectiveProcessorType,C.byref(t)); print('effective',hex(t.value),flush=True); records[-1]['value']=hex(t.value)
call('SetEffectiveProcessorType ARM64',control.SetEffectiveProcessorType,0xaa64)
bp=C.POINTER(D.IDebugBreakpoint)()
call('AddBreakpoint DATA',control.AddBreakpoint,1,0xffffffff,C.byref(bp))
if bp:
    typ,proc=C.c_ulong(),C.c_ulong()
    call('GetType',bp.GetType,C.byref(typ),C.byref(proc)); print('breakpoint_type_processor',typ.value,hex(proc.value),flush=True); records[-1].update(type=typ.value,processor=hex(proc.value))
    vtable=C.cast(bp,C.POINTER(C.POINTER(C.c_void_p))).contents
    print('breakpoint_vtable_rva',hex(C.cast(vtable,C.c_void_p).value-dll._handle),flush=True)
    print('breakpoint_validate_virtual_rva',hex(vtable[0x100//8]-dll._handle),flush=True)
    for i,spec in enumerate(D.IDebugBreakpoint._methods_,3):
        if spec.name in ['GetDataParameters','SetDataParameters','SetOffset']:
            print('method_rva',spec.name,hex(vtable[i]-dll._handle),flush=True)
    call('SetOffset',bp.SetOffset,0x100000)
    for access in [4,2,3]:
        for size in [0,1,2,4,8,16]:
            call(f'SetDataParameters size={size} access={access}',bp.SetDataParameters,size,access)
            s,a=C.c_ulong(),C.c_ulong()
            call('GetDataParameters',bp.GetDataParameters,C.byref(s),C.byref(a)); print('parameters',s.value,a.value,flush=True); records[-1].update(size=s.value,access=a.value)
    call('RemoveBreakpoint',control.RemoveBreakpoint,bp)
    # DbgEng owns IDebugBreakpoint lifetimes; RemoveBreakpoint invalidates it.
    # Clear the ctypes smart pointer so comtypes cannot Release invalid storage.
    C.cast(C.byref(bp),C.POINTER(C.c_void_p))[0]=None
    for size in [1,4,8]:
        fresh=C.POINTER(D.IDebugBreakpoint)()
        call(f'fresh size{size} AddBreakpoint DATA',control.AddBreakpoint,1,0xffffffff,C.byref(fresh))
        call(f'fresh size{size} SetOffset',fresh.SetOffset,0x100000)
        call(f'fresh size{size} SetDataParameters',fresh.SetDataParameters,size,4)
        s,a=C.c_ulong(),C.c_ulong()
        call(f'fresh size{size} GetDataParameters',fresh.GetDataParameters,C.byref(s),C.byref(a)); print('fresh_parameters',s.value,a.value,flush=True); records[-1].update(size=s.value,access=a.value)
        call(f'fresh size{size} RemoveBreakpoint',control.RemoveBreakpoint,fresh)
        C.cast(C.byref(fresh),C.POINTER(C.c_void_p))[0]=None
if len(sys.argv)>1:
    for cmd in [b'ba17 e 1 /1 100000',b'bl',b'bc17',b'ba17 e 4 /1 100000',b'bl',b'bc17',b'ba17 e 8 /1 100000',b'bc17']:
        call('Execute '+cmd.decode(),control.Execute,4,cmd,0)
        n=C.c_ulong(); call('GetNumberBreakpoints',control.GetNumberBreakpoints,C.byref(n)); print('breakpoint_count',n.value,flush=True)
call('EndSession PASSIVE',client.EndSession,0)
print('dll_sha256',hashlib.sha256(engine.read_bytes()).hexdigest(),flush=True)
(base/('probe-synthetic.json' if len(sys.argv)>1 else 'probe-no-dump.json')).write_text(json.dumps(records,indent=2))
