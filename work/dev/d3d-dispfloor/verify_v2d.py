# -*- coding: utf-8 -*-
"""
verify_v2d.py — d3d-dispfloor: сверка qcpep8250.v2d.unsigned.sys против v2a.

Условия ИТОГ ДА:
  1. Размер файлов совпадает (2278400).
  2. Дифф v2a -> v2d: только 2 dword (RVA 0x130ae4, 0x130b1c) + PE CheckSum (0x150..0x153).
  3. По адресам патчей: было b.ls +0x14, стало b.ls +0xC (таргеты 0x130af0 / 0x130b28 =
     существующие проверки «агрегат [x0+0x20]==0 -> пропустить энкодер»).
  4. CheckSum поля == pefile.generate_checksum() для v2d.
  5. Прочие контрольные RVA не тронуты (пул BCM-имён, GEM-поле, QoS, B2).
"""
import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

A = "qcpep8250.v2a.unsigned.sys"
B = "qcpep8250.v2d.unsigned.sys"
IMG = 0x140000000

PATCHES = {0x130AE4: 0x540000A9, 0x130B1C: 0x540000A9}
EXPECT_NEW = {0x130AE4: 0x54000069, 0x130B1C: 0x54000069}

ok = True


def check(cond, msg):
    global ok
    print(("  OK  " if cond else "  FAIL") + " " + msg)
    if not cond:
        ok = False


da = open(A, "rb").read()
db = open(B, "rb").read()
pe = pefile.PE(A)

print("== 1. размеры ==")
check(len(da) == len(db) == 2278400, "размеры: v2a=%d v2d=%d" % (len(da), len(db)))

print("== 2. дифф v2a -> v2d ==")
diffs = []
i = 0
while i < len(da):
    if da[i] != db[i]:
        j = i
        while j < len(da) and da[j] != db[j]:
            j += 1
        diffs.append((i, j))
        i = j
    else:
        i += 1
print("  участков различий: %d" % len(diffs))
for s, e in diffs:
    try:
        rva = pe.get_rva_from_offset(s)
    except Exception:
        rva = None
    print("  file 0x%x..0x%x (rva %s): %s -> %s" % (
        s, e, hex(rva) if rva is not None else "?",
        da[s:e].hex(), db[s:e].hex()))

# ожидаемые участки: 2 dword по 4 байта + CheckSum 4 байта
exp_offs = set()
for rva in PATCHES:
    exp_offs.add(pe.get_offset_from_rva(rva))
exp_offs.add(0x150)
got_offs = set()
for s, e in diffs:
    for o in range(s, e):
        got_offs.add(o)
check(got_offs <= exp_offs and exp_offs <= got_offs | {0x151, 0x152, 0x153},
      "все различия в ожидаемых местах (патчи + CheckSum)")

print("== 3. байты патчей и дизассемблирование ==")
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
for rva, old in PATCHES.items():
    off = pe.get_offset_from_rva(rva)
    w_a = struct.unpack_from("<I", da, off)[0]
    w_b = struct.unpack_from("<I", db, off)[0]
    check(w_a == old, "v2a RVA 0x%x = 0x%08x (ожидалось 0x%08x)" % (rva, w_a, old))
    check(w_b == EXPECT_NEW[rva], "v2d RVA 0x%x = 0x%08x (ожидалось 0x%08x)" % (rva, w_b, EXPECT_NEW[rva]))
    for src, name in ((da, "v2a"), (db, "v2d")):
        for insn in md.disasm(src[off:off + 4], rva + IMG):
            print("    %s 0x%x: %s %s" % (name, rva, insn.mnemonic, insn.op_str))

print("== 4. CheckSum ==")
pe_b = pefile.PE(B)
cs_field = struct.unpack_from("<I", db, 0x150)[0]
cs_gen = pe_b.generate_checksum()
check(cs_field == cs_gen, "поле CheckSum 0x%x == generate_checksum 0x%x" % (cs_field, cs_gen))

print("== 5. контрольные RVA не тронуты ==")
ctl = [
    (0x17EB60, 0x78, "пул BCM-имён"),
    (0x1C5BF8, 8, "GEM-поле (должно остаться 0x9100000)"),
    (0x1315B8, 4, "QoS-ret (должно остаться d65f03c0)"),
    (0x12F0B0, 4, "B2 (должно остаться 1c000014)"),
]
for rva, ln, name in ctl:
    off = pe.get_offset_from_rva(rva)
    check(da[off:off + ln] == db[off:off + ln], "%s @0x%x" % (name, rva))

print()
print("ИТОГ: %s" % ("ДА — все проверки пройдены" if ok else "НЕТ — есть расхождения"))
