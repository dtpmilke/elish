# build_p1t.py - p1t = p1r + последовательность смены корня по образцу kgsl (adreno_iommu.c _adreno_iommu_set_pt_v2_a6xx +
#   adreno_iommu_set_pt_generate_cmds / cp_invalidate_state) БЕЗ 0xbb08 (p1s подвесил CP в E1dd) и без пустого IB_PFE.
# Строится от p1r (НЕ от p1s). Не подписывать; устройство не трогать.
#   0x1dfb8..0x1e01c (26 слов) - переписанное начало эмиттера 0x1dfb8: запись по x0 (= x1) с пост-инкрементом:
#       70138000 (WFM) | 70d38003 lo hi 0 (литерал 0x1e088) | 70138000 (WFM) 70268000 (WFI) | 70438003 00040000 0 0 (SET_DRAW_STATE
#       disable-all) | 4 NOP | падение в НЕТРОНУТЫЙ хвост p1r с 0x1e020: 70460001 00000031, REG_TO_MEM при [H+0x1378]!=0, 8 NOP, ret 0x1e084.
#   0x1c6fc / 0x1c704 - резерв кольца +0xc/+0x10 -> +0x12/+0x16 (+6).
#   0x1dfa4 / 0x1dfa8 - D бюджета 0x2b8b98 (0x1dfa0: 4/8) -> 10/14 (+6): запас «17+D - ветка смены» как у p1r во всех парах.
# Запуск из корня:  python work/dev/p1t/build_p1t.py   (capstone в user site, без -I)
import struct, hashlib, os, sys, re, random
sys.stdout.reconfigure(encoding='utf-8')
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

IN_SHA1 = 'a5d2903e7e0881ee756410f0229ac0b6e35bc871'   # p1r unsigned (подписанный p1r 4D24049F..., тот же код)
IB = 0x140000000
E_ENTRY, E_LIT_SMMU, E_RET, E_LIT_R2M = 0x1dfb8, 0x1e088, 0x1e084, 0x1e08c
P_LO, P_HI = 0x1dfb8, 0x1e020                 # переписываем [P_LO, P_HI) = 26 слов
K_LO, K_HI = 0x1e020, 0x1e084                 # хвост p1r с EVENT_WRITE (25 слов) - НЕ трогаем; ret @E_RET не трогаем
CALL_SITE = 0x1c918                            # единственный вызов эмиттера
RES_ADD_A, RES_ADD_B = 0x1c6fc, 0x1c704        # add w10,w22,#0xc ; add w8,w22,#0x10  (csel @0x1c710)
BUD_A, BUD_B = 0x1dfa4, 0x1dfa8                # 0x1dfa0: mov w10,#4 ; mov w9,#8 ; csel w0,w10,w9,eq по [H+0x1378]==0
D_FN = 0x1dfa0
BUDGET_FN, BUDGET_CALL_D = 0x2b8b98, 0x2b8bd4
CHUNK_LO, CHUNK_HI = 0x1c8b8, 0x1c978          # PROT0+WFI, bl эмиттера, PROT1 (в 0x1c940)
RES_LO, RES_HI = 0x1c6ec, 0x1c714              # ветка смены корня: расчёт резерва
NOP = 0xd503201f

OLD_PRE23 = [0xaa0003e7, 0xf9496ceb, 0x1800064c, 0x9100102d, 0x910011ae, 0xcb0b0028, 0x9342fd09, 0xb829596c,
             0xf9496cec, 0xcb0c01a8, 0x9342fd09, 0xb8295982, 0xf9496ced, 0xd360fc48, 0xcb0d01c9, 0x9342fd2a,
             0xb82a59a8, 0xf9496cec, 0x910011ce, 0x910011c0, 0xcb0c01c8, 0x9342fd09, 0xb829599f]     # 0x1dfb8..0x1e010 (как в p1q/p1r)
P1R_TAIL = [0x52900008, 0x72ae0268, 0xb8004408, 0x52800029, 0x72ae08c9, 0xb8004409, 0x5280062a, 0xb800440a,
            0xf949bce8, 0xb4000268, 0x1800028c, 0xf949b8ef, 0xb800440c, 0xf94d9ce8, 0xb9400109, 0x3202012b,
            0xb800440b, 0xb800440f, 0xd360fde8, 0xb8004408] + [NOP] * 8                         # 0x1e014..0x1e080 (p1r)
assert len(OLD_PRE23) == 23 and len(P1R_TAIL) == 28
OLD_REGION = OLD_PRE23 + P1R_TAIL[:3]          # 0x1dfb8..0x1e01c = 26 слов, которые переписываем
KEEP = P1R_TAIL[3:]                            # 0x1e020..0x1e080 = 25 слов, остаются байт-в-байт
assert len(OLD_REGION) == (P_HI - P_LO) // 4 == 26 and len(KEEP) == (K_HI - K_LO) // 4 == 25

def add_w_imm(rd, rn, imm): assert 0 <= imm < 4096; return 0x11000000 | (imm << 10) | (rn << 5) | rd     # add wRd,wRn,#imm
def movz_w(rt, imm16, hw=0): assert 0 <= imm16 < 0x10000; return 0x52800000 | (hw << 21) | (imm16 << 5) | rt
def movk_w(rt, imm16, hw): return 0x72800000 | (hw << 21) | (imm16 << 5) | rt
def mov_x(rd, rm): return 0xaa0003e0 | (rm << 16) | rd                                         # orr xRd,xzr,xRm
def str_w_post(rt, rn, imm): return 0xb8000400 | ((imm & 0x1ff) << 12) | (rn << 5) | rt     # str wRt,[xRn],#imm
def ldr_lit_w(rt, pc, tgt):
    d = (tgt - pc) // 4; assert (tgt - pc) % 4 == 0 and -(1 << 18) <= d < (1 << 18)
    return 0x18000000 | ((d & 0x7ffff) << 5) | rt
def cbz_x(rt, pc, tgt):
    d = (tgt - pc) // 4; assert (tgt - pc) % 4 == 0 and -(1 << 18) <= d < (1 << 18)
    return 0xb4000000 | ((d & 0x7ffff) << 5) | rt

OLD_RES = {RES_ADD_A: 0x110032ca, RES_ADD_B: 0x110042c8}
NEW_RES = {RES_ADD_A: add_w_imm(10, 22, 0x12), RES_ADD_B: add_w_imm(8, 22, 0x16)}
assert OLD_RES == {RES_ADD_A: add_w_imm(10, 22, 0xc), RES_ADD_B: add_w_imm(8, 22, 0x10)}
assert NEW_RES == {RES_ADD_A: 0x11004aca, RES_ADD_B: 0x11005ac8}
OLD_BUD = {BUD_A: movz_w(10, 4), BUD_B: movz_w(9, 8)}
NEW_BUD = {BUD_A: movz_w(10, 10), BUD_B: movz_w(9, 14)}
assert OLD_BUD == {BUD_A: 0x5280008a, BUD_B: 0x52800109} and NEW_BUD == {BUD_A: 0x5280014a, BUD_B: 0x528001c9}

# ---------------- PM4 по kgsl (adreno_pm4types.h:157 pm4_calc_odd_parity_bit, :188 cp_type7_packet) ----------------
def pm4_parity(v):
    return (0x9669 >> (0xf & (v ^ (v >> 4) ^ (v >> 8) ^ (v >> 12) ^ (v >> 16) ^ (v >> 20) ^ (v >> 24) ^ (v >> 28)))) & 1
def pkt7(op, cnt): return (7 << 28) | cnt | (pm4_parity(cnt) << 15) | ((op & 0x7f) << 16) | (pm4_parity(op) << 23)
CP_WAIT_FOR_IDLE, CP_SMMU_TABLE_UPDATE, CP_EVENT_WRITE, CP_WAIT_FOR_ME, CP_SET_DRAW_STATE, CP_REG_TO_MEM, CP_SET_PROTECTED_MODE = 0x26, 0x53, 0x46, 0x13, 0x43, 0x3e, 0x5f
WFM, WFI = 0x70138000, 0x70268000
SDS_HDR, SDS_DISABLE_ALL = 0x70438003, 0x00040000
SDS4 = [SDS_HDR, SDS_DISABLE_ALL, 0x00000000, 0x00000000]          # kgsl cp_invalidate_state (adreno_pm4types.h:371..385), = IB 557 dword 27..30
EVENT2 = [0x70460001, 0x00000031]                                  # p1r (kgsl adreno_iommu.c:363..366 __add_curr_ctxt_cmds)
assert pkt7(CP_WAIT_FOR_ME, 0) == WFM and pkt7(CP_WAIT_FOR_IDLE, 0) == WFI and pkt7(CP_SET_DRAW_STATE, 3) == SDS_HDR
assert pkt7(CP_EVENT_WRITE, 1) == 0x70460001 and pkt7(CP_SMMU_TABLE_UPDATE, 3) == 0x70d38003 and pkt7(CP_REG_TO_MEM, 3) == 0x703e8003
assert pkt7(CP_SET_PROTECTED_MODE, 1) == 0x70df0001 and pkt7(0x10, 0x48) == 0x70108048 and pkt7(0x10, 0x55) == 0x70108055 and pkt7(0x10, 0x58) == 0x70100058
assert SDS_DISABLE_ALL == 1 << 18                                  # CP_SET_DRAW_STATE__0_DISABLE_ALL_GROUPS (бит 18)

