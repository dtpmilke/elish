#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only recon of qcdxkm8250-s4a.base.sys:
 - PE layout / RVA->file-off mapping
 - DAT_14001d1b8 (RVA 0x1d1b8) current value + section
 - disasm of FUN_14001d0b0 (RVA 0x1d0b0) and references to the constant
 - code bytes at the two loops for patch-plan validation
Nothing is written to the binary.
"""
import struct, hashlib, sys
try:
    import capstone
except ImportError:
    capstone = None

PATH = r'C:\elish-pc\work\dev\gpu-qcdx-p2\qcdxkm8250-s4a.base.sys'
d = open(PATH, 'rb').read()
print('file   :', PATH)
print('size   :', len(d), hex(len(d)))
print('sha256 :', hashlib.sha256(d).hexdigest())
print('sha1   :', hashlib.sha1(d).hexdigest())

pe = struct.unpack_from('<I', d, 0x3c)[0]
nsec = struct.unpack_from('<H', d, pe + 6)[0]
opt = struct.unpack_from('<H', d, pe + 20)[0]
imgbase = struct.unpack_from('<Q', d, pe + 24 + 24)[0]
cks_off = pe + 24 + 64
secdir = pe + 24 + 112 + 4 * 8
sh = pe + 24 + opt
secs = []
for i in range(nsec):
    name, vs, va, rs, ra = struct.unpack_from('<8sIIII', d, sh + 40 * i)
    secs.append((name.rstrip(b'\0').decode(), va, vs, ra, rs))
    print('sec %-9s va %#08x vs %#08x ra %#08x rs %#08x' % (name.rstrip(b'\0').decode(), va, vs, ra, rs))
print('imagebase', hex(imgbase))
print('checksum field off %#x = %#x' % (cks_off, struct.unpack_from('<I', d, cks_off)[0]))
cert_off, cert_sz = struct.unpack_from('<II', d, secdir)
print('secdir @%#x = file-off %#x size %#x ; cert end %#x ; file %#x' %
      (secdir, cert_off, cert_sz, cert_off + cert_sz, len(d)))
last_end = max(va_ra[3] + va_ra[4] for va_ra in [(s[0], s[1], s[2], s[3], s[4]) for s in secs])
print('last raw section end %#x' % last_end)


def off(rva):
    for name, va, vs, ra, rs in secs:
        if va <= rva < va + min(rs, vs):
            return ra + rva - va
    raise SystemExit('RVA %#x not mapped' % rva)


def rva_of(fo):
    for name, va, vs, ra, rs in secs:
        if ra <= fo < ra + rs:
            return va + fo - ra
    return None

DAT_RVA = 0x1d1b8
do = off(DAT_RVA)
cur = struct.unpack_from('<I', d, do)[0]
print('\nDAT_14001d1b8:')
print('  VA      = %#x' % (imgbase + DAT_RVA))
print('  RVA     = %#x' % DAT_RVA)
print('  fileoff = %#x' % do)
print('  bytes   = %s' % d[do:do + 16].hex(' '))
print('  u32     = %#x (%d)' % (cur, cur))
print('  u16@+0 = %#x u8@+0 = %#x' % (struct.unpack_from('<H', d, do)[0], d[do]))
# show 8 dwords around it for context
for k in range(-4, 5):
    o = do + 4 * k
    print('   [%+#06x] off %#x = %08x' % (4 * k, o, struct.unpack_from('<I', d, o)[0]))

print('\nFUNC_14001d0b0 @ RVA 0x1d0b0, fileoff 0x%x:' % off(0x1d0b0))
start = off(0x1d0b0)
code = d[start:start + 264]
if capstone:
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    for ins in md.disasm(code, 0x1d0b0):
        print('  %#08x  %08x  %-8s %s' % (ins.address, struct.unpack_from('<I', code, ins.address - 0x1d0b0)[0],
                                          ins.mnemonic, ins.op_str))
else:
    print('  capstone unavailable')

# search for other code references to the constant address (adrp+add/ldr patterns)
print('\nPossible references to 0x1d1b8 (adrp page 0x1d000 within .text):')
# scan .text for ADRP whose target page == 0x1d000 then check following instrs for offset 0x1b8
text = [(s[0], s[1], s[2], s[3], s[4]) for s in secs if s[0] == '.text'][0]
name, va, vs, ra, rs = text
t = d[ra:ra + rs]
hits = []
for i in range(0, len(t) - 8, 4):
    w = struct.unpack_from('<I', t, i)[0]
    if (w & 0x9f00001f) == 0x90000000:  # ADRP
        immhi = (w >> 5) & 0x7ffff
        immlo = (w >> 29) & 3
        imm = (immhi << 2) | immlo
        if imm & (1 << 20):
            imm -= 1 << 21
        pc = va + i
        target = ((pc >> 12) << 12) + (imm << 12)
        if target == 0x1d000:
            hits.append((i, pc, w))
print('  adrp to page 0x1d000: %d' % len(hits))
for i, pc, w in hits[:80]:
    # print next 2 instructions raw + decoded off target
    seq = ''
    for k in range(0, 12, 4):
        seq += '%08x ' % struct.unpack_from('<I', t, i + k)[0] if i + k + 4 <= len(t) else ''
    print('   rva %#x file %#x : %s' % (pc, ra + i, seq))

# raw bytes of the key RBBM test / rptr test sites
print('\nKey code sites (raw):')
for rva, n, why in [(0x1d0b0, 32, 'func prologue'), (0x1d13c, 48, 'loop2 RBBM'), (0x1d1a0, 32, 'loop1 RPTR tail')]:
    o = off(rva)
    print('  rva %#x file %#x : %s' % (rva, o, d[o:o + n].hex(' ')))
