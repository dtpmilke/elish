# build_p1v.py - p1v = p1r + «p1o»: A6XX_GMU_CM3_CFG (GMU+0x1e0b4) = 0x4052 перед отпусканием сброса CM3 (GMU+0x1e000 <- 0).
# Замысел и исходные проверки: work/dev/p1o/PATCH.md, build_p1o.py (p1o строился от p1n, пещера 0x355780). В p1r слот 0x355780..0x355793
#   занят пещерой p1q (bl @0x26316c), поэтому пещера p1v перенесена в свободный остаток хвоста PAGE: 0x3557a0..0x3557af.
# Основание: work/tasks/audit-20261116/E-gmu-hfi.md (H1: после cooperative reset qcdx ставит NMI-бит 0x200 в GMU+0x1e0b4
#   @0x2b68cc-0x2b68e4 и нигде не сбрасывает -> 5x 77c ffff0304 -> brk). kgsl: adreno_a6xx_gmu.c:1103-1108 (CM3_CFG = 0x4052
#   перед a6xx_gmu_start -> CM3_SYSRESET = 0), adreno.c:336 (NMI = бит 9).
#     0x2bca18  str wzr,[x9]  ->  b 0x3557a0
#     0x3557a0  mov w8,#0x4052 ; str w8,[x9,#0xb4] ; str wzr,[x9] (исходная инструкция) ; b 0x2bca1c
# Не подписывать; устройство не трогать. Пишет ТОЛЬКО в свою папку (work/dev/p1v/).
# Запуск из корня:  python work/dev/p1v/build_p1v.py   (capstone в user site, без -I)
import struct, hashlib, os, sys, re, random
sys.stdout.reconfigure(encoding='utf-8')
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

IN_SHA1 = 'a5d2903e7e0881ee756410f0229ac0b6e35bc871'    # p1r unsigned (подписанный p1r 4D24049F..., тот же код)
P1O_SHA1 = '907c8d01aa1376094554a699c3a51ae6ca4f544a'   # p1o unsigned (= p1n + та же правка с пещерой 0x355780) - для сверки слов
IB = 0x140000000
PAGE_VA, PAGE_RP, PAGE_VSZ = 0x25e000, 0x1ca000, 0xf7800
PAGE_END = PAGE_VA + PAGE_VSZ                           # 0x355800
FN_LO, FN_HI = 0x2bc680, 0x2bd0f4                       # функция старта GMU (.pdata)
ENTRY, HOOK, RET, POLL = 0x2bca0c, 0x2bca18, 0x2bca1c, 0x2bca60
CAVE = 0x3557a0
P1O_CAVE = 0x355780
P1Q_CAVE_LO, P1Q_CAVE_HI, P1Q_BL = 0x355780, 0x355794, 0x26316c
FREE_LO, FREE_HI = 0x355794, 0x355800                   # свободный (нулевой) остаток хвоста PAGE в p1r
CFG_OFF, CFG_VAL, NMI_BIT = 0xb4, 0x4052, 0x200         # A6XX_GMU_CM3_CFG 0x1F82D: (0x1F82D - 0x1F800) * 4 = 0xb4 от CM3_SYSRESET
NOP = 0xd503201f
assert (0x1F82D - 0x1F800) * 4 == CFG_OFF and CFG_VAL & NMI_BIT == 0 and NMI_BIT == 1 << 9

def B(pc, t):
    d = t - pc; assert d % 4 == 0 and -(1 << 27) <= d < (1 << 27), 'b out of range'
    return 0x14000000 | ((d >> 2) & 0x3ffffff)
def movz_w(rt, imm16): assert 0 <= imm16 < 0x10000; return 0x52800000 | (imm16 << 5) | rt
def str_w(rt, rn, off): assert off % 4 == 0 and 0 <= off // 4 < 4096; return 0xb9000000 | ((off // 4) << 10) | (rn << 5) | rt   # str wRt,[xRn,#off]

def cave_variant(cave=CAVE, val=CFG_VAL, off=CFG_OFF, scratch=8, ret=RET, swap=False, keep_orig=True):
    """слова пещеры и ожидаемый текст capstone; параметры нужны только отрицательным контролям"""
    a = (movz_w(scratch, val), 'mov w%d, #0x%x' % (scratch, val))
    b = (str_w(scratch, 9, off), 'str w%d, [x9, #0x%x]' % (scratch, off))
    c = (0xb900013f, 'str wzr, [x9]') if keep_orig else (NOP, 'nop')          # исходная инструкция 0x2bca18
    seq = [a, c, b] if swap else [a, b, c]
    seq.append((B(cave + 0xc, ret), 'b #0x%x' % ret))
    return [(cave + 4 * k, w, t) for k, (w, t) in enumerate(seq)]

CAVE_WORDS = cave_variant()
OLD_HOOK, NEW_HOOK = 0xb900013f, B(HOOK, CAVE)
# литеральный эталон (не из генератора)
assert [w for _, w, _ in CAVE_WORDS] == [0x52880a48, 0xb900b528, 0xb900013f, 0x17fd9c9c] and NEW_HOOK == 0x14026362
NEW = {HOOK: NEW_HOOK}; NEW.update({r: w for r, w, _ in CAVE_WORDS})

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

