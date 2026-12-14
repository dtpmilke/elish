"""Read-only replay. No device connection. Addresses are RVAs in the pinned PE."""
from pathlib import Path
from hashlib import sha256
from struct import unpack_from
import csv, sys, subprocess
tasks=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(tasks/'a650-pep-id'))
from inspect_pep import load,cs

def check(ok,what):
    if not ok:
        raise ValueError(what)

p,b,h=load('QCDX')
p2j=tasks.parent/'dev/signed/qcdxkm8250-p2j.sys'
check(h==sha256(p2j.read_bytes()).hexdigest().upper()=='30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6','image')
print('p2j == QCDX',h)
rows=subprocess.check_output([sys.executable,'-B',str(tasks/'a650-etw-code/verify.py')],text=True).splitlines()
check(rows[-1].startswith('PASS'), 'trace')
def events(num):
    return [(int(r[2],16),int(r[3],16)) for line in rows if len(r:=line.split())==4 and r[1]==str(num)]
base=0x8000000000
alloc=[(a,n) for a,n in events(1000) if base<=a<base+0x23000]
release=events(1001)
# H is historical. Its external descriptor at H+2d0 is not dereferenced.
fields=[0x290,None,0x1108,0x12d0,0xfe0,0x1370]
out=[0x12d0,0xfe0,0x1370,0x1108,0x290,None]
snapshots={f.read_bytes() for f in (tasks.parent/'runs').rglob('*-H.bin')}
check(bool(snapshots),'H')
for d in snapshots:
    check(unpack_from('<I',d,0x11b0)[0]==0x26de,'size input')
    check(unpack_from('<I',d,0x1b60)[0]==0,'optional slot')
    for offset,(a,n) in zip(fields,alloc):
        if offset is not None:
            check(unpack_from('<Q',d,offset)[0]==a,'historical H field')
print('distinct historical H contents',len(snapshots))
sizes=[0x60,0x1000,0x6000,0x10000,0x26de*4,0x18]
cursor=base
expected={}
for f,request in zip(fields,sizes):
    capacity=(request+4095)&~4095
    expected[f]=(cursor,capacity)
    print('H+'+hex(f) if f else '*(H+0x2d0)+0x88',hex(cursor),hex(request),hex(capacity))
    cursor+=capacity
check(alloc==list(expected.values()),'creation')
check(release==[expected[i] for i in out]+[(0x9c000000,0xfa0000)],'release')
print('release order',*[hex(a) for a,n in release])
old=tasks/'gpu-wddm-from-scratch-20261206/render-only-arm64/qcdx-kd-rev011e'
check(sha256((old/'qcdx-l0.bin').read_bytes()).hexdigest()=='5300d56b8f25f312a3f95a885652a9f69fba39038837d204d369cf02f91cd48b','old L0')
with (old/'qcdx-l0-decoded.csv').open(encoding='utf-8-sig') as f:
    history=list(csv.DictReader(f))
tags=[0x2703,0xe91,0x1574,0x15da,0x3e8,0x4bf,0x3299,0x86d]
selected=[r for r in history if int(r['event_id'],16) in tags]
check([int(r['event_id'],16) for r in selected]==tags,'011E chain')
check(selected[-2]['args'].split()[0]=='00000000','engine index')
print('011E ONLY',*[r['event_id'] for r in selected])

def inst(r):
    i=next(cs.disasm(b[r:r+4],r))
    return i.mnemonic+' '+i.op_str
def verify(r,s):
    text=inst(r)
    check(text==s,hex(r)+' '+text)
    print(hex(r),text)
