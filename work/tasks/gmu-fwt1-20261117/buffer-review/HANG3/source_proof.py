"""Offline exact-p1x SMMU receiver / first-either capture source proof."""
from pathlib import Path
import hashlib,struct
import pefile
from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
root=Path(__file__).resolve().parents[5]
p=root/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys';d=p.read_bytes()
assert hashlib.sha256(d).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
pe=pefile.PE(data=d);cs=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
for s,e,name in [(0x3ac0,0x3d80,'SMMU_HANDLER'),(0x47e0,0x48c0,'SMMU_CALLBACK'),(0x18868,0x188d0,'H_RECEIVER_VALIDATION'),(0x1b2ac,0x1b2c8,'HANG_MEMSTORE_READ'),(0x1cc20,0x1ccb0,'MEMSTORE_EMISSION'),(0x2ac660,0x2ac6f0,'MEMSTORE_ALLOCATION'),(0x2acee4,0x2acf08,'MEMSTORE_FREE')]:
    print(name);o=pe.get_offset_from_rva(s)
    for i in cs.disasm(d[o:o+e-s],s):print(f'{i.address:#x}: {i.bytes.hex()} {i.mnemonic} {i.op_str}')
for level in range(3):
    p=root/f'work/runs/hang2-20261118-ring-flt-l{level}.bin';b=p.read_bytes();rows=[]
    for off in range(0,len(b),40):
        ts,seq,ret,*a=struct.unpack_from('<Q8I',b,off)
        if seq or ts or ret:rows.append((seq,off//40,ts,ret,a[-1],a[:-1]))
    print('HANG2_RING',level,len(rows),len(b),hashlib.sha256(b).hexdigest())
    for seq,slot,ts,ret,err,a in sorted(rows):print('REC',level,seq,slot,hex(ts),hex(ret),hex(err),*[hex(x) for x in a])
