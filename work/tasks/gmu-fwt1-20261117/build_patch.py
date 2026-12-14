# build_patch.py — врезка-трасса точка 1 (FWT1): счётчик входов HFI IRQ (GMU 0x1c84) -> GMU RAM 0x10004500.
# Вход: оригинал a650_gmu.bin (sha256-гейт) + p1x unsigned sys (должен содержать прошивку по 0x16fb90).
# Выход: a650_gmu.fwt1.bin, qcdxkm8250-s4a-p1y-fwt1.unsigned.sys, disasm-before-after.txt, MANIFEST.json.
# Все гейты падают исключением/exit(1). Повторный запуск детерминирован (выходы перезаписываются).
import struct, hashlib, json, os
from firmware_layout import require_fwt1_layout
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS, CS_OP_MEM, CS_OP_IMM

HERE = os.path.dirname(os.path.abspath(__file__))
FW = r"C:\elish-pc\work\dev\d6-gpu\a650_gmu.bin"
P1X = r"C:\elish-pc\work\dev\p1x\qcdxkm8250-s4a-p1x.unsigned.sys"
OUT_BIN = os.path.join(HERE, "a650_gmu.fwt1.bin")
OUT_SYS = os.path.join(HERE, "qcdxkm8250-s4a-p1y-fwt1.unsigned.sys")
MANIFEST = os.path.join(HERE, "MANIFEST.json")
DISASM = os.path.join(HERE, "disasm-before-after.txt")

FW_SHA256 = "df79fa8482fcc7587bb239b9c9e2b24bce4729893b990fe3f82b30da8175b01c"
GMU_OFF_IN_SYS = 0x16FB90

HOOK = 0x1C84          # вход HFI IRQ handler (заменяем I0+I1, 4 байта)
CAVE = 0x9E00          # пещера: хвост сегмента B (файл-нули, вне данных 0x9d2a и хвоста 0xa848)
RESUME = 0x1C88        # I2 оригинала (and r0, r0, #1)
COUNTER = 0x10004500   # окно общей DRAM; ожидаемый хост-адрес 0xffffbc017f804500 (верификация на цели)
INTR_INFO = 0x1807E66C # литерал оригинала I0 (сверяем с файлом)

SEGS = [(0x400, 0x3BFF, -0x140), (0x4000, 0xA86F, -0x624)]

def sha256(b): return hashlib.sha256(b).hexdigest()

def foff(a):
    for lo, hi, d in SEGS:
        if lo <= a <= hi:
            return a + d
    return None

def foff_gate(a):
    o = foff(a)
    if o is None:
        raise ValueError(f"addr {a:#x} вне сегментов")
    return o

def gate(cond, msg):
    if not cond:
        raise SystemExit(f"ГЕЙТ НЕ ПРОЙДЕН: {msg}")
    print(f"  gate OK: {msg}")

md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
md.detail = True

def dis_list(b, addr):
    out = []
    for x in md.disasm(b, addr):
        out.append(x)
    return out

def b_w(src, dst):
    """B.W T1: 4 байта перехода с 4-байтной инструкции src на dst."""
    off = dst - src - 4
    S = (off >> 24) & 1
    imm10 = (off >> 12) & 0x3FF
    I1 = (off >> 23) & 1
    I2 = (off >> 22) & 1
    imm11 = (off >> 1) & 0x7FF
    J1 = I1 ^ S ^ 1
    J2 = I2 ^ S ^ 1
    hw1 = 0xF000 | (S << 10) | imm10
    hw2 = 0x9000 | (J1 << 13) | (J2 << 11) | imm11  # b12=1 — безусловный B.W (сверено по 141 эталону из образа)
    return struct.pack("<HH", hw1, hw2)

def assert_ins(b, addr, mnemonic, target=None):
    xs = dis_list(b, addr)
    gate(len(xs) >= 1 and xs[0].mnemonic == mnemonic,
         f"{addr:#x}: {b[:4].hex()} == {mnemonic}")
    if target is not None:
        got = xs[0].operands[0].imm if xs[0].operands and xs[0].operands[0].type == CS_OP_IMM else None
        gate(got == target, f"{addr:#x}: {mnemonic} -> {target:#x}")

print("== входные гейты ==")
D = open(FW, "rb").read()

# FWT2 follow-up: the historical SEGS table extends past loaded code into DATA.
# Reject this recipe before writing any outputs. Existing binaries are evidence.
require_fwt1_layout(D)
gate(sha256(D) == FW_SHA256, f"sha256 прошивки == эталону")
gate(len(D) == 0xA24C, "размер прошивки 0xa24c")

