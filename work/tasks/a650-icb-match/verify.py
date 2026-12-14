"""Offline correlation of two ETLs and p2j's ICB readiness branch."""
import sys, struct, subprocess, hashlib
from pathlib import Path
from collections import Counter
import pefile
tasks=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(tasks/'a650-pep-id'))
from inspect_pep import load,cs
old=tasks/'gpu-wddm-from-scratch-20261206/render-only-arm64/qcdx-kd-rev011e'
def check(ok,label):
    if not ok: raise ValueError(label)
def pinned(file,expected):
    data=file.read_bytes()
    check(hashlib.sha256(data).hexdigest()==expected.lower(),file)
    return data
def u32(d,i):return struct.unpack_from('<I',d,i)[0]
tag=struct.pack('<III',0,0xe1a1000f,0)
def replay(file,digest,marked):
    pinned(file,digest)
    lines=subprocess.check_output([sys.executable,'-B',str(tasks/'a650-etw1212/raw.py'),str(file)],text=True).splitlines()
    rows=[]
    for line in lines[1:]:
        t,tid,num,*payload=line.split()
        if int(num) in (138,139,549):continue
        rows.append((t,int(tid),int(num),bytes.fromhex(''.join(payload))))
    main=Counter(r[1] for r in rows).most_common(1)[0][0]
    workers=[n for _,tid,n,_ in rows if tid!=main]
    check(sorted(workers)==[1701,1703],'worker events')
    stream=[(n,d) for _,tid,n,d in rows if tid==main]
    check(len(stream)==50+marked,'event count')
    anchor=stream.index((1002,struct.pack('<II',0x60009000,0x1000)))
    check(stream.count((2423,tag))==marked,'marker count')
    if marked:
        check(stream[anchor+1]==(2423,tag),'marker placement')
        stream.pop(anchor+1)
    check(stream[anchor+1]==(1003,struct.pack('<II',0x8000,0x10000)),'first cleanup')
    print(file.name,'main thread',main,'worker positions',[(i,n) for i,(_,tid,n,d) in enumerate(rows) if tid!=main])
    for t,tid,n,d in rows:
        if (n,d) in (stream[anchor-1],stream[anchor],(2423,tag),stream[anchor+1]): print(t,n,d.hex())
    return stream
a=replay(old/'qcdx-gmu.etl','7A57717D8DB542E2C998E93398AD571F9E96333E8826A142F9D8C10CA5391863',1)
b=replay(tasks/'a650-etw1212/gpu0.etl','CECDA8DDEC10F9CFBE0F831BA970E2FBCF7B4FD18A1C161729CA866F15837646',0)
check(a==b,'main event id and payload')
def digest(events):
    return hashlib.sha256(b''.join(struct.pack('<HH',n,len(d))+d for n,d in events)).hexdigest()
check(digest(a)!=digest(b[::-1]) and digest(a)!=digest(b[:-1]+[(b[-1][0],b[-1][1]+b'X')]),'controls')
print('matching events',len(b),'payload bytes',sum(len(d) for _,d in b),'framed digest',digest(b))
_,image,h=load('QCDX')
check(h=='30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6','p2j')
diag=pefile.PE(data=pinned(old/'qcdx-gmu-diagnostic.signed.sys','ae858efdc401c0ba54e6eb7620993735259eb1179cc1e2bbeb74cddfb54fdd54'),fast_load=True).get_memory_mapped_image()
def at(buf,r):
    i=next(cs.disasm(buf[r:r+4],r))
    return i.mnemonic+' '+i.op_str
