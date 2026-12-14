#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_v2a.py — (a) БЛОК D3: побайтовая сверка базы и состава qcpep8250.icb3-b2.

Проверяет:
 1. diff 1216d3ca (signed, установлен на планшете) -> acb46d6f (icb3-b2.signed):
    должен быть РОВНО icb3(9 имён) + GEM + QoS + B2 + PE CheckSum + Security-dir/сертификат.
 2. unsigned-копия icb3-b2 (1EF5962E) == acb46d6f с убранной подписью (тот же контент).
 3. Статус pepargs-патчей (памятные) в 1216d3ca/acb46d6f — уже в файле или нет.
 4. Выпуск qcpep8250.v2a.unsigned.sys (снятие подписи с acb46d6f, пересчёт CheckSum).
"""
import hashlib
import struct
import sys

SRC1216 = r"C:\elish-pc\work\dev\d3-pep\qcpep8250.src1216.sys"          # 1216D3CA signed
SIGNED = r"C:\elish-pc\work\dev\d3-pep\qcpep8250.icb3-b2.signed.sys"     # ACB46D6F signed
UNSIGNED_REF = r"C:\elish-pc\work\dev\d3-pep\qcpep8250.icb3-b2.unsigned.sys"  # 1EF5962E
ORIG = r"C:\elish-pc\work\dev\d3-pep\qcpep8250.orig.sys"                 # 7A245F46
OUT = r"C:\elish-pc\work\dev\d3-pep\qcpep8250.v2a.unsigned.sys"

# 4 группы патчей в памяти (kd из docs/GPU-RUN12, GPU-RUN15) == 12 пунктов icb3-file REPORT §3
PATCHES = [
    (0x17EB8E, bytes.fromhex("32"), bytes.fromhex("35"), "icb3: SH2->SH5"),
    (0x17EB96, bytes.fromhex("33"), bytes.fromhex("34"), "icb3: SH3->SH4"),
    (0x17EBAC, bytes.fromhex("53 4e"), bytes.fromhex("43 4f"), "icb3: SN3->CO3"),
    (0x17EBB2, bytes.fromhex("34"), bytes.fromhex("33"), "icb3: SN4->SN3"),
    (0x17EBB6, bytes.fromhex("38"), bytes.fromhex("36"), "icb3: SN8->SN6"),
    (0x17EBBA, bytes.fromhex("39"), bytes.fromhex("37"), "icb3: SN9->SN7"),
    (0x17EBBE, bytes.fromhex("31 31"), bytes.fromhex("38 00"), "icb3: SN11->SN8"),
    (0x17EBC7, bytes.fromhex("34"), bytes.fromhex("32"), "icb3: SN14->SN12"),
    (0x17EBCF, bytes.fromhex("35"), bytes.fromhex("31"), "icb3: SN15->SN11"),
    (0x1C5BF8, bytes.fromhex("00 00 68 09 00 00 00 00"), bytes.fromhex("00 00 10 09 00 00 00 00"),
     "GEM 0x9680000->0x9100000"),
    (0x1315B8, bytes.fromhex("f3 53 be a9"), bytes.fromhex("c0 03 5f d6"), "QoS ret"),
    (0x12F0B0, bytes.fromhex("88 03 00 34"), bytes.fromhex("1c 00 00 14"), "B2 skip replay"),
]

# pepargs.sh (памятные патчи) — разбирается из файла ниже; формат: "rva_hex <hex-байты...>"


def pe_map(data):
    e_lfanew = struct.unpack_from('<I', data, 0x3c)[0]
    ns = struct.unpack_from('<H', data, e_lfanew + 6)[0]
    so = struct.unpack_from('<H', data, e_lfanew + 20)[0]
    opt = e_lfanew + 24
    assert struct.unpack_from('<H', data, opt)[0] == 0x20B
    secs = []
    for k in range(ns):
        o = opt + so + 40 * k
        vs, va, rs, ro = struct.unpack_from('<4I', data, o + 8)
        secs.append((va, ro, rs, vs))
    sec_dir = opt + 112 + 4 * 8  # IMAGE_DIRECTORY_ENTRY_SECURITY
    cks_off = opt + 64
    return secs, sec_dir, cks_off


def rva2off(secs, rva, n):
    for va, ro, rs, vs in secs:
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


def runs(data_a, data_b, lo, hi):
    """Непрерывные участки различий a[lo:hi] vs b[lo:hi]."""
    out = []
    i = lo
    while i < hi:
        if data_a[i] != data_b[i]:
            j = i
            while j < hi and data_a[j] != data_b[j]:
                j += 1
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


def main():
    src = open(SRC1216, 'rb').read()
    sgn = open(SIGNED, 'rb').read()
    ref = open(UNSIGNED_REF, 'rb').read()
    orig = open(ORIG, 'rb').read()
    print(f"src1216 : {len(src):#x} sha1 {sha1(src)}")
    print(f"signed  : {len(sgn):#x} sha1 {sha1(sgn)}")
    print(f"uns.ref : {len(ref):#x} sha1 {sha1(ref)}")
    print(f"orig    : {len(orig):#x} sha1 {sha1(orig)}")

    secs_s, secdir_s, cks_s = pe_map(src)
    secs_g, secdir_g, cks_g = pe_map(sgn)
    secs_r, secdir_r, cks_r = pe_map(ref)

    cert_off_s, cert_sz_s = struct.unpack_from('<II', src, secdir_s)
    cert_off_g, cert_sz_g = struct.unpack_from('<II', sgn, secdir_g)
    cert_off_r, cert_sz_r = struct.unpack_from('<II', ref, secdir_r)
    print(f"\nSecurity dir: src1216 off={cert_off_s:#x} sz={cert_sz_s:#x}; "
          f"icb3-b2 off={cert_off_g:#x} sz={cert_sz_g:#x}; unsigned-ref off={cert_off_r:#x} sz={cert_sz_r:#x}")
    print(f"CheckSum поля: src1216@{cks_s:#x}={struct.unpack_from('<I', src, cks_s)[0]:#x}; "
          f"signed@{cks_g:#x}={struct.unpack_from('<I', sgn, cks_g)[0]:#x}; "
          f"ref@{cks_r:#x}={struct.unpack_from('<I', ref, cks_r)[0]:#x}")

    # ---------- 1. diff src1216 -> signed, общий префикс до начала сертификатов ----------
    prefix = min(cert_off_s, cert_off_g)
    rr = runs(src, sgn, 0, prefix)
    print(f"\n== 1. DIFF src1216 -> icb3-b2.signed, префикс 0..{prefix:#x}: {len(rr)} участков ==")
    expected_offs = {}
    for rva, old, new, desc in PATCHES:
        off = rva2off(secs_s, rva, len(old))
        assert off is not None, f"RVA {rva:#x} вне raw"
        expected_offs[off] = (rva, old, new, desc)

    ok_all = True
    covered = set()
    for a, b in rr:
        # какой патч(и) покрывает участок
        hits = []
        for off, (rva, old, new, desc) in expected_offs.items():
            if off < b and off + len(old) > a:
                hits.append((off, rva, old, new, desc))
        if a <= cks_s < b:
            hits.append(("checksum",))
        if a < secdir_s + 8 and b > secdir_s:
            hits.append(("secdir",))
        label = "; ".join(
            h[0] if isinstance(h[0], str) else f"{h[4]} [{h[1]:#x}]" for h in hits) or "НЕИЗВЕСТНО"
        print(f"  {a:#010x}..{b:#010x} ({b - a} байт): {label}")
        if not hits:
            ok_all = False
        for h in hits:
            if not isinstance(h[0], str):
                covered.add(h[0])

    missing = set(expected_offs) - covered
    for off in sorted(missing):
        rva, old, new, desc = expected_offs[off]
        print(f"  ПРОПУЩЕН патч {desc} RVA {rva:#x} off {off:#x}")
        ok_all = False

    # точная сверка байт патчей в обоих файлах
    print("\n== 1a. Байты патчей в src1216 (было) и icb3-b2.signed (стало) ==")
    for rva, old, new, desc in PATCHES:
        off = rva2off(secs_s, rva, len(old))
        b_s = src[off:off + len(old)]
        b_g = sgn[off:off + len(new)]
        st = "OK" if (b_s == old and b_g == new) else "ОШИБКА"
        if st != "OK":
            ok_all = False
        print(f"  {st} {desc:24s} RVA {rva:#x} off {off:#x}: {b_s.hex(' ')} -> {b_g.hex(' ')}")

    # ---------- 2. signed vs unsigned-ref ----------
    prefix2 = min(cert_off_g, len(ref))
    rr2 = runs(sgn, ref, 0, prefix2)
    print(f"\n== 2. DIFF icb3-b2.signed -> unsigned-ref (1EF5962E), префикс 0..{prefix2:#x}: {len(rr2)} участков ==")
    ok2 = True
    for a, b in rr2:
        covers_cks = a <= cks_g < b
        covers_sec = a < secdir_g + 8 and b > secdir_g
        tag = []
        if covers_cks:
            tag.append("CheckSum")
        if covers_sec:
            tag.append("Security-dir")
        if not tag:
            ok2 = False
        print(f"  {a:#010x}..{b:#010x} ({b - a} байт): {'+'.join(tag) if tag else 'НЕИЗВЕСТНО'}")

    # хвосты: сертификаты
    print(f"  хвост signed  : {cert_off_g:#x}..{len(sgn):#x} ({len(sgn) - cert_off_g} байт серт)")
    print(f"  хвост unsigned: файл обрезан на {len(ref):#x} (= cert_off_ref {cert_off_r:#x})")

    # ---------- 3. pepargs: уже в файле? (разбор pepargs.sh) ----------
    import re
    sh = open(r"C:\elish-pc\data\xe\elish-pep\pepargs.sh", encoding="utf-8").read()
    tokens = re.findall(r'"([^"]*)"', sh)
    print("\n== 3. pepargs-патчи (памятные): статус в orig / src1216 / icb3-b2 ==")
    for tok in tokens:
        parts = tok.split()
        if not parts:
            continue
        if parts[0].startswith("!"):
            print(f"  [{tok}] — не RVA qcpep, пропущено")
            continue
        try:
            rva = int(parts[0], 16)
        except ValueError:
            print(f"  [{tok}] — не разобрано")
            continue
        # каждое hex-слово (8 символов) = dword в формате kd `ed` -> байты LE
        words = parts[1:]
        expect = b"".join(struct.pack('<I', int(w, 16)) for w in words)
        row = []
        for name, blob in (("orig", orig), ("src1216", src), ("icb3b2", sgn)):
            secs_x, _, _ = pe_map(blob)
            off = rva2off(secs_x, rva, len(expect))
            if off is None:
                row.append(f"{name}=нет-raw")
                continue
            cur = blob[off:off + len(expect)]
            row.append(f"{name}={'В ФАЙЛЕ' if cur == expect else 'НЕТ:' + cur.hex()}")
        print(f"  RVA {rva:#08x} ({len(expect)} байт): " + "  ".join(row))

    # ---------- 4. выпуск v2a: снять подпись с acb46d6f ----------
    print("\n== 4. Выпуск qcpep8250.v2a.unsigned.sys (снятие подписи с acb46d6f) ==")
    data = bytearray(sgn)
    cert_off, cert_sz = struct.unpack_from('<II', data, secdir_g)
    print(f"  сертификат icb3-b2: off {cert_off:#x} sz {cert_sz:#x} (конец файла {len(data):#x})")
    if cert_off + cert_sz != len(data):
        print(f"  внимание: конец серта {cert_off + cert_sz:#x} != размер файла {len(data):#x}")
    struct.pack_into('<II', data, secdir_g, 0, 0)
    del data[cert_off:]
    cks, cks_off = pe_checksum(bytes(data))
    struct.pack_into('<I', data, cks_off, cks)
    print(f"  после обрезки: {len(data):#x} байт; CheckSum пересчитан = {cks:#x} (@{cks_off:#x})")
    open(OUT, 'wb').write(bytes(data))
    print(f"  выгружено: {OUT}")
    print(f"  SHA1 v2a = {sha1(bytes(data))}")
    print(f"  SHA1 uns.ref (icb3-file) = {sha1(ref)}  -> {'СОВПАДАЕТ' if bytes(data) == ref else 'РАЗЛИЧАЕТСЯ'}")
    if bytes(data) != ref:
        rr3 = runs(bytes(data), ref, 0, min(len(data), len(ref)))
        print(f"  участков различий v2a vs uns.ref: {len(rr3)}")
        for a, b in rr3[:20]:
            print(f"    {a:#x}..{b:#x}")

    print("\n== ИТОГ ==")
    print(f"  diff 1216d3ca->acb46d6f == ровно 4 группы патчей + CheckSum + Security-dir/серт: {'ДА' if ok_all else 'НЕТ'}")
    print(f"  signed/unsigned-ref контент совпадает (кроме CheckSum/Security-dir): {'ДА' if ok2 else 'НЕТ'}")
    return 0 if (ok_all and ok2) else 1


if __name__ == '__main__':
    sys.exit(main())
