import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS, CS_OP_IMM, CS_OP_REG
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS); md.detail = True
P = open("a650_gmu.fwt1.bin","rb").read()
SEGS=[(0x400,0x3BFF,-0x140),(0x4000,0xA86F,-0x624)]
def foff(a):
    for lo,hi,d in SEGS:
        if lo<=a<=hi: return a+d
INS={}
for lo,hi,d in SEGS:
    b=P[lo+d:hi+d+1]; i=0
    while i+2<=len(b):
        x=next(md.disasm(b[i:],lo+i,count=1),None)
        if x: INS[x.address]=x; i+=x.size
        else: i+=2
for a in (0x1c88,0x1c92,0x60fc,0x60fe,0x6102,0x6104,0x6106,0x610a,0x610c,0x61a0):
    x=INS.get(a)
    print(hex(a), "->", f"{x.mnemonic} {x.op_str}" if x else "НЕТ В КАРТЕ")
