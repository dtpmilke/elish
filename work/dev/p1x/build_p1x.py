# build_p1x.py - p1x = p1w + FAL10-veto (GMU+0x1e3c0 = 1) в существующей пещере p1v (0x3557a0).
# База: p1w (= p1v + D_t из p1t). Замысел: work/tasks/audit-20261117/A-gmu-wake.md, «Кандидаты для p1w», п.1.
# kgsl a650/a650v2 (adreno_a6xx_gmu.c:1055-1057): if (veto_fal10) A6XX_GPU_GMU_CX_GMU_CX_FAL_INTF (0x1F8F0) = 1, ПЕРВОЙ записью a6xx_gmu_fw_start.
# Вендор qcdx писал её в 0x2bc6b8 (str w23,[x9,#0x3c0], только при [ctx+0x1198]==0x71); правка v2m заменила её на SYSRESET=1.
#   hook 0x2bca18  b 0x3557a0  (НЕ меняется)
#   пещера было: 0x3557a0 mov w8,#0x4052 ; 0x3557a4 str w8,[x9,#0xb4] ; 0x3557a8 str wzr,[x9] ; 0x3557ac b 0x2bca1c ; 0x3557b0.. нули
#   пещера стало: ... 0x3557a8 mov w8,#1 ; 0x3557ac str w8,[x9,#0x3c0] ; 0x3557b0 str wzr,[x9] ; 0x3557b4 b 0x2bca1c
# Не подписывать; устройство не трогать. Пишет ТОЛЬКО в свою папку (work/dev/p1x/).
# Запуск:  python C:/elish-pc/work/dev/p1x/build_p1x.py   (capstone в user site; БЕЗ -I)
import struct, hashlib, os, sys, re, random
sys.stdout.reconfigure(encoding='utf-8')
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

HERE = os.path.dirname(os.path.abspath(__file__))
DEV = os.path.normpath(os.path.join(HERE, '..'))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
SRC = os.path.join(DEV, 'p1w', 'qcdxkm8250-s4a-p1w.unsigned.sys')
DST = os.path.join(HERE, 'qcdxkm8250-s4a-p1x.unsigned.sys')
REFS = {   # имя: (путь, sha1)
    'p1r': (os.path.join(DEV, 'p1r', 'qcdxkm8250-s4a-p1r.unsigned.sys'), 'a5d2903e7e0881ee756410f0229ac0b6e35bc871'),
    'p1v': (os.path.join(DEV, 'p1v', 'qcdxkm8250-s4a-p1v.unsigned.sys'), '3858ca933d6af964390cb3f976257168680e329a'),
    'vendor': (os.path.join(ROOT, 'data', 'xe', 'elish-gpu', 'work', 'bin', 'qcdxkm8250.sys'), 'acb5d43fdae36840f0950489ef55ef20cdd33b5e'),
}
IN_SHA1 = '801658aa4e783069644a8d5cf187ee938a8102f6'      # p1w unsigned
KGSL = os.path.join(ROOT, 'data', 'share', 'drv', 'linux-ref', 'xiaomi-elish-r-oss', 'drivers', 'gpu', 'msm')
KGSL_SHA1 = {'adreno_a6xx_gmu.c': '0b0dd8b132370575b16b2a3d852d0742d2e8fa7c', 'adreno-gpulist.h': '0e296ef77f99d91e2a3618a895bb051fc66463f4',
             'a6xx_reg.h': 'e50c99bf348c4f5056051e9d860c957ab86d1460'}
MAINLINE = os.path.join(ROOT, 'data', 'share', 'drv', 'linux-ref', 'v6.6', 'drivers', 'gpu', 'drm', 'msm', 'adreno', 'a6xx_gmu.c')
MAINLINE_SHA1 = '77e682fa7c123a68398b056d1857c6dbc7ed76f6'

IB = 0x140000000
PAGE_VA, PAGE_RP, PAGE_VSZ = 0x25e000, 0x1ca000, 0xf7800
PAGE_END = PAGE_VA + PAGE_VSZ                           # 0x355800
FN_LO, FN_HI = 0x2bc680, 0x2bd0f4                       # функция старта GMU (.pdata)
ENTRY, HOOK, RET = 0x2bca0c, 0x2bca18, 0x2bca1c
CAVE = 0x3557a0
CAVE_END = CAVE + 0x18                                  # 6 слов: 0x3557a0..0x3557b7
TAIL_LO, TAIL_HI = 0x3557a0, 0x355800                   # хвост PAGE от начала пещеры p1v
FREE_LO, FREE_HI = 0x3557b0, 0x355800                   # нули в p1w; сюда ложатся новые слова
P1Q_CAVE_LO, P1Q_CAVE_HI, P1Q_BL = 0x355780, 0x355794, 0x26316c
CFG_OFF, CFG_VAL = 0xb4, 0x4052                          # A6XX_GMU_CM3_CFG 0x1F82D
FAL_OFF, FAL_VAL = 0x3c0, 1                              # A6XX_GPU_GMU_CX_GMU_CX_FAL_INTF 0x1F8F0
assert (0x1F82D - 0x1F800) * 4 == CFG_OFF and (0x1F8F0 - 0x1F800) * 4 == FAL_OFF                  # от CM3_SYSRESET 0x1F800 = GMU+0x1e000
NOP = 0xd503201f

def B(pc, t):
    d = t - pc; assert d % 4 == 0 and -(1 << 27) <= d < (1 << 27), 'b out of range'
    return 0x14000000 | ((d >> 2) & 0x3ffffff)
def movz_w(rt, imm16): assert 0 <= imm16 < 0x10000; return 0x52800000 | (imm16 << 5) | rt
def str_w(rt, rn, off): assert off % 4 == 0 and 0 <= off // 4 < 4096; return 0xb9000000 | ((off // 4) << 10) | (rn << 5) | rt   # str wRt,[xRn,#off]
def imm_txt(v): return '#%d' % v if v < 10 else '#0x%x' % v

def cave_variant(cave=CAVE, order=('cfg', 'fal', 'rst'), cfg_val=CFG_VAL, cfg_off=CFG_OFF, fal_val=FAL_VAL, fal_off=FAL_OFF,
                 scratch=8, fal_base=9, rst='wzr', ret=RET):
    """слова пещеры и ожидаемый текст capstone; параметры нужны только отрицательным контролям"""
    seq = []
    for op in order:
        if op == 'cfg':
            seq += [(movz_w(scratch, cfg_val), 'mov w%d, %s' % (scratch, imm_txt(cfg_val))), (str_w(scratch, 9, cfg_off), 'str w%d, [x9, #0x%x]' % (scratch, cfg_off))]
        elif op == 'fal':
            seq += [(movz_w(scratch, fal_val), 'mov w%d, %s' % (scratch, imm_txt(fal_val))), (str_w(scratch, fal_base, fal_off), 'str w%d, [x%d, #0x%x]' % (scratch, fal_base, fal_off))]
        elif op == 'rst':
            seq.append((0xb900013f, 'str wzr, [x9]') if rst == 'wzr' else (NOP, 'nop'))
        else: raise ValueError(op)
    seq.append((B(cave + 4 * len(seq), ret), 'b #0x%x' % ret))
    return [(cave + 4 * k, w, t) for k, (w, t) in enumerate(seq)]

