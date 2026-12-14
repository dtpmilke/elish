import struct, hashlib, os, sys, re, random
sys.stdout.reconfigure(encoding='utf-8')
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
# build_p1q.py - p1q = p1n + ТОЛЬКО поле Alignment (DXGK_ALLOCATIONINFO) не меньше 64 КиБ, без изменения сдвига внутренней кучи.
#  В отличие от p1p (меняет константы цикла 0x263138/3c/44 => w9, а значит и w25 = w9+12 -> [alloc+0x128], [sp+0x10]) цикл
#  выравнивания не трогаем: w9 и w25 прежние. Правим только запись результата в [alloc+0x28] (единственный подтверждённый
#  читатель 0x2633fc -> 0x263410 stur w8,[x22,#-0x4c] = DXGK_ALLOCATIONINFO.Alignment):
#    0x26316c  str w8,[x20,#0x28]   ->   bl CAVE
#    CAVE      sub w8,w8,#1 ; orr w8,w8,#0xffff ; add w8,w8,#1 ; str w8,[x20,#0x28] ; ret
#  Для степени двойки a: результат = max(a, 0x10000).
# Cave: хвост PAGE за блоками p1m (VirtualSize PAGE уже 0xf7800 в p1m и p1n, заголовок секции не трогаем).
# ВНИМАНИЕ: тот же слот 0x355780 занимает cave p1o (0x355780..0x35578f); сборка p1o+p1q требует сдвинуть CAVE (например 0x3557a0).
# Подробно: PATCH.md. Запуск из корня:  python work/dev/p1q/build_p1q.py
IN_SHA1 = '64bc9507e8886f76a976a0392ce584d3917b4811'   # p1n unsigned (подписанный p1n c5f37785... имеет тот же код)
PAGE_VA, PAGE_RAW, PAGE_VSZ = 0x25e000, 0x1ca000, 0xf7800
HOOK = 0x26316c
CAVE = 0x355780
FN_LO, FN_HI = 0x262ee0, 0x263b14      # DxgkDdiCreateAllocation: .pdata (packed unwind), ret на 0x263b10
LOOP_END = 0x263174                    # после add w25,w9,#0xc (0x263170)
RESUME = 0x263170

def B(pc, t):
    d = t - pc; assert d % 4 == 0 and -(1 << 27) <= d < (1 << 27)
    return 0x14000000 | ((d >> 2) & 0x3ffffff)
def BL(pc, t):
    d = t - pc; assert d % 4 == 0 and -(1 << 27) <= d < (1 << 27)
    return 0x94000000 | ((d >> 2) & 0x3ffffff)