# ---------------- генератор нового начала эмиттера ----------------
PROD_ORDER = ('wfm', 'smmu', 'wfm2', 'wfi', 'sds')
def imm_txt(v): return '#%d' % v if v < 10 else '#0x%x' % v          # как печатает capstone
def pre_variant(order=PROD_ORDER, sds_val=SDS_DISABLE_ALL, lo=P_LO, hi=P_HI, tail_items=()):
    """Код начала эмиттера: x7:=H, x0:=x1, w8:=WFM (переиспользуется), затем элементы order; NOP до hi.
       tail_items: ('event', 'r2m') - только для генератора всего эмиттера (отр. контроли / позитивный контроль)."""
    w = []; T = []
    def add(word, text): w.append(word); T.append(text)
    def pc(): return lo + 4 * len(w)
    add(0xaa0003e7, 'mov x7, x0')                                               # как раньше: x7 := H (хвост p1r читает [x7+...])
    add(mov_x(0, 1), 'mov x0, x1')                                              # указатель записи = x1
    add(movz_w(8, 0x8000), 'mov w8, #0x8000'); add(movk_w(8, 0x7013, 1), 'movk w8, #0x7013, lsl #16')   # w8 = 0x70138000 (WFM)
    for it in tuple(order) + tuple(tail_items):
        if it in ('wfm', 'wfm2'):
            add(str_w_post(8, 0, 4), 'str w8, [x0], #4')
        elif it == 'smmu':
            add(ldr_lit_w(12, pc(), E_LIT_SMMU), 'ldr w12, #0x%x' % (IB + E_LIT_SMMU))   # 0x70d38003 из прежнего литерала
            add(str_w_post(12, 0, 4), 'str w12, [x0], #4')
            add(str_w_post(2, 0, 4), 'str w2, [x0], #4')                        # TTBR lo
            add(0xd360fc49, 'lsr x9, x2, #0x20')
            add(str_w_post(9, 0, 4), 'str w9, [x0], #4')                        # TTBR hi
            add(str_w_post(31, 0, 4), 'str wzr, [x0], #4')                      # 4-е слово = 0 (cb_num НЕ добавляем)
        elif it == 'wfi':
            add(movz_w(10, 0x8000), 'mov w10, #0x8000'); add(movk_w(10, 0x7026, 1), 'movk w10, #0x7026, lsl #16')
            add(str_w_post(10, 0, 4), 'str w10, [x0], #4')
        elif it == 'sds':
            add(movz_w(11, 0x8003), 'mov w11, #0x8003'); add(movk_w(11, 0x7043, 1), 'movk w11, #0x7043, lsl #16')
            add(str_w_post(11, 0, 4), 'str w11, [x0], #4')
            if sds_val & 0xffff:
                add(movz_w(11, sds_val & 0xffff), 'mov w11, %s' % imm_txt(sds_val & 0xffff)); add(movk_w(11, sds_val >> 16, 1), 'movk w11, %s, lsl #16' % imm_txt(sds_val >> 16))
            else:
                add(movz_w(11, sds_val >> 16, 1), 'mov w11, %s' % imm_txt(sds_val))
            add(str_w_post(11, 0, 4), 'str w11, [x0], #4')
            add(str_w_post(31, 0, 4), 'str wzr, [x0], #4'); add(str_w_post(31, 0, 4), 'str wzr, [x0], #4')
        elif it == 'event':
            add(movz_w(9, 1), 'mov w9, #1'); add(movk_w(9, 0x7046, 1), 'movk w9, #0x7046, lsl #16'); add(str_w_post(9, 0, 4), 'str w9, [x0], #4')
            add(movz_w(10, 0x31), 'mov w10, #0x31'); add(str_w_post(10, 0, 4), 'str w10, [x0], #4')
        elif it == 'r2m':                                                       # тот же REG_TO_MEM, что в p1r (слова p1r, ветвление/литерал по pc)
            add(0xf949bce8, 'ldr x8, [x7, #0x1378]')
            add(cbz_x(8, pc(), E_RET), 'cbz x8, #0x%x' % (IB + E_RET))
            add(ldr_lit_w(12, pc(), E_LIT_R2M), 'ldr w12, #0x%x' % (IB + E_LIT_R2M))
            add(0xf949b8ef, 'ldr x15, [x7, #0x1370]'); add(str_w_post(12, 0, 4), 'str w12, [x0], #4')
            add(0xf94d9ce8, 'ldr x8, [x7, #0x1b38]'); add(0xb9400109, 'ldr w9, [x8]'); add(0x3202012b, 'orr w11, w9, #0x40000000')
            add(str_w_post(11, 0, 4), 'str w11, [x0], #4'); add(str_w_post(15, 0, 4), 'str w15, [x0], #4')
            add(0xd360fde8, 'lsr x8, x15, #0x20'); add(str_w_post(8, 0, 4), 'str w8, [x0], #4')
        else: raise AssertionError(it)
    n = (hi - lo) // 4; assert len(w) <= n, (len(w), n)
    k = len(w)
    while len(w) < n: add(NOP, 'nop')
    return w, T, k

NEW_PRE, NEW_TEXT, N_INSTR = pre_variant()
assert N_INSTR == 22 and NEW_PRE == [0xaa0003e7, 0xaa0103e0, 0x52900008, 0x72ae0268, 0xb8004408, 0x180005ec, 0xb800440c, 0xb8004402,
                                     0xd360fc49, 0xb8004409, 0xb800441f, 0xb8004408, 0x5290000a, 0x72ae04ca, 0xb800440a, 0x5290006b,
                                     0x72ae086b, 0xb800440b, 0x52a0008b, 0xb800440b, 0xb800441f, 0xb800441f] + [NOP] * 4, ['%08x' % x for x in NEW_PRE]

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM); md.detail = True
def dec(w, rva):
    i = list(md.disasm(struct.pack('<I', w), IB + rva))
    return ('%s %s' % (i[0].mnemonic, i[0].op_str)).strip() if i else '??'
def check_text(words, texts, lo):
    for k, (wd, t) in enumerate(zip(words, texts)):
        assert dec(wd, lo + 4 * k) == t, (hex(lo + 4 * k), '%08x' % wd, dec(wd, lo + 4 * k), t)
