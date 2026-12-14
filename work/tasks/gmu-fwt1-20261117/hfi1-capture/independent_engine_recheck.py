"""Explicit offline DbgEng smoke run over invented ARM64 bytes; no attach APIs.

Run directly, not as unittest discovery. Writes a fresh evidence directory.
"""
from pathlib import Path
import ctypes as C
import hashlib
import json
import os
import struct as S
import sys
from capture import generator, capture

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent/'hfi-breakpoint-local/engine-evidence'
BASE = 0xfffff8016a000000
H, Q, W, SP, A, LOG = [0xffff800000000000+n for n in (0x10000, 0x20000, 0x30000, 0x40000, 0x50000, 0x60000)]


def fixture(path):
    module = bytearray(0x300000)
    S.pack_into('<I', module, 0x2bec5c, 0x90fff468)
    for i, typ in enumerate((0, 4, 5)):
        S.pack_into('<III', module, 0x1bbf90+i*0x20, i, typ, 0x400)
        S.pack_into('<I', module, 0x1bbf90+i*0x20+0x10, 0xb0+i*0x1000)
        S.pack_into('<Q', module, 0x1bbf90+i*0x20+0x18, A+0xb0+i*0x1000)
    h, q, w, stack, allocation, log = [bytearray(size) for size in (0x1c00, 0x5b0, 0x38, 0x1000, 0x30b8, 0x4000)]
    def put(buf, off, fmt, value): S.pack_into('<'+fmt, buf, off, value)
    for off, fmt, value in [(0x78,'I',0xdeadbeef),(0x7c,'I',1),(0x1580,'Q',Q),
                            (0x228,'Q',BASE+0x26a170),(0x230,'Q',BASE+0x26a220),
                            (0x1a40,'I',0x4000),(0x1a48,'Q',LOG),(0x1a60,'Q',1)]: put(h,off,fmt,value)
    for off, fmt, value in [(0,'I',1),(0xc0,'I',0x30b8),(0xc8,'Q',A),(0xe0,'Q',1),
                            (0x118,'Q',A+0x18),(0x120,'Q',BASE+0x1bbf90),(0x128,'I',3)]: put(q,off,fmt,value)
    put(w,0x24,'I',3)
    put(stack,8,'Q',BASE+0x2bdc9c)
    for i in range(len(allocation)): allocation[i] = i%251
    for i in range(len(log)): log[i] = (i*7)%251
    regions = [(BASE,module),(H,h),(Q,q),(W,w),(SP,stack),(A,allocation),(LOG,log)]
    expected = dict(H=bytes(h),waiter=bytes(w),**{'hfi-q118':bytes(allocation[0x18:0xa8]),
        'hfi-q120obj':bytes(q[0x120:0x220]), 'hfi-qdata':bytes(allocation[0xb0:0x30b0]), 'gmu-log':bytes(log)})
    b = bytearray(32+5*12); dirs=[]
    def add(data):
        while len(b)%8: b.append(0)
        off=len(b); b.extend(data); return off
    def stream(kind,data):
        off=add(data); dirs.append((kind,len(data),off))
    stream(7,S.pack('<HHHBBIIIIIHH',12,0,0,1,1,10,0,26100,2,0,0,0)+bytes(24))
    context=bytearray(912)
    S.pack_into('<II',context,0,0x00400007,0)
    for reg,value in ((19,W),(20,Q),(21,H),(23,0x102)):
        S.pack_into('<Q',context,8+reg*8,value)
    S.pack_into('<QQ',context,256,SP,BASE+0x2bec5c)
    ctx=add(context)
    thread=S.pack('<IIIIQ',0x1234,0,0x20,0,0)+S.pack('<QII',SP,0,0)+S.pack('<II',len(context),ctx)
    stream(3,S.pack('<I',1)+thread)
    descriptors=[]
    for address,data in regions:
        off=add(data); descriptors.append(S.pack('<QII',address,len(data),off))
    stream(5,S.pack('<I',len(regions))+b''.join(descriptors))
    name='invented-qcdxkm8250.sys'.encode('utf-16le'); nameoff=add(S.pack('<I',len(name))+name+b'\0\0')
    mod=S.pack('<QIIII',BASE,len(module),0,1730296304,nameoff)+bytes(52+8+8+16)
    stream(4,S.pack('<I',1)+mod)
    exc=S.pack('<II',0x1234,0)+S.pack('<IIQQII',0x80000003,0,0,BASE+0x2bec5c,0,0)+bytes(15*8)+S.pack('<II',len(context),ctx)
    stream(6,exc)
    S.pack_into('<IIIIIIQ',b,0,0x504d444d,0xa793,len(dirs),32,0,0,0)
    for i,d in enumerate(dirs): S.pack_into('<III',b,32+i*12,*d)
    path.write_bytes(b)
    return expected