# ---------------- ссылки (как в build_p1s.py) ----------------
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
def refs_into(b, lo, hi):
    out = []
    ws = dict(all_code_words(b))
    for r, w in ws.items():
        t = pcrel_target(r, w)
        if t and lo <= t[0] < hi: out.append((r, t[0], t[1]))
        if (w & 0x9f000000) == 0x90000000:                       # adrp: add/ldr/str imm по тому же регистру в 4 следующих
            rd = w & 31; immlo = (w >> 29) & 3; immhi = (w >> 5) & 0x7ffff; imm = ((immhi << 2) | immlo)
            imm -= (1 << 21) if imm >> 20 else 0
            page = (r & ~0xfff) + (imm << 12)
            for j in range(1, 5):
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
def abs_ptrs_into(b, ranges):
    """(а) значение каждого сайта .reloc; (б) любые 8-байтные 0x1_4xxxxxxx в секциях данных (шаг 4) -> попадания в ranges"""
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
def verify(old, new, tag, rows=None, n_random=300):
    """исполняет СЛОВА файлов: old = p1r, new = p1v. Эталон задан литералами (0x1e0b4, 0x4052, 0x1e000, 0x3557a0, 0x2bca1c)."""
    rnd = random.Random(20261116)
    cases = [(1, 0x06050002, 0xffffb3812d400000), (2, 0x00500276, 0xffffb3812d400000), (3, 0x0050026a, 0xffffa10000000000),
             (4, 0, 0xfffff8a0deadb000), (5, 0xffffffff, 0x0000000000001000)]
    cases += [(100 + k, rnd.choice((rnd.getrandbits(32),) + LEGACY), (rnd.getrandbits(52) << 12) | 0xffff000000000000 if k % 3 else rnd.getrandbits(64) & ~0xfff)
              for k in range(n_random)]
    for seed, chip, gmu in cases:
        gmu &= M64
        eo = mk(old, seed, chip, gmu); en = mk(new, seed, chip, gmu)
        r0 = list(eo.x); f0 = eo.fl; sp0 = eo.sp
        assert en.x == r0 and en.fl == f0 and en.sp == sp0
        # ---- фаза 1: 0x2bca0c -> остановка на 0x2bca1c ----
        blk = [(0x2bca0c, 0x2bca1c), (0x3557a0, 0x3557b0)]          # блок врезки и слот пещеры p1v; всё прочее - выход из блока
        assert eo.run(0x2bca0c, stops=(0x2bca1c,), allowed=blk) == 0x2bca1c, tag
        assert en.run(0x2bca0c, stops=(0x2bca1c,), allowed=blk) == 0x2bca1c, tag
        assert eo.trace == [0x2bca0c, 0x2bca10, 0x2bca14, 0x2bca18], (tag, 'old trace', [hex(x) for x in eo.trace])
        assert en.trace == [0x2bca0c, 0x2bca10, 0x2bca14, 0x2bca18, 0x3557a0, 0x3557a4, 0x3557a8, 0x3557ac], (tag, 'trace', [hex(x) for x in en.trace])
        assert eo.log == [('R', CTX + 0x18, 8, gmu), ('W', (gmu + 0x1e000) & M64, 4, 0)], (tag, 'old log')
        assert en.log == [('R', CTX + 0x18, 8, gmu), ('W', (gmu + 0x1e0b4) & M64, 4, 0x4052), ('W', (gmu + 0x1e000) & M64, 4, 0)], \
            (tag, 'access log (order/addr/value)', [(k, hex(a), n, hex(v)) for k, a, n, v in en.log])
        assert en.x[9] == eo.x[9] == (gmu + 0x1e000) & M64 and en.x[10] == eo.x[10] == 0, (tag, 'x9/x10')
        dif = {r for r in range(31) if en.x[r] != eo.x[r]}
        assert dif <= {8} and en.x[8] == 0x4052 and eo.x[8] == gmu, (tag, 'registers differing from p1r at 0x2bca1c', sorted(dif), hex(en.x[8]))
        chg = {r for r in range(31) if en.x[r] != r0[r]}
        assert chg <= {8, 9, 10}, (tag, 'clobbers', sorted(chg))
        assert en.sp == eo.sp == sp0 and en.fl == eo.fl == f0 and en.x[30] == r0[30], (tag, 'sp/NZCV/x30')
        if rows is not None and seed < 100: rows.append((seed, chip, gmu, list(eo.log), list(en.log), eo.x[8], en.x[8], sorted(chg)))
        # ---- фаза 2: 0x2bca1c -> 0x2bca60 (опрос FW_INIT_RESULT): полное состояние, включая x8, одинаково ----
        lo_, ln_ = len(eo.log), len(en.log)
        aft = [(0x2bca1c, 0x2bca60)]
        assert eo.run(0x2bca1c, stops=(0x2bca60,), allowed=aft) == 0x2bca60 and en.run(0x2bca1c, stops=(0x2bca60,), allowed=aft) == 0x2bca60, tag
        assert en.x == eo.x and en.fl == eo.fl and en.sp == eo.sp, (tag, 'state at 0x2bca60')
        assert en.log[ln_:] == eo.log[lo_:] == [('R', CTX + 0x1138, 4, chip), ('R', CTX + 0x18, 8, gmu)], (tag, 'log after hook')
        assert en.x[21] == (0xbabeface if chip in LEGACY else 0x100) and en.x[22] == (gmu + 0x1e000) & M64 and en.x[24] == 0x100, (tag, 'w21/x22/w24')
        # ---- пещера отдельно: вход с 0x2bca18 при произвольном x9 ----
        ec = Emu(new, seed ^ 0x5a5a); c0 = list(ec.x); cf = ec.fl; csp = ec.sp
        assert ec.run(0x2bca18, stops=(0x2bca1c,), allowed=blk) == 0x2bca1c
        assert ec.log == [('W', (c0[9] + 0xb4) & M64, 4, 0x4052), ('W', c0[9], 4, 0)], (tag, 'cave log')
        assert {r for r in range(31) if ec.x[r] != c0[r]} <= {8} and ec.x[8] == 0x4052 and ec.fl == cf and ec.sp == csp, (tag, 'cave clobbers')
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
def gate_slot(b, cave, nwords=4):
    """слот пещеры: нули, внутри VirtualSize PAGE, ниже PAGEDATA, вне p1m/p1q, без .pdata/.reloc/ссылок/указателей"""
    secs = sections(b); page = [s for s in secs if s[0] == 'PAGE'][0]
    _, _, pvsz, pva, prsz, prp = page
    assert (pvsz, prsz, pva, prp) == (PAGE_VSZ, PAGE_VSZ, PAGE_VA, PAGE_RP), 'PAGE layout'
    nxt = min(s[3] for s in secs if s[3] > pva); assert nxt == 0x356000 and pva + pvsz <= nxt, 'PAGE end / next section'
    lo, hi = cave, cave + 4 * nwords
    assert lo % 4 == 0 and pva <= lo and hi <= pva + pvsz, 'cave outside PAGE VirtualSize'
    assert hi <= P1Q_CAVE_LO or lo >= P1Q_CAVE_HI, 'cave overlaps p1q cave 0x355780..0x355794'
    assert FREE_LO <= lo and hi <= FREE_HI, 'cave outside the free PAGE tail 0x%x..0x%x' % (FREE_LO, FREE_HI)
    for r in range(lo, hi, 4): assert foff(b, r)[0] == 'PAGE' and word(b, r) == 0, 'cave slot not zero at 0x%x' % r
    t = b[prp + (FREE_LO - pva): prp + (FREE_HI - pva)]
    assert t == bytes(len(t)), 'PAGE tail 0x%x..0x%x not zero' % (FREE_LO, FREE_HI)
    assert lo - P1Q_CAVE_HI >= 8 and FREE_HI - hi >= 8, 'no zero gap around cave'
    funcs = pdata_funcs(b)
    assert not [f for f in funcs if f[0] < FREE_HI and f[1] > FREE_LO], '.pdata covers PAGE tail'
    for tp, a in reloc_hits(b):
        assert not (FREE_LO - 7 <= a < FREE_HI + 7), 'reloc entry in/near PAGE tail: 0x%x' % a
    assert refs_into(b, FREE_LO, FREE_HI) == [], ('code refs into free PAGE tail', refs_into(b, FREE_LO, FREE_HI))
    assert abs_ptrs_into(b, [(FREE_LO, FREE_HI)]) == [], 'absolute pointer into free PAGE tail'
    return [f for f in funcs if f[1] <= FREE_LO][-1]
