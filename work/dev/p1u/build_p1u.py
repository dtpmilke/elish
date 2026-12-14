# build_p1u.py - p1u = p1r + SupportKernelModeCommandBuffer (бит 2 DXGK_PRESENTATIONCAPS) = 0 ВСЕГДА: GDI-ускорение в ядре выключено.
# Основание: work/tasks/audit-20261116/A-wddm.md п.1 (MS: бит допустим только при кэш-когерентном апертурном сегменте; у нас после p1j
#   NoCacheCoherentApertureMemory=1, а бит 2 объявлен). Не подписывать; устройство не трогать. Строится от p1r (не от p1s/p1t).
#   DxgkDdiQueryAdapterInfo 0x295c50, случай DXGKQAITYPE_DRIVERCAPS (1) @0x296428: PresentationCaps ([x19+0x34]) = (x & AND) | OR.
#   Код 0x2965b4..0x2965d8 НЕ меняется; меняются два 32-битных литерала в секции PAGE (не .text; file = RVA - 0x94000):
#       0x2978b8 (AND) 0xbcaffff6 -> 0xbcaffff2 ;  0x2978bc (OR) 0x082000f6 -> 0x082000f2   (в каждом снят только бит 2).
# Запуск из корня:  python work/dev/p1u/build_p1u.py   (capstone в user site, без -I)
import struct, hashlib, os, sys, re, random
sys.stdout.reconfigure(encoding='utf-8')
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

IN_SHA1 = 'a5d2903e7e0881ee756410f0229ac0b6e35bc871'   # p1r unsigned (подписанный p1r 4D24049F..., тот же код)
HDR_SHA1 = '9c673e480062385ac9f287a2563f9a1ccfde738f'  # retained d3dkmddi.h 10.0.28000.0; exact SHA + structural asserts
IB = 0x140000000
M32, M64 = 0xffffffff, (1 << 64) - 1
LIT_AND, LIT_OR = 0x2978b8, 0x2978bc
OLD = {LIT_AND: 0xbcaffff6, LIT_OR: 0x082000f6}
NEW = {LIT_AND: 0xbcaffff2, LIT_OR: 0x082000f2}
KMCB_BIT = 2                                           # SupportKernelModeCommandBuffer - сверяется с заголовком ниже
assert all(OLD[r] ^ NEW[r] == 1 << KMCB_BIT for r in OLD)
PAGE_DELTA = 0x94000                                   # PAGE: file = RVA - 0x94000
QAI_LO, QAI_HI = 0x295c50, 0x29782c                    # DxgkDdiQueryAdapterInfo (.pdata); дальше таблица переходов, nop, литералы
JT, JT_N, JT_BASE = 0x29782c, 0x1e, 0x296c3c           # 30 записей 0x29782c..0x2978a0; 0x2978a4 = nop
POOL_LO, POOL_HI = 0x2978a8, 0x2978d0                  # 10 литералов; 0x2978d0 - следующая функция (DxgkDdiPatch)
CASE1_LO, CASE1_HI = 0x296428, 0x2967d0                # случай 1 (DRIVERCAPS)
CASE1_SHA1 = '2daea53349b4a92b2230063bc515d0e75c4bf6a4'  # байты кода 0x296428..0x2967cc (p1r)
MEMSET, MEMSET_CALL, EMU_LO = 0x2080, 0x296464, 0x296468
ERR_A, ERR_B = 0x296790, 0x296750                      # ветки отказа ([A+0x3ba0]==0)
CODE_LO, CODE_END, AND_PC = 0x2965b4, 0x2965dc, 0x2965cc   # 10 слов 0x2965b4..0x2965d8; and w11,w10,w12 (w10 = x)
CAPS_OFF = 0x34
CAPS_STORES = [0x296578, 0x29658c, 0x2965ac, 0x2965d8]  # все записи [x19+0x34]
CODE = [(0x1800982c, 'ldr w12, #0x1402978b8'), (0xb9003a78, 'str w24, [x19, #0x38]'), (0x7100013f, 'cmp w9, #0'),
        (0x12027969, 'and w9, w11, #0xdfffffff'), (0x1a9f014a, 'csel w10, w10, wzr, eq'), (0x2a09014a, 'orr w10, w10, w9'),
        (0x0a0c014b, 'and w11, w10, w12'), (0x18009769, 'ldr w9, #0x1402978bc'), (0x2a090169, 'orr w9, w11, w9'),
        (0xb9003669, 'str w9, [x19, #0x34]')]
assert len(CODE) == (CODE_END - CODE_LO) // 4 == 10
POOL = [0x20050011, 0x000ef100, 0x000fd200, 0xc000000d, 0xbcaffff6, 0x082000f6, 0xc0000002, 0xc01d0001, 0xc0000023, 0x00000000]
POOL_REFS = [(0x295f70, 0x2978a8), (0x295fa0, 0x2978ac), (0x295fc8, 0x2978b0), (0x296390, 0x2978b4), (0x2965b4, 0x2978b8),
             (0x2965d0, 0x2978bc), (0x29676c, 0x2978b4), (0x2967ac, 0x2978b4), (0x296b68, 0x2978c0), (0x296fa4, 0x2978c4),
             (0x297038, 0x2978c8), (0x297808, 0x2978b4)]
DISPATCH = {0x295c6c: 0xaa0103f6, 0x295c70: 0xb94002c1, 0x295c7c: 0x7100743f, 0x295c80: 0x5400db68, 0x295c84: 0x1000dd49,
            0x295c88: 0xb8a15928, 0x295c8c: 0x10007d89, 0x295c90: 0x8b080928, 0x295c94: 0xd61f0100}
CONTEXT = {0x296428: 0xb94022c8, 0x29642c: 0xf9400ed3, 0x296430: 0x71091d1f, 0x296434: 0x54000128, 0x296458: 0xaa0803e2,
           0x29645c: 0x52800001, 0x296460: 0xaa1303e0, 0x296464: 0x97f5af07, 0x29655c: 0xb9403669, 0x296568: 0x1284200a,
           0x296574: 0x3216092c, 0x296594: 0x12a211cb, 0x2965a8: 0x52a4000a, 0x2965b0: 0xb86c6aa9, 0x2965dc: 0xb9403e6a,
           0x29780c: 0x2a1403e0, 0x297828: 0xd65f03c0, 0x2978a4: 0xd503201f, 0x2978d0: 0xa9bd7bfd}
MEMSET_HEAD = [0xaa0003ea, 0x4e010c20, 0x4ea01c01, 0x4ea01c02, 0x4ea01c03, 0xf100805f]   # mov x10,x0; dup v0.16b,w1; ...; cmp x2,#0x20

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM); md.detail = True
_dc = {}
def insn(w, rva):
    k = (w, rva)
    if k not in _dc:
        i = list(md.disasm(struct.pack('<I', w), IB + rva)); _dc[k] = i[0] if i else None
    return _dc[k]
def dec(w, rva):
    i = insn(w, rva)
    return ('%s %s' % (i.mnemonic, i.op_str)).strip() if i else '??'

# ---------------- PE ----------------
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
        out.append((name, s, vsz, va, rsz, rp, struct.unpack_from('<I', b, s + 36)[0]))
    return out
def foff(b, rva):
    for name, hdr, vsz, va, rsz, rp, ch in sections(b):
        if va <= rva < va + min(vsz, rsz): return name, rp + rva - va
    raise ValueError(hex(rva))
