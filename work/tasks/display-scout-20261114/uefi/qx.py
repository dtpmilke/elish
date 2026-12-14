import struct, sys, bisect
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
P='C:/elish-pc/work/dev/p1k/qcdxkm8250-s4a-p1k.unsigned.sys'
B=open(P,'rb').read()
pe=struct.unpack_from('<I',B,0x3c)[0]
nsec=struct.unpack_from('<H',B,pe+6)[0]; osz=struct.unpack_from('<H',B,pe+20)[0]
IMGBASE=struct.unpack_from('<Q',B,pe+24+24)[0]
SECS=[]
for i in range(nsec):
    s=pe+24+osz+40*i
    name=B[s:s+8].rstrip(b'\0').decode()
    vsz,va,rsz,rp=struct.unpack_from('<IIII',B,s+8)
    SECS.append((name,va,vsz,rsz,rp))
def r2o(rva):
    for n,va,vsz,rsz,rp in SECS:
        if va<=rva<va+min(vsz,rsz): return rp+rva-va
    raise ValueError(hex(rva))
def rd(rva,n): o=r2o(rva); return B[o:o+n]
def u32(rva): return struct.unpack('<I',rd(rva,4))[0]
md=Cs(CS_ARCH_ARM64,CS_MODE_ARM); md.detail=True; md.skipdata=True
def dis(a,b): return list(md.disasm(rd(a,b-a),a))
def fmt(i): return '%x: %08x  %s %s'%(i.address,struct.unpack('<I',i.bytes)[0],i.mnemonic,i.op_str)
def show(a,b):
    for i in dis(a,b): print(fmt(i))
if __name__=='__main__':
    print(hex(IMGBASE),[(s[0],hex(s[1]),hex(s[2])) for s in SECS])
