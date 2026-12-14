# chk_e1cn.py - проверка адресов новых точек пресета e1cn в p1k (только чтение):
# секция .text, принадлежность функции по .pdata, ожидаемая инструкция по адресу; совпадение байтов unsigned/подписанного p1k.
# Запуск: python -I work/tasks/display-scout-20261114/tools/chk_e1cn.py
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, 'C:/elish-pc/work/tasks/display-scout-20261114/mdp')
from pex import *

SIGNED = 'C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1k.sys'
S = open(SIGNED, 'rb').read()

# адрес -> (ожидаемая функция, подстрока ожидаемой инструкции)
PTS = {
    0xa7bc0: (0xa7bc0, 'stp x19, x20, [sp, #-0x40]!'),
    0xa80f8: (0xa8070, 'cbz x11'),
    0xa81a0: (0xa8070, 'cmp w15, w9'),
    0xa836c: (0xa8070, 'mov w0, w19'),
    0xa8318: (0xa8070, 'mov w19, #3'),
    0xa8340: (0xa8070, 'mov w19, #3'),
    0xa8348: (0xa8070, 'mov w19, #4'),
    0xa81e0: (0xa8070, 'mov w19, #4'),
    0xa82c4: (0xa8070, 'mov w19, #4'),
    0x9ae28: (0x9ae28, 'stp x29, x30, [sp, #-0x60]!'),
    0x9ae8c: (0x9ae28, 'cbnz w8'),
    0x9ae94: (0x9ae28, 'tbnz w8, #0x14'),
    0xa1ec4: (0xa1cf0, 'cbnz w8'),
    0xa1cf0: (0xa1cf0, 'stp x29, x30, [sp, #-0x60]!'),
    0xac9c0: (0xac9c0, 'stp x19, x20, [sp, #-0x50]!'),
    0xae400: (0xae320, 'str w7, [x19, x14]'),
    0xae404: (0xae320, 'str w7, [x19, x11]'),
    # писатели счётчика (для сопоставления pc у [W1060])
    0xa8224: (0xa8070, 'str w3, [x4, x9]'),
    0xa8284: (0xa8070, 'str w10, [x4, x9]'),
    0xa8308: (0xa8070, 'str w2, [x4, x9]'),
    0xa830c: (0xa8070, 'str w14, [x4, x13]'),
}
ok = True
for a, (fexp, ins) in sorted(PTS.items()):
    f = func_of(a)
    m, o, w = INS.get(a, ('?', '?', 0))
    text = '%s %s' % (m, o)
    same = rd(a, 4) == S[r2o(a):r2o(a) + 4]
    good = sec_of(a) == '.text' and f == fexp and text.startswith(ins) and same
    ok &= good
    print('%6x %s sec=%s func=%s ins="%s" signed_same=%s' % (a, 'OK ' if good else 'BAD', sec_of(a), hex(f) if f else None, text, same))
# все секции кода совпадают в подписанном файле
for n, va, vsz, rsz, rp, ch in SECS:
    if n in ('.text', '.data', '.rdata', 'PAGE'):
        same = B[rp:rp + rsz] == S[rp:rp + rsz]
        ok &= same
        print('section %-6s identical=%s' % (n, same))
# адреса полей ctx1 (q+0x221be8): база массива 0x21f5a0+0xb30, шаг 0x1b18
CTX0 = 0x21f5a0 + 0xb30
assert CTX0 == 0x2200d0 and CTX0 + 0x1b18 == 0x221be8
for off in (0x24, 0x40, 0x310, 0xf00, 0x1060, 0x17dc):
    print('ctx1+%#x = q+%#x' % (off, 0x221be8 + off))
assert 0x21f5a0 + 0x1a30 + 0x160 + 0x1b18 == 0x222c48
print('ALL_OK' if ok else 'SOME_BAD')
