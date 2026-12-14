#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only part 5: who dispatches the ops slots (0x11e0..) and how CP-init is reached
from the DxgkDdiStartDevice-ish function 0x2934b0 (kd stack frame)."""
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

def dis(rva, n, label=''):
    print('  --- %s rva %#x ---' % (label, rva))
    base = rva
    code = d[off(rva):off(rva) + n]
    for ins in md.disasm(code, base):
        print('   %#08x %08x %-8s %s' % (ins.address, struct.unpack_from('<I', code, ins.address - base)[0],
                                         ins.mnemonic, ins.op_str))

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

print('== disasm around ops-slot readers in PAGE ==')
for site in (0x2ac8e0, 0x2acd30, 0x2ad2f0, 0x2ad410, 0x2ae700, 0x2ae9d0, 0x2aeb20):
    dis(site, 0xc0, 'reader area')
    f = func_of(site)
    print('    containing func %s' % (('%#x-%#x' % f) if f else '?'))

print('\n== do ops readers call the loaded pointers (blr)? scan function bodies for blr after ldr ops slots ==')
# check each site: find the ldr and next 20 insns for blr of same reg
sites = []
for nm, sva, svs, sra, srs in exec_secs:
    blob = d[sra:sra + srs]
    for i in range(0, len(blob) - 80, 4):
        w = struct.unpack_from('<I', blob, i)[0]
        if (w & 0xffc00000) != 0xf9400000:
            continue
        imm12 = (w >> 10) & 0xfff
        byte = imm12 * 8
        if not (0x11e0 <= byte < 0x12c8):
            continue
        rt = w & 0x1f
        for k in range(1, 20):
            w2 = struct.unpack_from('<I', blob, i + 4 * k)[0]
            if w2 == (0xd63f0000 | (rt << 5)):
                f = func_of(sva + i)
                sites.append((sva + i, byte, k, f))
                break
print('  ops-slot ldr + blr same reg (within 19 insns): %d' % len(sites))
for pc, byte, k, f in sites:
    print('    rva %#x slot off %#x blr@+%d func %s' % (pc, byte, k * 4, ('%#x-%#x' % f) if f else '?'))

print('\n== caller chain up from functions that read ops slots (looking for StartDevice func 0x2934b0) ==')
# pick containing funcs of the reader sites, walk up direct callers
roots = sorted({func_of(pc)[0] for pc, _, _, _ in sites if func_of(pc)})
print('  reader roots:', ['%#x' % r for r in roots])
seen = set()
frontier = [(r, 0) for r in roots]
for lvl in range(6):
    nxt = []
    print('  level %d:' % lvl)
    for t, l in frontier:
        if (t, l) in seen:
            continue
        seen.add((t, l))
        bs = branches_to(t)
        f = func_of(t)
        if not bs and not any(s[0] == t for s in starts):
            pass
        print('    func %#x caller-count %d' % (t, len(bs)))
        for pc, kind in bs:
            cf = func_of(pc)
            print('      %s @%#x in caller func %s' % (kind, pc, ('%#x-%#x' % cf) if cf else '?'))
            if cf and cf[0] not in [x[0] for x in nxt]:
                nxt.append((cf[0], lvl + 1))
    frontier = nxt
    if not frontier:
        break

print('\n== does the StartDevice-ish function 0x2934b0 reach func that reads ops slots? ==')
f293 = func_of(0x294800)
print('  0x2934b0 func:', '%#x-%#x' % f293)
# collect callees of f293 recursively (depth 2) and compare with roots
def callees(f):
    b, e = f
    out = set()
    code = d[off(b):off(b) + (e - b)]
    for ins in md.disasm(code, b):
        if ins.mnemonic in ('bl', 'b') and ins.op_str.startswith('#'):
            t = int(ins.op_str[1:], 16)
            ff = func_of(t)
            if ff:
                out.add(ff[0])
    return out
lvl1 = callees(f293)
print('  direct callees of StartDevice-ish func (%d):' % len(lvl1))
print('   ', ' '.join('%#x' % x for x in sorted(lvl1)))
lvl2 = set()
for c in lvl1:
    lvl2 |= callees((c, func_of(c)[1]))
print('  level-2 callees (%d)' % len(lvl2))
inters = sorted(set(roots) & (lvl1 | lvl2))
print('  reader-func roots reachable within 2 levels:', ['%#x' % x for x in inters])
# show 2934b0's call targets again with containing func names