def main():
    out=HERE/(sys.argv[1] if len(sys.argv)>1 else 'independent-recheck-20261118')
    out.mkdir(exist_ok=False)
    expected=fixture(out/'invented-arm64.dmp')
    sys.path.insert(0,str(ENGINE/'python-libs'))
    import comtypes
    import comtypes.client
    comtypes.client.gen_dir=str(ENGINE/'python-libs/comtypes/gen')
    D=comtypes.client.GetModule(str(ENGINE/'dbgeng.tlb'))
    for key in ('_NT_SYMBOL_PATH','_NT_ALT_SYMBOL_PATH','_NT_DEBUGGER_EXTENSION_PATH'): os.environ[key]=''
    os.add_dll_directory(str(ENGINE))
    dll=C.WinDLL(str(ENGINE/'dbgeng.dll'))
    create=dll.DebugCreate; create.restype=C.c_long
    create.argtypes=[C.POINTER(comtypes.GUID),C.POINTER(C.POINTER(D.IDebugClient))]
    client=C.POINTER(D.IDebugClient)()
    assert create(C.byref(D.IDebugClient._iid_),C.byref(client)) == 0
    control=client.QueryInterface(D.IDebugControl)
    chunks=[]
    class Output(comtypes.COMObject):
        _com_interfaces_=[D.IDebugOutputCallbacks]
        def Output(self, mask, text):
            chunks.append(text.decode('utf-8',errors='replace') if isinstance(text,bytes) else str(text))
            return 0
    callback=Output(); client.SetOutputCallbacks(callback)
    client.OpenDumpFile(str(out/'invented-arm64.dmp').encode())
    control.WaitForEvent(0,1000)
    os.chdir(out)
    proposal=generator.generate(BASE,123,'hfi1')
    def execution_status():
        status=C.c_ulong()
        control.GetExecutionStatus(C.byref(status))
        return status.value
    records=[]
    for step in proposal['commands']:
        before_status = execution_status()
        chunks.clear()
        try:
            control.Execute(0,(step['command']+f'; .echo __KD_ACK_{step["ordinal"]:032x}_END__').encode(),0)
            hr='0x00000000'
        except comtypes.COMError as exc:
            hr=f'0x{exc.hresult&0xffffffff:08x}'
        raw=''.join(chunks)
        (out/f"{step['ordinal']:02d}-raw.txt").write_text(raw,encoding='utf-8')
        record=dict(ordinal=step['ordinal'],name=step['name'],hresult=hr,raw=raw,command=step['command'],before_status=before_status,after_status=execution_status())
        assert record['before_status'] == record['after_status'] == 6, record
        if step['expected_blob_bytes']:
            blob=out/f"hfi1-{step['name']}.bin"
            record['exact_fixture_match']=blob.exists() and blob.read_bytes()==expected[step['name']]
            if blob.exists(): record.update(bytes=blob.stat().st_size,sha256=hashlib.sha256(blob.read_bytes()).hexdigest())
        records.append(record)
        print(step['ordinal'],step['name'],hr,repr(raw[:120]),flush=True)
    client.EndSession(0)
    result=dict(status='PASS' if all(r['hresult']=='0x00000000' and r.get('exact_fixture_match',True) and '[HFI-U]' not in r['raw'] for r in records) else 'FAIL',
                offline_only=True, engine_sha256=hashlib.sha256((ENGINE/'dbgeng.dll').read_bytes()).hexdigest(), steps=records)
    # Replay actual engine responses through the production evidence parser.
    # Only the sender envelope and continuity evidence are synthetic here.
    import shutil
    replay_kd=out/'replay-kd'; replay_kd.mkdir()
    anchor=dict(boot_id=123,session='b'*32,module_base=BASE,module_incarnation='abc123',
                owner='a'*32,break_since='2026-11-18T00:00:00Z',cursor='1:0:123')
    class Replay:
        def inspect(self):
            return dict(anchor,stop_id=anchor['break_since'],history_cursor='1:0:123',
                        hit_cursor=anchor['cursor'],raw_since_hit='',stopped=True,
                        pending=False,history_proven=True)
        def send(self,command,ordinal,expected_blob_bytes,command_file):
            assert command == proposal['commands'][ordinal-1]['command']
            if expected_blob_bytes:
                name=f'hfi1-{proposal["commands"][ordinal-1]["name"]}.bin'
                shutil.copyfile(out/name,replay_kd/name)
            req=f'{ordinal:032x}'; ack=f'__KD_ACK_{req}_END__'
            return dict(raw=records[ordinal-1]['raw'],ack=ack,request_id=req,success=True,
                        sender=dict(RequestId=req,ExitCode=0,State='acknowledged',Consumed=True,
                                    TargetState='break',BootId=123,Errors=[],Ack=ack))
    result['production_parser_replay']=capture(Replay(),anchor,replay_kd,out/'replay-archive')
    if result['production_parser_replay']['status'] != 'COMPLETE': result['status']='FAIL'
    (out/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(result['status'])

if __name__ == '__main__': main()
