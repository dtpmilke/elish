#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only decode of qcdx level-0 ring dumps (same record layout as
data\\xe\\elish-gpu\\tools\\qcdx-ring-decode.py: <QIIIIIIII> 0x28 bytes:
ts, seq, ret, arg1..arg5, err).
Usage: res_ring.py <ring.bin> <module_base_low32_hex>
Writes nothing. Prints records + timestamp deltas.
"""
import struct, sys

path = sys.argv[1]
base = int(sys.argv[2], 16) if len(sys.argv) > 2 else None
d = open(path, 'rb').read()
recs = []
for i in range(len(d) // 0x28):
    ts, seq, ret, a1, a2, a3, a4, a5, err = struct.unpack_from('<QIIIIIIII', d, i * 0x28)
    if ts == 0 and seq == 0 and ret == 0:
        continue
    recs.append((seq, i, ts, ret, err, (a1, a2, a3, a4, a5)))
recs.sort()
print('%s: %d records, %d slots' % (path, len(recs), len(d) // 0x28))
prev_ts = None
for seq, i, ts, ret, err, a in recs:
    rva = (ret - base) & 0xffffffff if base is not None else ret
    delta = '' if prev_ts is None else ' dts=%d' % (ts - prev_ts)
    prev_ts = ts
    print('seq=%-5d slot=%-5d ts=%012x%-14s callerRVA=%06x LOGID=%06x args=%s' %
          (seq, i, ts, delta, rva, err, ' '.join('%x' % x for x in a)))
