# build_p1r.py - p1r = p1q + WAIT_FOR_ME + CP_EVENT_WRITE(CACHE_INVALIDATE) сразу после CP_SMMU_TABLE_UPDATE при смене корня.
# Основание: work/tasks/nokd-20261115/QCDX-PTSWITCH.md, PLAN.md «07:46 ИТОГ E1da». Не подписывать; устройство не трогать.
#   0x1e014..0x1e080 (28 слов) - переписанный хвост эмиттера 0x1dfb8: после 4 слов SMMU_TABLE_UPDATE
#       70138000 (WAIT_FOR_ME) 70460001 00000031 (EVENT_WRITE CACHE_INVALIDATE), затем прежний REG_TO_MEM при [H+0x1378]!=0;
#   0x1c6fc / 0x1c704 - резерв кольца +9/+0xd -> +12/+16 (после 0x1aa68 это длина последовательности смены корня).
# Запуск из корня:  python work/dev/p1r/build_p1r.py   (capstone в user site, без -I)
import struct, hashlib, os, sys, re, random
sys.stdout.reconfigure(encoding='utf-8')
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

IN_SHA1 = '442b5889b833021bffd41fd372b186b8ea520214'   # p1q unsigned (подписанный p1q D2C3F8BA..., тот же код)
IB = 0x140000000
E_ENTRY, E_LIT_SMMU, E_RET, E_LIT_R2M = 0x1dfb8, 0x1e088, 0x1e084, 0x1e08c
E_LO, E_HI = 0x1e014, 0x1e084                 # переписываем [E_LO, E_HI) = 28 слов; ret @E_HI не трогаем
CALL_SITE = 0x1c918                            # единственный вызов эмиттера
RES_ADD_A, RES_ADD_B = 0x1c6fc, 0x1c704        # add w10,w22,#9 ; add w8,w22,#0xd  (csel @0x1c710)
CHUNK_LO, CHUNK_HI = 0x1c8b8, 0x1c978          # PROT0+WFI, bl эмиттера, PROT1 (в 0x1c940)
RES_LO, RES_HI = 0x1c6ec, 0x1c714              # ветка смены корня: расчёт резерва

OLD_EMIT = [0xf949bce8, 0xb4000368, 0xf9496ceb, 0x1800036c, 0xf949b8ef, 0x9100100d, 0xcb0b0008, 0x9342fd09, 0xb829596c, 0xf94d9ce8,
            0xf9496cec, 0xb9400109, 0xcb0c01aa, 0x9342fd48, 0x910011ad, 0x3202012b, 0xb828598b, 0xf9496cec, 0x910011ae, 0x910011c0,
            0xcb0c01a8, 0x9342fd09, 0xb829598f, 0xf9496ced, 0xd360fde8, 0xcb0d01c9, 0x9342fd2a, 0xb82a59a8]
assert len(OLD_EMIT) == (E_HI - E_LO) // 4 == 28
OLD_RES = {RES_ADD_A: 0x110026ca, RES_ADD_B: 0x110036c8}
NEW_RES = {RES_ADD_A: 0x110032ca, RES_ADD_B: 0x110042c8}
NOP = 0xd503201f

def movz_w(rt, imm16, hw=0): return 0x52800000 | (hw << 21) | (imm16 << 5) | rt
def movk_w(rt, imm16, hw): return 0x72800000 | (hw << 21) | (imm16 << 5) | rt
def str_w_post(rt, rn, imm): return 0xb8000400 | ((imm & 0x1ff) << 12) | (rn << 5) | rt     # str wRt,[xRn],#imm
def cbz_x(rt, pc, tgt):
    d = (tgt - pc) // 4; assert (tgt - pc) % 4 == 0 and -(1 << 18) <= d < (1 << 18)
    return 0xb4000000 | ((d & 0x7ffff) << 5) | rt
def ldr_lit_w(rt, pc, tgt):
    d = (tgt - pc) // 4; assert (tgt - pc) % 4 == 0 and -(1 << 18) <= d < (1 << 18)
    return 0x18000000 | ((d & 0x7ffff) << 5) | rt

def new_emit():
    w = []; T = []
    def add(word, text): w.append(word); T.append(text)
    def pc(): return E_LO + 4 * len(w)
    add(movz_w(8, 0x8000),        'mov w8, #0x8000')                 # WAIT_FOR_ME: pkt7 opcode 0x13, count 0 (чётность счёта -> бит 15)
    add(movk_w(8, 0x7013, 1),     'movk w8, #0x7013, lsl #16')
    add(str_w_post(8, 0, 4),      'str w8, [x0], #4')
    add(movz_w(9, 1),             'mov w9, #1')                      # EVENT_WRITE: pkt7 opcode 0x46, count 1
    add(movk_w(9, 0x7046, 1),     'movk w9, #0x7046, lsl #16')
    add(str_w_post(9, 0, 4),      'str w9, [x0], #4')
    add(movz_w(10, 0x31),         'mov w10, #0x31')                  # CACHE_INVALIDATE
    add(str_w_post(10, 0, 4),     'str w10, [x0], #4')
    add(0xf949bce8,               'ldr x8, [x7, #0x1378]')           # прежний REG_TO_MEM: те же слова, указатель = x0
    add(cbz_x(8, pc(), E_RET),    'cbz x8, #0x%x' % (IB + E_RET))
    add(ldr_lit_w(12, pc(), E_LIT_R2M), 'ldr w12, #0x%x' % (IB + E_LIT_R2M))
    add(0xf949b8ef,               'ldr x15, [x7, #0x1370]')
    add(str_w_post(12, 0, 4),     'str w12, [x0], #4')
    add(0xf94d9ce8,               'ldr x8, [x7, #0x1b38]')
    add(0xb9400109,               'ldr w9, [x8]')
    add(0x3202012b,               'orr w11, w9, #0x40000000')
    add(str_w_post(11, 0, 4),     'str w11, [x0], #4')
    add(str_w_post(15, 0, 4),     'str w15, [x0], #4')
    add(0xd360fde8,               'lsr x8, x15, #0x20')
    add(str_w_post(8, 0, 4),      'str w8, [x0], #4')
    n = (E_HI - E_LO) // 4; assert len(w) <= n, (len(w), n)
    k = len(w)
    while len(w) < n: add(NOP, 'nop')
    return w, T, k

