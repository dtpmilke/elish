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
# все pop{pc} и bx lr в диапазоне 0x60fc..0x6600 (где кончается Q0 path?)
print("=== pop{pc}/bx lr в 0x6000..0x6800 ===")
for a in sorted(INS):
    if 0x6000<=a<0x6800:
        x=INS[a]
        if (x.mnemonic=="pop" and any(op.type==CS_OP_REG and op.reg==14 for op in x.operands)) or x.mnemonic=="bx":
            print(f"  {a:#06x}: {x.mnemonic} {x.op_str}")
# дамп 0x60fc..0x62a0
print("=== листинг 0x60fc..0x62a0 ===")
for a in sorted(k for k in INS if 0x60fc<=k<0x62a0):
    x=INS[a]
    print(f"  {a:#06x}: {x.bytes.hex():<10} {x.mnemonic} {x.op_str}")
