#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only part 3: corrected ADRP scans (mask fix!), data-pointer scans,
KeStall call sites, ops-table dispatch, StartDevice call list."""
import capstone, pefile, struct

PATH = r'C:\elish-pc\work\dev\gpu-qcdx-p2\qcdxkm8250-s4a.base.sys'
d = open(PATH, 'rb').read()
pe = pefile.PE(PATH, fast_load=False)
IMG = pe.OPTIONAL_HEADER.ImageBase
secs = []
for s in pe.sections:
    secs.append((s.Name.rstrip(b'\0').decode(), s.VirtualAddress, s.Misc_VirtualSize,
                 s.PointerToRawData, s.SizeOfRawData, s.Characteristics))

def off(rva):
    for nm, va, vs, ra, rs, ch in secs:
        if va <= rva < va + min(vs, rs):
            return ra + rva - va
    raise SystemExit('RVA %#x unmapped' % rva)

exec_secs = [(s[0], s[1], s[2], s[3], s[4]) for s in secs if s[5] & 0x20000000]
pd = next(s for s in secs if s[0] == '.pdata')
ent = []
for i in range(pd[4] // 8):
    begin, unw = struct.unpack_from('<II', d, pd[3] + i * 8)
    if begin:
        ent.append(begin)
ent = sorted(set(ent))
starts = [(b, ent[k + 1] if k + 1 < len(ent) else 0x7fffffff) for k, b in enumerate(ent)]

def func_of(rva):
    lo, hi = 0, len(starts) - 1
    if rva < starts[0][0]:
        return None
    while lo <= hi:
        mid = (lo + hi) // 2
        b, e = starts[mid]
        if b <= rva < e:
            return (b, e)
        if rva < b:
            hi = mid - 1
        else:
            lo = mid + 1
    return None

def adrp_imm(w, pc):
    """decode ADRP: returns target page VA (image-relative VA, i.e. RVA page + IMG? no:
    ADRP target is a VA; we compute VA page using ImageBase + RVA semantics.)"""
    immhi = (w >> 5) & 0x7ffff
    immlo = (w >> 29) & 3
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= 1 << 21
    return (pc & ~0xfff) + (imm << 12)

print('== A. corrected ADRP xref scan: references to literal RVA 0x1d1b8 (VA %#x) ==' % (IMG + 0x1d1b8))
print('   (ADRP encode mask fix: (w & 0x9f000000)==0x90000000; target VA = pc_page + imm<<12)')
hits = []
for nm, sva, svs, sra, srs in exec_secs:
    blob = d[sra:sra + srs]
    for i in range(0, len(blob) - 12, 4):
        w = struct.unpack_from('<I', blob, i)[0]
        if (w & 0x9f000000) != 0x90000000:
            continue
        pc = sva + i
        page = adrp_imm(w, pc)  # pc is RVA here -> page is RVA page
        # literal address RVA 0x1d1b8
        if page != 0x1d000:
            continue
        w2 = struct.unpack_from('<I', blob, i + 4)[0]
        # ADD imm 64-bit
        if (w2 & 0x7f800000) == 0x11000000:
            imm12 = (w2 >> 10) & 0xfff
            if page + imm12 == 0x1d1b8:
                hits.append((pc, 'ADRP+ADD', w, w2, page + imm12))
        # LDR 32/64 unsigned offset
        if (w2 & 0xffc00000) in (0xf9400000, 0xb9400000):
            scale = 8 if (w2 & 0xffc00000) == 0xf9400000 else 4
            imm12 = (w2 >> 10) & 0xfff
            if page + imm12 * scale == 0x1d1b8:
                hits.append((pc, 'ADRP+LDR', w, w2, page + imm12 * scale))
        # ADD 32-bit
        if (w2 & 0x7f800000) == 0x11000000:
            pass
print('   ADRP+ADD/LDR refs to 0x1d1b8: %d' % len(hits))
for pc, kind, w, w2, tgt in hits:
    f = func_of(pc)
    print('     %s @ rva %#x (%08x %08x) -> %#x func %s' % (kind, pc, w, w2, tgt,
                                                            ('%#x-%#x' % f) if f else '?'))
print('   NOTE: the only LDR-literal ref found earlier is at RVA 0x1d0d0 (word 0x18000758).')

# re-run LDR-literal scan (mask for literal loads is different: opc bits)
print('\n   LDR-literal (PC-relative) refs to RVA 0x1d1b8, all exec sections:')
lit = []
for nm, sva, svs, sra, srs in exec_secs:
    blob = d[sra:sra + srs]
    for i in range(0, len(blob) - 4, 4):
        w = struct.unpack_from('<I', blob, i)[0]
        if (w & 0x3f000000) not in (0x18000000, 0x58000000):
            continue
        imm19 = (w >> 5) & 0x7ffff
        if imm19 & (1 << 18):
            imm19 -= 1 << 19
        if sva + i + imm19 * 4 == 0x1d1b8:
            lit.append((sva + i, w))
for pc, w in lit:
    print('     rva %#x word %08x' % (pc, w))

print('\n== B. corrected KeStallExecutionProcessor call sites ==')
print('   pattern: ADRP page 0x14a000 ; LDR x,[x,#8] -> [0x14a008] = HAL.dll!KeStallExecutionProcessor')
ks = []
for nm, sva, svs, sra, srs in exec_secs:
    blob = d[sra:sra + srs]
    for i in range(0, len(blob) - 12, 4):
        w = struct.unpack_from('<I', blob, i)[0]
        if (w & 0x9f000000) != 0x90000000:
            continue
        page = adrp_imm(w, sva + i)
        if page != 0x14a000:
            continue
        w2 = struct.unpack_from('<I', blob, i + 4)[0]
        if (w2 & 0xffc00000) == 0xf9400000 and ((w2 >> 10) & 0xfff) == 1:
            ks.append((sva + i, w))
print('   ADRP 0x14a000 + LDR [x,#8]: %d sites' % len(ks))
for pc, w in ks:
    f = func_of(pc)
    print('     rva %#x word %08x func %s' % (pc, w, ('%#x-%#x' % f) if f else '?'))

print('\n== C. data qwords (raw VA) for interesting functions/literals ==')
targets = {
    IMG + 0x1d0b0: 'FUN_14001d0b0',
    IMG + 0x1d1b8: 'DAT_14001d1b8 literal',
    IMG + 0x1d1c0: 'FUN_14001d1c0',
    IMG + 0x2b7210: 'FUN_1402b7210 (ops registration)',
    IMG + 0x2b5c80: 'FUN_1402b5c80 (ops slot 0x11e0)',
    IMG + 0x2b74e0: 'FUN_1402b74e0 (ops slot 0x1208)',
    IMG + 0x2b6a60: 'FUN_1402b6a60 (ops slot 0x11f8)',
    IMG + 0x2b4be0: 'FUN_1402b4be0 (calls CP core)',
    IMG + 0x2934b0: 'FUN_1402934b0 (DxgkDdiStartDevice?)',
}
for val, tag in targets.items():
    pat = struct.pack('<Q', val)
    found = 0
    for nm, sva, svs, sra, srs, ch in secs:
        blob = d[sra:sra + srs]
        idx = blob.find(pat)
        while idx >= 0:
            print('   %-45s VA %#x at %s fileoff %#x rva %#x' % (tag, val, nm, sra + idx, sva + idx))
            idx = blob.find(pat, idx + 1)
            found += 1
    if not found:
        print('   %-45s VA %#x : not found as raw qword' % (tag, val))

print('\n== D. BASE RELOCATION type != ABSOLUTE entries whose slot value equals interesting VAs ==')
for block in pe.DIRECTORY_ENTRY_BASERELOC:
    base = block.struct.VirtualAddress
    for e in block.entries:
        t = e.type
        if t == 0:
            continue
        loc = base + (e.rva & 0xfff)
        if t == 0x000a:  # IMAGE_REL_BASED_DIR64 = 10
            o = off(loc)
            v = struct.unpack_from('<Q', d, o)[0]
            for val, tag in targets.items():
                if v == val:
                    print('   DIR64 @ rva %#x -> %s %#x' % (loc, tag, v))

print('\n== E. callers of key CP-init wrappers (direct branches) ==')
def branches_to(target):
    out = []
    for nm, sva, svs, sra, srs in exec_secs:
        blob = d[sra:sra + srs]
        for i in range(0, len(blob) - 4, 4):
            w = struct.unpack_from('<I', blob, i)[0]
            op = w & 0xfc000000
            if op not in (0x94000000, 0x14000000):
                continue
            imm26 = w & 0x3ffffff
            if imm26 & (1 << 25):
                imm26 -= 1 << 26
            if sva + i + imm26 * 4 == target:
                out.append((sva + i, 'BL' if op == 0x94000000 else 'B'))
    return out

for t in (0x2b5c80, 0x2b6410, 0x2b6a10, 0x2b6a60, 0x2b74e0, 0x2b73c0, 0x2b4be0, 0x2b5520):
    bs = branches_to(t)
    print('  callers of %#x: %d' % (t, len(bs)))
    for pc, k in bs:
        f = func_of(pc)
        print('    %s @%#x in func %s' % (k, pc, ('%#x-%#x' % f) if f else '?'))

print('\n== F. ops-table dispatcher candidates: ADRP/ADD of page then dynamic or fixed slot loads ==')
# search for 'add xN, xM, #0x11e0' (ADD imm 64) anywhere; then look ahead for ldr reg-offset + blr
adds = []
for nm, sva, svs, sra, srs in exec_secs:
    blob = d[sra:sra + srs]
    for i in range(0, len(blob) - 4, 4):
        w = struct.unpack_from('<I', blob, i)[0]
        if (w & 0x7f800000) == 0x11000000 and ((w >> 10) & 0xfff) == 0x11e0:
            adds.append((nm, sva + i, w))
print('  ADD imm #0x11e0 sites: %d' % len(adds))
for nm, pc, w in adds:
    print('    %s rva %#x word %08x' % (nm, pc, w))
# dynamic load: ldr xN,[xM,xL] with option lsl#3: 0xF8600000|... base pattern (w & 0xffe00c00) == 0xf8600800
print('  dynamic ldr x,[x, x, lsl#3] sites followed within 4 insn by blr (in whole exec):')
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
for nm, sva, svs, sra, srs in exec_secs:
    blob = d[sra:sra + srs]
    for i in range(0, len(blob) - 20, 4):
        w = struct.unpack_from('<I', blob, i)[0]
        if (w & 0xffe00c00) != 0xf8600800:
            continue
        seq = [struct.unpack_from('<I', blob, i + 4 * k)[0] for k in range(5)]
        if any(x == (0xd63f0000 | ((w & 0x1f) << 5)) for x in seq):
            f = func_of(sva + i)
            print('    rva %#x %08x in func %s seq %s' % (sva + i, w, ('%#x-%#x' % f) if f else '?',
                                                          ' '.join('%08x' % x for x in seq)))

print('\n== G. disasm call list of FUN_1402934b0 (contains DxgkDdiStartDevice stack frame RVA 0x294800) ==')
f = func_of(0x294800)
print('  target func:', '%#x-%#x' % f)
code = d[off(f[0]):off(f[0]) + (f[1] - f[0])]
calls = []
for ins in md.disasm(code, f[0]):
    if ins.mnemonic in ('bl', 'b') and ins.op_str.startswith('#'):
        tgt = int(ins.op_str[1:], 16)
        calls.append((ins.address, ins.mnemonic, tgt, func_of(tgt)))
uniq = {}
for pc, m, tgt, ff in calls:
    key = (m, tgt)
    uniq.setdefault(key, []).append((pc, ff))
for (m, tgt), lst in sorted(uniq.items(), key=lambda kv: kv[0][1]):
    print('   %s -> %#x %s (x%d, first @%#x)' % (m, tgt, ('func %#x-%#x' % ff) if ff else '(outside .pdata)',
                                                 len(lst), lst[0][0]))