CAVE_WORDS = [  # (rva, word, ожидаемая расшифровка capstone)
    (CAVE + 0x00, 0x51000508, 'sub w8, w8, #1'),
    (CAVE + 0x04, 0x32003d08, 'orr w8, w8, #0xffff'),        # логическое immediate: 32 бита, 16 единиц: N=0 immr=0 imms=15
    (CAVE + 0x08, 0x11000508, 'add w8, w8, #1'),
    (CAVE + 0x0c, 0xb9002a88, 'str w8, [x20, #0x28]'),       # исходная инструкция 0x26316c без изменений
    (CAVE + 0x10, 0xd65f03c0, 'ret'),
]
CODE = [  # (rva, old_word, new_word, old_text, new_text) в PAGE
    (HOOK, 0xb9002a88, BL(HOOK, CAVE), 'str w8, [x20, #0x28]', 'bl #0x%x' % CAVE),
]
CONTEXT = [  # слова, которые обязаны быть как в p1n (только PAGE)
    (0x2630b0, 0xb9401ab8),  # ldr w24,[x21,#0x18]   запрошенное UMD выравнивание
    (0x263100, 0xb9400a89),  # ldr w9,[x20,#8]
    (0x263104, 0x367001a9),  # tbz w9,#0xe,0x263138  вход A
    (0x263138, 0x52800009),  # mov w9,#0
    (0x26313c, 0xf140071f),  # cmp x24,#1,lsl #12
    (0x263140, 0x540000e9),  # b.ls 0x26315c
    (0x263144, 0x52800009),  # mov w9,#0             вход B
    (0x263148, 0x5282000a),  # mov w10,#0x1000
    (0x26314c, 0x11000529),  # add w9,w9,#1
    (0x263150, 0x1ac92148),  # lsl w8,w10,w9
    (0x263154, 0xeb28431f),  # cmp x24,w8,uxtw
    (0x263158, 0x54ffffa8),  # b.hi 0x26314c
    (0x26315c, 0x52820008),  # mov w8,#0x1000
    (0x263160, 0xf900029a),  # str x26,[x20]
    (0x263164, 0x1ac92108),  # lsl w8,w8,w9
    (0x263168, 0xf9004e9b),  # str x27,[x20,#0x98]
    (0x26316c, 0xb9002a88),  # str w8,[x20,#0x28]    ВРЕЗКА: результат выравнивания
    (0x263170, 0x11003139),  # add w25,w9,#0xc       w8 не читается; сдвиг -> [alloc+0x128], [sp+0x10]
    (0x263174, 0xd2bf8008),  # mov x8,#0xfc000000    w8/x8 переопределяется здесь
    (0x263178, 0xb9012a99),  # str w25,[x20,#0x128]
    (0x263208, 0x32100128),  # orr w8,w9,#0x10000    ветка 1 МиБ (вход B)
    (0x263230, 0x17ffffc5),  # b 0x263144            вход B
    (0x2633fc, 0xb9402a88),  # ldr w8,[x20,#0x28]
    (0x263410, 0xb81b42c8),  # stur w8,[x22,#-0x4c]  DXGK_ALLOCATIONINFO.Alignment
    (0x263af8, 0xa8c47bfd),  # ldp x29,x30,[sp],#0x40  единственное восстановление lr
    (0x263b10, 0xd65f03c0),  # ret                      единственный выход
]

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
        if va <= rva < va + min(vsz, rsz):
            return name, rp + rva - va
    raise ValueError(hex(rva))

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
def dec(w, rva):
    i = list(md.disasm(struct.pack('<I', w), rva))
    return ('%s %s' % (i[0].mnemonic, i[0].op_str)).strip() if i else '??'

def word(b, rva):
    name, off = foff(b, rva)
    return struct.unpack_from('<I', b, off)[0]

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

def pdata_func(b, rva):
    """(begin, end) записи .pdata ARM64 с наибольшим BeginAddress <= rva (packed и xdata), либо None."""
    secs = {s[0]: s for s in sections(b)}
    _, _, vsz, va, rsz, rp = secs['.pdata']
    n = vsz // 8; ents = [struct.unpack_from('<II', b, rp + 8 * i) for i in range(n)]
    best = None
    for beg, uw in ents:
        if beg <= rva and (best is None or beg > best[0]): best = (beg, uw)
    if best is None: return None
    beg, uw = best
    if uw & 3: ln = ((uw >> 2) & 0x7ff) * 4                     # packed unwind: FunctionLength (11 бит, в словах)
    else:
        _, xo = foff(b, uw); ln = (struct.unpack_from('<I', b, xo)[0] & 0x3ffff) * 4   # xdata: FunctionLength = биты 0..17
    return beg, beg + ln

def branch_targets(b, lo, hi, tlo, thi):
    """Все прямые b/bl/b.cond/cbz/cbnz/tbz/tbnz в [lo,hi), цель которых в [tlo,thi]."""
    out = []
    for rva in range(lo, hi, 4):
        w = word(b, rva); op = w >> 24; t = None
        if (w >> 26) in (0b000101, 0b100101):
            imm = w & 0x3ffffff; imm -= (1 << 26) if imm >> 25 else 0; t = rva + 4 * imm
        elif op in (0x54, 0xb4, 0xb5, 0x34, 0x35):
            imm = (w >> 5) & 0x7ffff; imm -= (1 << 19) if imm >> 18 else 0; t = rva + 4 * imm
        elif op in (0x36, 0x37, 0xb6, 0xb7):
            imm = (w >> 5) & 0x3fff; imm -= (1 << 14) if imm >> 13 else 0; t = rva + 4 * imm
        if t is not None and tlo <= t <= thi: out.append((rva, t, dec(w, rva)))
    return out

