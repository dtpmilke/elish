#!/usr/bin/env python3
# gen_sm8250_fix.py — генератор патчей qcpep8250.sys: данные SM8150 -> SM8250 (такты, GDSC, PLL, базы CC, TLMM).
# Запуск: python3 -I gen_sm8250_fix.py [qcpep8250.orig.sys] [каталог_linux=/tmp/lnx_clk] [DSDT.aml SSDT.asl ...]
# Выход: sm8250_fix.json {"0xRVA": [dword, ...]} и sm8250_fix_report.txt рядом со скриптом.
# В железо ничего не пишет; файл драйвера только читается.
#
# ----- Формат структур в qcpep8250.orig.sys (статический реверс, Ghidra; адреса VA при ImageBase 0x140000000) -----
# Корень BSP тактов (0x140189850), разбирается FUN_1400f5d60 (MmMapIoSpaceEx регионов + перевод PA->VA в узлах):
#   +0x00 Region*  regions   +0x08 u32 nRegions        (0x14019e3e0, 7 шт.)
#   +0x10 Rail**   rails     +0x18 u32 nRails          (rail_cx / mmcx / ...)
#   +0x20 Clock*   clocks    +0x28 u32 nClocks         (0x14018ae00, 0x1ab шт., шаг 0x60)
#   +0x30 Domain** domains   +0x38 u32 nDomains        (0x14019a910, 0xb7 указателей)
#   +0x40 Source** sources   +0x48 u32 nSources        (0x1401993d0, 0x12 указателей)
#   +0x50 Div*     dividers  +0x58 u32 nDividers       (0 шт., шаг 0x20, адрес в +0x10)
#   +0x60 PwrDom*  powerdoms +0x68 u32 nPowerDomains   (0x14019c550, 0x27 шт., шаг 0x48)
# Region (0x18): +0 u64 PA, +8 u32 size, +0x10 u64* -> переменная с VA (MmMapIoSpaceEx). Адреса во всех узлах —
#   физические (PA) и переводятся в VA по таблице регионов при инициализации; PA вне регионов -> ошибка Clock_DriverInit.
# Clock (0x60): +0 char* name, +8 Domain*, +0x18 u64 CBCR PA, +0x20 u64 BCR PA (reset), +0x28 u64 vote-reg PA
#   (0 = голосования нет), +0x30 u32 vote mask, +0x38 ops (0x14019f8c0 branch), +0x40 u32 id/flags, +0x50 debug-mux*, +0x58 hash.
# Domain (RCG): +0 FreqEntry* table, +8 u32 n, +0x10 Rail*, +0x18 Source* текущий (по умолчанию XO), +0x20 u32 flags
#   (бит30 — DFS, бит10 — без голосования напряжения), +0x28 u64 CMD_RCGR PA, +0x30 ops (0x14019f840: ops[0]=FUN_1400ff7b0
#   CFG/M/N/D=+4/+8/+0xC/+0x10, UPDATE=CMD bit0), +0x40 текущая запись, +0x48/+0x4C refcnt, +0x50 текущий уровень rail.
# FreqEntry (0x38): +0 u32 Hz, +8 Source*, +0x10 u8 mux, +0x11 u8 div2x (CFG.SRC_DIV = div2x-1), +0x12 u16 M, +0x14 u16 N,
#   +0x16 u16 (0x00ff), +0x18 u32 уровень rail (vlvl), +0x20 HW-version фильтр (FUN_1400f9660), +0x30 PLLConfig*.
# Source (PLL): +0 name, +8 u32 flags (бит29 — не перепрограммировать, только голосовать), +0x10 PLLConfig* (шаг 0x40),
#   +0x18 u32 n, +0x20 Rail*, +0x28 u64 PLL base PA (MODE), +0x30 u64 vote-reg PA, +0x38 u32 vote mask,
#   +0x40 ops (0x14019f960 Trion/Lucid: OPMODE +0x38, MODE bit0/2, LOCK bit31, ACTIVE bit30), +0x48 u32 hal flags (бит0 — голосуемая).
# PowerDomain/GDSC (0x48): +0 name, +0x10 u64 GDSCR PA, +0x18 ops (0x14019f928), +0x38 Rail*.
# TLMM (FUN_140101558/140101af0/140101a88/140101c68/140101920): база PA movz x9 @RVA 0x101570 (0x03000000 = SM8150),
#   размер 0xDDC000 @0x101574/78, число пинов movz w9 @0x101580 (0xBE). Тайлы: u32[6] @RVA 0x16f858
#   {0, 0xD00000, 0x500000, 0x100000, 0x900000, 0xD1E000}; для пина p перебираются ненулевые элементы по порядку,
#   читается base+tile+p*0x1000+0x10 (GPIO_ID_STATUS) и берётся первый тайл с битом 0. Результат кешируется в BSS.
import json, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SYS = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'qcpep8250.orig.sys')
LNX = sys.argv[2] if len(sys.argv) > 2 else '/tmp/lnx_clk'
ACPI = sys.argv[3:] or [os.path.expanduser('~/Documents/xe/elish-acpi/elish-v7x-DSDT.aml'),
                        os.path.expanduser('~/Documents/xe/elish-acpi/elish-SSDT_BT.asl')]
