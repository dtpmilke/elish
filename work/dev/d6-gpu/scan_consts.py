#!/usr/bin/env python3
"""D6: поиск констант обёртки SQE в коде/литералах и инструкций чтения буфера с +0/+4/+8/+16."""
import struct, sys

D = open('qcdxkm8250.v2m-cm3reset.unsigned.sys', 'rb').read()
pe = struct.unpack_from('<I', D, 0x3c)[0]
ns = struct.unpack_from('<H', D, pe + 6)[0]
so = struct.unpack_from('<H', D, pe + 20)[0]
SECS = []
for k in range(ns):
    name, vs, va, rs, ra = struct.unpack_from('<8sIIII', D, pe + 24 + so + 40 * k)
    SECS.append((name.rstrip(b'\0').decode(), vs, va, rs, ra))

def rva_of(foff):
    for name, vs, va, rs, ra in SECS:
        if ra <= foff < ra + rs:
            return name, va + foff - ra
    return '?', None

for val, label in (
    (0x016dc079, 'wr-ver 0x71'),
    (0x016dc057, 'img-ver 0x71'),
    (0x010026de, 'wr-len 0x71'),
    (0x01001e84, 'img-len 0x71'),
    (0x016dd093, 'a650 ver'),
    (0x016ee206, 'wr-ver 0x57'),
    (0x01001f3d, 'wr-len 0x57'),
):
    b = struct.pack('<I', val)
    start = 0
    hits = []
    while True:
        k = D.find(b, start)
        if k < 0:
            break
        n, r = rva_of(k)
        hits.append((k, n, r))
        start = k + 1
    print('%-14s %08x: %d вхождений' % (label, val, len(hits)))
    for k, n, r in hits[:10]:
        print('    файл %#x -> %s %s' % (k, n, hex(r) if r else ''))