def check_diff(old, new, exp_rvas, ck):
    """побайтный diff: только checksum + ожидаемые слова; заголовок, заголовки секций и все секции, кроме PAGE, идентичны"""
    assert len(new) == len(old), 'size changed'
    diff = [i for i in range(len(new)) if new[i] != old[i]]
    dwords = sorted(set(i & ~3 for i in diff))
    exp = {ck} | {foff(old, r)[1] for r in exp_rvas}
    assert set(dwords) == exp, ('unexpected diff set', [hex(x) for x in sorted(set(dwords) ^ exp)])
    assert sections(new) == sections(old), 'section headers changed'
    first_raw = min(s[5] for s in sections(old))
    assert all(ck <= i < ck + 4 for i in diff if i < first_raw), 'header changed beyond checksum'
    for s in sections(old):
        if s[0] == 'PAGE': continue
        assert new[s[5]:s[5] + s[4]] == old[s[5]:s[5] + s[4]], s[0] + ' changed'
    pg = [s for s in sections(old) if s[0] == 'PAGE'][0]
    assert all(pg[5] <= i < pg[5] + pg[4] or ck <= i < ck + 4 for i in diff), 'diff outside PAGE/checksum'
    last = max(s[5] + s[4] for s in sections(old))
    assert new[last:] == old[last:], 'overlay changed'
    return diff, dwords

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, '..', 'p1r', 'qcdxkm8250-s4a-p1r.unsigned.sys')
p1o_path = os.path.join(here, '..', 'p1o', 'qcdxkm8250-s4a-p1o.unsigned.sys')
dst = os.path.join(here, 'qcdxkm8250-s4a-p1v.unsigned.sys')
g = open(src, 'rb').read()
st, ck = gate_input(g)
print('p1r sha1 %s size %d stored checksum %s = calc' % (IN_SHA1, len(g), hex(st)))

# ---- секции ----
secs = sections(g)
assert [(s[0], s[3], s[5]) for s in secs if s[0] in ('.text', 'PAGE', 'PAGEDATA')] == [('.text', 0x2000, 0x600), ('PAGE', PAGE_VA, PAGE_RP), ('PAGEDATA', 0x356000, 0x2c1800)]
def sec_chars(b, name):
    return struct.unpack_from('<I', b, [s for s in sections(b) if s[0] == name][0][1] + 36)[0]
assert sec_chars(g, 'PAGE') == 0x60000020 and sec_chars(g, '.text') == 0x68000020       # PAGE: CODE|EXECUTE|READ (выгружаемая); .text: + NOT_PAGED
print('sections: PAGE va 0x%x vsz=rsz 0x%x raw 0x%x chars 0x60000020 (CODE|EXEC|READ); next section PAGEDATA 0x356000' % (PAGE_VA, PAGE_VSZ, PAGE_RP))

