#!/usr/bin/env python3
"""qcwlan6800sc81.sys: вендорский WHQL -> unsigned-патч авторизации (эталон a89170aa).

Правка кода: 0x1417f0 a5->1c, 0x1417f3 35->14 (VA 0x1401423f0 cbnz->b).
Подпись снимается: security directory обнуляется, файл усекается до RVA блоба,
PE checksum пересчитывается. Только stdlib.
"""
import argparse
import hashlib
import struct
import sys

ORIG_SHA1 = "6f1f2f18eaebf69be6da7717ea1fbd7e482b0ce3"
OUT_SHA1 = "a89170aa3c6b81816caee4f280735e40dc3063f8"
EDITS = [(0x1417F0, 0xA5, 0x1C), (0x1417F3, 0x35, 0x14)]
SECDIR_RVA = 0x2ADE00
SECDIR_SIZE = 0x5518


def sha1(b: bytes) -> str:
    return hashlib.sha1(b).hexdigest()


def die(msg: str):
    print(f"ОШИБКА: {msg}", file=sys.stderr)
    sys.exit(1)


def pe_checksum(data: bytes, csum_off: int) -> int:
    buf = bytearray(data)
    buf[csum_off:csum_off + 4] = b"\0\0\0\0"
    s = 0
    n = len(buf)
    for i in range(0, n - 1, 2):
        s += buf[i] | (buf[i + 1] << 8)
        if s > 0xFFFFFFFF:
            s = (s & 0xFFFF) + (s >> 16)
    if n & 1:
        s += buf[-1]
    s = (s & 0xFFFF) + (s >> 16)
    s = (s & 0xFFFF) + (s >> 16)
    return (s + n) & 0xFFFFFFFF


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--orig", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ref", help="эталон для побайтной сверки (необязательно)")
    args = ap.parse_args()

    data = bytearray(open(args.orig, "rb").read())
    h = sha1(data)
    print(f"вход: {len(data)} Б sha1 {h}")
    if h != ORIG_SHA1:
        die(f"sha1 входа {h} != ожидаемый {ORIG_SHA1}")

    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_off:pe_off + 4] != b"PE\0\0":
        die("нет сигнатуры PE")
    if struct.unpack_from("<H", data, pe_off + 0x18)[0] != 0x20B:
        die("ожидается PE32+")
    csum_off = pe_off + 0x58
    sec_off = pe_off + 0xA8
    rva, size = struct.unpack_from("<II", data, sec_off)
    if (rva, size) != (SECDIR_RVA, SECDIR_SIZE):
        die(f"security directory {rva:#x}/{size:#x} != {SECDIR_RVA:#x}/{SECDIR_SIZE:#x}")
    if rva + size != len(data):
        die("блоб подписи не в конце файла")

    data[sec_off:sec_off + 8] = b"\0" * 8
    del data[rva:]
    print(f"подпись снята: {len(data)} Б sha1 {sha1(data)}")

    for off, old, new in EDITS:
        if data[off] != old:
            die(f"байт {off:#x}: {data[off]:#04x} != ожидаемый {old:#04x}")
        data[off] = new
    print(f"код: {len(EDITS)} правки применены sha1 {sha1(data)}")

    csum = pe_checksum(bytes(data), csum_off)
    struct.pack_into("<I", data, csum_off, csum)
    print(f"PE checksum: {csum:#010x}")

    out = bytes(data)
    h = sha1(out)
    if h != OUT_SHA1:
        die(f"sha1 выхода {h} != эталон {OUT_SHA1}")
    if args.ref:
        ref = open(args.ref, "rb").read()
        if ref != out:
            diff = [i for i in range(min(len(ref), len(out))) if ref[i] != out[i]]
            die(f"побайтное расхождение с эталоном: {len(diff)} Б, первые {diff[:8]}")
        print("побайтно == эталон")
    with open(args.out, "wb") as f:
        f.write(out)
    print(f"выход: {args.out} {len(out)} Б sha1 {h} — ПРИНЯТО")


if __name__ == "__main__":
    main()