IB = 0x140000000
BSP_ROOT = 0x140189850

d = open(SYS, 'rb').read()
pe = struct.unpack_from('<I', d, 0x3c)[0]
nsec = struct.unpack_from('<H', d, pe + 6)[0]; opt = struct.unpack_from('<H', d, pe + 20)[0]
secs = [struct.unpack_from('<8sIIII', d, pe + 24 + opt + 40 * i) for i in range(nsec)]

def foff(va):
    r = va - IB
    for nm, vs, sva, rs, ra in secs:
        if sva <= r < sva + rs:
            return ra + r - sva
    return None
def u8(va): return d[foff(va)]
def u16(va): return struct.unpack_from('<H', d, foff(va))[0]
def u32(va): return struct.unpack_from('<I', d, foff(va))[0]
def u64(va): return struct.unpack_from('<Q', d, foff(va))[0]
def cstr(va):
    if not va: return None
    o = foff(va)
    if o is None: return None
    return d[o:d.index(b'\0', o)].decode('latin1')

# релокации (DIR64)
rel = set()
rva_rel, sz_rel = struct.unpack_from('<II', d, pe + 24 + 0x70 + 5 * 8)
o = foff(IB + rva_rel); end = o + sz_rel
while o < end:
    page, bs = struct.unpack_from('<II', d, o)
    for k in range((bs - 8) // 2):
        e = struct.unpack_from('<H', d, o + 8 + 2 * k)[0]
        if e >> 12: rel.add(page + (e & 0xfff))
    o += bs

PATCH = {}          # rva -> dword
REPORT = []
WHY = {}
def rpt(*a): REPORT.append(' '.join(str(x) for x in a))
def put(va, val, why):
    rva = va - IB
    for r in rel:
        if rva - 8 < r < rva + 4:
            rpt('  ! ПРОПУЩЕНО (релокация) %#x %s' % (rva, why)); return False
    old = u32(va)
    if old == val & 0xffffffff: return False
    if rva in PATCH and PATCH[rva] != val:
        rpt('  ! КОНФЛИКТ %#x: %#x vs %#x (%s)' % (rva, PATCH[rva], val, why)); return False
    PATCH[rva] = val & 0xffffffff; WHY[rva] = why
    return True

# ---------------- Linux ----------------
def lnx(fn):
    p = os.path.join(LNX, fn)
    return open(p, encoding='utf-8', errors='replace').read() if os.path.exists(p) else ''

def body_at(src, i):
    dep = 0
    for j in range(i, len(src)):
        if src[j] == '{': dep += 1
        elif src[j] == '}':
            dep -= 1
            if dep == 0: return src[i:j + 1]
    return src[i:]

def parse_linux(src, base):
    o = dict(branch={}, rcg={}, pll={}, gdsc={}, div={}, reset={}, ftbl={}, pmap={}, init={})
    for m in re.finditer(r'static\s+(?:const\s+)?struct\s+clk_init_data\s+(\w+)\s*=\s*\{', src):
        b = body_at(src, m.end() - 1)
        nm = re.search(r'\.name\s*=\s*"([^"]+)"', b)
        o['init'][m.group(1)] = nm.group(1) if nm else m.group(1)
    for m in re.finditer(r'static\s+(?:const\s+)?struct\s+(clk_branch|clk_rcg2|clk_alpha_pll|gdsc|clk_regmap_div)\s+(\w+)\s*=\s*\{', src):
        kind, ident = m.group(1), m.group(2)
        b = body_at(src, m.end() - 1)
        def hx(f):
            x = re.search(r'\.' + f + r'\s*=\s*(0x[0-9a-fA-F]+|\d+)', b)
            return int(x.group(1), 0) if x else None
        nm = re.search(r'\.name\s*=\s*"([^"]+)"', b)
        name = nm.group(1) if nm else None
        if not name:
            ii = re.search(r'\.hw\.init\s*=\s*&(\w+)', b)
            name = o['init'].get(ii.group(1)) if ii else None
        name = name or ident
        par = re.search(r'&(\w+)\.clkr\.hw', b)
        par = par.group(1) if par else None
        msk = re.search(r'\.enable_mask\s*=\s*BIT\((\d+)\)', b)
        ent = dict(ident=ident, name=name, parent=par)
        if kind == 'clk_branch':
            ent.update(halt=hx('halt_reg'), en=hx('enable_reg'), mask=(1 << int(msk.group(1))) if msk else None)
            for k in ('halt', 'en'):
                if ent[k] is not None: ent[k] += base
            o['branch'][ident] = ent
        elif kind == 'clk_rcg2':
            ft = re.search(r'\.freq_tbl\s*=\s*(\w+)', b); pm = re.search(r'\.parent_map\s*=\s*(\w+)', b)
            ent.update(cmd=hx('cmd_rcgr') + base, ftbl=ft.group(1) if ft else None, pmap=pm.group(1) if pm else None)
            o['rcg'][ident] = ent
        elif kind == 'clk_alpha_pll':
            ent.update(off=(hx('offset') or 0) + base, en=hx('enable_reg'), mask=(1 << int(msk.group(1))) if msk else None)
            if ent['en'] is not None: ent['en'] += base
            o['pll'][ident] = ent
        elif kind == 'gdsc':
            ent.update(gdscr=hx('gdscr') + base)
            o['gdsc'][ident] = ent
        else:
            ent.update(reg=(hx('reg') or 0) + base)
            o['div'][ident] = ent
    for m in re.finditer(r'static\s+const\s+struct\s+freq_tbl\s+(\w+)\[\]\s*=\s*\{(.*?)\n\};', src, re.S):
        o['ftbl'][m.group(1)] = [(int(f), s, float(h), int(mm), int(n)) for f, s, h, mm, n in
                                 re.findall(r'F\(\s*(\d+)\s*,\s*(\w+)\s*,\s*([\d.]+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)', m.group(2))]
    for m in re.finditer(r'static\s+const\s+struct\s+parent_map\s+(\w+)\[\]\s*=\s*\{(.*?)\};', src, re.S):
        o['pmap'][m.group(1)] = {p: int(v) for p, v in re.findall(r'\{\s*(P_\w+)\s*,\s*(\d+)\s*\}', m.group(2))}
    for k, v in re.findall(r'\[(\w+)\]\s*=\s*\{\s*(0x[0-9a-fA-F]+)', src):
        o['reset'][k] = int(v, 16) + base
    return o

# контроллеры: имя, база 8150, база 8250, окно, файл 8150, файл 8250
CTRL = [('gcc', 0x100000, 0x100000, 0x1f0000, 'gcc-sm8150.c', 'gcc-sm8250.c'),
        ('gpucc', 0x2c90000, 0x3d90000, 0x9000, 'gpucc-sm8150.c', 'gpucc-sm8250.c'),
        ('videocc', 0xab00000, 0xabf0000, 0x10000, 'videocc-sm8150.c', 'videocc-sm8250.c'),
        ('camcc', 0xad00000, 0xad00000, 0x10000, 'camcc-sm8150.c', 'camcc-sm8250.c'),
        ('dispcc', 0xaf00000, 0xaf00000, 0x20000, 'dispcc-sm8250.c', 'dispcc-sm8250.c')]   # у 8150 смещения dispcc те же
L150, L250 = {}, {}
for nm, b150, b250, sz, f150, f250 in CTRL:
    L150[nm] = parse_linux(lnx(f150), b150)
    L250[nm] = parse_linux(lnx(f250), b250)
    if not lnx(f250): rpt('! нет исходника', f250)

def ctrl_of(pa):
    for nm, b150, b250, sz, *_ in CTRL:
        if b150 <= pa < b150 + sz: return nm
    return None

ALIAS = {'mvsc_gdsc': 'mvs0c_gdsc', 'mdss_core_gdsc': 'mdss_gdsc', 'venus_gdsc': 'mvs0c_gdsc',
         'vcodec0_gdsc': 'mvs0_gdsc', 'vcodec1_gdsc': 'mvs1_gdsc', 'gx_gdsc': 'gpu_gx_gdsc', 'cx_gdsc': 'gpu_cx_gdsc',
         # videocc 8150 -> 8250 (iris/mvsc -> mvs0c, mvsN_core -> mvsN)
         'video_cc_mvsc_core_clk': 'video_cc_mvs0c_clk', 'video_cc_mvs0_core_clk': 'video_cc_mvs0_clk',
         'video_cc_mvs1_core_clk': 'video_cc_mvs1_clk', 'video_cc_iris_clk_src': 'video_cc_mvs0_clk_src'}
def norm(n):        # имена GDSC в драйвере: gcc_hlos1_vote_..._gds -> hlos1_vote_..._gdsc
    if not n: return n
    n = re.sub(r'^gcc_(hlos1_vote_)', r'\1', n)
    return n + 'c' if n.endswith('_gds') else n

def find250(kind, ctrl, ident=None, name=None):
    tab = L250[ctrl][kind]
    for key in (ident, name, ALIAS.get(ident or ''), ALIAS.get(name or ''), norm(name), ALIAS.get(norm(name) or '')):
        if not key: continue
        if key in tab: return tab[key]
        for e in tab.values():
            if e['name'] == key: return e
    return None

def find150_by_addr(kind, ctrl, field, pa):
    return [e for e in L150[ctrl][kind].values() if e.get(field) == pa]

# ---------------- использование в ACPI ----------------
used = set()
for p in ACPI:
    try:
        raw = open(p, 'rb').read()
        used |= {m.decode() for m in re.findall(rb'[a-z0-9_]{4,64}', raw)}
    except OSError:
        rpt('! нет файла ACPI', p)
def mark(n): return ' [ACPI]' if n in used else ''

# ---------------- BSP ----------------
regions_p, nreg = u64(BSP_ROOT), u32(BSP_ROOT + 8)
clocks_p, nclk = u64(BSP_ROOT + 0x20), u32(BSP_ROOT + 0x28)
doms_p, ndom = u64(BSP_ROOT + 0x30), u32(BSP_ROOT + 0x38)
srcs_p, nsrc = u64(BSP_ROOT + 0x40), u32(BSP_ROOT + 0x48)
pd_p, npd = u64(BSP_ROOT + 0x60), u32(BSP_ROOT + 0x68)
stat = {k: 0 for k in ('clk_cbcr', 'clk_vote', 'clk_bcr', 'clk_neutral', 'rcg', 'rcg_neutral', 'ftbl', 'pll', 'gdsc', 'gdsc_neutral', 'region', 'tlmm')}
info = []
newpa = []           # все новые PA для проверки покрытия регионами
unmatched, risky = [], []

rpt('== Узлы клоков (%d)' % nclk)
dom_clients = {}
for i in range(nclk):
    va = clocks_p + i * 0x60
    name = cstr(u64(va)); dom = u64(va + 8)
    cbcr, bcr, vote, mask = u64(va + 0x18), u64(va + 0x20), u64(va + 0x28), u32(va + 0x30)
    dom_clients.setdefault(dom, []).append(name)
    ctrl = ctrl_of(cbcr or vote) if (cbcr or vote) else None
    if not ctrl:
        if cbcr: unmatched.append('clock %s CBCR %#x (контроллер не сопоставлен)%s' % (name, cbcr, mark(name)))
        continue
    h150 = find150_by_addr('branch', ctrl, 'halt', cbcr) if cbcr else []
    e = find250('branch', ctrl, None, name) or (find250('branch', ctrl, h150[0]['ident'], h150[0]['name']) if h150 else None)
    if not e:
        same = [x['name'] for x in L250[ctrl]['branch'].values() if cbcr and x['halt'] == cbcr]
        if same:
            info.append('clock %s %#x: в 8250 по тому же адресу %s — оставлен%s' % (name, cbcr, same[0], mark(name))); continue
        # нейтрализация: CBCR=BCR=vote=0 (так в оригинале описаны 47 узлов без железа; ops 0x14019f8c0 проверяют 0)
        ok = [put(va + off_, 0, name + ' neutral') for off_ in (0x18, 0x1c, 0x20, 0x24, 0x28, 0x2c, 0x30)]
        if any(ok): stat['clk_neutral'] += 1
        unmatched.append('clock %s %s CBCR %#x vote %#x — нет в sm8250, ОБНУЛЁН%s' % (ctrl, name, cbcr, vote, mark(name))); continue
    if h150 and h150[0]['name'] != name and e['name'] != name:
        risky.append('clock %s: по адресу 8150 это %s' % (name, h150[0]['name']))
    if e['halt'] is not None and e['halt'] != cbcr:
        newpa.append(e['halt'])
        if put(va + 0x18, e['halt'], name + ' CBCR'):
            stat['clk_cbcr'] += 1; rpt('  %-44s CBCR %#x -> %#x%s' % (name, cbcr, e['halt'], mark(name)))
    voted250 = e['en'] is not None and e['mask'] is not None and (e['halt'] is None or e['en'] != e['halt'])
    if vote and voted250:
        newpa.append(e['en'])
        a = put(va + 0x28, e['en'], name + ' vote'); b = put(va + 0x30, e['mask'], name + ' mask')
        if a or b:
            stat['clk_vote'] += 1; rpt('  %-44s vote %#x/%#x -> %#x/%#x%s' % (name, vote, mask, e['en'], e['mask'], mark(name)))
    elif vote and not voted250:
        risky.append('clock %s: в драйвере голосуемый (%#x), в 8250 — нет (оставлен)%s' % (name, vote, mark(name)))
    elif not vote and voted250:
        risky.append('clock %s: в 8250 голосуемый (%#x BIT %d), в драйвере прямой CBCR%s' % (name, e['en'], e['mask'].bit_length() - 1, mark(name)))
    if bcr:
        r150 = [k for k, v in L150[ctrl]['reset'].items() if v == bcr]
        r250 = next((L250[ctrl]['reset'][k] for k in r150 if k in L250[ctrl]['reset']), None)
        if r250 is None:
            if not r150: risky.append('clock %s: BCR %#x не найден в Linux 8150' % (name, bcr))
            else: risky.append('clock %s: BCR %s нет в 8250' % (name, r150[0]))
        elif r250 != bcr:
            newpa.append(r250)
            if put(va + 0x20, r250, name + ' BCR'):
                stat['clk_bcr'] += 1; rpt('  %-44s BCR %#x -> %#x' % (name, bcr, r250))

# ---------------- домены и таблицы частот ----------------
rpt('== Домены RCG (%d)' % ndom)
srcnodes = {}
for i in range(nsrc):
    p = u64(srcs_p + 8 * i); srcnodes[p] = cstr(u64(p))
def p2src(P):
    s = P[2:].lower()
    if s in ('bi_tcxo', 'bi_tcxo_ao'): return '/arc/client/rail_xo'
    s = re.sub(r'_out_(main|even|odd|aux2?|early)$', '', s)
    return s
for i in range(ndom):
    dp = u64(doms_p + 8 * i)
    cmd = u64(dp + 0x28)
    clients = [c for c in dom_clients.get(dp, []) if c]
    ctrl = ctrl_of(cmd) if cmd else None
    if not ctrl:
        if cmd: unmatched.append('domain %#x CMD_RCGR %#x (%s) — контроллер не сопоставлен%s' % (dp, cmd, ','.join(clients[:3]), ''.join(mark(c) for c in clients[:1])))
        continue
    r150 = find150_by_addr('rcg', ctrl, 'cmd', cmd)
    e = find250('rcg', ctrl, r150[0]['ident'], r150[0]['name']) if r150 else None
    if not e:   # через родителя веток-клиентов в Linux 8250
        for c in clients:
            br = find250('branch', ctrl, None, c)
            par = br and br['parent']
            while par and par in L250[ctrl]['div']: par = L250[ctrl]['div'][par]['parent']
            if par and par in L250[ctrl]['rcg']: e = L250[ctrl]['rcg'][par]; break
    tag = ','.join(clients[:2]) + ('…' if len(clients) > 2 else '')
    if not e:
        if u32(dp + 8) == 0:
            info.append('domain %s %#x (%s): без таблицы частот — регистры RCG не трогаются, оставлен' % (ctrl, cmd, tag)); continue
        # нейтрализация: CMD_RCGR=0 -> FUN_1400ff7b0/FUN_1400ff6f0 ничего не пишут (проверка *param_1 != 0)
        if put(dp + 0x28, 0, 'domain neutral') | put(dp + 0x2c, 0, 'domain neutral hi'): stat['rcg_neutral'] += 1
        unmatched.append('domain %s CMD_RCGR %#x (%s) — нет в sm8250, ОБНУЛЁН%s' % (ctrl, cmd, tag, ''.join(mark(c) for c in clients[:1]))); continue
    if e['cmd'] != cmd:
        newpa.append(e['cmd'])
        if put(dp + 0x28, e['cmd'], e['name'] + ' CMD_RCGR'):
            stat['rcg'] += 1; rpt('  %-44s CMD_RCGR %#x -> %#x  (%s)%s' % (e['name'], cmd, e['cmd'], tag, ''.join(mark(c) for c in clients)))
    # таблица частот
    ft = L250[ctrl]['ftbl'].get(e['ftbl'] or '', [])
    pm = L250[ctrl]['pmap'].get(e['pmap'] or '', {})
    tbl, n = u64(dp), u32(dp + 8)
    drv = {}
    for k in range(n):
        ev = tbl + k * 0x38
        drv.setdefault(u32(ev), []).append(ev)
    lin = {}
    for f, P, h, m, nn in ft:
        lin.setdefault(f, (p2src(P), pm.get(P), int(round(2 * h)) if h else 2, m, nn))
    diffs = []
    for f, evs in drv.items():
        if f not in lin: diffs.append('нет %d' % f); continue
        src, mux, d2, m, nn = lin[f]
        for ev in evs:
            sp = u64(ev + 8)
            dsrc = srcnodes.get(sp) or (cstr(u64(sp)) if sp and foff(sp) is not None else None)
            cur = (u8(ev + 0x10), u8(ev + 0x11), u16(ev + 0x12), u16(ev + 0x14))
            want = (mux, d2, m if nn else 0, nn if nn else 0)
            if mux is None: diffs.append('%d: mux неизвестен' % f); continue
            if cur == want: continue
            if dsrc not in ('/arc/client/rail_xo', 'gpll0'):
                diffs.append('%d: %s -> %s (источник %s — PLL с конфигом 8150, частота иная; не патчу)' % (f, cur, want, dsrc)); continue
            if dsrc != src:
                diffs.append('%d: источник %s->%s (нужна смена указателя, не патчу)' % (f, dsrc, src)); continue
            w0 = (u32(ev + 0x10) & 0) | want[0] | want[1] << 8 | want[2] << 16
            w1 = (u32(ev + 0x14) & 0xffff0000) | want[3]
            a = put(ev + 0x10, w0, '%s %d cfg' % (e['name'], f)); b = put(ev + 0x14, w1, '%s %d N' % (e['name'], f))
            if a or b:
                stat['ftbl'] += 1; diffs.append('%d: %s -> %s ИСПРАВЛЕНО' % (f, cur, want))
    extra = sorted(set(lin) - set(drv))
    if diffs or extra:
        (risky if any('ИСПРАВЛЕНО' not in x for x in diffs) else REPORT).append(
            '  ftbl %s (%s): %s%s' % (e['name'], tag, '; '.join(diffs), ('; только в 8250: ' + ','.join(map(str, extra))) if extra else ''))

# ---------------- источники (PLL) ----------------
rpt('== Источники/PLL (%d)' % nsrc)
for p, name in srcnodes.items():
    base, vote, mask = u64(p + 0x28), u64(p + 0x30), u32(p + 0x38)
    if not base: continue
    ctrl = ctrl_of(base)
    e = find250('pll', ctrl, None, name) if ctrl else None
    if not e and ctrl == 'gpucc' and name == 'gpu_cc_pll0':   # в Linux 8250 не описан (управляет GMU), смещение 0 как у 8150
        e = dict(off=base - 0x2c90000 + 0x3d90000, en=None, mask=None)
        risky.append('PLL gpu_cc_pll0: перенесён по тому же смещению в GPUCC 8250 (%#x)' % e['off'])
    if not e:
        unmatched.append('PLL %s base %#x vote %#x — нет в Linux sm8250%s' % (name, base, vote, mark(name))); continue
    if e['off'] != base:
        newpa.append(e['off'])
        if put(p + 0x28, e['off'], name + ' base'):
            stat['pll'] += 1; rpt('  %-20s base %#x -> %#x%s' % (name, base, e['off'], mark(name)))
    if vote and e['en'] is not None and e['mask'] is not None and (e['en'], e['mask']) != (vote, mask):
        newpa.append(e['en'])
        put(p + 0x30, e['en'], name + ' vote'); put(p + 0x38, e['mask'], name + ' mask')
        stat['pll'] += 1; rpt('  %-20s vote %#x/%#x -> %#x/%#x' % (name, vote, mask, e['en'], e['mask']))
    if not (u32(p + 8) >> 29) & 1:
        risky.append('PLL %s программируется драйвером (конфиги SM8150 Trion, %d шт. @%#x) — на 8250 Lucid/Zonda значения CONFIG_CTL иные' % (name, u32(p + 0x18), u64(p + 0x10)))

# ---------------- GDSC ----------------
rpt('== Power domains/GDSC (%d)' % npd)
for i in range(npd):
    va = pd_p + i * 0x48
    name = cstr(u64(va)); g = u64(va + 0x10)
    ctrl = ctrl_of(g) if g else None
    e = None
    if ctrl:
        g150 = find150_by_addr('gdsc', ctrl, 'gdscr', g)
        e = find250('gdsc', ctrl, None, name) or (find250('gdsc', ctrl, g150[0]['ident'], g150[0]['name']) if g150 else None)
    if not e:
        # нейтрализация: GDSCR=0 — ops 0x14019f928 (FUN_1400ffad0/ffb10/ffb40) проверяют 0; иначе enable ждёт PWR_ON вечно
        if g and put(va + 0x10, 0, name + ' GDSC neutral'): stat['gdsc_neutral'] += 1
        unmatched.append('GDSC %s %#x — нет в sm8250, ОБНУЛЁН%s' % (name, g, mark(name))); continue
    if e['gdscr'] != g:
        newpa.append(e['gdscr'])
        if put(va + 0x10, e['gdscr'], name + ' GDSCR'):
            stat['gdsc'] += 1; rpt('  %-24s GDSCR %#x -> %#x (%s)%s' % (name, g, e['gdscr'], e['name'], mark(name)))

# ---------------- регионы (базы контроллеров) ----------------
rpt('== Регионы MmMapIoSpaceEx (%d)' % nreg)
regs = []
for i in range(nreg):
    va = regions_p + i * 0x18
    pa, sz = u64(va), u32(va + 8)
    npa = pa
    for nm, b150, b250, csz, *_ in CTRL:
        if pa <= b150 < pa + sz and b150 != b250:
            npa = pa + (b250 - b150)       # сохраняем смещение CC внутри региона (жёсткие HWIO-смещения в коде)
    if npa != pa and put(va, npa, 'region %#x' % pa):
        stat['region'] += 1; rpt('  регион %#x/%#x -> %#x' % (pa, sz, npa))
    regs.append((npa, sz))
for a in sorted(set(newpa)):
    if not any(r <= a < r + s for r, s in regs):
        risky.append('новый PA %#x вне регионов — Clock_DriverInit упадёт!' % a)

# ---------------- TLMM ----------------
rpt('== TLMM')
def movz(rd, imm, sh=0, x=True): return (0xd2800000 if x else 0x52800000) | (sh // 16) << 21 | imm << 5 | rd
if u32(0x140101570) == movz(9, 0x300, 16):
    put(0x140101570, movz(9, 0xf00, 16), 'TLMM base 0x0F000000'); stat['tlmm'] += 1
if u32(0x140101580) == movz(9, 0xbe, 0, False):
    put(0x140101580, movz(9, 0xb5, 0, False), 'TLMM ngpios 181'); stat['tlmm'] += 1
tiles = [u32(0x14016f858 + 4 * k) for k in range(6)]
want_tiles = [0, 0, 0x500000, 0x100000, 0x900000, 0]   # только реальные тайлы SM8250 (west/south/north), порядок исходный
for k in range(6):
    if tiles[k] != want_tiles[k]:
        put(0x14016f858 + 4 * k, want_tiles[k], 'TLMM tile %d' % k); stat['tlmm'] += 1
rpt('  tiles %s -> %s; base 0x03000000 -> 0x0F000000; ngpios 0xBE -> 0xB5' % ([hex(t) for t in tiles], [hex(t) for t in want_tiles]))
pin = re.findall(r'\[(\d+)\]\s*=\s*PINGROUP\(\d+,\s*(WEST|SOUTH|NORTH)', lnx('pinctrl-sm8250.c'))
if pin:
    tmap = {'WEST': 0x100000, 'SOUTH': 0x500000, 'NORTH': 0x900000}
    rpt('  проверка pinctrl-sm8250: %d пинов, тайлы %s; GPIO16-19: %s' % (
        len(pin), sorted({t for _, t in pin}), [t for p, t in pin if 16 <= int(p) <= 19]))

# ---------------- вывод ----------------
out = {'0x%x' % k: [v] for k, v in sorted(PATCH.items())}
json.dump(out, open(os.path.join(HERE, 'sm8250_fix.json'), 'w'), indent=1)
json.dump({'0x%x' % k: WHY[k] for k in sorted(PATCH)}, open(os.path.join(HERE, 'sm8250_fix_why.json'), 'w'), indent=1, ensure_ascii=False)
hdr = ['qcpep8250 SM8150->SM8250: %d dword-патчей' % len(PATCH),
       'по категориям: ' + ', '.join('%s=%d' % kv for kv in stat.items()), '']
tail = ['', '== ИНФО (%d)' % len(info)] + ['  ' + x for x in info] + ['', '== НЕ СОПОСТАВЛЕНО (%d)' % len(unmatched)] + ['  ' + x for x in unmatched] + \
       ['', '== РИСКИ/РАЗЛИЧИЯ (%d)' % len(risky)] + ['  ' + x for x in risky]
open(os.path.join(HERE, 'sm8250_fix_report.txt'), 'w').write('\n'.join(hdr + REPORT + tail) + '\n')
print('\n'.join(hdr))
print('несопоставлено %d, рисков %d -> sm8250_fix.json, sm8250_fix_report.txt' % (len(unmatched), len(risky)))
