#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Independent read-only analysis of qcdxkm8250-s4a.base.sys (P2 / task-1).

Answers, from local bytes only:
 1. PE identity, sections, .text/.pdata properties, checksum, cert.
 2. DAT_14001d1b8: RVA/fileoff/value/context; .pdata function covering FUN_14001d0b0.
 3. ALL references to the literal address (LDR-literal, ADRP+ADD/LDR, data qwords,
    base relocations) across every section.
 4. All copies of dword 0x0007a120 in the file.
 5. Import table: which imported function sits at RVA 0x14a008 (adrp x25,#0x14a000 + ldr
    [x25,#8]); count of literal refs to 0x14a008 (KeStallExecutionProcessor call sites).
 6. Direct BL/B callers of FUN_14001d0b0, mapped to containing function via .pdata.
 7. Function-pointer references to FUN_14001d0b0 (ADRP+ADD, data qwords) and the
    ops-table registration FUN_1402b7210 / slot ctx+0x1240.
 8. Indirect xrefs through slot ctx+0x1240 (ldr xN,[xM,#0x1240] + blr), since the
    function is also stored there.
 9. Callers of FUN_1402b4040 / FUN_1402b4618 (CP-init chain).
Writes nothing.
"""
import capstone, pefile, struct, hashlib, sys

PATH = r'C:\elish-pc\work\dev\gpu-qcdx-p2\qcdxkm8250-s4a.base.sys'
EXPECTED_SHA256 = '1b88c001febcd25a6647474f60284b71635a267eaf44c915ebbff6543ee1fd35'
d = open(PATH, 'rb').read()
pe = pefile.PE(PATH, fast_load=False)
print('== 1. identity ==')
print('path      :', PATH)
print('size      :', len(d), hex(len(d)))
sha = hashlib.sha256(d).hexdigest()
print('sha256    :', sha, 'MATCH' if sha == EXPECTED_SHA256 else 'MISMATCH!!')
print('sha1      :', hashlib.sha1(d).hexdigest())
print('machine   : %#x (0xaa64=ARM64)' % pe.FILE_HEADER.Machine)
print('magic     : %#x (0x20b=PE32+)' % pe.OPTIONAL_HEADER.Magic)
print('imagebase : %#x  e_lfanew %#x' % (pe.OPTIONAL_HEADER.ImageBase, pe.DOS_HEADER.e_lfanew))
print('checksum field off %#x value %#x' % (pe.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum') if hasattr(pe.OPTIONAL_HEADER, 'get_field_absolute_offset') else 0, pe.OPTIONAL_HEADER.CheckSum))
cert_off, cert_sz = pe.OPTIONAL_HEADER.DATA_DIRECTORY[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_SECURITY']].VirtualAddress, \
                    pe.OPTIONAL_HEADER.DATA_DIRECTORY[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_SECURITY']].Size
print('cert dir  : fileoff %#x size %#x end %#x  file %#x' % (cert_off, cert_sz, cert_off + cert_sz, len(d)))
secs = []
for s in pe.sections:
    name = s.Name.rstrip(b'\0').decode()
    secs.append((name, s.VirtualAddress, s.Misc_VirtualSize, s.PointerToRawData, s.SizeOfRawData, s.Characteristics))
    print('sec %-9s va %#08x vs %#08x raw %#08x rsz %#08x ch %#x' %
          (name, s.VirtualAddress, s.Misc_VirtualSize, s.PointerToRawData, s.SizeOfRawData, s.Characteristics))
last_raw_end = max(s[3] + s[4] for s in secs)
print('last raw end %#x' % last_raw_end)

def sec_of(rva):
    for name, va, vs, ra, rs, ch in secs:
        if va <= rva < va + max(vs, rs):
            return name, va, vs, ra, rs, ch
    return None

def off(rva):
    for name, va, vs, ra, rs, ch in secs:
        if va <= rva < va + min(vs, rs):
            return ra + rva - va
    raise SystemExit('RVA %#x unmapped' % rva)

def va2rva(v):
    return v - pe.OPTIONAL_HEADER.ImageBase

IMG = pe.OPTIONAL_HEADER.ImageBase

print('\n== 2. literal DAT_14001d1b8 ==')
DAT = 0x1d1b8
o = off(DAT)
val = struct.unpack_from('<I', d, o)[0]
print('RVA %#x fileoff %#x bytes %s u32 %#x (%d)' % (DAT, o, d[o:o + 16].hex(' '), val, val))
print('  surrounding dwords: prev %08x cur %08x next %08x' %
      (struct.unpack_from('<I', d, o - 4)[0], val, struct.unpack_from('<I', d, o + 4)[0]))
print('  section:', sec_of(DAT))

# .pdata (ARM64: 8-byte RUNTIME_FUNCTION: BeginAddress, UnwindData)
pd = next(s for s in secs if s[0] == '.pdata')
name, va, vs, ra, rs, ch = pd
ent = []
for i in range(rs // 8):
    begin, unw = struct.unpack_from('<II', d, ra + i * 8)
    if begin == 0:
        continue
    ent.append((begin, unw, ra + i * 8))
ent.sort()
starts = []
for k, (begin, unw, fo) in enumerate(ent):
    end = ent[k + 1][0] if k + 1 < len(ent) else (ent[k - 1][0] + 0x1000 if False else 0x7fffffff)
    starts.append((begin, end, unw, fo))
print('  .pdata entries: %d' % len(ent))

def func_of(rva):
    for begin, end, unw, fo in starts:
        if begin <= rva < end:
            return begin, end, unw, fo
    return None

for r in (0x1d0b0, 0x1d1b8):
    f = func_of(r)
    print('  .pdata func for %#x: %s' % (r, ('begin %#x end %#x' % (f[0], f[1])) if f else 'NOT FOUND'))
f = func_of(0x1d0b0)
print('  FUN_14001d0b0 unwind data RVA %#x; size %#x' % (f[2], f[1] - f[0]))

print('\n== 3. references to literal address %#x / RVA %#x ==' % (IMG + DAT, DAT))
exec_secs = [(s[0], s[1], s[2], s[3], s[4]) for s in secs if s[5] & 0x20000000]  # IMAGE_SCN_MEM_EXECUTE
print('  exec sections:', [e[0] for e in exec_secs])
lit = []
adr = []
for nm, sva, svs, sra, srs in exec_secs:
    blob = d[sra:sra + srs]
    for i in range(0, len(blob) - 4, 4):
        w = struct.unpack_from('<I', blob, i)[0]
        pc = sva + i
        # LDR literal (32-bit / 64-bit / 128-bit) and PRFM literal
        if (w & 0x3f000000) == 0x18000000:
            imm19 = (w >> 5) & 0x7ffff
            if imm19 & (1 << 18):
                imm19 -= 1 << 19
            tgt = pc + imm19 * 4
            if tgt == DAT:
                lit.append((pc, sra + i, w, 'LDR-literal'))
        if (w & 0x3f000000) == 0x58000000:
            imm19 = (w >> 5) & 0x7ffff
            if imm19 & (1 << 18):
                imm19 -= 1 << 19
            tgt = pc + imm19 * 4
            if tgt == DAT:
                lit.append((pc, sra + i, w, 'LDR64-literal'))
        # ADRP
        if (w & 0x9f00001f) == 0x90000000:
            immhi = (w >> 5) & 0x7ffff
            immlo = (w >> 29) & 3
            imm = (immhi << 2) | immlo
            if imm & (1 << 20):
                imm -= 1 << 21
            tgtpage = ((pc >> 12) << 12) + (imm << 12)
            if tgtpage in (DAT & ~0xfff, (IMG + DAT) & ~0xfff):
                adr.append((pc, w, tgtpage))
print('  LDR-literal refs to 0x1d1b8: %d' % len(lit))
for pc, fo, w, kind in lit:
    print('    rva %#x fileoff %#x word %08x %s' % (pc, fo, w, kind))
print('  ADRP to literal page: %d' % len(adr))
for pc, w, tgtpage in adr:
    print('    rva %#x word %08x page %#x' % (pc, w, tgtpage))
# data qwords/dwords pointing at the literal
print('  raw data qword/dword of literal VA:')
for v, tag in ((IMG + DAT, 'qword VA'), (DAT, 'dword RVA')):
    for nm, sva, svs, sra, srs, _ch in secs:
        if nm in ('DxKmdAto',):
            continue
        blob = d[sra:sra + srs]
        if tag == 'qword VA':
            pat = struct.pack('<Q', v)
            idx = blob.find(pat)
            while idx >= 0:
                print('    %s qword %#x at file %#x (rva %#x)' % (nm, v, sra + idx, sva + idx))
                idx = blob.find(pat, idx + 1)
        else:
            pat = struct.pack('<I', v)
            idx = blob.find(pat)
            while idx >= 0:
                print('    %s dword %#x at file %#x (rva %#x)' % (nm, v, sra + idx, sva + idx))
                idx = blob.find(pat, idx + 1)

print('\n== 4. copies of dword 0x7a120 (=500000) in whole file ==')
pat = struct.pack('<I', 0x7a120)
idx = d.find(pat)
n = 0
while idx >= 0 and n < 40:
    s = sec_of(idx) if False else None
    # map file offset back to section
    mapped = None
    for nm, sva, svs, sra, srs, _ch in secs:
        if sra <= idx < sra + srs:
            mapped = (nm, sva + idx - sra)
            break
    print('  fileoff %#x %s' % (idx, ('sec %s rva %#x' % mapped) if mapped else 'not in raw section'))
    idx = d.find(pat, idx + 1)
    n += 1
print('  shown %d (max 40)' % n)

print('\n== 5. imports: RVA 0x14a008 (KeStallExecutionProcessor?) ==')
iat_hit = None
for entry in pe.DIRECTORY_ENTRY_IMPORT:
    mod = entry.dll.decode()
    for imp in entry.imports:
        if imp.address is not None:
            rva = imp.address - IMG
            if rva == 0x14a008:
                iat_hit = (mod, imp.name.decode() if imp.name else None, rva)
print('  import at RVA 0x14a008:', iat_hit)
# print first few ntoskrnl imports and all imports at RVAs 0x14a000..0x14a040
print('  imports with thunk RVA in [0x14a000,0x14a040]:')
for entry in pe.DIRECTORY_ENTRY_IMPORT:
    mod = entry.dll.decode()
    for imp in entry.imports:
        if imp.address is None:
            continue
        rva = imp.address - IMG
        if 0x14a000 <= rva < 0x14a040:
            print('    %#x %s!%s' % (rva, mod, imp.name.decode() if imp.name else '?'))
# count literal refs to 0x14a008 in exec sections
cnt = []
for nm, sva, svs, sra, srs in exec_secs:
    blob = d[sra:sra + srs]
    for i in range(0, len(blob) - 4, 4):
        w = struct.unpack_from('<I', blob, i)[0]
        pc = sva + i
        if (w & 0x3f000000) in (0x18000000, 0x58000000):
            imm19 = (w >> 5) & 0x7ffff
            if imm19 & (1 << 18):
                imm19 -= 1 << 19
            tgt = pc + imm19 * 4
            # ldr [x25,#8] uses base register set by adrp; cover both: literal ref to 0x14a000 page start
            if tgt == 0x14a000:
                cnt.append((pc, w))
print('  LDR-literal refs to 0x14a000 (used with +#8 => 0x14a008): %d' % len(cnt))
for pc, w in cnt:
    f = func_of(pc)
    print('    rva %#x word %08x in func %s' % (pc, w, ('%#x-%#x' % (f[0], f[1])) if f else '?'))

print('\n== 6. direct callers of FUN_14001d0b0 (RVA 0x1d0b0) ==')
# BL (0x94000000) / B (0x14000000) scan over all exec sections
callers = []
for nm, sva, svs, sra, srs in exec_secs:
    blob = d[sra:sra + srs]
    for i in range(0, len(blob) - 4, 4):
        w = struct.unpack_from('<I', blob, i)[0]
        op = w & 0xfc000000
        if op in (0x94000000, 0x14000000):
            imm26 = w & 0x3ffffff
            if imm26 & (1 << 25):
                imm26 -= 1 << 26
            tgt = sva + i + imm26 * 4
            if tgt == 0x1d0b0:
                callers.append((sva + i, sra + i, w, 'BL' if op == 0x94000000 else 'B'))
print('  direct branches to 0x1d0b0: %d' % len(callers))
for pc, fo, w, kind in callers:
    f = func_of(pc)
    print('    %s @ rva %#x fileoff %#x in func %s' % (kind, pc, fo, ('%#x-%#x (unwind %#x)' % (f[0], f[1], f[2])) if f else '?'))

print('\n== 6b. direct callers of CP-init FUN_1402b4040 / FUN_1402b4618 ==')
for target, label in ((0x2b4040, 'FUN_1402b4040'), (0x2b4618, 'FUN_1402b4618'), (0x2b7210, 'FUN_1402b7210')):
    hits = []
    for nm, sva, svs, sra, srs in exec_secs:
        blob = d[sra:sra + srs]
        for i in range(0, len(blob) - 4, 4):
            w = struct.unpack_from('<I', blob, i)[0]
            op = w & 0xfc000000
            if op in (0x94000000, 0x14000000):
                imm26 = w & 0x3ffffff
                if imm26 & (1 << 25):
                    imm26 -= 1 << 26
                tgt = sva + i + imm26 * 4
                if tgt == target:
                    hits.append((sva + i, w, 'BL' if op == 0x94000000 else 'B'))
    print('  %s (%#x): %d direct branch(es)' % (label, target, len(hits)))
    for pc, w, kind in hits:
        f = func_of(pc)
        print('    %s @ %#x in func %s' % (kind, pc, ('%#x-%#x' % (f[0], f[1])) if f else '?'))

print('\n== 7. function-pointer refs to FUN_14001d0b0 (VA %#x) ==' % (IMG + 0x1d0b0))
# raw qwords in all sections (excluding .text/PAGE code bytes could false-positive but report anyway)
targets = {IMG + 0x1d0b0: 'FUN_14001d0b0', 0x1d0b0: 'RVA 0x1d0b0'}
for val, tag in targets.items():
    pat = struct.pack('<Q', val)
    for nm, sva, svs, sra, srs, _ch in secs:
        blob = d[sra:sra + srs]
        idx = blob.find(pat)
        while idx >= 0:
            print('  qword %s=%#x in %s fileoff %#x rva %#x' % (tag, val, nm, sra + idx, sva + idx))
            idx = blob.find(pat, idx + 1)
# ADRP+ADD / ADRP+ldr pointing to 0x1d0b0 in exec sections
adrp_pairs = []
for nm, sva, svs, sra, srs in exec_secs:
    blob = d[sra:sra + srs]
    for i in range(0, len(blob) - 8, 4):
        w = struct.unpack_from('<I', blob, i)[0]
        if (w & 0x9f00001f) != 0x90000000:
            continue
        immhi = (w >> 5) & 0x7ffff
        immlo = (w >> 29) & 3
        imm = (immhi << 2) | immlo
        if imm & (1 << 20):
            imm -= 1 << 21
        pc = sva + i
        tgtpage = ((pc >> 12) << 12) + (imm << 12)
        w2 = struct.unpack_from('<I', blob, i + 4)[0]
        # ADD (immediate) 64-bit: 0x91000000 ; LDR 64-bit: 0xF9400000
        if (w2 & 0x7f800000) in (0x11000000, 0x11000000):
            pass
        if (w2 & 0x7f800000) == 0x11000000:  # ADD imm, 64-bit
            imm12 = (w2 >> 10) & 0xfff
            if tgtpage + imm12 * 1 == 0x1d0b0 or tgtpage + imm12 == (IMG + 0x1d0b0):
                adrp_pairs.append((pc, w, w2, tgtpage + imm12))
        if (w2 & 0xffc00000) == 0xf9400000:
            imm12 = (w2 >> 10) & 0xfff
            if tgtpage + imm12 * 8 in (0x1d0b0, IMG + 0x1d0b0):
                adrp_pairs.append((pc, w, w2, tgtpage + imm12 * 8))
print('  ADRP+ADD/LDR to 0x1d0b0: %d' % len(adrp_pairs))
for pc, w, w2, tgt in adrp_pairs:
    print('    rva %#x: %08x %08x -> %#x' % (pc, w, w2, tgt))

print('\n== 8. indirect calls through slot ctx+0x1240 (ldr xN,[xM,#0x1240] + blr) ==')
# 64-bit LDR unsigned offset: (w & 0xFFC00000)==0xF9400000, imm12 = 0x1240/8 = 0x248
# 32-bit LDR: (w & 0xFFC00000)==0xB9400000, imm12 = 0x1240/4 = 0x490
hits1240 = []
for nm, sva, svs, sra, srs in exec_secs:
    blob = d[sra:sra + srs]
    for i in range(0, len(blob) - 16, 4):
        w = struct.unpack_from('<I', blob, i)[0]
        is64 = (w & 0xffc00000) == 0xf9400000 and ((w >> 10) & 0xfff) == 0x248
        is32 = (w & 0xffc00000) == 0xb9400000 and ((w >> 10) & 0xfff) == 0x490
        if not (is64 or is32):
            continue
        rt = w & 0x1f
        rn = (w >> 5) & 0x1f
        pc = sva + i
        # look ahead 4 instructions for blr xRt
        nxt = []
        for k in range(1, 6):
            if i + 4 * k + 4 > len(blob):
                break
            w2 = struct.unpack_from('<I', blob, i + 4 * k)[0]
            nxt.append('%08x' % w2)
            if w2 == (0xd63f0000 | (rt << 5)):  # blr xRt
                hits1240.append((pc, w, rn, rt, 'blr@+%d' % (4 * k), nxt))
                break
print('  hit sites: %d' % len(hits1240))
for pc, w, rn, rt, how, nxt in hits1240:
    f = func_of(pc)
    print('    rva %#x word %08x ldr x%d,[x%d,#0x1240] %s seq=%s func=%s' %
          (pc, w, rt, rn, how, ' '.join(nxt), ('%#x-%#x' % (f[0], f[1])) if f else '?'))

print('\n== 9. base relocations mentioning 0x1d1b8 / 0x1d0b0 (VA) ==')
try:
    rel = pe.DIRECTORY_ENTRY_BASERELOC
    cnt = 0
    types = {}
    for block in rel:
        base = block.struct.VirtualAddress
        for e in block.entries:
            t = e.type
            types[t] = types.get(t, 0) + 1
            loc = base + (e.rva & 0xfff)
            # for 64-bit address relocs read the qword at loc
            if t in (0x000f, 0x0001):  # ADDR64 / ADDR32 guessed names: inspect
                try:
                    o2 = off(loc)
                except SystemExit:
                    continue
                if t == 0x000f:
                    v = struct.unpack_from('<Q', d, o2)[0]
                else:
                    v = struct.unpack_from('<I', d, o2)[0]
                if v in (IMG + 0x1d0b0, IMG + 0x1d1b8, 0x1d0b0, 0x1d1b8):
                    print('    reloc type %#x at rva %#x -> refers to %#x' % (t, loc, v))
                    cnt += 1
    print('  reloc type histogram:', {hex(k): v for k, v in sorted(types.items())})
except Exception as e:
    print('  reloc parse:', e)

print('\n== done ==')
