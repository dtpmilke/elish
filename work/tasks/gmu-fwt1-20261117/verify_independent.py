# verify_independent.py — независимая побайтовая проверка FWT1 (только чтение + отчёт).
import struct, hashlib, json
from firmware_layout import require_fwt1_layout
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS, CS_OP_IMM, CS_OP_MEM

HERE = r"C:\elish-pc\work\tasks\gmu-fwt1-20261117"
FW = r"C:\elish-pc\work\dev\d6-gpu\a650_gmu.bin"
P1X = r"C:\elish-pc\work\dev\p1x\qcdxkm8250-s4a-p1x.unsigned.sys"
PATCHED = HERE + r"\a650_gmu.fwt1.bin"
P1Y = HERE + r"\qcdxkm8250-s4a-p1y-fwt1.unsigned.sys"
MAN = json.load(open(HERE + r"\MANIFEST.json", encoding="utf-8"))

D = open(FW, "rb").read()
require_fwt1_layout(D)  # Reject the historical false code cave before legacy checks.
P = open(PATCHED, "rb").read()
X = open(P1X, "rb").read()
Y = open(P1Y, "rb").read()
sha = lambda b: hashlib.sha256(b).hexdigest()
R = []
def rep(ok, msg): R.append(("PASS" if ok else "FAIL", msg))

md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
md.detail = True

SEGS = [(0x400, 0x3BFF, -0x140), (0x4000, 0xA86F, -0x624)]
def foff(a):
    for lo, hi, d in SEGS:
        if lo <= a <= hi: return a + d
    return None

# --- 0. хеши входов/выходов против MANIFEST
rep(sha(D) == MAN["inputs"]["a650_gmu.bin"]["sha256"], "sha256 a650_gmu.bin == MANIFEST")
rep(sha(X) == MAN["inputs"]["p1x_unsigned"]["sha256"], "sha256 p1x sys == MANIFEST")
rep(sha(P) == MAN["outputs"]["a650_gmu.fwt1.bin"]["sha256"], "sha256 a650_gmu.fwt1.bin == MANIFEST")
rep(sha(Y) == MAN["outputs"]["qcdxkm8250-s4a-p1y-fwt1.unsigned.sys"]["sha256"], "sha256 p1y sys == MANIFEST")

# --- 1. независимый дизассембл хука и трамплина (Capstone)
def dis(b, addr):
    return list(md.disasm(b, addr))
hook = P[foff(0x1C84):foff(0x1C84)+4]
xs = dis(hook, 0x1C84)
rep(len(xs) == 1 and xs[0].mnemonic == "b.w" and xs[0].operands[0].imm == 0x9E00,
    f"hook @0x1c84 {hook.hex()} -> {xs[0].mnemonic} {xs[0].op_str}")
cave = P[foff(0x9E00):foff(0x9E00)+0x18]
xs = dis(cave[:0x10], 0x9E00)  # 6 инструкций до слотов данных
exp = [("ldr",), ("ldr",), ("ldr",), ("ldr",), ("adds",), ("str",), ("b.w",)]
okc = len(xs) == 7
for x, e in zip(xs, exp):
    if x.mnemonic != e[0]: okc = False
rep(okc, "трамплин @0x9e00: " + "; ".join(f"{x.address:#x} {x.mnemonic} {x.op_str}" for x in xs))
rep(xs[6].operands[0].imm == 0x1C88, f"b.w @0x9e0c target == 0x1c88 ({xs[6].operands[0].imm:#x})")
lit1 = struct.unpack_from("<I", cave, 0x10)[0]
lit2 = struct.unpack_from("<I", cave, 0x14)[0]
rep(lit1 == 0x1807E66C and lit2 == 0x10004500, f"литералы L1={lit1:#x} L2={lit2:#x}")

# --- 2. ручная побитовая декодировка 16-битных инструкций (без Capstone)
def chk(cond, m): rep(cond, "decode " + m)
h = [struct.unpack_from("<H", cave, i)[0] for i in range(0, 12, 2)]
chk(h[0] & 0xF800 == 0x4800 and (h[0] >> 8) & 7 == 0 and (h[0] & 0xFF) * 4 == 0xC and ((0x9E00 + 4) & ~3) + 0xC == 0x9E10, f"{h[0]:04x} = ldr r0,[pc,#0xc] -> 0x9e10")
chk(h[1] & 0xF800 == 0x6800 and (h[1] >> 6) & 0x1F == 0 and (h[1] >> 3) & 7 == 0 and h[1] & 7 == 0, f"{h[1]:04x} = ldr r0,[r0,#0]")
chk(h[2] & 0xF800 == 0x4800 and (h[2] >> 8) & 7 == 2 and (h[2] & 0xFF) * 4 == 0xC and ((0x9E04 + 4) & ~3) + 0xC == 0x9E14, f"{h[2]:04x} = ldr r2,[pc,#0xc] -> 0x9e14")
chk(h[3] & 0xF800 == 0x6800 and (h[3] >> 3) & 7 == 2 and h[3] & 7 == 3, f"{h[3]:04x} = ldr r3,[r2,#0]")
chk(h[4] & 0xF800 == 0x3000 and (h[4] >> 8) & 7 == 3 and h[4] & 0xFF == 1, f"{h[4]:04x} = adds r3,#1")
chk(h[5] & 0xF800 == 0x6000 and (h[5] >> 6) & 0x1F == 0 and (h[5] >> 3) & 7 == 2 and h[5] & 7 == 3, f"{h[5]:04x} = str r3,[r2,#0]")

