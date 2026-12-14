# analyze4.py — точки: 0x539a (movw 0xa811), байты у 0x9528/0x9d2a, хвост файла.
import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS

FW = r"C:\elish-pc\work\dev\d6-gpu\a650_gmu.bin"
D = open(FW, "rb").read()
SEGS = [(0x400, 0x3BFF, -0x140), (0x4000, 0xA86F, -0x624)]

def foff(a):
    for lo, hi, d in SEGS:
        if lo <= a <= hi:
            return a + d
    return None

def rd(a, n=4):
    o = foff(a)
    return D[o:o + n]

md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)

def dis(a, n, label=""):
    print(f"=== {label} @{a:#x} ===")
    b = rd(a, n * 4)
    for x in md.disasm(b, a):
        print(f"  {x.address:#06x}: {x.bytes.hex():<10} {x.mnemonic:<8} {x.op_str}")
    print()

dis(0x5390, 16, "вокруг movw 0xa811")
dis(0x9518, 12, "байты b.w 0x9d2a")
dis(0x9d20, 8, "цель 0x9d2а")

print("=== хвост файла 0xa224..0xa24c (addr 0xa860..0xa888) ===")
for o in range(0xa224, 0xa24c, 4):
    a = 0x4000 + (o - 0x39dc)
    print(f"  file {o:#x} addr {a:#06x}: {struct.unpack_from('<I', D, o)[0]:#010x}")

# полный оборот: всё ли 0x9c40..0xa800 реально нули в файле?
seg = D[foff(0x9c40):foff(0xa800)]
nz = [(i, b) for i, b in enumerate(seg) if b != 0]
print(f"\nненулевые байты в 0x9c40..0xa800: {len(nz)}", nz[:20])