sysd = open(P1X, "rb").read()
p1x_sha = sha256(sysd)
print(f"  p1x sys sha256: {p1x_sha}")
gate(sysd[GMU_OFF_IN_SYS:GMU_OFF_IN_SYS + len(D)] == bytes(D),
     f"p1x содержит прошивку по смещению {GMU_OFF_IN_SYS:#x} побайтно")

print("== оригинал на месте врезки ==")
o_hook = D[foff_gate(HOOK):foff_gate(HOOK) + 4]
gate(o_hook == bytes.fromhex("04480068"),
     f"@{HOOK:#x} оригинал == 04480068 (ldr r0,[pc,#0x10]; ldr r0,[r0])")
lit_orig = struct.unpack_from("<I", D, foff_gate(0x1C98))[0]
gate(lit_orig == INTR_INFO, f"литерал @{0x1c98:#x} == {INTR_INFO:#x}")
i2 = D[foff_gate(RESUME):foff_gate(RESUME) + 4]
gate(i2 == bytes.fromhex("00f00100"), f"@{RESUME:#x} I2 == and r0,r0,#1 (00f00100)")

print("== пещера и окрестности ==")
gate(all(b == 0 for b in D[foff_gate(CAVE):foff_gate(CAVE) + 0x20]), "пещера 0x9e00..0x9e20 — нули")
gate(all(b == 0 for b in D[foff_gate(0x9C40):foff_gate(0x9D20)]), "0x9c40..0x9d20 — нули (защитная зона 0x9d2a)")
gate(all(b == 0 for b in D[foff_gate(0x9D60):foff_gate(0xA800)]), "0x9d60..0xa800 — нули")
gate(struct.unpack_from("<I", D, foff_gate(0xA848))[0] == 0x10007FDC, "данные @0xa848 вне пещеры")

print("== сборка трамплина ==")
tr = struct.pack("<HHHHHH", 0x4803, 0x6800, 0x4A03, 0x6813, 0x3301, 0x6013)
tr += b_w(CAVE + 0xC, RESUME)
tr += struct.pack("<II", INTR_INFO, COUNTER)
gate(len(tr) == 0x18, "трамплин 0x18 байт")
# самопроверка каждой инструкции
assert_ins(tr[0:2], CAVE, "ldr")
assert_ins(tr[2:4], CAVE + 2, "ldr")
assert_ins(tr[4:6], CAVE + 4, "ldr")
assert_ins(tr[6:8], CAVE + 6, "ldr")
assert_ins(tr[8:10], CAVE + 8, "adds")
assert_ins(tr[10:12], CAVE + 10, "str")
assert_ins(tr[12:16], CAVE + 12, "b.w", target=RESUME)
# проверка адресации литералов
x0 = dis_list(tr[0:2], CAVE)[0]
gate(x0.operands[1].mem.disp == 0xC and ((CAVE + 4) & ~3) + 0xC == CAVE + 0x10, "L1 -> 0x9e10")
x1 = dis_list(tr[4:6], CAVE + 4)[0]
gate(x1.operands[1].mem.disp == 0xC and ((CAVE + 8) & ~3) + 0xC == CAVE + 0x14, "L2 -> 0x9e14")
hook_b = b_w(HOOK, CAVE)
assert_ins(hook_b, HOOK, "b.w", target=CAVE)

print("== применение ==")
P = bytearray(D)
P[foff_gate(HOOK):foff_gate(HOOK) + 4] = hook_b
P[foff_gate(CAVE):foff_gate(CAVE) + len(tr)] = tr
diffs = [i for i in range(len(D)) if D[i] != P[i]]
gate(min(diffs) == foff_gate(HOOK) and max(diffs) < foff_gate(CAVE) + 0x18 and
     all(foff_gate(HOOK) <= i < foff_gate(HOOK) + 4 or foff_gate(CAVE) <= i < foff_gate(CAVE) + 0x18 for i in diffs),
     f"изменены только хук ({foff_gate(HOOK):#x}+4) и пещера ({foff_gate(CAVE):#x}+0x18), байт: {len(diffs)}")

print("== xref-гейты пропатченного образа ==")
def linear(buf, seg_lo, seg_hi, delta):
    base = seg_lo + delta
    b = buf[base:seg_hi + delta + 1]
    ins, i = [], 0
    while i + 2 <= len(b):
        got = list(md.disasm(b[i:], seg_lo + i, count=1))
        if got:
            ins.append(got[0]); i += got[0].size
        else:
            i += 2
    return ins

ALL = linear(P, 0x400, 0xA86F, -0x624)  # только сегмент B целиком достаточно для целей в пещину
# весь образ
ALL = []
for lo, hi, d in SEGS:
    ALL.extend(linear(P, lo, hi, d))
