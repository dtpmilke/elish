# -*- coding: utf-8 -*-
# ptwalk.py - помощник ручного обхода таблиц страниц GPU (SMMU, 39 бит / 3 уровня, страница 4 КиБ) на остановленной цели.
# Ничего не шлёт в kd: только считает индексы и печатает готовые команды. Числа - шестнадцатеричные (0x и ` допускаются).
#   python ptwalk.py cand <FAR36> [TTBR]      кандидаты полного адреса (FAR в записи сбоя обрезан до 36 бит) и команды для записей L1
#   python ptwalk.py step <TABLE_PA> <VA> <LEVEL>   адрес записи уровня LEVEL (1..3) для VA в таблице TABLE_PA и команды чтения
#   python ptwalk.py dec <ENTRY> [LEVEL]      разбор записи (дескриптора): тип, адрес следующей таблицы/страницы, атрибуты
# Правило безопасности: перед ЛЮБЫМ физическим чтением страницы сначала `!pfn <PFN>` (страница должна быть ОЗУ, известным ОС);
# физические адреса вне ОЗУ не читать (SEA, цель падает). MMIO не читать.
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

def num(s):
    return int(s.replace('`', '').replace('_', ''), 16)

def idx(va, level):
    return (va >> (39 - 9 * level)) & 0x1ff          # level 1: биты 38:30, 2: 29:21, 3: 20:12

def cmds_for_entry(table_pa, i):
    e = table_pa + i * 8
    pfn = table_pa >> 12
    print('    !pfn %x' % pfn)
    print('    !dq %x L1' % e)
    print('    !dq [wc] %x L1   # таблицы GPU в E1cy: WriteComb (см. !pfn)' % e)
    print('    !dq [uc] %x L1   # только если !pfn не WriteComb; атрибут в скобках' % e)

def cand(far36, ttbr=None):
    far36 &= (1 << 36) - 1
    print('FAR (36 бит) = 0x%x; биты 38:36 неизвестны -> 8 кандидатов в пространстве процесса (TTBR0):' % far36)
    for k in range(8):
        va = (k << 36) | far36
        print('  k=%d  VA=0x%010x  L1=0x%03x  L2=0x%03x  L3=0x%03x' % (k, va, idx(va, 1), idx(va, 2), idx(va, 3)))
    if ttbr is not None:
        root = ttbr & 0x0000fffffffff000
        print('Корень (TTBR0 без ASID) = 0x%x, PFN 0x%x. Сначала:' % (root, root >> 12))
        print('    !pfn %x' % (root >> 12))
        print('Затем вся таблица L1 разом (512 записей; искать ненулевые среди индексов кандидатов):')
        print('    !dq %x L200' % root)
        print('    !dq [wc] %x L200' % root)
        print('Либо по одной записи на кандидата:')
        for k in range(8):
            va = (k << 36) | far36
            print('    !dq %x L1      (k=%d, L1=0x%03x)' % (root + idx(va, 1) * 8, k, idx(va, 1)))

def step(table_pa, va, level):
    table_pa &= 0x0000fffffffff000
    i = idx(va, level)
    print('Уровень %d: таблица 0x%x, VA 0x%x, индекс 0x%03x, адрес записи 0x%x' % (level, table_pa, va, i, table_pa + i * 8))
    cmds_for_entry(table_pa, i)
    print('Дальше: python ptwalk.py dec <значение записи> %d' % level)

def dec(e, level=None):
    v = e & 1
    t = (e >> 1) & 1
    addr = e & 0x0000fffffffff000
    print('Запись 0x%016x:' % e)
    if not v:
        print('  НЕДЕЙСТВИТЕЛЬНА (бит 0 = 0)%s' % ('; остальные биты не нулевые' if e else '; полностью нулевая'))
        return
    kind = 'таблица/страница (биты 1:0 = 11)' if t else 'блок (биты 1:0 = 01)'
    print('  действительна, %s, адрес 0x%x (PFN 0x%x)' % (kind, addr, addr >> 12))
    if level in (1, 2) and t:
        print('  -> следующая таблица уровня %d: 0x%x; дальше: python ptwalk.py step %x <VA> %d' % (level + 1, addr, addr, level + 1))
        print('  биты таблицы: NSTable(63)=%d APTable(62:61)=%d XNTable(60)=%d PXNTable(59)=%d' % ((e >> 63) & 1, (e >> 61) & 3, (e >> 60) & 1, (e >> 59) & 1))
    else:
        ap = (e >> 6) & 3
        print('  лист: AttrIndx(4:2)=%d NS(5)=%d AP(7:6)=%d (%s) SH(9:8)=%d AF(10)=%d nG(11)=%d Contig(52)=%d PXN(53)=%d XN(54)=%d' % (
            (e >> 2) & 7, (e >> 5) & 1, ap, {0: 'RW priv', 1: 'RW', 2: 'RO priv', 3: 'RO'}[ap], (e >> 8) & 3, (e >> 10) & 1, (e >> 11) & 1,
            (e >> 52) & 1, (e >> 53) & 1, (e >> 54) & 1))

def main(a):
    if len(a) >= 2 and a[0] == 'cand':
        cand(num(a[1]), num(a[2]) if len(a) > 2 else None)
    elif len(a) == 4 and a[0] == 'step':
        step(num(a[1]), num(a[2]), int(a[3]))
    elif len(a) >= 2 and a[0] == 'dec':
        dec(num(a[1]), int(a[2]) if len(a) > 2 else None)
    else:
        print(__doc__ or 'usage: ptwalk.py cand|step|dec ...')
        print('usage: ptwalk.py cand <FAR36> [TTBR] | step <TABLE_PA> <VA> <LEVEL> | dec <ENTRY> [LEVEL]')
        return 1
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
