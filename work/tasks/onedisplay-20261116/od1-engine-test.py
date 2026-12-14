# -*- coding: utf-8 -*-
# od1-engine-test.py <out_cmds> - тела точек bu14..bu19 preset-od1.kd для проверки в настоящем cdb (тестовый процесс x64), по образцу e1cy-engine-test.py.
# Подстановки: x26->rax, w19->ebx, w0->eax, w1->ecx, w2->edx, @x20->@$t19 (поддельная память), @sp->@$t17, @lr->@$t12 (адрес ntdll!NtOpenFile).
import sys
P = 'C:/elish-pc/work/tasks/gpu-ring-probe-20261111/preset/preset-od1.kd'
OUT = sys.argv[1]
body = {}
for l in open(P, encoding='utf-8').read().split('\n'):
    for n in ('bu14', 'bu15', 'bu16', 'bu17', 'bu18', 'bu19'):
        if l.startswith(n + ' '):
            body[n] = l[l.index('"') + 1:l.rindex('"')]
assert len(body) == 6, body.keys()
sub = [('r x26', 'r rax'), ('r w19', 'r ebx'), ('r w0', 'r eax'), ('r w1', 'r ecx'), ('r w2', 'r edx'), ('@x20', '@$t19'), ('@sp', '@$t17'), ('@lr', '@$t12')]
B = {}
for k, v in body.items():
    assert v.endswith('; g'), k
    v = v[:-3].replace(chr(92) + '"', '"')   # outer bu "..." strips one level of escaping on the target
    for a, b in sub:
        v = v.replace(a, b)
    assert '@x' not in v and '@w' not in v and ' x2' not in v and '@sp' not in v and '@lr' not in v, (k, v)
    B[k] = v
L = []
L.append('.echo [T0]')
L.append('.foreach /pS 5 (a { .dvalloc 0x10000 }) { r $t19 = a }')
L.append('r $t17 = @$t19 + 0x100')
L.append('r $t12 = ntdll!NtOpenFile')
for i, n in enumerate(('14', '15', '16', '17', '18', '19')):
    L.append('bp%s ntdll!NtClose+0x%x' % (n, i * 4))
L.append('ed @$t19+0x18 1')
L.append('ed @$t17+4 1 4')
L.append('r $t11 = 0; r $t13 = 0; r $t15 = 0; r $t14 = 0n14; r $t16 = 0n8; r $t18 = 0n8')
for n in ('bu14', 'bu15', 'bu16', 'bu17', 'bu18', 'bu19'):
    L.append('.echo [%s-run]' % n)
    reps = 5 if n in ('bu14', 'bu15', 'bu16') else 3
    for i in range(reps):
        L.append(B[n] + '; .echo [%s-after-%d]' % (n, i))
L.append('.echo [BADPTR] bu14 with null pointers must not abort')
L.append('r $t11 = 0; r $t19 = 0; r $t17 = 0')
L.append(B['bu14'] + '; .echo [BADPTR-after]')
L.append('r $t11; r $t13; r $t15; r $t14; r $t16; r $t18')
L.append('bl')
L.append('.echo [DONE]')
L.append('q')
open(OUT, 'w', encoding='ascii', newline='\r\n').write('\n'.join(L) + '\n')
print('lines', len(L), 'max', max(len(x) for x in L))
