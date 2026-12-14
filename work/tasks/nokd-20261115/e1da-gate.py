# -*- coding: utf-8 -*-
"""e1da-gate.py <kd-log> [start_byte] [nmin_hex=10] - ворота приёмки E1da: доля стартов MAP (строки [U]: уровень 0, fl&1==0, PTE0 Valid)
с VA, кратным 0x10000, по зонам (VA>>32). Только чтение. База E1cz (полный лог): см. PLAN E1da."""
import re, sys
from collections import defaultdict
log = sys.argv[1]; off = int(sys.argv[2]) if len(sys.argv) > 2 else 0
NMIN = int(sys.argv[3], 16) if len(sys.argv) > 3 else 0x10   # только операции не меньше NMIN страниц (постраничные дозагрузки не начала выделений)
data = open(log, 'rb').read()[off:].decode('utf-8', 'replace')
tot = defaultdict(int); al = defaultdict(int); ex = defaultdict(list)
for m in re.finditer(r'\[U\] ((?:[0-9a-f]+ ?)+)', data):
    f = [int(x, 16) for x in m.group(1).split()]
    if len(f) < 9: continue
    va, lvl, start, cnt, fl, t, tbl, lo, hi = f[:9]
    if lvl != 0 or (fl & 1) or not (lo & 1) or cnt < NMIN: continue
    z = va >> 32
    tot[z] += 1
    if va & 0xffff == 0: al[z] += 1
    elif len(ex[z]) < 5: ex[z].append('%x(n=%x,fl=%x)' % (va, cnt, fl))
for z in sorted(tot):
    print('зона 0x%x: MAP-стартов %d, кратных 64К %d (%.0f %%); не кратные, примеры: %s' % (z, tot[z], al[z], 100.0 * al[z] / tot[z], ' '.join(ex[z])))
print('ВСЕГО: %d / %d' % (sum(al.values()), sum(tot.values())))