print(f"  инструкций в пропатченном образе: {len(ALL)}")
bt, lt, lv = set(), set(), set()
bt_from = {}
for x in ALL:
    if x.mnemonic.startswith("b") or x.mnemonic in ("cbz", "cbnz"):
        for op in x.operands:
            if op.type == CS_OP_IMM:
                bt.add(op.imm)
                bt_from.setdefault(op.imm, []).append(x.address)
    for op in x.operands:
        if op.type == CS_OP_MEM and op.mem.base == 11 and op.mem.index == 0:
            t = ((x.address + 4) & ~3) + op.mem.disp
            if foff(t) is not None:
                lt.add(t)
                lv.add(struct.unpack_from("<I", P, foff(t))[0])
intr = set(range(CAVE, CAVE + 0x18))
bad_bt = [t for t in bt if t in intr and not (t == CAVE and HOOK in bt_from.get(t, []))]
gate(not bad_bt, f"нет посторонних branch-целей внутри трамплина {[hex(t) for t in bad_bt]}")
gate(bt_from.get(CAVE) == [HOOK], f"в пещеру ведёт только хук {bt_from.get(CAVE)}")
bad_lt = [t for t in lt if t in intr]
gate(not [t for t in bad_lt if t not in (CAVE + 0x10, CAVE + 0x14)],
     f"литеральных целей в трамплине нет, кроме слотов L1/L2 {[hex(t) for t in bad_lt]}")
bad_lv = [v for v in lv if 0x9C40 <= v <= 0xA858]
gate(not bad_lv, f"нет литеральных значений 0x9c40..0xa858 {[hex(v) for v in bad_lv]}")
gate(CAVE + 0x10 in lt and CAVE + 0x14 in lt, "L1/L2 реально адресуются")

print("== выходные артефакты ==")
open(OUT_BIN, "wb").write(bytes(P))
S = bytearray(sysd)
S[GMU_OFF_IN_SYS:GMU_OFF_IN_SYS + len(P)] = bytes(P)
open(OUT_SYS, "wb").write(bytes(S))

lines = []
lines.append(f"HOOK {HOOK:#x} (file {foff_gate(HOOK):#x}):")
for tag, buf in (("до", D), ("после", P)):
    xs = dis_list(buf[foff(0x1C80):foff(0x1C9C)], 0x1C80)
    lines.append(f"  {tag}:")
    for x in xs[:9]:
        lines.append(f"    {x.address:#06x}: {x.bytes.hex():<10} {x.mnemonic} {x.op_str}")
lines.append(f"CAVE {CAVE:#x} (file {foff_gate(CAVE):#x}):")
for x in dis_list(P[foff_gate(CAVE):foff_gate(CAVE) + 0x18], CAVE):
    lines.append(f"    {x.address:#06x}: {x.bytes.hex():<10} {x.mnemonic} {x.op_str}")
lines.append(f"  литералы: {P[foff_gate(CAVE)+0x10:foff_gate(CAVE)+0x18].hex()}")
open(DISASM, "w", encoding="utf-8").write("\n".join(lines) + "\n")

manifest = {
    "patch": "FWT1 — счётчик входов HFI IRQ 0x1c84 -> RAM 0x10004500",
    "hook": hex(HOOK), "cave": hex(CAVE), "resume": hex(RESUME), "counter_gmu": hex(COUNTER),
    "counter_host": "определяется на цели якорно-независимо: поиск qword poi(H+0x1a48) в окне 0xffffbc01`7f800000+, счётчик = hit - 4 - 0x10004114 + 0x10004500 (см. RUN-FWT1.md)",
    "loaded_blob": "RVA 0x171790 (file 0x16fb90) — грузится драйвером (история s1-gmu650); второй блоб 0x14e3f0 (A690) не грузится на elish, не патчен",
    "review": "2 независимых агента 17.11: побайтовая 35/35 PASS, семантическая PASS (вердикт ПРИНЯТЬ)",
    "inputs": {
        "a650_gmu.bin": {"sha256": FW_SHA256},
        "p1x_unsigned": {"sha256": p1x_sha, "gmu_off": hex(GMU_OFF_IN_SYS)},
    },
    "outputs": {
        "a650_gmu.fwt1.bin": {"sha256": sha256(bytes(P))},
        "qcdxkm8250-s4a-p1y-fwt1.unsigned.sys": {"sha256": sha256(bytes(S))},
    },
    "changed_bytes": len(diffs),
    "rollback": "переустановка p1x (work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys, подписанный qcdxkm8250-s4a-p1x.sys)",
}
open(MANIFEST, "w", encoding="utf-8").write(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
print(json.dumps(manifest["outputs"], indent=2, ensure_ascii=False))
print("BUILD OK")