# --- 3. b.w: мой независимый энкодер (спецификация ARM B.W T4) против эталонов образа
def my_bw(src, dst):
    off = dst - src - 4
    off &= 0x1FFFFFF  # 25-битное поле (S:I1:I2:imm10:imm11)
    S = (off >> 24) & 1
    I1 = (off >> 23) & 1
    I2 = (off >> 22) & 1
    imm10 = (off >> 12) & 0x3FF
    imm11 = (off >> 1) & 0x7FF
    J1, J2 = I1 ^ S ^ 1, I2 ^ S ^ 1
    return struct.pack("<HH", 0xF000 | (S << 10) | imm10, 0x9000 | (J1 << 13) | (J2 << 11) | imm11)

# выборка всех B.W из ОРИГИНАЛА и сверка энкодера
n_ok = n_bad = 0
for base, lo, hi, d in [(0, 0x400, 0x3BFF, -0x140), (0, 0x4000, 0xA86F, -0x624)]:
    b = D[lo + d: hi + d + 1]
    i = 0
    while i + 4 <= len(b):
        hw1, hw2 = struct.unpack_from("<HH", b, i)
        a = lo + i
        if hw1 & 0xF800 == 0xF000 and hw2 & 0xD000 == 0x9000:  # B.W T4 (не BL: у BL bit14..15=11)
            got = list(md.disasm(b[i:i+4], a, count=1))
            if got and got[0].mnemonic == "b.w":
                enc = my_bw(a, got[0].operands[0].imm)
                if enc == b[i:i+4]: n_ok += 1
                else: n_bad += 1; rep(False, f"b.w-эталон {a:#x}: {b[i:i+4].hex()} != мой {enc.hex()}")
        i += 2
rep(n_bad == 0, f"энкодер B.W сверен с {n_ok} эталонами оригинала (расхождений {n_bad})")
# сверка хука и возврата с моим энкодером + Capstone-цели
rep(my_bw(0x1C84, 0x9E00) == hook, f"hook {hook.hex()} == my_bw(0x1c84,0x9e00) {my_bw(0x1C84,0x9E00).hex()}")
rep(my_bw(0x9E0C, 0x1C88) == cave[12:16], f"b.w назад {cave[12:16].hex()} == my_bw(0x9e0c,0x1c88) {my_bw(0x9E0C,0x1C88).hex()}")
# границы переходов: +0x8178 вперёд / -0x8188 назад (знаковость)
rep(0x1C84 + 4 + 0x8178 == 0x9E00 and 0x9E0C + 4 - 0x8188 == 0x1C88, "смещения b.w: +0x8178 / -0x8188 корректны")

# --- 4. оригинал на месте врезки
rep(D[foff(0x1C84):foff(0x1C84)+4] == bytes.fromhex("04480068"), "оригинал @0x1c84 == 04480068 (ldr;ldr)")
rep(struct.unpack_from("<I", D, foff(0x1C98))[0] == 0x1807E66C, "литерал @0x1c98 == 0x1807e66c")
rep(D[foff(0x1C88):foff(0x1C88)+4] == bytes.fromhex("00f00100"), "I2 @0x1c88 == 00f00100 (and r0,r0,#1)")
# семантика: ldr r1,[pc,#8] @0x1c8c тоже читает слот 0x1c98 — проверить, что патч его не трогает
rep(P[foff(0x1C8C):foff(0x1C98)] == D[foff(0x1C8C):foff(0x1C98)], "код 0x1c8c..0x1c98 (второй читатель литерала) нетронут")

