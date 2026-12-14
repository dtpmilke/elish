#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only part 4: .rdata init/function table around 0x14d4f8, ops-table readers,
ADRP+ADD xrefs to CP-init functions, sync-primitive use in CP-init call chain."""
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
    if rva < starts[0][0]:
        return None
    lo, hi = 0, len(starts) - 1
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

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)

print('== .rdata function table around RVA 0x14d4f8 (contains FUN_1402b7210) ==')
lo_rva, hi_rva = 0x14d400, 0x14d600
o0 = off(lo_rva)
for rva in range(lo_rva, hi_rva, 8):
    q = struct.unpack_from('<Q', d, off(rva))[0]
    tag = ''
    if IMG <= q < IMG + 0x360000:
        f = func_of(q - IMG)
        if f:
            tag = '-> func %#x-%#x' % f
        else:
            tag = '-> rva %#x (not func start)' % (q - IMG)
    elif q:
        tag = 'data %#x' % q
    mark = '  <== FUN_1402b7210' if q == IMG + 0x2b7210 else ''
    print('  rva %#x: %016x %s%s' % (rva, q, tag, mark))

print('\n== code refs (ADRP+ADD/LDR) to 0x14d4f8 table ==')
page_target = 0x14d4f8 & ~0xfff
refs = []
for nm, sva, svs, sra, srs in exec_secs:
    blob = d[sra:sra + srs]
    for i in range(0, len(blob) - 12, 4):
        w = struct.unpack_from('<I', blob, i)[0]
        if (w & 0x9f000000) != 0x90000000:
            continue
        immhi = (w >> 5) & 0x7ffff
        immlo = (w >> 29) & 3
        imm = (immhi << 2) | immlo
        if imm & (1 << 20):
            imm -= 1 << 21
        pc = sva + i
        page = (pc & ~0xfff) + (imm << 12)
        if page != page_target:
            continue
        w2 = struct.unpack_from('<I', blob, i + 4)[0]
        if (w2 & 0x7f800000) == 0x11000000:
            imm12 = (w2 >> 10) & 0xfff
            if page + imm12 == 0x14d4f8:
                refs.append((pc, 'ADRP+ADD', w, w2))
        if (w2 & 0xffc00000) == 0xf9400000:
            imm12 = (w2 >> 10) & 0xfff
            if page + imm12 * 8 == 0x14d4f8:
                refs.append((pc, 'ADRP+LDR', w, w2))
print('  refs:', len(refs))
for pc, kind, w, w2 in refs:
    f = func_of(pc)
    print('    %s @ %#x func %s' % (kind, pc, ('%#x-%#x' % f) if f else '?'))

print('\n== ADRP+ADD/LDR xrefs to CP-init function addresses ==')
for target_rva in (0x2b5c80, 0x2b4be0, 0x2b74e0, 0x2b6a60, 0x2b6a10, 0x2b6410, 0x2b73c0, 0x2b6de0, 0x1d0b0):
    page_t = target_rva & ~0xfff
    hits = []
    for nm, sva, svs, sra, srs in exec_secs:
        blob = d[sra:sra + srs]
        for i in range(0, len(blob) - 12, 4):
            w = struct.unpack_from('<I', blob, i)[0]
            if (w & 0x9f000000) != 0x90000000:
                continue
            immhi = (w >> 5) & 0x7ffff
            immlo = (w >> 29) & 3
            imm = (immhi << 2) | immlo
            if imm & (1 << 20):
                imm -= 1 << 21
            pc = sva + i
            page = (pc & ~0xfff) + (imm << 12)
            if page != page_t:
                continue
            w2 = struct.unpack_from('<I', blob, i + 4)[0]
            if (w2 & 0x7f800000) == 0x11000000:
                imm12 = (w2 >> 10) & 0xfff
                if page + imm12 == target_rva:
                    hits.append((pc, 'ADRP+ADD', i))
                    continue
            if (w2 & 0xffc00000) == 0xf9400000:
                imm12 = (w2 >> 10) & 0xfff
                if page + imm12 * 8 == target_rva:
                    hits.append((pc, 'ADRP+LDR', i))
    print('  target %#x: %d code refs' % (target_rva, len(hits)))
    for pc, kind, _ in hits:
        f = func_of(pc)
        print('    %s @%#x func %s' % (kind, pc, ('%#x-%#x' % f) if f else '?'))

print('\n== loads/stores of ops-table offsets 0x11e0..0x12c0 (any base, unsigned offset) ==')
for nm, sva, svs, sra, srs in exec_secs:
    blob = d[sra:sra + srs]
    for i in range(0, len(blob) - 4, 4):
        w = struct.unpack_from('<I', blob, i)[0]
        for base_op, scale, kind in ((0xf9400000, 8, 'ldr x'), (0xb9400000, 4, 'ldr w'),
                                     (0xf9000000, 8, 'str x'), (0xb9000000, 4, 'str w')):
            if (w & 0xffc00000) == base_op:
                imm12 = (w >> 10) & 0xfff
                byte = imm12 * scale
                if 0x11e0 <= byte < 0x12c8:
                    print('    %s rva %#x %08x %s%d,[x%d,#%#x]' %
                          (nm, sva + i, w, kind, w & 0x1f, (w >> 5) & 0x1f, byte))

print('\n== LDR(register, LSL#3) + blr sites (possible dynamic ops dispatch) ==')
found = 0
for nm, sva, svs, sra, srs in exec_secs:
    blob = d[sra:sra + srs]
    for i in range(0, len(blob) - 20, 4):
        w = struct.unpack_from('<I', blob, i)[0]
        if (w & 0xffe00c00) != 0xf8600800:
            continue
        rt = w & 0x1f
        nxt = [struct.unpack_from('<I', blob, i + 4 * k)[0] for k in range(4)]
        if any(x == (0xd63f0000 | (rt << 5)) for x in nxt):
            f = func_of(sva + i)
            print('    rva %#x %08x func %s seq %s' % (sva + i, w, ('%#x-%#x' % f) if f else '?',
                                                        ' '.join('%08x' % x for x in nxt)))
            found += 1
print('  total:', found)

print('\n== CP-init chain: call targets (to check sync primitives / IRQL changes) ==')
for label, (b, e) in (('FUN_1402b4040 (CP core)', (0x2b4040, 0x2b4618)),
                      ('FUN_1402b4be0', (0x2b4be0, 0x2b5520)),
                      ('FUN_1402b5c80', (0x2b5c80, 0x2b6410)),
                      ('FUN_1402b4618', (0x2b4618, 0x2b4bc0))):
    code = d[off(b):off(b) + (e - b)]
    tgts = {}
    for ins in md.disasm(code, b):
        if ins.mnemonic in ('bl', 'b') and ins.op_str.startswith('#'):
            t = int(ins.op_str[1:], 16)
            tgts[t] = tgts.get(t, 0) + 1
    print('  %s (size %#x): %d direct targets' % (label, e - b, len(tgts)))
    for t in sorted(tgts):
        nm = imps.get(t) if False else None
        print('    -> %#x x%d' % (t, tgts[t]))

print('\n== imports (HAL/ntoskrnl) that are sync/wait primitives, with IAT RVAs ==')
for entry in pe.DIRECTORY_ENTRY_IMPORT:
    mod = entry.dll.decode()
    for imp in entry.imports:
        nm = imp.name.decode() if imp.name else '?'
        low = nm.lower()
        if any(k in low for k in ('spinlock', 'raiseirql', 'lowerirql', 'stall', 'delay', 'waitfor', 'mutex', 'interrupt', 'dpc', 'ktimer')):
            print('  %#x %s!%s' % (imp.address - IMG if imp.address else -1, mod, nm))