# ---- старые слова: врезка и контекст (те же 16 слов, что проверял build_p1o.py, + расширение) ----
CONTEXT = {
    0x2bc69c: (0xaa0003f4, 'mov x20, x0'),                       # x20 = контекст (единственное определение в функции)
    0x2bc9c4: (0xb9464aa8, 'ldr w8, [x21, #0x648]'),
    0x2bc9d0: (0x340001e9, 'cbz w9, #0x2bca0c'),                 # единственная ссылка на 0x2bca0c
    0x2bca04: (0x97f54fc7, 'bl #0x10920'),
    0x2bca08: (0x17ffffe9, 'b #0x2bc9ac'),                       # безусловный: падения в 0x2bca0c сверху нет
    0x2bca0c: (0xf9400e88, 'ldr x8, [x20, #0x18]'),              # x8 = база GMU
    0x2bca10: (0x5280000a, 'mov w10, #0'),                       # w10 живёт до 0x2bca40
    0x2bca14: (0x91407909, 'add x9, x8, #0x1e, lsl #12'),        # x9 = GMU+0x1e000
    0x2bca1c: (0xb9513a88, 'ldr w8, [x20, #0x1138]'),            # w8 переопределяется (x8 мёртв на врезке)
    0x2bca20: (0x18003769, 'ldr w9, #0x2bd10c'),                 # w9 переопределяется (x9 мёртв после врезки)
    0x2bca24: (0x6b09011f, 'cmp w8, w9'),
    0x2bca28: (0x54000080, 'b.eq #0x2bca38'),
    0x2bca2c: (0x18003729, 'ldr w9, #0x2bd110'),
    0x2bca30: (0x6b09011f, 'cmp w8, w9'),
    0x2bca34: (0x54000041, 'b.ne #0x2bca3c'),
    0x2bca38: (0x5280002a, 'mov w10, #1'),
    0x2bca3c: (0x180036c8, 'ldr w8, #0x2bd114'),
    0x2bca40: (0x7100015f, 'cmp w10, #0'),                       # читает w10
    0x2bca44: (0x52802018, 'mov w24, #0x100'),
    0x2bca48: (0x1a880315, 'csel w21, w24, w8, eq'),
    0x2bca4c: (0xf9400e88, 'ldr x8, [x20, #0x18]'),
    0x2bca50: (0x52800013, 'mov w19, #0'),
    0x2bca54: (0xd0fff479, 'adrp x25, #0x14a000'),
    0x2bca58: (0x1800361a, 'ldr w26, #0x2bd118'),
    0x2bca5c: (0x91407916, 'add x22, x8, #0x1e, lsl #12'),
    0x2bca60: (0xb94072c8, 'ldr w8, [x22, #0x70]'),              # опрос FW_INIT_RESULT (0x1F81C: (0x1F81C-0x1F800)*4 = 0x70)
    # тот же регистр: RMW бита NMI в 0x2b6808 (cooperative reset)
    0x2b6820: (0xaa0003f4, 'mov x20, x0'),
    0x2b68c8: (0x91407908, 'add x8, x8, #0x1e, lsl #12'),
    0x2b68cc: (0xb940b509, 'ldr w9, [x8, #0xb4]'),
    0x2b68d0: (0xb90017e9, 'str w9, [sp, #0x14]'),
    0x2b68d4: (0xf9400e89, 'ldr x9, [x20, #0x18]'),
    0x2b68d8: (0xb94017e8, 'ldr w8, [sp, #0x14]'),
    0x2b68dc: (0x9140792a, 'add x10, x9, #0x1e, lsl #12'),
    0x2b68e0: (0x3217010b, 'orr w11, w8, #0x200'),
    0x2b68e4: (0xb900b54b, 'str w11, [x10, #0xb4]'),
    # один и тот же объект в обоих вызовах (функция 0x2b4be0)
    0x2b4bfc: (0xaa0003f5, 'mov x21, x0'),
    0x2b4e08: (0xaa1503e0, 'mov x0, x21'), 0x2b4e0c: (0x94001e1d, 'bl #0x2bc680'),
    0x2b54cc: (0xaa1503e0, 'mov x0, x21'), 0x2b54d0: (0x940004ce, 'bl #0x2b6808'),
}
for r, (w, t) in CONTEXT.items():
    assert foff(g, r)[0] == 'PAGE' and word(g, r) == w and dec(w, r) == t, 'context mismatch at 0x%x: %08x "%s"' % (r, word(g, r), dec(word(g, r), r))
assert [word(g, r) for r in (0x2bd10c, 0x2bd110, 0x2bd114, 0x2bd118)] == [0x00500276, 0x0050026a, 0xbabeface, 0x000186a0]
assert [word(g, r) for r in (0x2b6a00, 0x2b6a04)] == [0x00500276, 0x0050026a]             # те же литералы для [x20+0x1138] в 0x2b6808
assert foff(g, HOOK) == ('PAGE', 0x228a18) and word(g, HOOK) == OLD_HOOK and dec(OLD_HOOK, HOOK) == 'str wzr, [x9]', 'unexpected original at hook'
earlier_patches_ok(g)
print('old words: hook 0x%x = %08x "str wzr, [x9]"; %d context words (text by capstone) + 6 literals; p1m blocks 0x355720..0x35576f, p1q cave 0x355780..0x355793 and bl 0x26316c in place' % (HOOK, OLD_HOOK, len(CONTEXT)))

# ---- путь к врезке и значение x9 ----
refs_hook = refs_into(g, ENTRY, 0x2bca20)
assert refs_hook == [(0x2bc9d0, ENTRY, 'bcond/cbz')], refs_hook
hf = pdata_func(g, HOOK); assert hf == (FN_LO, FN_HI), hf
x20w = reg_writes(g, FN_LO, FN_HI, 'x20')
assert x20w == [(0x2bc69c, 'mov x20, x0'), (0x2bd0ec, 'ldp x19, x20, [sp], #0x50')], x20w
nf = pdata_func(g, 0x2b68e4); assert nf == (0x2b6808, 0x2b69fc), nf
x20n = reg_writes(g, nf[0], nf[1], 'x20')
assert x20n == [(0x2b6820, 'mov x20, x0'), (0x2b69f4, 'ldp x19, x20, [sp], #0x40')], x20n
cf = pdata_func(g, 0x2b4e0c); assert cf == (0x2b4be0, 0x2b54f4) and pdata_func(g, 0x2b54d0) == cf, cf
x21w = reg_writes(g, cf[0], cf[1], 'x21')
assert x21w == [(0x2b4bfc, 'mov x21, x0'), (0x2b54e8, 'ldp x21, x22, [sp, #0x10]')], x21w
assert [r for r, t, k in refs_into(g, FN_LO, FN_LO + 4)] == [0x2b4e0c]
print('hook path: only ref into 0x2bca0c..0x2bca1c is cbz @0x2bc9d0 -> 0x2bca0c (0x2bca08 is an unconditional b); '
      'x9 = [x20+0x18] + 0x1e000 (0x2bca0c, 0x2bca14); x20 = x0 (single def @0x2bc69c in 0x%x..0x%x)' % (FN_LO, FN_HI))