# --- 5. diff оригинал vs патч: ровно два диапазона
diffs = [i for i in range(len(D)) if D[i] != P[i]]
r1 = [i for i in diffs if foff(0x1C84) <= i < foff(0x1C84) + 4]
r2 = [i for i in diffs if foff(0x9E00) <= i < foff(0x9E00) + 0x18]
rep(len(diffs) == len(r1) + len(r2) == 25 and len(r1) == 4 and len(r2) == 21,
    f"diff fw: 2 диапазона file {foff(0x1C84):#x}+4 и {foff(0x9E00):#x}+0x18, байт={len(diffs)} (MANIFEST: {MAN['changed_bytes']})")

# --- 6. sys: p1y vs p1x — только внутри GMU-региона; патченный бин встроен побайтно
rep(len(X) == len(Y), f"размеры sys равны ({len(X):#x})")
sd = [i for i in range(len(X)) if X[i] != Y[i]]
GMU_OFF = 0x16FB90
rel = [i - GMU_OFF for i in sd]
ok = all(0 <= r < len(D) for r in rel)
rep(ok and len(sd) == 25, f"diff p1y/p1x: {len(sd)} байт, все внутри [{GMU_OFF:#x}, {GMU_OFF:#x}+{len(D):#x}) = {'; '.join(hex(GMU_OFF+r) for r in sorted(rel))}")
rep(Y[GMU_OFF:GMU_OFF+len(P)] == P, "p1y[0x16fb90:+0xa24c] == a650_gmu.fwt1.bin побайтно")
rep(X[GMU_OFF:GMU_OFF+len(D)] == D, "p1x[0x16fb90:+0xa24c] == оригинал a650_gmu.bin побайтно")
rep(all(X[i] == Y[i] for i in range(len(X)) if not (GMU_OFF <= i < GMU_OFF + len(D))),
    f"вне GMU-региона sys-файлы идентичны (проверено {len(X)-len(D)} байт)")
print(f"  info: GMU-регион кончается {GMU_OFF + len(D):#x}; хвост sys {len(X) - (GMU_OFF + len(D)):#x} байт неизменён")

# --- 7. защитные зоны оригинала нетронуты
def same(a, b):
    fa, fb = foff(a), foff(b)
    return D[fa:fb] == P[fa:fb]
rep(all(v == 0 for v in D[foff(0x9E00):foff(0x9E20)]), "ориг: пещера 0x9e00..0x9e20 — нули")
rep(same(0x9D20, 0x9D60), "патч не трогает защитную зону 0x9d20..0x9d60")
rep(same(0x9C40, 0x9D20) and same(0x9D60, 0x9E00) and same(0x9E20, 0xA800),
    "патч не трогает 0x9c40..0x9d20, 0x9d60..0x9e00, 0x9e20..0xa800")
rep(same(0xA848, 0xA858) and struct.unpack_from("<I", D, foff(0xA848))[0] == 0x10007FDC,
    "данные 0xa848..0xa858 нетронуты (0xa848 == 0x10007fdc)")
# подозрительный эталон: b.w 0x9528 -> 0x9d2a на месте
sw = D[foff(0x9528):foff(0x9528)+4]
got = list(md.disasm(sw, 0x9528, count=1))[0]
rep(got.mnemonic == "b.w" and got.operands[0].imm == 0x9D2A and P[foff(0x9528):foff(0x9528)+4] == sw,
    f"эталон b.w {sw.hex()} @0x9528 -> {got.op_str} нетронут")

# --- 8. независимый xref-скан пропатченного образа (branch-цели / литеральные адреса в 0x9e00..0x9e18)
bt, lt = set(), set()
for lo, hi, d in SEGS:
  
    b = P[lo + d: hi + d + 1]
    i = 0
    while i + 2 <= len(b):
        g = list(md.disasm(b[i:], lo + i, count=1))
        if not g: i += 2; continue
        x = g[0]; i += x.size
        if x.mnemonic.startswith("b") or x.mnemonic in ("cbz", "cbnz"):
            for op in x.operands:
                if op.type == CS_OP_IMM: bt.add(op.imm)
        for op in x.operands:
            if op.type == CS_OP_MEM and op.mem.base == 11 and op.mem.index == 0:
                lt.add(((x.address + 4) & ~3) + op.mem.disp)
intr = set(range(0x9E00, 0x9E18))
rep(not [t for t in bt if t in intr and t != 0x9E00], f"branch-целей внутри трамплина нет (кроме входа 0x9e00): {sorted(hex(t) for t in bt if t in intr)}")
rep(sorted(hex(t) for t in lt if t in intr) == ['0x9e10', '0x9e14'], f"литеральные адреса в трамплине только L1/L2: {sorted(hex(t) for t in lt if t in intr)}")

print("===== OTCHET verify_independent =====")
fails = 0
for st, m in R:
    if st == "FAIL": fails += 1
    print(f"[{st}] {m}")
print(f"ITOGO: {len(R)-fails} PASS, {fails} FAIL")