check_text(NEW_PRE, NEW_TEXT, P_LO)
assert dec(NEW_RES[RES_ADD_A], RES_ADD_A) == 'add w10, w22, #0x12' and dec(NEW_RES[RES_ADD_B], RES_ADD_B) == 'add w8, w22, #0x16'
assert dec(OLD_RES[RES_ADD_A], RES_ADD_A) == 'add w10, w22, #0xc' and dec(OLD_RES[RES_ADD_B], RES_ADD_B) == 'add w8, w22, #0x10'
assert dec(OLD_BUD[BUD_A], BUD_A) == 'mov w10, #4' and dec(OLD_BUD[BUD_B], BUD_B) == 'mov w9, #8'
assert dec(NEW_BUD[BUD_A], BUD_A) == 'mov w10, #0xa' and dec(NEW_BUD[BUD_B], BUD_B) == 'mov w9, #0xe'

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
        self.img = img; self.x = [0] * 31; self.sp = 0x7fff00000000; self.mem = {}; self.wr = set(); self.z = False; self.c = False; self.n = 0
    def reg(self, r):
        r = r.strip()
        if r in ('xzr', 'wzr'): return 0
        if r == 'sp': return self.sp
        v = self.x[int(r[1:])]
        return v & 0xffffffff if r[0] == 'w' else v
    def shreg(self, r, sh):
        v = self.reg(r); bits = 64 if r.strip()[0] == 'x' else 32
        if sh is None: return v
        kind, k = sh.split(' #'); k = int(k, 0)
        if kind == 'lsl': return (v << k) & ((1 << bits) - 1)
        if kind == 'lsr': return v >> k
        raise AssertionError(sh)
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
                sh = immv(o[2]) if o[2].startswith('#') else (self.reg(o[2]) % bits)      # p1s: asr по регистру (0x1d7e8)
                self.setreg(o[0], a >> sh)
            elif m == 'lsr': self.setreg(o[0], self.reg(o[1]) >> immv(o[2]))
            elif m in ('orr', 'eor', 'and'):                                                # p1s: регистровый операнд со сдвигом (0x1d4d0, 0x1d7c0..)
                a = self.reg(o[1])
                b = immv(o[2]) if o[2].startswith('#') else self.shreg(o[2], o[3] if len(o) > 3 else None)
                self.setreg(o[0], (a | b) if m == 'orr' else ((a ^ b) if m == 'eor' else (a & b)))
            elif m == 'tst': self.z = (self.reg(o[0]) & immv(o[1])) == 0; self.c = False
            elif m == 'cmp':                                                                # p1t: + флаг C (b.ls в 0x2b8c54)
                a = self.reg(o[0]); b = immv(o[1]) if o[1].startswith('#') else self.reg(o[1])
                self.z = (a == b); self.c = (a >= b)
            elif m == 'ccmp':                                                               # p1t: 0x1d3b4 ccmp w1,#2,#4,ne
                assert o[3] in ('eq', 'ne'), o
                if (not self.z) == (o[3] == 'ne'):
                    a = self.reg(o[0]); b = immv(o[1]) if o[1].startswith('#') else self.reg(o[1]); self.z = (a == b); self.c = (a >= b)
                else:
                    nz = immv(o[2]); self.z = bool(nz & 4); self.c = bool(nz & 2)
            elif m in ('b.eq', 'b.ne', 'b.ls', 'b.hi'):                                     # p1t: бюджет 0x2b8b98 / 0x1d3a8
                take = {'b.eq': self.z, 'b.ne': not self.z, 'b.ls': (not self.c) or self.z, 'b.hi': self.c and not self.z}[m]
                if take: nxt = immv(o[0]) - IB
            elif m == 'udiv':
                d = self.reg(o[2]); assert d != 0, hex(pc); self.setreg(o[0], self.reg(o[1]) // d)
            elif m == 'brk': raise AssertionError(('brk', hex(pc)))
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
            elif m in ('stp', 'ldp'):                                                       # p1t: пролог/эпилог 0x2b8b98
                sz = 8 if o[0][0] == 'x' else 4
                post = o[3] if len(o) == 4 else None
                bn, base, ea, wb = self.memop(o[2])
                if post is not None: ea = base
                if m == 'stp': self.wrm(ea, sz, self.reg(o[0])); self.wrm(ea + sz, sz, self.reg(o[1]))
                else: self.setreg(o[0], self.rd(ea, sz)); self.setreg(o[1], self.rd(ea + sz, sz))
                if post is not None: self.setreg(bn, base + immv(post))
                elif wb: self.setreg(bn, ea)
            else: raise AssertionError((hex(pc), m, i[0].op_str))
            pc = nxt


H = 0xffffd18150000000; RING = 0xffffa00000100000; CTX = 0xffffd18160000000
def mk(img, t1378, reg_val, t1370=0x8000022000, ring=RING):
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
def run_leaf(img, entry, t1378=0):
    """листовые функции бюджета (mov w0,#N; ret / 0x1dfa0): вернуть w0"""
    e = mk(img, t1378, 0); e.x[0] = H; e.x[30] = 0xdead
    assert e.run(entry) == ('ret', 0xdead)
    return e.x[0] & 0xffffffff
def run_d6a8(img, total, w3=0, start=0x2000):
    """0x1d6a8 (голова батча) целиком: x1 = начало резерва, x6 = x1 + 4*total (конец резерва, как 0x1c7d8/0x1c7e0)."""
    e = mk(img, 0, 0); e.x[0] = H; e.x[1] = RING + 4 * start; e.x[2] = 0x29_00830000; e.x[3] = w3
    e.x[4] = 0x80_00001000; e.x[5] = 0x1234; e.x[6] = e.x[1] + 4 * total; e.x[30] = 0xdead
    p0 = e.x[1]
    assert e.run(0x1d6a8) == ('ret', 0xdead)
    return [e.rd(p0 + 4 * k, 4) for k in range(12)]
def run_marker(img, total, w1, pos=0x3000):
    """0x1d4a8..0x1d4ec (0x1d3e0: NOP-маркер хвоста): слово 0x70108003, затем (w1&0xff)|(w3<<16)|0x400; w3 = [sp+0x18] (0x1cb8c)."""
    e = mk(img, 0, 0); e.x[20] = H; e.x[19] = RING + 4 * pos; e.x[1] = w1; e.x[3] = total
    e.run(0x1d4a8, stops=(0x1d4ec,))
    return [e.rd(RING + 4 * pos + 4 * k, 4) for k in range(2)]



# ---------------- эталоны (литералы постановки) ----------------
T1378 = 0xffffc6806873c000
def smmu4(ttbr): return [0x70d38003, ttbr & 0xffffffff, (ttbr >> 32) & 0xffffffff, 0x00000000]
def r2m4(t1378, t1370, reg): return [0x703e8003, reg | 0x40000000, t1370 & 0xffffffff, (t1370 >> 32) & 0xffffffff] if t1378 else []
def expected_p1r(ttbr, t1378, t1370=0x8000022000, reg=0x0002a008):
    return smmu4(ttbr) + [WFM] + EVENT2 + r2m4(t1378, t1370, reg)
def expected_p1t(ttbr, t1378, t1370=0x8000022000, reg=0x0002a008):
    # [вызывающий: PROT0, WFI] | WFM | SMMU 4 | WFM WFI | SET_DRAW_STATE disable-all 4 | EVENT 0x31 | [REG_TO_MEM] | [вызывающий: PROT1]
    return [WFM] + smmu4(ttbr) + [WFM, WFI] + SDS4 + EVENT2 + r2m4(t1378, t1370, reg)
PROT0, PROT1 = [0x70df0001, 0x00000000, 0x70268000], [0x70df0001, 0x00000001]

def selftest(orig, new, tag, rows=None):
    """эмуляция эмиттера на словах файлов: orig = p1r (эталон p1r), new = p1t (литеральный эталон); обе ветки [H+0x1378]."""
    for t1378 in (0, T1378):
        for ttbr in (0xb2d4a000, 0x999da000, 0xe1e70000, 0xc4c0a000, 0x1_3e4ab000, 0x1_ffd9d000, 0x0001_0000_dead_f000):
            wo, eo, p0o, bo, co = run_emitter(orig, t1378, ttbr)
            wn, en, p0n, bn, cn = run_emitter(new, t1378, ttbr)
            assert wo == expected_p1r(ttbr, t1378), (tag, 'p1r', [hex(x) for x in wo])
            assert wn == expected_p1t(ttbr, t1378), (tag, 'p1t', [hex(x) for x in wn])
            assert len(wn) == (13 if t1378 == 0 else 17) and len(wn) == len(wo) + 6
            assert not [x for x in wn if (x >> 16) == 0x40bb], (tag, '0x40bbxxxx in emission')        # 0xbb08 (p1s) не пишем
            assert wn.count(WFM) == 2 and wn.count(WFI) == 1 and wn.count(SDS_HDR) == 1 and wn.count(0x70d38003) == 1
            # адреса: ячейки кольца подряд от x1; ничего вне [x1, x1+4n); x0 на выходе = x1 + 4n
            assert eo.wr == {p0o + k for k in range(4 * len(wo))} and en.wr == {p0n + k for k in range(4 * len(wn))}
            assert en.x[0] == p0n + 4 * len(wn) and eo.x[0] == p0o + 4 * len(wo)
            # w3 (литерал PROT для 0x1c950) цел; x1,x2,x4..x6, x16+, sp, x30 не изменены; клоберы p1t не шире p1r
            assert en.x[3] == 0x70df0001 and eo.x[3] == 0x70df0001
            assert cn <= {0, 7, 8, 9, 10, 11, 12, 15} and cn <= co, (tag, sorted(cn), sorted(co))
            assert en.x[7] == H and eo.x[7] == H and en.sp == eo.sp and en.x[30] == 0xdead
            assert all(en.x[r] == bn[r] for r in (1, 2, 3, 4, 5, 6) + tuple(range(16, 31)))
            if rows is not None: rows.append((t1378 != 0, ttbr, len(wo), len(wn), sorted(cn), sorted(co)))
    rnd = random.Random(2026)
    for _ in range(600):
        t1378 = rnd.choice((0, rnd.getrandbits(64) | 1)); ttbr = rnd.getrandbits(64)
        reg = rnd.getrandbits(18); t70 = rnd.getrandbits(64); start = rnd.randrange(0, 0x3000)
        wo, eo, *_a = run_emitter(orig, t1378, ttbr, start=start, reg_val=reg, t1370=t70)
        wn, en, p0n, *_b = run_emitter(new, t1378, ttbr, start=start, reg_val=reg, t1370=t70)
        assert wo == expected_p1r(ttbr, t1378, t1370=t70, reg=reg), (tag, 'p1r', hex(ttbr))
        assert wn == expected_p1t(ttbr, t1378, t1370=t70, reg=reg), (tag, 'p1t', hex(ttbr))
        assert en.wr == {p0n + k for k in range(4 * len(wn))} and en.x[0] == p0n + 4 * len(wn) and en.x[3] == 0x70df0001
    return True

def chunk_check(orig, new, tag):
    """0x1c8b8..0x1c978 (PROT0, WFI, эмиттер, PROT1) + резерв 0x1c6ec..0x1c714: эмиссия == резерв в обеих ветках."""
    res = {}
    for t1378 in (0, T1378):
        for ttbr in (0xb2d4a000, 0x999da000, 0xe1e70000, 0x1_3e4ab000):
            wo, eo, p0o = run_chunk(orig, t1378, ttbr); wn, en, p0n = run_chunk(new, t1378, ttbr)
            assert wo == PROT0 + expected_p1r(ttbr, t1378) + PROT1, (tag, 'p1r', [hex(x) for x in wo])
            assert wn == PROT0 + expected_p1t(ttbr, t1378) + PROT1, (tag, 'p1t', [hex(x) for x in wn])
            # порядок из постановки, побуквенно
            lit = [0x70df0001, 0x00000000, 0x70268000,                    # PROT0, WFI (вызывающий 0x1bfe0)
                   0x70138000,                                            # CP_WAIT_FOR_ME (новое)
                   0x70d38003, ttbr & 0xffffffff, (ttbr >> 32) & 0xffffffff, 0x00000000,   # SMMU_TABLE_UPDATE (3 слова данных)
                   0x70138000,                                            # CP_WAIT_FOR_ME (было в p1r)
                   0x70268000,                                            # CP_WAIT_FOR_IDLE (новое)
                   0x70438003, 0x00040000, 0x00000000, 0x00000000,        # CP_SET_DRAW_STATE disable-all (новое)
                   0x70460001, 0x00000031] + \
                  ([0x703e8003, 0x4002a008, 0x00022000, 0x00000080] if t1378 else []) + [0x70df0001, 0x00000001]
            assert wn == lit, (tag, 'literal order')
            ro, _ = run_reserve(orig, t1378); rn, _ = run_reserve(new, t1378)
            assert ro - 0x1f == len(wo) and rn - 0x1f == len(wn), (tag, t1378, ro - 0x1f, len(wo), rn - 0x1f, len(wn))   # резерв = эмиссия
            assert len(wn) == len(wo) + 6 == (18 if t1378 == 0 else 22)
            rw = lambda e: {a for a in e.wr if RING <= a < RING + 0x1000000}
            assert rw(en) == {p0n + k for k in range(4 * len(wn))} and rw(eo) == {p0o + k for k in range(4 * len(wo))}
            assert (en.wr - rw(en)) == (eo.wr - rw(eo)) and all(en.mem[a] == eo.mem[a] for a in en.wr - rw(en)), tag
            assert en.x[0] - p0n == 4 * len(wn) and eo.x[0] - p0o == 4 * len(wo)
            res[(t1378 != 0, ttbr)] = (len(wo), len(wn), ro - 0x1f, rn - 0x1f, wo, wn)
    return res

# ---------------- бюджет 0x2b8b98 (на словах файла) ----------------
BUDGET_WORDS = [0xf81f0ff3, 0xa9bf7bfd, 0x910003fd, 0x52800021, 0xaa0003f3, 0x52800024, 0x97f591f8, 0x2a0003e5, 0x97f59316, 0x2a0003e6,
                0x97f59316, 0x2a0003e7, 0x97f594aa, 0x2a0003ef, 0xaa1303e0, 0x97f594f3, 0x2a0003ee, 0x97f5952d, 0x2a0003ed, 0x97f5948f,
                0x2a0003ec, 0xaa1303e0, 0x97f591ee, 0x5288000b, 0x35000042, 0xd43e0080, 0x1ac2096b, 0x4b0c0168, 0x4b0d0109, 0x4b0e012a,
                0x4b0f014b, 0x4b070168, 0x4b060109, 0x4b05012a, 0x4b00014b, 0x97f592fb, 0x2a0003ea, 0x4b0a016c, 0x97f591d8, 0x0b0a000a,
                0x3500004a, 0xd43e0080, 0x1aca0988, 0x11000509, 0xb9028a69, 0x51000529, 0x713ff93f, 0x54000129]   # 0x2b8b98..0x2b8c54
BUD_OK, BUD_ERR = 0x2b8c78, 0x2b8c58          # mov w0,w4 (w4=1, успех) ; mov w5,#0x3da (лог 0x2c1c, w0=0 - отказ инициализации)
H1080 = {0: 0x1007fff0, 1: 0x146bfff0}         # живые [H+0x1080]: E1cx (бит 26 = 0) / E1cv..E1dd (бит 26 = 1, Preemption)
def run_budget(img, R, bit26, b1b60, t1378):
    """0x2b8b98 целиком (x0=H, w2=[H+0x280]=R, как 0x2b5e64..0x2b5e6c): (успех?, [H+0x288])."""
    e = mk(img, t1378, 0)
    e.poke(H + 0x1080, 8, H1080[bit26]); e.poke(H + 0x1b60, 4, b1b60); e.poke(H + 0x288, 4, 0xdeadbeef)
    e.x[0] = H; e.x[2] = R; e.x[30] = 0xdead
    r = e.run(BUDGET_FN, stops=(BUD_OK, BUD_ERR))
    return r == BUD_OK, e.rd(H + 0x288, 4)
def run_tail_len(img, w1, bit26, b1b60):
    """0x1d3a8 (длина хвоста батча): x0=H, w1."""
    e = mk(img, 0, 0); e.poke(H + 0x1080, 8, H1080[bit26]); e.poke(H + 0x1b60, 4, b1b60)
    e.x[0] = H; e.x[1] = w1; e.x[30] = 0xdead
    assert e.run(0x1d3a8) == ('ret', 0xdead)
    return e.x[0] & 0xffffffff
def leaf_w1(img, entry, w1):
    e = mk(img, 0, 0); e.x[0] = H; e.x[1] = w1; e.x[30] = 0xdead
    assert e.run(entry) == ('ret', 0xdead)
    return e.x[0] & 0xffffffff
_LEAF_CACHE = {}
def budget_formula(img, R, T, t1378):
    """[H+0x288] = (0x4000/R - (2 + 12 + D + 3 + 23 + 4 + 12 + T) - 4) / (12 + 4) + 1 (беззнаково, 32 бит) - по значениям листов файла."""
    M = 0xffffffff
    key = (id(img), t1378 != 0)                                         # кэш на время одного прохода (очищается перед сканом)
    if key not in _LEAF_CACHE:
        _LEAF_CACHE[key] = (run_leaf(img, 0x1de20), run_leaf(img, 0x1e090), run_leaf(img, 0x1de70), run_leaf(img, 0x1d818), run_leaf(img, 0x1d810),
                            leaf_w1(img, 0x1d390, 1), run_leaf(img, D_FN, t1378))
    p1, tlb, p0, d818, d810, d390, D = _LEAF_CACHE[key]
    num = (0x4000 // R - p1 - tlb - D - p0 - d818 - d810 - d390 - T - d810) & M
    v = (num // (d390 + d810) + 1) & M
    return (v - 1) & M <= 0xffe, v
def switch_margins(img):
    """запас «17 + D - вся ветка смены корня (PROT0..PROT1)» по парам (ветка при инициализации бюджета -> D, ветка при отправке)."""
    fixed = run_leaf(img, 0x1de20) + run_leaf(img, 0x1e090) + run_leaf(img, 0x1de70)
    out = {}
    for di in (0, 1):
        D = run_leaf(img, D_FN, T1378 if di else 0)
        for br in (0, 1):
            out[(di, br)] = fixed + D - len(run_chunk(img, T1378 if br else 0, 0xb2d4a000)[0])
    return out
def budget_margin_check(orig, new, tag):
    mo, mn = switch_margins(orig), switch_margins(new)
    for k in mo: assert mn[k] >= mo[k], (tag, 'budget margin p1t < p1r', k, mn[k], mo[k])
    return mo, mn

# ---------------- CFG ----------------
FN_LO, FN_HI = 0x1bfe0, 0x1ccf0                   # 0x1bfe0 (отправка батча): код до литералов 0x1ccf0
RC, ROOT_SAME, ROOT_DIFF = 0x1c62c, 0x1c660, 0x1c6f8   # проверка корня; str wzr,[sp,#0x10]; str w8(=1),[sp,#0x10]
REGION_HI = 0x1c918                                    # bl эмиттера
SP18_STORE, SP18_LOAD = 0x1c774, 0x1cb8c               # str w22,[sp,#0x18] ; ldr w3,[sp,#0x18] -> 0x1d3e0 (маркер)
def build_cfg(img):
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
    return succ, text
def reach(succ, start, blocked=()):
    seen = set(); st = [start]
    while st:
        n = st.pop()
        if n in seen or n in blocked or n not in succ: continue
        seen.add(n); st += succ[n]
    return seen
def sp_stores(text, lo_off, hi_off):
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
def cfg_checks(img, tag):
    succ, text = build_cfg(img)
    ext = [(a, t) for a, ts in succ.items() for t in ts if not (FN_LO <= t < FN_HI)]
    assert not ext, 'edges leave the function: %s' % ext
    R = reach(succ, FN_LO)
    assert CHUNK_LO in R and CALL_SITE in R and RC in R
    assert CHUNK_LO not in reach(succ, FN_LO, {RC}) and CALL_SITE not in reach(succ, FN_LO, {RC}), 'path to switch chunk bypasses 0x1c62c'
    assert CHUNK_LO not in reach(succ, RC, {ROOT_SAME, ROOT_DIFF}), 'path 0x1c62c -> chunk bypasses both [sp+0x10] stores'
    into = [(a, t) for a, ts in succ.items() if not (RC <= a < REGION_HI) for t in ts if RC < t <= REGION_HI]
    assert not into, 'branch from outside into 0x1c630..0x1c918: %s' % into
    back = [(a, t) for a, ts in succ.items() if RC <= a <= REGION_HI for t in ts if t < a and t >= 0x1c000]
    assert not back, 'backward edge in region: %s' % back
    straight = [r for r in range(0x1c6ec, 0x1c714, 4) if succ[r] != [r + 4]]
    assert not straight, 'branch inside reserve block 0x1c6ec..0x1c714'
    s10, s1c, s18 = sp_stores(text, 0x10, 0x14), sp_stores(text, 0x1c, 0x20), sp_stores(text, 0x18, 0x1c)
    assert s10 == [0x1c020, 0x1c190, ROOT_SAME, ROOT_DIFF], [hex(x) for x in s10]
    assert s1c == [0x1c038, 0x1c0a8, 0x1c0c0, 0x1c668, 0x1c67c, 0x1c700], [hex(x) for x in s1c]
    taken = sorted(set(int(re.search(r'#(0x[0-9a-f]+|\d+)$', t).group(1), 0) for t in text.values() if re.match(r'add x\d+, sp, #', t)))
    assert min(taken) > 0x1f, taken
    outside = [(a, t, k) for a, t, k in refs_into(img, FN_LO + 4, FN_HI) if not (FN_LO <= a < FN_HI)]
    assert not outside, 'jumps into function interior from outside: %s' % outside
    # ident: [sp+0x18] пишется только 0x1c07c/0x1c188/0x1c2f0/0x1c774; от 0x1c774 до 0x1cb8c (ldr w3 -> маркер 0x1d3e0) других записей нет
    assert s18 == [0x1c07c, 0x1c188, 0x1c2f0, SP18_STORE], [hex(x) for x in s18]
    assert text[SP18_STORE] == 'str w22, [sp, #0x18]' and text[SP18_LOAD] == 'ldr w3, [sp, #0x18]' and text[0x1cba4] == 'bl #0x14001d3e0'
    R774 = reach(succ, SP18_STORE + 4)
    assert SP18_LOAD in R774 and not ({0x1c07c, 0x1c188, 0x1c2f0, SP18_STORE} & R774), 'another [sp+0x18] store reachable after 0x1c774'
    assert SP18_LOAD not in reach(succ, ROOT_DIFF, {SP18_STORE}), 'switch path reaches 0x1cb8c bypassing 0x1c774'
    assert [r for r in range(0x1c714, 0x1c774, 4) if text.get(r, '').startswith(('add w22', 'sub w22', 'mov w22', 'csel w22', 'ldr w22'))] == [0x1c76c]
    return ('%s: функция 0x%x..0x%x без br; все пути к 0x1c8b8/0x1c918 через 0x1c62c, далее через 0x1c660 ИЛИ 0x1c6f8; обратных рёбер в 0x1c62c..0x1c918 нет; '
            'записи [sp+0x10]: %s; [sp+0x1c]: %s; [sp+0x18]: %s (после 0x1c774 до 0x1cb8c других нет; 0x1c6f8 -> 0x1cb8c только через 0x1c774; '
            'между 0x1c714 и 0x1c774 w22 меняет только csel @0x1c76c = Preemption +8); блок 0x1c6ec..0x1c714 без ветвлений; извне в тело функции не прыгает никто' %
            (tag, FN_LO, FN_HI, ' '.join('0x%x' % x for x in s10), ' '.join('0x%x' % x for x in s1c), ' '.join('0x%x' % x for x in s18)))

def listing(b, lo, hi, other=None):
    lines = []
    for rva in range(lo, hi, 4):
        w = word(b, rva)
        mark = '   <-- CHANGED' if other is not None and word(other, rva) != w else ''
        lines.append('0x%x  dd=%08x  file=%s  %s%s' % (rva, w, struct.pack('<I', w).hex(), dec(w, rva) if w else 'udf #0 (zero word)', mark))
    return lines
def patched(img, words):
    b = bytearray(img)
    for r, w in words.items(): struct.pack_into('<I', b, foff(img, r)[1], w)
    return bytes(b)


here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, '..', 'p1r', 'qcdxkm8250-s4a-p1r.unsigned.sys')
dst = os.path.join(here, 'qcdxkm8250-s4a-p1t.unsigned.sys')
g = open(src, 'rb').read()
assert hashlib.sha1(g).hexdigest() == IN_SHA1, 'input sha1 mismatch'
c, ck = pe_checksum(g); st = struct.unpack_from('<I', g, ck)[0]
print('p1r stored checksum', hex(st), 'calc', hex(c)); assert st == c

# ---- старые слова ----
for k, w in enumerate(OLD_REGION):
    r = P_LO + 4 * k
    assert foff(g, r) == ('.text', r - 0x1a00) and word(g, r) == w, 'old region word mismatch at %x' % r
for k, w in enumerate(KEEP):
    r = K_LO + 4 * k
    assert foff(g, r) == ('.text', r - 0x1a00) and word(g, r) == w, 'p1r tail word mismatch at %x' % r
for r, w in list(OLD_RES.items()) + list(OLD_BUD.items()):
    assert foff(g, r) == ('.text', r - 0x1a00) and word(g, r) == w, 'old reserve/budget word mismatch at %x' % r
CONTEXT = {  # то, что обязано остаться как есть (кроме хвоста p1r выше)
    E_RET: 0xd65f03c0, E_LIT_SMMU: 0x70d38003, E_LIT_R2M: 0x703e8003, 0x1e090: 0x52800180, 0x1e094: 0xd65f03c0,
    0x1dfa0: 0xf949bc08, 0x1dfac: 0xf100011f, 0x1dfb0: 0x1a890140, 0x1dfb4: 0xd65f03c0,          # 0x1dfa0: ldr x8,[x0,#0x1378] ; cmp ; csel w0,w10,w9,eq ; ret
    0x1de20: 0x52800040, 0x1de24: 0xd65f03c0, 0x1de70: 0x52800060, 0x1de74: 0xd65f03c0,
    0x1d810: 0x52800080, 0x1d814: 0xd65f03c0, 0x1d818: 0x528002e0, 0x1d81c: 0xd65f03c0,          # 4 ; 23
    0x1d390: 0x7100003f, 0x1d394: 0x52800109, 0x1d398: 0x52800188, 0x1d39c: 0x1a880120, 0x1d3a0: 0xd65f03c0,   # w1==0 ? 8 : 12
    0x1d3a8: 0xf9484008, 0x1d3ac: 0xd35afd09, 0x1d3b0: 0x7200013f, 0x1d3b4: 0x7a421824,          # хвост 4/7/9 (бит 26 [H+0x1080])
    0x1c6ec: 0xf949bea9, 0x1c6f0: 0x52800028, 0x1c6f4: 0xb9009bff, 0x1c6f8: 0xb90013e8, 0x1c700: 0xb9001fe8,
    0x1c708: 0xa90aaff7, 0x1c70c: 0xf100013f, 0x1c710: 0x1a880156, 0x1c764: 0x110022c8, 0x1c76c: 0x1a8802d6, 0x1c774: 0xb9001bf6,
    0x1c6e4: 0x110046d6, 0x1c918: 0x940005a8, 0x1c910: 0x3400016a, 0x1c8bc: 0x18002203, 0x1c940: 0xf9496eab, 0x1c950: 0xb8295963,
    0x1cb8c: 0xb9401be3, 0x1cba4: 0x9400020f, 0x1d4d0: 0x2a034109, 0x1d4d8: 0x3216012c, 0x1d69c: 0x70108003, 0x1d808: 0x70c48006,
    0x2b5e64: 0xb94282a2, 0x2b5e68: 0xaa1503e0, 0x2b5e6c: 0x94000b4b,                              # w2=[H+0x280]; x0=H; bl 0x2b8b98 (единственный вызов)
    0x1c1b8: 0xb9428aa8, 0x1c2a0: 0xb9428aa2, 0x1c3d8: 0xb9428aa8, 0x2af420: 0xb9428808, 0x2b8ce4: 0xb9428808,   # читатели [H+0x288]
}
for r, w in CONTEXT.items(): assert word(g, r) == w, 'context mismatch at %x: %08x want %08x' % (r, word(g, r), w)
for k, w in enumerate(BUDGET_WORDS): assert word(g, BUDGET_FN + 4 * k) == w, 'budget word mismatch at %x' % (BUDGET_FN + 4 * k)
assert word(g, 0x1ccfc) == 0x70df0001 and word(g, 0x1cd00) == 0x70268000          # литералы PROT и WFI в вызывающем
print('old words: %d region + %d p1r tail kept + 2 reserve + 2 budget-D + %d context + %d budget-body words verified' % (len(OLD_REGION), len(KEEP), len(CONTEXT), len(BUDGET_WORDS)))

# ---- (1) ссылки на эмиттер, на 0x1dfa0 (D) и на 0x2b8b98 ----
LO, HI = E_ENTRY, 0x1e090
refs = refs_into(g, LO, HI)
exp_before = sorted([(CALL_SITE, E_ENTRY, 'b/bl'), (0x1dfc0, E_LIT_SMMU, 'ldr-literal'), (0x1e038, E_RET, 'bcond/cbz'), (0x1e03c, E_LIT_R2M, 'ldr-literal')])
assert refs == exp_before, refs
print('refs into 0x%x..0x%x (p1r): %s' % (LO, HI, ['0x%x->0x%x %s' % r for r in refs]))
refs_d = refs_into(g, D_FN, D_FN + 0x18); refs_b = refs_into(g, BUDGET_FN, BUDGET_FN + 4)
assert refs_d == [(BUDGET_CALL_D, D_FN, 'b/bl')], refs_d
assert refs_b == [(0x2b5e6c, BUDGET_FN, 'b/bl')], refs_b
assert not abs_ptr_into(g, 0x1dfa0, 0x1e0a0), abs_ptr_into(g, 0x1dfa0, 0x1e0a0)
assert not abs_ptr_into(g, BUDGET_FN, BUDGET_FN + 4)
print('refs into 0x1dfa0..0x1dfb8 (D): %s ; into 0x2b8b98: %s ; abs64 pointers: none' % (['0x%x->0x%x %s' % r for r in refs_d], ['0x%x->0x%x %s' % r for r in refs_b]))
rl = reloc_hits(g)
for t, a in rl:
    assert not (D_FN - 8 <= a < E_RET + 16 or RES_ADD_A - 8 <= a <= RES_ADD_B + 8), 'reloc near patch %x' % a
pf = pdata_func(g, E_ENTRY); assert pf is None or not (pf[0] <= E_RET and E_ENTRY < pf[1]), 'emitter covered by .pdata %s' % (pf,)
pfd = pdata_func(g, D_FN); assert pfd is None or not (pfd[0] <= BUD_B and BUD_A < pfd[1]), '0x1dfa0 covered by .pdata %s' % (pfd,)
assert not [b_ for b_, u in pdata_entries(g) if D_FN <= b_ <= E_RET]
print('.pdata: nearest below 0x%x: %s (covers neither 0x1dfa0 nor emitter); no reloc entries near patched bytes' % (D_FN, '0x%x..0x%x' % pfd if pfd else None))

# ---- (2) регистры: статические записи ----
def written(words, lo):
    s = set(); flags = False
    for k, w in enumerate(words):
        names, i = regs_written(w, lo + 4 * k)
        for n in names:
            if n == 'nzcv': flags = True
            else: s.add(n)
    return s, flags
o1, f1 = written(OLD_REGION, P_LO); n1, f2 = written(NEW_PRE, P_LO); t1, f3 = written(KEEP, K_LO)
O = o1 | t1; N = n1 | t1
assert not (f1 or f2 or f3), 'flags written'
assert N <= O, sorted(N - O)
for forbid in ('x1', 'x2', 'x3', 'x4', 'x5', 'x6', 'sp', 'x29', 'x30', 'x16', 'x17', 'x18') + tuple('x%d' % k for k in range(19, 29)):
    assert forbid not in N, forbid
srt = lambda S: sorted(S, key=lambda s: int(s[1:]) if s[1:].isdigit() else 99)
print('clobbers: p1r %s ; p1t %s ; p1t-subset-of-p1r OK; x1..x6 not written; no flags' % (srt(O), srt(N)))

# ---- применение ----
PATCH = {}
for k, w in enumerate(NEW_PRE): PATCH[P_LO + 4 * k] = (OLD_REGION[k], w)
for r in (RES_ADD_A, RES_ADD_B): PATCH[r] = (OLD_RES[r], NEW_RES[r])
for r in (BUD_A, BUD_B): PATCH[r] = (OLD_BUD[r], NEW_BUD[r])
h = bytearray(g)
for r, (o, n) in PATCH.items():
    assert foff(g, r) == ('.text', r - 0x1a00)
    struct.pack_into('<I', h, foff(g, r)[1], n)
c2, ck = pe_checksum(bytes(h)); struct.pack_into('<I', h, ck, c2)
open(dst, 'wb').write(h)
sha = hashlib.sha1(h).hexdigest()
print('p1t sha1', sha, 'size', len(h), 'checksum', hex(st), '->', hex(c2))

# ---- побайтный diff и перечитывание ----
diff = [i for i in range(len(h)) if h[i] != g[i]]
dwords = sorted(set(i & ~3 for i in diff))
exp_w = {ck} | {foff(g, r)[1] for r, (o, n) in PATCH.items() if o != n}
same = sorted(r for r, (o, n) in PATCH.items() if o == n)
assert set(dwords) == exp_w, ('unexpected diff set', [hex(x) for x in sorted(set(dwords) ^ exp_w)])
assert all(ck <= i < ck + 4 for i in diff if i < 0x400), 'header changed beyond checksum'
assert len(h) == len(g)
print('byte diff: %d bytes in %d dwords (1 checksum + %d code words; slots %d, unchanged-by-value %s): file offsets %s' % (
    len(diff), len(dwords), len(dwords) - 1, len(PATCH), ' '.join('0x%x' % r for r in same), ' '.join(hex(x) for x in dwords if x != ck)))
r_ = open(dst, 'rb').read(); assert hashlib.sha1(r_).hexdigest() == sha
cc, _ = pe_checksum(r_); assert struct.unpack_from('<I', r_, ck)[0] == cc
assert sections(r_) == sections(g), 'section headers changed'
for nm in ('.reloc', '.pdata', '.rdata', '.data', 'PAGE', 'PAGEDATA', 'INIT', '.rsrc', 'DxKmdAto'):
    s = [x for x in sections(g) if x[0] == nm][0]
    assert r_[s[5]:s[5] + s[4]] == g[s[5]:s[5] + s[4]], nm + ' changed'
tx = [x for x in sections(g) if x[0] == '.text'][0]
assert all(tx[5] <= i < tx[5] + tx[4] or ck <= i < ck + 4 for i in diff), 'diff outside .text/checksum'
for k, w in enumerate(KEEP): assert word(r_, K_LO + 4 * k) == w, 'p1r tail changed at %x' % (K_LO + 4 * k)
for r, w in CONTEXT.items(): assert word(r_, r) == w, 'context changed at %x' % r
for k, w in enumerate(BUDGET_WORDS): assert word(r_, BUDGET_FN + 4 * k) == w
for k, w in enumerate(NEW_PRE): assert word(r_, P_LO + 4 * k) == w
for r, w in list(NEW_RES.items()) + list(NEW_BUD.items()): assert word(r_, r) == w
refs2 = refs_into(r_, LO, HI)
exp_after = sorted([(CALL_SITE, E_ENTRY, 'b/bl'), (P_LO + 4 * 5, E_LIT_SMMU, 'ldr-literal'), (0x1e038, E_RET, 'bcond/cbz'), (0x1e03c, E_LIT_R2M, 'ldr-literal')])
assert refs2 == exp_after and P_LO + 4 * 5 == 0x1dfcc, refs2
assert refs_into(r_, D_FN, D_FN + 0x18) == refs_d and refs_into(r_, BUDGET_FN, BUDGET_FN + 4) == refs_b
assert not abs_ptr_into(r_, 0x1dfa0, 0x1e0a0)
print('re-read from disk OK; checksum valid; section headers identical; .reloc/.pdata/.rdata/.data/PAGE/PAGEDATA/INIT/.rsrc/DxKmdAto byte-identical; '
      'diff only in .text (+checksum); p1r tail 0x1e020..0x1e080, ret, both literals, 0x1dfa0/0x1dfac..0x1dfb4, budget body untouched; refs after: %s' % (['0x%x->0x%x %s' % r for r in refs2],))

# ---- (3) CFG ----
for _img, _tag in ((g, 'p1r'), (r_, 'p1t')): print(cfg_checks(_img, _tag))

# ---- (3b) вызывающий после bl 0x1c918: не читает x7/x11/x13/x14/x15 до перезаписи ----
def caller_tainted_reads(img, taint, start=CALL_SITE + 4):
    def norm(n): return 'x' + n[1:] if n and n[0] in 'wx' and n[1:].isdigit() else n
    succ, text = build_cfg(img)
    seen = {}; work = [(start, frozenset(taint))]; hits = []
    while work:
        pc, t = work.pop()
        assert FN_LO <= pc < FN_HI, hex(pc)
        if pc in seen and t <= seen[pc]: continue
        t = seen[pc] = seen.get(pc, frozenset()) | t
        i = list(md.disasm(struct.pack('<I', word(img, pc)), IB + pc))[0]
        rd, wr = i.regs_access()
        rd = {norm(i.reg_name(x)) for x in rd}; wr = {norm(i.reg_name(x)) for x in wr}
        if rd & t: hits.append((pc, sorted(rd & t)))
        nt = t - wr
        if i.mnemonic in ('bl', 'blr'): nt -= {'x%d' % k for k in range(19)} | {'x30'}
        if nt:
            for s in succ[pc]: work.append((s, frozenset(nt)))
    return sorted(set((p, tuple(r)) for p, r in hits)), len(seen)
for _img, _tag in ((g, 'p1r'), (r_, 'p1t')):
    hits, nvis = caller_tainted_reads(_img, {'x7', 'x8', 'x9', 'x10', 'x11', 'x12', 'x13', 'x14', 'x15'})
    assert not hits, (_tag, [(hex(p), r) for p, r in hits])
    pos, _ = caller_tainted_reads(_img, {'x0'})
    assert [p for p, r in pos][:2] == [0x1c944, 0x1c948], [(hex(p), r) for p, r in pos]
print('caller after bl 0x1c918: x7..x15 never read before redefinition (%d instructions on all paths to next call/ret); positive control: x0 read at 0x1c944/0x1c948' % nvis)

# ---- (4) эмуляция слов готового файла ----
rows = []
selftest(g, r_, 'p1r->p1t', rows)
res = chunk_check(g, r_, 'p1r->p1t')
print('emulation: emitter (14 table cases + 600 random) and chunk 0x1c8b8..0x1c978 + reserve 0x1c6ec..0x1c714 OK: emission == reserve == 18/22 (p1r 12/16)')

# ---- (5) бюджет 0x2b8b98 ----
BUD = {0x2b8bc8: 0x1de70, 0x2b8bd4: 0x1dfa0, 0x2b8bdc: 0x1e090, 0x2b8be4: 0x1de20, 0x2b8bf0: 0x1d3a8, 0x2b8bb8: 0x1d810, 0x2b8bc0: 0x1d818, 0x2b8bb0: 0x1d390, 0x2b8c24: 0x1d810, 0x2b8c30: 0x1d390}
for site, tgt in BUD.items():
    for img in (g, r_): assert pcrel_target(site, word(img, site)) == (tgt, 'b/bl'), hex(site)
leaf_regs = set()
for lo_, hi_ in ((0x1d390, 0x1d3a4), (0x1d3a8, 0x1d3dc), (0x1d810, 0x1d820), (0x1de70, 0x1de78), (0x1dfa0, 0x1dfb8), (0x1e090, 0x1e098), (0x1de20, 0x1de28)):
    for r in range(lo_, hi_, 4):
        nm_, i_ = regs_written(word(r_, r), r)
        if i_.mnemonic in ('cmp', 'cmn', 'tst'): nm_ = {x for x in nm_ if x == 'nzcv'}   # capstone числит операнд cmp/tst записываемым (это subs/ands wzr)
        leaf_regs |= nm_
assert not ({'x1', 'x2', 'x19'} & leaf_regs), sorted(leaf_regs)      # w1=1 и w2=R доживают до 0x2b8c00/0x2b8c30 (и эмуляция 0x2b8b98 ниже это подтверждает)
Dg = (run_leaf(g, D_FN, 0), run_leaf(g, D_FN, T1378)); Dn = (run_leaf(r_, D_FN, 0), run_leaf(r_, D_FN, T1378))
assert Dg == (4, 8) and Dn == (10, 14), (Dg, Dn)
v_p1, v_tlb, v_p0 = run_leaf(r_, 0x1de20), run_leaf(r_, 0x1e090), run_leaf(r_, 0x1de70)
assert (v_p1, v_tlb, v_p0) == (2, 12, 3)
TAILS = {(b26, b60): run_tail_len(r_, 1, b26, b60) for b26 in (0, 1) for b60 in (0, 1)}
assert TAILS == {(0, 0): 4, (0, 1): 7, (1, 0): 9, (1, 1): 9}, TAILS
mo, mn = budget_margin_check(g, r_, 'p1t')
assert mo == mn == {(0, 0): 9, (0, 1): 5, (1, 0): 13, (1, 1): 9}, (mo, mn)
assert all(Dn[i] - Dg[i] == 6 for i in (0, 1)) and all(res[(br, 0xb2d4a000)][1] - res[(br, 0xb2d4a000)][0] == 6 for br in (False, True))
m_noD = switch_margins(patched(r_, OLD_BUD))
print('budget D (0x1dfa0): p1r %d/%d -> p1t %d/%d; switch share 2+12+D+3 = %d/%d; margins (D at init, branch at submit) p1r %s == p1t %s; p1t without D change would be %s' % (
    Dg[0], Dg[1], Dn[0], Dn[1], 17 + Dn[0], 17 + Dn[1], mo, mn, m_noD))
BT = []                                        # таблица [H+0x288] (эмуляция 0x2b8b98 целиком, слова файлов) + сверка с формулой
for R in (1, 2, 4, 8, 16):
    for b26 in (1, 0):
        for b60 in (0, 1):
            if b26 and b60: continue           # при бите 26 хвост 9 независимо от [H+0x1b60]
            for t1378 in (T1378, 0):
                ok_o, vo = run_budget(g, R, b26, b60, t1378); ok_n, vn = run_budget(r_, R, b26, b60, t1378)
                T = TAILS[(b26, b60)]
                assert (ok_o, vo) == budget_formula(g, R, T, t1378) and (ok_n, vn) == budget_formula(r_, R, T, t1378), (R, b26, b60, t1378)
                assert ok_o and ok_n and 0 <= vo - vn <= 1, (R, b26, b60, t1378, vo, vn)
                BT.append((R, b26, b60, t1378 != 0, T, vo, vn))
for R in (190, 196, 197, 198, 205, 212, 213, 220):  # граница ухода в ветку ошибки 0x2c1c (сверка формулы с эмуляцией)
    for b26, b60, t1378 in ((1, 0, T1378), (0, 1, 0), (0, 0, 0)):
        T = TAILS[(b26, b60)]
        assert run_budget(g, R, b26, b60, t1378) == budget_formula(g, R, T, t1378) and run_budget(r_, R, b26, b60, t1378) == budget_formula(r_, R, T, t1378), (R, b26)
newly_bad = {}
_LEAF_CACHE.clear()
for R in range(1, 0x4001):
    for (b26, b60), T in TAILS.items():
        for t1378 in (0, T1378):
            ok_o, vo = budget_formula(g, R, T, t1378); ok_n, vn = budget_formula(r_, R, T, t1378)
            if ok_o and ok_n: assert 0 <= vo - vn <= 1, (R, T, vo, vn)
            if ok_o and not ok_n: newly_bad.setdefault((T, t1378 != 0), []).append(R)
            assert not (ok_n and not ok_o)
nb = {k: (min(v), max(v)) for k, v in newly_bad.items()}
assert all(lo_ >= 190 for lo_, hi_ in nb.values()), nb
ndiff = sum(1 for x in BT if x[5] != x[6])
print('[H+0x288] (emulated 0x2b8b98 == formula): %d table cases, %d of them -1, none +; error branch 0x2c1c newly reached only for [H+0x280] in %s (там 0x4000/[H+0x280] < 60+D+T <= 83 слов; при [H+0x280] 1..189 - нигде)' % (len(BT), ndiff, nb))

# ---- (6) ident батча: маркер хвоста 0x1d3e0 и заголовок CP_NOP 0x1d6a8 (эмуляция кода файла) ----
for img in (g, r_):
    assert run_marker(img, 93, 1) == [0x70108003, 0x005d0401] and run_marker(img, 93, 4) == [0x70108003, 0x005d0404]   # E1da (p1q)
    assert run_marker(img, 80, 4) == [0x70108003, 0x00500404] and run_marker(img, 96, 1) == [0x70108003, 0x00600401]   # E1da / E1dc (p1r)
    assert run_marker(img, 99, 1) == [0x70108003, 0x00630401]                                                           # E1dd (p1s, ident 0x0063xxxx)
    for tot, hdr in ((93, 0x70108055), (96, 0x70100058), (80, 0x70108048)):                                              # E1da / E1db / без смены
        wds = run_d6a8(img, tot, w3=0); assert wds[0] == 0x70c48006 and wds[7] == hdr, (tot, ['%08x' % x for x in wds])
IDENT = {}
for br in (True, False):
    tot = 80 + res[(br, 0xb2d4a000)][1]
    IDENT[br] = (tot, run_marker(r_, tot, 1)[1], run_marker(r_, tot, 4)[1], run_d6a8(r_, tot, w3=0)[7])
    assert IDENT[br][3] == pkt7(0x10, tot - 8)
assert IDENT[True] == (102, 0x00660401, 0x00660404, 0x7010005e), ['%x' % x for x in IDENT[True]]
assert IDENT[False] == (98, 0x00620401, 0x00620404, 0x7010805a), ['%x' % x for x in IDENT[False]]
print('ident (base 80 = live config, bit 26 [H+0x1080] = 1, includes +8 @0x1c764): [H+0x1378]!=0: %d words, marker %08x/%08x, NOP@+7 %08x ; ==0: %d words, marker %08x/%08x, NOP@+7 %08x' % (
    IDENT[True] + IDENT[False]))

# ---- (7) отрицательные контроли (только в памяти; файлы не пишутся) ----
def must_fail(name, fn):
    try: fn()
    except AssertionError as ex: return '%s: FAIL as expected (%s)' % (name, str(ex)[:100].replace('\n', ' '))
    raise SystemExit('NEGATIVE CONTROL DID NOT FAIL: ' + name)
def full(img): selftest(g, img, 'nc'); chunk_check(g, img, 'nc'); budget_margin_check(g, img, 'nc')
def with_pre(wv): return patched(r_, {P_LO + 4 * k: w for k, w in enumerate(wv)})
def with_full_emitter(order, tail_items):
    wv, tv, kv = pre_variant(order=order, hi=E_RET, tail_items=tail_items); check_text(wv, tv, P_LO)
    return patched(r_, {P_LO + 4 * k: w for k, w in enumerate(wv)}), kv
# позитивный контроль генератора всего эмиттера (им строятся NC9): штатный порядок через него проходит все проверки
pc_img, pc_k = with_full_emitter(PROD_ORDER, ('event', 'r2m'))
full(pc_img)
NC = ['PC1 генератор всего эмиттера 0x1dfb8..0x1e080 (%d инструкций), штатный порядок: все проверки пройдены (позитивный контроль для NC9)' % pc_k]
NC.append(must_fail('NC1 эмиттер p1t, резерв p1r (+0xc/+0x10)', lambda: chunk_check(g, patched(r_, OLD_RES), 'nc1')))
NC.append(must_fail('NC2 резерв только A (+0x12/+0x10)', lambda: chunk_check(g, patched(r_, {RES_ADD_B: OLD_RES[RES_ADD_B]}), 'nc2')))
NC.append(must_fail('NC3 резерв только B (+0xc/+0x16)', lambda: chunk_check(g, patched(r_, {RES_ADD_A: OLD_RES[RES_ADD_A]}), 'nc3')))
NC.append(must_fail('NC4 D бюджета не поднят (4/8)', lambda: budget_margin_check(g, patched(r_, OLD_BUD), 'nc4')))
NC.append(must_fail('NC5 поднят только 0x1dfa4 (10/8)', lambda: budget_margin_check(g, patched(r_, {BUD_B: OLD_BUD[BUD_B]}), 'nc5')))
NC.append(must_fail('NC6 поднят только 0x1dfa8 (4/14)', lambda: budget_margin_check(g, patched(r_, {BUD_A: OLD_BUD[BUD_A]}), 'nc6')))
img9, _ = with_full_emitter(('wfm', 'smmu', 'wfm2', 'wfi'), ('event', 'sds', 'r2m'))
for nm, kw in (('NC7 нет первого WFM (до SMMU)', dict(order=('smmu', 'wfm2', 'wfi', 'sds'))),
               ('NC8 WFI перед вторым WFM', dict(order=('wfm', 'smmu', 'wfi', 'wfm2', 'sds'))),
               ('NC9 SET_DRAW_STATE после EVENT_WRITE (генератор всего эмиттера)', None),
               ('NC10 SET_DRAW_STATE 0x00040001 вместо 0x00040000', dict(sds_val=0x00040001))):
    if kw is None: NC.append(must_fail(nm, lambda: full(img9))); continue
    wv, tv, kv = pre_variant(**kw); check_text(wv, tv, P_LO)
    NC.append(must_fail(nm, lambda wv=wv: full(with_pre(wv))))
bad = list(NEW_PRE); bad[16] ^= 0x20
NC.append(must_fail('NC11 искажённое слово (capstone != текст)', lambda: check_text(bad, NEW_TEXT, P_LO)))
NC.append(must_fail('NC12 p1r без правки (эталон p1t)', lambda: full(g)))
nop2 = list(NEW_PRE); assert nop2[11] == 0xb8004408; nop2[11] = NOP
NC.append(must_fail('NC13 пропущена запись второго WFM (str -> nop)', lambda: full(with_pre(nop2))))
for line in NC: print('  ' + line)
assert hashlib.sha1(open(dst, 'rb').read()).hexdigest() == sha, 'output changed during negative controls'
print('negative controls: %d/%d failed as expected (+1 positive control); output sha1 re-checked after controls: %s' % (len(NC) - 1, len(NC) - 1, sha))

# ---- документы ----
outl = ['### base p1r sha1 %s' % IN_SHA1, '### out  qcdxkm8250-s4a-p1t.unsigned.sys sha1 %s' % sha,
        '### RVA = VA - 0x140000000; .text file = RVA - 0x1a00; dd=слово как покажет kd dd (little-endian), file=байты как в файле', '']
for title, lo, hi in (('reserve 0x1c6ec-0x1c718', 0x1c6ec, 0x1c718), ('budget D 0x1dfa0-0x1dfb8', 0x1dfa0, 0x1dfb8), ('emitter 0x1dfb8-0x1e098', 0x1dfb8, 0x1e098)):
    outl.append('== BEFORE (p1r) ' + title); outl += listing(g, lo, hi); outl.append('')
    outl.append('== AFTER (p1t) ' + title); outl += listing(r_, lo, hi, g); outl.append('')
outl.append('== kd acceptance (dd word order; .text, всегда резидентна)')
outl.append('dd qcdxkm8250+0x1c6fc L1 -> %08x   dd qcdxkm8250+0x1c704 L1 -> %08x' % (NEW_RES[RES_ADD_A], NEW_RES[RES_ADD_B]))
outl.append('dd qcdxkm8250+0x1dfa4 L2 -> %08x %08x' % (NEW_BUD[BUD_A], NEW_BUD[BUD_B]))
outl.append('dd qcdxkm8250+0x1dfb8 L1a -> ' + ' '.join('%08x' % w for w in NEW_PRE) + '    ; L1a = 26 слов (kd: радикс 16)')
outl.append('dd qcdxkm8250+0x1e020 L19 -> ' + ' '.join('%08x' % w for w in KEEP) + '    ; хвост p1r с 0x1e020 без изменений (25 слов)')
outl.append('dd qcdxkm8250+0x1e084 L3 -> d65f03c0 70d38003 703e8003')
open(os.path.join(here, 'disasm-before-after.txt'), 'w', encoding='utf-8').write('\n'.join(outl) + '\n')

tbl = ['# p1t: эмуляция слов готового файла (build_p1t.py; интерпретатор исполняет слова файла, без подстановок)', '',
       '## Эмиттер 0x1dfb8 (x0=H, x1=указатель кольца, x2=TTBR, x3=0x70df0001): слова кольца', '',
       '| [H+0x1378] | TTBR | слов p1r | слов p1t | p1r (слова кольца) | p1t (слова кольца) | клоберы p1t | клоберы p1r |', '|---|---|---|---|---|---|---|---|']
for t1378 in (0, T1378):
    ttbr = 0xb2d4a000
    wo = expected_p1r(ttbr, t1378); wn = expected_p1t(ttbr, t1378)
    cl = [x for x in rows if x[0] == (t1378 != 0) and x[1] == ttbr][0]
    tbl.append('| %s | 0x%x | %d | %d | %s | %s | %s | %s |' % ('!=0' if t1378 else '=0', ttbr, len(wo), len(wn), ' '.join('%08x' % x for x in wo), ' '.join('%08x' % x for x in wn),
                                                          ' '.join('x%d' % q for q in cl[4]), ' '.join('x%d' % q for q in cl[5])))
tbl += ['', '## Последовательность смены корня 0x1c8b8..0x1c978 и резерв 0x1c6ec..0x1c714 (w22 после, старт 0x1f)', '',
        '| [H+0x1378] | слов эмиссии p1r | резерв p1r (+) | слов эмиссии p1t | резерв p1t (+) |', '|---|---|---|---|---|']
for t1378 in (0, T1378):
    lo_, ln_, ro_, rn_, wo, wn = res[(t1378 != 0, 0xb2d4a000)]
    tbl.append('| %s | %d | %d | %d | %d |' % ('!=0' if t1378 else '=0', lo_, ro_, ln_, rn_))
for br in (True, False):
    lo_, ln_, ro_, rn_, wo, wn = res[(br, 0xb2d4a000)]
    tbl += ['', 'Кольцо p1t при [H+0x1378]%s, TTBR=0xb2d4a000 (%d слов = резерв):' % ('!=0' if br else '==0', ln_), '', '    ' + ' '.join('%08x' % x for x in wn)]
tbl += ['', '(PROT0 70df0001 0, WFI 70268000 | WFM 70138000 | SMMU 70d38003 lo hi 0 | WFM 70138000, WFI 70268000 | SET_DRAW_STATE 70438003 00040000 0 0 | EVENT 70460001 00000031 | [REG_TO_MEM 703e8003 ...] | PROT1 70df0001 1)', '',
        '## Бюджет 0x2b8b98: запас «2 + 12 + D + 3 - вся ветка смены корня» (D при инициализации бюджета, ветка при отправке)', '',
        '| D по [H+0x1378] при инициализации | ветка при отправке | p1r: D, ветка, запас | p1t: D, ветка, запас | p1t без правки D |', '|---|---|---|---|---|']
for di in (0, 1):
    for br in (0, 1):
        tbl.append('| %s | %s | %d, %d, %d | %d, %d, %d | %d |' % ('==0' if di == 0 else '!=0', '==0' if br == 0 else '!=0', Dg[di], res[(br == 1, 0xb2d4a000)][0], mo[(di, br)],
                                                             Dn[di], res[(br == 1, 0xb2d4a000)][1], mn[(di, br)], m_noD[(di, br)]))
tbl += ['', '## [H+0x288] (= максимум IB в батче), эмуляция 0x2b8b98 целиком на словах файлов (совпадает с формулой по листам)', '',
        '| [H+0x280] | бит 26 [H+0x1080] | [H+0x1b60] | [H+0x1378] | хвост 0x1d3a8 | p1r | p1t | разница |', '|---|---|---|---|---|---|---|---|']
for R, b26, b60, br, T, vo, vn in BT:
    tbl.append('| %d | %d | %s | %s | %d | %d | %d | %d |' % (R, b26, '—' if b26 else b60, '!=0' if br else '==0', T, vo, vn, vo - vn))
tbl += ['', 'Ветка ошибки 0x2c1c (отказ инициализации) впервые достигается у p1t, но не у p1r, только при [H+0x280] в диапазонах (хвост, [H+0x1378]!=0 -> R): ' +
        '; '.join('T=%d %s: %d..%d' % (k[0], '!=0' if k[1] else '==0', v[0], v[1]) for k, v in sorted(nb.items())), '',
        '## Ident батча со сменой корня (эмуляция 0x1d4a8..0x1d4ec и 0x1d6a8 на словах p1t; база 80 слов как в E1da/E1dc/E1dd - живой режим, бит 26 = 1)', '',
        '| ветка | слов батча | маркер после 70108003 (w1=1 / w1=4) | CP_NOP @+7 (0x1d6a8, w3=0) |', '|---|---|---|---|']
for br in (True, False):
    v = IDENT[br]
    tbl.append('| [H+0x1378]%s | %d | %08x / %08x | %08x |' % ('!=0' if br else '==0', v[0], v[1], v[2], v[3]))
tbl += ['', 'Проверка формул на известных словах колец: маркер 93/1 -> 005d0401, 93/4 -> 005d0404, 80/4 -> 00500404 (E1da, p1q), 96/1 -> 00600401 (E1dc, p1r), 99/1 -> 00630401 (E1dd, p1s); '
        'NOP 93 -> 70108055 (E1da), 96 -> 70100058 (E1db), 80 -> 70108048 - совпали (эмуляция кода и p1r, и p1t).', '',
        '## Отрицательные контроли (в памяти)', ''] + ['- ' + x for x in NC]
open(os.path.join(here, 'emulation-table.md'), 'w', encoding='utf-8').write('\n'.join(tbl) + '\n')
print('KD: dd qcdxkm8250+0x1c6fc L1 = %08x ; +0x1c704 L1 = %08x ; +0x1dfa4 L2 = %08x %08x ; +0x1dfb8 L1a = %s' % (
    NEW_RES[RES_ADD_A], NEW_RES[RES_ADD_B], NEW_BUD[BUD_A], NEW_BUD[BUD_B], ' '.join('%08x' % w for w in NEW_PRE)))
print('BUILD_P1T_OK sha1=%s' % sha)