print('same object: 0x2bc680 is called only from 0x2b4e0c (x0 = x21), 0x2b6808 from 0x2b54d0 (x0 = x21) in the same function 0x%x..0x%x; '
      'x21 has a single def @0x2b4bfc (mov x21, x0); x20 = x0 single def in 0x2b6808 too -> [x20+0x18]+0x1e000+0xb4 is the register of the NMI RMW @0x2b68cc/0x2b68e4' % cf)

# ---- прямые обращения к GMU+0x1e000+off ----
acc = gmu1e_accesses(g)
b4 = sorted((r, v[0], v[1]) for r, v in acc.items() if v[2] == 0xb4)
assert b4 == [(0x2b68cc, 'ldr', 'w9'), (0x2b68e4, 'str', 'w11')], b4
rst = sorted((r, v[1]) for r, v in acc.items() if v[2] == 0 and v[0] == 'str')
assert [r for r, t in rst if t == 'wzr'] == [HOOK], rst
print('direct accesses [GMU+0x1e0b4] in p1r: %s (the only write = NMI RMW); direct writes [GMU+0x1e000] (CM3_SYSRESET): %s -> the only release (wzr) is 0x%x' % (
    ['0x%x %s %s' % x for x in b4], ['0x%x %s' % x for x in rst], HOOK))

# ---- слот пещеры ----
near = gate_slot(g, CAVE)
rl = reloc_hits(g)
assert all(t == 10 for t, a in rl) and all(foff(g, a)[0] in ('.rdata', '.data', 'PAGEDATA') for t, a in rl), 'unexpected reloc type/section'
touched = [HOOK] + [r for r, _, _ in CAVE_WORDS]
for t, a in rl:
    for r in touched: assert not (a - 7 <= r <= a + 7), 'reloc at %x near %x' % (a, r)
assert abs_ptrs_into(g, [(ENTRY, 0x2bca20)]) == []
assert refs_into(g, P1Q_CAVE_LO, P1Q_CAVE_HI) == [(P1Q_BL, P1Q_CAVE_LO, 'b/bl')]
def zero_runs(b, name, minlen):
    s = [x for x in sections(b) if x[0] == name][0]; _, _, vsz, va, rsz, rp = s
    ln = min(vsz, rsz) // 4 * 4; runs = []; cur = None
    for k in range(0, ln + 4, 4):
        w = struct.unpack_from('<I', b, rp + k)[0] if k < ln else 1
        if w == 0:
            if cur is None: cur = k
        elif cur is not None:
            if k - cur >= minlen: runs.append((va + cur, va + k))
            cur = None
    return runs
zr = zero_runs(g, 'PAGE', 16)
assert zr == [(0x2e6a48, 0x2e6a5c), (0x316a84, 0x316a98), (0x342bf8, 0x342c08), (0x355710, 0x355720), (0x355770, 0x355780), (FREE_LO, FREE_HI)], [(hex(a), hex(b)) for a, b in zr]
zt = [r for r in zero_runs(g, '.text', 32) if not (pdata_func(g, r[0]) and pdata_func(g, r[0])[1] > r[0])]
assert zt == [(0x3374, 0x33e8), (0x3460, 0x34b0), (0x9ff8, 0xa06c), (0xa0e4, 0xa134), (0x854ec, 0x85524)], [(hex(a), hex(b)) for a, b in zt]
for a, b in zt:                                   # таблицы данных: соседи - малые слова (udf #N), не код
    assert 0 < word(g, a - 4) < 0x100 and 0 < word(g, b) < 0x100, hex(a)
txs = [s for s in secs if s[0] == '.text'][0]; assert txs[4] - txs[2] == 4                 # у .text нет хвоста: VirtualSize 0x147dfc, raw 0x147e00
assert not [c for c in (b'\xcc' * 16,) if c in g[PAGE_RP:PAGE_RP + PAGE_VSZ] or c in g[txs[5]:txs[5] + txs[4]]]
print('cave slot 0x%x..0x%x: zero in p1r, inside PAGE VirtualSize (end 0x%x), below PAGEDATA 0x356000, not overlapping p1q cave 0x%x..0x%x '
      '(zero gap 0x%x..0x%x before, 0x%x..0x%x after); .pdata nearest below 0x%x..0x%x; %d reloc entries (all DIR64, sites in .rdata/.data/PAGEDATA), none within +-7 bytes, '
      'no reloc site value / abs64 pointer and no pc-relative ref (b/bl/cbz/tbz/ldr-literal/adr/adrp+add|ldst from DxKmdAto/.text/PAGE/INIT) into 0x%x..0x%x' % (
      CAVE, CAVE + 16, PAGE_END, P1Q_CAVE_LO, P1Q_CAVE_HI, P1Q_CAVE_HI, CAVE, CAVE + 16, FREE_HI, near[0], near[1], len(rl), FREE_LO, FREE_HI))