HOOK_WORD = 0x14026362                                   # b 0x3557a0 (не меняется)
CAVE_NEW = cave_variant()
CAVE_OLD = [0x52880a48, 0xb900b528, 0xb900013f, 0x17fd9c9c, 0, 0]
# литеральный эталон (не из генератора): слова +0/+4 как в p1v; mov w8,#1; str w8,[x9,#0x3c0]; str wzr,[x9]; b 0x2bca1c (на 2 слова дальше, чем b у p1v)
CAVE_LIT = [0x52880a48, 0xb900b528, 0x52800028, 0xb903c128, 0xb900013f, 0x17fd9c9a]
assert [w for _, w, _ in CAVE_NEW] == CAVE_LIT
assert CAVE_LIT[3] == (0xb903c137 & ~31) | 8                                            # вендорская str w23,[x9,#0x3c0] отличается только Rt (23 -> 8)
assert CAVE_LIT[5] == 0x17fd9c9c - 2 and CAVE_OLD[3] == B(CAVE + 0xc, RET)                # возврат: на 2 слова дальше от цели -> imm26 меньше на 2
NEW = {r: w for r, w, _ in CAVE_NEW}
CHANGED = [r for r, w, _ in CAVE_NEW if w != CAVE_OLD[(r - CAVE) // 4]]
assert CHANGED == [0x3557a8, 0x3557ac, 0x3557b0, 0x3557b4]

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM); md.detail = True
def dec(w, rva):
    i = list(md.disasm(struct.pack('<I', w), rva))
    return ('%s %s' % (i[0].mnemonic, i[0].op_str)).strip() if i else '??'
def check_text(items):
    for rva, w, t in items:
        assert dec(w, rva) == t, 'capstone 0x%x: %08x decodes as "%s", want "%s"' % (rva, w, dec(w, rva), t)

def pe_checksum(b):
    pe = struct.unpack_from('<I', b, 0x3c)[0]; ck = pe + 0x58
    d = bytearray(b); d[ck:ck+4] = b'\0\0\0\0'
    if len(d) % 4: d += b'\0' * (4 - len(d) % 4)
    s = 0
    for (w,) in struct.iter_unpack('<I', bytes(d)):
        s += w; s = (s & 0xffffffff) + (s >> 32)
    s = (s & 0xffff) + (s >> 16); s = (s & 0xffff) + (s >> 16)
    return (s + len(b)) & 0xffffffff, ck
def imagehlp_checksum(path):
    """независимая сверка: imagehlp!MapFileAndCheckSumW (Windows); None, если недоступна"""
    try:
        import ctypes
        from ctypes import wintypes
        hs, cs = wintypes.DWORD(), wintypes.DWORD()
        rc = ctypes.windll.imagehlp.MapFileAndCheckSumW(path, ctypes.byref(hs), ctypes.byref(cs))
        return (hs.value, cs.value) if rc == 0 else None
    except Exception:
        return None
def sections(b):
    pe = struct.unpack_from('<I', b, 0x3c)[0]
    n = struct.unpack_from('<H', b, pe + 6)[0]; o = struct.unpack_from('<H', b, pe + 20)[0]
    out = []
    for i in range(n):
        s = pe + 24 + o + 40 * i
        name = b[s:s+8].rstrip(b'\0').decode()
        vsz, va, rsz, rp = struct.unpack_from('<IIII', b, s + 8)
        out.append((name, s, vsz, va, rsz, rp))
    return out
def sec_chars(b, name): return struct.unpack_from('<I', b, [s for s in sections(b) if s[0] == name][0][1] + 36)[0]
def foff(b, rva):
    for name, hdr, vsz, va, rsz, rp in sections(b):
        if va <= rva < va + min(vsz, rsz): return name, rp + rva - va
    raise ValueError(hex(rva))
def word(b, rva): return struct.unpack_from('<I', b, foff(b, rva)[1])[0]
def reloc_hits(b):
    secs = {s[0]: s for s in sections(b)}
    r = secs['.reloc']; end = r[5] + r[2]; p = r[5]; hits = []
    while p < end:
        va, sz = struct.unpack_from('<II', b, p)
        if sz == 0: break
        for k in range((sz - 8) // 2):
            e = struct.unpack_from('<H', b, p + 8 + 2 * k)[0]
            if e >> 12: hits.append((e >> 12, va + (e & 0xfff)))
        p += sz
    return hits
def pdata_entries(b):
    secs = {s[0]: s for s in sections(b)}
    _, _, vsz, va, rsz, rp = secs['.pdata']
    return [e for e in (struct.unpack_from('<II', b, rp + 8 * i) for i in range(vsz // 8)) if e[0]]
def pdata_funcs(b):
    out = []
    for beg, uw in pdata_entries(b):
        if uw & 3: ln = ((uw >> 2) & 0x7ff) * 4                      # packed unwind: FunctionLength в словах
        else:
            _, xo = foff(b, uw); ln = (struct.unpack_from('<I', b, xo)[0] & 0x3ffff) * 4
        out.append((beg, beg + ln))
    return sorted(out)
def pdata_func(b, rva):
    best = None
    for beg, end in pdata_funcs(b):
        if beg <= rva: best = (beg, end)
        else: break
    return best

# ---------------- ссылки ----------------
def all_code_words(b):
    for name, hdr, vsz, va, rsz, rp in sections(b):
        if name not in ('DxKmdAto', '.text', 'PAGE', 'INIT'): continue          # все исполняемые секции
        ln = (min(vsz, rsz) // 4) * 4
        for k, (w,) in enumerate(struct.iter_unpack('<I', b[rp:rp + ln])): yield va + 4 * k, w
def pcrel_target(r, w):
    if (w >> 26) in (0b000101, 0b100101):
        imm = w & 0x3ffffff; imm -= (1 << 26) if imm >> 25 else 0; return r + 4 * imm, 'b/bl'
    op = w >> 24
    if op in (0x54, 0xb4, 0xb5, 0x34, 0x35):
        imm = (w >> 5) & 0x7ffff; imm -= (1 << 19) if imm >> 18 else 0; return r + 4 * imm, 'bcond/cbz'
    if op in (0x36, 0x37, 0xb6, 0xb7):
        imm = (w >> 5) & 0x3fff; imm -= (1 << 14) if imm >> 13 else 0; return r + 4 * imm, 'tbz'
    if (w & 0x3b000000) == 0x18000000:
        imm = (w >> 5) & 0x7ffff; imm -= (1 << 19) if imm >> 18 else 0; return r + 4 * imm, 'ldr-literal'
    if (w & 0x9f000000) == 0x10000000:
        immlo = (w >> 29) & 3; immhi = (w >> 5) & 0x7ffff; imm = (immhi << 2) | immlo; imm -= (1 << 21) if imm >> 20 else 0
        return r + imm, 'adr'
    return None
def refs_into(b, lo, hi, win=16):
    """pc-относительные ссылки в [lo,hi): b/bl/b.cond/cbz/tbz/ldr-literal/adr + adrp с add/ldr/str по тому же регистру в win следующих словах"""
    out = []
    ws = dict(all_code_words(b))
    for r, w in ws.items():
        t = pcrel_target(r, w)
        if t and lo <= t[0] < hi: out.append((r, t[0], t[1]))
        if (w & 0x9f000000) == 0x90000000:
            rd = w & 31; immlo = (w >> 29) & 3; immhi = (w >> 5) & 0x7ffff; imm = ((immhi << 2) | immlo)
            imm -= (1 << 21) if imm >> 20 else 0
            page = (r & ~0xfff) + (imm << 12)
            for j in range(1, win + 1):
                w2 = ws.get(r + 4 * j)
                if w2 is None: break
                if (w2 & 0xff800000) == 0x91000000 and ((w2 >> 5) & 31) == rd:       # add xD,xN,#imm12 (lsl 0)
                    tg = page + ((w2 >> 10) & 0xfff)
                    if lo <= tg < hi: out.append((r + 4 * j, tg, 'adrp+add'))
                elif (w2 & 0xffc00000) in (0xf9400000, 0xb9400000, 0xf9000000, 0xb9000000) and ((w2 >> 5) & 31) == rd:
                    sz = 3 if (w2 >> 30) == 3 else 2
                    tg = page + (((w2 >> 10) & 0xfff) << sz)
                    if lo <= tg < hi: out.append((r + 4 * j, tg, 'adrp+ldst'))
    return sorted(out)
def adrp_pages(b, page):
    """число adrp на страницу page (для справки: покрывает ли win=16 все использования)"""
    n = 0
    for r, w in all_code_words(b):
        if (w & 0x9f000000) == 0x90000000:
            immlo = (w >> 29) & 3; immhi = (w >> 5) & 0x7ffff; imm = ((immhi << 2) | immlo)
            imm -= (1 << 21) if imm >> 20 else 0
            if (r & ~0xfff) + (imm << 12) == page: n += 1
    return n
def abs_ptrs_into(b, ranges):
    """(а) значение каждого сайта .reloc; (б) любые 8-байтные значения в секциях данных; (в) 4-байтные RVA в секциях данных -> попадания в ranges"""
    out = []
    for t, a in reloc_hits(b):
        nm, off = foff(b, a)
        v = struct.unpack_from('<Q', b, off)[0] if t == 10 else struct.unpack_from('<I', b, off)[0]
        for lo, hi in ranges:
            if lo <= v - IB < hi: out.append(('reloc@' + nm, a, v))
    for name, hdr, vsz, va, rsz, rp in sections(b):
        if name in ('.rdata', '.data', 'PAGEDATA', '.pdata'):
            for o in range(rp, rp + min(vsz, rsz) - 7, 4):
                v = struct.unpack_from('<Q', b, o)[0]
                for lo, hi in ranges:
                    if lo <= v - IB < hi: out.append((name, va + o - rp, v))
            for o in range(rp, rp + min(vsz, rsz) - 3, 4):
                v = struct.unpack_from('<I', b, o)[0]
                for lo, hi in ranges:
                    if lo <= v < hi: out.append((name + ':rva32', va + o - rp, v))
    return out
def norm_reg(n): return 'x' + n[1:] if n and n[0] in 'wx' and n[1:].isdigit() else n
def reg_rw(w, rva):
    i = list(md.disasm(struct.pack('<I', w), rva))[0]
    rd, wr = i.regs_access()
    return {norm_reg(i.reg_name(x)) for x in rd}, {norm_reg(i.reg_name(x)) for x in wr}, i
def reg_writes(b, lo, hi, reg):
    out = []
    for r in range(lo, hi, 4):
        w = word(b, r); assert list(md.disasm(struct.pack('<I', w), r)), 'undecodable word in function at 0x%x' % r
        rd, wr, i = reg_rw(w, r)
        if reg in wr: out.append((r, dec(w, r)))
    return out
def gmu1e_accesses(b):
    """прямые ldr/str [xD(,#off)] по базе xD = add xD,xS,#0x1e,lsl #12 (линейно до перезаписи xD, ret/b/br, bl/blr для x0..x18)"""
    ws = dict(all_code_words(b)); out = {}
    for r in sorted(ws):
        w = ws[r]
        if (w & 0xfffffc00) != 0x91407800: continue
        rd = w & 31
        for j in range(1, 400):
            r2 = r + 4 * j; w2 = ws.get(r2)
            if w2 is None: break
            i = list(md.disasm(struct.pack('<I', w2), r2))
            if not i: break
            ins = i[0]
            m = re.search(r'\[x%d(?:, #(0x[0-9a-f]+|\d+))?\]$' % rd, ins.op_str)
            if m and ins.mnemonic in ('ldr', 'str'):
                out[r2] = (ins.mnemonic, ins.op_str.split(',')[0].strip(), int(m.group(1), 0) if m.group(1) else 0, r)
            _, wr = ins.regs_access()
            if 'x%d' % rd in {norm_reg(ins.reg_name(x)) for x in wr}: break
            if ins.mnemonic in ('ret', 'b', 'br'): break
            if ins.mnemonic in ('bl', 'blr') and rd < 19: break
    return out

# ---------------- эмулятор по словам образа (упорядоченный журнал обращений к памяти) ----------------
M64 = (1 << 64) - 1
class EmuErr(AssertionError): pass
def split_ops(s):
    out = []; cur = ''; depth = 0
    for ch in s:
        if ch == '[': depth += 1
        if ch == ']': depth -= 1
        if ch == ',' and depth == 0: out.append(cur.strip()); cur = ''
        else: cur += ch
    out.append(cur.strip()); return out
def immv(t): return int(t.strip().lstrip('#'), 0)
class Emu:
    def __init__(self, img, seed):
        rnd = random.Random(seed)
        self.img = img; self.x = [rnd.getrandbits(64) for _ in range(31)]; self.sp = 0xffffa58000100000 + 16 * rnd.randrange(0x1000)
        self.fl = tuple(rnd.getrandbits(1) for _ in 'NZCV'); self.mem = {}; self.log = []; self.trace = []
    def reg(self, r):
        r = r.strip()
        if r in ('xzr', 'wzr'): return 0
        if r == 'sp': return self.sp
        v = self.x[int(r[1:])]
        return v & 0xffffffff if r[0] == 'w' else v
    def setreg(self, r, v):
        r = r.strip()
        if r in ('xzr', 'wzr'): return
        v &= (0xffffffff if r[0] == 'w' else M64)                 # запись wN обнуляет старшую половину xN
        if r == 'sp': self.sp = v
        else: self.x[int(r[1:])] = v
    def poke(self, a, n, v):
        for i, b in enumerate(v.to_bytes(n, 'little')): self.mem[a + i] = b
    def rd(self, a, n):
        v = int.from_bytes(bytes(self.mem.get(a + i, ((a + i) * 0x9e3779b1 >> 11) & 0xff) for i in range(n)), 'little')
        self.log.append(('R', a, n, v)); return v
    def wr(self, a, n, v):
        v &= (1 << (8 * n)) - 1
        for i, b in enumerate(v.to_bytes(n, 'little')): self.mem[a + i] = b
        self.log.append(('W', a, n, v))
    def cond(self, c):
        N, Z, C, V = self.fl
        t = {'eq': Z, 'ne': not Z, 'hs': C, 'lo': not C, 'mi': N, 'pl': not N, 'hi': C and not Z, 'ls': (not C) or Z,
             'ge': N == V, 'lt': N != V, 'gt': (not Z) and N == V, 'le': Z or N != V}
        if c not in t: raise EmuErr('cond ' + c)
        return bool(t[c])
    def ea(self, t):
        mm = re.match(r'\[(x\d+|sp)(?:, #(-?0x[0-9a-f]+|-?\d+))?\]$', t)
        if not mm: raise EmuErr('addressing ' + t)
        return (self.reg(mm.group(1)) + (int(mm.group(2), 0) if mm.group(2) else 0)) & M64
    def run(self, pc, stops, maxsteps=64, allowed=None):
        steps = 0
        while True:
            if pc in stops: return pc
            if allowed is not None and not any(lo <= pc < hi for lo, hi in allowed):
                raise EmuErr('left the allowed block: pc=0x%x' % pc)
            steps += 1
            if steps > maxsteps: raise EmuErr('step limit: no stop reached, pc=0x%x' % pc)
            try: w = word(self.img, pc)
            except ValueError: raise EmuErr('pc outside image sections: 0x%x' % pc)
            i = list(md.disasm(struct.pack('<I', w), pc))
            if w == 0 or not i: raise EmuErr('undefined word %08x at 0x%x' % (w, pc))
            self.trace.append(pc)
            m = i[0].mnemonic; o = split_ops(i[0].op_str); nxt = pc + 4
            if m == 'nop': pass
            elif m == 'b': nxt = immv(o[0])
            elif m == 'bl': self.x[30] = pc + 4; nxt = immv(o[0])
            elif m == 'ret': nxt = self.x[30]
            elif m.startswith('b.'):
                if self.cond(m[2:]): nxt = immv(o[0])
            elif m in ('cbz', 'cbnz'):
                if (self.reg(o[0]) == 0) == (m == 'cbz'): nxt = immv(o[1])
            elif m == 'mov' and len(o) == 2:
                self.setreg(o[0], immv(o[1]) if o[1].startswith('#') else self.reg(o[1]))
            elif m in ('add', 'sub') and len(o) in (3, 4):
                a = self.reg(o[1])
                if o[2].startswith('#'):
                    v = immv(o[2])
                    if len(o) == 4:
                        if o[3] != 'lsl #12': raise EmuErr(i[0].op_str)
                        v <<= 12
                elif len(o) == 3: v = self.reg(o[2])
                else: raise EmuErr(i[0].op_str)
                self.setreg(o[0], a + v if m == 'add' else a - v)
            elif m == 'orr' and len(o) == 3 and o[2].startswith('#'): self.setreg(o[0], self.reg(o[1]) | immv(o[2]))
            elif m == 'cmp' and len(o) == 2:
                bits = 64 if o[0][0] == 'x' else 32; mask = (1 << bits) - 1
                a = self.reg(o[0]); v = (immv(o[1]) if o[1].startswith('#') else self.reg(o[1])) & mask
                res = (a - v) & mask; sa, sb, sr = a >> (bits - 1), v >> (bits - 1), res >> (bits - 1)
                self.fl = (sr, int(res == 0), int(a >= v), int(sa != sb and sr != sa))
            elif m == 'csel' and len(o) == 4: self.setreg(o[0], self.reg(o[1]) if self.cond(o[3]) else self.reg(o[2]))
            elif m == 'adrp': self.setreg(o[0], immv(o[1]))
            elif m in ('ldr', 'str') and len(o) == 2:
                sz = 8 if o[0][0] == 'x' else 4
                if m == 'ldr' and o[1].startswith('#'):                      # литерал из образа (в журнал не идёт)
                    a = immv(o[1]); v = word(self.img, a)
                    if sz == 8: v |= word(self.img, a + 4) << 32
                    self.setreg(o[0], v)
                elif m == 'ldr': self.setreg(o[0], self.rd(self.ea(o[1]), sz))
                else: self.wr(self.ea(o[1]), sz, self.reg(o[0]))
            else: raise EmuErr('unsupported "%s %s" at 0x%x' % (m, i[0].op_str, pc))
            pc = nxt

CTX = 0xffffd18150000000
LEGACY = (0x00500276, 0x0050026a)                 # литералы 0x2bd10c/0x2bd110: для них ждут 0xBABEFACE, иначе 0x100
def mk(img, seed, chip, gmu):
    e = Emu(img, seed); e.x[20] = CTX
    e.poke(CTX + 0x18, 8, gmu); e.poke(CTX + 0x1138, 4, chip)
    return e
BLK = [(ENTRY, RET), (CAVE, CAVE_END)]             # блок врезки и пещера; всё прочее - выход из блока
def verify(img_r, img_w, img_x, tag, rows=None, n_random=300):
    """исполняет СЛОВА файлов: p1r (исходное поведение), p1w (база), p1x (новое). Эталон журнала задан литералами."""
    rnd = random.Random(20261117)
    cases = [(1, 0x06050002, 0xffffb3812d400000), (2, 0x00500276, 0xffffb3812d400000), (3, 0x0050026a, 0xffffa10000000000),
             (4, 0, 0xfffff8a0deadb000), (5, 0xffffffff, 0x0000000000001000)]
    cases += [(100 + k, rnd.choice((rnd.getrandbits(32),) + LEGACY), (rnd.getrandbits(52) << 12) | 0xffff000000000000 if k % 3 else rnd.getrandbits(64) & ~0xfff)
              for k in range(n_random)]
    for seed, chip, gmu in cases:
        gmu &= M64
        er, ew, ex = mk(img_r, seed, chip, gmu), mk(img_w, seed, chip, gmu), mk(img_x, seed, chip, gmu)
        r0 = list(er.x); f0 = er.fl; sp0 = er.sp
        assert ew.x == r0 and ex.x == r0 and ew.fl == f0 and ex.fl == f0
        # ---- фаза 1: 0x2bca0c -> остановка на 0x2bca1c ----
        for e in (er, ew, ex): assert e.run(ENTRY, stops=(RET,), allowed=BLK) == RET, tag
        assert er.trace == [0x2bca0c, 0x2bca10, 0x2bca14, 0x2bca18], (tag, 'p1r trace')
        assert ew.trace == [0x2bca0c, 0x2bca10, 0x2bca14, 0x2bca18, 0x3557a0, 0x3557a4, 0x3557a8, 0x3557ac], (tag, 'p1w trace')
        assert ex.trace == [0x2bca0c, 0x2bca10, 0x2bca14, 0x2bca18, 0x3557a0, 0x3557a4, 0x3557a8, 0x3557ac, 0x3557b0, 0x3557b4], \
            (tag, 'p1x trace', [hex(x) for x in ex.trace])
        S = lambda a: (gmu + a) & M64
        assert er.log == [('R', CTX + 0x18, 8, gmu), ('W', S(0x1e000), 4, 0)], (tag, 'p1r log')
        assert ew.log == [('R', CTX + 0x18, 8, gmu), ('W', S(0x1e0b4), 4, 0x4052), ('W', S(0x1e000), 4, 0)], (tag, 'p1w log')
        assert ex.log == [('R', CTX + 0x18, 8, gmu), ('W', S(0x1e0b4), 4, 0x4052), ('W', S(0x1e3c0), 4, 1), ('W', S(0x1e000), 4, 0)], \
            (tag, 'access log (order/addr/value)', [(k, hex(a), n, hex(v)) for k, a, n, v in ex.log])
        assert ex.x[9] == ew.x[9] == er.x[9] == S(0x1e000) and ex.x[10] == ew.x[10] == er.x[10] == 0, (tag, 'x9/x10')
        dw = {r for r in range(31) if ex.x[r] != ew.x[r]}
        assert dw == {8} and ew.x[8] == 0x4052 and ex.x[8] == 1, (tag, 'x0..x30 p1x vs p1w differ not only in x8', sorted(dw), hex(ex.x[8]))
        dr = {r for r in range(31) if ex.x[r] != er.x[r]}
        assert dr <= {8} and er.x[8] == gmu, (tag, 'registers differing from p1r at 0x2bca1c', sorted(dr))
        chg = {r for r in range(31) if ex.x[r] != r0[r]}
        assert chg <= {8, 9, 10}, (tag, 'clobbers', sorted(chg))
        assert ex.sp == ew.sp == er.sp == sp0 and ex.fl == ew.fl == er.fl == f0 and ex.x[30] == r0[30], (tag, 'sp/NZCV/x30')
        if rows is not None and seed < 100: rows.append((seed, chip, gmu, list(er.log), list(ew.log), list(ex.log), er.x[8], ew.x[8], ex.x[8], sorted(chg)))
        # ---- фаза 2: 0x2bca1c -> 0x2bca60 (опрос FW_INIT_RESULT): полное состояние, включая x8, одинаково ----
        l0 = [len(e.log) for e in (er, ew, ex)]
        aft = [(RET, 0x2bca60)]
        for e in (er, ew, ex): assert e.run(RET, stops=(0x2bca60,), allowed=aft) == 0x2bca60, tag
        assert ex.x == er.x == ew.x and ex.fl == er.fl == ew.fl and ex.sp == er.sp == ew.sp, (tag, 'state at 0x2bca60')
        tail = [('R', CTX + 0x1138, 4, chip), ('R', CTX + 0x18, 8, gmu)]
        assert er.log[l0[0]:] == ew.log[l0[1]:] == ex.log[l0[2]:] == tail, (tag, 'log after hook')
        assert ex.x[21] == (0xbabeface if chip in LEGACY else 0x100) and ex.x[22] == S(0x1e000) and ex.x[24] == 0x100, (tag, 'w21/x22/w24')
        # ---- пещера отдельно: вход с 0x2bca18 при произвольном x9 ----
        ec = Emu(img_x, seed ^ 0x5a5a); c0 = list(ec.x); cf = ec.fl; csp = ec.sp
        assert ec.run(HOOK, stops=(RET,), allowed=BLK) == RET
        assert ec.log == [('W', (c0[9] + 0xb4) & M64, 4, 0x4052), ('W', (c0[9] + 0x3c0) & M64, 4, 1), ('W', c0[9], 4, 0)], (tag, 'cave log')
        assert {r for r in range(31) if ec.x[r] != c0[r]} <= {8} and ec.x[8] == 1 and ec.fl == cf and ec.sp == csp, (tag, 'cave clobbers')
    return len(cases)

def patched(img, words):
    b = bytearray(img)
    for r, w in words.items(): struct.pack_into('<I', b, foff(img, r)[1], w)
    return bytes(b)
def listing(b, lo, hi, other=None):
    lines = []
    for rva in range(lo, hi, 4):
        w = word(b, rva)
        mark = '   <-- CHANGED' if other is not None and word(other, rva) != w else ''
        lines.append('0x%x  dd=%08x  file=%s  %s%s' % (rva, w, struct.pack('<I', w).hex(), dec(w, rva) if w else 'udf #0 (zero word)', mark))
    return lines

# ---------------- гейты (функции - их же зовут отрицательные контроли) ----------------
def gate_input(b):
    assert hashlib.sha1(b).hexdigest() == IN_SHA1, 'input sha1 mismatch'
    c, ck = pe_checksum(b); st = struct.unpack_from('<I', b, ck)[0]
    assert st == c, 'input PE checksum invalid'
    return st, ck
P1M_BLOCKS = {0x355720: [0x51000e89, 0x35000049, 0xb90632df, 0xb94632c9, 0x17fd1bb6],
              0x355740: [0x350000b7, 0x52800030, 0x528000b1, 0x29004690, 0x17fcfe39, 0xb9000288, 0x17fcfe37],
              0x355760: [0x35000057, 0x17fcfe3e, 0xb9000699, 0x17fcfe3c]}
P1Q_WORDS = [0x51000508, 0x32003d08, 0x11000508, 0xb9002a88, 0xd65f03c0]
def earlier_patches_ok(b):
    for base, ws in P1M_BLOCKS.items():
        for k, w in enumerate(ws): assert word(b, base + 4 * k) == w, 'p1m block word changed at 0x%x' % (base + 4 * k)
    for r in (0x355734, 0x355738, 0x35573c, 0x35575c, 0x355770, 0x355774, 0x355778, 0x35577c): assert word(b, r) == 0, 'gap not zero at 0x%x' % r
    for k, w in enumerate(P1Q_WORDS): assert word(b, P1Q_CAVE_LO + 4 * k) == w, 'p1q cave word changed at 0x%x' % (P1Q_CAVE_LO + 4 * k)
    assert word(b, P1Q_BL) == 0x9403c985 and pcrel_target(P1Q_BL, word(b, P1Q_BL)) == (P1Q_CAVE_LO, 'b/bl'), 'p1q bl changed'
    return True
def gate_slot(b, lo, hi):
    """новые слова [lo,hi) должны лежать в нулевом остатке хвоста PAGE 0x3557b0..0x355800 (p1w): внутри VirtualSize PAGE, ниже PAGEDATA,
    не пересекать пещеру p1v/p1q, без .pdata/.reloc/ссылок/указателей"""
    secs = sections(b); page = [s for s in secs if s[0] == 'PAGE'][0]
    _, _, pvsz, pva, prsz, prp = page
    assert (pvsz, prsz, pva, prp) == (PAGE_VSZ, PAGE_VSZ, PAGE_VA, PAGE_RP), 'PAGE layout'
    nxt = min(s[3] for s in secs if s[3] > pva); assert nxt == 0x356000 and pva + pvsz <= nxt, 'PAGE end / next section'
    assert lo % 4 == 0 and hi % 4 == 0 and pva <= lo < hi <= pva + pvsz, 'slot outside PAGE VirtualSize'
    assert FREE_LO <= lo and hi <= FREE_HI, 'slot outside the zero tail 0x%x..0x%x (overlaps cave p1v / p1q or beyond the end)' % (FREE_LO, FREE_HI)
    for r in range(lo, hi, 4): assert foff(b, r)[0] == 'PAGE' and word(b, r) == 0, 'slot not zero at 0x%x' % r
    t = b[prp + (FREE_LO - pva): prp + (FREE_HI - pva)]
    assert t == bytes(len(t)), 'PAGE tail 0x%x..0x%x not zero' % (FREE_LO, FREE_HI)
    assert FREE_HI - hi >= 8, 'no zero gap after slot'
    funcs = pdata_funcs(b)
    assert not [f for f in funcs if f[0] < FREE_HI and f[1] > FREE_LO], '.pdata covers PAGE tail'
    for tp, a in reloc_hits(b):
        assert not (FREE_LO - 7 <= a < FREE_HI + 7), 'reloc entry in/near PAGE tail: 0x%x' % a
    assert refs_into(b, FREE_LO, FREE_HI) == [], ('code refs into zero tail', refs_into(b, FREE_LO, FREE_HI))
    assert abs_ptrs_into(b, [(FREE_LO, FREE_HI)]) == [], 'absolute pointer / rva32 into zero tail'
    return [f for f in funcs if f[1] <= FREE_LO][-1]
def check_diff(old, new, exp_rvas, ck):
    """diff по dword: только checksum + ожидаемые слова; заголовок, заголовки секций и все секции, кроме PAGE, идентичны"""
    assert len(new) == len(old), 'size changed'
    diff = [i for i in range(len(new)) if new[i] != old[i]]
    dwords = sorted(set(i & ~3 for i in diff))
    exp = {ck} | {foff(old, r)[1] for r in exp_rvas}
    assert set(dwords) == exp, ('unexpected diff set', [hex(x) for x in sorted(set(dwords) ^ exp)])
    assert sections(new) == sections(old), 'section headers changed'
    first_raw = min(s[5] for s in sections(old))
    assert all(ck <= i < ck + 4 for i in diff if i < first_raw), 'header changed beyond checksum'
    assert new[0x400:first_raw] == old[0x400:first_raw]
    for s in sections(old):
        if s[0] == 'PAGE': continue
        assert new[s[5]:s[5] + s[4]] == old[s[5]:s[5] + s[4]], s[0] + ' changed'
    pg = [s for s in sections(old) if s[0] == 'PAGE'][0]
    assert all(pg[5] <= i < pg[5] + pg[4] or ck <= i < ck + 4 for i in diff), 'diff outside PAGE/checksum'
    last = max(s[5] + s[4] for s in sections(old))
    assert new[last:] == old[last:], 'overlay changed'
    return diff, dwords

def build(g):
    """чистая функция: p1w -> p1x (6 слов пещеры + контрольная сумма)"""
    h = bytearray(g)
    for r, w in NEW.items():
        nm, off = foff(g, r); assert nm == 'PAGE'
        assert word(g, r) == CAVE_OLD[(r - CAVE) // 4]
        struct.pack_into('<I', h, off, w)
    c2, ck2 = pe_checksum(bytes(h)); struct.pack_into('<I', h, ck2, c2)
    return bytes(h), c2

def rd_ref(name):
    p, sha = REFS[name]; d = open(p, 'rb').read()
    assert hashlib.sha1(d).hexdigest() == sha, '%s sha1 mismatch' % name
    return d

# ===================================================================== main
g = open(SRC, 'rb').read()
st, ck = gate_input(g)
print('p1w sha1 %s size %d stored checksum %s = calc' % (IN_SHA1, len(g), hex(st)))
prev = open(DST, 'rb').read() if os.path.exists(DST) else None
r_p1r, r_p1v, r_ven = rd_ref('p1r'), rd_ref('p1v'), rd_ref('vendor')
print('reference inputs (sha1 verified): p1r %s, p1v %s, vendor qcdx %s' % (REFS['p1r'][1][:8], REFS['p1v'][1][:8], REFS['vendor'][1][:8]))

# ---- секции ----
secs = sections(g)
assert [(s[0], s[3], s[5]) for s in secs if s[0] in ('.text', 'PAGE', 'PAGEDATA')] == [('.text', 0x2000, 0x600), ('PAGE', PAGE_VA, PAGE_RP), ('PAGEDATA', 0x356000, 0x2c1800)]
assert sec_chars(g, 'PAGE') == 0x60000020 and sec_chars(g, '.text') == 0x68000020
print('sections: PAGE va 0x%x vsz=rsz 0x%x raw 0x%x chars 0x60000020 (CODE|EXEC|READ); end of mapped PAGE 0x%x; next section PAGEDATA 0x356000' % (PAGE_VA, PAGE_VSZ, PAGE_RP, PAGE_END))

# ---- связь p1w с p1v: PAGE и всё, кроме .text, идентичны (p1w = p1v + D_t) ----
assert len(r_p1v) == len(g) and sections(r_p1v) == sections(g)
dvw = [i for i in range(len(g)) if g[i] != r_p1v[i] and not (ck <= i < ck + 4)]
tx = [s for s in secs if s[0] == '.text'][0]
assert dvw and all(tx[5] <= i < tx[5] + tx[4] for i in dvw), 'p1w differs from p1v outside .text'
assert g[PAGE_RP:PAGE_RP + PAGE_VSZ] == r_p1v[PAGE_RP:PAGE_RP + PAGE_VSZ], 'PAGE of p1w != PAGE of p1v'
print('p1w vs p1v: %d bytes differ, all in .text (D_t); PAGE (hook, cave, p1m/p1q blocks) byte-identical to p1v' % len(dvw))

# ---- старые слова: врезка, пещера, контекст ----
CONTEXT = {
    0x2bc69c: (0xaa0003f4, 'mov x20, x0'),                       # x20 = контекст (единственное определение в функции)
    0x2bc9c4: (0xb9464aa8, 'ldr w8, [x21, #0x648]'),
    0x2bc9d0: (0x340001e9, 'cbz w9, #0x2bca0c'),                 # единственная ссылка на 0x2bca0c
    0x2bca08: (0x17ffffe9, 'b #0x2bc9ac'),                       # безусловный: падения в 0x2bca0c сверху нет
    0x2bca0c: (0xf9400e88, 'ldr x8, [x20, #0x18]'),              # x8 = база GMU
    0x2bca10: (0x5280000a, 'mov w10, #0'),                       # w10 живёт до 0x2bca40
    0x2bca14: (0x91407909, 'add x9, x8, #0x1e, lsl #12'),        # x9 = GMU+0x1e000
    0x2bca18: (HOOK_WORD, 'b #0x3557a0'),
    0x2bca1c: (0xb9513a88, 'ldr w8, [x20, #0x1138]'),            # w8 переопределяется (x8 мёртв на врезке)
    0x2bca20: (0x18003769, 'ldr w9, #0x2bd10c'),
    0x2bca24: (0x6b09011f, 'cmp w8, w9'),
    0x2bca40: (0x7100015f, 'cmp w10, #0'),                       # читает w10
    0x2bca60: (0xb94072c8, 'ldr w8, [x22, #0x70]'),              # опрос FW_INIT_RESULT
    0x2bc6a0: (0xb9519a88, 'ldr w8, [x20, #0x1198]'),
    0x2bc6a4: (0x52800037, 'mov w23, #1'),
    0x2bc6a8: (0x7101c51f, 'cmp w8, #0x71'),
    0x2bc6ac: (0x54000081, 'b.ne #0x2bc6bc'),                    # у вендора FAL10 писалась только при семействе 0x71
    0x2bc6b0: (0xf9400e88, 'ldr x8, [x20, #0x18]'),
    0x2bc6b4: (0x91407909, 'add x9, x8, #0x1e, lsl #12'),
    0x2bc6b8: (0xb9000137, 'str w23, [x9]'),                     # v2m: SYSRESET = 1 (вместо вендорской FAL10)
    0x2b68cc: (0xb940b509, 'ldr w9, [x8, #0xb4]'),               # NMI RMW (cooperative reset)
    0x2b68e4: (0xb900b54b, 'str w11, [x10, #0xb4]'),
    0x2b4e0c: (0x94001e1d, 'bl #0x2bc680'),
}
for r, (w, t) in CONTEXT.items():
    assert foff(g, r)[0] == 'PAGE' and word(g, r) == w and dec(w, r) == t, 'context mismatch at 0x%x: %08x "%s"' % (r, word(g, r), dec(word(g, r), r))
assert [word(g, r) for r in (0x2bd10c, 0x2bd110, 0x2bd114, 0x2bd118)] == [0x00500276, 0x0050026a, 0xbabeface, 0x000186a0]
assert foff(g, HOOK) == ('PAGE', 0x228a18) and foff(g, CAVE) == ('PAGE', 0x2c17a0)
assert [word(g, CAVE + 4 * k) for k in range(6)] == CAVE_OLD, 'old cave words (p1v) differ'
assert [word(r_p1v, CAVE + 4 * k) for k in range(6)] == CAVE_OLD and word(r_p1v, HOOK) == HOOK_WORD
check_text([(CAVE + 4 * k, w, t) for k, (w, t) in enumerate(zip(CAVE_OLD[:4], ['mov w8, #0x4052', 'str w8, [x9, #0xb4]', 'str wzr, [x9]', 'b #0x2bca1c']))])
earlier_patches_ok(g)
print('old words: hook 0x%x = %08x "b 0x3557a0" (unchanged); cave 0x%x..0x%x = %s, 0x3557b0..0x3557ff zero; %d context words (text by capstone) + 4 literals' % (
    HOOK, HOOK_WORD, CAVE, CAVE + 0xf, ' '.join('%08x' % w for w in CAVE_OLD[:4]), len(CONTEXT)))

# ---- вендорский оригинал: где и как писалась FAL10 ----
VEN = {0x2bc6a8: (0x7101c51f, 'cmp w8, #0x71'), 0x2bc6ac: (0x54000081, 'b.ne #0x2bc6bc'), 0x2bc6b4: (0x91407909, 'add x9, x8, #0x1e, lsl #12'), 0x2bc6b8: (0xb903c137, 'str w23, [x9, #0x3c0]')}
for r, (w, t) in VEN.items(): assert word(r_ven, r) == w and dec(w, r) == t, 'vendor word 0x%x' % r
assert str_w(23, 9, FAL_OFF) == 0xb903c137 and (word(r_ven, 0x2bc6b8) ^ CAVE_LIT[3]) == (23 ^ 8)       # отличие только в поле Rt
print('vendor qcdx (acb5d43f): 0x2bc6b8 = b903c137 "str w23,[x9,#0x3c0]" (w23 = 1 from 0x2bc6a4), only when [ctx+0x1198] == 0x71 (0x2bc6a8/0x2bc6ac); p1w has b9000137 there (v2m: SYSRESET = 1)')
print('new str word b903c128 differs from the vendor word only in Rt (23 -> 8)')

# ---- путь к врезке ----
refs_hook = refs_into(g, ENTRY, 0x2bca20)
assert refs_hook == [(0x2bc9d0, ENTRY, 'bcond/cbz'), (CAVE + 0xc, RET, 'b/bl')], refs_hook         # в p1w: cbz и возврат из пещеры
assert pdata_func(g, HOOK) == (FN_LO, FN_HI)
x20w = reg_writes(g, FN_LO, FN_HI, 'x20')
assert x20w == [(0x2bc69c, 'mov x20, x0'), (0x2bd0ec, 'ldp x19, x20, [sp], #0x50')], x20w
print('hook path: only refs into 0x2bca0c..0x2bca1c are cbz @0x2bc9d0 and the cave return; x9 = [x20+0x18] + 0x1e000 (0x2bca0c, 0x2bca14); x20 = x0 single def @0x2bc69c in 0x%x..0x%x' % (FN_LO, FN_HI))
print('NOTE: the cave runs on every pass through 0x2bca18 (NOT under [ctx+0x1198] == 0x71, unlike the vendor write); on elish 0x71 is hardwired (v2 @0x2aee94)')

# ---- прямые обращения к +0x3c0 (FAL_INTF) ----
acc = gmu1e_accesses(g)
fal_acc = sorted((r, v[0], v[1]) for r, v in acc.items() if v[2] == 0x3c0)
assert fal_acc == [], fal_acc
lit = [r for r, w in all_code_words(g) if w in (0x1e3c0, 0x1F8F0)]
assert lit == [], lit
print('p1w: no direct access to GMU+0x1e3c0 (add ...#0x1e,lsl#12 bases, linear scan) and no literal 0x1e3c0/0x1F8F0 in code; after p1x the only writer = the cave (not visible to the linear scan: base x9 is set before the b)')

# ---- слот ----
near = gate_slot(g, 0x3557b0, 0x3557b8)
rl = reloc_hits(g)
assert all(t == 10 for t, a in rl) and all(foff(g, a)[0] in ('.rdata', '.data', 'PAGEDATA') for t, a in rl)
for t, a in rl:
    for r in CHANGED: assert not (a - 7 <= r <= a + 7), 'reloc at %x near %x' % (a, r)
refs_tail = refs_into(g, TAIL_LO, TAIL_HI)
assert refs_tail == [(HOOK, CAVE, 'b/bl')], refs_tail                      # в хвост (с начала пещеры) ведёт ТОЛЬКО врезка, и именно на +0
assert abs_ptrs_into(g, [(TAIL_LO, TAIL_HI)]) == []
n_adrp = adrp_pages(g, 0x355000)
print('new words slot 0x3557b0..0x3557b7: zero in p1w, inside PAGE VirtualSize (end 0x%x), below PAGEDATA; zero tail 0x3557b0..0x355800 (80 bytes) kept 72 bytes free after the change (0x3557b8..0x3557ff); '
      '.pdata nearest below 0x%x..0x%x; %d reloc entries (DIR64 in .rdata/.data/PAGEDATA), none within +-7 bytes; refs into 0x%x..0x%x: ONLY %s (b/bl/b.cond/cbz/tbz/ldr-literal/adr/adrp+add|ldst, window 16; %d adrp -> page 0x355000 checked); '
      'no reloc value / abs64 / rva32 into the tail' % (PAGE_END, near[0], near[1], len(rl), TAIL_LO, TAIL_HI, ['0x%x->0x%x %s' % x for x in refs_tail], n_adrp))

# ---- кодировки, дальность, статика пещеры ----
check_text(CAVE_NEW)
assert pcrel_target(CAVE + 0x14, CAVE_NEW[5][1]) == (RET, 'b/bl') and word(g, HOOK) == B(HOOK, CAVE)
print('branch range: cave 0x%x -> 0x%x = %+#x (limit +-0x8000000); hook 0x%x -> 0x%x unchanged' % (CAVE + 0x14, RET, RET - (CAVE + 0x14), HOOK, CAVE))
cw = set(); cr = set(); cflags = False
for r, w, t in CAVE_NEW:
    rd_, wr_, _i = reg_rw(w, r); cw |= wr_; cr |= rd_
    assert _i.mnemonic in ('mov', 'str', 'b'), _i.mnemonic
assert cw == {'x8'} and cr <= {'x8', 'x9', 'xzr', 'wzr'}, (sorted(cw), sorted(cr))
rd_, wr_, _i = reg_rw(word(g, RET), RET)
assert 'x8' in wr_ and 'x8' not in rd_ and _i.op_str.startswith('w8,'), 'x8 is not dead at 0x2bca1c'
print('cave static: writes only x8 (scratch), reads x8/x9, mov/str/b only (no NZCV, sp, x30, calls); x8 redefined at 0x2bca1c (ldr w8,[x20,#0x1138]) before any read; w10 (live until 0x2bca40) and x9 not written')

# ---- сверка с kgsl / mainline (по исходникам, не по памяти) ----
def kgsl_check():
    for nm, sha in KGSL_SHA1.items(): assert hashlib.sha1(open(os.path.join(KGSL, nm), 'rb').read()).hexdigest() == sha, nm
    gm = open(os.path.join(KGSL, 'adreno_a6xx_gmu.c'), encoding='utf-8', errors='replace').read().split('\n'); L = lambda n: gm[n - 1]
    gl = open(os.path.join(KGSL, 'adreno-gpulist.h'), encoding='utf-8', errors='replace').read().split('\n'); G = lambda n: gl[n - 1]
    rg = open(os.path.join(KGSL, 'a6xx_reg.h'), encoding='utf-8', errors='replace').read().split('\n')
    assert 'if (a6xx_core->veto_fal10)' in L(1056) and 'A6XX_GPU_GMU_CX_GMU_CX_FAL_INTF, 0x1);' in L(1057)
    assert 'A6XX_GMU_GENERAL_7, 1' in L(1062) and '_load_gmu_rpmh_ucode' in L(1066) and 'a6xx_rpmh_power_on_gpu' in L(1068)
    assert 'A6XX_GMU_CM3_CFG, 0x4052' in L(1108) and 'a6xx_gmu_start(device)' in L(1137) and 'A6XX_GMU_CM3_SYSRESET, 0)' in L(388)
    assert 'static int a6xx_gmu_fw_start' in L(1045) and 'static int a6xx_gmu_start' in L(363)
    for ln, nm in ((1223, 'a650'), (1252, 'a650v2'), (1057, 'a620')):
        assert '.veto_fal10 = true' in G(ln)
        k = ln
        while 'static const struct adreno_a6xx_core adreno_gpu_core_' not in G(k): k -= 1
        assert G(k).split('adreno_gpu_core_')[1].split(' ')[0] == nm, (ln, G(k))
    assert '0x1F8F0' in rg[1080] and 'FAL_INTF' in rg[1080]
    users = []
    for fn in sorted(os.listdir(KGSL)):
        if fn.endswith(('.c', '.h')):
            for i, ln in enumerate(open(os.path.join(KGSL, fn), encoding='utf-8', errors='replace').read().split('\n')):
                if 'FAL_INTF' in ln or 'veto_fal10' in ln: users.append('%s:%d' % (fn, i + 1))
    assert sorted(users) == sorted(['a6xx_reg.h:1081', 'adreno_a6xx_gmu.c:1056', 'adreno_a6xx_gmu.c:1057', 'adreno-gpulist.h:1057', 'adreno-gpulist.h:1223', 'adreno-gpulist.h:1252', 'adreno_a6xx.h:59', 'adreno_a6xx.h:60']), users
    return users
def mainline_check():
    assert hashlib.sha1(open(MAINLINE, 'rb').read()).hexdigest() == MAINLINE_SHA1
    m = open(MAINLINE, encoding='utf-8', errors='replace').read().split('\n'); L = lambda n: m[n - 1]
    assert 'adreno_is_a650_family' in L(753) and 'FALNEXT_INTF, 1' in L(754) and 'GMU_CX_FAL_INTF, 1' in L(755)
    assert 'REG_A6XX_GMU_CM3_CFG, 0x4052' in L(793) and 'a6xx_gmu_start(gmu)' in L(814) and 'REG_A6XX_GMU_CM3_SYSRESET, 0' in L(225)
try:
    users = kgsl_check(); mainline_check(); KG_OK = True
except FileNotFoundError as ex:
    KG_OK = False; print('WARN: kgsl/mainline sources not found, source cross-check skipped:', ex)
if KG_OK:
    print('kgsl cross-check OK (sha1-pinned sources): FAL10 write adreno_a6xx_gmu.c:1056-1057 (first in a6xx_gmu_fw_start:1045) < GENERAL_7 :1062 < RPMh ucode/power_on :1064-1068 < CM3_CFG=0x4052 :1108 < a6xx_gmu_start :1137 -> SYSRESET=0 :388; '
          'veto_fal10 = true only in a650 (adreno-gpulist.h:1223), a650v2 (:1252), a620 (:1057); only users of FAL_INTF/veto_fal10 in msm/: %s' % ', '.join(users))
    print('mainline v6.6 cross-check OK: a6xx_gmu.c:753-755 (a650 family: FALNEXT_INTF=1, FAL_INTF=1, first in a6xx_gmu_fw_start) < CM3_CFG :793 < a6xx_gmu_start :814 (SYSRESET=0 :225)')

# ---- применение ----
h, c2 = build(g)
h2, c2b = build(g)
assert h == h2 and c2 == c2b, 'rebuild in the same process is not deterministic'
open(DST, 'wb').write(h)
sha = hashlib.sha1(h).hexdigest()
print('p1x sha1', sha, 'size', len(h), 'checksum', hex(st), '->', hex(c2))
if prev is not None: print('previous output on disk: %s (%s)' % (hashlib.sha1(prev).hexdigest(), 'identical to the rebuild' if prev == h else 'DIFFERENT - overwritten'))

# ---- перечитывание и diff ----
r_ = open(DST, 'rb').read(); assert hashlib.sha1(r_).hexdigest() == sha and r_ == h
cc, _ = pe_checksum(r_); assert struct.unpack_from('<I', r_, ck)[0] == cc == c2
ih = imagehlp_checksum(DST)
if ih is not None: assert ih == (cc, cc), ('imagehlp checksum', [hex(x) for x in ih], hex(cc))
diff, dwords = check_diff(g, r_, CHANGED, ck)
assert len(dwords) == 5
for r, w in NEW.items(): assert word(r_, r) == w
for r, (w, t) in CONTEXT.items(): assert word(r_, r) == w, 'context changed at %x' % r
assert word(r_, HOOK) == HOOK_WORD and word(r_, CAVE) == 0x52880a48 and word(r_, CAVE + 4) == 0xb900b528
earlier_patches_ok(r_)
for r in range(CAVE_END, TAIL_HI, 4): assert word(r_, r) == 0
refs_after = refs_into(r_, TAIL_LO, TAIL_HI); assert refs_after == [(HOOK, CAVE, 'b/bl')], refs_after           # единственный вход в пещеру: b @0x2bca18 -> +0
refs_hook2 = refs_into(r_, ENTRY, 0x2bca20); assert refs_hook2 == [(0x2bc9d0, ENTRY, 'bcond/cbz'), (CAVE + 0x14, RET, 'b/bl')], refs_hook2
assert refs_into(r_, P1Q_CAVE_LO, P1Q_CAVE_HI) == [(P1Q_BL, P1Q_CAVE_LO, 'b/bl')]
assert [(r, v[0]) for r, v in gmu1e_accesses(r_).items() if v[2] == 0xb4] == [(0x2b68cc, 'ldr'), (0x2b68e4, 'str')]
# .text идентичен p1w (в т.ч. D_t p1t): слова и текст
tx_old = g[tx[5]:tx[5] + tx[4]]; assert r_[tx[5]:tx[5] + tx[4]] == tx_old
print('byte diff p1w -> p1x: %d bytes in %d dwords (4 words + checksum): %s' % (len(diff), len(dwords), ' '.join('%x:%02x->%02x' % (i, g[i], r_[i]) for i in diff)))
print('re-read from disk OK; checksum valid (own algorithm%s); header differs only in checksum; section table identical; all sections except PAGE byte-identical to p1w; '
      'PAGE differs in exactly 4 dwords (file 0x2c17a8, 0x2c17ac, 0x2c17b0, 0x2c17b4); hook 0x2bca18, cave +0/+4, p1m blocks, p1q cave/bl untouched; zero tail 0x3557b8..0x3557ff; '
      'refs after: into tail %s, hook block %s' % ('' if ih is None else ' = imagehlp MapFileAndCheckSumW %s' % hex(ih[1]), ['0x%x->0x%x %s' % x for x in refs_after], ['0x%x->0x%x %s' % x for x in refs_hook2]))

# ---- мини-эмуляция слов готового файла ----
rows = []
ncase = verify(r_p1r, g, r_, 'p1r/p1w/p1x', rows)
print('emulation (%d cases: 5 table + 300 random; words of the three files): p1x writes [GMU+0x1e0b4]=0x4052, THEN [GMU+0x1e3c0]=1, THEN [GMU+0x1e000]=0 (p1w: first and last; p1r: only the last); '
      'returns to 0x2bca1c; at 0x2bca1c x0..x30 except x8, sp, NZCV equal p1r and p1w (x8 scratch = 1 in p1x, 0x4052 in p1w, dead); at 0x2bca60 the full state incl. x8 is equal in all three' % ncase)

# ---- отрицательные контроли (только в памяти; файлы не пишутся) ----
def must_fail(name, fn):
    try: fn()
    except AssertionError as ex: return '%s: FAIL as expected (%s)' % (name, str(ex)[:110].replace('\n', ' '))
    raise SystemExit('NEGATIVE CONTROL DID NOT FAIL: ' + name)
def img_with(items):
    d = {r: w for r, w, _ in items}
    return patched(g, d)
def vfy(items, **kw): return lambda: verify(r_p1r, g, img_with(items), 'nc', n_random=5)
NC = []
NC.append(must_fail('NC1 слот в пещере p1v 0x3557a8 (перекрытие)', lambda: gate_slot(g, 0x3557a8, 0x3557b8)))
NC.append(must_fail('NC2 слот 0x3557fc..0x355804 (за концом VirtualSize PAGE)', lambda: gate_slot(g, 0x3557fc, 0x355804)))
NC.append(must_fail('NC3 слот 0x3557f4..0x3557fc (нет зазора после)', lambda: gate_slot(g, 0x3557f4, 0x3557fc)))
NC.append(must_fail('NC4 слот в области p1q 0x355790', lambda: gate_slot(g, 0x355790, 0x3557a0)))
NC.append(must_fail('NC5 FAL10 записана ПОСЛЕ отпускания сброса (cfg, rst, fal)', vfy(cave_variant(order=('cfg', 'rst', 'fal')))))
NC.append(must_fail('NC6 FAL10 записана ДО CM3_CFG (fal, cfg, rst): порядок kgsl, но не принятый дизайн', vfy(cave_variant(order=('fal', 'cfg', 'rst')))))
NC.append(must_fail('NC7 FAL10 потеряна (p1w без правки)', lambda: verify(r_p1r, g, g, 'nc', n_random=5)))
NC.append(must_fail('NC8 смещение 0x3c4 (FALNEXT_INTF) вместо 0x3c0', vfy(cave_variant(fal_off=0x3c4))))
NC.append(must_fail('NC9 смещение 0x3bc вместо 0x3c0', vfy(cave_variant(fal_off=0x3bc))))
NC.append(must_fail('NC10 значение 0 вместо 1 (вето не взводится)', vfy(cave_variant(fal_val=0))))
NC.append(must_fail('NC11 значение 3 вместо 1', vfy(cave_variant(fal_val=3))))
NC.append(must_fail('NC12 scratch w10 (w10 жив до 0x2bca40)', vfy(cave_variant(scratch=10))))
NC.append(must_fail('NC13 scratch w9 (портит базу x9)', vfy(cave_variant(scratch=9))))
NC.append(must_fail('NC14 FAL10 по базе x8 (scratch) вместо x9', vfy(cave_variant(fal_base=8))))
NC.append(must_fail('NC15 исходная str wzr,[x9] выброшена (nop)', vfy(cave_variant(rst='nop'))))
NC.append(must_fail('NC16 возврат на 0x2bca20 (пропуск ldr w8)', vfy(cave_variant(ret=0x2bca20))))
NC.append(must_fail('NC17 возврат на 0x2bca18 (петля)', vfy(cave_variant(ret=0x2bca18))))
NC.append(must_fail('NC18 CM3_CFG значение 0x4252 (бит NMI взведён)', vfy(cave_variant(cfg_val=0x4252))))
bad = list(CAVE_NEW); bad[3] = (bad[3][0], bad[3][1] ^ 0x400, bad[3][2])
NC.append(must_fail('NC19 искажённое слово пещеры (capstone != текст)', lambda: check_text(bad)))
flip = bytearray(g); flip[0x1000] ^= 1
NC.append(must_fail('NC20 вход с другим sha1 (1 бит)', lambda: gate_input(bytes(flip))))
extra = bytearray(r_); extra[foff(g, 0x1dfb8)[1]] ^= 1
NC.append(must_fail('NC21 лишний изменённый байт в .text (гейт diff)', lambda: check_diff(g, bytes(extra), CHANGED, ck)))
extra2 = bytearray(r_); extra2[foff(g, 0x3557c0)[1]] ^= 1
NC.append(must_fail('NC22 лишний изменённый байт в хвосте PAGE (гейт diff)', lambda: check_diff(g, bytes(extra2), CHANGED, ck)))
NC.append(must_fail('NC23 изменено слово врезки 0x2bca18 (гейт diff: врезка не должна меняться)', lambda: check_diff(g, patched(r_, {HOOK: B(HOOK, 0x3557a4)}), CHANGED, ck)))
NC.append(must_fail('NC24 испорчено слово пещеры p1q (гейт прежних правок)', lambda: earlier_patches_ok(patched(r_, {0x355784: 0x32003d09}))))
ref_extra = patched(r_, {0x3557c4: 0x14000000 | ((CAVE - 0x3557c4) >> 2) & 0x3ffffff})
NC.append(must_fail('NC25 второй вход в пещеру (b в тело пещеры из хвоста): гейт «единственная ссылка»', lambda: (_ for _ in ()).throw(AssertionError('extra ref')) if refs_into(ref_extra, TAIL_LO, TAIL_HI) != [(HOOK, CAVE, 'b/bl')] else None))
for line in NC: print('  ' + line)
assert hashlib.sha1(open(DST, 'rb').read()).hexdigest() == sha, 'output changed during negative controls'
assert verify(r_p1r, g, r_, 'p1r/p1w/p1x (repeat)', n_random=20) == 25
print('negative controls: %d/%d failed as expected; output sha1 re-checked after controls: %s' % (len(NC), len(NC), sha))

# ---- документы ----
outl = ['### base p1w sha1 %s' % IN_SHA1, '### out  qcdxkm8250-s4a-p1x.unsigned.sys sha1 %s' % sha,
        '### RVA = VA - 0x140000000; PAGE file = RVA - 0x94000; dd=слово как покажет kd dd (little-endian), file=байты как в файле', '']
for title, lo, hi in (('hook zone 0x2bca0c-0x2bca30 (function 0x2bc680, GMU start; hook 0x2bca18 unchanged)', 0x2bca0c, 0x2bca30), ('PAGE tail 0x355780-0x3557c0 (p1q cave, p1v cave, free tail)', 0x355780, 0x3557c0)):
    outl.append('== BEFORE (p1w) ' + title); outl += listing(g, lo, hi); outl.append('')
    outl.append('== AFTER (p1x) ' + title); outl += listing(r_, lo, hi, g); outl.append('')
outl.append('== for reference: p1v cave (sha1 %s) 0x3557a0 (same as p1w)' % REFS['p1v'][1]); outl += listing(r_p1v, CAVE, CAVE + 0x10); outl.append('')
outl.append('== for reference: vendor qcdx (sha1 %s) FAL10 write 0x2bc6a4-0x2bc6c0 and p1w/p1x (v2m) same place' % REFS['vendor'][1])
outl += listing(r_ven, 0x2bc6a4, 0x2bc6c0) + ['-- p1x (v2m) --'] + listing(r_, 0x2bc6a4, 0x2bc6c0); outl.append('')
outl.append('== executed order of GMU register writes on the hook path (emulation, words of the files)')
outl.append('p1r: [GMU+0x1e000]=0')
outl.append('p1w: [GMU+0x1e0b4]=0x4052 ; [GMU+0x1e000]=0')
outl.append('p1x: [GMU+0x1e0b4]=0x4052 ; [GMU+0x1e3c0]=1 ; [GMU+0x1e000]=0')
outl.append('p1x pc trace: 0x2bca0c 0x2bca10 0x2bca14 0x2bca18 -> 0x3557a0 0x3557a4 0x3557a8 0x3557ac 0x3557b0 0x3557b4 -> 0x2bca1c')
outl.append('')
outl.append('== kd acceptance (dd word order). PAGE pages: valid only after the GMU start function has run (after gpu-arm); no breakpoints in PAGE; GMU+0x1e3c0/+0x1e0b4 from kd NOT to be read')
outl.append('dd qcdxkm8250+0x2bca18 L1 -> %08x                                  ; hook: b 0x%x (unchanged)' % (HOOK_WORD, CAVE))
outl.append('dd qcdxkm8250+0x%x L6 -> %s   ; cave' % (CAVE, ' '.join('%08x' % w for w in CAVE_LIT)))
outl.append('dd qcdxkm8250+0x3557b8 L4 -> 00000000 00000000 00000000 00000000   ; free tail (zero)')
outl.append('dd qcdxkm8250+0x2bca1c L1 -> b9513a88                                  ; untouched')
outl.append('dd qcdxkm8250+0x355780 L5 -> %s ; p1q cave untouched' % ' '.join('%08x' % w for w in P1Q_WORDS))
outl.append('dd qcdxkm8250+0x26316c L1 -> 9403c985                                  ; p1q bl untouched')
outl.append('dd qcdxkm8250+0x1c6fc L1 -> %08x ; dd qcdxkm8250+0x1c704 L1 -> %08x ; dd qcdxkm8250+0x1dfa4 L2 -> %08x %08x   ; p1t base words in .text (p1w), unchanged' % (word(r_, 0x1c6fc), word(r_, 0x1c704), word(r_, 0x1dfa4), word(r_, 0x1dfa8)))
open(os.path.join(HERE, 'disasm-before-after.txt'), 'w', encoding='utf-8').write('\n'.join(outl) + '\n')

def fmt_log(lg, gmu):
    out = []
    for k, a, n, v in lg:
        if a == CTX + 0x18: nm = '[ctx+0x18]'
        elif 0 <= a - gmu < 0x100000: nm = '[GMU+0x%x]' % (a - gmu)
        else: nm = '[0x%x]' % a
        out.append('%s %s%s' % ('R' if k == 'R' else 'W', nm, '' if k == 'R' else ' = 0x%x' % v))
    return ' ; '.join(out)
print('sample access logs (seed, [ctx+0x1138], GMU; p1w | p1x):')
for seed, chip, gmu, lr, lw, lx, x8r, x8w, x8x, chg in rows[:3]:
    print('  seed %d chip 0x%08x GMU 0x%x\n    p1w: %s\n    p1x: %s\n    x8 at 0x2bca1c: p1r 0x%x / p1w 0x%x / p1x 0x%x ; changed regs p1x: %s' % (seed, chip, gmu, fmt_log(lw, gmu), fmt_log(lx, gmu), x8r, x8w, x8x, ' '.join('x%d' % q for q in chg)))
print('KD: dd qcdxkm8250+0x2bca18 L1 = %08x ; dd qcdxkm8250+0x%x L6 = %s ; dd qcdxkm8250+0x3557b8 L4 = zeros ; dd qcdxkm8250+0x2bca1c L1 = b9513a88' % (HOOK_WORD, CAVE, ' '.join('%08x' % w for w in CAVE_LIT)))
print('BUILD_P1X_OK sha1=%s' % sha)
