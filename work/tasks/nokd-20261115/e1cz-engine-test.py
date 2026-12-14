# -*- coding: utf-8 -*-
# e1cz-engine-test.py <cmds.txt> - готовит команды для офлайн-проверки тела bu13 пресета preset-e1cz.kd в настоящем cdb (тестовый процесс x64).
# Часть A: тело выполняется напрямую (\\" -> ", как это делает разбор строки точки): значения [U], op 12, .catch, лимит.
# Часть B: НАСТОЯЩАЯ точка bp13 на ntdll!NtClose с телом КАК В ПРЕСЕТЕ (экранирование \\" внутри строки точки), процесс идёт до выхода.
# Подстановки: @x1 -> @$t19 (поддельная DXGKARG), fffff780`00000008 -> 7ffe0008 (KUSER в пользовательском режиме).
import sys
P = 'C:/elish-pc/work/tasks/gpu-ring-probe-20261111/preset/preset-e1cz.kd'
OUT = sys.argv[1]
b13 = None
for l in open(P, encoding='utf-8').read().split('\n'):
    if l.startswith('bu13 '):
        b13 = l[l.index('"') + 1:l.rindex('"')]
assert b13 and b13.endswith('; g')
bp_body = b13.replace('@x1+', '@$t19+').replace('fffff780`00000008', '7ffe0008')
assert '@x1' not in bp_body
direct = bp_body[:-3].replace('\\"', '"')
L = []
L.append('.echo [T0]')
L.append('.foreach /pS 5 (a { .dvalloc 0x10000 }) { r $t19 = a }')
L.append('r $t12 = 0; r $t14 = 0; r $t16 = 0; r $t18 = 0')
L.append('ed @$t19+0x1c 0n11')
L.append('eq @$t19+0x28 0')
L.append('eq @$t19+0x38 ffff8088`00314000')
L.append('eq @$t19+0x48 @$t19+0x3000')
L.append('ed @$t19+0x50 0x176 1 0 0')
L.append('eq @$t19+0x88 24`04976000')
L.append('eq @$t19+0x3000 11 1dd2cd')
L.append('.echo [T1] op11: expect one line: 2404976000 0 176 1 0 <time> ffff808800314000 11 1dd2cd')
L.append(direct + '; .echo [T1-after]')
L.append('.echo [T2] op12: no line, t14=1')
L.append('ed @$t19+0x1c 0n12')
L.append(direct + '; .echo [T2-after]')
L.append('.echo [T3] op11, bad PTE pointer: partial line up to the table address, then Memory access error, marker must follow')
L.append('ed @$t19+0x1c 0n11')
L.append('eq @$t19+0x48 0')
L.append(direct + '; .echo [T3-after]')
L.append('eq @$t19+0x48 @$t19+0x3000')
L.append('.echo [T4] x1 = 0: marker must follow')
L.append('r $t17 = @$t19; r $t19 = 0')
L.append(direct + '; .echo [T4-after]')
L.append('r $t19 = @$t17')
L.append('.echo [T4-counters] expect t12=4 t14=1 t16=2')
L.append('r $t12; r $t14; r $t16')
L.append('.echo [T5] cap 20000 -> bd 13')
L.append('bp13 ntdll!NtYieldExecution')
L.append('r $t12 = 0n20000')
L.append(direct + '; .echo [T5-after]')
L.append('bl')
L.append('bc 13')
L.append('.echo [T6] real breakpoint with the preset body on ntdll!NtClose, start at cap-10: exactly 10 lines, then bd 13')
L.append('r $t12 = 0n19990; r $t14 = 0; r $t16 = 0')
L.append('bp13 ntdll!NtClose "' + bp_body + '"')
L.append('bl')
L.append('g')
L.append('.echo [T6-after]')
L.append('r $t12; r $t14; r $t16')
L.append('.echo [DONE]')
L.append('q')
open(OUT, 'w', encoding='ascii', newline='\r\n').write('\n'.join(L) + '\n')
print('lines', len(L), 'max', max(len(x) for x in L))