print('other candidates: PAGE zero runs >=16 bytes: %s - 0x2e6a48/0x316a84 lie in data tables, 0x342bf8 is string padding, 0x355710 = string NUL + p1m gap, '
      '0x355770 = 16-byte gap p1m|p1q (no spare word); .text zero runs >=32 bytes outside .pdata: %s - all inside data tables (udf #N neighbours); no int3 runs; '
      '.text has no tail (raw - VirtualSize = 4)' % (['0x%x..0x%x' % r for r in zr], ['0x%x..0x%x' % r for r in zt]))

# ---- кодировки, дальность ----
check_text(CAVE_WORDS); check_text([(HOOK, NEW_HOOK, 'b #0x%x' % CAVE)])
assert pcrel_target(HOOK, NEW_HOOK) == (CAVE, 'b/bl') and pcrel_target(CAVE + 0xc, CAVE_WORDS[3][1]) == (RET, 'b/bl')
print('branch range: hook 0x%x -> cave 0x%x = %+#x; cave 0x%x -> 0x%x = %+#x (limit +-0x8000000)' % (HOOK, CAVE, CAVE - HOOK, CAVE + 0xc, RET, RET - (CAVE + 0xc)))
# статика пещеры: пишет только x8, читает x9/x8, флаги не трогает
cw = set(); cr = set()
for r, w, t in CAVE_WORDS:
    rd_, wr_, _i = reg_rw(w, r); cw |= wr_; cr |= rd_
assert cw == {'x8'} and cr <= {'x8', 'x9', 'xzr', 'wzr'}, (sorted(cw), sorted(cr))
rd_, wr_, _i = reg_rw(word(g, RET), RET)
assert 'x8' in wr_ and 'x8' not in rd_ and _i.op_str.startswith('w8,'), 'x8 is not dead at 0x2bca1c'    # ldr w8,... - запись w8 обнуляет старшую половину
rd9, wr9, _i = reg_rw(word(g, 0x2bca20), 0x2bca20); assert 'x9' in wr9 and 'x9' not in rd9
print('cave static: writes only x8 (scratch), reads x8/x9, no NZCV, no sp/x30, no calls; x8 is redefined at 0x2bca1c (ldr w8,[x20,#0x1138]) before any read; x9 redefined at 0x2bca20')

# ---- сверка с p1o (исходный замысел) ----
po = open(p1o_path, 'rb').read()
assert hashlib.sha1(po).hexdigest() == P1O_SHA1, 'p1o sha1 mismatch'
assert [word(po, P1O_CAVE + 4 * k) for k in range(3)] == [w for _, w, _ in CAVE_WORDS[:3]], 'cave words 0..2 differ from p1o'
assert dec(word(po, P1O_CAVE + 0xc), P1O_CAVE + 0xc) == 'b #0x2bca1c' == dec(CAVE_WORDS[3][1], CAVE + 0xc)
assert pcrel_target(HOOK, word(po, HOOK)) == (P1O_CAVE, 'b/bl') and (NEW_HOOK - word(po, HOOK)) * 4 == CAVE - P1O_CAVE == 0x20
assert (word(po, P1O_CAVE + 0xc) - CAVE_WORDS[3][1]) * 4 == CAVE - P1O_CAVE
assert all(word(po, r) == w for r, (w, t) in CONTEXT.items() if FN_LO <= r < FN_HI), 'function context differs between p1o base and p1r'
print('p1o cross-check (%s): cave words 0..2 identical (52880a48 b900b528 b900013f), both return to 0x2bca1c, hook targets differ by the cave shift 0x%x (0x%x -> 0x%x)' % (
    P1O_SHA1[:8], CAVE - P1O_CAVE, P1O_CAVE, CAVE))

# ---- применение ----
h = bytearray(g)
for r, w in NEW.items():
    nm, off = foff(g, r); assert nm == 'PAGE'
    assert word(g, r) == (OLD_HOOK if r == HOOK else 0)
    struct.pack_into('<I', h, off, w)
c2, ck2 = pe_checksum(bytes(h)); assert ck2 == ck; struct.pack_into('<I', h, ck, c2)
open(dst, 'wb').write(h)
sha = hashlib.sha1(h).hexdigest()
print('p1v sha1', sha, 'size', len(h), 'checksum', hex(st), '->', hex(c2))

# ---- перечитывание и diff ----
r_ = open(dst, 'rb').read(); assert hashlib.sha1(r_).hexdigest() == sha and r_ == bytes(h)
cc, _ = pe_checksum(r_); assert struct.unpack_from('<I', r_, ck)[0] == cc == c2
diff, dwords = check_diff(g, r_, list(NEW), ck)
assert len(dwords) == 6
for r, w in NEW.items(): assert word(r_, r) == w
for r, (w, t) in CONTEXT.items(): assert word(r_, r) == w, 'context changed at %x' % r
earlier_patches_ok(r_)
for r in list(range(FREE_LO, CAVE, 4)) + list(range(CAVE + 16, FREE_HI, 4)): assert word(r_, r) == 0
refs_after = refs_into(r_, FREE_LO, FREE_HI); assert refs_after == [(HOOK, CAVE, 'b/bl')], refs_after
refs_hook2 = refs_into(r_, ENTRY, 0x2bca20); assert refs_hook2 == [(0x2bc9d0, ENTRY, 'bcond/cbz'), (CAVE + 0xc, RET, 'b/bl')], refs_hook2
assert refs_into(r_, P1Q_CAVE_LO, P1Q_CAVE_HI) == [(P1Q_BL, P1Q_CAVE_LO, 'b/bl')]
acc2 = gmu1e_accesses(r_); assert sorted(r for r, v in acc2.items() if v[2] == 0xb4) == [0x2b68cc, 0x2b68e4]   # в функциях прежние; новая запись - в пещере
print('byte diff: %d bytes in %d dwords: %s' % (len(diff), len(dwords), ' '.join('%x:%02x->%02x' % (i, g[i], r_[i]) for i in diff)))
print('re-read from disk OK; checksum valid; header differs only in checksum; section headers identical; all sections except PAGE byte-identical '
      '(DxKmdAto/.text/.rdata/.data/.pdata/PAGEDATA/INIT/.rsrc/.reloc); PAGE differs in exactly 5 dwords (file 0x%x and 0x%x..0x%x); p1m blocks and p1q cave/bl untouched; '
      'refs after: tail %s, hook block %s' % (foff(g, HOOK)[1], foff(g, CAVE)[1], foff(g, CAVE)[1] + 15, ['0x%x->0x%x %s' % x for x in refs_after], ['0x%x->0x%x %s' % x for x in refs_hook2]))

