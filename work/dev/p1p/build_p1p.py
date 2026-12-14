import struct, hashlib, os, sys, re
sys.stdout.reconfigure(encoding='utf-8')
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
# build_p1p.py - p1p = p1n + минимальное выравнивание выделения 64 КиБ в DxgkDdiCreateAllocation.
#  Цикл выравнивания 0x263138..0x26316c (RVA = VA - 0x140000000): результат [alloc+0x28] = 0x1000<<w9, w25 = w9+12.
#  Старт w9 = 0 -> 4 (3 слова, 3 байта в файле + контрольная сумма PE):
#    0x263138 mov w9,#0            -> mov w9,#4              (вход при флаге бита 14 = 0 / после блока 0x263110)
#    0x26313c cmp x24,#1,lsl #12   -> cmp x24,#0x10,lsl #12  (граница 64 КиБ вместо 4 КиБ)
#    0x263144 mov w9,#0            -> mov w9,#4              (вход ветки 1 МиБ 0x263230; функционально избыточно: цикл с 0 даёт то же)
#  Подробно: PATCH.md. Запуск из корня:  python work/dev/p1p/build_p1p.py
IN_SHA1 = '64bc9507e8886f76a976a0392ce584d3917b4811'   # p1n unsigned (подписанный p1n c5f37785... имеет тот же код)

CODE = [  # (rva, old_word, new_word, old_text, new_text) в PAGE
    (0x263138, 0x52800009, 0x52800089, 'mov w9, #0', 'mov w9, #4'),
    (0x26313c, 0xf140071f, 0xf140431f, 'cmp x24, #1, lsl #12', 'cmp x24, #0x10, lsl #12'),
    (0x263144, 0x52800009, 0x52800089, 'mov w9, #0', 'mov w9, #4'),
]
CONTEXT = [  # слова, которые обязаны быть как в p1n (только PAGE)
    (0x2630b0, 0xb9401ab8),  # ldr w24,[x21,#0x18]   запрошенное UMD выравнивание
    (0x263100, 0xb9400a89),  # ldr w9,[x20,#8]
    (0x263104, 0x367001a9),  # tbz w9,#0xe,0x263138  вход A
    (0x263140, 0x540000e9),  # b.ls 0x26315c
    (0x263148, 0x5282000a),  # mov w10,#0x1000
    (0x26314c, 0x11000529),  # add w9,w9,#1
    (0x263150, 0x1ac92148),  # lsl w8,w10,w9
    (0x263154, 0xeb28431f),  # cmp x24,w8,uxtw
    (0x263158, 0x54ffffa8),  # b.hi 0x26314c
    (0x26315c, 0x52820008),  # mov w8,#0x1000
    (0x263160, 0xf900029a),  # str x26,[x20]
    (0x263164, 0x1ac92108),  # lsl w8,w8,w9
    (0x263168, 0xf9004e9b),  # str x27,[x20,#0x98]
    (0x26316c, 0xb9002a88),  # str w8,[x20,#0x28]    результат выравнивания
    (0x263170, 0x11003139),  # add w25,w9,#0xc       сдвиг -> [alloc+0x128], [sp+0x10]
    (0x263178, 0xb9012a99),  # str w25,[x20,#0x128]
    (0x263208, 0x32100128),  # orr w8,w9,#0x10000    ветка 1 МиБ
    (0x26320c, 0xf144031f),  # cmp x24,#0x100,lsl #12
    (0x263218, 0x9a983138),  # csel x24,x9,x24,lo
    (0x263224, 0x926c2d5b),  # and x27,x10,#0xfff00000
    (0x263230, 0x17ffffc5),  # b 0x263144            вход B
    (0x2633fc, 0xb9402a88),  # ldr w8,[x20,#0x28]
    (0x263410, 0xb81b42c8),  # stur w8,[x22,#-0x4c]  DXGK_ALLOCATIONINFO.Alignment
]
WIN_A = (0x2630a0, 0x263240)   # окна для disasm-before-after.txt
WIN_B = (0x263400, 0x263420)
LOOP_END = 0x263170            # после str w8,[x20,#0x28] (0x26316c)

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

def word(b, rva):
    name, off = foff(b, rva)
    return struct.unpack_from('<I', b, off)[0]

