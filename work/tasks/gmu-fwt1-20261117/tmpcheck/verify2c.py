import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS); md.detail = True
D = open(r"C:\elish-pc\work\dev\d6-gpu\a650_gmu.bin","rb").read()
SEGS=[(0x400,0x3BFF,-0x140),(0x4000,0xA86F,-0x624)]
def foff(a):
    for lo,hi,d in SEGS:
        if lo<=a<=hi: return a+d
def dump(a0,a1):
    f=foff(a0); b=D[f:foff(a1)]
    for x in md.disasm(b,a0):
        print(f"  {x.address:#06x}: {x.bytes.hex():<10} {x.mnemonic} {x.op_str}")
print("=== 0x1e60..0x1eb0 (ldr.w r1,[r0,r4,lsl#2] base 0x10004128) ===")
dump(0x1e60,0x1eb0)
print("=== 0x2760..0x27d0 (семейство 0x10004014) ===")
dump(0x2760,0x27d0)
print("=== 0x1700..0x1740 ===")
dump(0x1700,0x1740)