# ---- мини-эмуляция слов готового файла ----
rows = []
ncase = verify(g, r_, 'p1r->p1v', rows)
print('emulation (%d cases: 5 table + 300 random; words of the files): p1v writes [GMU+0x1e0b4]=0x4052 THEN [GMU+0x1e000]=0 (p1r: only the second), returns to 0x2bca1c; '
      'at 0x2bca1c all of x0..x30 except x8 (scratch 0x4052, dead), sp, NZCV equal p1r; at 0x2bca60 the full state incl. x8 equals p1r' % ncase)

# ---- отрицательные контроли (только в памяти; файлы не пишутся) ----
def must_fail(name, fn):
    try: fn()
    except AssertionError as ex: return '%s: FAIL as expected (%s)' % (name, str(ex)[:110].replace('\n', ' '))
    raise SystemExit('NEGATIVE CONTROL DID NOT FAIL: ' + name)
def img_with(cave_items, hook_word=NEW_HOOK, base=None):
    d = {HOOK: hook_word}; d.update({r: w for r, w, _ in cave_items})
    return patched(g if base is None else base, d)
NC = []
NC.append(must_fail('NC1 пещера в слоте p1q 0x355780 (гейт слота)', lambda: gate_slot(g, 0x355780)))
NC.append(must_fail('NC2 пещера 0x355788 (частичное наложение на p1q)', lambda: gate_slot(g, 0x355788)))
NC.append(must_fail('NC3 пещера 0x355794 вплотную к ret p1q (нет зазора)', lambda: gate_slot(g, 0x355794)))
NC.append(must_fail('NC4 пещера 0x3557f4 (выход за VirtualSize PAGE)', lambda: gate_slot(g, 0x3557f4)))
NC.append(must_fail('NC5 порядок сторов переставлен (сброс отпущен ДО CM3_CFG)', lambda: verify(g, img_with(cave_variant(swap=True)), 'nc', n_random=5)))
NC.append(must_fail('NC6 значение 0x4252 (бит NMI взведён)', lambda: verify(g, img_with(cave_variant(val=0x4252)), 'nc', n_random=5)))
NC.append(must_fail('NC7 смещение 0xb0 вместо 0xb4', lambda: verify(g, img_with(cave_variant(off=0xb0)), 'nc', n_random=5)))
NC.append(must_fail('NC8 возврат на 0x2bca20 (пропуск ldr w8)', lambda: verify(g, img_with(cave_variant(ret=0x2bca20)), 'nc', n_random=5)))
NC.append(must_fail('NC9 возврат на 0x2bca18 (петля)', lambda: verify(g, img_with(cave_variant(ret=0x2bca18)), 'nc', n_random=5)))
NC.append(must_fail('NC10 исходная str wzr,[x9] выброшена (nop)', lambda: verify(g, img_with(cave_variant(keep_orig=False)), 'nc', n_random=5)))
NC.append(must_fail('NC11 scratch w10 вместо w8 (w10 жив до 0x2bca40)', lambda: verify(g, img_with(cave_variant(scratch=10)), 'nc', n_random=5)))
NC.append(must_fail('NC12 scratch w9 (портит базу)', lambda: verify(g, img_with(cave_variant(scratch=9)), 'nc', n_random=5)))
NC.append(must_fail('NC13 p1r без правки (эталон p1v)', lambda: verify(g, g, 'nc', n_random=5)))
NC.append(must_fail('NC14 врезка ведёт в пещеру p1q 0x355780', lambda: verify(g, img_with(CAVE_WORDS, hook_word=B(HOOK, 0x355780)), 'nc', n_random=5)))
NC.append(must_fail('NC15 врезка есть, пещера пуста (нули)', lambda: verify(g, patched(g, {HOOK: NEW_HOOK}), 'nc', n_random=5)))
bad = list(CAVE_WORDS); bad[1] = (bad[1][0], bad[1][1] ^ 0x400, bad[1][2])
NC.append(must_fail('NC16 искажённое слово пещеры (capstone != текст)', lambda: check_text(bad)))
flip = bytearray(g); flip[0x1000] ^= 1
NC.append(must_fail('NC17 вход с другим sha1 (1 бит)', lambda: gate_input(bytes(flip))))
extra = bytearray(r_); extra[foff(g, 0x1dfb8)[1]] ^= 1
NC.append(must_fail('NC18 лишний изменённый байт в .text (гейт diff)', lambda: check_diff(g, bytes(extra), list(NEW), ck)))
extra2 = bytearray(r_); extra2[foff(g, 0x3557c0)[1]] ^= 1
NC.append(must_fail('NC19 лишний изменённый байт в хвосте PAGE (гейт diff)', lambda: check_diff(g, bytes(extra2), list(NEW), ck)))
NC.append(must_fail('NC20 испорчено слово пещеры p1q (гейт прежних правок)', lambda: earlier_patches_ok(patched(r_, {0x355784: 0x32003d09}))))
for line in NC: print('  ' + line)
assert hashlib.sha1(open(dst, 'rb').read()).hexdigest() == sha, 'output changed during negative controls'
assert verify(g, r_, 'p1r->p1v (repeat)', n_random=20) == 25
print('negative controls: %d/%d failed as expected; output sha1 re-checked after controls: %s' % (len(NC), len(NC), sha))

