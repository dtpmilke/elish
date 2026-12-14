#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_v2bmin.py — контроль v2a -> v2b-min:
  1) diff v2a->v2b-min: только 5 dword ненулевых полей kona + PE CheckSum;
  2) все остальные поля блобов = прежние значения (как в v2a);
  3) PE CheckSum == pefile.generate_checksum() и == пересчёту вручную;
  4) gpll-флаги и L/alpha cam_cc_pll2 не тронуты.
"""
import hashlib
import struct
import sys

import pefile

HERE = r"C:\elish-pc\work\dev\d3-pep"
A = HERE + r"\qcpep8250.v2a.unsigned.sys"
B = HERE + r"\qcpep8250.v2b-min.unsigned.sys"

# поля, которые kona задаёт ненулевыми (min-правило) — единственные допустимые диффы
EXPECT_CHANGED = {  # RVA -> (kona-поле, стало)
    0x171694: ("config_ctl_hi_val", 0x00002261),   # Lucid
    0x171698: ("config_ctl_hi1_val", 0x329A699C),  # Lucid
    0x170590: ("config_ctl_val", 0x08200920),      # Zonda v2
    0x170594: ("config_ctl_hi_val", 0x05002015),   # Zonda v2
    0x1705B0: ("user_ctl_val", 0x00000100),        # Zonda v2
}
# поля, записанные gen'ом без изменений значения (kona ненулевое, но уже равно)
EXPECT_SAME = {
    0x171690: ("config_ctl_val", 0x20485699),      # Lucid
    0x1716B4: ("user_ctl_hi_val", 0x00000805),     # Lucid
}
# поля, которые kona НЕ задаёт (=0) или задаёт неединообразно — должны быть прежними
EXPECT_UNTOUCHED = {
    0x1716A0: ("test_ctl_val", 0x00000000),
    0x1716A4: ("test_ctl_hi_val", 0x00000002),
    0x1716A8: ("test_ctl_hi1_val", 0x00000020),
    0x1716B0: ("user_ctl_val", 0x00000000),        # kona: разный per PLL -> не пишем
    0x1716B8: ("user_ctl_hi1_val", 0x000000d0),
    0x170598: ("config_ctl_hi1_val", 0x04300142),
    0x1705A0: ("test_ctl_val", 0x04000400),
    0x1705A4: ("test_ctl_hi_val", 0x00004000),
    0x1705A8: ("test_ctl_hi1_val", 0x00000000),
    0x1705B4: ("user_ctl_hi_val", 0x00000000),
    0x1705B8: ("user_ctl_hi1_val", 0x00000000),
}


def pe_map(data):
    e_lfanew = struct.unpack_from('<I', data, 0x3c)[0]
    ns = struct.unpack_from('<H', data, e_lfanew + 6)[0]
    so = struct.unpack_from('<H', data, e_lfanew + 20)[0]
    opt = e_lfanew + 24
    secs = []
    for k in range(ns):
        o = opt + so + 40 * k
        vs, va, rs, ro = struct.unpack_from('<4I', data, o + 8)
        secs.append((va, ro, rs))
    return secs, opt + 64


def rva2off(secs, rva, n=4):
    for va, ro, rs in secs:
        if va <= rva and (rva - va) + n <= rs:
            return ro + (rva - va)
    return None


def sha1(b):
    return hashlib.sha1(b).hexdigest().upper()


def pe_checksum(data):
    e_lfanew = struct.unpack_from('<I', data, 0x3c)[0]
    cks_off = e_lfanew + 24 + 64
    d = bytearray(data)
    struct.pack_into('<I', d, cks_off, 0)
    if len(d) % 2:
        d += b'\x00'
    s = 0
    for i in range(0, len(d), 2):
        s += (d[i] | (d[i + 1] << 8))
        s = (s & 0xFFFF) + (s >> 16)
    s = (s & 0xFFFF) + (s >> 16)
    return s + len(data), cks_off


a = open(A, 'rb').read()
b = open(B, 'rb').read()
print(f"v2a     {len(a):#x} sha1 {sha1(a)}")
print(f"v2b-min {len(b):#x} sha1 {sha1(b)}")
assert len(a) == len(b), "размеры отличаются"

secs, cks_off = pe_map(a)

# 1) участки различий
print("\n== DIFF v2a -> v2b-min ==")
runs = []
i = 0
while i < len(a):
    if a[i] != b[i]:
        j = i
        while j < len(a) and a[j] != b[j]:
            j += 1
        runs.append((i, j))
        i = j
    else:
        i += 1
ok = True
covered = set()
for s, e in runs:
    tags = []
    for rva, (f, val) in EXPECT_CHANGED.items():
        off = rva2off(secs, rva, 4)
        if off is not None and off < e and off + 4 > s:
            tags.append(f"{f}[{rva:#x}]")
            covered.add(rva)
    if s <= cks_off < e:
        tags.append("CheckSum")
    if not tags:
        tags.append("НЕИЗВЕСТНО")
        ok = False
    print(f"  file {s:#x}..{e:#x} ({e - s} байт): {'; '.join(tags)}")

missing = set(EXPECT_CHANGED) - covered
for rva in sorted(missing):
    off = rva2off(secs, rva, 4)
    va = struct.unpack_from('<I', a, off)[0]
    vb = struct.unpack_from('<I', b, off)[0]
    print(f"  ПРОПУЩЕН {EXPECT_CHANGED[rva][0]} RVA {rva:#x} (a={va:#x} b={vb:#x})")
    ok = False

# 2) значения в v2b-min
print("\n== Значения в v2b-min (изменённые поля) ==")
for rva, (f, val) in sorted(EXPECT_CHANGED.items()):
    off = rva2off(secs, rva, 4)
    cur = struct.unpack_from('<I', b, off)[0]
    st = "OK" if cur == val else "ОШИБКА"
    if cur != val:
        ok = False
    print(f"  {st} {f:22s} RVA {rva:#x} = {cur:#010x} (ждём {val:#010x})")

print("\n== Значения в v2b-min (kona ненулевые, но уже равны) ==")
for rva, (f, val) in sorted(EXPECT_SAME.items()):
    off = rva2off(secs, rva, 4)
    cur = struct.unpack_from('<I', b, off)[0]
    old = struct.unpack_from('<I', a, off)[0]
    st = "OK" if cur == val == old else "ОШИБКА"
    if not (cur == val == old):
        ok = False
    print(f"  {st} {f:22s} RVA {rva:#x} = {cur:#010x} (равно v2a и kona)")

print("\n== Поля вне min-правила: прежние значения (v2a == v2b-min) ==")
for rva, (f, val) in sorted(EXPECT_UNTOUCHED.items()):
    off = rva2off(secs, rva, 4)
    va = struct.unpack_from('<I', a, off)[0]
    vb = struct.unpack_from('<I', b, off)[0]
    st = "OK" if va == vb == val else "ОШИБКА"
    if not (va == vb == val):
        ok = False
    print(f"  {st} {f:22s} RVA {rva:#x} = {vb:#010x} (v2a={va:#010x}, ждём прежнее {val:#010x})")

# 3) CheckSum
print("\n== CheckSum ==")
field = struct.unpack_from('<I', b, cks_off)[0]
man, _ = pe_checksum(b)
pe = pefile.PE(data=bytes(b))
gen = pe.generate_checksum()
print(f"  поле файла      = {field:#x}")
print(f"  ручной пересчёт = {man:#x}")
print(f"  pefile.generate_checksum() = {gen:#x}")
st = "OK" if field == man == gen else "ОШИБКА"
if not (field == man == gen):
    ok = False
print(f"  {st} (поле == пересчёт == pefile)")

# 4) ничего не тронуто вне блобов
print("\n== Контроль «не тронуто» ==")
for rva, label in ((0x19b098, "gpll0 flags (Source+8)"), (0x189b98, "gpll7 flags"),
                   (0x197698, "gpll9 flags"), (0x16fd8c, "cam_cc_pll2 rec L (+0x1c)"),
                   (0x16fd90, "cam_cc_pll2 rec alpha (+0x20)")):
    off = rva2off(secs, rva, 4)
    va = struct.unpack_from('<I', a, off)[0]
    vb = struct.unpack_from('<I', b, off)[0]
    st = "OK (не тронуто)" if va == vb else "ИЗМЕНЕНО!"
    if va != vb:
        ok = False
    print(f"  {st} {label}: {va:#x}")

print("\n== ИТОГ ==", "ДА" if ok else "НЕТ")
sys.exit(0 if ok else 1)
