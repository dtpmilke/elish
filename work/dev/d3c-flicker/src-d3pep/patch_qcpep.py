#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
patch_qcpep.py — внесение live-патча icb3 + GEM + QoS ret + B2 в файл qcpep8250.sys.

Исходник : qcpep8250.src.sys (signed, sha1 1216D3CA2B8ABAF065079C6F3CFB5E0F239CE965)
Результат: qcpep8250.icb3-b2.unsigned.sys — без подписи (Security dir обнулён, хвост
           сертификата обрезан), CheckSum PE пересчитан. Подпись накладывает координатор.

Патчи (RVA от базы модуля = команды kd из docs/GPU-RUN12-2026-11-04.md:29-31,
docs/GPU-RUN15-2026-11-04.md:4-5):
  eb +0x17eb8e 35 ... — ремап имён BCM (icb3), .rdata
  eq +0x1c5bf8 0x9100000 — GEM base (было 0x9680000), .data (в файле присутствует!)
  ed +0x1315b8 d65f03c0 — QoS: ret вместо пролога, .text
  ed +0x12f0b0 1400001c — B2: b 0x12f120 вместо cbz, .text
"""
import struct
import sys

SRC = r"C:\elish-pc\work\dev\qcpep-icb\qcpep8250.src.sys"
OUT = r"C:\elish-pc\work\dev\qcpep-icb\qcpep8250.icb3-b2.unsigned.sys"

# (rva, было_hex, стало_hex, описание)
PATCHES = [
    (0x17EB8E, "32",    "35",    "icb3: SH2->SH5 (имя в пуле BCM)"),
    (0x17EB96, "33",    "34",    "icb3: SH3->SH4"),
    (0x17EBAC, "53 4e", "43 4f", "icb3: SN3->CO3"),
    (0x17EBB2, "34",    "33",    "icb3: SN4->SN3"),
    (0x17EBB6, "38",    "36",    "icb3: SN8->SN6"),
    (0x17EBBA, "39",    "37",    "icb3: SN9->SN7"),
    (0x17EBBE, "31 31", "38 00", "icb3: SN11->SN8"),
    (0x17EBC7, "34",    "32",    "icb3: SN14->SN12"),
    (0x17EBCF, "35",    "31",    "icb3: SN15->SN11"),
    (0x1C5BF8, "00 00 68 09 00 00 00 00", "00 00 10 09 00 00 00 00",
     "GEM base 0x9680000 -> 0x9100000 (eq, qword LE)"),
    (0x1315B8, "f3 53 be a9", "c0 03 5f d6",
     "QoS ret: stp x19,x20,... -> ret (d65f03c0)"),
    (0x12F0B0, "88 03 00 34", "1c 00 00 14",
     "B2: cbz w0,... -> b 0x12f120 (1400001c)"),
]


def pe_map(data):
    """(sec_rva, sec_rawptr, sec_rawsize) для секций + смещение Security-записи."""
    e_lfanew = struct.unpack_from('<I', data, 0x3c)[0]
    ns = struct.unpack_from('<H', data, e_lfanew + 6)[0]
    so = struct.unpack_from('<H', data, e_lfanew + 20)[0]
    opt = e_lfanew + 24
    magic = struct.unpack_from('<H', data, opt)[0]
    assert magic == 0x20B, f"не PE32+ (magic={magic:#x})"
    secs = []
    for k in range(ns):
        o = opt + so + 40 * k
        # +8: VirtualSize, VirtualAddress, SizeOfRawData, PointerToRawData
        vs, va, rs, ro = struct.unpack_from('<4I', data, o + 8)
        secs.append((va, ro, rs))
    ndirs = struct.unpack_from('<I', data, opt + 108)[0]
    sec_dir = opt + 112 + 4 * 8          # IMAGE_DIRECTORY_ENTRY_SECURITY
    return secs, sec_dir, ndirs


def rva2off(secs, rva, n):
    for va, ro, rs in secs:
        if va <= rva and (rva - va) + n <= rs:
            return ro + (rva - va)
    return None


def checksum(data):
    """PE checksum (sum 16-битных слов с переносом + длина; поле CheckSum = 0)."""
    e_lfanew = struct.unpack_from('<I', data, 0x3c)[0]
    opt = e_lfanew + 24
    cks_off = opt + 64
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


def main():
    data = bytearray(open(SRC, 'rb').read())
    print(f"исходник: {SRC}  размер {len(data)}")
    secs, sec_dir, ndirs = pe_map(data)
    print(f"секций: {len(secs)}, Security dir: file-off записи {sec_dir:#x}, ndirs={ndirs}")

    ok = True
    for rva, old_h, new_h, desc in PATCHES:
        old, new = bytes.fromhex(old_h), bytes.fromhex(new_h)
        assert len(old) == len(new), desc
        off = rva2off(secs, rva, len(old))
        if off is None:
            print(f"ОШИБКА: RVA {rva:#x} вне raw-данных секций — {desc}")
            ok = False
            continue
        cur = bytes(data[off:off + len(old)])
        if cur != old:
            print(f"ОШИБКА: RVA {rva:#x} off {off:#x}: в файле {cur.hex(' ')}, ожидалось {old.hex(' ')} — {desc}")
            ok = False
            continue
        data[off:off + len(new)] = new
        print(f"ок: RVA {rva:#x} -> off {off:#x}  {old.hex(' ')} => {new.hex(' ')}  ({desc})")
    if not ok:
        sys.exit(1)

    # Security Directory: VirtualAddress — это ФАЙЛОВОЕ смещение сертификата
    cert_off, cert_sz = struct.unpack_from('<II', data, sec_dir)
    print(f"сертификат: file-off {cert_off:#x} size {cert_sz:#x} (0x{cert_off}..0x{cert_off + cert_sz:x})")
    struct.pack_into('<II', data, sec_dir, 0, 0)   # обнуляем запись каталога
    print(f"Security Directory обнулён (file-off {sec_dir:#x})")
    if cert_off + cert_sz != len(data):
        print(f"примечание: хвост файла {len(data):#x} != конец серта {cert_off + cert_sz:#x}")
    del data[cert_off:]                            # обрезаем файл до начала сертификата
    print(f"после обрезки: {len(data)} байт ({len(data):#x})")

    cks, cks_off = checksum(bytes(data))
    struct.pack_into('<I', data, cks_off, cks)
    print(f"CheckSum = {cks:#x} (поле по file-off {cks_off:#x})")

    open(OUT, 'wb').write(data)
    import hashlib
    h = hashlib.sha1(data).hexdigest().upper()
    print(f"\nвыход: {OUT}")
    print(f"размер: {len(data)} ({len(data):#x})")
    print(f"SHA1:   {h}")


if __name__ == '__main__':
    main()