# ---- документы ----
outl = ['### base p1r sha1 %s' % IN_SHA1, '### out  qcdxkm8250-s4a-p1v.unsigned.sys sha1 %s' % sha,
        '### RVA = VA - 0x140000000; PAGE file = RVA - 0x94000; dd=слово как покажет kd dd (little-endian), file=байты как в файле', '']
for title, lo, hi in (('hook zone 0x2bc9c4-0x2bca64 (function 0x2bc680, GMU start)', 0x2bc9c4, 0x2bca64), ('PAGE tail 0x355710-0x355800 (p1m blocks, p1q cave, p1v cave)', 0x355710, 0x355800)):
    outl.append('== BEFORE (p1r) ' + title); outl += listing(g, lo, hi); outl.append('')
    outl.append('== AFTER (p1v) ' + title); outl += listing(r_, lo, hi, g); outl.append('')
outl.append('== for reference: NMI RMW in 0x2b6808 (unchanged) 0x2b68c8-0x2b68e8'); outl += listing(r_, 0x2b68c8, 0x2b68e8, g); outl.append('')
outl.append('== p1o (sha1 %s, base p1n) for comparison: hook and cave 0x355780' % P1O_SHA1)
outl += listing(po, HOOK, HOOK + 4) + listing(po, P1O_CAVE, P1O_CAVE + 16); outl.append('')
outl.append('== kd acceptance (dd word order). PAGE pages: valid only after the GMU start function has run (after gpu-arm); no breakpoints in PAGE')
outl.append('dd qcdxkm8250+0x2bca18 L1 -> %08x                                  ; hook: b 0x%x' % (NEW_HOOK, CAVE))
outl.append('dd qcdxkm8250+0x%x L4 -> %s      ; cave' % (CAVE, ' '.join('%08x' % w for _, w, _ in CAVE_WORDS)))
outl.append('dd qcdxkm8250+0x2bca1c L1 -> b9513a88                                  ; untouched')
outl.append('dd qcdxkm8250+0x355780 L5 -> %s ; p1q cave untouched' % ' '.join('%08x' % w for w in P1Q_WORDS))
outl.append('dd qcdxkm8250+0x26316c L1 -> 9403c985                                  ; p1q bl untouched')
open(os.path.join(here, 'disasm-before-after.txt'), 'w', encoding='utf-8').write('\n'.join(outl) + '\n')

def fmt_log(lg, gmu):
    out = []
    for k, a, n, v in lg:
        if a == CTX + 0x18: nm = '[ctx+0x18]'
        elif 0 <= a - gmu < 0x100000: nm = '[GMU+0x%x]' % (a - gmu)
        else: nm = '[0x%x]' % a
        out.append('%s %s%s' % ('чт' if k == 'R' else 'ЗП', nm, '' if k == 'R' else ' = 0x%x' % v))
    return ' ; '.join(out)
tbl = ['# p1v: эмуляция слов готового файла (build_p1v.py; интерпретатор исполняет слова файлов p1r и p1v, без подстановок)', '',
       '## Блок 0x2bca0c -> остановка на 0x2bca1c (x20 = ctx, [ctx+0x18] = GMU, прочие регистры и NZCV случайные)', '',
       '| случай | [ctx+0x1138] | GMU | p1r: обращения по порядку | p1v: обращения по порядку | x8 на 0x2bca1c p1r / p1v | изменённые регистры p1v |', '|---|---|---|---|---|---|---|']
for seed, chip, gmu, lo_, ln_, x8o, x8n, chg in rows:
    tbl.append('| %d | 0x%08x | 0x%x | %s | %s | 0x%x / 0x%x | %s |' % (seed, chip, gmu, fmt_log(lo_, gmu), fmt_log(ln_, gmu), x8o, x8n, ' '.join('x%d' % q for q in chg)))
tbl += ['', 'Трасса p1v: 0x2bca0c 0x2bca10 0x2bca14 0x2bca18 (b) -> 0x3557a0 0x3557a4 0x3557a8 0x3557ac (b) -> 0x2bca1c. Трасса p1r: 0x2bca0c 0x2bca10 0x2bca14 0x2bca18 -> 0x2bca1c.',
        'Во всех %d случаях (5 табличных + 300 случайных): на 0x2bca1c регистры x0..x30, кроме x8, sp и NZCV равны p1r; x9 = GMU+0x1e000, w10 = 0; x30 не тронут.' % ncase,
        'x8 = 0x4052 (у p1r - база GMU) мёртв: инструкция 0x2bca1c (ldr w8,[x20,#0x1138]) переопределяет его до чтения. На 0x2bca60 (опрос FW_INIT_RESULT) полное состояние, включая x8, '
        'совпадает с p1r; w21 = 0x100 (или 0xbabeface для [ctx+0x1138] = 0x00500276/0x0050026a), x22 = GMU+0x1e000.',
        'Пещера отдельно (вход 0x2bca18, произвольный x9): ЗП [x9+0xb4] = 0x4052, затем ЗП [x9] = 0; меняется только x8.', '',
        '## Отрицательные контроли (в памяти)', ''] + ['- ' + x for x in NC]
open(os.path.join(here, 'emulation-table.md'), 'w', encoding='utf-8').write('\n'.join(tbl) + '\n')
print('KD: dd qcdxkm8250+0x2bca18 L1 = %08x ; dd qcdxkm8250+0x%x L4 = %s ; dd qcdxkm8250+0x2bca1c L1 = b9513a88' % (NEW_HOOK, CAVE, ' '.join('%08x' % w for _, w, _ in CAVE_WORDS)))
print('BUILD_P1V_OK sha1=%s' % sha)
