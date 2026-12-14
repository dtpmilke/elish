"""Переносит сгенерированные компоненты 2..11 внутрь ЕДИНСТВЕННОГО пакета DEVICE метода H1MD
(грамматика PEP0: Package{"DEVICE", path, Package{COMPONENT..}, Package{COMPONENT..}, ...}; пример \\_SB.VFE0 в живом DSDT),
вместо отдельных пакетов DEVICE с одинаковым путём. Вход SSDT_pep12.asl -> выход SSDT_pep12b.asl. Построчно, по отступам."""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
L = open(os.path.join(HERE, 'SSDT_pep12.asl'), encoding='utf-8').read().split('\n')
mk = [i for i, l in enumerate(L) if '--- pep12: пустые компоненты 2..11' in l]
assert len(mk) == 1
m = mk[0]
# закрытие Return-пакета: первая после m строка '            })'
e = next(i for i in range(m, len(L)) if L[i] == '            })')
ind = lambda s: len(s) - len(s.lstrip(' '))
# 1) предыдущая строка перед маркером — закрытие DEVICE-пакета компонента 1 ('                },')
assert L[m - 1] == '                },', repr(L[m - 1])
gen = L[m + 1:e]
out = []
i = 0
comps = []          # список списков строк (внутренние компонент-пакеты на отступе 20)
while i < len(gen):
    l = gen[i]
    if l == '                Package ()' and gen[i + 1] == '                {' and gen[i + 2].strip().startswith('"DEVICE"'):
        # внутренний компонент: со строки i+3 ('                    Package ()') до строки с отступом 20 == '}'
        j = i + 3
        assert gen[j] == '                    Package ()', gen[j]
        k = j + 1
        while not (gen[k] == '                    }'):
            k += 1
        comps.append(gen[j:k + 1])
        # пропустить закрытие обёртки ('                },' или '                }')
        assert gen[k + 1] in ('                },', '                }'), repr(gen[k + 1])
        i = k + 2
    else:
        i += 1
assert len(comps) == 10, len(comps)
res = L[:m - 1]                       # без закрытия DEVICE компонента 1
# компонент 1 в res оканчивается строкой '                    }' (без запятой): добавим запятую
assert res[-1] == '                    }', repr(res[-1])
res[-1] = '                    },'
res.append('                    // --- pep12: компоненты 2..11 в том же DEVICE ---')
for n, c in enumerate(comps):
    cc = list(c)
    if n != len(comps) - 1:
        cc[-1] = cc[-1] + ','
    res += cc
res.append('                }')       # закрытие единственного DEVICE-пакета
res += L[e:]
open(os.path.join(HERE, 'SSDT_pep12b.asl'), 'w', encoding='utf-8').write('\n'.join(res))
print('merged', len(comps), 'components into one DEVICE')
