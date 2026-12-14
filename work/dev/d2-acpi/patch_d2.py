#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# D2 acpi-qup: бинарный патч DSDT (стиль data\xe\elish-acpi\patch_v7f.py).
# Добавляет в начало TermList указанного Device(имя) объект Name(_STA, Zero),
# т.е. AML-байты 08 5F 53 54 41 00 (NameOp '_STA' ZeroOp).
# PkgLength самого Device и всех вмещающих пакетов (Scope/Device/Method)
# увеличивается на 6 без изменения размера кодировки; затем длина таблицы (offset 4)
# и контрольная сумма (offset 9).
#
# Использование:
#   python patch_d2.py <src.aml> <dst.aml> DEV1 [DEV2 ...]
# Пример:
#   python patch_d2.py base-DSDT.aml d2-p1-DSDT.aml UR20 I2C8
import struct, sys

STA = bytes([0x08, 0x5F, 0x53, 0x54, 0x41, 0x00])  # Name(_STA, Zero)
DELTA = len(STA)


def rd_pl(d, i):
    """PkgLength: значение и размер кодировки."""
    b0 = d[i]
    n = b0 >> 6
    if n == 0:
        return b0 & 0x3F, 1
    v = b0 & 0x0F
    for k in range(n):
        v |= d[i + 1 + k] << (4 + 8 * k)
    return v, n + 1


def wr_pl(d, i, v, sz):
    """Обновить PkgLength на месте (кодировка той же длины)."""
    if sz == 1:
        assert v < 0x40, (v, sz)
        d[i] = v
        return
    assert v < (1 << (4 + 8 * (sz - 1))), (v, sz)
    d[i] = ((sz - 1) << 6) | (v & 0xF)
    for k in range(sz - 1):
        d[i + 1 + k] = (v >> (4 + 8 * k)) & 0xFF


def find_dev(d, name4):
    """DeviceOp 0x5B 0x82, PkgLength, NameSeg == name4. Единственное вхождение."""
    hits = []
    for i in range(len(d) - 8):
        if d[i] == 0x5B and d[i + 1] == 0x82:
            try:
                v, sz = rd_pl(d, i + 2)
            except Exception:
                continue
            if d[i + 2 + sz:i + 2 + sz + 4] == name4:
                hits.append((i, v, sz))
    assert len(hits) == 1, (name4, [hex(h[0]) for h in hits])
    return hits[0]


def valid_name(d, off):
    """True, если с off идёт корректный NameString (NameSeg / \\-префикс / Dual / Multi)."""
    def seg(o):
        if o + 4 > len(d):
            return False
        c = d[o:o + 4]
        if not (0x41 <= c[0] <= 0x5A or c[0] == 0x5F):
            return False
        return all((0x41 <= x <= 0x5A or 0x30 <= x <= 0x39 or x == 0x5F) for x in c)

    p = off
    if p < len(d) and d[p] in (0x5C, 0x5E):   # RootChar / ParentPrefix
        p += 1
        if d[p:p + 1] == b'^':
            while d[p:p + 1] == b'^':
                p += 1
    if p < len(d) and d[p] == 0x2E:            # DualNamePrefix
        return seg(p + 1) and seg(p + 5)
    if p < len(d) and d[p] == 0x2F:            # MultiNamePrefix
        n = d[p + 1]
        return 1 <= n <= 255 and all(seg(p + 2 + 4 * k) for k in range(n))
    return seg(p)


def find_enclosing(d, dev_op, dev_end):
    """Пакеты (Scope 0x10 / Method 0x14 / Device 0x5B82), целиком содержащие Device."""
    enc = []
    p = dev_op - 1
    while p >= 0x24:                      # сразу за 36-байтовым заголовком таблицы
        if d[p] in (0x10, 0x14):
            plo = p + 1
        elif d[p] == 0x5B and d[p + 1] == 0x82:
            plo = p + 2
        else:
            p -= 1
            continue
        try:
            v, sz = rd_pl(d, plo)
        except Exception:
            p -= 1
            continue
        end = plo + v
        name_off = plo + sz
        if (p < dev_op and end >= dev_end and end <= len(d)
                and name_off < end and valid_name(d, name_off)):
            enc.append((p, plo, sz, v, name_off))
        p -= 1
    return enc


def namestr(d, off):
    """Кратко: NameString (для отчёта)."""
    if d[off] in (0x5C, 0x5E):
        return chr(d[off]) + "".join(chr(c) for c in d[off + 1:off + 5])
    return "".join(chr(c) for c in d[off:off + 4])


def patch_dev(d, name4):
    dev_op, dv, dsz = find_dev(d, name4)
    dev_end = dev_op + 2 + dv
    ins = dev_op + 2 + dsz + 4          # сразу за NameSeg, начало TermList
    enc = find_enclosing(d, dev_op, dev_end)
    print("%s: Device @0x%X pkglen=%d(sz=%d); вмещающих: %s" % (
        name4.decode(), dev_op, dv, dsz,
        ", ".join("%s@0x%X" % (namestr(d, e[4]), e[0]) for e in enc) or "НЕТ"))
    # цепочка должна быть ровно Scope(\_SB) -> Device(имя)
    assert len(enc) == 1, (name4, enc)
    assert namestr(d, enc[0][4]) == "\\_SB_", (name4, namestr(d, enc[0][4]))
    # 1) увеличить PkgLength (включающий Scope + сам Device) на DELTA
    wr_pl(d, dev_op + 2, dv + DELTA, dsz)
    _, plo, sz, v, _ = enc[0]
    wr_pl(d, plo, v + DELTA, sz)
    # 2) вставить Name(_STA, Zero)
    d[ins:ins] = STA
    print("   вставлено Name(_STA, Zero) @0x%X, PkgLength +%d" % (ins, DELTA))


def main():
    assert len(sys.argv) >= 4, "usage: patch_d2.py <src.aml> <dst.aml> DEV1 [DEV2 ...]"
    src, dst = sys.argv[1], sys.argv[2]
    names = [n.encode('ascii') for n in sys.argv[3:]]
    d = bytearray(open(src, 'rb').read())
    assert sum(d) & 0xFF == 0, "контрольная сумма исходника неверна"
    for n in names:
        patch_dev(d, n)
    struct.pack_into('<I', d, 4, len(d))
    d[9] = 0
    d[9] = (-sum(d)) & 0xFF
    assert sum(d) & 0xFF == 0
    open(dst, 'wb').write(d)
    print("ok %s len=%d sha1-см.отчёт" % (dst, len(d)))


if __name__ == '__main__':
    main()
