# analyze2.py — целевой разбор: журнал 0x2110, литералы писателя, полный линейный дизассембл, пещеры, BSS-zero.
import struct, re
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS, CS_OP_MEM, CS_OP_IMM, CS_OP_REG

FW = r"C:\elish-pc\work\dev\d6-gpu\a650_gmu.bin"
D = open(FW, "rb").read()
SEGS = [(0x400, 0x3B0B, -0x140), (0x4000, 0x95CF, -0x624)]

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

# --- литеральный пул писателя 0x22a4 (0x2314..0x2344) ---
print("=== raw words 0x2314..0x2344 (литеральный пул 0x22a4) ===")
for a in range(0x2314, 0x2344, 4):
    print(f"  {a:#06x}: {w32(a):#010x}")

dis(0x2110, 40, "slot/head calc 0x2110")
dis(0x22f0, 12, "writer tail 0x22f0")

# --- полный линейный дизассембл обоих сегментов ---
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

print("=== полный линейный проход ===")
ALL = []
for lo, hi, d in SEGS:
    ALL.extend(linear(lo, hi, d))
print(f"  инструкций: {len(ALL)}")

# pc-relative литералы
lits = {}
branch_targets = set()
for x in ALL:
    for op in x.operands:
        if op.type == CS_OP_MEM and op.mem.base == 11 and op.mem.index == 0:  # pc
            t = ((x.address + 4) & ~3) + op.mem.disp
            if foff(t) is not None:
                v = w32(t)
                lits.setdefault(v, []).append(x.address)
        if x.mnemonic in ("b", "b.w", "bl", "blx", "beq", "bne", "blo", "bhs", "bmi", "bpl",
                          "bge", "blt", "bgt", "ble", "bs", "bcs", "bcc", "cbz", "cbnz"):
            for op2 in x.operands:
                if op2.type == CS_OP_IMM:
                    branch_targets.add(op2.imm)

print("\n=== литералы в диапазонах RAM 0x140000..0x180000 ===")
ram_lits = {v: r for v, r in lits.items() if 0x140000 <= v <= 0x180000}
for v in sorted(ram_lits):
    print(f"  {v:#x}: {len(ram_lits[v])} ссылок, первые {[hex(a) for a in ram_lits[v][:5]]}")

print("\n=== все литералы 0x10000000..0x10010000 (регион 0x1000xxxx) ===")
for v in sorted(lits):
    if 0x10000000 <= v <= 0x10010000:
        print(f"  {v:#x}: {[hex(a) for a in lits[v][:4]]}")

print("\n=== imm-операнды 0x140000..0x180000 ===")
for x in ALL:
    for op in x.operands:
        if op.type == CS_OP_IMM and 0x140000 <= op.imm <= 0x180000:
            print(f"  {x.address:#06x}: {x.mnemonic} #{op.imm:#x}")

# --- пещеры ---
print("\n=== пещеры: сплошные 0x00 >= 28 байт (с учётом выравнивания на 4) ===")
for lo, hi, d in SEGS:
    base = lo + d
    seg = D[base:hi + d + 1]
    for m in re.finditer(rb"\x00{32,}", seg):
        a = lo + m.start()
        e = a + len(m.group())
        print(f"  {a:#06x}..{e:#06x} ({len(m.group())} байт) file {base + m.start():#x}")

# --- BSS-zero: поиск stmia/strb-обнулений и больших imm-диапазонов в init ---
print("\n=== кандидаты memset/BSS (strb/stmia с r?=0 и imm 0x15xxxx/0x1000xxxx рядом) ===")
for x in ALL:
    if x.mnemonic in ("stmia", "strb", "strh", "str") :
        pass
# проще: ищем 'movs rX, #0' за которым в пределах 6 инструкций ldr с imm 0x15xxxx или 0x1000xxxx
for i, x in enumerate(ALL):
    if x.mnemonic == "movs" and x.operands[-1].type == CS_OP_IMM and x.operands[-1].imm == 0:
        for y in ALL[i:i + 8]:
            for op in y.operands:
                if op.type == CS_OP_IMM and (0x15E000 <= op.imm <= 0x160000 or 0x10000000 <= op.imm <= 0x10010000):
                    print(f"  zero@{x.address:#06x} -> {y.address:#06x} {y.mnemonic} #{op.imm:#x}")

# вектор сброса
print("\n=== векторы @0x400 ===")
print(f"  initial SP: {w32(0x400):#x}")
print(f"  reset:      {w32(0x404):#x}")
