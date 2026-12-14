#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only part 2: call graph / how FUN_14001d0b0 address is materialised /
scan of KeStallExecutionProcessor call sites / ops-table slot users.
"""
import capstone, pefile, struct

PATH = r'C:\elish-pc\work\dev\gpu-qcdx-p2\qcdxkm8250-s4a.base.sys'
d = open(PATH, 'rb').read()
pe = pefile.PE(PATH, fast_load=False)
IMG = pe.OPTIONAL_HEADER.ImageBase
secs = []
for s in pe.sections:
    secs.append((s.Name.rstrip(b'\0').decode(), s.VirtualAddress, s.Misc_VirtualSize,
                 s.PointerToRawData, s.SizeOfRawData, s.Characteristics))
last_raw_end = max(s[3] + s[4] for s in secs)

def off(rva):
    for nm, va, vs, ra, rs, ch in secs:
        if va <= rva < va + min(vs, rs):
            return ra + rva - va
    raise SystemExit('RVA %#x unmapped' % rva)

def sec_at_rva(rva):
    for nm, va, vs, ra, rs, ch in secs:
        if va <= rva < va + max(vs, rs):
            return nm, va, vs, ra, rs, ch
    return None

exec_secs = [(s[0], s[1], s[2], s[3], s[4]) for s in secs if s[5] & 0x20000000]

# .pdata function list
pd = next(s for s in secs if s[0] == '.pdata')
ent = []
for i in range(pd[4] // 8):
    begin, unw = struct.unpack_from('<II', d, pd[3] + i * 8)
    if begin:
        ent.append(begin)
ent = sorted(set(ent))
starts = []
for k, b in enumerate(ent):
    e = ent[k + 1] if k + 1 < len(ent) else 0x7fffffff
    starts.append((b, e))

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
            tgt = sva + i + imm26 * 4
            if tgt == target:
                out.append((sva + i, 'BL' if op == 0x94000000 else 'B'))
    return out

def caller_chain(target, depth=8, label=''):
    print('  chain for %#x %s:' % (target, label))
    frontier = [target]
    for lvl in range(depth):
        nxt = []
        seen = set()
        for t in frontier:
            for pc, kind in branches_to(t):
                f = func_of(pc)
                key = (pc, f)
                if key in seen:
                    continue
                seen.add(key)
                print('    L%d %s @%#x -> %#x ; caller func %s' %
                      (lvl, kind, pc, t, ('%#x-%#x' % (f[0], f[1])) if f else '?'))
                if f:
                    nxt.append(f[0])
        if not nxt:
            print('    (no more direct callers at L%d)' % lvl)
            break
        frontier = sorted(set(nxt))
    print()

print('== caller chains ==')
caller_chain(0x1d0b0, 1, 'FUN_14001d0b0')
caller_chain(0x2b4040, 6, 'FUN_1402b4040 (CP init core)')
caller_chain(0x2b4618, 3, 'FUN_1402b4618 (CP init wrapper)')

print('== who contains 0x294800 / stack-relevant RVAs ==')
for r in (0x294800, 0x2941ec, 0x29cdd8):
    f = func_of(r)
    print('  %#x -> %s' % (r, ('%#x-%#x' % f) if f else '?'))

print('\n== disasm FUN_1402b7210 (ops-table registration, expects ADRP/ADD or MOVZ/MOVK to FUN_14001d0b0) ==')
f = func_of(0x2b7210)
code = d[off(f[0]):off(f[0]) + (f[1] - f[0])]
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
md.detail = True
for ins in md.disasm(code, f[0]):
    mark = ''
    if '0x1240' in ins.op_str or '0x14001d0b0' in ins.op_str or '0x1d0b0' in ins.op_str:
        mark = '   <=== slot 0x1240 / FUN_14001d0b0'
    print('  %#08x %08x %-8s %-40s%s' % (ins.address, struct.unpack_from('<I', code, ins.address - f[0])[0],
                                         ins.mnemonic, ins.op_str, mark))

print('\n== how each ops-table slot value is materialised (movz/movk sequences) ==')
# scan for movz 64-bit: 0xD2800000 mask 0xFF800000? MOVZ: 110100101 hw(2) imm16(16) Rd(5): 0xD2800000 base (sf=1)
# MOVK: 0xF2800000
for i in range(0, len(code) - 16, 4):
    w = struct.unpack_from('<I', code, i)[0]
    if (w & 0xff800000) in (0xd2800000, 0x92800000):
        # decode movz/movn
        opc = (w >> 29) & 3
        hw = (w >> 21) & 3
        imm16 = (w >> 5) & 0xffff
        rd = w & 0x1f
        print('  %#08x %08x movz/movn rd=%d imm16=%#x hw=%d opc=%d' % (f[0] + i, w, rd, imm16, hw, opc))

print('\n== scan all KeStallExecutionProcessor(1) call sites: adrp page 0x14a000 + ldr [x,#8] ==')
adrp_ks = []
for nm, sva, svs, sra, srs in exec_secs:
    blob = d[sra:sra + srs]
    for i in range(0, len(blob) - 12, 4):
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
        if tgtpage != 0x14a000:
            continue
        w2 = struct.unpack_from('<I', blob, i + 4)[0]
        # ldr x,[x,imm] 64-bit, imm12 scaled /8
        if (w2 & 0xffc00000) == 0xf9400000:
            imm12 = (w2 >> 10) & 0xfff
            if imm12 in (1,):  # +8 bytes -> 0x14a008
                adrp_ks.append((pc, sva + i + 4, w, w2))
        # also adrp+add to 0x14a008
        if (w2 & 0x7f800000) == 0x11000000:
            imm12 = (w2 >> 10) & 0xfff
            if tgtpage + imm12 == 0x14a008:
                adrp_ks.append((pc, sva + i + 4, w, w2))
print('  adrp 0x14a000 + ldr [x,#8] sites: %d' % len(adrp_ks))
for pc, pc2, w, w2 in adrp_ks:
    f2 = func_of(pc)
    print('    rva %#x/%#x in func %s' % (pc, pc2, ('%#x-%#x' % f2) if f2 else '?'))

print('\n== all LDR/STR with byte offset 0x1240 (any base) ==')
for nm, sva, svs, sra, srs in exec_secs:
    blob = d[sra:sra + srs]
    for i in range(0, len(blob) - 4, 4):
        w = struct.unpack_from('<I', blob, i)[0]
        if (w & 0xffc00000) == 0xf9400000 and ((w >> 10) & 0xfff) == 0x248:
            rt = w & 0x1f
            rn = (w >> 5) & 0x1f
            print('    %s rva %#x %08x ldr x%d,[x%d,#0x1240]' % (nm, sva + i, w, rt, rn))
        if (w & 0xffc00000) == 0xb9400000 and ((w >> 10) & 0xfff) == 0x490:
            rt = w & 0x1f
            rn = (w >> 5) & 0x1f
            print('    %s rva %#x %08x ldr w%d,[x%d,#0x1240]' % (nm, sva + i, w, rt, rn))
        if (w & 0xffc00000) == 0xf9000000 and ((w >> 10) & 0xfff) == 0x248:
            print('    %s rva %#x %08x str x,[x,#0x1240]' % (nm, sva + i, w))
        if (w & 0xffc00000) == 0xb9000000 and ((w >> 10) & 0xfff) == 0x490:
            print('    %s rva %#x %08x str w,[x,#0x1240]' % (nm, sva + i, w))

print('\n== ops-table range 0x11e0..0x12c0 stores (how many, where) ==')
for target_off in range(0x11e0, 0x12c8, 8):
    imm12 = target_off // 8
    hits = []
    for nm, sva, svs, sra, srs in exec_secs:
        blob = d[sra:sra + srs]
        for i in range(0, len(blob) - 4, 4):
            w = struct.unpack_from('<I', blob, i)[0]
            if (w & 0xffc00000) == 0xf9000000 and ((w >> 10) & 0xfff) == imm12:
                hits.append(sva + i)
    if hits:
        f2 = func_of(hits[0])
        print('  off %#x: %d stores, first %#x func %s' % (target_off, len(hits), hits[0],
                                                          ('%#x-%#x' % f2) if f2 else '?'))