check(at(diag,0x2bcd98)=='cbz w8, #0x35b0a8','marked flag check')
hi=int(at(diag,0x35b0a8).split('#')[1],0)&0xffff0000
check(at(diag,0x35b0ac)=='movk w19, #0xf' and hi+15==u32(tag,4),'edge marker')
check(image[0x2bcd84:0x2bcd98]==diag[0x2bcd84:0x2bcd98],'same field and mask')
for r,op in {
0x2b7e68:'ldr w8, [x20, #0x15dc]',0x2b7e6c:'cbnz w8, #0x2b8240',
0x2b7e74:'mov w9, #0xa003',0x2b7e78:'str w9, [x20, #0x15e0]',
0x2b7ee4:'blr x19',0x2b7ee8:'tbnz w0, #0x1f, #0x2b84e0',
0x2b8218:'mov x8, #1',0x2b8224:'str w8, [x20, #0x15dc]',
0x2b84f0:'mov w0, #0x2703',0x2b850c:'b #0x2b854c',0x2b8638:'mov w0, #1',
0x2bc730:'mov w27, #0x29',0x2bcc70:'tbz w8, #0, #0x2bcd74',
0x2bcc78:'tbnz w8, #1, #0x2bcd64',0x2bccc4:'blr x19',
0x2bcd78:'bl #0x2bd6a0',0x2bcd80:'cbz w19, #0x2bd0d4',
0x2bcd84:'ldr w8, [x20, #0x15c8]',0x2bcd88:'tst w8, w27',
0x2bcd8c:'b.eq #0x2bce28',0x2bcd90:'ldr w8, [x20, #0x15dc]',
0x2bcd98:'cbz w8, #0x2bc9ac',0x2bc9ac:'mov w19, #0',0x2bc9b0:'b #0x2bd0d4',
0x2bd0d4:'mov w0, w19',0x2bcd9c:'mov x8, #0x15e0',0x2bcda0:'add x2, x20, x8',0x2bcdac:'bl #0x2be938'
}.items():check(at(image,r)==op,hex(r))
# Follow direct intra-function branches. Assume calls return without exploring callees.
def reach(start,lo,hi,blocked=()):
    todo=[start]; seen=set()
    while todo:
        r=todo.pop()
        if r in seen or r in blocked:continue
        check(lo<=r<hi,hex(r))
        seen.add(r)
        ins=next(cs.disasm(image[r:r+4],r))
        m=ins.mnemonic
        check(m not in ('br','udf'),'unresolved branch')
        if m=='ret':continue
        if m=='b' or m.startswith('b.') or m in ('cbz','cbnz','tbnz','tbz'):
            todo.append(int(ins.op_str.split('#')[-1],0))
        if m!='b':todo.append(r+4)
    return seen
def icb(start,blocked=()):return reach(start,0x2b77d0,0x2b868c,blocked)
check(0x2b7ee4 in icb(0x2b77d0) and 0x2b7ee4 not in icb(0x2b77d0,(0x2b7e6c,)),'zero prerequisite')
tail=icb(0x2b84e0)
check(0x2b8224 not in tail and 0x2b8638 in tail and 0x2b865c not in icb(0x2b84e0,(0x2b8638,)),'failure bypass')
print('callback failure skips ready store, returns true')
for flags in (1,2,3,8,32):
    print('flags',hex(flags),'allocation path',flags&3==1,'ready check',bool(flags&0x29))
runs=tasks.parent/'runs'
hs={f.read_bytes() for f in runs.rglob('*-H.bin')}
print('historical H',len(hs),'state/ready',Counter((u32(d,0x15c8),u32(d,0x15dc)) for d in hs))
matched=[]
for f in runs.rglob('*-hfi-qdata.bin'):
    q=f.read_bytes()
    if u32(q,0)!=0xa003:continue
    d=f.with_name(f.name.replace('hfi-qdata','H')).read_bytes()
    check(u32(d,0x15dc)==1 and u32(d,0x15e0)&65535==0xa003 and d[0x15e4:0x1860]==q[4:640],'table payload')
    check(struct.unpack_from('<III',q,4096)==(0x10303,0xa003,0),'Q1 response')
    matched.append(f.name)
check(len(matched)>=1,'table replay')
print('636 bytes match and Q1 status zero',matched)
print('PASS. Only REV_011E contains a direct branch marker.')
