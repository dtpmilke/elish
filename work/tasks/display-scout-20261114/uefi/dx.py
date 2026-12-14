import struct, sys, bisect, re
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
P='C:/elish-pc/data/xe/elish-src/Binaries/elish/QcomPkg/Drivers/DisplayDxe/DisplayDxe.efi'
B=open(P,'rb').read()
pe=struct.unpack_from('<I',B,0x3c)[0]
nsec=struct.unpack_from('<H',B,pe+6)[0]; osz=struct.unpack_from('<H',B,pe+20)[0]
magic=struct.unpack_from('<H',B,pe+24)[0]
IMGBASE=struct.unpack_from('<Q',B,pe+24+24)[0] if magic==0x20b else None
SECS=[]
for i in range(nsec):
    s=pe+24+osz+40*i
    name=B[s:s+8].rstrip(b'\0').decode()
    vsz,va,rsz,rp=struct.unpack_from('<IIII',B,s+8)
    ch=struct.unpack_from('<I',B,s+36)[0]
    SECS.append((name,va,vsz,rsz,rp,ch))
def sec_of(rva):
    for n,va,vsz,rsz,rp,ch in SECS:
        if va<=rva<va+max(vsz,rsz): return n
def r2o(rva):
    for n,va,vsz,rsz,rp,ch in SECS:
        if va<=rva<va+min(vsz,rsz) : return rp+rva-va
    raise ValueError(hex(rva))
def rd(rva,n):
    o=r2o(rva); return B[o:o+n]
def u32(rva): return struct.unpack('<I',rd(rva,4))[0]
def u64(rva): return struct.unpack('<Q',rd(rva,8))[0]
md=Cs(CS_ARCH_ARM64,CS_MODE_ARM); md.detail=True
def dis(start,end=None,n=None):
    if end is None: end=start+4*n
    return list(md.disasm(rd(start,end-start),start))
def fmt(i): return '%x: %08x  %s %s'%(i.address,struct.unpack('<I',i.bytes)[0],i.mnemonic,i.op_str)
def show(start,end=None,n=None):
    for i in dis(start,end,n): print(fmt(i))
if __name__=='__main__':
    print(hex(IMGBASE), magic)
    for s in SECS: print(s[0],hex(s[1]),hex(s[2]),hex(s[3]),hex(s[4]),hex(s[5]))
