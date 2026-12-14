# chk_e1cm.py - проверка адресов точек пресета e1cm в p1k (только чтение):
# секция, совпадение с началом функции по .pdata, первые инструкции; плюс вызывающие 1de28 (атрибуция провала E1cl).
# Запуск: python -I work/tasks/display-scout-20261114/tools/chk_e1cm.py
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, 'C:/elish-pc/work/tasks/display-scout-20261114/mdp')
from pex import *

PTS = [0xb2e0, 0xc1650, 0xc6c58, 0xc67d8, 0xa1068, 0xc78e8, 0xc7220, 0xb0c20, 0xa6d10, 0xc79f0, 0x174f0, 0x4970, 0x1de28, 0x29c604]
for a in PTS:
    f = func_of(a)
    i = bisect.bisect_left(FS, a)
    is_start = i < len(FS) and FS[i] == a
    print('%6x sec=%-6s pdata_start=%s func=%s len=%s' % (a, sec_of(a), is_start, hex(f) if f else None, (fend(f) - f) if f and fend(f) else '?'))
    sh(a, a + 12)

print()
for t in (0x1de28,):
    f = func_of(t)
    print('== 1de28 in func %x' % f)
    for k, a, fs in callers_all(f):
        print('  caller of %x: %s %x in f_%s (%s)' % (f, k, a, hex(fs) if fs else None, sec_of(fs) if fs else ''))