NEW_EMIT, NEW_TEXT, N_INSTR = new_emit()
assert NEW_EMIT == [0x52900008, 0x72ae0268, 0xb8004408, 0x52800029, 0x72ae08c9, 0xb8004409, 0x5280062a, 0xb800440a,
                    0xf949bce8, 0xb4000268, 0x1800028c, 0xf949b8ef, 0xb800440c, 0xf94d9ce8, 0xb9400109, 0x3202012b,
                    0xb800440b, 0xb800440f, 0xd360fde8, 0xb8004408] + [NOP] * 8

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM); md.detail = True
def dec(w, rva):
    i = list(md.disasm(struct.pack('<I', w), IB + rva))
    return ('%s %s' % (i[0].mnemonic, i[0].op_str)).strip() if i else '??'
for k, (wd, t) in enumerate(zip(NEW_EMIT, NEW_TEXT)):
    assert dec(wd, E_LO + 4 * k) == t, (hex(E_LO + 4 * k), '%08x' % wd, dec(wd, E_LO + 4 * k), t)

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
    return [struct.unpack_from('<II', b, rp + 8 * i) for i in range(vsz // 8)]
def pdata_func(b, rva):
    best = None
    for beg, uw in pdata_entries(b):
        if beg <= rva and (best is None or beg > best[0]): best = (beg, uw)
    if best is None: return None
    beg, uw = best
    if uw & 3: ln = ((uw >> 2) & 0x7ff) * 4
    else:
        _, xo = foff(b, uw); ln = (struct.unpack_from('<I', b, xo)[0] & 0x3ffff) * 4
    return beg, beg + ln

# ---------------- статический анализ ссылок на эмиттер ----------------
def all_code_words(b):
    for name, hdr, vsz, va, rsz, rp in sections(b):
        if name not in ('.text', 'PAGE', 'INIT'): continue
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
        if (w & 0x9f000000) == 0x90000000:                       # adrp: ищем add/ldr/str imm по тому же регистру в 4 следующих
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
def abs_ptr_into(b, lo, hi):
    out = []
    for name, hdr, vsz, va, rsz, rp in sections(b):
        if name in ('.rdata', '.data', 'PAGEDATA'):
            for o in range(rp, rp + min(vsz, rsz) - 7, 4):
                v = struct.unpack_from('<Q', b, o)[0]
                if (v >> 32) == 1 and lo <= v - IB < hi: out.append((name, va + o - rp, v))
    return out
def regs_written(w, rva):
    i = list(md.disasm(struct.pack('<I', w), IB + rva))[0]
    rd, wr = i.regs_access()
    names = set()
    for r in wr:
        n = i.reg_name(r)
        if n and n[0] in 'wx' and n[1:].isdigit(): names.add('x' + n[1:])
        else: names.add(n)
    return names, i

# ---------------- эмулятор по словам образа ----------------
M64 = (1 << 64) - 1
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
    def __init__(self, img):
        self.img = img; self.x = [0] * 31; self.sp = 0x7fff00000000; self.mem = {}; self.wr = set(); self.z = False; self.n = 0
    def reg(self, r):
        r = r.strip()
        if r in ('xzr', 'wzr'): return 0
        if r == 'sp': return self.sp
        v = self.x[int(r[1:])]
        return v & 0xffffffff if r[0] == 'w' else v
    def setreg(self, r, v):
        r = r.strip()
        if r in ('xzr', 'wzr'): return
        v &= (0xffffffff if r[0] == 'w' else M64)
        if r == 'sp': self.sp = v
        else: self.x[int(r[1:])] = v
    def rd(self, a, n): return int.from_bytes(bytes(self.mem.get(a + i, 0) for i in range(n)), 'little')
    def wrm(self, a, n, v):
        for i, b in enumerate((v & ((1 << (8 * n)) - 1)).to_bytes(n, 'little')): self.mem[a + i] = b; self.wr.add(a + i)
    def poke(self, a, n, v):
        for i, b in enumerate(v.to_bytes(n, 'little')): self.mem[a + i] = b
    def memop(self, t):
        mm = re.match(r'\[(\w+)(?:, ([^\]]+))?\](!)?$', t); assert mm, t
        base = self.reg(mm.group(1)); off = mm.group(2); ea = base
        if off:
            p = [q.strip() for q in off.split(',')]
            if p[0].startswith('#'): ea = base + immv(p[0])
            else:
                rv = self.reg(p[0])
                if len(p) > 1: assert p[1] == 'uxtw #2', t; rv = (rv & 0xffffffff) << 2
                ea = base + rv
        return mm.group(1), base, ea & M64, bool(mm.group(3))
    def run(self, pc, stops=(), ret_to=None, maxsteps=3000):
        if ret_to is not None: self.x[30] = ret_to
        while True:
            self.n += 1; assert self.n < maxsteps * 100
            if pc in stops: return pc
            w = word(self.img, pc)
            i = list(md.disasm(struct.pack('<I', w), IB + pc))
            assert i, hex(pc)
            m = i[0].mnemonic; o = split_ops(i[0].op_str); nxt = pc + 4
            if m == 'nop': pass
            elif m == 'ret':
                if self.x[30] == 0xdead: return ('ret', 0xdead)          # возврат на сентинел
                nxt = self.x[30]
            elif m == 'b': nxt = immv(o[0]) - IB
            elif m == 'bl': self.x[30] = IB + pc + 4 - IB; nxt = immv(o[0]) - IB
            elif m in ('cbz', 'cbnz'):
                if (self.reg(o[0]) == 0) == (m == 'cbz'): nxt = immv(o[1]) - IB
            elif m == 'mov' and o[1].startswith('#'): self.setreg(o[0], immv(o[1]))
            elif m == 'mov': self.setreg(o[0], self.reg(o[1]))
            elif m == 'movk':
                sh = int(o[2].split('#')[1], 0) if len(o) > 2 else 0
                self.setreg(o[0], (self.reg(o[0]) & ~(0xffff << sh)) | (immv(o[1]) << sh))
            elif m in ('add', 'sub'):
                a = self.reg(o[1]); b = immv(o[2]) if o[2].startswith('#') else self.reg(o[2])
                assert len(o) == 3, i[0].op_str
                self.setreg(o[0], a + b if m == 'add' else a - b)
            elif m == 'asr':
                a = self.reg(o[1]); bits = 64 if o[1][0] == 'x' else 32
                if a >> (bits - 1): a -= 1 << bits
                self.setreg(o[0], a >> immv(o[2]))
            elif m == 'lsr': self.setreg(o[0], self.reg(o[1]) >> immv(o[2]))
            elif m == 'orr': self.setreg(o[0], self.reg(o[1]) | immv(o[2]))
            elif m == 'and': self.setreg(o[0], self.reg(o[1]) & immv(o[2]))
            elif m == 'cmp': self.z = (self.reg(o[0]) == (immv(o[1]) if o[1].startswith('#') else self.reg(o[1])))
            elif m == 'csel':
                assert o[3] in ('eq', 'ne'), o
                take = self.z if o[3] == 'eq' else (not self.z)
                self.setreg(o[0], self.reg(o[1]) if take else self.reg(o[2]))
            elif m == 'ldr' and o[1].startswith('#'): self.setreg(o[0], word(self.img, immv(o[1]) - IB))
            elif m in ('ldr', 'str'):
                sz = 8 if o[0][0] == 'x' else 4
                post = o[2] if len(o) == 3 else None
                bn, base, ea, wb = self.memop(o[1])
                if post is not None: ea = base
                if m == 'ldr': self.setreg(o[0], self.rd(ea, sz))
                else: self.wrm(ea, sz, self.reg(o[0]))
                if post is not None: self.setreg(bn, base + immv(post))
                elif wb: self.setreg(bn, ea)
            elif m == 'stp':
                sz = 8 if o[0][0] == 'x' else 4
                bn, base, ea, wb = self.memop(o[2]); assert not wb
                self.wrm(ea, sz, self.reg(o[0])); self.wrm(ea + sz, sz, self.reg(o[1]))
            else: raise AssertionError((hex(pc), m, i[0].op_str))
            pc = nxt

H = 0xffffd18150000000; RING = 0xffffa00000100000; CTX = 0xffffd18160000000
def mk(img, t1378, reg_val, ex=None, t1370=0x8000022000, ring=RING):
    e = Emu(img)
    e.poke(H + 0x12d8, 8, ring); e.poke(H + 0x1378, 8, t1378); e.poke(H + 0x1370, 8, t1370); e.poke(H + 0x1b38, 8, 0x7000); e.poke(0x7000, 4, reg_val)
    e.poke(H + 0x7c, 4, 0x41)
    return e
def run_emitter(img, t1378, ttbr, start=0xff000, reg_val=0x0002a008, t1370=0x8000022000, w3=0x70df0001):
    e = mk(img, t1378, reg_val, t1370=t1370)
    e.x[0] = H; e.x[1] = RING + 4 * start; e.x[2] = ttbr; e.x[3] = w3
    for r in (4, 5, 6, 10, 13, 14, 15, 16, 19): e.x[r] = 0xa5a5000000000000 | r      # маркеры
    e.x[7] = 0x77; e.x[8] = 0x88; e.x[9] = 0x99; e.x[11] = 0xbb; e.x[12] = 0xcc; e.x[30] = 0xdead
    before = list(e.x); p0 = e.x[1]
    e.run(E_ENTRY)                                # ret отдаёт ('ret', x30) = сентинел 0xdead
    n = (e.x[0] - p0) // 4
    words = [e.rd(p0 + 4 * k, 4) for k in range(n)]
    changed = {r for r in range(31) if e.x[r] != before[r]}
    return words, e, p0, before, changed

def run_chunk(img, t1378, ttbr, start=0xff000, reg_val=0x0002a008, t1370=0x8000022000):
    """0x1c8b8..0x1c978 целиком: PROT0, WFI, bl эмиттера (при [sp+0x10]=1), PROT1."""
    e = mk(img, t1378, reg_val, t1370=t1370)
    e.x[21] = H; e.x[23] = CTX; e.poke(CTX + 0x28, 8, ttbr); e.poke(CTX + 0x30, 4, 0x1234)
    e.poke(e.sp + 0x10, 4, 1); e.poke(e.sp + 0x20, 4, 0)
    e.x[0] = RING + 4 * start; p0 = e.x[0]; e.x[30] = 0xdead
    e.run(CHUNK_LO, stops=(CHUNK_HI,))
    n = (e.x[0] - p0) // 4
    return [e.rd(p0 + 4 * k, 4) for k in range(n)], e, p0
def run_reserve(img, t1378, base=0x1f):
    e = mk(img, t1378, 0x0002a008)
    e.x[21] = H; e.x[23] = CTX; e.x[22] = base; e.x[11] = 0
    e.run(RES_LO, stops=(RES_HI,))
    return e.x[22] & 0xffffffff, e

def expected_orig(ttbr, t1378, t1370=0x8000022000, reg=0x0002a008):
    w = [0x70d38003, ttbr & 0xffffffff, (ttbr >> 32) & 0xffffffff, 0]
    if t1378: w += [0x703e8003, reg | 0x40000000, t1370 & 0xffffffff, (t1370 >> 32) & 0xffffffff]
    return w
NEWW = [0x70138000, 0x70460001, 0x00000031]
def expected_new(ttbr, t1378, **k):
    o = expected_orig(ttbr, t1378, **k); return o[:4] + NEWW + o[4:]

def selftest(orig, new, tag, rows=None):
    """(4) эмуляция слов файла: orig = слова кольца E1da; new = те же + 3 слова после 4-го; обе ветки [H+0x1378]."""
    for t1378 in (0, 0xffffc6806873c000):
        for ttbr in (0xb2d4a000, 0x999da000, 0x1_ffd9d000, 0x0001_0000_dead_f000):
            wo, eo, p0o, bo, co = run_emitter(orig, t1378, ttbr)
            wn, en, p0n, bn, cn = run_emitter(new, t1378, ttbr)
            assert wo == expected_orig(ttbr, t1378), (tag, 'orig', [hex(x) for x in wo])
            assert wn == expected_new(ttbr, t1378), (tag, 'new', [hex(x) for x in wn])
            assert wn == wo[:4] + NEWW + wo[4:]
            # адреса: те же ячейки кольца, подряд от x1; ничего вне [x1, x1+4n)
            assert eo.wr == {p0o + k for k in range(4 * len(wo))} and en.wr == {p0n + k for k in range(4 * len(wn))}
            assert en.x[0] == p0n + 4 * len(wn) and eo.x[0] == p0o + 4 * len(wo)
            # w3 цел; x1,x2,x4..x6, x19+ и sp не изменены; клоберы new не шире orig
            assert en.x[3] == 0x70df0001 and eo.x[3] == 0x70df0001
            assert cn <= {0, 7, 8, 9, 10, 11, 12, 13, 14, 15} and cn <= co, (tag, cn, co)   # динамические клоберы new не шире orig; x30 цел
            assert en.x[7] == H and eo.x[7] == H and en.sp == eo.sp
            if rows is not None: rows.append((t1378 != 0, ttbr, len(wo), len(wn), sorted(cn), sorted(co)))
    # дифференциальный прогон
    rnd = random.Random(2026)
    for _ in range(600):
        t1378 = rnd.choice((0, rnd.getrandbits(64) | 1)); ttbr = rnd.getrandbits(64)
        reg = rnd.getrandbits(18); t70 = rnd.getrandbits(64); start = rnd.randrange(0, 0x3000)
        wo, eo, *_a = run_emitter(orig, t1378, ttbr, start=start, reg_val=reg, t1370=t70)
        wn, en, *_b = run_emitter(new, t1378, ttbr, start=start, reg_val=reg, t1370=t70)
        assert wo == expected_orig(ttbr, t1378, t1370=t70, reg=reg) and wn == wo[:4] + NEWW + wo[4:], (tag, hex(ttbr))
    return True

def chunk_check(orig, new, tag):
    res = {}
    for t1378 in (0, 0xffffc6806873c000):
        for ttbr in (0xb2d4a000, 0x999da000):
            wo, eo, p0o = run_chunk(orig, t1378, ttbr); wn, en, p0n = run_chunk(new, t1378, ttbr)
            exp_o = [0x70df0001, 0, 0x70268000] + expected_orig(ttbr, t1378) + [0x70df0001, 1]
            exp_n = [0x70df0001, 0, 0x70268000] + expected_new(ttbr, t1378) + [0x70df0001, 1]
            assert wo == exp_o, (tag, [hex(x) for x in wo]); assert wn == exp_n, (tag, [hex(x) for x in wn])
            ro, _ = run_reserve(orig, t1378); rn, _ = run_reserve(new, t1378)
            assert ro - 0x1f == len(wo) and rn - 0x1f == len(wn), (tag, t1378, ro - 0x1f, len(wo), rn - 0x1f, len(wn))   # резерв = эмиссия (обе ветки)
            rw = lambda e: {a for a in e.wr if RING <= a < RING + 0x1000000}
            assert rw(en) == {p0n + k for k in range(4 * len(wn))} and rw(eo) == {p0o + k for k in range(4 * len(wo))}
            # вне кольца пишутся только поля H (+0x7c, +0x13e0, +0x13e8): те же адреса и значения, что у p1q
            assert (en.wr - rw(en)) == (eo.wr - rw(eo)) and all(en.mem[a] == eo.mem[a] for a in en.wr - rw(en)), tag
            assert en.x[0] - p0n == 4 * len(wn) and eo.x[0] - p0o == 4 * len(wo)
            res[(t1378 != 0, ttbr)] = (len(wo), len(wn), ro - 0x1f, rn - 0x1f, wo, wn)
    return res


# ---------------- CFG: эмиттер достижим ТОЛЬКО через ветку 0x1c6ec (резерв 0x1c6fc/0x1c704) ----------------
FN_LO, FN_HI = 0x1bfe0, 0x1ccf0                   # 0x1bfe0 (отправка батча): код до литералов 0x1ccf0
RC, ROOT_SAME, ROOT_DIFF = 0x1c62c, 0x1c660, 0x1c6f8   # проверка корня; str wzr,[sp,#0x10]; str w8(=1),[sp,#0x10]
REGION_HI = 0x1c918                                    # bl эмиттера
def cfg_checks(img, tag):
    succ = {}; text = {}
    for r in range(FN_LO, FN_HI, 4):
        i = list(md.disasm(struct.pack('<I', word(img, r)), IB + r))
        if not i: succ[r] = []; continue
        m, o = i[0].mnemonic, i[0].op_str; text[r] = m + ' ' + o
        mm = re.search(r'#(0x[0-9a-f]+)$', o)
        if m == 'b': s = [int(mm.group(1), 16) - IB]
        elif m.startswith('b.') or m in ('cbz', 'cbnz', 'tbz', 'tbnz'): s = [int(mm.group(1), 16) - IB, r + 4]
        elif m in ('ret', 'brk'): s = []
        elif m in ('br', 'braa', 'brab', 'braaz', 'brabz', 'eret'): raise AssertionError('indirect branch in function at %x' % r)
        else: s = [r + 4]
        succ[r] = s
    ext = [(a, t) for a, ts in succ.items() for t in ts if not (FN_LO <= t < FN_HI)]
    assert not ext, 'edges leave the function: %s' % ext
    def reach(start, blocked=()):
        seen = set(); st = [start]
        while st:
            n = st.pop()
            if n in seen or n in blocked or n not in succ: continue
            seen.add(n); st += succ[n]
        return seen
    R = reach(FN_LO)
    assert CHUNK_LO in R and CALL_SITE in R and RC in R
    assert CHUNK_LO not in reach(FN_LO, {RC}) and CALL_SITE not in reach(FN_LO, {RC}), 'path to switch chunk bypasses 0x1c62c'
    assert CHUNK_LO not in reach(RC, {ROOT_SAME, ROOT_DIFF}), 'path 0x1c62c -> chunk bypasses both [sp+0x10] stores'
    into = [(a, t) for a, ts in succ.items() if not (RC <= a < REGION_HI) for t in ts if RC < t <= REGION_HI]
    assert not into, 'branch from outside into 0x1c630..0x1c918: %s' % into
    back = [(a, t) for a, ts in succ.items() if RC <= a <= REGION_HI for t in ts if t < a and t >= 0x1c000]
    assert not back, 'backward edge in region: %s' % back
    straight = [r for r in range(0x1c6ec, 0x1c714, 4) if succ[r] != [r + 4]]
    assert not straight, 'branch inside reserve block 0x1c6ec..0x1c714'
    def stores(lo_off, hi_off):
        out = []
        for r in range(0x1c004, FN_HI, 4):
            t = text.get(r, '')
            mm = re.match(r'(str|stur|strb|strh) (\w+), \[sp(?:, #(-?0x[0-9a-f]+|-?\d+))?\]$', t)
            if mm:
                sz = {'str': 8 if mm.group(2)[0] == 'x' else 4, 'stur': 8 if mm.group(2)[0] == 'x' else 4, 'strb': 1, 'strh': 2}[mm.group(1)]
                off = int(mm.group(3), 0) if mm.group(3) else 0
                if off < hi_off and off + sz > lo_off: out.append(r)
            mm = re.match(r'stp (\w+), (\w+), \[sp(?:, #(-?0x[0-9a-f]+|-?\d+))?\]$', t)
            if mm:
                sz = 8 if mm.group(1)[0] == 'x' else 4
                off = int(mm.group(3), 0) if mm.group(3) else 0
                if off < hi_off and off + 2 * sz > lo_off: out.append(r)
            elif re.match(r'st\w+ ', t) and 'sp' in t and not re.match(r'(str|stur|strb|strh|stp) ', t): out.append(r)
        return out
    s10, s1c = stores(0x10, 0x14), stores(0x1c, 0x20)
    assert s10 == [0x1c020, 0x1c190, ROOT_SAME, ROOT_DIFF], [hex(x) for x in s10]
    assert s1c == [0x1c038, 0x1c0a8, 0x1c0c0, 0x1c668, 0x1c67c, 0x1c700], [hex(x) for x in s1c]
    taken = sorted(set(int(re.search(r'#(0x[0-9a-f]+|\d+)$', t).group(1), 0) for t in text.values() if re.match(r'add x\d+, sp, #', t)))
    assert all(not (x <= 0x1f and 0x10 < x + 1) for x in taken if x <= 0x1f) and min(taken) > 0x1f, taken
    # снаружи функции внутрь (кроме входа 0x1bfe0) никто не прыгает
    outside = [(a, t, k) for a, t, k in refs_into(img, FN_LO + 4, FN_HI) if not (FN_LO <= a < FN_HI)]
    assert not outside, 'jumps into function interior from outside: %s' % outside
    return ('%s: функция 0x%x..0x%x без br/ret-за-пределы; все пути к 0x1c8b8/0x1c918 идут через 0x1c62c, далее через 0x1c660 ([sp+0x10]=0, путь TLB 0x1e098) ИЛИ 0x1c6f8 ([sp+0x10]=1, резерв 0x1c6fc..0x1c710); '
            'обратных рёбер в 0x1c62c..0x1c918 нет; записи [sp+0x10]: %s; [sp+0x1c]: %s; блок 0x1c6ec..0x1c714 без ветвлений; адресов sp+0x10..0x1f не берётся; извне в тело функции не прыгает никто' %
            (tag, FN_LO, FN_HI, ' '.join('0x%x' % x for x in s10), ' '.join('0x%x' % x for x in s1c)))

def listing(b, lo, hi, other=None):
    lines = []
    for rva in range(lo, hi, 4):
        w = word(b, rva)
        mark = '   <-- CHANGED' if other is not None and word(other, rva) != w else ''
        lines.append('0x%x  dd=%08x  file=%s  %s%s' % (rva, w, struct.pack('<I', w).hex(), dec(w, rva) if w else 'udf #0 (zero word)', mark))
    return lines

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, '..', 'p1q', 'qcdxkm8250-s4a-p1q.unsigned.sys')
dst = os.path.join(here, 'qcdxkm8250-s4a-p1r.unsigned.sys')
g = open(src, 'rb').read()
assert hashlib.sha1(g).hexdigest() == IN_SHA1, 'input sha1 mismatch'
c, ck = pe_checksum(g); st = struct.unpack_from('<I', g, ck)[0]
print('p1q stored checksum', hex(st), 'calc', hex(c)); assert st == c

# ---- старые слова ----
for k, w in enumerate(OLD_EMIT):
    r = E_LO + 4 * k; nm, off = foff(g, r)
    assert nm == '.text' and off == r - 0x1a00 and word(g, r) == w, 'old emit word mismatch at %x' % r
for r, w in OLD_RES.items():
    assert foff(g, r)[1] == r - 0x1a00 and word(g, r) == w, 'old reserve word mismatch at %x' % r
CONTEXT = {  # то, что обязано остаться как есть
    0x1dfb8: 0xaa0003e7, 0x1dfbc: 0xf9496ceb, 0x1dfc0: 0x1800064c, 0x1e010: 0xb829599f, E_RET: 0xd65f03c0,
    E_LIT_SMMU: 0x70d38003, E_LIT_R2M: 0x703e8003, 0x1e090: 0x52800180, 0x1e094: 0xd65f03c0,
    0x1c708: 0xa90aaff7, 0x1c70c: 0xf100013f, 0x1c710: 0x1a880156, 0x1c764: 0x110022c8, 0x1c918: 0x940005a8, 0x1c910: 0x3400016a,
    0x1c8bc: 0x18002203, 0x1c940: 0xf9496eab, 0x1c950: 0xb8295963, 0x1c6ec: 0xf949bea9,
}
for r, w in CONTEXT.items(): assert word(g, r) == w, 'context mismatch at %x: %08x want %08x' % (r, word(g, r), w)
assert word(g, 0x1ccfc) == 0x70df0001 and word(g, 0x1cd00) == 0x70268000          # литералы PROT и WFI в вызывающем
print('old words: %d emitter + 2 reserve + %d context words verified' % (len(OLD_EMIT), len(CONTEXT)))

# ---- (1) ссылки на эмиттер: что читает литералы, кто входит внутрь 0x1e014..0x1e080 ----
LO, HI = E_ENTRY, 0x1e090
refs = refs_into(g, LO, HI)
exp_refs = [(CALL_SITE, E_ENTRY, 'b/bl'), (0x1dfc0, E_LIT_SMMU, 'ldr-literal'), (0x1e018, E_RET, 'bcond/cbz'), (0x1e020, E_LIT_R2M, 'ldr-literal')]
assert refs == sorted(exp_refs), refs
print('refs into 0x%x..0x%x (p1q): %s' % (LO, HI, ['0x%x->0x%x %s' % r for r in refs]))
assert not abs_ptr_into(g, 0x1dfa0, 0x1e0a0), abs_ptr_into(g, 0x1dfa0, 0x1e0a0)
rl = reloc_hits(g)
for t, a in rl: assert not (E_LO - 8 <= a < E_HI + 16 or RES_ADD_A - 8 <= a <= RES_ADD_B + 8), 'reloc near patch %x' % a
pf = pdata_func(g, E_ENTRY); assert pf is None or not (pf[0] <= E_RET and E_ENTRY < pf[1]), 'emitter covered by .pdata %s' % (pf,)
assert not [b for b, u in pdata_entries(g) if E_ENTRY <= b < 0x1e0a0]
print('.pdata: nearest below 0x%x: %s (does not cover emitter); no reloc entries near patched bytes; no abs64 pointers into 0x1dfa0..0x1e0a0' % (E_ENTRY, '0x%x..0x%x' % pf if pf else None))

# ---- (2) регистры: записи оригинала и нового ----
def written(img, lo, hi, kind):
    s = set(); flags = False
    for r in range(lo, hi, 4):
        names, i = regs_written(word(img, r) if kind == 'img' else img[(r - lo) // 4], r)
        for n in names:
            if n == 'nzcv': flags = True
            else: s.add(n)
    return s, flags
base_part, f0 = written(g, E_ENTRY, E_LO, 'img')                 # 0x1dfb8..0x1e010 (не меняется)
orig_tail, f1 = written(OLD_EMIT, E_LO, E_HI, 'list'); new_tail, f2 = written(NEW_EMIT, E_LO, E_HI, 'list')
O = base_part | orig_tail; N = base_part | new_tail
assert not (f0 or f1 or f2), 'flags written'
assert N <= O, (sorted(N - O))
for forbid in ('x1', 'x2', 'x3', 'x4', 'x5', 'x6', 'sp', 'x29', 'x30', 'x16', 'x17', 'x18') + tuple('x%d' % k for k in range(19, 29)):
    assert forbid not in N, forbid
print('clobbers: orig %s ; new %s ; new-subset-of-orig OK; x3 not written; no flags' % (sorted(O, key=lambda s: int(s[1:])), sorted(N, key=lambda s: int(s[1:]))))

# ---- применение ----
h = bytearray(g)
PATCH = {}
for k, w in enumerate(NEW_EMIT): PATCH[E_LO + 4 * k] = (OLD_EMIT[k], w)
for r in (RES_ADD_A, RES_ADD_B): PATCH[r] = (OLD_RES[r], NEW_RES[r])
assert dec(NEW_RES[RES_ADD_A], RES_ADD_A) == 'add w10, w22, #0xc' and dec(NEW_RES[RES_ADD_B], RES_ADD_B) == 'add w8, w22, #0x10'
assert dec(OLD_RES[RES_ADD_A], RES_ADD_A) == 'add w10, w22, #9' and dec(OLD_RES[RES_ADD_B], RES_ADD_B) == 'add w8, w22, #0xd'
for r, (o, n) in PATCH.items():
    assert foff(g, r)[0] == '.text'
    struct.pack_into('<I', h, foff(g, r)[1], n)
c2, ck = pe_checksum(bytes(h)); struct.pack_into('<I', h, ck, c2)
open(dst, 'wb').write(h)
sha = hashlib.sha1(h).hexdigest()
print('p1r sha1', sha, 'size', len(h), 'checksum', hex(st), '->', hex(c2))

# ---- побайтный diff ----
diff = [i for i in range(len(h)) if h[i] != g[i]]
words = sorted(set(i & ~3 for i in diff))
exp_w = {ck} | {foff(g, r)[1] for r, (o, n) in PATCH.items() if o != n}
assert set(words) == exp_w, 'unexpected diff set'
assert all(ck <= i < ck + 4 for i in diff if i < 0x400), 'header changed beyond checksum'
assert len(h) == len(g)
print('byte diff: %d bytes in %d dwords (1 checksum + %d code words): file offsets %s' % (len(diff), len(words), len(words) - 1, ' '.join(hex(x) for x in words if x != ck)))
r_ = open(dst, 'rb').read(); assert hashlib.sha1(r_).hexdigest() == sha
cc, _ = pe_checksum(r_); assert struct.unpack_from('<I', r_, ck)[0] == cc
assert sections(r_) == sections(g), 'section headers changed'
for nm in ('.reloc', '.pdata', '.rdata', '.data', 'PAGE', 'PAGEDATA', 'INIT', '.rsrc', 'DxKmdAto'):
    s = [x for x in sections(g) if x[0] == nm][0]
    assert r_[s[5]:s[5] + s[4]] == g[s[5]:s[5] + s[4]], nm + ' changed'
assert foff(r_, E_RET)[1] == E_RET - 0x1a00 and word(r_, E_RET) == 0xd65f03c0 and word(r_, E_LIT_SMMU) == 0x70d38003 and word(r_, E_LIT_R2M) == 0x703e8003
refs2 = refs_into(r_, LO, HI)
assert refs2 == sorted([(CALL_SITE, E_ENTRY, 'b/bl'), (0x1dfc0, E_LIT_SMMU, 'ldr-literal'), (E_LO + 4 * 9, E_RET, 'bcond/cbz'), (E_LO + 4 * 10, E_LIT_R2M, 'ldr-literal')]), refs2
print('re-read from disk OK; checksum valid; section headers identical; .reloc/.pdata/.rdata/.data/PAGE/PAGEDATA/INIT/.rsrc byte-identical; ret and both literals untouched; refs after: %s' % (['0x%x->0x%x %s' % r for r in refs2],))

# ---- (3) CFG: эмиттер достижим только через ветку с резервом 0x1c6fc/0x1c704 ----
for _img, _tag in ((g, 'p1q'), (r_, 'p1r')): print(cfg_checks(_img, _tag))

# ---- (4) эмуляция слов готового файла ----
rows = []
selftest(g, r_, 'p1q->p1r', rows)
res = chunk_check(g, r_, 'p1q->p1r')
print('emulation: emitter words (E1da ring words / +3), 8 table cases + 600 random cases OK; chunk 0x1c8b8..0x1c978 + reserve 0x1c6ec..0x1c714 OK')

# ---- документы ----
outl = ['### base p1q sha1 %s' % IN_SHA1, '### out  qcdxkm8250-s4a-p1r.unsigned.sys sha1 %s' % sha,
        '### RVA = VA - 0x140000000; .text file = RVA - 0x1a00; dd=слово как покажет kd dd (little-endian), file=байты как в файле', '']
for title, lo, hi in (('reserve 0x1c6ec-0x1c718', 0x1c6ec, 0x1c718), ('emitter 0x1dfb8-0x1e098', 0x1dfb8, 0x1e098)):
    outl.append('== BEFORE (p1q) ' + title); outl += listing(g, lo, hi); outl.append('')
    outl.append('== AFTER (p1r) ' + title); outl += listing(r_, lo, hi, g); outl.append('')
outl.append('== kd acceptance (dd word order; .text, всегда резидентна)')
outl.append('dd qcdxkm8250+0x1c6fc L1 -> %08x   dd qcdxkm8250+0x1c704 L1 -> %08x' % (NEW_RES[RES_ADD_A], NEW_RES[RES_ADD_B]))
outl.append('dd qcdxkm8250+0x1e014 L1c -> ' + ' '.join('%08x' % w for w in NEW_EMIT) + '    ; L1c = 28 слов (kd: радикс 16)')
outl.append('dd qcdxkm8250+0x1e084 L3 -> d65f03c0 70d38003 703e8003')
open(os.path.join(here, 'disasm-before-after.txt'), 'w', encoding='utf-8').write('\n'.join(outl) + '\n')

tbl = ['# p1r: эмуляция слов готового файла (build_p1r.py; интерпретатор исполняет слова файла, без подстановок)', '',
       '## Эмиттер 0x1dfb8 (x0=H, x1=указатель кольца, x2=TTBR, x3=0x70df0001): слова кольца и итоговый x0', '',
       '| [H+0x1378] | TTBR | слов p1q | слов p1r | p1q (слова кольца) | p1r (слова кольца) | клоберы p1r |', '|---|---|---|---|---|---|---|']
for t1378 in (0, 0xffffc6806873c000):
    for ttbr in (0xb2d4a000,):
        wo = expected_orig(ttbr, t1378); wn = expected_new(ttbr, t1378)
        cl = [x for x in rows if x[0] == (t1378 != 0) and x[1] == ttbr][0]
        tbl.append('| %s | 0x%x | %d | %d | %s | %s | %s |' % ('!=0' if t1378 else '=0', ttbr, len(wo), len(wn), ' '.join('%08x' % x for x in wo), ' '.join('%08x' % x for x in wn), ' '.join('x%d' % q for q in cl[4])))
tbl += ['', '## Последовательность смены корня 0x1c8b8..0x1c978 (PROT0, WFI, SMMU_TABLE_UPDATE, [WFM, EVENT], [REG_TO_MEM], PROT1) и резерв 0x1c6ec..0x1c714 (w22 после, старт 0x1f)', '',
        '| [H+0x1378] | слов эмиссии p1q | резерв p1q (+) | слов эмиссии p1r | резерв p1r (+) |', '|---|---|---|---|---|']
for t1378 in (0, 0xffffc6806873c000):
    lo_, ln_, ro_, rn_, wo, wn = res[(t1378 != 0, 0xb2d4a000)]
    tbl.append('| %s | %d | %d | %d | %d |' % ('!=0' if t1378 else '=0', lo_, ro_, ln_, rn_))
lo_, ln_, ro_, rn_, wo, wn = res[(True, 0xb2d4a000)]
tbl += ['', 'Кольцо p1r при [H+0x1378]!=0, TTBR=0xb2d4a000 (вся последовательность смены корня, 16 слов = резерв +16; PROT0 70df0001 0, WFI 70268000, SMMU 4 слова, WFM+EVENT 3 слова, REG_TO_MEM 4 слова, PROT1 70df0001 1):', '', '    ' + ' '.join('%08x' % x for x in wn), '',
        'Эталон (E1da, work/runs/e1da-gpuring-flt.bin, 99 вхождений 70d38003): "70df0001 00000000 70268000 | 70d38003 lo hi 0 | 703e8003 4002a008 00022000 00000080 | 70df0001 00000001" = слова p1q выше.']
open(os.path.join(here, 'emulation-table.md'), 'w', encoding='utf-8').write('\n'.join(tbl) + '\n')
print('KD: dd qcdxkm8250+0x1c6fc L1 = %08x ; +0x1c704 L1 = %08x ; +0x1e014 L1c = %s' % (NEW_RES[RES_ADD_A], NEW_RES[RES_ADD_B], ' '.join('%08x' % w for w in NEW_EMIT)))
