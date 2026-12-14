#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Верификация qcpep8250.icb3-b2.unsigned.sys: дифф против исходника, checksum, ожидаемые места."""
import struct
import hashlib

SRC = r"C:\elish-pc\work\dev\qcpep-icb\qcpep8250.src.sys"
OUT = r"C:\elish-pc\work\dev\qcpep-icb\qcpep8250.icb3-b2.unsigned.sys"

src = open(SRC, 'rb').read()
out = open(OUT, 'rb').read()
print(f"src: {len(src)} байт, sha1 {hashlib.sha1(src).hexdigest().upper()}")
print(f"out: {len(out)} байт, sha1 {hashlib.sha1(out).hexdigest().upper()}")
print(f"обрезка хвоста: src[{len(out):#x}..{len(src):#x}] = {len(src)-len(out)} байт (сертификат)")
print(f"  sha1 хвоста: {hashlib.sha1(src[len(out):]).hexdigest().upper()}")

print("\n== Дифф по общему префиксу ==")
n = min(len(src), len(out))
diffs = []
i = 0
while i < n:
    if src[i] != out[i]:
        j = i
        while j < n and src[j] != out[j]:
            j += 1
        diffs.append((i, j))
        i = j
    else:
        i += 1
print(f"участков различий: {len(diffs)}")
for a, b in diffs:
    print(f"  off {a:#x}..{b:#x} ({b-a} байт):")
    print(f"    было : {src[a:b].hex(' ')}")
    print(f"    стало: {out[a:b].hex(' ')}")

print("\n== Проверка checksum через pefile ==")
import pefile
pe = pefile.PE(OUT)
ck_field = pe.OPTIONAL_HEADER.CheckSum
ck_gen = pe.generate_checksum()
print(f"поле CheckSum в файле: {ck_field:#x}")
print(f"generate_checksum()  : {ck_gen:#x}  -> {'OK' if ck_field == ck_gen else 'НЕ СОВПАДАЕТ'}")
sec = pe.OPTIONAL_HEADER.DATA_DIRECTORY[4]
print(f"Security Directory: VA={sec.VirtualAddress:#x} Size={sec.Size:#x} -> {'OK (нул)' if sec.VirtualAddress == 0 and sec.Size == 0 else 'НЕ НУЛЬ'}")

print("\n== Ожидаемые байты патчей в out ==")
EXPECT = [
    (0x17EB8E, "35"), (0x17EB96, "34"), (0x17EBAC, "43 4f"), (0x17EBB2, "33"),
    (0x17EBB6, "36"), (0x17EBBA, "37"), (0x17EBBE, "38 00"), (0x17EBC7, "32"),
    (0x17EBCF, "31"),
    (0x1C5BF8, "00 00 10 09 00 00 00 00"),
    (0x1315B8, "c0 03 5f d6"),
    (0x12F0B0, "1c 00 00 14"),
]
secs = []
e_lfanew = struct.unpack_from('<I', out, 0x3c)[0]
ns = struct.unpack_from('<H', out, e_lfanew + 6)[0]
so = struct.unpack_from('<H', out, e_lfanew + 20)[0]
opt = e_lfanew + 24
for k in range(ns):
    o = opt + so + 40 * k
    vs, va, rs, ro = struct.unpack_from('<4I', out, o + 8)
    secs.append((va, ro, rs))

def rva2off(rva, m):
    for va, ro, rs in secs:
        if va <= rva and (rva - va) + m <= rs:
            return ro + (rva - va)
    return None

allok = True
for rva, hx in EXPECT:
    exp = bytes.fromhex(hx)
    off = rva2off(rva, len(exp))
    got = out[off:off + len(exp)]
    ok = got == exp
    allok &= ok
    print(f"  RVA {rva:#x} off {off:#x}: {got.hex(' ')} {'OK' if ok else '!!!'}")
print(f"итог: {'OK' if allok else 'ЕСТЬ ОШИБКИ'}")

# строка имён целиком
off = rva2off(0x17EB8E, 68)
print(f"\nстрока имён 0x17eb8e в out (68 байт):\n  {out[off:off+68].hex(' ')}")
