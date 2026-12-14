"""Offline HANG1 RAM/packet/constant audit; no target access."""
from pathlib import Path
import hashlib,struct,sys,importlib.util,collections,re
import pefile
from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
root=Path(__file__).resolve().parents[4];runs=root/'work/runs';tag='hang1-20261118'
for name in ['H','gpuring','mmu-readback','ring-hang-l0','ring-hang-l1','ring-hang-l2']:
    b=(runs/f'{tag}-{name}.bin').read_bytes();print('FILE',name,len(b),hashlib.sha256(b).hexdigest())
h=(runs/f'{tag}-H.bin').read_bytes();q=lambda o:struct.unpack_from('<Q',h,o)[0]
for o in [0x298,0x12c8,0x12d0,0x12d8,0x1370,0x1378,0x13e0,0x13e8,0x196c,0x1b38]:print('H',hex(o),hex(q(o)))
print('READBACK',*[hex(x) for x in struct.unpack('<3Q',(runs/f'{tag}-mmu-readback.bin').read_bytes())])
kd=(runs/f'{tag}-kd.log').read_text(errors='replace');stop=kd[kd.index('\n[HANG-EARLY-STOP]\n'):]
pc=int(re.search(r'^pc=([0-9a-f]+)$',stop,re.M)[1],16);base=pc-0x1b798
print('RUNTIME_BASE_FROM_HANG_PC',hex(base))
d=(root/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys').read_bytes();assert hashlib.sha256(d).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
pe=pefile.PE(data=d);cs=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
table=q(0x1b38)-base;o=pe.get_offset_from_rva(table)
print('REGISTER_TABLE_RVA',hex(table),'DWORDS',*[hex(x) for x in struct.unpack('<80I',d[o:o+320])])
for s,e,name in [(0x1dfb8,0x1e098,'TABLE_UPDATE_EMITTER'),(0x2b42b4,0x2b4370,'START_READBACK_A'),(0x2b44ec,0x2b45a0,'START_READBACK_B'),(0x2b5bf8,0x2b5c14,'TABLE_SELECTION')]:
    print(name);off=pe.get_offset_from_rva(s)
    for i in cs.disasm(d[off:off+e-s],s):print(hex(i.address),i.bytes.hex(),i.mnemonic,i.op_str)
spec=importlib.util.spec_from_file_location('gpuring',root/'work/tasks/nokd-20261115/gpuring.py');gp=importlib.util.module_from_spec(spec);spec.loader.exec_module(gp)
w=gp.load_bin(runs/f'{tag}-gpuring.bin');starts=[i for i,v in enumerate(w) if v==0x70c48006]
print('RING_PREFIX')
for i,k,op,pl,cnt in gp.packets(w,0,starts[0]):print('PREFIX',hex(i),k,hex(op),cnt,*[hex(x) for x in pl])
for n,s in enumerate(starts):
    e=starts[n+1] if n+1<len(starts) else s+0x100
    print('BATCH',hex(s))
    for i,k,op,pl,cnt in gp.packets(w,s,e):
        if k=='pkt7':print('PKT',hex(i),hex(op),cnt,*[hex(x) for x in pl])
for lev in range(3):
    b=(runs/f'{tag}-ring-hang-l{lev}.bin').read_bytes();rows=[]
    for o in range(0,len(b),40):
        ts,seq,ret,*a=struct.unpack_from('<Q8I',b,o)
        if ts or seq or ret:rows.append((seq,o//40,ts,ret,a[-1],a[:-1]))
    rows.sort();print('LOG',lev,'COUNT',len(rows),'ERROR_COUNTS',dict(collections.Counter(x[4] for x in rows)))
    for seq,slot,ts,ret,err,a in rows:print('REC',lev,seq,slot,hex(ts),hex(ret),hex(err),*[hex(x) for x in a])
for va in [0x29007d0000,0x29007d1000,0x2900800000]:
    indexes=[(va>>s)&511 for s in [30,21,12]]
    print('IB_WALK_39BIT_4K',hex(va),'INDEXES',*[hex(x) for x in indexes],'L1_ENTRY',hex(0x1e2454000+8*indexes[0]))
tcr=struct.unpack('<6I',(runs/f'{tag}-mmu-readback.bin').read_bytes())[4]
print('TCR_FIELDS',hex(tcr),'T0SZ',tcr&63,'T1SZ',(tcr>>16)&63,'TG0',(tcr>>14)&3,'TG1',(tcr>>30)&3,'A1',(tcr>>22)&1)
