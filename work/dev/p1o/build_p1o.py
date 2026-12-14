import struct, hashlib, os, sys, argparse
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
# build_p1o.py - p1o = p1n + CM3_CFG=0x4052 перед отпусканием сброса CM3 (GMU+0x1e000 <- 0).
#  Функция старта GMU 0x2bc680. Единственный путь к 0x2bca0c - cbz w9 на 0x2bc9d0; единственное отпускание сброса -
#  0x2bca18 `str wzr,[x9]` (x9 = [ctx+0x18]+0x1e000). Вытесняем эту инструкцию в cave:
#     0x355780 mov w8,#0x4052 ; str w8,[x9,#0xb4] (CM3_CFG) ; str wzr,[x9] (исходная) ; b 0x2bca1c
#  Аналог kgsl a6xx_gmu_fw_start: gmu_core_regwrite(A6XX_GMU_CM3_CFG, 0x4052) - иначе бит NMI (0x200), который ставит
#  0x2b6808 (cooperative reset), остаётся, и GMU грузится сразу в NMI-обработчик.
# Cave: хвост PAGE за блоками p1m (VirtualSize PAGE уже 0xf7800 в p1m и p1n, заголовок не трогаем).
# Запуск (по умолчанию p1n -> work/dev/p1o/qcdxkm8250-s4a-p1o.unsigned.sys):
#   python work/dev/p1o/build_p1o.py
# Поверх p1m (вывод ОБЯЗАТЕЛЬНО явно, чтобы не затереть основной p1o):
#   python work/dev/p1o/build_p1o.py --base p1m --out <путь.sys> [--disasm <путь.txt>]
BASES = {
    'p1n': ('p1n/qcdxkm8250-s4a-p1n.unsigned.sys', '64bc9507e8886f76a976a0392ce584d3917b4811'),
    'p1m': ('p1m/qcdxkm8250-s4a-p1m.unsigned.sys', '8a4871ab7b23de0ce5f18848e82fbbd286c7ccc2'),
}
PAGE_VSZ = 0xf7800          # и в p1m, и в p1n; конец PAGE = RVA 0x355800
CFG_OFF, CFG_VAL = 0xb4, 0x4052   # GMU+0x1e000+0xb4 = GMU+0x1e0b4 (A6XX_GMU_CM3_CFG 0x1F82D, (0x1F82D-0x1F800)*4 = 0xb4)

def B(pc, t):
    d = t - pc; assert d % 4 == 0 and -(1 << 27) <= d < (1 << 27)
    return 0x14000000 | ((d >> 2) & 0x3ffffff)