def branch_targets_all(b, tlo, thi):
    """То же, но по всем кодовым секциям .text/PAGE/INIT."""
    out = []
    for name, hdr, vsz, va, rsz, rp in sections(b):
        if name not in ('.text', 'PAGE', 'INIT'): continue
        for k, (w,) in enumerate(struct.iter_unpack('<I', b[rp:rp + (min(vsz, rsz) // 4) * 4])):
            op = w >> 24; t = None
            if (w >> 26) in (0b000101, 0b100101):
                imm = w & 0x3ffffff; imm -= (1 << 26) if imm >> 25 else 0; t = va + 4 * k + 4 * imm
            elif op in (0x54, 0xb4, 0xb5, 0x34, 0x35):
                imm = (w >> 5) & 0x7ffff; imm -= (1 << 19) if imm >> 18 else 0; t = va + 4 * k + 4 * imm
            elif op in (0x36, 0x37, 0xb6, 0xb7):
                imm = (w >> 5) & 0x3fff; imm -= (1 << 14) if imm >> 13 else 0; t = va + 4 * k + 4 * imm
            if t is not None and tlo <= t <= thi: out.append((va + 4 * k, t, dec(w, va + 4 * k)))
    return out

def emulate(b, entry, regs, end_pc, maxsteps=600):
    """Интерпретатор РЕАЛЬНЫХ слов буфера b: от entry до end_pc. Поддержаны только инструкции пути (иначе assert).
    Возвращает dict {store: значение, записанное в [x20,#0x28] (str w8), regs, path} либо None (зависание)."""
    r = {'x24': 0, 'w8': 0, 'w9': 0, 'w10': 0, 'w25': 0, 'x30': None}; r.update(regs)
    fl = None; pc = entry; store = None; path = []
    for _ in range(maxsteps):
        if pc == end_pc:
            return {'store': store, 'regs': r, 'path': path}
        path.append(pc)
        w = word(b, pc)
        i = list(md.disasm(struct.pack('<I', w), pc))[0]
        m, o = i.mnemonic, [x.strip() for x in i.op_str.split(',')]
        nxt = pc + 4
        if m == 'mov':
            r[o[0]] = int(o[1].lstrip('#'), 0)
        elif m == 'add' and o[2].startswith('#'):
            r[o[0]] = (r[o[1]] + int(o[2].lstrip('#'), 0)) & 0xffffffff
        elif m == 'sub' and o[2].startswith('#'):
            r[o[0]] = (r[o[1]] - int(o[2].lstrip('#'), 0)) & 0xffffffff
        elif m == 'orr' and o[2].startswith('#'):
            r[o[0]] = (r[o[1]] | int(o[2].lstrip('#'), 0)) & 0xffffffff
        elif m == 'lsl':
            r[o[0]] = (r[o[1]] << (r[o[2]] & 31)) & 0xffffffff
        elif m == 'cmp':
            if o[1].startswith('#'):
                imm = int(o[1].lstrip('#'), 0)
                if len(o) > 2: imm <<= int(o[2].split('#')[1], 0)
                fl = (r['x24'], imm)
            else:
                assert o[1] == 'w8' and o[2] == 'uxtw', i.op_str
                fl = (r['x24'], r['w8'])
        elif m == 'b.ls':
            if fl[0] <= fl[1]: nxt = int(o[0].lstrip('#'), 0)
        elif m == 'b.hi':
            if fl[0] > fl[1]: nxt = int(o[0].lstrip('#'), 0)
        elif m == 'bl':
            r['x30'] = pc + 4; nxt = int(o[0].lstrip('#'), 0)
        elif m == 'ret':
            assert r['x30'] is not None; nxt = r['x30']
        elif m == 'str':
            if i.op_str == 'w8, [x20, #0x28]':
                assert store is None; store = r['w8']
        else:
            raise AssertionError('unexpected %x %s %s' % (pc, m, i.op_str))
        pc = nxt
    return None

def listing(b, lo, hi, other=None):
    lines = []
    for rva in range(lo, hi, 4):
        w = word(b, rva)
        mark = '   <-- CHANGED' if other is not None and word(other, rva) != w else ''
        lines.append('0x%x  dd=%08x  file=%s  %s%s' % (rva, w, struct.pack('<I', w).hex(), dec(w, rva) if w else 'udf #0 (zero word)', mark))
    return lines

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, '..', 'p1n', 'qcdxkm8250-s4a-p1n.unsigned.sys')
dst = os.path.join(here, 'qcdxkm8250-s4a-p1q.unsigned.sys')
dis_out = os.path.join(here, 'disasm-before-after.txt')
g = open(src, 'rb').read()
assert hashlib.sha1(g).hexdigest() == IN_SHA1, 'input sha1 mismatch'
c, ck = pe_checksum(g); st = struct.unpack_from('<I', g, ck)[0]
print('p1n stored checksum', hex(st), 'calc', hex(c)); assert st == c
h = bytearray(g)

# --- секции и хвост PAGE ---
secs = sections(g)
page = [s for s in secs if s[0] == 'PAGE'][0]
_, phdr, pvsz, pva, prsz, prp = page
assert (pva, prp, pvsz, prsz) == (PAGE_VA, PAGE_RAW, PAGE_VSZ, PAGE_VSZ), (hex(pva), hex(prp), hex(pvsz), hex(prsz))
nxt = min(s[3] for s in secs if s[3] > pva)
assert pva + pvsz <= nxt, 'PAGE end overlaps next section'
for rva, w, t in CAVE_WORDS:
    assert pva <= rva and rva + 4 <= pva + pvsz, 'cave outside PAGE VirtualSize: %x' % rva
t0 = 0x355770                                        # за блоками p1m (0x355720..0x35576f)
tail = g[prp + (t0 - pva): prp + pvsz]
assert tail == bytes(len(tail)), 'PAGE tail 0x%x..0x%x not zero' % (t0, pva + pvsz)
print('PAGE tail 0x%x..0x%x (%d bytes) is zero in p1n (p1o cave 0x355780 absent: p1o not in p1n lineage); cave 0x%x..0x%x' % (t0, pva + pvsz, len(tail), CAVE, CAVE + 0x14))

# --- .pdata: cave не покрыт; врезка внутри CreateAllocation ---
pf = pdata_func(g, CAVE); assert pf is None or not (pf[0] <= CAVE + 0x13 and CAVE < pf[1]), 'cave covered by .pdata %s' % (pf,)
hf = pdata_func(g, HOOK); assert hf == (FN_LO, FN_HI), 'hook function %s' % (hf,)
print('.pdata: cave not covered (nearest below: %s); hook inside function 0x%x..0x%x' % ('0x%x..0x%x' % pf if pf else None, hf[0], hf[1]))

# --- .reloc ---
touched = {HOOK} | {r for r, *_ in CAVE_WORDS}
for t, a in reloc_hits(g):
    for r in touched:
        assert not (a - 7 <= r <= a + 7), 'reloc at %x near %x' % (a, r)
print('reloc: no entries near hook or cave')

# --- контекст ---
for rva, w in CONTEXT:
    name, off = foff(g, rva)
    cur = struct.unpack_from('<I', g, off)[0]
    assert name == 'PAGE' and cur == w, 'context mismatch at %x: %08x want %08x' % (rva, cur, w)
print('context: %d words OK' % len(CONTEXT))

# --- (3) w8 после врезки не читается до перезаписи: 0x263170 не упоминает w8/x8, 0x263174 пишет x8 (movz) ---
assert not re.search(r'\b[wx]8\b', dec(word(g, 0x263170), 0x263170)), 'w8 used at 0x263170'
assert dec(word(g, 0x263174), 0x263174).startswith('mov x8,'), dec(word(g, 0x263174), 0x263174)
print('w8: dead between 0x26316c and 0x263174 (0x263170 %s; 0x263174 %s)' % (dec(word(g, 0x263170), 0x263170), dec(word(g, 0x263174), 0x263174)))

# --- (1) x30/lr: функция CreateAllocation целиком ---
lr_refs, rets, brs = [], [], []
for rva in range(FN_LO, FN_HI, 4):
    t = dec(word(g, rva), rva); assert t != '??', 'undecodable %x' % rva
    if re.search(r'\b(x30|w30|lr)\b', t): lr_refs.append((rva, t))
    if t.startswith('ret'): rets.append(rva)
    if re.match(r'(br|braa|brab|braaz|brabz|eret)\b', t): brs.append((rva, t))
assert lr_refs == [(0x262ef4, 'stp x29, x30, [sp, #-0x40]!'), (0x263af8, 'ldp x29, x30, [sp], #0x40')], lr_refs
assert rets == [0x263b10] and not brs, (rets, brs)
out_tgt = [(a, t, d) for a, t, d in branch_targets(g, FN_LO, FN_HI, 0, 0xffffffff) if not d.startswith('bl ') and not (FN_LO <= t < FN_HI)]
assert not out_tgt, 'branch leaves function: %s' % (out_tgt,)
skip = [(a, t, d) for a, t, d in branch_targets(g, FN_LO, FN_HI, 0x263afc, 0x263b10) if not d.startswith('bl ')]
assert not skip, 'branch into epilogue after ldp x29,x30: %s' % (skip,)
assert HOOK < 0x263af8
print('x30: only stp @0x262ef4 and ldp @0x263af8 reference lr in 0x%x..0x%x; single ret @0x263b10; no br; no branch leaves function; no branch into 0x263afc..0x263b10' % (FN_LO, FN_HI))

# --- входы в 0x263138..0x26316c (только 4 известных) и нет входов в 0x26316c / 0x263170 ---
xr = branch_targets_all(g, 0x263138, 0x263170)
exp = {(0x263104, 0x263138), (0x263140, 0x26315c), (0x263158, 0x26314c), (0x263230, 0x263144)}
assert set((a, t) for a, t, _ in xr) == exp, 'unexpected branch targets: %s' % (xr,)
print('branches into 0x263138..0x263170:', ['0x%x->0x%x' % (a, t) for a, t, _ in xr], '(none into 0x26316c/0x263170)')

# --- применение ---
for rva, oldw, neww, ot, nt in CODE:
    name, off = foff(g, rva)
    assert name == 'PAGE', (hex(rva), name)
    cur = struct.unpack_from('<I', g, off)[0]
    assert cur == oldw and dec(cur, rva) == ot, 'unexpected original at %x: %08x %s' % (rva, cur, dec(cur, rva))
    assert dec(neww, rva) == nt, 'new encoding at %x decodes as %s' % (rva, dec(neww, rva))
    struct.pack_into('<I', h, off, neww)
    print('CODE RVA 0x%x file 0x%x: %08x %s -> %08x %s' % (rva, off, oldw, ot, neww, nt))
assert CODE[0][2] == 0x9403c985, hex(CODE[0][2])
for rva, w, t in CAVE_WORDS:
    name, off = foff(g, rva)
    assert name == 'PAGE' and struct.unpack_from('<I', g, off)[0] == 0
    assert dec(w, rva) == t, 'cave %x: %08x decodes as %s, want %s' % (rva, w, dec(w, rva), t)
    struct.pack_into('<I', h, off, w)
    print('CAVE RVA 0x%x file 0x%x: 00000000 -> %08x %s' % (rva, off, w, t))
# (2) cave не пишет флаги: ни одного S-варианта; единственные побочные эффекты - w8, [x20+0x28], lr у bl
assert [t.split()[0] for _, _, t in CAVE_WORDS] == ['sub', 'orr', 'add', 'str', 'ret']

c2, ck = pe_checksum(bytes(h)); struct.pack_into('<I', h, ck, c2)
open(dst, 'wb').write(h)
sha = hashlib.sha1(h).hexdigest()
print('p1q sha1', sha, 'size', len(h), 'checksum', hex(st), '->', hex(c2))

# --- побайтный diff ---
diff = [i for i in range(len(h)) if h[i] != g[i]]
words = sorted(set(i & ~3 for i in diff))
exp_w = {ck} | {foff(g, HOOK)[1]} | {foff(g, r)[1] for r, *_ in CAVE_WORDS}
print('diff vs p1n (dword file offsets):', [hex(i) for i in words])
assert set(words) == exp_w, 'unexpected diff set'
assert all(ck <= i < ck + 4 for i in diff if i < 0x400), 'header changed beyond checksum'
assert len(h) == len(g)
print('byte diff: %d bytes in %d dwords: %s' % (len(diff), len(words), ' '.join('%x:%02x->%02x' % (i, g[i], h[i]) for i in diff)))
r = open(dst, 'rb').read(); assert hashlib.sha1(r).hexdigest() == sha
cc, _ = pe_checksum(r); assert struct.unpack_from('<I', r, ck)[0] == cc
assert sections(r) == sections(g), 'section headers changed'
print('re-read from disk OK; checksum valid; section headers identical to p1n')

# --- эмуляция (a): cave отдельно, степени двойки 2^12..2^31 ---
rows_a = []
for k in range(12, 32):
    a = 1 << k
    res = emulate(r, CAVE, {'w8': a, 'x30': RESUME}, RESUME)
    assert res is not None and res['store'] == max(a, 0x10000), (hex(a), res)
    assert res['regs']['w9'] == 0 and res['regs']['w10'] == 0            # w9/w10 не тронуты (начальные нули)
    rows_a.append((a, res['store']))
# и произвольные значения: результат = округление вверх до 64 КиБ (для степеней двойки - max)
random.seed(7)
for v in [random.randrange(1, 1 << 31) for _ in range(2000)] + [0x1000, 0x1fff, 0xffff, 0x10000, 0x10001]:
    res = emulate(r, CAVE, {'w8': v, 'x30': RESUME}, RESUME)
    assert res['store'] == ((v + 0xffff) & ~0xffff), hex(v)
print('emulation (a): 20 powers of two 2^12..2^31 OK (stored == max(a,0x10000)); 2005 arbitrary values == round_up_64K')

# --- эмуляция (b): РЕАЛЬНЫЕ слова end-to-end от обоих входов, p1n vs p1q ---
tests = [0, 1, 0x800, 0xfff, 0x1000, 0x1001, 0x2000, 0x3000, 0x4000, 0x8000, 0xffff, 0x10000, 0x10001, 0x18000, 0x20000,
         0x20001, 0x40000, 0x80000, 0xfffff, 0x100000, 0x100001, 0x200000, 0x400000, 0x10000000, 0x40000000, 0x40000001, 0x80000000, 0x80000001]
def run(buf, entry, x):
    return emulate(buf, entry, {'x24': x}, LOOP_END)
def cmp_case(entry, t, x):
    o = run(g, entry, x); n = run(r, entry, x)
    if o is None or n is None:
        assert o is None and n is None, 'hang differs w24=%#x' % t    # >2^31: зависание и в p1n (shift mod 32), не регрессия
        return None
    assert n['store'] == max(o['store'], 0x10000), 'w24=%#x old %#x new %#x' % (t, o['store'], n['store'])
    for reg in ('w9', 'w25', 'w10', 'x24'):
        assert n['regs'][reg] == o['regs'][reg], 'reg %s differs w24=%#x: %s vs %s' % (reg, t, o['regs'][reg], n['regs'][reg])
    assert n['regs']['w25'] == o['regs']['w9'] + 12
    assert n['regs']['x30'] == RESUME and o['regs']['x30'] is None      # у p1q bl вернулся ровно на 0x263170
    assert n['path'][-1] == 0x263170 and CAVE in n['path'] and (CAVE + 0x10) in n['path']
    if x > 0x10000: assert n['store'] == o['store']
    return o['store'], o['regs']['w25'], n['store'], n['regs']['w25']
rows_b = []
for en, entry in (('A 0x263138', 0x263138), ('B 0x263144', 0x263144)):
    for t in tests:
        x = t if entry == 0x263138 else (0x100000 if t < 0x100000 else t)   # ветка 1 МиБ: csel x24,0x100000,x24,lo (0x263218) перед входом B
        rows_b.append((en, t, x, cmp_case(entry, t, x)))
dense = set()
for k in range(0, 32):
    for d in (-1, 0, 1):
        v = (1 << k) + d
        if 0 <= v < (1 << 32): dense.add(v)
dense |= {random.randrange(0, 1 << 31) for _ in range(300)}
nd = 0
for t in sorted(dense):
    cmp_case(0x263138, t, t); nd += 1
    cmp_case(0x263144, t, 0x100000 if t < 0x100000 else t); nd += 1
print('emulation (b): %d table cases + %d dense cases OK: stored == max(p1n,0x10000); w9, w25, w10, x24 identical to p1n; bl returns to 0x263170' % (len(rows_b), nd))

fa = lambda v: '0x%x' % v
tbl = ['# p1q: эмуляция реальных слов (build_p1q.py, capstone-интерпретатор)', '',
       '## (a) cave отдельно: вход w8 = 2^k (результат записи в [x20,#0x28])', '', '| k | w8 на входе | записано в [alloc+0x28] |', '|---|---|---|']
tbl += ['| %d | 0x%x | 0x%x |' % (k, a, s) for k, (a, s) in zip(range(12, 32), rows_a)]
tbl += ['', '## (b) end-to-end: слова цикла от входа до 0x263174, p1n vs p1q', '',
        'Alignment = значение, записанное в [alloc+0x28]; w25 = w9+12 = сдвиг -> [alloc+0x128] (у p1q равен p1n во всех строках).', '',
        '| вход | w24 (UMD) | x24 в цикле | p1n: Alignment / w25 | p1q: Alignment / w25 |', '|---|---|---|---|---|']
for en, t, x, v in rows_b:
    if v is None: tbl.append('| %s | 0x%x | 0x%x | зависание (как в p1n) | зависание (как в p1n) |' % (en, t, x))
    else: tbl.append('| %s | 0x%x | 0x%x | 0x%x / %d | 0x%x / %d |' % (en, t, x, v[0], v[1], v[2], v[3]))
open(os.path.join(here, 'emulation-table.md'), 'w', encoding='utf-8').write('\n'.join(tbl) + '\n')

# --- disasm-before-after.txt ---
outl = ['### base p1n sha1 %s' % IN_SHA1, '### out  qcdxkm8250-s4a-p1q.unsigned.sys sha1 %s' % sha,
        '### RVA = VA - 0x140000000; PAGE file = RVA - 0x25e000 + 0x1ca000; dd=слово как покажет kd dd (little-endian), file=байты как в файле', '']
for title, lo, hi in (('hook zone 0x263138-0x263180', 0x263138, 0x263180), ('cave zone 0x355760-0x3557a0', 0x355760, 0x3557a0)):
    outl.append('== BEFORE (p1n) ' + title); outl += listing(g, lo, hi); outl.append('')
    outl.append('== AFTER (p1q) ' + title); outl += listing(r, lo, hi, g); outl.append('')
outl.append('== CreateAllocation 0x262ee0-0x263b14: все упоминания x30/lr, ret, эпилог (p1n = p1q вне врезки)')
for rva in range(FN_LO, FN_HI, 4):
    t = dec(word(r, rva), rva)
    if re.search(r'\b(x30|w30|lr)\b', t) or t.startswith('ret') or t.startswith('blr') or rva >= 0x263ae8: outl.append('0x%x  %s' % (rva, t))
outl.append('')
outl.append('== kd acceptance (dd word order)')
outl.append('dd qcdxkm8250+0x%x L1  -> %08x    ; bl 0x%x' % (HOOK, CODE[0][2], CAVE))
outl.append('dd qcdxkm8250+0x%x L5  -> %s' % (CAVE, ' '.join('%08x' % w for _, w, _ in CAVE_WORDS)))
open(dis_out, 'w', encoding='utf-8').write('\n'.join(outl) + '\n')
print('disasm written', dis_out)
print('KD: dd qcdxkm8250+0x%x L1 = %08x ; dd qcdxkm8250+0x%x L5 = %s' % (HOOK, CODE[0][2], CAVE, ' '.join('%08x' % w for _, w, _ in CAVE_WORDS)))
