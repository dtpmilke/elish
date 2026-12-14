#!/usr/bin/env python3
"""D6: границы образов SQE — хвосты и шапки соседних областей."""
import struct, sys

D = open('qcdxkm8250.v2m-cm3reset.unsigned.sys', 'rb').read()
SQ = open('a650_sqe.fw', 'rb').read()
pe = struct.unpack_from('<I', D, 0x3c)[0]
ns = struct.unpack_from('<H', D, pe + 6)[0]
so = struct.unpack_from('<H', D, pe + 20)[0]
SECS = []
for k in range(ns):
    name, vs, va, rs, ra = struct.unpack_from('<8sIIII', D, pe + 24 + so + 40 * k)
    SECS.append((name.rstrip(b'\0').decode(), vs, va, rs, ra))

def off(rva):
    for name, vs, va, rs, ra in SECS:
        if va <= rva < va + min(vs, rs):
            return ra + rva - va
    raise SystemExit('bad %#x' % rva)

def dump(label, data, base=0):
    print(label)
    for i in range(0, len(data), 16):
        chunk = data[i:i + 16]
        print('  %+06x: %s  %s' % (base + i, chunk.hex(' '), ''.join(chr(b) if 32 <= b < 127 else '.' for b in chunk)))

print('=== a650_sqe.fw: начало (64 Б) и конец (64 Б) ===')
dump('начало:', SQ[:64])
print('размер %#x' % len(SQ))
dump('конец (%#x..):' % (len(SQ) - 64), SQ[-64:], len(SQ) - 64)

print()
o = off(0x19e580)
print('=== 0x71-слот: граница «образа» (смещение 2+0x1e84 = %#x dword -> %#x байт) ===' % (2 + 0x1e84, (2 + 0x1e84) * 4))
dump('вокруг конца образа [0x7A00..0x7A60):', D[o + 0x7A00:o + 0x7A60], 0x7A00)

print()
print('=== 0x71-слот: конец обёртки (0x9B78) и до 0x1a84a0 ===')
# конец обёртки = 0x26de*4 = 0x9B78? проверим: 0x26de*4
print('0x26de*4 = %#x ; слот 0x19e580 + это = %#x' % (0x26de * 4, 0x19e580 + 0x26de * 4))
dump('конец обёртки [0x9B40..0x9BA0):', D[o + 0x9B40:o + 0x9BA0], 0x9B40)

print()
o2 = off(0x1a84a0)
print('=== 0x57-таблица @0x1a84a0: начало (48 Б) ===')
dump('начало:', D[o2:o2 + 48])

print()
print('=== дамп dword[0..15] каждой области для сравнения ===')
for label, base_rva, n in (('a650 file', None, 16), ('0x71', 0x19e580, 16), ('0x57', 0x1a84a0, 16)):
    if base_rva is None:
        vals = [struct.unpack_from('<I', SQ, 4 * i)[0] for i in range(n)]
    else:
        oo = off(base_rva)
        vals = [struct.unpack_from('<I', D, oo + 4 * i)[0] for i in range(n)]
    print('%-10s: %s' % (label, ' '.join('%08x' % v for v in vals)))
