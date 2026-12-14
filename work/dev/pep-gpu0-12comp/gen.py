"""Генерирует PEP-описание пустых компонентов 2..11 для \\_SB.GPU0 по PMCL и встраивает в H1MD.
Входы (только чтение): live.dsl (PMCL), SSDT_h0lite_resi14.asl. Выходы: pmcl-table.md, comps_2_11.asl, SSDT_pep12.asl.
Запуск: python gen.py
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from aslparse import load_method_pkg, comps, comp_info

LIVE = 'C:/elish-pc/work/tasks/gpu-pmlc-20261112/live.dsl'
SRC = 'C:/elish-pc/work/tasks/pep-h0-20261112/SSDT_h0lite_resi14.asl'
FIRST_NEW = 2


def z(n):
    return {0: 'Zero', 1: 'One'}.get(n, '0x%02X' % n)


def comp_asl(info, ind):
    p = ' ' * ind
    L = []
    a = L.append
    a(p + 'Package ()')
    a(p + '{')
    a(p + '    "DEVICE", "\\\\_SB.GPU0",')
    a(p + '    Package ()')
    a(p + '    {')
    a(p + '        "COMPONENT", %s,' % z(info['idx']))
    for f in range(info['fstates']):
        a(p + '        Package () { "FSTATE", %s },   // пусто: без операций' % z(f))
    a(p + '        Package () { "INIT_FSTATE", Zero },')
    for si in sorted(info['sets']):
        n = info['sets'][si]
        a(p + '        Package ()')
        a(p + '        {')
        a(p + '            "PSTATE_SET", %s,' % z(si))
        for j in range(n):
            a(p + '            Package () { "PSTATE", %s },' % z(j))
        a(p + '            Package () { "PRELOAD_PSTATE", Zero },')
        a(p + '            Package () { "PREPARE_PSTATE", Zero },')
        a(p + '            Package () { "ABANDON_PSTATE", Zero }')
        a(p + '        }' + (',' if si != max(info['sets']) else ''))
    a(p + '    }')
    a(p + '}')
    return '\n'.join(L)


def main():
    pm = load_method_pkg(LIVE, 'PMCL')
    infos = [comp_info(c) for c in comps(pm)]
    assert len(infos) == 12 and [i['idx'] for i in infos] == list(range(12))
    # таблица
    T = ['# GPU0.PMCL: 12 компонентов (источник live.dsl, Method PMCL)', '',
         'ENGINE_PSTATE_SET не считаются (qcdx их не регистрирует).', '',
         '| idx | имя | HW_BLOCK | FSTATE | PSTATE_SET | PSTATE по наборам (набор:число) | ENGINE_PSTATE_SET (игнор) |',
         '|---|---|---|---|---|---|---|']
    for i in infos:
        T.append('| %d | %s | %s | %d | %d | %s | %s |' % (
            i['idx'], i['name'], i['hw'], i['fstates'], len(i['sets']),
            ', '.join('%d:%d' % (k, v) for k, v in sorted(i['sets'].items())),
            ', '.join('%d' % k for k in sorted(i['engine'])) or '-'))
    T += ['', 'Примечание: у компонентов 2,3,4 по 3 FSTATE (в скелете сохранено то же число).',
          'У компонента 1 ENGINE_PSTATE_SET 2,3 помечены, но не считаются.', '']
    open(os.path.join(HERE, 'pmcl-table.md'), 'w', encoding='utf-8').write('\n'.join(T))
    # скелет
    parts = [comp_asl(i, 16) for i in infos if i['idx'] >= FIRST_NEW]
    block = ',\n'.join(parts)
    hdr = ('                // --- pep12: пустые компоненты 2..11 GPU0 (сгенерировано gen.py из PMCL) ---\n')
    open(os.path.join(HERE, 'comps_2_11.asl'), 'w', encoding='utf-8').write(block + '\n')
    s = open(SRC, encoding='utf-8').read()
    anchor = '            })\n        }\n\n        Method (H0MD'
    assert s.count(anchor) == 1, s.count(anchor)
    k = s.index(anchor)
    head = s[:k].rstrip()
    assert head.endswith('}')
    s2 = head + ',\n' + hdr + block + '\n' + s[k:]
    open(os.path.join(HERE, 'SSDT_pep12.asl'), 'w', encoding='utf-8').write(s2)
    print('ok: компонентов добавлено', len(parts))


main()