def word(b, rva): return struct.unpack_from('<I', b, foff(b, rva)[1])[0]
def reloc_hits(b):
    r = [s for s in sections(b) if s[0] == '.reloc'][0]; end = r[5] + r[2]; p = r[5]; hits = []
    while p < end:
        va, sz = struct.unpack_from('<II', b, p)
        if sz == 0: break
        for k in range((sz - 8) // 2):
            e = struct.unpack_from('<H', b, p + 8 + 2 * k)[0]
            if e >> 12: hits.append((e >> 12, va + (e & 0xfff)))
        p += sz
    return hits
def pdata_entries(b):
    _, _, vsz, va, rsz, rp, _ = [s for s in sections(b) if s[0] == '.pdata'][0]
    return [struct.unpack_from('<II', b, rp + 8 * i) for i in range(vsz // 8)]
def pdata_func(b, rva):
    best = None
    for beg, uw in pdata_entries(b):
        if beg <= rva and (best is None or beg > best[0]): best = (beg, uw)
    beg, uw = best
    if uw & 3: ln = ((uw >> 2) & 0x7ff) * 4
    else:
        _, xo = foff(b, uw); ln = (struct.unpack_from('<I', b, xo)[0] & 0x3ffff) * 4
    return beg, beg + ln
def code_words(b):
    """все слова исполняемых секций (IMAGE_SCN_CNT_CODE): DxKmdAto, .text, PAGE, INIT"""
    ws = {}
    for name, hdr, vsz, va, rsz, rp, ch in sections(b):
        if not ch & 0x20: continue
        ln = (min(vsz, rsz) // 4) * 4
        for k, (w,) in enumerate(struct.iter_unpack('<I', b[rp:rp + ln])): ws[va + 4 * k] = w
    return ws
def patched(img, words):
    b = bytearray(img)
    for r, w in words.items(): struct.pack_into('<I', b, foff(img, r)[1], w)
    return bytes(b)
def with_checksum(img):
    b = bytearray(img); c, ck = pe_checksum(bytes(b)); struct.pack_into('<I', b, ck, c); return bytes(b)

# ---------------- заголовок WDK: номер бита и смещение поля ----------------
def pp_lines(text):
    """строки без комментариев; из #if/#else берётся ветка #if (DXGKDDI_INTERFACE_VERSION = последняя)"""
    out = []; st = []
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith('#if'): st.append(True); continue
        if s.startswith('#else'): st[-1] = False; continue
        if s.startswith('#endif'): st.pop(); continue
        if all(st): out.append(ln.split('//')[0])
    assert not st
    return out
def struct_body(hdr, name):
    m = re.search(r'typedef struct _%s\s*\{(.*?)\}\s*%s;' % (name, name), hdr, re.S)
    assert m, 'struct %s not found in header' % name
    return m.group(1)
def bitfields(hdr, name):
    """union { struct { UINT a:n; ... }; UINT Value; } -> [(имя, младший бит, ширина)], сумма ширин = 32"""
    body = struct_body(hdr, name); fields = []; pos = 0
    for ln in pp_lines(body):
        mm = re.match(r'\s*UINT\s+(\w+)\s*:\s*(\d+)\s*;\s*$', ln)
        if mm: fields.append((mm.group(1), pos, int(mm.group(2)))); pos += int(mm.group(2))
    assert pos == 32 and re.search(r'UINT\s+Value\s*;', body), (name, pos)
    return fields
def drivercaps_offset(hdr, field):
    size = {'PHYSICAL_ADDRESS': 8, 'UINT': 4, 'SIZE_T': 8}
    for t in ('DXGK_POINTERFLAGS', 'DXGK_GAMMARAMPCAPS', 'DXGK_COLORTRANSFORMCAPS', 'DXGK_PRESENTATIONCAPS'):
        bitfields(hdr, t); size[t] = 4                                  # union из UINT-битовых полей и UINT Value = 4 байта
    off = 0; un = None; lay = []
    for ln in pp_lines(struct_body(hdr, 'DXGK_DRIVERCAPS')):
        s = ln.strip()
        if s == 'union': un = []; continue
        if s == '};' and un is not None:
            sz = max(un); off = (off + sz - 1) & ~(sz - 1); lay.append(('<union>', off, sz)); off += sz; un = None; continue
        mm = re.match(r'(\w+)\s+(\w+)\s*;$', s)
        if not mm: continue
        t, n = mm.groups(); sz = size[t]                                # неизвестный тип ДО искомого поля -> KeyError
        if un is not None: assert n != field; un.append(sz); continue
        off = (off + sz - 1) & ~(sz - 1)
        if n == field: return off, lay
        lay.append((n, off, sz)); off += sz
    raise AssertionError('field %s not found' % field)
def names_of(fields, v): return [n for n, lo, wd in fields if (v >> lo) & ((1 << wd) - 1)]
def check_header(hdr):
    f = bitfields(hdr, 'DXGK_PRESENTATIONCAPS'); pos = {n: (lo, wd) for n, lo, wd in f}
    assert pos['SupportKernelModeCommandBuffer'] == (KMCB_BIT, 1), ('SupportKernelModeCommandBuffer', pos['SupportKernelModeCommandBuffer'])
    assert pos['DriverSupportsCddDwmInterop'] == (8, 1) and pos['AlignmentShift'] == (10, 4) and pos['MaxTextureWidthShift'] == (14, 3)
    assert pos['MaxTextureHeightShift'] == (17, 3) and pos['NoCacheCoherentApertureMemory'] == (29, 1), pos
    off, lay = drivercaps_offset(hdr, 'PresentationCaps')
    assert off == CAPS_OFF, ('PresentationCaps offset', hex(off))
    return f, lay

# ---------------- статический анализ ссылок ----------------
def pcrel_target(r, w):
    if (w >> 26) in (0b000101, 0b100101):
        imm = w & 0x3ffffff; imm -= (1 << 26) if imm >> 25 else 0; return r + 4 * imm, 'b/bl'
    op = w >> 24
    if op in (0x54, 0xb4, 0xb5, 0x34, 0x35):
        imm = (w >> 5) & 0x7ffff; imm -= (1 << 19) if imm >> 18 else 0; return r + 4 * imm, 'bcond/cbz'
    if op in (0x36, 0x37, 0xb6, 0xb7):
        imm = (w >> 5) & 0x3fff; imm -= (1 << 14) if imm >> 13 else 0; return r + 4 * imm, 'tbz'
    if (w & 0x9f000000) == 0x10000000:
        imm = (((w >> 5) & 0x7ffff) << 2) | ((w >> 29) & 3); imm -= (1 << 21) if imm >> 20 else 0
        return r + imm, 'adr'
    return None
def lit_loads(ws):
    """все literal-загрузки: (место, цель, размер чтения, вид)"""
    out = []
    for r, w in ws.items():
        if (w & 0x3b000000) == 0x18000000:
            imm = (w >> 5) & 0x7ffff; imm -= (1 << 19) if imm >> 18 else 0
            opc, v = w >> 30, (w >> 26) & 1
            if v: size, kind = {0: 4, 1: 8, 2: 16}.get(opc, 16), 'ldr-literal simd'
            else: size, kind = (4, 8, 4, 1)[opc], ('ldr-literal w', 'ldr-literal x', 'ldrsw-literal', 'prfm-literal')[opc]
            out.append((r, r + 4 * imm, size, kind))
    return out
def norm(n): return 'x' + n[1:] if n and n[0] in 'wx' and n[1:].isdigit() else n
def adrp_uses(ws, keep, maxn=16):
    """adrp + прямолинейное распространение константы (обрыв на перезаписи регистра / b / br / ret): add/sub imm, mov, ld/st.
       keep(адрес, размер) -> оставить запись. Возврат: (adrp, место, вид, адрес, размер)."""
    out = []
    for r, w in ws.items():
        if (w & 0x9f000000) != 0x90000000: continue
        imm = (((w >> 5) & 0x7ffff) << 2) | ((w >> 29) & 3); imm -= (1 << 21) if imm >> 20 else 0
        st = {w & 31: (r & ~0xfff) + (imm << 12)}
        for j in range(1, maxn + 1):
            a = r + 4 * j; w2 = ws.get(a)
            if w2 is None or not st: break
            rn = (w2 >> 5) & 31; rd = w2 & 31; new = None; rec = None
            size = w2 >> 30; v = (w2 >> 26) & 1; opc = (w2 >> 22) & 3; sc = 4 if (v and size == 0 and opc >= 2) else size
            if (w2 & 0xff800000) in (0x91000000, 0xd1000000) and rn in st:              # add/sub xD, xN, #imm[, lsl #12]
                d = ((w2 >> 10) & 0xfff) << (12 if (w2 >> 22) & 1 else 0)
                new = st[rn] + d if (w2 >> 30) & 1 == 0 else st[rn] - d; rec = ('adrp+add', new, 0)
            elif (w2 & 0xffe0ffe0) == 0xaa0003e0 and ((w2 >> 16) & 31) in st: new = st[(w2 >> 16) & 31]     # mov xD, xM
            elif (w2 & 0x3b000000) == 0x39000000 and rn in st:                             # ld/st, беззнаковое смещение
                rec = ('adrp+ldst', st[rn] + (((w2 >> 10) & 0xfff) << sc), 1 << sc)
            elif (w2 & 0x3b200c00) == 0x38200800 and rn in st: rec = ('adrp+ldst-indexed', st[rn], 0)       # [xN, xM]
            elif (w2 & 0x3b200000) == 0x38000000 and rn in st:                             # ldur/stur, пред/пост-индекс
                i9 = (w2 >> 12) & 0x1ff; i9 -= 0x200 if i9 >> 8 else 0
                rec = ('adrp+ldst9', st[rn] + (0 if (w2 >> 10) & 3 == 1 else i9), 1 << sc)
            elif (w2 & 0x3a000000) == 0x28000000 and rn in st:                             # ldp/stp
                s2 = 2 + (w2 >> 30) if v else 2 + (w2 >> 31)
                i7 = (w2 >> 15) & 0x7f; i7 -= 0x80 if i7 >> 6 else 0
                rec = ('adrp+ldp/stp', st[rn] + (0 if (w2 >> 23) & 3 == 1 else (i7 << s2)), 2 << s2)
            if rec and keep(rec[1], rec[2]): out.append((r, a) + rec)
            i = insn(w2, a)
            if i is None: break
            try: wr = i.regs_access()[1]
            except Exception: break
            for q in wr:
                n = norm(i.reg_name(q))
                if n and n[0] == 'x' and n[1:].isdigit(): st.pop(int(n[1:]), None)
            if i.mnemonic in ('bl', 'blr'):
                for k in [k for k in st if k <= 18 or k == 30]: st.pop(k)
            if new is not None: st[rd] = new
            if i.mnemonic in ('b', 'br', 'ret'): break
    return sorted(out)
def abs_ptr_into(b, lo, hi):
    out = []
    for name, hdr, vsz, va, rsz, rp, ch in sections(b):
        for o in range(rp, rp + min(vsz, rsz) - 7, 4):
            v = struct.unpack_from('<Q', b, o)[0]
            if (v >> 32) == 1 and lo <= v - IB < hi: out.append((name, va + o - rp, v))
    return out
def find_all(b, pat):
    out = []; p = b.find(pat)
    while p >= 0: out.append(p); p = b.find(pat, p + 1)
    return out

def check_refs(img, tag):
    """кто читает литералы 0x2978b8/0x2978bc и таблицу/пул вокруг них; кто входит в код, формирующий PresentationCaps"""
    ws = code_words(img); lo, hi = LIT_AND, LIT_OR + 4
    ll = lit_loads(ws)
    hit = sorted(x for x in ll if x[1] < hi and x[1] + x[2] > lo)
    assert hit == [(0x2965b4, LIT_AND, 4, 'ldr-literal w'), (0x2965d0, LIT_OR, 4, 'ldr-literal w')], ('literal loads', [(hex(a), hex(t), s, k) for a, t, s, k in hit])
    pool = sorted(x for x in ll if x[1] < POOL_HI and x[1] + x[2] > POOL_LO)
    assert [(a, t) for a, t, s, k in pool] == POOL_REFS and all(s == 4 and k == 'ldr-literal w' for a, t, s, k in pool), ('pool loads', pool)
    adr = sorted((r, pcrel_target(r, w)[0]) for r, w in ws.items() if (w & 0x9f000000) == 0x10000000 and JT <= pcrel_target(r, w)[0] < POOL_HI)
    assert adr == [(0x295c84, JT)], ('adr into table/pool', [(hex(a), hex(t)) for a, t in adr])
    au = adrp_uses(ws, lambda a, s: (JT - 0x40 <= a < POOL_HI) or (a & ~0xfff) == 0x297000)
    near = [x for x in au if JT - 0x40 <= x[3] < POOL_HI]
    assert not near, ('adrp-derived address in table/pool', [(hex(a), hex(b), k, hex(t)) for a, b, k, t, s in near])
    pg = sorted((x[1], x[3]) for x in au)
    assert pg == [(0x139c4, 0x2978d0), (0x139fc, 0x297b20), (0x13a04, 0x297d30), (0x13a10, 0x297dd0)] and all(x[2] == 'adrp+add' for x in au), ('adrp page 0x297000', au)
    assert not abs_ptr_into(img, JT, POOL_HI), 'abs64 pointer into table/pool'
    assert not abs_ptr_into(img, QAI_LO + 4, QAI_HI), 'abs64 pointer into QAI interior'
    rl = [a for t, a in reloc_hits(img) if JT <= a < POOL_HI or CASE1_LO <= a < CASE1_HI]
    assert not rl, ('reloc in table/pool/case1', rl)
    # таблица переходов: индекс <= 0x1d (cmp w1,#0x1d; b.hi), последнее чтение 0x2978a0 < 0x2978b8
    for r, w in DISPATCH.items(): assert word(img, r) == w, 'dispatch word changed at %x' % r
    assert dec(word(img, 0x295c7c), 0x295c7c) == 'cmp w1, #0x1d' and dec(word(img, 0x295c80), 0x295c80).startswith('b.hi') and JT + 4 * (JT_N - 1) == 0x2978a0
    assert dec(word(img, 0x295c88), 0x295c88) == 'ldrsw x8, [x9, w1, uxtw #2]' and pcrel_target(0x295c8c, word(img, 0x295c8c)) == (JT_BASE, 'adr')
    jt = [JT_BASE + 4 * struct.unpack_from('<i', img, foff(img, JT + 4 * k)[1])[0] for k in range(JT_N)]
    assert all(QAI_LO <= t < QAI_HI and t % 4 == 0 for t in jt) and jt[1] == CASE1_LO and jt[0] == 0x295c98
    assert [k for k, t in enumerate(jt) if CASE1_LO <= t < CASE1_HI] == [1], 'another jump-table entry into case 1'
    # вход в QueryAdapterInfo: единственная ссылка - adrp+add в DriverEntry (таблица DRIVER_INITIALIZATION_DATA); bl/b нет
    br = [(r, pcrel_target(r, w)) for r, w in ws.items() if pcrel_target(r, w) and pcrel_target(r, w)[1] != 'adr']
    assert not [r for r, t in br if t[0] == QAI_LO], 'direct branch to QAI entry'
    assert not [(r, t) for r, t in br if QAI_LO < t[0] < QAI_HI and not QAI_LO <= r < QAI_HI], 'branch from outside into QAI interior'
    assert not [(r, t) for r, t in br if CASE1_LO < t[0] < CODE_END and not CASE1_LO <= r < CODE_END], 'branch into 0x29642c..0x2965d8 from outside'
    ent = adrp_uses(ws, lambda a, s: a == QAI_LO)
    assert [(x[1], x[2]) for x in ent] == [(0x13974, 'adrp+add')], ('refs to QAI entry', ent)
    assert not abs_ptr_into(img, QAI_LO, QAI_LO + 1)
    # случай 1: bl только memset (0x296464) и журнал 0x10920 на ветках отказа; записи в память только [x19+...]; +0x34 пишут 4 места
    bls = [(r, pcrel_target(r, word(img, r))[0]) for r in range(CASE1_LO, CASE1_HI, 4) if (word(img, r) >> 26) == 0b100101]
    assert bls == [(0x296450, 0x10920), (MEMSET_CALL, MEMSET), (0x296768, 0x10920), (0x296788, 0x10920), (0x2967a8, 0x10920), (0x2967c8, 0x10920)], bls
    assert not [r for r in range(CASE1_LO, CASE1_HI, 4) if (word(img, r) & 0xfffffc1f) in (0xd63f0000, 0xd61f0000)], 'blr/br in case 1'
    st34 = []; nst = 0
    for r in range(CASE1_LO, CASE1_HI, 4):
        i = insn(word(img, r), r); assert i is not None, hex(r)
        assert 'x19' not in {norm(i.reg_name(q)) for q in i.regs_access()[1]} or r == 0x29642c, 'x19 rewritten at %x' % r
        if not i.mnemonic.startswith('st'): continue
        mm = re.match(r'(str|strb|strh|stp) (\w+), (?:(\w+), )?\[x19(?:, #(0x[0-9a-f]+|\d+))?\]$', i.mnemonic + ' ' + i.op_str)
        assert mm, 'store not via [x19+imm] at %x: %s %s' % (r, i.mnemonic, i.op_str)
        one = {'strb': 1, 'strh': 2}.get(mm.group(1), 8 if mm.group(2)[0] == 'x' else 4)
        sz = one * (2 if mm.group(1) == 'stp' else 1); off = int(mm.group(4), 0) if mm.group(4) else 0; nst += 1
        if off < CAPS_OFF + 4 and off + sz > CAPS_OFF: st34.append(r)
    assert st34 == CAPS_STORES, ('stores to +0x34', [hex(x) for x in st34])
    fn34 = [r for r in range(QAI_LO, QAI_HI, 4) if (word(img, r) & 0xffc00000) == 0xb9000000 and ((word(img, r) >> 10) & 0xfff) == CAPS_OFF // 4]
    assert fn34 == CAPS_STORES, [hex(x) for x in fn34]
    for k, w in enumerate(MEMSET_HEAD): assert word(img, MEMSET + 4 * k) == w, 'memset head changed'
    return ('%s: literal-загрузки на 0x2978b8/0x2978bc - ровно по одной (0x2965b4, 0x2965d0, 32-битные); все %d загрузок пула 0x%x..0x%x - ldr w (4 байта); '
            'adr в таблицу/пул - только 0x295c84 (таблица, индекс <= 0x1d, чтение до 0x2978a0); adrp на страницу 0x297000 - 4 шт. из DriverEntry -> '
            '0x2978d0/0x297b20/0x297d30/0x297dd0 (функции); abs64-указателей и релокаций в таблицу/пул нет; вход 0x295c50 - одна ссылка (adrp+add 0x13974), '
            'bl/b нет; в случай 1 ведёт только запись 1 таблицы (0x296428); извне в 0x29642c..0x2965d8 не прыгает никто; в случае 1 bl = memset 0x296464 + 5x журнал 0x10920; '
            '%d записей в память, все [x19+imm]; +0x34 пишут только %s' % (tag, len(pool), POOL_LO, POOL_HI - 4, nst, ' '.join('0x%x' % x for x in st34)))

# ---------------- таблица DDI в DriverEntry (справка для приёмки: кто строит ядерные DMA-буферы) ----------------
def ddi_table(img, dm_hdr):
    m = re.search(r'typedef struct _DRIVER_INITIALIZATION_DATA\s*\{(.*?)\}\s*DRIVER_INITIALIZATION_DATA', dm_hdr, re.S); assert m
    names = []
    for ln in pp_lines(m.group(1)):
        mm = re.match(r'\s*[A-Za-z_][\w\s\*]*?\s*\*?\s*(\w+);\s*$', ln)
        if mm: names.append(mm.group(1))
    off = {n: 8 * i for i, n in enumerate(names)}; assert names[0] == 'Version' and off['DxgkDdiQueryAdapterInfo'] == 0x88
    lo, hi = pdata_func(img, 0x13974); assert (lo, hi) == (0x132e8, 0x13ef8)
    reg = {}; stores = {}
    for r in range(lo, hi, 4):
        w = word(img, r)
        if (w & 0x9f000000) == 0x90000000:
            imm = (((w >> 5) & 0x7ffff) << 2) | ((w >> 29) & 3); imm -= (1 << 21) if imm >> 20 else 0
            reg[w & 31] = ('page', (r & ~0xfff) + (imm << 12))
        elif (w & 0xffc00000) == 0x91000000:
            rn = (w >> 5) & 31
            if rn in reg and reg[rn][0] == 'page': reg[w & 31] = ('addr', reg[rn][1] + ((w >> 10) & 0xfff))
            else: reg.pop(w & 31, None)
        elif (w & 0xffc003e0) == 0xa90003e0:                                   # stp xA, xB, [sp, #imm]
            i7 = (w >> 15) & 0x7f; i7 -= 0x80 if i7 >> 6 else 0
            stores[i7 * 8] = reg.get(w & 31); stores[i7 * 8 + 8] = reg.get((w >> 10) & 31)
        elif (w & 0xffc003e0) == 0xf90003e0: stores[((w >> 10) & 0xfff) * 8] = reg.get(w & 31)   # str xA, [sp, #imm]
    base = 0xd8 - off['DxgkDdiQueryAdapterInfo']                                # 0x13980: stp x8(QAI), x9, [sp, #0xd8]
    def at(n):
        s = stores.get(base + off[n]); return s[1] if s and s[0] == 'addr' else None
    t = {n: at(n) for n in ('DxgkDdiQueryAdapterInfo', 'DxgkDdiCreateAllocation', 'DxgkDdiGetStandardAllocationDriverData', 'DxgkDdiBuildPagingBuffer',
                            'DxgkDdiRender', 'DxgkDdiPresent', 'DxgkDdiRenderKm', 'DxgkDdiRenderGdi', 'DxgkDdiSubmitCommandVirtual', 'DxgkDdiCreateContext')}
    # якоря, известные независимо (A-wddm.md): CreateAllocation 0x262ee0, GetStandardAllocationDriverData 0x263cd0, BuildPagingBuffer 0x27b610
    assert t['DxgkDdiQueryAdapterInfo'] == QAI_LO and t['DxgkDdiCreateAllocation'] == 0x262ee0 and t['DxgkDdiGetStandardAllocationDriverData'] == 0x263cd0
    assert t['DxgkDdiBuildPagingBuffer'] == 0x27b610, t
    assert (t['DxgkDdiRenderKm'], t['DxgkDdiRenderGdi'], t['DxgkDdiPresent'], t['DxgkDdiRender']) == (0x276380, 0x276840, 0x298ff0, 0x298650), t
    return t, off

# ---------------- эмулятор по словам образа ----------------
def split_ops(s):
    out = []; cur = ''; depth = 0
    for ch in s:
        if ch == '[': depth += 1
        if ch == ']': depth -= 1
        if ch == ',' and depth == 0: out.append(cur.strip()); cur = ''
        else: cur += ch
    out.append(cur.strip()); return out
def immv(t): return int(t.strip().lstrip('#'), 0)
class Mem:
    """только объявленные области; чтение/запись вне них - ошибка"""
    def __init__(self): self.r = []
    def add(self, lo, data): self.r.append((lo, bytearray(data)))
    def _f(self, a, n):
        for lo, buf in self.r:
            if lo <= a and a + n <= lo + len(buf): return lo, buf
        raise AssertionError('memory access outside declared regions: 0x%x+%d' % (a, n))
    def rd(self, a, n): lo, buf = self._f(a, n); return int.from_bytes(buf[a - lo:a - lo + n], 'little')
    def wr(self, a, n, v): lo, buf = self._f(a, n); buf[a - lo:a - lo + n] = (v & ((1 << 8 * n) - 1)).to_bytes(n, 'little')
    def region(self, lo): return bytes([b for l, b in self.r if l == lo][0])
class Emu:
    def __init__(self, img, mem, lo, hi):
        self.img, self.mem, self.lo, self.hi = img, mem, lo, hi
        self.x = [0] * 31; self.f = None; self.n = 0; self.wr = []; self.hook = {}
    def reg(self, r):
        if r in ('xzr', 'wzr'): return 0
        assert re.match(r'[wx]\d+$', r), r
        v = self.x[int(r[1:])]; return v & M32 if r[0] == 'w' else v
    def setreg(self, r, v):
        if r in ('xzr', 'wzr'): return
        assert re.match(r'[wx]\d+$', r), r
        self.x[int(r[1:])] = v & (M32 if r[0] == 'w' else M64)
    def op2(self, o, k):
        if o[k].startswith('#'): assert len(o) == k + 1, o; return immv(o[k])
        v = self.reg(o[k])
        if len(o) > k + 1:
            mm = re.match(r'(lsl|lsr) #(0x[0-9a-f]+|\d+)$', o[k + 1]); assert mm and len(o) == k + 2, o
            sh = int(mm.group(2), 0); bits = 32 if o[k][0] == 'w' else 64
            v = (v << sh) & ((1 << bits) - 1) if mm.group(1) == 'lsl' else v >> sh
        return v
    def ea(self, t):
        mm = re.match(r'\[(x\d+)(?:, (#-?(?:0x[0-9a-f]+|\d+)|x\d+))?\]$', t); assert mm, 'addressing form: ' + t
        base = self.reg(mm.group(1)); off = mm.group(2)
        return base if off is None else (base + (immv(off) if off[0] == '#' else self.reg(off))) & M64
    def cond(self, c):
        assert self.f is not None, 'flags read before cmp'
        n, z, cy, v = self.f
        return {'eq': z, 'ne': not z, 'hs': cy, 'lo': not cy, 'hi': cy and not z, 'ls': (not cy) or z, 'mi': n, 'pl': not n,
                'ge': n == v, 'lt': n != v, 'gt': (not z) and n == v, 'le': z or n != v}[c]
    def run(self, pc, stops):
        while True:
            if pc in stops: return pc
            assert self.lo <= pc < self.hi, 'pc left the range: 0x%x' % pc
            self.n += 1; assert self.n < 5000, 'too many steps'
            if pc in self.hook: self.hook[pc](self)
            i = insn(word(self.img, pc), pc); assert i is not None, hex(pc)
            m = i.mnemonic; o = split_ops(i.op_str); nxt = pc + 4
            if m == 'nop': pass
            elif m == 'mov': self.setreg(o[0], immv(o[1]) if o[1].startswith('#') else self.reg(o[1]))
            elif m == 'ldr' and o[1].startswith('#'):
                assert o[0][0] == 'w' and len(o) == 2; self.setreg(o[0], word(self.img, immv(o[1]) - IB))
            elif m in ('ldr', 'str', 'strb'):
                assert len(o) == 2, i.op_str
                n = 1 if m == 'strb' else (4 if o[0][0] == 'w' else 8); a = self.ea(o[1])
                if m == 'ldr': self.setreg(o[0], self.mem.rd(a, n))
                else: self.mem.wr(a, n, self.reg(o[0])); self.wr.append((pc, a, n))
            elif m in ('ldp', 'stp'):
                assert len(o) == 3, i.op_str
                n = 4 if o[0][0] == 'w' else 8; a = self.ea(o[2])
                for k in (0, 1):
                    if m == 'ldp': self.setreg(o[k], self.mem.rd(a + k * n, n))
                    else: self.mem.wr(a + k * n, n, self.reg(o[k])); self.wr.append((pc, a + k * n, n))
            elif m in ('add', 'sub'):
                assert len(o) == 3, i.op_str
                a, b = self.reg(o[1]), self.op2(o, 2); self.setreg(o[0], a + b if m == 'add' else a - b)
            elif m in ('and', 'orr', 'eor'):
                a, b = self.reg(o[1]), self.op2(o, 2)
                self.setreg(o[0], a & b if m == 'and' else (a | b if m == 'orr' else a ^ b))
            elif m == 'lsr':
                assert o[2].startswith('#'); self.setreg(o[0], self.reg(o[1]) >> immv(o[2]))
            elif m == 'bfxil':
                lsb, wd = immv(o[2]), immv(o[3]); msk = (1 << wd) - 1
                self.setreg(o[0], (self.reg(o[0]) & ~msk) | ((self.reg(o[1]) >> lsb) & msk))
            elif m == 'cmp':
                bits = 32 if o[0][0] == 'w' else 64; mk = (1 << bits) - 1
                a, b = self.reg(o[0]), self.op2(o, 1) & mk; r = (a - b) & mk
                sa, sb, sr = a >> (bits - 1), b >> (bits - 1), r >> (bits - 1)
                self.f = (bool(sr), r == 0, a >= b, sa != sb and sr != sa)
            elif m == 'csel': self.setreg(o[0], self.reg(o[1]) if self.cond(o[3]) else self.reg(o[2]))
            elif m in ('cbz', 'cbnz'):
                if (self.reg(o[0]) == 0) == (m == 'cbz'): nxt = immv(o[1]) - IB
            elif m in ('tbz', 'tbnz'):
                if (((self.reg(o[0]) >> immv(o[1])) & 1) == 0) == (m == 'tbz'): nxt = immv(o[2]) - IB
            elif m == 'b': nxt = immv(o[0]) - IB
            elif m.startswith('b.'):
                if self.cond(m[2:]): nxt = immv(o[0]) - IB
            else: raise AssertionError('unsupported instruction at 0x%x: %s %s' % (pc, m, i.op_str))
            pc = nxt

BUF, ADP, POBJ, PTAB, QOBJ = 0xffffb00000100000, 0xffffb00000200000, 0xffffb00000300000, 0xffffb00000400000, 0xffffb00000500000
BIT29 = 0x20000000
def u32(b, o): return struct.unpack_from('<I', b, o)[0]
def run_caps(img, s, buf, poison):
    """реальные слова 0x296468..0x2965d8 (сразу после memset до записи PresentationCaps); buf - содержимое выходного буфера на входе"""
    m = Mem(); m.add(BUF, buf); m.add(ADP, bytes(0x4800)); m.add(POBJ, bytes(0x1000)); m.add(PTAB, bytes(0x1f4 + 0x318 * 4)); m.add(QOBJ, bytes(0x40))
    m.wr(ADP + 0x40e0, 8, s['haa']); m.wr(ADP + 0x3ba0, 8, POBJ); m.wr(ADP + 0x3bc0, 8, QOBJ); m.wr(ADP + 0x600, 4, s['ver'])
    m.wr(ADP + 0x3b80, 4, s['tex']); m.wr(ADP + 0x4230, 4, s['coh'])
    m.wr(POBJ + 0xf00, 4, len(s['ent'])); m.wr(POBJ + 0xf10, 8, PTAB); m.wr(POBJ + 0xf80, 4, s['f80']); m.wr(POBJ + 0xf28, 4, s['f28']); m.wr(QOBJ + 0x2c, 4, s['q2c'])
    for k, (flags, kind, a, b) in enumerate(s['ent']):
        e = PTAB + 0x1f4 + 0x318 * k
        m.wr(e - 8, 4, a); m.wr(e - 4, 4, b); m.wr(e, 4, kind); m.wr(e + 4, 4, flags)
    e = Emu(img, m, EMU_LO, CODE_END)
    e.x = [(poison + k * 0x0123456789abcdef) & M64 for k in range(31)]; e.x[19] = BUF; e.x[21] = ADP   # живые на входе: только x19, x21
    seen = {}
    e.hook[AND_PC] = lambda emu: seen.__setitem__('x', emu.reg('w10'))
    stop = e.run(EMU_LO, {CODE_END, ERR_A, ERR_B})
    assert stop == CODE_END, 'error path 0x%x' % stop
    return m.region(BUF), seen['x'], sorted(set(e.wr))
def run_mini(img, x, w9):
    """ровно 0x2965b4..0x2965d8: на входе w11 = значение до бита 29, w10 = 0x20000000 (mov @0x2965a8), w9 = [A+0x4230], w24 = 1"""
    m = Mem(); m.add(BUF, bytes(0x248)); e = Emu(img, m, CODE_LO, CODE_END)
    e.x = [(0x7777777777777777 + k * 0x1111111111111111) & M64 for k in range(31)]
    e.x[19] = BUF; e.x[11] = x; e.x[10] = BIT29; e.x[9] = w9; e.x[24] = 1
    seen = {}
    e.hook[AND_PC] = lambda emu: seen.__setitem__('x', emu.reg('w10'))
    assert e.run(CODE_LO, {CODE_END}) == CODE_END
    assert sorted(set(e.wr)) == [(0x2965b8, BUF + 0x38, 4), (0x2965d8, BUF + CAPS_OFF, 4)], e.wr
    return u32(m.region(BUF), CAPS_OFF), seen['x']
def scen_grid():
    return [dict(tex=tex, coh=coh, ent=[], f80=0, f28=0, ver=0x10e, q2c=0x40, haa=0xfffffffff) for tex in range(8) for coh in (0, 1)]
def scen_rand(rng, n):
    out = []
    for _ in range(n):
        ent = [(rng.choice([0, 2, 3, rng.getrandbits(32)]), rng.choice([0x57, 0x57, 0x56, rng.getrandbits(32)]), rng.getrandbits(32), rng.getrandbits(32))
               for _ in range(rng.randrange(0, 4))]
        out.append(dict(tex=rng.choice([rng.randrange(8), rng.getrandbits(32)]), coh=rng.choice([0, 0, 1, rng.getrandbits(32)]), ent=ent,
                        f80=rng.choice([0, 1]), f28=rng.choice([0, 1, 2, 5]), ver=rng.choice([0xc8, 0xd2, 0xdc, 0xe6, 0xf0, 0xfa, 0x104, 0x10e]),
                        q2c=rng.getrandbits(32), haa=rng.getrandbits(40)))
    return out
TYP = 0x2006dc00                                   # пример x реального потока: tex=3, [A+0x4230]==0 (p1j) - получен эмуляцией A, см. assert
MINI_X = [0, 0xffffffff, 4, TYP]
def verify_emulation(orig, new, parts='AHB'):
    """A: реальный поток (буфер обнулён memset'ом). H: гипотетически грязный буфер (как если бы memset не было). B: мини-эмуляция 0x2965b4..0x2965d8.
       Требование к new: бит 2 = 0 всегда, остальные биты и все прочие записи в буфер - как у orig (p1r); у orig бит 2 = 1 (позитивный контроль)."""
    rng = random.Random(20261116); res = {'A': [], 'H': [], 'B': [], 'xs': set()}
    def pair(s, buf, tag):
        bo, xo, wo = run_caps(orig, s, buf, 0x5a5a5a5a5a5a5a5a); bn, xn, wn = run_caps(new, s, buf, 0x5a5a5a5a5a5a5a5a)
        b2, x2, w2 = run_caps(new, s, buf, 0x0f1e2d3c4b5a6978)
        assert (b2, x2, w2) == (bn, xn, wn), tag + ': result depends on dead registers'
        co, cn = u32(bo, CAPS_OFF), u32(bn, CAPS_OFF)
        assert xo == xn and wo == wn, tag + ': x or write set differs from p1r'
        assert co & (1 << KMCB_BIT), tag + ': positive control - p1r must have bit 2 = 1'
        assert cn & (1 << KMCB_BIT) == 0, tag + ': bit 2 is set (x=%08x caps=%08x)' % (xn, cn)
        assert cn == co & ~(1 << KMCB_BIT) & M32, tag + ': other caps bits differ from p1r (p1r %08x new %08x)' % (co, cn)
        assert bo[:CAPS_OFF] == bn[:CAPS_OFF] and bo[CAPS_OFF + 4:] == bn[CAPS_OFF + 4:], tag + ': other DRIVERCAPS bytes differ'
        assert sorted(set(pc for pc, a, n in wn if a < BUF + CAPS_OFF + 4 and a + n > BUF + CAPS_OFF)) == CAPS_STORES, tag + ': writers of +0x34'
        assert all(BUF <= a and a + n <= BUF + 0x248 for pc, a, n in wn), tag + ': write outside DRIVERCAPS'
        return s, xn, co, cn
    if 'A' in parts:
        for s in scen_grid() + scen_rand(rng, 300):
            s, x, co, cn = pair(s, bytes(0x248), 'A')
            want = 0x1c00 | ((s['tex'] & 7) << 14) | ((s['tex'] & 7) << 17) | (BIT29 if s['coh'] == 0 else 0)
            assert x == want and x & 0x3ff == 0, 'A: x=%08x, expected %08x (bits 0..9 must be 0 after memset)' % (x, want)
            assert co == (x & OLD[LIT_AND]) | OLD[LIT_OR], 'A: p1r formula'
            res['xs'].add(x); res['A'].append((s['tex'], s['coh'], x, co, cn))
        assert TYP in res['xs'] and len(res['xs']) == 16
    if 'H' in parts:
        dirty = 0
        for init in (4, 0xffffffff, 0x00000004 | 0x300, None, None, None, None):
            for s in scen_grid()[:4] + scen_rand(rng, 20):
                if init is None: buf = bytes(rng.getrandbits(8) for _ in range(0x248))
                else: buf = bytes(CAPS_OFF) + struct.pack('<I', init) + bytes(0x248 - CAPS_OFF - 4)
                s, x, co, cn = pair(s, buf, 'H')
                dirty += bool(x & (1 << KMCB_BIT)); res['H'].append((u32(buf, CAPS_OFF), x, co, cn))
        assert dirty >= 40, 'H: AND-путь должен пропускать бит 2 из исходного [x19+0x34] (иначе проверка пуста)'
    if 'B' in parts:
        xs = [(x, w9) for x in MINI_X for w9 in (0, 1)] + [(rng.getrandbits(32), rng.choice([0, 1, rng.getrandbits(32)])) for _ in range(2000)]
        for xin, w9 in xs:
            ro, xo = run_mini(orig, xin, w9); rn, xn = run_mini(new, xin, w9)
            x = (xin & ~BIT29 & M32) | (BIT29 if w9 == 0 else 0)
            assert xo == xn == x, 'B: x'
            assert ro == (x & OLD[LIT_AND]) | OLD[LIT_OR] and ro & (1 << KMCB_BIT), 'B: positive control - p1r formula / bit 2 = 1'
            assert rn & (1 << KMCB_BIT) == 0, 'B: bit 2 is set (x=%08x -> %08x)' % (x, rn)
            assert rn == ro & ~(1 << KMCB_BIT) & M32, 'B: other bits differ from p1r (x=%08x: p1r %08x new %08x)' % (x, ro, rn)
            res['B'].append((xin, w9, x, ro, rn))
        got = {r[2] for r in res['B'][:8]}
        assert set(MINI_X) <= got, [hex(v) for v in got]           # x = 0 / 0xffffffff / 4 / типичное действительно поданы на AND
    return res

# ---------------- проверки образа ----------------
def check_old(img):
    c, ck = pe_checksum(img); st = struct.unpack_from('<I', img, ck)[0]; assert st == c, 'stored checksum != calculated'
    for r, w in OLD.items():
        assert foff(img, r) == ('PAGE', r - PAGE_DELTA) and word(img, r) == w, 'old literal mismatch at %x: %08x' % (r, word(img, r))
    for k, w in enumerate(POOL): assert word(img, POOL_LO + 4 * k) == w, 'pool word mismatch at %x' % (POOL_LO + 4 * k)
    for k, (w, t) in enumerate(CODE):
        r = CODE_LO + 4 * k
        assert foff(img, r) == ('PAGE', r - PAGE_DELTA) and word(img, r) == w and dec(w, r) == t, 'code mismatch at %x: %08x %s' % (r, word(img, r), dec(word(img, r), r))
    for r, w in CONTEXT.items(): assert word(img, r) == w, 'context mismatch at %x: %08x want %08x' % (r, word(img, r), w)
    assert hashlib.sha1(img[foff(img, CASE1_LO)[1]:foff(img, CASE1_HI)[1]]).hexdigest() == CASE1_SHA1, 'case 1 code changed'
    assert pdata_func(img, CODE_LO) == (QAI_LO, QAI_HI) and pdata_func(img, POOL_HI) == (POOL_HI, 0x297b20)
    for v in OLD.values(): assert len(find_all(img, struct.pack('<I', v))) == 1, 'old literal value must occur once in the file'
    for v in NEW.values(): assert not find_all(img, struct.pack('<I', v)), 'new literal value already present in the input'
    return st
def check_diff(g, h):
    assert len(h) == len(g)
    c, ck = pe_checksum(h); assert struct.unpack_from('<I', h, ck)[0] == c, 'output checksum invalid'
    diff = [i for i in range(len(h)) if h[i] != g[i]]
    exp = {LIT_AND - PAGE_DELTA, LIT_OR - PAGE_DELTA}
    body = [i for i in diff if not ck <= i < ck + 4]
    assert set(body) == exp, ('unexpected diff set', [hex(x) for x in sorted(set(body) ^ exp)])
    assert all((g[i], h[i]) == (0xf6, 0xf2) for i in body), 'diff bytes are not f6 -> f2'
    assert sections(h) == sections(g), 'section headers changed'
    for s in sections(g):
        a, b = g[s[5]:s[5] + s[4]], h[s[5]:s[5] + s[4]]
        if s[0] == 'PAGE': assert [s[5] + i for i in range(len(a)) if a[i] != b[i]] == sorted(exp), 'PAGE: diff not exactly 2 bytes'
        else: assert a == b, s[0] + ' changed'
    assert g[:ck] == h[:ck] and g[ck + 4:0x400] == h[ck + 4:0x400], 'headers changed beyond checksum'
    for r, w in NEW.items(): assert word(h, r) == w
    for k, (w, t) in enumerate(CODE): assert word(h, CODE_LO + 4 * k) == w
    for k, w in enumerate(POOL):
        r = POOL_LO + 4 * k
        assert word(h, r) == NEW.get(r, w), 'pool word changed at %x' % r
    for v in NEW.values(): assert len(find_all(h, struct.pack('<I', v))) == 1
    for v in OLD.values(): assert not find_all(h, struct.pack('<I', v))
    return diff, ck

def listing(b, lo, hi, other=None):
    lines = []
    for rva in range(lo, hi, 4):
        w = word(b, rva)
        mark = '   <-- CHANGED' if other is not None and word(other, rva) != w else ''
        if POOL_LO <= rva < POOL_HI: text = {LIT_AND: 'литерал AND-маски PresentationCaps', LIT_OR: 'литерал OR PresentationCaps'}.get(rva, 'литерал')
        elif JT <= rva < JT + 4 * JT_N: text = 'таблица переходов [%d]' % ((rva - JT) // 4)
        else: text = dec(w, rva)
        lines.append('0x%x  file=0x%x  dd=%08x  bytes=%s  %s%s' % (rva, foff(b, rva)[1], w, struct.pack('<I', w).hex(), text, mark))
    return lines

# ======================= сборка =======================
here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, '..', 'p1r', 'qcdxkm8250-s4a-p1r.unsigned.sys')
dst = os.path.join(here, 'qcdxkm8250-s4a-p1u.unsigned.sys')
inc = os.path.join(here, '..', 'chg-ctl6', '.toolchain', 'wdk', 'c', 'Include', '10.0.28000.0')
g = open(src, 'rb').read()
assert hashlib.sha1(g).hexdigest() == IN_SHA1, 'input sha1 mismatch'

# ---- (0) заголовок WDK ----
hraw = open(os.path.join(inc, 'shared', 'd3dkmddi.h'), 'rb').read(); hdr = hraw.decode('utf-8', 'replace')
assert hashlib.sha1(hraw).hexdigest() == HDR_SHA1, 'retained d3dkmddi.h sha1 mismatch'
FIELDS, LAY = check_header(hdr)
print('header d3dkmddi.h: SupportKernelModeCommandBuffer = bit %d; DXGK_DRIVERCAPS.PresentationCaps @+0x%x (%s)' % (
    KMCB_BIT, CAPS_OFF, ', '.join('%s+0x%x' % (n, o) for n, o, s in LAY)))
for nm, val in (('OR  p1r', OLD[LIT_OR]), ('OR  p1u', NEW[LIT_OR]), ('~AND p1r (снимаются)', ~OLD[LIT_AND] & M32), ('~AND p1u (снимаются)', ~NEW[LIT_AND] & M32)):
    print('  %-22s %08x: %s' % (nm, val, ', '.join(names_of(FIELDS, val))))
assert set(names_of(FIELDS, OLD[LIT_OR])) - set(names_of(FIELDS, NEW[LIT_OR])) == {'SupportKernelModeCommandBuffer'}
assert set(names_of(FIELDS, ~NEW[LIT_AND] & M32)) - set(names_of(FIELDS, ~OLD[LIT_AND] & M32)) == {'SupportKernelModeCommandBuffer'}

# ---- (1) старые слова ----
st = check_old(g)
print('p1r: stored checksum %s valid; old literals 0x%x=%08x 0x%x=%08x (PAGE, file 0x%x/0x%x), 10 code words 0x%x..0x%x, %d pool + %d context words, case-1 sha1 verified; '
      'old values occur once in the file, new values absent' % (hex(st), LIT_AND, OLD[LIT_AND], LIT_OR, OLD[LIT_OR], LIT_AND - PAGE_DELTA, LIT_OR - PAGE_DELTA,
                                                                 CODE_LO, CODE_END - 4, len(POOL), len(CONTEXT)))

# ---- (2) ссылки ----
print(check_refs(g, 'p1r'))
DDI, DDI_OFF = ddi_table(g, open(os.path.join(inc, 'km', 'dispmprt.h'), 'rb').read().decode('utf-8', 'replace'))
print('DriverEntry 0x132e8: DRIVER_INITIALIZATION_DATA @sp+0x50: ' + ', '.join('%s(+0x%x)=0x%x' % (n[7:], DDI_OFF[n], v) for n, v in DDI.items()))

# ---- (3) применение ----
h = bytearray(g)
for r in (LIT_AND, LIT_OR):
    assert foff(g, r) == ('PAGE', r - PAGE_DELTA)
    struct.pack_into('<I', h, r - PAGE_DELTA, NEW[r])
c2, ck = pe_checksum(bytes(h)); struct.pack_into('<I', h, ck, c2)
open(dst, 'wb').write(h)
sha = hashlib.sha1(h).hexdigest()
print('p1u sha1', sha, 'size', len(h), 'checksum', hex(st), '->', hex(c2))

# ---- (4) перечитывание, побайтный diff ----
r_ = open(dst, 'rb').read(); assert hashlib.sha1(r_).hexdigest() == sha and r_ == bytes(h)
diff, ck = check_diff(g, r_)
print('re-read from disk OK; checksum valid; byte diff: %d bytes = 2 in PAGE (file 0x%x f6->f2, 0x%x f6->f2) + %d checksum bytes @0x%x; section headers identical; '
      'DxKmdAto/.text/.rdata/.data/.pdata/PAGEDATA/INIT/.rsrc/.reloc byte-identical; PAGE differs only in these 2 bytes; code 0x%x..0x%x and other pool words untouched' % (
          len(diff), LIT_AND - PAGE_DELTA, LIT_OR - PAGE_DELTA, len(diff) - 2, ck, CODE_LO, CODE_END - 4))
print(check_refs(r_, 'p1u'))

# ---- (5) эмуляция слов готового файла ----
RES = verify_emulation(g, r_)
xs = sorted(RES['xs'])
print('emulation A (0x%x..0x%x, буфер обнулён как после memset 0x%x; %d сценариев): x на входе AND @0x%x всегда имеет биты 0..9 = 0 (16 значений: %s...); '
      'p1r бит 2 = 1, p1u бит 2 = 0, p1u == p1r & ~4; прочие байты DRIVERCAPS и набор записей идентичны' % (EMU_LO, CODE_END - 4, MEMSET_CALL, len(RES['A']), AND_PC, ' '.join('%08x' % v for v in xs[:4])))
print('emulation H (гипотетически грязный буфер, %d сценариев): бит 2 из исходного [x19+0x34] доходит до x, но p1u всё равно даёт бит 2 = 0 и == p1r & ~4' % len(RES['H']))
print('emulation B (0x%x..0x%x, %d значений x, включая 0 / ffffffff / 4 / %08x): p1u бит 2 = 0, == p1r & ~4' % (CODE_LO, CODE_END - 4, len(RES['B']), TYP))

# ---- (6) отрицательные контроли (только в памяти; файлы не пишутся) ----
def must_fail(name, fn):
    try: fn()
    except AssertionError as ex: return '%s: FAIL as expected (%s)' % (name, str(ex)[:110].replace('\n', ' '))
    raise SystemExit('NEGATIVE CONTROL DID NOT FAIL: ' + name)
only_or = patched(g, {LIT_OR: NEW[LIT_OR]}); only_and = patched(g, {LIT_AND: NEW[LIT_AND]})
verify_emulation(g, only_or, 'A')        # ФАКТ: в реальном потоке (после memset) хватило бы одного OR-литерала...
NC = []
NC.append(must_fail('NC1 только OR-литерал (AND как в p1r), x с битом 2', lambda: verify_emulation(g, only_or, 'B')))   # ...но не при произвольном x
NC.append(must_fail('NC1b только OR-литерал, грязный буфер', lambda: verify_emulation(g, only_or, 'H')))
NC.append(must_fail('NC2 только AND-литерал (OR как в p1r)', lambda: verify_emulation(g, only_and, 'A')))
NC.append(must_fail('NC3 p1r без правки', lambda: verify_emulation(g, g, 'A')))
NC.append(must_fail('NC4 не тот бит (бит 1: ...f4/...f4)', lambda: verify_emulation(g, patched(g, {LIT_AND: 0xbcaffff4, LIT_OR: 0x082000f4}), 'B')))
NC.append(must_fail('NC5 лишний бит снят в OR (0x080000f2: бит 21)', lambda: verify_emulation(g, patched(g, {LIT_AND: NEW[LIT_AND], LIT_OR: 0x080000f2}), 'B')))
NC.append(must_fail('NC6 лишний бит снят в AND (0xbcaff7f2: бит 11)', lambda: verify_emulation(g, patched(g, {LIT_AND: 0xbcaff7f2, LIT_OR: NEW[LIT_OR]}), 'A')))
def ldr_lit_w(rt, pc, tgt): return 0x18000000 | ((((tgt - pc) // 4) & 0x7ffff) << 5) | rt
NC.append(must_fail('NC7 вторая ldr-ссылка на 0x2978b8 (подставлена @0x2965dc)', lambda: check_refs(patched(r_, {0x2965dc: ldr_lit_w(10, 0x2965dc, LIT_AND)}), 'nc')))
NC.append(must_fail('NC8 64-битная literal-загрузка 0x2978b4 (накрывает 0x2978b8)', lambda: check_refs(patched(r_, {0x296390: 0x58000000 | (word(r_, 0x296390) & 0x00ffffff)}), 'nc')))
NC.append(must_fail('NC9 тронут соседний литерал 0x2978b4', lambda: check_diff(g, with_checksum(patched(r_, {0x2978b4: 0xc000000c})))))
NC.append(must_fail('NC10 тронут соседний литерал 0x2978c0', lambda: check_diff(g, with_checksum(patched(r_, {0x2978c0: 0xc0000003})))))
NC.append(must_fail('NC11 checksum не пересчитан', lambda: check_diff(g, patched(g, NEW))))
NC.append(must_fail('NC12 вход уже с новым литералом (проверка старых слов)', lambda: check_old(with_checksum(patched(g, {LIT_OR: NEW[LIT_OR]})))))
swapped = hdr.replace('SupportKernelModeCommandBuffer  : 1;', '@@A@@', 1).replace('NoSameBitmapAlphaBlend          : 1;', 'SupportKernelModeCommandBuffer  : 1;', 1).replace('@@A@@', 'NoSameBitmapAlphaBlend          : 1;', 1)
assert swapped != hdr
NC.append(must_fail('NC13 заголовок с переставленным битом (бит 3)', lambda: check_header(swapped)))
NC.append(must_fail('NC14 искажённое слово кода 0x2965cc (and -> orr)', lambda: check_old(with_checksum(patched(g, {AND_PC: 0x2a0c014b})))))
for line in NC: print('  ' + line)
assert hashlib.sha1(open(dst, 'rb').read()).hexdigest() == sha, 'output changed during negative controls'
print('negative controls: %d/%d failed as expected; "only OR" passes the real flow (A) - AND-literal is insurance; output sha1 re-checked: %s' % (len(NC), len(NC), sha))

# ---- документы ----
outl = ['### base p1r sha1 %s' % IN_SHA1, '### out  qcdxkm8250-s4a-p1u.unsigned.sys sha1 %s' % sha,
        '### RVA = VA - 0x140000000; секция PAGE (выгружаемая): file = RVA - 0x94000; dd = слово как покажет kd dd, bytes = байты как в файле', '']
outl.append('== код 0x2965b4..0x2965d8 (DxgkDdiQueryAdapterInfo 0x295c50, случай DRIVERCAPS) - ОДИНАКОВ в p1r и p1u'); outl += listing(r_, 0x2965a8, 0x2965e0, g); outl.append('')
outl.append('== BEFORE (p1r) хвост таблицы переходов, nop, пул литералов 0x29789c..0x2978cc, начало следующей функции'); outl += listing(g, 0x29789c, 0x2978d8); outl.append('')
outl.append('== AFTER (p1u)'); outl += listing(r_, 0x29789c, 0x2978d8, g); outl.append('')
outl.append('== kd acceptance (PAGE - выгружаемая секция: ???????? = страница выгружена, это не провал; точек останова сюда не ставить)')
outl.append('dd qcdxkm8250+0x2978b8 L2 -> %08x %08x   (p1r: %08x %08x)' % (NEW[LIT_AND], NEW[LIT_OR], OLD[LIT_AND], OLD[LIT_OR]))
outl.append('dd qcdxkm8250+0x2978a8 La -> ' + ' '.join('%08x' % word(r_, POOL_LO + 4 * k) for k in range(len(POOL))))
outl.append('dd qcdxkm8250+0x2965b4 La -> ' + ' '.join('%08x' % w for w, t in CODE) + '    ; код без изменений')
open(os.path.join(here, 'disasm-before-after.txt'), 'w', encoding='utf-8', newline='\n').write('\n'.join(outl) + '\n')

tbl = ['# p1u: эмуляция слов готового файла (build_p1u.py; интерпретатор исполняет слова файла, литералы читаются из образа)', '',
       '## B. Мини-эмуляция 0x2965b4..0x2965d8 (x = значение на входе and w11, w10, w12 @0x2965cc)', '',
       '| w11 на входе | [A+0x4230] (w9) | x | p1r PresentationCaps | p1u PresentationCaps | бит 2 p1r / p1u | p1u == p1r & ~4 |', '|---|---|---|---|---|---|---|']
for xin, w9, x, ro, rn in RES['B'][:8]:
    tbl.append('| %08x | %d | %08x | %08x | %08x | %d / %d | %s |' % (xin, w9, x, ro, rn, (ro >> 2) & 1, (rn >> 2) & 1, 'да' if rn == ro & ~4 & M32 else 'НЕТ'))
tbl += ['', 'Плюс %d случайных (w11, w9): те же утверждения (assert).' % (len(RES['B']) - 8), '',
        '## A. Реальный поток 0x296468..0x2965d8: буфер DRIVERCAPS обнулён (memset @0x296464), [A+0x3b80]&7 = 0..7, [A+0x4230] = 0 / не 0', '',
        '| [A+0x3b80]&7 | [A+0x4230] | x @0x2965cc | p1r | p1u |', '|---|---|---|---|---|']
for tex, coh, x, co, cn in RES['A'][:16]: tbl.append('| %d | %s | %08x | %08x | %08x |' % (tex, '0' if coh == 0 else '!=0', x, co, cn))
tbl += ['', 'x = 0x1c00 | (t<<14) | (t<<17) | (бит 29, если [A+0x4230]==0), t = [A+0x3b80]&7; биты 0..9 x всегда 0 (ещё %d случайных сценариев: число/флаги записей [P+0xf10], [P+0xf80], [P+0xf28], [A+0x600], [Q+0x2c], мусор в неживых регистрах).' % (len(RES['A']) - 16),
        'Значит в реальном потоке бит 2 в x не бывает: формально хватило бы одного OR-литерала (вариант «только OR» проходит A), AND-литерал правится как страховка.', '',
        '## H. Гипотетически грязный буфер (как если бы memset не обнулил [x19+0x34]) - первые строки', '',
        '| исходное [x19+0x34] | x @0x2965cc | p1r | p1u |', '|---|---|---|---|']
for init, x, co, cn in RES['H'][:6] + RES['H'][24:27]: tbl.append('| %08x | %08x | %08x | %08x |' % (init, x, co, cn))
tbl += ['', 'Всего %d сценариев: бит 2 исходного значения проходит через AND-путь в x (маска p1r его сохраняет), p1u даёт бит 2 = 0 и остальные биты как p1r.' % len(RES['H']), '',
        '## Отрицательные контроли (в памяти)', ''] + ['- ' + x for x in NC]
open(os.path.join(here, 'emulation-table.md'), 'w', encoding='utf-8', newline='\n').write('\n'.join(tbl) + '\n')
print('KD: dd qcdxkm8250+0x2978b8 L2 = %08x %08x (PAGE, может быть выгружена)' % (NEW[LIT_AND], NEW[LIT_OR]))
print('BUILD_P1U_OK sha1=%s' % sha)
