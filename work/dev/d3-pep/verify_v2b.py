#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_v2b.py — контроль v2a -> v2b: только блобы config + PE CheckSum."""
import hashlib
import struct
import sys

HERE = r"C:\elish-pc\work\dev\d3-pep"
A = HERE + r"\qcpep8250.v2a.unsigned.sys"
B = HERE + r"\qcpep8250.v2b.unsigned.sys"

EXPECTED = {  # RVA -> (kona-поле, стало)
    0x171690: ("config_ctl_val", 0x20485699),
    0x171694: ("config_ctl_hi_val", 0x00002261),
    0x171698: ("config_ctl_hi1_val", 0x329A699C),
    0x1716A0: ("test_ctl_val", 0x00000000),
    0x1716A4: ("test_ctl_hi_val", 0x00000000),
    0x1716A8: ("test_ctl_hi1_val", 0x00000000),
    0x1716B0: ("user_ctl_val", 0x00000000),
    0x1716B4: ("user_ctl_hi_val", 0x00000805),
    0x1716B8: ("user_ctl_hi1_val", 0x00000000),
    0x170590: ("config_ctl_val", 0x08200920),
    0x170594: ("config_ctl_hi_val", 0x05002015),
    0x170598: ("config_ctl_hi1_val", 0x00000000),
    0x1705A0: ("test_ctl_val", 0x00000000),
    0x1705A4: ("test_ctl_hi_val", 0x00000000),
    0x1705A8: ("test_ctl_hi1_val", 0x00000000),
    0x1705B0: ("user_ctl_val", 0x00000100),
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
print(f"v2a {len(a):#x} sha1 {sha1(a)}")
print(f"v2b {len(b):#x} sha1 {sha1(b)}")
assert len(a) == len(b), "размеры отличаются"

secs, cks_off = pe_map(a)

# 1) участки различий
print("\n== DIFF v2a -> v2b ==")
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
    # сопоставление с ожидаемыми RVA
    tags = []
    for rva, (f, val) in EXPECTED.items():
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

missing = set(EXPECTED) - covered
for rva in sorted(missing):
    off = rva2off(secs, rva, 4)
    va = struct.unpack_from('<I', a, off)[0]
    vb = struct.unpack_from('<I', b, off)[0]
    if va == EXPECTED[rva][1] and vb == EXPECTED[rva][1]:
        print(f"  = ОК (уже было kona-значение, диффа нет) {EXPECTED[rva][0]} RVA {rva:#x}")
    else:
        print(f"  ПРОПУЩЕН {EXPECTED[rva][0]} RVA {rva:#x} (a={va:#x} b={vb:#x})")
        ok = False

# 2) значения в v2b
print("\n== Значения в v2b ==")
for rva, (f, val) in sorted(EXPECTED.items()):
    off = rva2off(secs, rva, 4)
    cur = struct.unpack_from('<I', b, off)[0]
    st = "OK" if cur == val else "ОШИБКА"
    if cur != val:
        ok = False
    print(f"  {st} {f:22s} RVA {rva:#x} = {cur:#010x} (ждём {val:#010x})")

# 3) CheckSum
cks, _ = pe_checksum(b)
field = struct.unpack_from('<I', b, cks_off)[0]
print(f"\n== CheckSum == поле {field:#x}, пересчёт {cks:#x} -> {'OK' if field == cks else 'ОШИБКА'}")
if field != cks:
    ok = False

# 4) ничего не тронуто вне блобов: gpll-записи (flags) и L/alpha cam_cc_pll2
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
