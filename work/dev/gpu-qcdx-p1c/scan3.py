import struct
from capstone import *
d=open(r"C:\elish-pc\work\dev\gpu-qcdx-p1b\out\qcdxkm8250-s4a-p1b.unsigned.sys","rb").read()
md=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
hits=[]
for va,ro,sz in((0x2000,0x600,0x147dfc),(0x25e000,0x1ca000,0xf7714)):
    for o in range(0,sz-3,4):
        for i in md.disasm(d[ro+o:ro+o+4],va+o):
            if ("#0x11b0]" in i.op_str or "#0x11b8]" in i.op_str):
                print("%#x %s %s"%(i.address,i.mnemonic,i.op_str))