def emulate(b, entry, x24, maxsteps=400):
    """Выполняет РЕАЛЬНЫЕ слова из буфера b от entry до LOOP_END. Возвращает (w8=[alloc+0x28], w25) или None (зависание)."""
    r = {'x24': x24 & 0xffffffffffffffff, 'w8': 0, 'w9': 0, 'w10': 0}
    fl = None; pc = entry
    for _ in range(maxsteps):
        if pc == LOOP_END:
            return r['w8'], (r['w9'] + 12) & 0xffffffff
        w = word(b, pc)
        i = list(md.disasm(struct.pack('<I', w), pc))[0]
        m, o = i.mnemonic, [x.strip() for x in i.op_str.split(',')]
        nxt = pc + 4
        if m == 'mov':
            r[o[0]] = int(o[1].lstrip('#'), 0)
        elif m == 'add' and o[0] == o[1] and o[2].startswith('#'):
            r[o[0]] = (r[o[1]] + int(o[2].lstrip('#'), 0)) & 0xffffffff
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
        elif m == 'str':
            pass
        else:
            raise AssertionError('unexpected %x %s %s' % (pc, m, i.op_str))
        pc = nxt
    return None

def branch_targets_into(b, lo, hi):
    """Все прямые переходы PAGE/.text во [lo,hi]."""
    out = []
    for name, hdr, vsz, va, rsz, rp in sections(b):
        if name not in ('.text', 'PAGE', 'INIT'): continue
        n = min(vsz, rsz) // 4
        code = b[rp:rp + n * 4]
        for k, (w,) in enumerate(struct.iter_unpack('<I', code)):
            op = w >> 24
            # b/bl imm26 ; b.cond/cbz/cbnz imm19 ; tbz/tbnz imm14
            t = None
            if (w >> 26) in (0b000101, 0b100101):
                imm = w & 0x3ffffff; imm -= (1 << 26) if imm >> 25 else 0; t = va + 4 * k + 4 * imm
            elif op in (0x54, 0xb4, 0xb5, 0x34, 0x35):
                imm = (w >> 5) & 0x7ffff; imm -= (1 << 19) if imm >> 18 else 0; t = va + 4 * k + 4 * imm
            elif op in (0x36, 0x37, 0xb6, 0xb7):
                imm = (w >> 5) & 0x3fff; imm -= (1 << 14) if imm >> 13 else 0; t = va + 4 * k + 4 * imm
            if t is not None and lo <= t <= hi:
                out.append((va + 4 * k, t, dec(w, va + 4 * k)))
    return out

def listing(b, lo, hi, other=None):
    lines = []
    for rva in range(lo, hi, 4):
        name, off = foff(b, rva)
        w = struct.unpack_from('<I', b, off)[0]
        mark = '   <-- CHANGED' if other is not None and word(other, rva) != w else ''
        lines.append('0x%x %s %s%s' % (rva, struct.pack('<I', w).hex(), dec(w, rva), mark))
    return lines

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, '..', 'p1n', 'qcdxkm8250-s4a-p1n.unsigned.sys')
dst = os.path.join(here, 'qcdxkm8250-s4a-p1p.unsigned.sys')
dis_out = os.path.join(here, 'disasm-before-after.txt')
g = open(src, 'rb').read()
assert hashlib.sha1(g).hexdigest() == IN_SHA1, 'input sha1 mismatch'
c, ck = pe_checksum(g); st = struct.unpack_from('<I', g, ck)[0]
print('p1n stored checksum', hex(st), 'calc', hex(c)); assert st == c
h = bytearray(g)

touched = set(r for r, *_ in CODE)
for t, a in reloc_hits(g):
    for r in touched:
        assert not (a - 7 <= r <= a + 7), 'reloc at %x near %x' % (a, r)
print('reloc: no entries near patched words')

for rva, w in CONTEXT:
    name, off = foff(g, rva)
    cur = struct.unpack_from('<I', g, off)[0]
    assert name == 'PAGE' and cur == w, 'context mismatch at %x: %08x' % (rva, cur)
print('context: %d words OK' % len(CONTEXT))

# x24 между ldr w24 (0x2630b0) и входом в цикл (0x263138) не меняется
for rva in range(0x2630b4, 0x263138, 4):
    i = list(md.disasm(struct.pack('<I', word(g, rva)), rva))[0]
    first = i.op_str.split(',')[0].strip()
    assert not (first in ('x24', 'w24') and i.mnemonic not in ('cmp', 'tst', 'str')), 'x24 written at %x: %s' % (rva, dec(word(g, rva), rva))
print('x24: не изменяется между 0x2630b4 и 0x263138')

# переходы внутрь изменяемого диапазона 0x263138..0x26316c
xr = branch_targets_into(g, 0x263138, 0x26316c)
print('branches into 0x263138..0x26316c:'); [print('  0x%x -> 0x%x  %s' % x) for x in xr]
exp = {(0x263104, 0x263138), (0x263140, 0x26315c), (0x263158, 0x26314c), (0x263230, 0x263144)}
assert set((a, t) for a, t, _ in xr) == exp, 'unexpected branch targets'

