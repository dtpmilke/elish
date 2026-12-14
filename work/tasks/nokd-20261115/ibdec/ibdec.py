#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ibdec.py - офлайн-декодер буферов команд Adreno 650 (A6xx) из дампов kd (E1cz/E1cy).

Запуск (устройство не нужно):
    python -I work/tasks/nokd-20261115/ibdec/ibdec.py [--out DIR]
Входы: work/runs/e1cz-ib-dump.txt, work/runs/e1cy-ib2-dump.txt.
Справочник регистров: work/scout/refs-a650-20261109/envytools-master/registers/adreno/a6xx.xml
Метки: [Ф] = факт по справочнику/данным, [г] = гипотеза (не в справочнике, из памяти по Mesa adreno_pm4.xml).
"""
import sys, os, re, json, struct, collections
import xml.etree.ElementTree as ET

ROOT = 'C:/elish-pc/'
XMLP = ROOT + 'work/scout/refs-a650-20261109/envytools-master/registers/adreno/a6xx.xml'
DUMPS = [('e1cz', ROOT + 'work/runs/e1cz-ib-dump.txt'), ('e1cy', ROOT + 'work/runs/e1cy-ib2-dump.txt')]
# плоский дамп IB1 E1cy (нет заголовка '=== IB1'): '!dd [wc] 9b719000 L0x300' для IB 0x29_0039c000 (имя файла); длина IB1 по дампу неизвестна
# размер 0x2bf dw: батч fence 235 (@0x049f), IB=[0x290039c000+0x2bf слов] по gpuring.py e1cy-gpuring-flt.bin и PLAN.md (ИТОГ E1cy); слова дампа от 0x2bf — остаток прежнего, большего батча в том же буфере
FLAT_IB1 = {'e1cy': (ROOT + 'work/runs/e1cy-ib-0x290039c000.txt', 0x290039c000, 0x9b719000, 0x2bf)}
NS = '{http://nouveau.freedesktop.org/}'
# диапазоны (снятые/сбойные), все границы включительно по нижней и верхней страницам
FREED = {
    'e1cz': (0x2400407000, 0x240048bfff),
    'e1cy': (0x2404900000, 0x2404975fff),
}
FAR = {'e1cz': 0x2400480000, 'e1cy': 0x2404970000}


def q(el):
    return el.tag.replace(NS, '')


class Fld:
    __slots__ = ('name', 'low', 'high', 'type', 'shr')

    def __init__(s, name, low, high, type_, shr):
        s.name, s.low, s.high, s.type, s.shr = name, low, high, type_, shr


class Reg:
    __slots__ = ('name', 'off', 'size', 'type', 'fields', 'align', 'shr', 'low', 'high', 'kind', 'head')

    def __init__(s):
        s.fields = []
        s.align = None
        s.shr = 0
        s.low = None
        s.high = None
        s.type = None
        s.kind = 'reg'
        s.head = None
        s.size = 1


def parse_fields(el):
    out = []
    for bf in el:
        if q(bf) != 'bitfield':
            continue
        if bf.get('pos') is not None:
            lo = hi = int(bf.get('pos'), 0)
        else:
            lo = int(bf.get('low', '0'), 0)
            hi = int(bf.get('high', '31'), 0)
        out.append(Fld(bf.get('name'), lo, hi, bf.get('type'), int(bf.get('shr', '0'))))
    return out


class Refs:
    def __init__(self):
        root = ET.parse(XMLP).getroot()
        self.enums = {}
        self.bitsets = {}
        for el in root.iter():
            t = q(el)
            if t == 'enum' and el.get('name'):
                d = self.enums.setdefault(el.get('name'), {})
                for v in el:
                    if q(v) == 'value':
                        d[int(v.get('value'), 0)] = v.get('name')
            elif t == 'bitset' and el.get('name'):
                self.bitsets[el.get('name')] = parse_fields(el)
        self.regs = {}
        self.desc = {}
        for dom in root.findall(NS + 'domain'):
            dn = dom.get('name')
            target = self.regs if dn == 'A6XX' else self.desc.setdefault(dn, {})
            for el in dom:
                t = q(el)
                if t in ('reg32', 'reg64'):
                    self._add(target, el, 0, '')
                elif t == 'array':
                    aoff = int(el.get('offset'), 0)
                    stride = int(el.get('stride', '1'), 0)
                    length = int(el.get('length', '1'), 0)
                    kids = [c for c in el if q(c) in ('reg32', 'reg64')]
                    for i in range(length):
                        if kids:
                            for c in kids:
                                self._add(target, c, aoff + i * stride, '%s[%d].' % (el.get('name'), i))
                        else:
                            r = Reg()
                            r.name = '%s[%d]' % (el.get('name'), i)
                            r.off = aoff + i * stride
                            r.size = 2 if stride == 2 else 1
                            r.type = el.get('type')
                            target[r.off] = r
                            if r.size == 2:
                                h = Reg()
                                h.name = r.name + '.hi'
                                h.off = r.off + 1
                                h.kind = 'hi'
                                h.head = r
                                target[h.off] = h

    def _add(self, target, el, base, prefix):
        r = Reg()
        r.name = prefix + el.get('name')
        r.off = base + int(el.get('offset'), 0)
        r.size = 2 if q(el) == 'reg64' else 1
        r.type = el.get('type')
        r.align = int(el.get('align'), 0) if el.get('align') else None
        r.shr = int(el.get('shr', '0'), 0)
        r.low = int(el.get('low'), 0) if el.get('low') else None
        r.high = int(el.get('high'), 0) if el.get('high') else None
        if el.get('pos') is not None:
            r.low = r.high = int(el.get('pos'), 0)
        r.fields = parse_fields(el)
        if r.type in self.bitsets and not r.fields:
            r.fields = self.bitsets[r.type]
        target[r.off] = r
        if r.size == 2:
            h = Reg()
            h.name = r.name + '.hi'
            h.off = r.off + 1
            h.kind = 'hi'
            h.head = r
            target[h.off] = h

    def fmt_fields(self, raw, fields):
        parts = []
        cov = 0
        for f in fields:
            w = f.high - f.low + 1
            m = (1 << w) - 1
            v = (raw >> f.low) & m
            cov |= m << f.low
            if f.type == 'boolean':
                if v:
                    parts.append(f.name)
            elif f.type in self.enums:
                parts.append('%s=%s' % (f.name, self.enums[f.type].get(v, '0x%x' % v)))
            elif f.type == 'hex':
                parts.append('%s=0x%x' % (f.name, v << f.shr))
            elif f.shr:
                parts.append('%s=0x%x(%d)' % (f.name, v << f.shr, v << f.shr))
            elif v:
                parts.append('%s=%d' % (f.name, v) if w > 4 or f.type == 'uint' else '%s=0x%x' % (f.name, v))
            else:
                if f.type in ('uint', 'int'):
                    pass
        rest = raw & ~cov & 0xffffffff
        if rest and fields:
            parts.append('?0x%x' % rest)
        return ' '.join(parts)

    def fmt_value(self, r, raw):
        """значение регистра -> строка"""
        if r is None:
            return '0x%08x' % raw
        if r.fields:
            s = self.fmt_fields(raw, r.fields)
            return '0x%08x [%s]' % (raw, s)
        if r.type in self.enums:
            return '0x%08x [%s]' % (raw, self.enums[r.type].get(raw, '?'))
        if r.type == 'float':
            return '0x%08x [%g]' % (raw, struct.unpack('<f', struct.pack('<I', raw))[0])
        if r.low is not None or r.shr:
            lo = r.low or 0
            hi = r.high if r.high is not None else 31
            v = ((raw >> lo) & ((1 << (hi - lo + 1)) - 1)) << r.shr
            if v == raw:
                return '0x%08x' % raw
            return '0x%08x [val=0x%x (%d)]' % (raw, v, v)
        return '0x%08x' % raw


# ---------------------------------------------------------------------------
# PM4
# ---------------------------------------------------------------------------
# опкоды: (имя, источник) источник: H = adreno_pm4.xml.h/kgsl pm4types (справочник), M = Mesa adreno_pm4.xml по памяти (гипотеза)
OPS = {
    0x10: ('CP_NOP', 'H'), 0x12: ('CP_WAIT_MEM_WRITES', 'H'), 0x13: ('CP_WAIT_FOR_ME', 'H'), 0x14: ('CP_UNK_A6XX_14', 'H'),
    0x19: ('CP_UNKNOWN_19', 'H'), 0x1a: ('CP_UNKNOWN_1A', 'H'), 0x1c: ('CP_YIELD_ENABLE', 'H'), 0x1d: ('CP_SKIP_IB2_ENABLE_GLOBAL', 'H'),
    0x1e: ('CP_PREEMPT_TOKEN', 'H'), 0x21: ('CP_REG_RMW', 'H'), 0x23: ('CP_SKIP_IB2_ENABLE_LOCAL', 'H'), 0x24: ('CP_DRAW_AUTO', 'H'),
    0x26: ('CP_WAIT_FOR_IDLE', 'H'), 0x28: ('CP_DRAW_INDIRECT', 'H'), 0x29: ('CP_DRAW_INDX_INDIRECT', 'H'), 0x2a: ('CP_DRAW_INDIRECT_MULTI', 'M'),
    0x2c: ('CP_BLIT', 'H'), 0x2f: ('CP_SET_BIN_DATA5', 'H'), 0x32: ('CP_LOAD_STATE6_GEOM', 'H'), 0x33: ('CP_EXEC_CS', 'H'),
    0x34: ('CP_LOAD_STATE6_FRAG', 'H'), 0x35: ('CP_SET_SUBDRAW_SIZE', 'H'), 0x36: ('CP_LOAD_STATE6', 'H'), 0x38: ('CP_DRAW_INDX_OFFSET', 'H'),
    0x3c: ('CP_WAIT_REG_MEM', 'H'), 0x3d: ('CP_MEM_WRITE', 'H'), 0x3e: ('CP_REG_TO_MEM', 'H'), 0x3f: ('CP_INDIRECT_BUFFER', 'H'),
    0x42: ('CP_MEM_TO_REG', 'H'), 0x43: ('CP_SET_DRAW_STATE', 'H'), 0x44: ('CP_COND_EXEC', 'H'), 0x45: ('CP_COND_WRITE5', 'H'),
    0x46: ('CP_EVENT_WRITE', 'H'), 0x47: ('CP_COND_REG_EXEC', 'H'), 0x4a: ('CP_REG_TO_SCRATCH', 'H'), 0x4d: ('CP_SCRATCH_TO_REG', 'H'),
    0x4f: ('CP_MEM_WRITE_CNTR', 'H'), 0x50: ('CP_START_BIN', 'M'), 0x51: ('CP_END_BIN', 'M'), 0x52: ('CP_WAIT_REG_EQ', 'H'),
    0x53: ('CP_SMMU_TABLE_UPDATE', 'H'), 0x55: ('CP_SET_CTXSWITCH_IB', 'M'), 0x56: ('CP_SET_PSEUDO_REG', 'H'), 0x5f: ('CP_SET_PROTECTED_MODE', 'H'),
    0x62: ('CP_WHERE_AM_I', 'H'), 0x63: ('CP_SET_MODE', 'H'), 0x64: ('CP_SET_VISIBILITY_OVERRIDE', 'H'), 0x65: ('CP_SET_MARKER', 'H'),
    0x66: ('CP_SET_SECURE_MODE', 'H'), 0x69: ('CP_PREEMPT_ENABLE_GLOBAL', 'H'), 0x6a: ('CP_PREEMPT_ENABLE_LOCAL', 'H'),
    0x6b: ('CP_CONTEXT_SWITCH_YIELD', 'H'), 0x6c: ('CP_SET_RENDER_MODE', 'H'), 0x6d: ('CP_REG_WRITE', 'M'), 0x73: ('CP_MEM_TO_MEM', 'H'),
    0x74: ('CP_WIDE_REG_WRITE', 'H'), 0x78: ('CP_REG_WR_NO_CTXT', 'H'), 0x80: ('CP_RESOURCE_LIST', 'M'),
}
# vgt_event_type: числа из adreno_pm4.xml.h + Mesa (по памяти) для A6xx
EVENTS = {
    0x00: 'VS_DEALLOC', 0x01: 'PS_DEALLOC', 0x02: 'VS_DONE_TS', 0x03: 'PS_DONE_TS', 0x04: 'CACHE_FLUSH_TS', 0x05: 'CONTEXT_DONE',
    0x06: 'CACHE_FLUSH', 0x07: 'HLSQ_FLUSH', 0x08: 'VIZQUERY_END', 0x09: 'SC_WAIT_WC', 0x0d: 'RST_PIX_CNT', 0x0e: 'RST_VTX_CNT',
    0x0f: 'TILE_FLUSH', 0x10: 'STAT_EVENT', 0x11: 'FLUSH_SO_0', 0x12: 'FLUSH_SO_1', 0x13: 'FLUSH_SO_2', 0x14: 'FLUSH_SO_3',
    0x15: 'ZPASS_DONE', 0x16: 'CACHE_FLUSH_AND_INV_EVENT', 0x17: 'PERFCOUNTER_START', 0x18: 'PC_CCU_INVALIDATE_DEPTH',
    0x19: 'PC_CCU_INVALIDATE_COLOR', 0x1a: 'PC_CCU_RESOLVE_TS?', 0x1b: 'VS_FETCH_DONE', 0x1c: 'PC_CCU_FLUSH_DEPTH_TS?',
    0x1d: 'PC_CCU_FLUSH_COLOR_TS?', 0x1e: 'BLIT', 0x25: 'LRZ_CLEAR?', 0x26: 'LRZ_FLUSH', 0x2c: 'UNK_2C', 0x2d: 'UNK_2D',
    0x31: 'CACHE_INVALIDATE?', 0x3f: 'UNK_3F',
}
MARKERS = {1: 'RM6_BYPASS', 2: 'RM6_BINNING', 4: 'RM6_GMEM', 5: 'RM6_ENDVIS', 6: 'RM6_RESOLVE', 7: 'RM6_YIELD',
           8: 'RM6_COMPUTE', 12: 'RM6_BLIT2DSCALE', 13: 'RM6_IB1LIST_START', 14: 'RM6_IB1LIST_END'}
STATE_BLOCK = {0: 'SB6_VS_TEX', 1: 'SB6_HS_TEX', 2: 'SB6_DS_TEX', 3: 'SB6_GS_TEX', 4: 'SB6_FS_TEX', 5: 'SB6_CS_TEX', 8: 'SB6_VS_SHADER',
               9: 'SB6_HS_SHADER', 10: 'SB6_DS_SHADER', 11: 'SB6_GS_SHADER', 12: 'SB6_FS_SHADER', 13: 'SB6_CS_SHADER', 14: 'SB6_IBO', 15: 'SB6_CS_IBO'}
STATE_TYPE = {0: 'ST6_SHADER', 1: 'ST6_CONSTANTS', 2: 'ST6_UBO', 3: 'ST6_IBO'}
STATE_SRC = {0: 'SS6_DIRECT', 1: 'SS6_BINDLESS', 2: 'SS6_INDIRECT', 3: 'SS6_UBO'}
PRIM = {1: 'POINTLIST_PSIZE', 2: 'LINELIST', 3: 'LINESTRIP', 4: 'TRILIST', 5: 'TRIFAN', 6: 'TRISTRIP', 8: 'RECTLIST', 9: 'POINTLIST'}
SRCSEL = {0: 'DMA', 1: 'IMMEDIATE', 2: 'AUTO_INDEX', 3: 'RESERVED'}
IDXSZ = {0: '8bit', 1: '16bit', 2: '32bit'}
BLITOP = {0: 'FILL', 1: 'COPY', 3: 'SCALE'}


def par(v):
    v ^= v >> 4
    v ^= v >> 8
    v ^= v >> 16
    return (0x9669 >> (v & 0xf)) & 1


def tag4(w):
    b = struct.pack('<I', w)
    return b.decode('ascii') if all(32 <= c < 127 for c in b) else None


def fmt_bytes_per_px(fname):
    """bytes per pixel по имени формата FMT6_*; None если неизвестно"""
    if not fname:
        return None
    n = fname.replace('FMT6_', '')
    if n.startswith('A8') or n in ('8_UNORM', '8_SNORM', '8_UINT', '8_SINT'):
        return 1
    if n.startswith('Z24') or n.startswith('S8') or n.startswith('X8Z24') or n.startswith('Z32') or n.startswith('Z16'):
        return {'Z24': 4, 'X8Z24': 4, 'S8': 1, 'Z32': 4, 'Z16': 2}.get(re.match(r'[A-Z]+\d+', n).group(0), None)
    if n.startswith('NV12') or n.startswith('Y') or 'NV' in n or 'P010' in n or 'BC' in n or 'ETC' in n or 'ASTC' in n:
        return None
    bits = 0
    for tok in n.split('_'):
        if tok.isdigit():
            bits += int(tok)
        elif re.match(r'^\d+[A-Z]*$', tok):
            bits += int(re.match(r'^\d+', tok).group(0))
        else:
            break
    return bits // 8 if bits else None


def hx(v):
    return '0x%x' % v


def a40(v):
    return '0x%02x_%08x' % (v >> 32, v & 0xffffffff)


def floor64k(a):
    return a & ~0xFFFF


# ---------------------------------------------------------------------------
# загрузка дампов
# ---------------------------------------------------------------------------
def load_flat(fn, gva, pa, n):
    words = []
    for line in open(fn, encoding='utf-8', errors='replace'):
        m = re.search(r'#([0-9a-f]+)((?: [0-9a-f]{8})+)\s*$', line.rstrip('\n'))
        if m:
            words += [int(x, 16) for x in m.group(2).split()]
    return dict(kind='IB1', gva=gva, pa=pa, n=n, words=words[:n], used=False, order=-1, n_unknown=False, dump_words=len(words))


def load_dump(fn):
    secs = []
    cur = None
    for line in open(fn, encoding='utf-8', errors='replace'):
        line = line.rstrip('\n')
        m = re.match(r'^=== (IB[12]) ([0-9a-f]+) pa ([0-9a-f]+)(?: n=([0-9a-f]+))?', line)
        if m:
            cur = dict(kind=m.group(1), gva=int(m.group(2), 16), pa=int(m.group(3), 16),
                       n=int(m.group(4), 16) if m.group(4) else None, words=[], used=False, order=len(secs))
            secs.append(cur)
            continue
        m = re.search(r'#([0-9a-f]+)((?: [0-9a-f]{8})+)\s*$', line)
        if m and cur is not None:
            cur['words'] += [int(x, 16) for x in m.group(2).split()]
    for s in secs:
        if s['n'] is None:
            s['n'] = len(s['words'])
        s['captured'] = len(s['words'])
        s.setdefault('n_unknown', False)
        s['tag'] = None
        w = s['words']
        if len(w) >= 3 and (w[0] >> 28) == 7 and ((w[0] >> 16) & 0x7f) == 0x10:
            t = tag4(w[2])
            t0 = tag4(w[1])
            if t0:
                s['tag'] = (t0 + ' ' + (t or '')).strip()
    return secs


UNK_NAMES = {0x8e09: 'RB_UNKNOWN_8E09 (kernel a6xx.xml, вариант A7XX; в envytools xml - invalid)', 0x0e11: 'UCHE_UNKNOWN_0E11 (kernel a6xx.xml)', 0xaaf2: 'SP_UNKNOWN_AAF2 (kernel a6xx.xml)'}
ALIAS = {0x8e04: ' = RB_DBG_ECO_CNTL (v6.6 a6xx.xml.h)', 0x8e01: ' = RB_RBP_CNTL (kernel a6xx.xml)'}


class Ctx:
    def __init__(self, refs, ep, secs):
        self.refs = refs
        self.ep = ep
        self.secs = secs
        self.state = {}
        self.seen = set()
        self.addrs = []
        self.lines = []
        self.blits = []
        self.rblits = []
        self.draws = []
        self.calls = []
        self.tails = {}
        self.cur = None
        self.pkts = collections.Counter()
        self.regw = collections.defaultdict(list)

    def L(self, s):
        self.lines.append(s)

    def add(self, i, pkt, what, addr, rw, client, size=None, note='', typ64=True):
        sec = self.cur
        self.addrs.append(dict(ep=self.ep, ib=sec['gva'], ibkind=sec['kind'], ibtag=sec.get('tag'), off=i, pva=sec['gva'] + 4 * i,
                               pkt=pkt, what=what, addr=addr, rw=rw, client=client, size=size, note=note, is64=typ64))


CLIENT = {'RB': 'RB/CCU', 'GRAS': 'GRAS/LRZ', 'SP': 'SP', 'HLSQ': 'SP/HLSQ', 'VFD': 'VFD', 'VPC': 'VPC', 'PC': 'PC', 'VSC': 'VSC/CP',
          'TPL1': 'TP', 'CP': 'CP', 'UCHE': 'UCHE'}


def client_of(name):
    return CLIENT.get(name.split('_')[0], '?')


def snap(ctx, regs):
    return {r: ctx.state.get(r) for r in regs}


def u64(ctx, r):
    lo = ctx.state.get(r)
    hi = ctx.state.get(r + 1)
    if lo is None or hi is None:
        return None
    return lo | (hi << 32)


def dec_xy(v):
    return (v & 0xffff, (v >> 16) & 0xffff)


def do_pkt4(ctx, sec, i, reg, cnt, pl):
    R = ctx.refs
    ctx.L('%s +0x%03x [%4d] PKT4 reg=0x%04x cnt=%d' % (sec['name'], 4 * i, i, reg, cnt))
    j = 0
    while j < cnt:
        r = reg + j
        info = R.regs.get(r)
        if info is not None and info.size == 2 and info.kind != 'hi' and j + 1 < cnt:
            lo, hi = pl[j], pl[j + 1]
            a = lo | (hi << 32)
            ctx.state[r] = lo
            ctx.state[r + 1] = hi
            ctx.seen.update((r, r + 1))
            ex = ''
            if info.align:
                ex = ' align=%d' % info.align
                if a & (info.align - 1):
                    ex += ' !НЕ-КРАТНО'
            ctx.L('    0x%04x %-40s = %s  (%s%s)' % (r, info.name, a40(a), info.type or 'reg64', ex))
            if info.type in ('address', 'waddress') or (a >> 32) in range(0x20, 0x30):
                rw = 'W' if info.type == 'waddress' else ('R' if info.type == 'address' else 'R?')
                note = 'align=%s' % info.align
                size = None
                aa = a
                if 'BINDLESS_BASE' in info.name and a:
                    note = 'нижние 2 бита=%d (DESC_SIZE по Mesa [г]); адрес набора = значение & ~3' % (a & 3)
                    aa = a & ~3
                m = re.match(r'VFD_FETCH\[\d+\]\.BASE', info.name)
                if m and j + 2 < cnt:
                    size = pl[j + 2]
                    note = 'SIZE=0x%x B STRIDE=0x%x' % (pl[j + 2], pl[j + 3] if j + 3 < cnt else 0)
                if a:
                    ctx.add(i + 1 + j, 'PKT4 ' + info.name, info.name, aa, rw, client_of(info.name), size=size, note=note)
                else:
                    ctx.add(i + 1 + j, 'PKT4 ' + info.name, info.name, 0, rw, client_of(info.name), note='NULL(0) align=%s' % info.align)
            ctx.regw[r].append((sec['gva'], i, a))
            j += 2
            continue
        v = pl[j]
        ctx.state[r] = v
        ctx.seen.add(r)
        ctx.regw[r].append((sec['gva'], i, v))
        if info is None:
            ctx.L('    0x%04x %-40s = 0x%08x' % (r, UNK_NAMES.get(r, '?UNK_%04x' % r), v))
        elif info.kind == 'hi':
            ctx.L('    0x%04x %-40s = 0x%08x  (старшая половина 64-бит без пары в пакете)' % (r, info.name, v))
        else:
            s = R.fmt_value(info, v)
            ex = ALIAS.get(r, '')
            if info.type in ('address', 'waddress'):
                ex = '  [32-битный адрес %s align=%s]' % (info.type, info.align)
                ctx.add(i + 1 + j, 'PKT4 ' + info.name, info.name, v, 'W' if info.type == 'waddress' else 'R', client_of(info.name),
                        note='32-bit; align=%s' % info.align, typ64=False)
            ctx.L('    0x%04x %-40s = %s%s' % (r, info.name, s, ex))
        j += 1
    # эвристика: нетипизированные пары (lo, hi) с hi = 0x20..0x2f
    for j in range(cnt - 1):
        r = reg + j
        i1 = R.regs.get(r)
        i2 = R.regs.get(r + 1)
        if (i1 and i1.type in ('address', 'waddress')) or (i2 and i2.kind == 'hi'):
            continue
        if (i1 and i1.size == 2):
            continue
        lo, hi = pl[j], pl[j + 1]
        if 0x24 <= hi <= 0x2f and lo >= 0x1000:
            ctx.add(i + 1 + j, 'PKT4 ' + (i1.name if i1 else '?UNK_%04x' % r), (i1.name if i1 else '?UNK_%04x' % r) + '(+1)', lo | (hi << 32), 'R?',
                    client_of(i1.name) if i1 else '?', note='НЕТИПИЗИРОВАН в xml: пара lo/hi похожа на адрес [г]')
            ctx.L('        ^ ПОХОЖЕ НА АДРЕС (не типизирован в xml): %s' % a40(lo | (hi << 32)))


def find_ib(ctx, addr):
    for s in ctx.secs:
        if s['kind'] == 'IB2' and s['gva'] == addr and not s['used']:
            return s
    for s in ctx.secs:
        if s['gva'] == addr and s['kind'] == 'IB2':
            return s
    return None


def a_blit(ctx, i, sec):
    S = ctx.state
    R = ctx.refs
    g = lambda r: S.get(r)
    info = g(0x8c17)
    d = dict(ib=sec['gva'], off=i, pva=sec['gva'] + 4 * i)
    d['rb_blit_cntl'] = g(0x8c00)
    d['gras_blit_cntl'] = g(0x8400)
    d['dst_info'] = info
    d['dst'] = u64(ctx, 0x8c18)
    d['dst_pitch_raw'] = g(0x8c1a)
    d['dst_flags'] = u64(ctx, 0x8c20)
    d['dst_flags_pitch'] = g(0x8c22)
    d['dst_plane1'] = u64(ctx, 0x8c1b)
    d['dst_plane2'] = u64(ctx, 0x8c1e)
    d['tl'] = g(0x8405)
    d['br'] = g(0x8406)
    d['src_info'] = g(0xb4c0)
    d['src_size'] = g(0xb4c1)
    d['src'] = u64(ctx, 0xb4c2)
    d['src_pitch_raw'] = g(0xb4c4)
    d['src_flags'] = u64(ctx, 0xb4ca)
    d['src_flags_pitch'] = g(0xb4cc)
    d['src_tlx'] = g(0x8401); d['src_brx'] = g(0x8402); d['src_tly'] = g(0x8403); d['src_bry'] = g(0x8404)
    d['solid'] = [g(0x8c2c), g(0x8c2d), g(0x8c2e), g(0x8c2f)]
    d['sp_2d_dst_fmt'] = g(0xacc0)
    d['mrt0'] = dict(info=g(0x8822), pitch=g(0x8823), base=u64(ctx, 0x8825))
    return d


def do_pkt7(ctx, sec, i, op, cnt, pl, hdr):
    R = ctx.refs
    nm, srcq = OPS.get(op, ('CP_OP_0x%02x' % op, '?'))
    pn = '%s(0x%02x)' % (nm, op)
    ctx.pkts[nm] += 1
    head = '%s +0x%03x [%4d] PKT7 %s cnt=%d' % (sec['name'], 4 * i, i, pn, cnt)
    if srcq != 'H':
        head += '  {имя: %s}' % ('Mesa по памяти [г]' if srcq == 'M' else 'нет в справочнике')
    ctx.L(head)
    d = lambda s: ctx.L('    ' + s)
    if op == 0x10:
        t = [tag4(x) for x in pl]
        d('NOP payload: ' + ' '.join('%08x' % x for x in pl) + (('  ASCII=' + ''.join(x or '.' for x in t)) if any(t) else ''))
    elif op == 0x3f:
        a = pl[0] | (pl[1] << 32)
        sz = pl[2] & 0xfffff
        tgt = find_ib(ctx, a)
        d('INDIRECT_BUFFER addr=%s size=%d dw (0x%x) extra_bits=0x%x -> %s' % (a40(a), sz, sz, pl[2] >> 20,
          ('захвачен IB2 «%s» (%d из %d слов)' % (tgt.get('tag') or 'без тега', tgt['captured'], tgt['n'])) if tgt else 'НЕ СНЯТ'))
        ctx.add(i, pn, 'CP_INDIRECT_BUFFER', a, 'R', 'CP(IB fetch)', size=sz * 4, note='size=%d dw' % sz, typ64=True)
        ctx.calls.append((sec['gva'], i, a, sz))
        return ('call', a)
    elif op == 0x43:
        k = 0
        while k + 3 <= len(pl):
            w0, lo, hi = pl[k], pl[k + 1], pl[k + 2]
            cntg = w0 & 0xffff
            fl = [n for n, b in (('DIRTY', 16), ('DISABLE', 17), ('DISABLE_ALL_GROUPS', 18), ('LOAD_IMMED', 19), ('BINNING', 20), ('GMEM', 21), ('SYSMEM', 22)) if (w0 >> b) & 1]
            gid = (w0 >> 24) & 0x1f
            a = lo | (hi << 32)
            d('group#%d COUNT=%d GROUP_ID=%d ENABLE_MASK=0x%x flags=%s ADDR=%s' % (k // 3, cntg, gid, (w0 >> 20) & 0xf, '|'.join(fl) or '-', a40(a)))
            if cntg and a and 'DISABLE' not in fl and 'DISABLE_ALL_GROUPS' not in fl:
                ctx.add(i + 1 + k + 1, pn, 'SET_DRAW_STATE group %d' % gid, a, 'R', 'CP(state IB fetch)', size=cntg * 4, note='COUNT=%d dw' % cntg)
                ctx.calls.append((sec['gva'], i, a, cntg))
            k += 3
    elif op == 0x46:
        ev = pl[0] & 0x7f
        nm_e = EVENTS.get(ev, 'EVT_0x%02x(нет в справочнике)' % ev)
        fl = pl[0] & ~0x7f
        s = 'EVENT=0x%02x %s%s' % (ev, nm_e, (' flags=0x%x' % fl) if fl else '')
        if cnt >= 3:
            a = pl[1] | (pl[2] << 32)
            s += ' ADDR=%s' % a40(a)
            if cnt >= 4:
                s += ' VALUE=0x%x' % pl[3]
            ctx.add(i + 2, pn, 'EVENT_WRITE %s' % nm_e, a, 'W', 'RB/CCU/CP(ts write)', size=4, note='value=%s' % (hx(pl[3]) if cnt >= 4 else '-'))
        d(s)
        if ev == 0x1e:
            g = ctx.state.get
            ctx.rblits.append(dict(ib=sec['gva'], tag=sec.get('tag'), off=i, pva=sec['gva'] + 4 * i, info=g(0x88e3), dst_info=g(0x88d7), dst=u64(ctx, 0x88d8),
                                   pitch=g(0x88da), apitch=g(0x88db), flag_dst=u64(ctx, 0x88dc), flag_pitch=g(0x88de), tl=g(0x88d1), br=g(0x88d2), gmem=g(0x88d6),
                                   ccu=g(0x8e07), msaa=g(0x88d5)))
    elif op == 0x14 and cnt == 4:
        a = pl[1] | (pl[2] << 32)
        d('(Mesa: CP_WAIT_MEM_GTE [г]) reserved=0x%x POLL_ADDR=%s REF=0x%x' % (pl[0], a40(a), pl[3]))
        ctx.add(i + 2, pn, 'CP_WAIT_MEM_GTE POLL_ADDR', a, 'R', 'CP(poll)', size=4, note='ref=0x%x' % pl[3])
    elif op == 0x2c:
        d('BLIT OP=%s (%d)' % (BLITOP.get(pl[0] & 0xf, '?'), pl[0] & 0xf))
        b = a_blit(ctx, i, sec)
        b['op'] = pl[0] & 0xf
        ctx.blits.append(b)
    elif op == 0x38:
        w0 = pl[0]
        pt = w0 & 0x3f
        ss = (w0 >> 6) & 3
        isz = (w0 >> 10) & 3
        s = 'DRAW_INDX_OFFSET PRIM=%s SRC=%s IDX=%s dw0=0x%x' % (PRIM.get(pt, pt), SRCSEL.get(ss), IDXSZ.get(isz, isz), w0)
        s += ' NUM_INSTANCES=%d NUM_INDICES=%d' % (pl[1], pl[2]) if cnt >= 3 else ''
        if cnt >= 4:
            s += ' FIRST_INDX=%d' % pl[3]
        if cnt >= 7:
            a = pl[4] | (pl[5] << 32)
            s += ' INDX_BASE=%s MAX_INDICES=%d' % (a40(a), pl[6])
            if ss == 0:
                esz = {0: 1, 1: 2, 2: 4}.get(isz, 2)
                ctx.add(i + 5, pn, 'DRAW_INDX_OFFSET INDX_BASE (SRC=DMA)', a, 'R', 'PC/VFD(index fetch)', size=pl[6] * esz, note='MAX_INDICES=%d idx=%s' % (pl[6], IDXSZ.get(isz)))
            else:
                ctx.add(i + 5, pn, 'DRAW_INDX_OFFSET INDX_BASE (SRC=%s: не читается?)' % SRCSEL.get(ss), a, 'R?', 'PC/VFD', size=pl[6], note='SRC!=DMA -> адрес вероятно игнорируется [г]')
        d(s)
        ctx.draws.append((sec['gva'], i, pt, ss, cnt))
    elif op in (0x32, 0x34, 0x36):
        w0 = pl[0]
        dst = w0 & 0x3fff
        st = (w0 >> 14) & 3
        ss = (w0 >> 16) & 3
        sb = (w0 >> 18) & 0xf
        nu = (w0 >> 22) & 0x3ff
        s = 'LOAD_STATE6 DST_OFF=0x%x %s %s %s NUM_UNIT=%d' % (dst, STATE_TYPE.get(st), STATE_SRC.get(ss), STATE_BLOCK.get(sb, sb), nu)
        d(s)
        if ss == 2:
            a = (pl[1] & ~3) | (pl[2] << 32)
            d('  EXT_SRC_ADDR=%s (читает CP/HLSQ; размер NUM_UNIT=%d единиц)' % (a40(a), nu))
            ctx.add(i + 2, pn, 'LOAD_STATE6 INDIRECT %s %s' % (STATE_TYPE.get(st), STATE_BLOCK.get(sb)), a, 'R', 'CP/HLSQ(state load)', size=None, note='NUM_UNIT=%d DST_OFF=0x%x' % (nu, dst))
        elif ss == 0:
            data = pl[3:]
            d('  DIRECT payload %d dw: ' % len(data) + ' '.join('%08x' % x for x in data))
            if st == 2:  # UBO descriptors: 2 dw each: BASE_LO, BASE_HI(0-16) SIZE(17-31)
                for k in range(0, len(data) - 1, 2):
                    lo, hi = data[k], data[k + 1]
                    if lo or hi:
                        a = lo | ((hi & 0x1ffff) << 32)
                        szv = (hi >> 17) * 16
                        d('  UBO[%d] BASE=%s SIZE=0x%x B (hi=0x%08x)' % (dst + k // 2, a40(a), szv, hi))
                        ctx.add(i + 1 + 3 + k, pn, 'LOAD_STATE6 DIRECT UBO[%d] %s' % (dst + k // 2, STATE_BLOCK.get(sb)), a, 'R', 'SP(UBO fetch)', size=szv, note='UBO descriptor')
            elif st == 3 or sb in (0, 1, 2, 3, 4, 5):
                d('  (дескрипторы текстур/IBO — декодировать по домену A6XX_TEX_CONST/IBO)')
        elif ss == 1:
            d('  BINDLESS dw1=0x%08x dw2=0x%08x (читает дескрипторы из SP_*_BINDLESS_BASE; адрес в IB отсутствует) [г]' % (pl[1], pl[2]))
            ctx.add(i + 2, pn, 'LOAD_STATE6 BINDLESS %s' % STATE_BLOCK.get(sb), 0, 'R?', 'SP', note='адрес через SP_BINDLESS_BASE; dw1=0x%x' % pl[1])
        elif ss == 3:
            d('  UBO-source dw1=0x%08x dw2=0x%08x: копирует из UBO (адрес — в дескрипторе UBO, ранее загруженном LOAD_STATE6/ST6_UBO) [г]' % (pl[1], pl[2]))
            ctx.add(i + 2, pn, 'LOAD_STATE6 src=UBO %s' % STATE_BLOCK.get(sb), 0, 'R?', 'CP/SP', note='адрес в дескрипторе UBO; dw1=0x%x' % pl[1])
    elif op == 0x50:
        a = pl[1] | (pl[2] << 32)
        d('(Mesa: CP_START_BIN [г]) BIN_COUNT=%d PREFIX_ADDR=%s PREFIX_DWORDS=0x%x BODY_DWORDS=0x%x' % (pl[0], a40(a), pl[3], pl[4]))
        if a:
            ctx.add(i + 2, pn, 'CP_START_BIN PREFIX_ADDR', a, 'R', 'CP(prefix IB fetch)', size=pl[3] * 4, note='PREFIX_DWORDS=0x%x' % pl[3])
    elif op == 0x51:
        d('(Mesa: CP_END_BIN [г])')
    elif op == 0x65:
        m = pl[0] & 0xf
        d('SET_MARKER value=0x%x MODE=%s%s' % (pl[0], MARKERS.get(m, '?'), ' +bits 0x%x' % (pl[0] & ~0xf) if pl[0] & ~0xf else ''))
    elif op == 0x64:
        d('SET_VISIBILITY_OVERRIDE %d' % pl[0])
    elif op == 0x63:
        d('SET_MODE %d' % pl[0])
    elif op in (0x23, 0x1d):
        d('SKIP_IB2_ENABLE %d' % pl[0])
    elif op in (0x13, 0x26, 0x1a, 0x19):
        d('payload: ' + ' '.join('%08x' % x for x in pl))
    elif op in (0x3d, 0x3e, 0x42, 0x3c, 0x44, 0x45, 0x47, 0x28, 0x29, 0x2a, 0x33, 0x55, 0x73, 0x4f, 0x2f):
        d('(не встречается в снятых IB, если ниже есть строки — разобрать вручную) ' + ' '.join('%08x' % x for x in pl))
        for k in range(len(pl) - 1):
            if 0x24 <= pl[k + 1] <= 0x2f and pl[k] >= 0x1000:
                ctx.add(i + 1 + k, pn, 'ADDR-LIKE in ' + nm, pl[k] | (pl[k + 1] << 32), 'R?', 'CP', note='эвристика')
    else:
        d('payload: ' + ' '.join('%08x' % x for x in pl))
        for k in range(len(pl) - 1):
            if 0x24 <= pl[k + 1] <= 0x2f and pl[k] >= 0x1000:
                ctx.add(i + 1 + k, pn, 'ADDR-LIKE in ' + nm, pl[k] | (pl[k + 1] << 32), 'R?', 'CP', note='эвристика')
    return None


def walk_ib(ctx, sec, depth=0):
    sec['used'] = True
    sec['name'] = ('%s %s' % (sec['kind'], a40(sec['gva'])))
    ctx.cur = sec
    w = sec['words']
    ctx.L('')
    ctx.L('=' * 100)
    ctx.L('%s pa=0x%x declared=%s dw captured=%d dw tag=%s%s' % (sec['name'], sec['pa'], ('?' if sec.get('n_unknown') else sec['n']), sec['captured'], sec.get('tag'),
          ('  *** СНЯТО ТОЛЬКО %d из %d слов (%.1f%%) ***' % (sec['captured'], sec['n'], 100.0 * sec['captured'] / sec['n'])) if (sec['captured'] < sec['n'] and not sec.get('n_unknown')) else ''))
    ctx.L('=' * 100)
    i = 0
    pk = []
    nxt = []
    while i < len(w):
        h = w[i]
        t = h >> 28
        if t == 7:
            cnt = h & 0x3fff
            op = (h >> 16) & 0x7f
            if i + 1 + cnt > len(w):
                ctx.L('%s +0x%03x [%4d] PKT7 op=0x%02x cnt=%d  ОБРЕЗАН ДАМПОМ (есть %d из %d слов)' % (sec['name'], 4 * i, i, op, cnt, len(w) - i - 1, cnt))
                sec['trunc_pkt'] = (i, op, cnt, len(w) - i - 1)
                break
            pl = w[i + 1:i + 1 + cnt]
            r = do_pkt7(ctx, sec, i, op, cnt, pl, h)
            pk.append((i, 'P7', op, cnt, pl))
            if r and r[0] == 'call':
                tgt = find_ib(ctx, r[1])
                if tgt is not None and not tgt['used']:
                    walk_ib(ctx, tgt, depth + 1)
                    ctx.cur = sec
                    ctx.L('')
                    ctx.L('---- возврат в %s ----' % sec['name'])
                elif tgt is not None:
                    ctx.L('    (повторный вызов уже разобранного IB %s; содержимое то же по дампу)' % tgt['name'])
            i += 1 + cnt
        elif t in (4, 5):
            cnt = h & 0x7f
            reg = (h >> 8) & 0x7ffff
            ok = par(cnt) == ((h >> 7) & 1) and par(reg) == ((h >> 27) & 1)
            if i + 1 + cnt > len(w):
                ctx.L('%s +0x%03x [%4d] PKT4 reg=0x%x cnt=%d  ОБРЕЗАН ДАМПОМ' % (sec['name'], 4 * i, i, reg, cnt))
                sec['trunc_pkt'] = (i, 'P4:%x' % reg, cnt, len(w) - i - 1)
                break
            do_pkt4(ctx, sec, i, reg, cnt, w[i + 1:i + 1 + cnt])
            pk.append((i, 'P4', reg, cnt, w[i + 1:i + 1 + cnt]))
            i += 1 + cnt
        else:
            ctx.L('%s +0x%03x [%4d] ???? 0x%08x (не PKT4/PKT7)' % (sec['name'], 4 * i, i, h))
            sec['bad'] = (i, h)
            break
    sec['pk'] = pk
    ctx.tails[sec['gva']] = pk[-8:]
    ctx.L('---- конец %s: пакетов %d, слов разобрано %d из %d (declared %d) ----' % (sec['name'], len(pk), i, len(w), sec['n']))


def run(ep, fn, refs):
    secs = load_dump(fn)
    if ep in FLAT_IB1:
        ff, gva, pa, n = FLAT_IB1[ep]
        fl = load_flat(ff, gva, pa, n)
        w = fl['words']
        fl['captured'] = len(w)
        fl['tag'] = None
        if len(w) >= 3 and (w[0] >> 28) == 7 and ((w[0] >> 16) & 0x7f) == 0x10:
            fl['tag'] = ((tag4(w[1]) or '') + ' ' + (tag4(w[2]) or '')).strip()
        secs.insert(0, fl)
        for k, s in enumerate(secs):
            s['order'] = k
    ctx = Ctx(refs, ep, secs)
    ib1 = [s for s in secs if s['kind'] == 'IB1']
    if ib1:
        walk_ib(ctx, ib1[0])
        for s in secs:  # непройденные IB2 (не вызваны из снятого IB1)
            if not s['used']:
                ctx.L('')
                ctx.L('!!! IB2 %s не вызван из снятого IB1 - разбор отдельно' % a40(s['gva']))
                walk_ib(ctx, s)
    else:
        for s in secs:
            ctx.state = {}  # у IB2 без IB1 порядок исполнения неизвестен: состояние регистров не переносим
            walk_ib(ctx, s)
    return ctx


def main():
    outdir = os.path.dirname(os.path.abspath(__file__))
    for a in sys.argv[1:]:
        if a.startswith('--out='):
            outdir = a[6:]
    refs = Refs()
    res = {}
    for ep, fn in DUMPS:
        ctx = run(ep, fn, refs)
        res[ep] = ctx
        open(os.path.join(outdir, 'decoded-%s.txt' % ep), 'w', encoding='utf-8').write('\n'.join(ctx.lines) + '\n')
    return res, refs



def classify(ep, a):
    lo, hi = FREED[ep]
    f = floor64k(a)
    r = []
    if lo <= a <= hi:
        r.append('IN_FREED')
    if lo <= f <= hi:
        r.append('FLOOR64K_IN_FREED')
    if (f + 0xffff >= lo and f <= hi) and not (lo <= a <= hi):
        r.append('WIN64K_OVERLAPS_FREED')
    if a == FAR[ep]:
        r.append('==FAR')
    if f == FAR[ep]:
        r.append('FLOOR64K==FAR')
    return ','.join(r)


def addr_table(ctx):
    rows = []
    for r in ctx.addrs:
        a = r['addr']
        rows.append(r)
    return rows


def dump_addrs(ctx, path):
    with open(path, 'w', encoding='utf-8') as f:
        f.write('ep\tib\ttag\toff_dw\tpkt_va\tpkt\twhat\taddr\tzone\trw\tclient\tsize\tmod64k\tfloor64k\tflags\tnote\n')
        for r in ctx.addrs:
            a = r['addr']
            f.write('\t'.join(str(x) for x in (r['ep'], a40(r['ib']), r['ibtag'] or '', r['off'], a40(r['pva']), r['pkt'], r['what'], a40(a), '0x%02x' % (a >> 32),
                    r['rw'], r['client'], r['size'] if r['size'] is not None else '', '0x%04x' % (a & 0xffff), a40(floor64k(a)), classify(ctx.ep, a), r['note'])) + '\n')



# ---------------------------------------------------------------------------
# отчётные таблицы (markdown)
# ---------------------------------------------------------------------------
def md_row(cells):
    return '| ' + ' | '.join(str(c).replace('|', '\\|') for c in cells) + ' |'


def zone_name(a):
    z = a >> 32
    return {0x23: 'Z23', 0x24: 'Z24(поверхности)', 0x27: 'Z27(индексы?)', 0x28: 'Z28(вершины?)', 0x29: 'Z29(команды/состояния/шейдеры/UBO)', 0x00: 'null'}.get(z, 'Z%02x' % z)


def ib_overview(ctx):
    out = [md_row(['#', 'вид', 'GPU VA', 'PA (дамп)', 'declared dw', 'снято dw', '% снято', 'тег NOP', 'пакетов', 'примечание']), md_row(['---'] * 10)]
    for s in ctx.secs:
        note = []
        if s.get('dump_words'):
            note.append('плоский дамп L0x%x; размер IB1 = 0x%x dw по кольцу (батч fence 235, PLAN.md), слова %d..%d дампа — остаток прежнего батча, не декодируются' % (s['dump_words'], s['n'], s['n'], s['dump_words'] - 1))
        if s['captured'] < s['n']:
            note.append('СНЯТ ТОЛЬКО НАЧАЛЬНЫЙ БЛОК; остаток %d dw = %d B' % (s['n'] - s['captured'], 4 * (s['n'] - s['captured'])))
        if s.get('trunc_pkt'):
            i, op, cnt, have = s['trunc_pkt']
            note.append('последний пакет +0x%x (%s cnt=%s) обрезан: есть %d из %s dw' % (4 * i, op if isinstance(op, str) else 'op 0x%02x' % op, cnt, have, cnt))
        if s.get('tag') is None and s['kind'] == 'IB2':
            note.append('без NOP-тега: похоже на группу состояния (IB вызывается дважды)')
        out.append(md_row([s['order'], s['kind'], a40(s['gva']), '0x%x' % s['pa'], s['n'], s['captured'], '%.1f' % (100.0 * s['captured'] / s['n']),
                           s.get('tag') or '-', len(s.get('pk', [])), '; '.join(note)]))
    return '\n'.join(out)


def uniq_addr_table(ctx, skip_ib_calls=False):
    groups = collections.OrderedDict()
    for r in ctx.addrs:
        if r['addr'] == 0:
            continue
        key = r['addr']
        g = groups.setdefault(key, dict(whats=collections.OrderedDict(), where=[], rw=set(), cl=set(), size=set(), notes=set()))
        g['whats'][r['what']] = g['whats'].get(r['what'], 0) + 1
        g['where'].append('%s+0x%x' % (r['ibtag'].split()[-1] if r['ibtag'] else a40(r['ib'])[5:], 4 * r['off']))
        g['rw'].add(r['rw'])
        g['cl'].add(r['client'])
        if r['size'] is not None:
            g['size'].add(r['size'])
    rows = []
    for a in sorted(groups, key=lambda x: (x >> 32, x)):
        g = groups[a]
        fl = classify(ctx.ep, a)
        w = '; '.join('%s x%d' % (k, v) for k, v in g['whats'].items())
        rows.append(md_row([a40(a), zone_name(a), w, '/'.join(sorted(g['rw'])), '/'.join(sorted(g['cl'])),
                            ','.join('0x%x' % x for x in sorted(g['size'])) or '-', '0x%04x' % (a & 0xffff), a40(floor64k(a)), fl or '-',
                            ', '.join(g['where'][:4]) + (' (+%d)' % (len(g['where']) - 4) if len(g['where']) > 4 else '')]))
    head = md_row(['адрес', 'зона', 'регистр/пакет (кол-во)', 'R/W', 'блок GPU [г]', 'размер B', 'addr & 0xFFFF', 'addr & ~0xFFFF', 'флаги проверки', 'где (IB-тег+смещение байт)'])
    return '\n'.join([head, md_row(['---'] * 10)] + rows)


def blit_table(ctx, refs):
    ef = refs.enums['a6xx_format']
    et = refs.enums['a6xx_tile_mode']
    out = []
    for k, b in enumerate(ctx.blits):
        info = b['dst_info'] or 0
        fmt = info & 0xff
        tile = (info >> 8) & 3
        fl = (info >> 12) & 1
        pitch = ((b['dst_pitch_raw'] or 0) & 0xffff) << 6
        x0, y0 = dec_xy(b['tl'] or 0)
        x1, y1 = dec_xy(b['br'] or 0)
        bpp = fmt_bytes_per_px(ef.get(fmt))
        base = b['dst']
        out.append('**2D-блит #%d: %s IB2 %s +0x%x (пакет CP_BLIT, op=%d %s)**' % (k + 1, ctx.ep, a40(b['ib']), 4 * b['off'], b['op'], BLITOP.get(b['op'], '?')))
        out.append('')
        rb = b['rb_blit_cntl'] or 0
        out.append('- RB_2D_BLIT_CNTL=0x%08x: %s' % (rb, refs.fmt_fields(rb, refs.bitsets['a6xx_2d_blit_cntl'])))
        out.append('- RB_2D_DST_INFO=0x%x: формат=%s, тайлинг=%s, FLAGS(UBWC)=%d, SRGB=%d' % (info, ef.get(fmt), et.get(tile, tile), fl, (info >> 13) & 1))
        out.append('- RB_2D_DST=%s (кратность 64 КиБ: %s; addr&0xFFFF=0x%04x); PITCH=%d B (raw 0x%x << 6)' % (a40(base), 'ДА' if not base & 0xffff else 'НЕТ', base & 0xffff, pitch, b['dst_pitch_raw'] or 0))
        out.append('- прямоугольник назначения GRAS_2D_DST_TL/BR (BR включительно): X %d..%d, Y %d..%d = %dx%d px; bpp=%s' % (x0, x1, y0, y1, x1 - x0 + 1, y1 - y0 + 1, bpp))
        if bpp:
            if tile == 0:
                lo = base + y0 * pitch + x0 * bpp
                hi = base + y1 * pitch + (x1 + 1) * bpp
                out.append('- [Ф по формуле] линейный: затрагивает [%s, %s) (%d B, %d стр.)' % (a40(lo), a40(hi), hi - lo, (hi - lo + 4095) // 4096))
                out.append('- строки RMW: границы по строке в пределах pitch; все адреса >= RB_2D_DST (смещения неотрицательны)')
            else:
                th = 32
                r0 = (y0 // th) * th
                r1 = -(-(y1 + 1) // th) * th
                lo = base + r0 * pitch
                hi = base + r1 * pitch
                out.append('- [г консервативно] тайлинг %s: строки округлены до %d -> [%s, %s) (%d B)' % (et.get(tile), th, a40(lo), a40(hi), hi - lo))
        out.append('- FLAGS: RB_2D_DST_FLAGS(0x8c20..) в пакетах НЕ записывается (блок 0x8c17 cnt=9 покрывает 0x8c17..0x8c1f); FLAGS-бит INFO=%d; плоскости PLANE1/2=%s/%s (нулевые)' % (fl, a40(b['dst_plane1'] or 0), a40(b['dst_plane2'] or 0)))
        sinfo = b['src_info']
        solid = bool(rb & 0x80)
        out.append('- источник: SOLID_COLOR=%d -> %s; SP_PS_2D_SRC_INFO=0x%x, SP_PS_2D_SRC=%s, SIZE=0x%x, PITCH raw 0x%x, SP_PS_2D_SRC_FLAGS=%s; SRC_TL/BR X/Y=%s' %
                   (1 if solid else 0, 'источник НЕ читается (заливка цветом C0..C3=%s)' % ','.join('0x%x' % (x or 0) for x in b['solid']) if solid else 'ЧИТАЕТСЯ', sinfo or 0, a40(b['src'] or 0), b['src_size'] or 0,
                    b['src_pitch_raw'] or 0, a40(b['src_flags'] or 0), [b['src_tlx'], b['src_brx'], b['src_tly'], b['src_bry']]))
        out.append('- SP_2D_DST_FORMAT(0xacc0)=%s' % (('0x%08x' % b['sp_2d_dst_fmt']) if b['sp_2d_dst_fmt'] is not None else 'не записан'))
        f = floor64k(base)
        lo_f, hi_f = FREED[ctx.ep]
        out.append('- окно CCU 64 КиБ: [%s, %s); страниц до RB_2D_DST внутри окна: %d; FAR %s; floor64K(RB_2D_DST)==FAR: %s; floor64K в диапазоне %s [%s..%s]: %s' %
                   (a40(f), a40(f + 0x10000), (base - f) // 4096, a40(FAR[ctx.ep]), 'ДА' if f == FAR[ctx.ep] else 'нет', 'снятом' if ctx.ep == 'e1cz' else 'проверки', a40(lo_f), a40(hi_f), 'ДА' if lo_f <= f <= hi_f else 'нет'))
        m = b['mrt0']
        if m['base']:
            out.append('- RB_MRT[0] к моменту блита: BASE=%s INFO=0x%x' % (a40(m['base']), m['info'] or 0))
        out.append('')
    return '\n'.join(out)


def rblit_table(ctx, refs):
    ef = refs.enums['a6xx_format']
    et = refs.enums['a6xx_tile_mode']
    out = [md_row(['IB (тег)', 'пакет', 'RB_BLIT_INFO', 'DST_INFO (формат/тайл/FLAGS)', 'RB_BLIT_DST', 'PITCH B', 'FLAG_DST', 'SCISSOR TL..BR', 'охват по строкам [г]', 'addr&0xFFFF', 'floor64K', 'флаги проверки']), md_row(['---'] * 12)]
    for b in ctx.rblits:
        di = b['dst_info'] or 0
        dfs = refs.fmt_fields(di, refs.regs[0x88d7].fields)
        d = b['dst'] or 0
        x1, y1 = dec_xy(b['br'] or 0)
        x0, y0 = dec_xy(b['tl'] or 0)
        out.append(md_row([a40(b['ib']) + ' ' + (b['tag'] or ''), '+0x%x CP_EVENT_WRITE BLIT' % (4 * b['off']), '0x%x [%s]' % (b['info'] or 0, refs.fmt_fields(b['info'] or 0, [f for f in refs.regs[0x88e3].fields])),
                           '0x%x [%s]' % (di, dfs), a40(d), ((b['pitch'] or 0) & 0xffff) << 6, a40(b['flag_dst'] or 0), '(%d,%d)..(%d,%d)' % (x0, y0, x1, y1),
                           '[%s, %s)' % (a40(d), a40(d + ((y1 + 32) // 32 * 32) * (((b['pitch'] or 0) & 0xffff) << 6))),
                           '0x%04x' % (d & 0xffff), a40(floor64k(d)), classify(ctx.ep, d) or '-']))
    return '\n'.join(out)


ALIGN_REGS = [
    # (offset, имя) — регистры «целей рендера/адресов» для таблицы выравнивания
    (0x8c18, 'RB_2D_DST'), (0x8c1b, 'RB_2D_DST_PLANE1'), (0x8c1e, 'RB_2D_DST_PLANE2'), (0x8c20, 'RB_2D_DST_FLAGS'), (0x8c23, 'RB_2D_DST_FLAGS_PLANE'),
    (0x88d8, 'RB_BLIT_DST'), (0x88dc, 'RB_BLIT_FLAG_DST'), (0x8825, 'RB_MRT[0].BASE'), (0x8903, 'RB_MRT_FLAG_BUFFER[0].ADDR'), (0x8875, 'RB_DEPTH_BUFFER_BASE'),
    (0x8884, 'RB_STENCIL_BUFFER_BASE'), (0x8900, 'RB_DEPTH_FLAG_BUFFER_BASE'), (0x88f1, 'RB_UNK_FLAG_BUFFER_BASE'), (0x8927, 'RB_SAMPLE_COUNT_ADDR'),
    (0x8e51, 'RB_UNKNOWN_8E51'), (0x8103, 'GRAS_LRZ_BUFFER_BASE'), (0x8106, 'GRAS_LRZ_FAST_CLEAR_BUFFER_BASE'), (0xb4c2, 'SP_PS_2D_SRC'), (0xb4ca, 'SP_PS_2D_SRC_FLAGS'),
]


def align_table(refs, ctxs):
    out = [md_row(['регистр (offset)', 'тип в xml', 'align (байт)', 'нижних бит игнорируется', 'игнорирует 16 бит?', 'shr/low-поля', 'записан в IB (E1cz / E1cy)', 'значения: addr&0xFFFF']), md_row(['---'] * 8)]
    seen = {}
    for ep, ctx in ctxs.items():
        for r in ctx.addrs:
            seen.setdefault(r['what'].split('(')[0], {}).setdefault(ep, set()).add(r['addr'])
    for off, nm in ALIGN_REGS:
        info = refs.regs.get(off)
        if info is None:
            out.append(md_row(['0x%04x %s' % (off, nm), '?', '?', '?', '?', '?', '-', '-']))
            continue
        al = info.align
        bits = (al.bit_length() - 1) if al else 0
        vals = []
        for ep in ctxs:
            s = set()
            for r in ctxs[ep].addrs:
                if r['what'] == info.name:
                    s.add(r['addr'])
            if s:
                vals.append('%s: %s' % (ep, ', '.join('%s(0x%04x)' % (a40(a), a & 0xffff) for a in sorted(s))))
        out.append(md_row(['0x%04x %s' % (off, info.name), info.type or '-', al if al else 'нет', '%d (<= %d B)' % (bits, 1 << bits) if al else 'не задано',
                           'ДА' if al and al >= 0x10000 else 'нет', '-', '; '.join(vals) or 'не записывался', '; '.join('0x%04x' % (a & 0xffff) for ep in ctxs for r in ctxs[ep].addrs if r['what'] == info.name for a in [r['addr']] if a)[:120] or '-']))
    return '\n'.join(out)


def tails_table(ctx):
    out = []
    for s in ctx.secs:
        pk = s.get('pk', [])
        out.append('- **%s %s (%s)**%s:' % (s['kind'], a40(s['gva']), s.get('tag') or 'без тега', ' [СНЯТ ЧАСТИЧНО: хвост снятого фрагмента, НЕ конец IB]' if (s['captured'] < s['n'] or s.get('n_unknown')) else ''))
        for (i, kind, op, cnt, pl) in pk[-5:]:
            if kind == 'P7':
                nm = OPS.get(op, ('op_0x%02x' % op, '?'))[0]
                extra = ''
                if op == 0x46:
                    extra = ' EVENT=%s' % EVENTS.get(pl[0] & 0x7f, hex(pl[0] & 0x7f))
                    if cnt >= 3:
                        extra += ' ADDR=%s' % a40(pl[1] | pl[2] << 32)
                elif op == 0x65:
                    extra = ' MARKER=%s' % MARKERS.get(pl[0] & 0xf, hex(pl[0]))
                elif op == 0x3f:
                    extra = ' -> %s size %d dw' % (a40(pl[0] | pl[1] << 32), pl[2] & 0xfffff)
                elif op == 0x38:
                    extra = ' DRAW'
                out.append('  - +0x%03x %s(0x%02x) cnt=%d%s' % (4 * i, nm, op, cnt, extra))
            else:
                r = refs_g.regs.get(op)
                out.append('  - +0x%03x PKT4 reg 0x%04x %s cnt=%d' % (4 * i, op, r.name if r else '?', cnt))
        if s.get('trunc_pkt'):
            out.append('  - (после снятого фрагмента: обрезанный пакет %s)' % (s['trunc_pkt'],))
    return '\n'.join(out)


def raw_scan(ctx):
    """прямой поиск по ВСЕМ словам IB: пары (lo,hi) с масками (дескрипторы: lo&~0x1f, hi&0x1ffff)"""
    lo_f, hi_f = FREED[ctx.ep]
    got = collections.OrderedDict()
    for s in ctx.secs:
        w = s['words']
        for k in range(len(w) - 1):
            for mask in (0xffffffff, 0xffffffe0, 0xfffffffc):
                for hmask in (0xffffffff, 0x1ffff):
                    a = (w[k] & mask) | ((w[k + 1] & hmask) << 32)
                    if (a >> 32) != 0x24:
                        continue
                    inr = lo_f <= a <= hi_f
                    fl = lo_f <= floor64k(a) <= hi_f
                    if inr or fl:
                        key = (a40(s['gva']), 4 * k, a40(a))
                        got.setdefault(key, []).append('mask=%x/%x' % (mask, hmask))
    return ['%s +0x%x -> %s [в диапазоне: %s; floor64K в диапазоне: %s] маски: %s' % (k[0], k[1], k[2], 'ДА' if lo_f <= int(k[2].replace('_', ''), 16) <= hi_f else 'нет', 'ДА', ' '.join(v[:2])) for k, v in got.items()]


def far_window_scan(ctx):
    """все адреса в окне 64 КиБ, содержащем FAR"""
    f = floor64k(FAR[ctx.ep])
    rows = {}
    for r in ctx.addrs:
        a = r['addr']
        if f <= a < f + 0x10000:
            rows.setdefault(a, []).append(r['what'] + '@' + (r['ibtag'] or a40(r['ib'])))
    return rows


def not_in_ib_reads(ctx):
    """чтения по адресам, которых нет в 0x24 и надо дочитать: группируем по смыслу"""
    out = []
    seen = set()
    for r in ctx.addrs:
        if r['addr'] == 0:
            continue
        if r['rw'] not in ('R', 'R?'):
            continue
        key = (r['addr'], r['what'])
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out



def pool_extents(ctx):
    """объединение извлекаемых групп SET_DRAW_STATE и IB-вызовов в непрерывные экстенты (для дочитывания)"""
    ext = []
    for r in ctx.addrs:
        if r['what'].startswith('SET_DRAW_STATE group') and r['size']:
            ext.append((r['addr'], r['addr'] + r['size'], r['ibtag'] or ''))
    ext.sort()
    merged = []
    for a, b, t in ext:
        if merged and a <= merged[-1][1] + 0x40:
            merged[-1][1] = max(merged[-1][1], b)
            merged[-1][2] += 1
        else:
            merged.append([a, b, 1])
    return ext, merged


def marker_event_seq(ctx):
    out = []
    for s in ctx.secs:
        seq = []
        for (i, kind, op, cnt, pl) in s.get('pk', []):
            if kind != 'P7':
                continue
            if op == 0x65:
                seq.append('MARKER:%s' % MARKERS.get(pl[0] & 0xf, hex(pl[0])) + ('(0x%x)' % pl[0] if pl[0] & ~0xf else ''))
            elif op == 0x46:
                ev = EVENTS.get(pl[0] & 0x7f, hex(pl[0] & 0x7f))
                seq.append('EVT:%s%s' % (ev, ('@' + a40(pl[1] | pl[2] << 32) + '=0x%x' % pl[3]) if cnt >= 4 else ''))
            elif op == 0x2c:
                seq.append('BLIT_OP:%s' % BLITOP.get(pl[0] & 0xf))
            elif op == 0x14:
                seq.append('WAIT_MEM_GTE@%s>=0x%x' % (a40(pl[1] | pl[2] << 32), pl[3]))
            elif op == 0x50:
                seq.append('START_BIN')
            elif op == 0x51:
                seq.append('END_BIN')
            elif op in (0x3f,):
                seq.append('IB->%s' % a40(pl[0] | pl[1] << 32)[5:])
            elif op == 0x38:
                seq.append('DRAW')
            elif op == 0x23 or op == 0x1d:
                seq.append('SKIP_IB2=%d' % pl[0])
        out.append('- **%s %s (%s)**%s: %s' % (s['kind'], a40(s['gva']), s.get('tag') or 'без тега', ' [частично]' if s['captured'] < s['n'] else '', ' > '.join(seq)))
    return '\n'.join(out)


def rb_inventory(ctx_all, refs):
    rows = {}
    for ep, ctx in ctx_all.items():
        for r, lst in ctx.regw.items():
            info = refs.regs.get(r)
            nm = info.name if info else '?UNK_%04x' % r
            if not (nm.startswith('RB_') or (info is None and 0x8800 <= r <= 0x8fff)):
                continue
            for (ib, i, v) in lst:
                rows.setdefault((r, nm), {}).setdefault(ep, collections.Counter())[v] += 1
    out = [md_row(['offset', 'регистр', 'тип/align в xml', 'E1cz: значения (x кол-во)', 'E1cy: значения (x кол-во)']), md_row(['---'] * 5)]
    for (r, nm) in sorted(rows):
        info = refs.regs.get(r)
        ty = (info.type or '-') + ((' align=%d' % info.align) if info and info.align else '') if info else '-'
        cells = []
        for ep in ('e1cz', 'e1cy'):
            c = rows[(r, nm)].get(ep)
            if not c:
                cells.append('-')
                continue
            vs = []
            for v, n in c.most_common(4):
                vs.append(('%s x%d' % (a40(v), n)) if (info and info.size == 2 and info.kind != 'hi') else ('0x%x x%d' % (v, n)))
            if len(c) > 4:
                vs.append('...(+%d)' % (len(c) - 4))
            cells.append('; '.join(vs))
        out.append(md_row(['0x%04x' % r, nm, ty] + cells))
    return '\n'.join(out)


def z24_table(ctx_all):
    out = [md_row(['эп.', 'адрес', 'регистр/пакет', 'IB (тег)+смещение', 'addr&0xFFFF', 'страниц до адреса в окне 64К', 'floor64K', 'в снятом диапазоне / floor64K / ==FAR']), md_row(['---'] * 8)]
    for ep, ctx in ctx_all.items():
        lo, hi = FREED[ep]
        for r in ctx.addrs:
            a = r['addr']
            if (a >> 32) != 0x24:
                continue
            out.append(md_row([ep, a40(a), r['what'], '%s %s +0x%x' % (a40(r['ib']), r['ibtag'] or '', 4 * r['off']), '0x%04x' % (a & 0xffff), (a & 0xffff) // 4096, a40(floor64k(a)),
                               '%s / %s / %s' % ('ДА' if lo <= a <= hi else 'нет', 'ДА' if lo <= floor64k(a) <= hi else 'нет', 'ДА' if floor64k(a) == FAR[ep] else 'нет')]))
    return '\n'.join(out)


def family_table(ctx):
    fam = collections.OrderedDict()
    for r in ctx.addrs:
        if r['addr'] == 0:
            continue
        k = re.sub(r'\[\d+\]', '[i]', r['what'])
        k = re.sub(r'group \d+', 'group N', k)
        k = re.sub(r'UBO\[\d+\]', 'UBO[i]', k)
        g = fam.setdefault(k, dict(a=set(), n=0, rw=set(), cl=set(), sz=0))
        g['a'].add(r['addr'])
        g['n'] += 1
        g['rw'].add(r['rw'])
        g['cl'].add(r['client'])
        if r['size']:
            g['sz'] += r['size']
    out = [md_row(['семейство (регистр/пакет)', 'записей', 'уникальных адресов', 'зоны', 'R/W', 'блок [г]', 'мин..макс адрес', 'в 0x24-диапазонах E1cz/E1cy']), md_row(['---'] * 8)]
    for k, g in fam.items():
        aa = sorted(g['a'])
        out.append(md_row([k, g['n'], len(aa), ','.join(sorted(set('0x%02x' % (a >> 32) for a in aa))), '/'.join(sorted(g['rw'])), '/'.join(sorted(g['cl'])),
                           '%s .. %s' % (a40(aa[0]), a40(aa[-1])) if len(aa) > 1 else a40(aa[0]),
                           ('floor64K в снятом: %d' % sum(1 for a in aa if FREED[ctx.ep][0] <= floor64k(a) <= FREED[ctx.ep][1])) ]))
    return '\n'.join(out)


def read_list(ctx):
    """что дочитать на следующей остановке (адрес, длина, зачем)"""
    rows = []
    for s in ctx.secs:
        if s['captured'] < s['n']:
            rest_va = s['gva'] + 4 * s['captured']
            rows.append((rest_va, 4 * (s['n'] - s['captured']), 'остаток IB2 %s (%s): слов %d..%d из %d; страницы ВА надо переводить в ФА обходом (дамп был одной страницей [wc])' % (a40(s['gva']), s.get('tag'), s['captured'], s['n'] - 1, s['n'])))
    have = set(s['gva'] for s in ctx.secs)
    for r in ctx.addrs:
        if r['what'] == 'CP_INDIRECT_BUFFER' and r['addr'] not in have:
            rows.append((r['addr'], r['size'] or 0, 'IB2 вызван из %s (%s) +0x%x, но НЕ СНЯТ (%s)' % (a40(r['ib']), r['ibtag'] or '', 4 * r['off'], r['note'])))
            have.add(r['addr'])
    seen = set()
    for r in ctx.addrs:
        a = r['addr']
        if not a or (a >> 32) == 0x24:
            continue
        w = r['what']
        key = None
        if 'BINDLESS' in w and r['client'].startswith('SP') and not r['client'].startswith('SP/HLSQ'):
            key = ('desc', a)
            txt = 'bindless-набор %s (64-Б дескрипторы: базы текстур/IBO внутри)' % w.split('.')[0]
            sz = 0x1000
        elif w.startswith('LOAD_STATE6 INDIRECT'):
            key = ('shader', a)
            txt = 'шейдер/состояние для LOAD_STATE6 INDIRECT (%s)' % r['note']
            sz = 0x100
        elif w.startswith('LOAD_STATE6 DIRECT UBO'):
            key = ('ubo', a)
            txt = 'UBO (%s), размер из дескриптора' % w
            sz = r['size'] or 0x1000
        elif w.startswith('VFD_FETCH') and a:
            key = ('vb', a)
            txt = 'вершинный буфер (%s) %s' % (w, r['note'])
            sz = r['size'] or 0x100
        elif w.startswith('CP_START_BIN'):
            key = ('prefix', a)
            txt = 'префикс CP_START_BIN (%s)' % r['note']
            sz = r['size'] or 0x80
        elif w.startswith('DRAW_INDX_OFFSET'):
            key = ('idx', a)
            txt = 'индексный буфер: %s' % r['note']
            sz = r['size'] or 0x10
        elif w.startswith('CP_WAIT_MEM_GTE') or w.startswith('EVENT_WRITE'):
            key = ('ts', a & ~0xfff)
            txt = 'страница меток/fence (%s...)' % w
            sz = 0x1000
            a = a & ~0xfff
        elif w.startswith('VSC_'):
            key = ('vsc', a)
            txt = 'буфер VSC (%s)' % w
            sz = 0x100
        else:
            continue
        if key in seen:
            continue
        seen.add(key)
        rows.append((a, sz, txt))
    return rows


refs_g = None


def write_full_tables(res, outdir):
    for ep, ctx in res.items():
        txt = ['# %s: полная таблица адресов (сгенерировано ibdec.py)\n' % ep, uniq_addr_table(ctx), '\n## SET_DRAW_STATE группы (адрес, размер dw, IB)\n']
        ext, merged = pool_extents(ctx)
        for a, b, t in ext:
            txt.append('- %s  %d dw  %s' % (a40(a), (b - a) // 4, t))
        txt.append('\n## Объединённые экстенты групп (для дочитывания)\n')
        for a, b, n in merged:
            txt.append('- %s .. %s (%d B, групп: %d)' % (a40(a), a40(b), b - a, n))
        open(os.path.join(outdir, 'addr-table-%s.md' % ep), 'w', encoding='utf-8').write('\n'.join(txt) + '\n')


def main3():
    global refs_g
    res, refs = main()
    refs_g = refs
    outdir = os.path.dirname(os.path.abspath(__file__))
    for ep, ctx in res.items():
        dump_addrs(ctx, os.path.join(outdir, 'addrs-%s.tsv' % ep))
    write_full_tables(res, outdir)
    parts = {}
    for ep, ctx in res.items():
        parts['ib_' + ep] = ib_overview(ctx)
        parts['fam_' + ep] = family_table(ctx)
        parts['blit_' + ep] = blit_table(ctx, refs)
        parts['rblit_' + ep] = rblit_table(ctx, refs)
        parts['tails_' + ep] = tails_table(ctx)
        parts['seq_' + ep] = marker_event_seq(ctx)
        parts['raw_' + ep] = '\n'.join('- ' + h for h in raw_scan(ctx)) or 'ПУСТО'
        parts['win_' + ep] = '\n'.join('- %s: %s' % (a40(a), '; '.join(v)) for a, v in sorted(far_window_scan(ctx).items())) or 'ПУСТО'
        ext, merged = pool_extents(ctx)
        parts['pool_' + ep] = '\n'.join('- %s .. %s (%d B, групп: %d)' % (a40(a), a40(b), b - a, n) for a, b, n in merged)
        parts['pool_n_' + ep] = str(len(ext))
        rl = read_list(ctx)
        parts['read_' + ep] = '\n'.join('| %s | 0x%x | %s |' % (a40(a), sz, t) for a, sz, t in rl)
    parts['z24'] = z24_table(res)
    parts['align'] = align_table(refs, res)
    parts['rbinv'] = rb_inventory(res, refs)
    open(os.path.join(outdir, 'rb-regs-inventory.md'), 'w', encoding='utf-8').write('# Регистры RB_* (и неизвестные 0x88xx..0x8fxx), записанные в снятых IB (сгенерировано ibdec.py)\n\n' + parts['rbinv'] + '\n')
    out = []
    for k, v in parts.items():
        out.append('<<<%s>>>\n%s\n' % (k, v))
    open(os.path.join(outdir, 'report-tables.md'), 'w', encoding='utf-8').write('\n'.join(out))
    return res, refs


if __name__ == '__main__':
    main3()
