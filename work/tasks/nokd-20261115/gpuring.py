# -*- coding: utf-8 -*-
# gpuring.py - разбор кольца команд GPU (qcdx, A650) из дампа: по батчам (отправкам) показывает fence, смену корня таблиц страниц,
# адреса и размеры IB, запись завершения. Только чтение файлов на ПК.
#   python gpuring.py <файл.bin>                 двоичный дамп кольца (.writemem, 0x10000 байт = 0x4000 слов)
#   python gpuring.py --text <лог> [с_строки по_строку]   текст `dd` из лога kd (строки «адрес  d0 d1 d2 d3»)
#   ... --dump     дополнительно построчный разбор пакетов
#   ... --far <адрес36>   пометить IB, в диапазон которых попадает адрес сбоя (сравнение по младшим 36 битам)
# Раскладка батча известна из прошлых прогонов (RESULT-E1aw.md, E1be): COND_EXEC + NOP(тело), MEM_WRITE F+0 = fence, [SET_PROTECTED_MODE 0,
# WAIT_FOR_IDLE, SMMU_TABLE_UPDATE {ttbr lo, hi, asid}, REG_TO_MEM, SET_PROTECTED_MODE 1], ..., INDIRECT_BUFFER {lo, hi, слов}, EVENT_WRITE...,
# CACHE_FLUSH_TS -> F+8 = fence, NOP{ident}, CONTEXT_SWITCH_YIELD.
import re, struct, sys

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

OPS = {0x10: 'NOP', 0x13: 'WAIT_FOR_ME', 0x26: 'WAIT_FOR_IDLE', 0x3d: 'MEM_WRITE', 0x3e: 'REG_TO_MEM', 0x3f: 'INDIRECT_BUFFER',
       0x44: 'COND_EXEC', 0x46: 'EVENT_WRITE', 0x48: 'ME_INIT', 0x53: 'SMMU_TABLE_UPDATE', 0x55: 'op55', 0x56: 'SET_PSEUDO_REG',
       0x5f: 'SET_PROTECTED_MODE', 0x65: 'SET_MARKER', 0x66: 'SET_SECURE_MODE', 0x6b: 'CONTEXT_SWITCH_YIELD'}