for rva, oldw, neww, ot, nt in CODE:
    name, off = foff(g, rva)
    assert name == 'PAGE', (hex(rva), name)
    cur = struct.unpack_from('<I', g, off)[0]
    assert cur == oldw and dec(cur, rva) == ot, 'unexpected original at %x: %08x %s' % (rva, cur, dec(cur, rva))
    assert dec(neww, rva) == nt, 'new encoding at %x decodes as %s' % (rva, dec(neww, rva))
    struct.pack_into('<I', h, off, neww)
    print('CODE RVA 0x%x file 0x%x: %08x %s -> %08x %s' % (rva, off, oldw, ot, neww, nt))

c2, ck = pe_checksum(bytes(h)); struct.pack_into('<I', h, ck, c2)
open(dst, 'wb').write(h)
print('p1p sha1', hashlib.sha1(h).hexdigest(), 'size', len(h), 'checksum', hex(st), '->', hex(c2))
diff = [i for i in range(len(h)) if h[i] != g[i]]
print('diff vs p1n (byte file offsets):', [hex(i) for i in diff])
fo = {foff(g, r)[1] for r, *_ in CODE}
assert set(diff) <= {ck + k for k in range(4)} | {o + k for o in fo for k in range(4)}, 'unexpected diff'

# --- эмуляция РЕАЛЬНЫХ слов цикла (до и после) ---
hb = bytes(h)
tests = [0, 1, 0x800, 0xfff, 0x1000, 0x1001, 0x2000, 0x3000, 0x4000, 0x8000, 0xffff, 0x10000, 0x10001, 0x18000, 0x20000,
         0x20001, 0x40000, 0x80000, 0xfffff, 0x100000, 0x100001, 0x200000, 0x400000, 0x10000000, 0x40000000, 0x40000001, 0x80000000, 0x80000001]
rows = []
for entry_name, entry in (('A 0x263138', 0x263138), ('B 0x263144', 0x263144)):
    for t in tests:
        x = t
        if entry == 0x263144:                  # ветка 1 МиБ: csel x24,0x100000,x24,lo (0x263218) перед входом
            x = 0x100000 if t < 0x100000 else t
        old = emulate(g, entry, x); new = emulate(hb, entry, x)
        rows.append((entry_name, t, x, old, new))
        if old is None or new is None:
            assert old is None and new is None, 'hang differs w24=%#x' % t   # >2^31: зависание и в p1n (shift mod 32), не регрессия
        else:
            assert new[0] == max(old[0], 0x10000), 'w24=%#x old %s new %s' % (t, old, new)
            assert new[1] == new[0].bit_length() - 1, 'w25 != log2(align) at %#x' % t
            if entry == 0x263144 or x > 0x10000: assert new == old, 'must equal old for x24>64K/ветка 1 МиБ w24=%#x' % t
table = ['| вход | w24 (UMD) | x24 в цикле | p1n: Alignment / w25 | p1p: Alignment / w25 |', '|---|---|---|---|---|']
for en, t, x, o, n in rows:
    f = lambda v: 'зависание (как в p1n)' if v is None else '0x%x / %d' % v
    table.append('| %s | 0x%x | 0x%x | %s | %s |' % (en, t, x, f(o), f(n)))
open(os.path.join(here, 'emulation-table.md'), 'w', encoding='utf-8').write('\n'.join(table) + '\n')
print('emulation: %d cases OK (new == max(old, 0x10000); new == old for x24>0x10000 and for entry B)' % len(rows))
# плотная проверка всех степеней двойки ±1 и случайных значений
import random
random.seed(1); dense = set()
for k in range(0, 32):
    for d in (-1, 0, 1):
        v = (1 << k) + d
        if 0 <= v < (1 << 32): dense.add(v)
dense |= {random.randrange(0, 1 << 31) for _ in range(300)}
for t in sorted(dense):
    old = emulate(g, 0x263138, t); new = emulate(hb, 0x263138, t)
    if old is None or new is None: assert old is None and new is None; continue
    assert new[0] == max(old[0], 0x10000) and (t <= 0x10000 or new == old), hex(t)
print('dense check: %d значений OK' % len(dense))

# --- disasm-before-after.txt из готовых файлов ---
out = ['### base p1n sha1 %s' % IN_SHA1, '### out  qcdxkm8250-s4a-p1p.unsigned.sys sha1 %s' % hashlib.sha1(h).hexdigest(),
       '### RVA = VA - 0x140000000; секция PAGE file = RVA - 0x25e000 + 0x1ca000; строка: RVA байты(как в файле) инструкция', '']
for lo, hi in (WIN_A, WIN_B):
    out.append('== BEFORE (p1n) 0x%x-0x%x' % (lo, hi)); out += listing(g, lo, hi); out.append('')
    out.append('== AFTER (p1p) 0x%x-0x%x' % (lo, hi)); out += listing(hb, lo, hi, g); out.append('')
open(dis_out, 'w', encoding='utf-8').write('\n'.join(out))
print('disasm written', dis_out)