HOOK = 0x2bca18
RET = 0x2bca1c
CAVE = 0x355780
CAVE_WORDS = [  # (rva, word, ожидаемая расшифровка capstone)
    (CAVE + 0x00, 0x52800008 | (CFG_VAL << 5),                'mov w8, #0x4052'),
    (CAVE + 0x04, 0xb9000000 | ((CFG_OFF // 4) << 10) | (9 << 5) | 8, 'str w8, [x9, #0xb4]'),
    (CAVE + 0x08, 0xb900013f,                                  'str wzr, [x9]'),            # исходная инструкция 0x2bca18
    (CAVE + 0x0c, B(CAVE + 0x0c, RET),                         'b #0x%x' % RET),
]
CODE = [  # (rva, old_word, new_word, old_text, new_text) в PAGE
    (HOOK, 0xb900013f, B(HOOK, CAVE), 'str wzr, [x9]', 'b #0x%x' % CAVE),
]
# Контекст: вход (единственный cbz на 0x2bca0c), блок до врезки и первые инструкции за ней (доказательство живости w8/x9).
CONTEXT = [
    (0x2bc9d0, 0x340001e9),  # cbz w9, #0x2bca0c   - единственная ссылка на 0x2bca0c
    (0x2bca08, 0x17ffffe9),  # b #0x2bc9ac         - безусловный: падения в 0x2bca0c сверху нет
    (0x2bca0c, 0xf9400e88),  # ldr x8, [x20, #0x18]
    (0x2bca10, 0x5280000a),  # mov w10, #0         - w10 живёт до 0x2bca40
    (0x2bca14, 0x91407909),  # add x9, x8, #0x1e, lsl #12
    (0x2bca1c, 0xb9513a88),  # ldr w8, [x20, #0x1138]   - w8 переопределяется (w8 мёртв на врезке)
    (0x2bca20, 0x18003769),  # ldr w9, literal          - w9 переопределяется (x9 мёртв после врезки)
    (0x2bca24, 0x6b09011f),  # cmp w8, w9
    (0x2bca28, 0x54000080), (0x2bca2c, 0x18003729), (0x2bca30, 0x6b09011f), (0x2bca34, 0x54000041),
    (0x2bca38, 0x5280002a),  # mov w10, #1
    (0x2bca3c, 0x180036c8), (0x2bca40, 0x7100015f),  # cmp w10, #0   - читает w10
    (0x2bca60, 0xb94072c8),  # ldr w8, [x22, #0x70] - опрос FW_INIT_RESULT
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
    return ('%s %s' % (i[0].mnemonic, i[0].op_str)) if i else '??'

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
    if uw & 3:                       # packed unwind: FunctionLength (11 бит, в словах)
        ln = ((uw >> 2) & 0x7ff) * 4
    else:                            # xdata: заголовок, FunctionLength = биты 0..17 (в словах)
        _, xo = foff(b, uw); ln = (struct.unpack_from('<I', b, xo)[0] & 0x3ffff) * 4
    return beg, beg + ln

def disasm_range(b, s, e, title):
    name, o = foff(b, s)
    out = ['== %s  %s 0x%x-0x%x file 0x%x' % (title, name, s, e, o)]
    for a in range(s, e, 4):
        raw = b[o + a - s:o + a - s + 4]
        out.append('0x%x %s %s' % (a, raw.hex(), dec(struct.unpack('<I', raw)[0], a) if raw != bytes(4) else 'udf #0 (zero word)'))
    return out

ap = argparse.ArgumentParser()
ap.add_argument('--base', choices=sorted(BASES), default='p1n')
ap.add_argument('--out'); ap.add_argument('--disasm')
args = ap.parse_args()
here = os.path.dirname(os.path.abspath(__file__))
rel, IN_SHA1 = BASES[args.base]
src = os.path.join(here, '..', rel)
if args.out:
    dst = args.out
else:
    assert args.base == 'p1n', '--base %s требует явного --out (иначе затрётся основной p1o)' % args.base
    dst = os.path.join(here, 'qcdxkm8250-s4a-p1o.unsigned.sys')
dis = args.disasm or (os.path.join(here, 'disasm-before-after.txt') if (args.base == 'p1n' and not args.out)
                      else os.path.splitext(dst)[0] + '.disasm.txt')

g = open(src, 'rb').read()
assert hashlib.sha1(g).hexdigest() == IN_SHA1, 'input sha1 mismatch (base %s)' % args.base
c, ck = pe_checksum(g); st = struct.unpack_from('<I', g, ck)[0]
print('base %s sha1 %s stored checksum %s calc %s' % (args.base, IN_SHA1, hex(st), hex(c))); assert st == c
h = bytearray(g)

# гейт: секции и хвост PAGE (VirtualSize не меняем - уже 0xf7800)
secs = sections(g)
page = [s for s in secs if s[0] == 'PAGE'][0]
_, phdr, pvsz, pva, prsz, prp = page
assert pvsz == PAGE_VSZ and prsz == PAGE_VSZ, (hex(pvsz), hex(prsz))
assert pva == 0x25e000 and prp == 0x1ca000, (hex(pva), hex(prp))
txt = [s for s in secs if s[0] == '.text'][0]
assert (txt[3], txt[5]) == (0x2000, 0x600)
nxt = min(s[3] for s in secs if s[3] > pva)
assert pva + pvsz <= nxt, 'PAGE end overlaps next section'
for rva, w, t in CAVE_WORDS:
    assert pva <= rva and rva + 4 <= pva + pvsz, 'cave outside PAGE VirtualSize: %x' % rva
# нули в хвосте PAGE от конца блоков p1m (0x355770) до конца секции - cave и зазор
t0 = 0x355770
tail = g[prp + (t0 - pva): prp + pvsz]
assert tail == bytes(len(tail)), 'PAGE tail 0x%x..0x%x not zero' % (t0, pva + pvsz)
print('PAGE tail 0x%x..0x%x (%d bytes) is zero; cave 0x%x..0x%x' % (t0, pva + pvsz, len(tail), CAVE, CAVE + 16))
# cave не покрыт записью .pdata; врезка покрыта функцией 0x2bc680
pf = pdata_func(g, CAVE)
assert pf is None or not (pf[0] <= CAVE < pf[1]), 'cave covered by .pdata %s' % (pf,)
hf = pdata_func(g, HOOK)
assert hf and hf[0] == 0x2bc680 and hf[0] <= HOOK < hf[1], 'hook not inside 0x2bc680: %s' % (hf,)
print('.pdata: cave not covered (nearest below: %s); hook inside function 0x%x..0x%x' % (
    None if pf is None else '0x%x..0x%x' % pf, hf[0], hf[1]))

# гейт: .reloc не задевает правки и cave
touched = set(r for r, *_ in CODE) | set(r for r, *_ in CAVE_WORDS)
for t, a in reloc_hits(g):
    for r in touched:
        assert not (a - 7 <= r <= a + 7), 'reloc at %x near %x' % (a, r)
print('reloc: no entries near patched word or cave')

for rva, w in CONTEXT:
    name, off = foff(g, rva)
    cur = struct.unpack_from('<I', g, off)[0]
    assert name == 'PAGE' and cur == w, 'context mismatch at %x: %08x want %08x' % (rva, cur, w)
print('context: %d words OK' % len(CONTEXT))

before = disasm_range(g, 0x2bc9c4, 0x2bca44, 'BEFORE (%s) hook zone' % args.base)
cave_pre = disasm_range(g, 0x355720, 0x3557a0, 'BEFORE (%s) cave zone: p1m blocks 0x355720-0x35576f, rest zero (udf #0)' % args.base)
for rva, oldw, neww, ot, nt in CODE:
    name, off = foff(g, rva)
    assert name == 'PAGE', (hex(rva), name)
    cur = struct.unpack_from('<I', g, off)[0]
    assert cur == oldw and dec(cur, rva) == ot, 'unexpected original at %x: %08x %s' % (rva, cur, dec(cur, rva))
    assert dec(neww, rva) == nt, 'new encoding at %x decodes as %s' % (rva, dec(neww, rva))
    struct.pack_into('<I', h, off, neww)
    print('CODE RVA 0x%x file 0x%x: %08x %s -> %08x %s' % (rva, off, oldw, ot, neww, nt))
for rva, w, t in CAVE_WORDS:
    name, off = foff(g, rva)
    assert name == 'PAGE' and struct.unpack_from('<I', g, off)[0] == 0
    assert dec(w, rva) == t, 'cave %x: %08x decodes as %s, want %s' % (rva, w, dec(w, rva), t)
    struct.pack_into('<I', h, off, w)
    print('CAVE RVA 0x%x file 0x%x: 00000000 -> %08x %s' % (rva, off, w, t))
# самосогласованность: тот же регистр, что RMW бита NMI в 0x2b6808
assert CFG_OFF == 0xb4 and (0x1F82D - 0x1F800) * 4 == CFG_OFF
assert dec(struct.unpack_from('<I', g, foff(g, 0x2b68cc)[1])[0], 0x2b68cc) == 'ldr w9, [x8, #0xb4]'
assert dec(struct.unpack_from('<I', g, foff(g, 0x2b68e0)[1])[0], 0x2b68e0) == 'orr w11, w8, #0x200'
assert dec(struct.unpack_from('<I', g, foff(g, 0x2b68e4)[1])[0], 0x2b68e4) == 'str w11, [x10, #0xb4]'
assert CFG_VAL & 0x200 == 0   # бит NMI в 0x4052 сброшен
print('0x2b6808 NMI RMW @0x2b68cc/0x2b68e0/0x2b68e4 on [GMU+0x1e000+0xb4] |= 0x200 confirmed; 0x%x has bit9 clear' % CFG_VAL)

c2, ck = pe_checksum(bytes(h)); struct.pack_into('<I', h, ck, c2)
open(dst, 'wb').write(h)
sha = hashlib.sha1(h).hexdigest()
print('p1o sha1', sha, 'size', len(h), 'checksum', hex(st), '->', hex(c2), 'file', os.path.abspath(dst))

# итоговый побайтный diff
diff = [i for i in range(len(h)) if h[i] != g[i]]
words = sorted(set(i & ~3 for i in diff))
exp = {ck} | {foff(g, r)[1] for r, *_ in CODE} | {foff(g, r)[1] for r, *_ in CAVE_WORDS}
print('diff vs %s (dword file offsets):' % args.base, [hex(i) for i in words])
assert set(words) == exp, 'unexpected diff set'
print('byte diff: %d bytes in %d dwords: %s' % (len(diff), len(words), ' '.join('%x:%02x->%02x' % (i, g[i], h[i]) for i in diff)))
assert len(h) == len(g)
# перечитываем с диска
r = open(dst, 'rb').read(); assert hashlib.sha1(r).hexdigest() == sha
cc, _ = pe_checksum(r); assert struct.unpack_from('<I', r, ck)[0] == cc
print('re-read from disk OK; checksum valid')

after = disasm_range(r, 0x2bc9c4, 0x2bca44, 'AFTER (p1o on %s) hook zone' % args.base)
cave_dis = disasm_range(r, 0x355720, 0x3557a0, 'AFTER cave zone: cave 0x355780-0x35578f, gap 0x355770-0x35577f zero')
with open(dis, 'w', encoding='utf-8') as f:
    f.write('### base %s sha1 %s\n### out  %s sha1 %s\n' % (args.base, IN_SHA1, os.path.basename(dst), sha))
    f.write('\n'.join(before + [''] + after + [''] + cave_pre + [''] + cave_dis) + '\n')
print('disasm ->', dis)