def load_bin(p):
    d = open(p, 'rb').read()
    return list(struct.unpack('<%dI' % (len(d) // 4), d[:len(d) // 4 * 4]))

def load_text(p, a=None, b=None):
    out = []
    rx = re.compile(r'^\s*(?:\d+:\s*kd>\s*)?[0-9a-f]{8}`[0-9a-f]{8}\s+((?:[0-9a-f]{8}\s*){1,4})$', re.I)
    for n, l in enumerate(open(p, encoding='utf-8', errors='replace'), 1):
        if a and n < a: continue
        if b and n > b: break
        m = rx.match(l.rstrip('\r\n'))
        if m:
            out += [int(x, 16) for x in m.group(1).split()]
    return out

def packets(w, start, end):
    """Последовательный разбор слов w[start:end]; выдаёт (индекс, тип, опкод/регистр, полезная нагрузка)."""
    i = start
    prev_cond = False
    while i < end:
        h = w[i]
        t = h >> 28
        if t == 7:
            op = (h >> 16) & 0x7f; cnt = h & 0x7fff
            if op == 0x10 and prev_cond:            # NOP сразу после COND_EXEC накрывает тело батча: внутрь заходим
                yield (i, 'pkt7', op, [], cnt); i += 1; prev_cond = False; continue
            pl = w[i + 1:i + 1 + cnt]
            yield (i, 'pkt7', op, pl, cnt)
            prev_cond = (op == 0x44)
            i += 1 + cnt
        elif t == 4:
            cnt = h & 0x7f; reg = (h >> 8) & 0x7ffff
            yield (i, 'pkt4', reg, w[i + 1:i + 1 + cnt], cnt)
            prev_cond = False
            i += 1 + cnt
        else:
            yield (i, 'raw', h, [], 0)
            prev_cond = False
            i += 1

def q(lo, hi):
    return (hi << 32) | lo

def main(a):
    dump = '--dump' in a
    far = None
    if '--far' in a:
        far = int(a[a.index('--far') + 1].replace('`', ''), 16) & ((1 << 36) - 1)
    args = [x for x in a if not x.startswith('--')]
    if far is not None:
        args = [x for x in args if x != a[a.index('--far') + 1]]
    if '--text' in a:
        w = load_text(args[0], int(args[1]) if len(args) > 1 else None, int(args[2]) if len(args) > 2 else None)
    else:
        w = load_bin(args[0])
    n = len(w)
    print('слов: 0x%x' % n)
    starts = [i for i in range(n) if w[i] == 0x70c48006]
    print('батчей (заголовков COND_EXEC 70c48006): %d' % len(starts))
    w2 = w + w                                      # кольцо: батч может перейти через конец
    for bi, s in enumerate(starts):
        e = starts[bi + 1] if bi + 1 < len(starts) else s + 0x200
        info = {'fence': None, 'ttbr': None, 'ib': [], 'done': None, 'ident': None, 'yield': False, 'skip': None}
        for (i, kind, op, pl, cnt) in packets(w2, s, min(e, s + 0x400)):
            if dump:
                nm = OPS.get(op, 'op%02x' % op) if kind == 'pkt7' else ('reg 0x%x' % op if kind == 'pkt4' else 'raw')
                print('    %04x %-5s %-22s %s' % (i % n, kind, nm, ' '.join('%08x' % x for x in pl[:16])))
            if kind != 'pkt7':
                continue
            if op == 0x10 and not pl and cnt and info['skip'] is None:
                info['skip'] = cnt
            elif op == 0x3d and len(pl) >= 3 and info['fence'] is None:
                info['fence'] = (q(pl[0], pl[1]), pl[2])
            elif op == 0x53 and len(pl) >= 2:
                info['ttbr'] = (q(pl[0], pl[1]), pl[2] if len(pl) > 2 else None, cnt)
            elif op == 0x3f and len(pl) >= 3:
                info['ib'].append((q(pl[0], pl[1]), pl[2]))
            elif op == 0x46 and len(pl) >= 4 and (pl[0] & 0xff) == 4:
                info['done'] = (q(pl[1], pl[2]), pl[3], pl[0])
            elif op == 0x10 and len(pl) == 3:
                info['ident'] = pl
            elif op == 0x6b:
                info['yield'] = True
                break
        f = info['fence']; t = info['ttbr']; d = info['done']
        line = 'батч @0x%04x: fence=%s' % (s, ('%d (0x%x) -> 0x%x' % (f[1], f[1], f[0])) if f else '?')
        line += '; корень=%s' % (('0x%x asid=%s (%d слов)' % (t[0], t[1], t[2])) if t else 'без смены')
        line += '; IB=[%s]' % ', '.join('0x%x+0x%x слов' % (x[0], x[1]) for x in info['ib'])
        line += '; завершение=%s' % (('%d -> 0x%x' % (d[1], d[0])) if d else '?')
        if info['ident']:
            line += '; ident=%s' % ' '.join('%08x' % x for x in info['ident'])
        if not info['yield']:
            line += '; БЕЗ YIELD (батч неполный или перетёрт)'
        if far is not None:
            for (va, sz) in info['ib']:
                lo = va & ((1 << 36) - 1)
                if lo <= far < lo + sz * 4:
                    line += '; *** адрес сбоя внутри IB 0x%x (смещение 0x%x) ***' % (va, far - lo)
        print(line)
    return 0

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print('usage: gpuring.py <ring.bin> | --text <log> [from to]  [--dump] [--far <addr36>]')
        sys.exit(1)
    sys.exit(main(sys.argv[1:]))
