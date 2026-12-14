# -*- coding: utf-8 -*-
"""uhist.py <kd-log> <FAR36_hex> [--all] - история операций 11 (строки [U] пресета preset-e1cz.kd) для страницы сбоя SMMU.
Строка: [U] VA lvl start count flags time table pte.lo pte.hi (поля hex; обрезанная строка с 'Memory access error' разбирается до последнего целого поля).
FAR в записи обрезан до 36 бит -> 8 кандидатов VA = (k<<36)|FAR, k=0..7. Для каждого кандидата:
  1) записи уровня 0, чей диапазон [VA, VA + count*page) покрывает страницу (page = 64 КиБ при бите 3 флагов, иначе 4 КиБ);
  2) с --all: все записи уровня 0 по тому же 2-МиБ блоку (одна таблица L3).
Вид по первой DXGK_PTE: MAP (Valid) / ZPG (Valid+Zero: страница драйвера) / ZERO (Valid=0: запись обнуляется) / ? (PTE не прочитана).
Бит 0 флагов = одна запись на весь диапазон (точно). Иначе массив: [U] знает только первую, для страницы с i>0 пишется 'неизв.'.
Время: KUSER InterruptTime (100 нс); печатается и смещение от первой строки [U] в логе, с. Только чтение."""
import re, sys
log, far = sys.argv[1], int(sys.argv[2], 16) & 0xFFFFFFFFF
ALL = '--all' in sys.argv
recs = []
for n, line in enumerate(open(log, encoding='utf-8', errors='replace'), 1):
    m = re.search(r'\[U\] ((?:[0-9a-f]+ ?)+)', line)
    if not m:
        continue
    f = [int(x, 16) for x in m.group(1).split()]
    if len(f) < 5:
        continue
    va, lvl, start, cnt, fl = f[:5]
    t = f[5] if len(f) > 5 else None
    tbl = f[6] if len(f) > 6 else None
    pte = (f[7], f[8]) if len(f) > 8 else None
    recs.append(dict(n=n, va=va, lvl=lvl, start=start, cnt=cnt, fl=fl, t=t, tbl=tbl, pte=pte, cut='Memory access error' in line))
if not recs:
    print('строк [U] нет'); sys.exit(1)
t0 = next((r['t'] for r in recs if r['t'] is not None), 0)
print('строк [U]: %d (обрезанных %d, уровня 0: %d); FAR36 = 0x%x' % (len(recs), sum(r['cut'] for r in recs), sum(r['lvl'] == 0 for r in recs), far))
def kind(r, page=None):
    # lo: бит 0 Valid, бит 1 Zero (страница драйвера), hi = PFN (сверка arm64-reviewer 2026-11-16). Valid=0 -> драйвер пишет 0, hi не читает.
    if r['pte'] is None: return '?'
    lo = r['pte'][0]
    k = 'ZERO' if not (lo & 1) else ('ZPG' if lo & 2 else 'MAP')
    if page is not None and not (r['fl'] & 1):
        pg = 0x10000 if r['fl'] & 8 else 0x1000
        i = (page - r['va']) // pg
        if i > 0:
            k += '(PTE0; стр. i=%x неизв.)' % i
    return k
def show(r, mark='', page=None):
    pg = 0x10000 if r['fl'] & 8 else 0x1000
    ts = ('t=%x +%.3fs' % (r['t'], (r['t'] - t0) / 1e7)) if r['t'] is not None else 't=?'
    pte = ('pte=%x %x' % r['pte']) if r['pte'] else 'pte=?'
    print('  %s стр.%d %s %-4s VA %x..%x (n=%x, start=%x, fl=%x) %s tbl=%s' % (mark, r['n'], ts, kind(r, page), r['va'], r['va'] + r['cnt'] * pg - 1, r['cnt'], r['start'], r['fl'], pte, ('%x' % r['tbl']) if r['tbl'] else '?'))
for k in range(8):
    va = (k << 36) | far
    page = va & ~0xFFF
    blk = va & ~0x1FFFFF
    hit = [r for r in recs if r['lvl'] == 0 and r['va'] <= page < r['va'] + r['cnt'] * (0x10000 if r['fl'] & 8 else 0x1000)]
    near = [r for r in recs if r['lvl'] == 0 and (r['va'] & ~0x1FFFFF) == blk] if ALL else []
    if not hit and not near:
        continue
    print('k=%d VA 0x%x: покрывают страницу %d, по 2-МиБ блоку %d' % (k, va, len(hit), len(near)))
    for r in hit:
        show(r, '*', page)
    if ALL:
        for r in near:
            if r not in hit:
                show(r, ' ')
