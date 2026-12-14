import struct,sys
from capstone import *
d=open(r"C:\elish-pc\work\dev\gpu-qcdx-p1b\out\qcdxkm8250-s4a-p1b.unsigned.sys","rb").read()
md=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
lo,hi=int(sys.argv[1],16),int(sys.argv[2],16)
for o in range(lo,hi,4):
    f=0x1ca000+o-0x25e000 if o>=0x25e000 else 0x600+o-0x2000
    for i in md.disasm(d[f:f+4],o): print("%#x %s %s"%(i.address,i.mnemonic,i.op_str))
