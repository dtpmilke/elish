# analyze3.py — проверка пещеры (хвост сегмента B) и разметка journal-struct.
import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS, CS_OP_MEM, CS_OP_IMM

FW = r"C:\elish-pc\work\dev\d6-gpu\a650_gmu.bin"
D = open(FW, "rb").read()
SEGS = [(0x400, 0x3BFF, -0x140), (0x4000, 0xA86F, -0x624)]  # B расширен до конца файла

def foff(a):
    for lo, hi, d in SEGS:
        if lo <= a <= hi:
            return a + d
    return None

def rd(a, n=4):
    o = foff(a)
    return D[o:o + n]

def w32(a):
    return struct.unpack("<I", rd(a))[0]

md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
md.detail = True

def dis(a, n, label=""):
    print(f"=== {label} @{a:#x} ===")
    b = rd(a, n * 4)
    for x in md.disasm(b, a):
        print(f"  {x.address:#06x}: {x.bytes.hex():<10} {x.mnemonic:<8} {x.op_str}")
    print()

# --- полный линейный проход сегмента B ---
def linear(seg_lo, seg_hi, delta):
    base = seg_lo + delta
    buf = D[base:seg_hi + delta + 1]
    ins = []
    i = 0
    while i + 2 <= len(buf):
        got = list(md.disasm(buf[i:], seg_lo + i, count=1))
        if got:
            x = got[0]
            ins.append(x)
            i += x.size
        else:
            i += 2
    return ins

B = linear(0x4000, 0xA86F, -0x624)
print(f"сегмент B: {len(B)} инструкций")

# все branch-цели и литеральные цели в B
bt = set()
lt = set()
for x in B:
    if x.mnemonic in ("b", "b.w", "bl", "beq", "bne", "blo", "bhs", "bmi", "bpl",
                      "bge", "blt", "bgt", "ble", "bcs", "bcc", "cbz", "cbnz"):
        for op in x.operands:
            if op.type == CS_OP_IMM:
                bt.add(op.imm)
    for op in x.operands:
        if op.type == CS_OP_MEM and op.mem.base == 11 and op.mem.index == 0:
            t = ((x.address + 4) & ~3) + op.mem.disp
            lt.add(t)

ref_hi = [t for t in bt | lt if 0x9000 <= t <= 0xA86F]
print(f"цели в 0x9000..0xa86f: {sorted(hex(t) for t in ref_hi)}")
print(f"макс кодовая цель: {max((t for t in bt if 0x4000 <= t <= 0xA86F), default=0):#x}")
print(f"макс литеральная цель: {max(lt, default=0):#x}")

# кто ссылается на 0x95cc..0x9c40 (данные перед нулями)?
print("\nлитеральные цели в 0x95cc..0x9c40:", sorted(hex(t) for t in lt if 0x95cc <= t < 0x9c40))
print("branch-цели в 0x95cc..0x9c40:", sorted(hex(t) for t in bt if 0x95cc <= t < 0x9c40))

# --- memset/init: ищем обращения к диапазону пещеры 0x9c40..0xa858 ---
print("\n=== обращения к пещере 0x9c40..0xa858 (imm/str-семья) ===")
for x in B:
    for op in x.operands:
        if op.type == CS_OP_IMM and 0x9c40 <= op.imm <= 0xa858:
            print(f"  {x.address:#06x}: {x.mnemonic} #{op.imm:#x}")
        if op.type == CS_OP_MEM and op.mem.base == 11 and op.mem.index == 0:
            t = ((x.address + 4) & ~3) + op.mem.disp
            if 0x9c40 <= t <= 0xa858:
                print(f"  {x.address:#06x}: {x.mnemonic} [pc,#{op.mem.disp:#x}] -> литерал в пещере {t:#x}!")

# --- journal struct: разметка полей по ссылателям ---
dis(0x1880, 14, "ref 0x188c")
dis(0x2110, 14, "slot calc (ref 0x2118)")
dis(0x2148, 12, "ref 0x2154")
dis(0x22f0, 8, "writer tail (ref 0x22f0)")
dis(0x2620, 10, "ref 0x2628 (0x10005e34)")
dis(0x4658, 10, "ref 0x4660 (0x10005e34)")
