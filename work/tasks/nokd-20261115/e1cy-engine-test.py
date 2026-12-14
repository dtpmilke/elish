# -*- coding: utf-8 -*-
# Готовит файл команд для офлайн-проверки тел точек bu12/bu13 пресета в настоящем движке отладчика (cdb, тестовый процесс x64).
# Подстановки: @x1 -> @$t19 (поддельная структура в выделенной памяти), @x21 -> @$t17, регистры ARM64 в `r` -> x64.
import sys
P = 'C:/elish-pc/work/tasks/gpu-ring-probe-20261111/preset/preset-e1cy.kd'
OUT = sys.argv[1]
body = {}
for l in open(P, encoding='utf-8').read().split('\n'):
    for n in ('bu12 ', 'bu13 '):
        if l.startswith(n):
            body[n.strip()] = l[l.index('"') + 1:l.rindex('"')]
b13 = body['bu13']
assert b13.endswith('; g')
b13 = b13[:-3].replace('@x1+', '@$t19+')
assert '@x1' not in b13
b12 = body['bu12']
b12 = b12.replace('r x19; r w10; r w22; r x21;', 'r rax; r eax; r ebx; r rcx;').replace('@x21', '@$t17')
assert '@x' not in b12 and '@w' not in b12

L = []
L.append('.echo [T0]')
L.append('.foreach /pS 5 (a { .dvalloc 0x10000 }) { r $t19 = a }')
L.append('r $t19')
L.append('bp12 ntdll!NtClose')
L.append('bp13 ntdll!NtOpenFile')
L.append('r $t10 = 0; r $t11 = 0; r $t12 = 0; r $t13 = 0; r $t14 = 0; r $t15 = 0; r $t16 = 0; r $t18 = 0')
L.append('ed @$t19+0x1c 0n11')
L.append('eq @$t19+0x28 0')
L.append('eq @$t19+0x38 @$t19+0x2000')
L.append('eq @$t19+0x48 @$t19+0x3000')
L.append('ed @$t19+0x50 0x55 3')
L.append('eq @$t19+0x70 0x1234')
L.append('eq @$t19+0x88 9`00555000')
L.append('eq @$t19+0x3000 1 1`23456000')
L.append('.echo [T1] bu13 x4: expect UPT x3 and UPT9 x4')
for i in range(4):
    L.append(b13 + '; .echo [T1-after-%d]' % i)
L.append('.echo [T1-counters] expect t12=4 t14=0 t15=4 t16=4')
L.append('r $t12; r $t14; r $t15; r $t16')
L.append('.echo [T2] op 12: expect t12=5 t14=1 t15=4 t16=4, no prints')
L.append('ed @$t19+0x1c 0n12')
L.append(b13 + '; .echo [T2-after]')
L.append('r $t12; r $t14; r $t15; r $t16')
L.append('.echo [T3] op 11, VA 1`00555000 out of zone: expect t12=6 t16=5 t15=4, no prints')
L.append('ed @$t19+0x1c 0n11')
L.append('eq @$t19+0x88 1`00555000')
L.append(b13 + '; .echo [T3-after]')
L.append('r $t12; r $t14; r $t15; r $t16')
L.append('.echo [T3b] VA 79`0073d000 in zone: expect UPT9, t15=5')
L.append('eq @$t19+0x88 79`0073d000')
L.append(b13 + '; .echo [T3b-after]')
L.append('r $t12; r $t14; r $t15; r $t16')
L.append('.echo [T3c] VA 9`10000000 (bits 31:28 != 0) out of zone: expect no UPT9, t15=5')
L.append('eq @$t19+0x88 9`10000000')
L.append(b13 + '; .echo [T3c-after]')
L.append('r $t12; r $t14; r $t15; r $t16')
L.append('.echo [T4] bad pointer: the line must not abort, expect the T4-after marker')
L.append('r $t17 = @$t19; r $t19 = 0')
L.append(b13 + '; .echo [T4-after]')
L.append('r $t19 = @$t17')
L.append('r $t12; r $t14; r $t15; r $t16')
L.append('.echo [T5] cap: t12 at the cap -> bd 13, expect the T5-after marker and bp 13 disabled')
L.append('r $t12 = 0n3000')
L.append(b13 + '; .echo [T5-after]')
L.append('bl')
L.append('.echo [T6] bu12 body')
L.append('r $t17 = @$t19+0x4000')
L.append('eq @$t17+0x20 @$t19+0x5000')
L.append('eq @$t19+0x5000+0x638 @$t19+0x8000')
L.append('eq @$t19+0x8000+0x13e0 1`0505b000 7')
L.append('eq @$t19+0x8000+0x1378 @$t19+0xc000')
L.append('eq @$t19+0xc000 1`0505b000 1`ffd9d000 90191059')
L.append('eq @$t19+0x8000+0x298 @$t19+0xd000')
L.append('eq @$t19+0xd000 5 4')
L.append('eq @$t19+0x8000+0x12c8 @$t19+0xe000')
L.append('ed @$t19+0xe000 4000 25 82 5')
L.append(b12 + '; .echo [T6-after]')
L.append('bl')
L.append('.echo [T7] long line 1500')
L.append('.echo ' + 'A' * 1500 + 'END1500')
L.append('.echo [DONE]')
L.append('q')
open(OUT, 'w', encoding='ascii', newline='\r\n').write('\n'.join(L) + '\n')
print('lines', len(L), 'max', max(len(x) for x in L))
