"""Read-only saved fault/ring decode. No physical memory commands executed."""
from pathlib import Path
import struct,re,hashlib,collections
import pefile
from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
root=Path(__file__).resolve().parents[4];runs=root/'work/runs'
num=lambda s:int(s.replace('`',''),16)
def fault(prefix):
    p=runs/(prefix+'-kd.log');text=p.read_text(errors='replace')
    start=re.search(r'^\[SMMU-FLT-STOP\]\s*$',text,re.M)
    if not start: print('NO_FAULT',prefix);return
    lines=text[start.end():].splitlines();qw=[]
    for line in lines:
        m=re.match(r'^[0-9a-f]{8}`[0-9a-f]{8}\s+([0-9a-f]{8}`[0-9a-f]{8})\s+([0-9a-f]{8}`[0-9a-f]{8})\s*$',line,re.I)
        if m: qw.extend(num(s) for s in m.groups())
        if len(qw)>=10:break
    raw=struct.pack('<10Q',*qw[:10])
    fields={n:struct.unpack_from('<'+fmt,raw,o)[0] for n,o,fmt in [('FSR',0,'I'),('FAR',8,'Q'),('CBFRSYNRA',0x10,'I'),('FSYNR0',0x14,'I'),('FSYNR1',0x18,'I'),('ACTLR',0x1c,'I'),('SCTLR',0x20,'Q'),('TTBR0',0x28,'Q'),('TTBR1',0x30,'Q')]}
    print('FAULT',prefix,{k:hex(v) for k,v in fields.items()});print('RAW80',raw.hex())
    print('FAR_CANDIDATES_39BIT',[(k,hex((k<<36)|fields['FAR']),*[hex((((k<<36)|fields['FAR'])>>s)&511) for s in [30,21,12]]) for k in range(8)])
    return fields
f=fault('early1-20261118');fault('fwt4b-20261118');fault('fwt3d-20261118')
for prefix,suffix in [('early1-20261118','ring-flt'),('early1-post-20261118','ring-hfi'),('fwt4b-20261118','ring-flt')]:
    for lev in range(3):
        p=runs/f'{prefix}-{suffix}-l{lev}.bin'
        if not p.exists():continue
        b=p.read_bytes();rec=[]
        print('RING_FILE',p.name,len(b),hashlib.sha256(b).hexdigest())
        for o in range(0,len(b),40):
            ts,seq,ret,*a=struct.unpack_from('<Q8I',b,o)
            if ts or seq or ret:rec.append((seq,o//40,ts,ret,a[-1],a[:-1]))
        rec.sort();print('LEVEL',lev,'COUNT',len(rec),'ERR_COUNTS',dict(collections.Counter(x[4] for x in rec)))
        for seq,slot,ts,ret,err,a in (rec[-32:] if lev==0 else rec[-18:]):print('REC',prefix,lev,seq,slot,hex(ts),hex(ret),hex(err),*[hex(x) for x in a])
print('POST_H')
h=(runs/'early1-post-20261118-H.bin').read_bytes()
for o in [0x15c8,0x196c,0x1970,0x1a30,0x1a34,0x1a38]:print(hex(o),hex(struct.unpack_from('<I',h,o)[0]))
driver=(root/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys').read_bytes()
assert hashlib.sha256(driver).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
pe=pefile.PE(data=driver);cs=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
for start,end,label in [(0x1b16c,0x1b230,'IRQ_CTX_LIVENESS'),(0x1b75c,0x1b7b4,'HANG_LOGGER'),(0x1c8e8,0x1c940,'ROOT_REQUEST_CACHE'),(0x1dfa0,0x1e078,'READBACK_EMISSION'),(0x2b5fa8,0x2b601c,'READBACK_ALLOCATION'),(0x2b4298,0x2b4304,'READBACK_BUILD_A'),(0x2b44ec,0x2b4548,'READBACK_BUILD_B')]:
    print(label);o=pe.get_offset_from_rva(start)
    for i in cs.disasm(driver[o:o+end-start],start):print(f'{i.address:#x}: {i.bytes.hex()} {i.mnemonic} {i.op_str}')
print('READBACK_INIT_LITERAL',hex(struct.unpack_from('<Q',driver,pe.get_offset_from_rva(0x2b63e8))[0]))
print('POST_SAVED_POINTERS_ONLY')
for o in [0x298,0x12c8,0x12d8,0x1378,0x13e0,0x13e8]:print(hex(o),hex(struct.unpack_from('<Q',h,o)[0]))
for start,end,label in [(0x1aff8,0x1b0b8,'IRQ_PROLOGUE'),(0x1b2ac,0x1b2d8,'HANG_PROGRESS_ORIGIN'),(0x1e074,0x1e098,'READBACK_TAIL'),(0x3b80,0x3c30,'QCDX_FAR_LOG_CHAIN'),(0x2b5e94,0x2b5ef8,'GPURING_ALLOCATION'),(0x2acdd0,0x2acdf8,'GPURING_FREE'),(0x2ace94,0x2acebc,'READBACK_FREE')]:
    print(label);o=pe.get_offset_from_rva(start)
    for i in cs.disasm(driver[o:o+end-start],start):print(f'{i.address:#x}: {i.bytes.hex()} {i.mnemonic} {i.op_str}')
smmu=root/'data/share/drv/kona/Drivers/SOC/SMMU/qcsmmu8250.sys'
sd=smmu.read_bytes();sp=pefile.PE(data=sd)
print('SMMU_FILE',str(smmu),hashlib.sha256(sd).hexdigest())
for start,end in [(0x18b38,0x18e80),(0x189f8,0x18b00),(0x12a98,0x12af8),(0x11ad0,0x11bc0),(0x13130,0x131e0)]:
    print('SMMU',hex(start));o=sp.get_offset_from_rva(start)
    for i in cs.disasm(sd[o:o+end-start],start):print(f'{i.address:#x}: {i.bytes.hex()} {i.mnemonic} {i.op_str}')
print('IRQ_X20_DESTINATION_SCAN')
o=pe.get_offset_from_rva(0x1aff8)
for i in cs.disasm(driver[o:o+0x1b798-0x1aff8],0x1aff8):
    if i.op_str.startswith(('x20,','w20,')) and i.mnemonic not in ('str','stur','stp','cmp','tst'):
        print(hex(i.address),i.mnemonic,i.op_str)