for r,s in {
 0x2ac688:'mov w2, #0x60',0x2ac68c:'add x1, x21, #0x290',
 0x2ac764:'ldr x19, [x21, #0x2d0]',0x2ac778:'mov w2, #0x1000',0x2ac77c:'add x1, x19, #0x88',
 0x2ac7cc:'mov x20, #0x1108',0x2ac7f4:'mov w2, #0x6000',
 0x2b5e9c:'mov x20, #0x12d0',0x2b5ec8:'mov w2, #0x10000',
 0x2b5f3c:'ldr w8, [x21, #0x11b0]',0x2b5f4c:'lsl w19, w8, #2',0x2b5f6c:'add x1, x21, #0xfe0',
 0x2b5fac:'mov x20, #0x1370',0x2b5fdc:'mov w2, #0x18',
 0x2acddc:'mov x20, #0x12d0',0x2ace3c:'add x1, x21, #0xfe0',0x2acea0:'mov x20, #0x1370',
 0x2acec8:'mov x20, #0x1108',0x2acf00:'add x1, x21, #0x290',0x2acfb0:'ldr x20, [x21, #0x2d0]',0x2acfd8:'add x1, x20, #0x88',
 0x2b7248:'adrp x8, #0x2b5000',0x2b724c:'add x8, x8, #0xc80',0x2b7250:'str x8, [x0, #0x11e0]',
 0x2ac914:'ldr x19, [x21, #0x11e0]',0x2ac930:'blr x19',0x2ac934:'cbz w0, #0x2acc30',
 0x2acc4c:'b #0x2ac614',0x2ac614:'mov w19, #-0x3fffffff',0x2acc90:'bl #0x2acce0',
 0x2b7ee8:'tbnz w0, #0x1f, #0x2b84e0',0x2b850c:'b #0x2b854c',0x2b8638:'mov w0, #1',
 0x2b60c4:'bl #0x2b77d0',0x2b60c8:'cbnz w0, #0x2b60ec',0x2b6120:'bl #0x2b4be0',
 0x2b4d58:'cbnz x8, #0x2b4d80',0x2b4d78:'mov w23, #0',0x2b4e0c:'bl #0x2bc680',
 0x2b4e10:'mov w23, w0',0x2b4e34:'b #0x2b54c8',0x2b54d4:'mov w0, w23',
 0x2b6144:'b #0x2b63a8',0x2b632c:'b #0x2b63a8',0x2b63cc:'mov w0, #0',
 0x29c604:'b #0x355720',0x355720:'sub w9, w20, #3',0x355728:'str wzr, [x22, #0x630]',
 0x29c640:'ldr x19, [x22, #0x640]',0x29c65c:'blr x19',0x29c664:'tbnz w19, #0x1f, #0x29c6b8',
 0x29c6d0:'mov w0, #0x3299',0x29c6d8:'b #0x29c76c',0x29c7a8:'mov w0, w19',
 0x2941b4:'bl #0x29ba78',0x2941e4:'mov w0, #0x86d',0x2941ec:'b #0x2947ac',
 0x294fe0:'cbz w9, #0x295028',0x29500c:'mov w8, #5',0x295030:'b #0x355740',
 0x355740:'cbnz w23, #0x355754',0x355744:'mov w16, #1',0x35574c:'stp w16, w17, [x20]',
 0x295058:'b #0x355760',0x355768:'str w25, [x20, #4]'
}.items():verify(r,s)
for r in [0x294fac,0x355748]:
    check(int(inst(r).split('#')[1],0)&0xffffffff==0x80000000,'INTERNAL')
for r in [0x2b4d70,0x2b4e2c,0x2b6324]:
    print('distinct possible failure',hex(r),inst(r))
gmu=[(a,n) for a,n in events(1000) if 0x60000000<=a<0x60010000]
check(gmu==[(0x60000000,4096),(0x60001000,16384),(0x60005000,16384),(0x60009000,4096)],'GMU sequence')
for d in snapshots:
    for addr,size,index in [(0x1a78,0x1a40,1),(0x15c0,0x1588,3)]:
        check((unpack_from('<Q',d,addr)[0],unpack_from('<I',d,size)[0])==gmu[index],'GMU H')
    check(unpack_from('<I',d,0x1130)[0]==0x65a001,'chip')
    for rva,field in [(0x343040,0x1568),(0x343030,0x1558),(0x342fc0,0x1aa8)]:
        name=b[rva:rva+32].split(b'\0')[0]
        table={d[i:i+32].split(b'\0')[0]:d[i+32:i+40] for i in range(0xea0,0xea0+40*unpack_from('<I',d,0xe98)[0],40)}
        check(table[name]==d[field:field+8]!=bytes(8),'context '+str(name))
print('GMU descriptor matches',gmu[1],gmu[3])
p.parse_data_directories(directories=[1])
check(any(i.name==b'KeReleaseSemaphore' and i.address-p.OPTIONAL_HEADER.ImageBase==0x14a438
          for dll in p.DIRECTORY_ENTRY_IMPORT for i in dll.imports),'semaphore')
for loc,asm in {0x2bcc30:'b.eq #0x2bcc68',0x2bcc70:'tbz w8, #0, #0x2bcd74',
                0x2bcc78:'tbnz w8, #1, #0x2bcd64',0x2bccac:'mov w8, #0x1000',
                0x2bccc4:'blr x19',0x2bcd78:'bl #0x2bd6a0',0x2bcd98:'cbz w8, #0x2bc9ac',
                0x2bce04:'ldr x8, [x9, #0x438]',0x2bce08:'blr x8',
                0x2bce10:'csel w19, wzr, w19, ne',0x2bce14:'cbz w19, #0x2bd0d4'}.items():
    verify(loc,asm)
print('PASS: static and trace correlation, no live branch observation')
