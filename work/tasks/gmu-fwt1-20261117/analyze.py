# analyze.py — офлайн-разбор a650_gmu.bin для врезки-трассы точка 1 (счётчик входов HFI IRQ 0x1c84).
# Только чтение. Карта: addr 0x400..0x3b0b -> file addr-0x140; addr 0x4000..0x95cf -> file addr-0x624.
import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS

FW = r"C:\elish-pc\work\dev\d6-gpu\a650_gmu.bin"
D = open(FW, "rb").read()
print(f"размер {len(D):#x}")

SEGS = [(0x400, 0x3B0B, -0x140), (0x4000, 0x95CF, -0x624)]

def foff(a):
    for lo, hi, d in SEGS:
        if lo <= a <= hi:
            return a + d
    return None

def bytes_at(a, n):
    o = foff(a)
    return D[o:o + n] if o is not None else None

md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
md.detail = True

def dis(a, n, label=""):
    print(f"\n=== {label} @{a:#x} ===")
    b = bytes_at(a, n * 4)
    for x in md.disasm(b, a):
        print(f"  {x.address:#06x}: {x.bytes.hex():<10} {x.mnemonic:<8} {x.op_str}")

# 1. Вход HFI IRQ
dis(0x1c84, 24, "HFI IRQ handler entry")

# 2. Писатель журнала 0x22a4 — найти базу журнала и размер
dis(0x22a4, 32, "journal writer 0x22a4")

# 3. Обработчик 0x60fc/0x700c (чтение Q0)
dis(0x60fc, 16, "Q0 read path 0x60fc")
dis(0x700c, 12, "0x700c")

# 4. Пересчёт голосов 0x8480..0x8540 (для контекста/точки 3)
dis(0x8480, 40, "vote recompute 0x8480")

# 5. Инициализация: ищем memset/BSS-zero в районе старта. Найдём сначала ссылки на 0x157000-регион
# Скан всех инструкций сегментов: собрать (a) pc-relative loads с целью, (b) imm-константы movw/movt,
# (c) branch targets — для проверки пещеры и счётчика.
print("\n=== скан всех инструкций (цели ldr-literal, movw/movt, imm) ===")
CS_OP_MEM = 3
litrefs = {}
immrefs = []
for lo, hi, d in SEGS:
    base = lo + d
    for x in md.disasm(D[base:hi + d + 1], lo):
        for op in x.operands:
            if op.type == CS_OP_MEM and op.mem.base == 15:  # pc-relative
                t = (x.address + 4) & ~3
                seg = bytes_at(t, 4)
                if seg:
                    v = struct.unpack("<I", seg)[0]
                    litrefs.setdefault(v, []).append(x.address)
            elif op.type == 2 and 0x156000 <= op.imm <= 0x170000:
                immrefs.append((x.address, x.mnemonic, op.imm))

print("\n=== литералы (pc-relative) в GMU RAM 0x156000..0x170000 ===")
for v in sorted(litrefs):
    if 0x156000 <= v <= 0x170000:
        refs = litrefs[v]
        print(f"  {v:#x}: {len(refs)} ссылок, первые {[hex(r) for r in refs[:4]]}")

print("\n=== непосредственные операнды в GMU RAM 0x156000..0x170000 ===")
for a, m, v in immrefs:
    print(f"  {a:#06x}: {m} #{v:#x}")

# 6. Кандидаты-пещеры: сплошные 0x00 ( Thumb padding ) >= 28 байт внутри сегментов
print("\n=== скан пещер (сплошные 0x00 >= 28 байт в сегментах) ===")
import re
for lo, hi, d in SEGS:
    base = lo + d
    seg = D[base:hi + d + 1]
    for m in re.finditer(rb"\x00{28,}", seg):
        a = lo + m.start()
        print(f"  addr {a:#06x}..{a + len(m.group()):#06x} ({len(m.group())} байт) file {base + m.start():#x}")
