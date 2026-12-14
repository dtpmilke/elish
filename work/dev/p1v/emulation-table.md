# p1v: эмуляция слов готового файла (build_p1v.py; интерпретатор исполняет слова файлов p1r и p1v, без подстановок)

## Блок 0x2bca0c -> остановка на 0x2bca1c (x20 = ctx, [ctx+0x18] = GMU, прочие регистры и NZCV случайные)

| случай | [ctx+0x1138] | GMU | p1r: обращения по порядку | p1v: обращения по порядку | x8 на 0x2bca1c p1r / p1v | изменённые регистры p1v |
|---|---|---|---|---|---|---|
| 1 | 0x06050002 | 0xffffb3812d400000 | чт [ctx+0x18] ; ЗП [GMU+0x1e000] = 0x0 | чт [ctx+0x18] ; ЗП [GMU+0x1e0b4] = 0x4052 ; ЗП [GMU+0x1e000] = 0x0 | 0xffffb3812d400000 / 0x4052 | x8 x9 x10 |
| 2 | 0x00500276 | 0xffffb3812d400000 | чт [ctx+0x18] ; ЗП [GMU+0x1e000] = 0x0 | чт [ctx+0x18] ; ЗП [GMU+0x1e0b4] = 0x4052 ; ЗП [GMU+0x1e000] = 0x0 | 0xffffb3812d400000 / 0x4052 | x8 x9 x10 |
| 3 | 0x0050026a | 0xffffa10000000000 | чт [ctx+0x18] ; ЗП [GMU+0x1e000] = 0x0 | чт [ctx+0x18] ; ЗП [GMU+0x1e0b4] = 0x4052 ; ЗП [GMU+0x1e000] = 0x0 | 0xffffa10000000000 / 0x4052 | x8 x9 x10 |
| 4 | 0x00000000 | 0xfffff8a0deadb000 | чт [ctx+0x18] ; ЗП [GMU+0x1e000] = 0x0 | чт [ctx+0x18] ; ЗП [GMU+0x1e0b4] = 0x4052 ; ЗП [GMU+0x1e000] = 0x0 | 0xfffff8a0deadb000 / 0x4052 | x8 x9 x10 |
| 5 | 0xffffffff | 0x1000 | чт [ctx+0x18] ; ЗП [GMU+0x1e000] = 0x0 | чт [ctx+0x18] ; ЗП [GMU+0x1e0b4] = 0x4052 ; ЗП [GMU+0x1e000] = 0x0 | 0x1000 / 0x4052 | x8 x9 x10 |

Трасса p1v: 0x2bca0c 0x2bca10 0x2bca14 0x2bca18 (b) -> 0x3557a0 0x3557a4 0x3557a8 0x3557ac (b) -> 0x2bca1c. Трасса p1r: 0x2bca0c 0x2bca10 0x2bca14 0x2bca18 -> 0x2bca1c.
Во всех 305 случаях (5 табличных + 300 случайных): на 0x2bca1c регистры x0..x30, кроме x8, sp и NZCV равны p1r; x9 = GMU+0x1e000, w10 = 0; x30 не тронут.
x8 = 0x4052 (у p1r - база GMU) мёртв: инструкция 0x2bca1c (ldr w8,[x20,#0x1138]) переопределяет его до чтения. На 0x2bca60 (опрос FW_INIT_RESULT) полное состояние, включая x8, совпадает с p1r; w21 = 0x100 (или 0xbabeface для [ctx+0x1138] = 0x00500276/0x0050026a), x22 = GMU+0x1e000.
Пещера отдельно (вход 0x2bca18, произвольный x9): ЗП [x9+0xb4] = 0x4052, затем ЗП [x9] = 0; меняется только x8.

## Отрицательные контроли (в памяти)

- NC1 пещера в слоте p1q 0x355780 (гейт слота): FAIL as expected (cave overlaps p1q cave 0x355780..0x355794)
- NC2 пещера 0x355788 (частичное наложение на p1q): FAIL as expected (cave overlaps p1q cave 0x355780..0x355794)
- NC3 пещера 0x355794 вплотную к ret p1q (нет зазора): FAIL as expected (no zero gap around cave)
- NC4 пещера 0x3557f4 (выход за VirtualSize PAGE): FAIL as expected (cave outside PAGE VirtualSize)
- NC5 порядок сторов переставлен (сброс отпущен ДО CM3_CFG): FAIL as expected (('nc', 'access log (order/addr/value)', [('R', '0xffffd18150000018', 8, '0xffffb3812d400000'), ('W', '0xffffb3)
- NC6 значение 0x4252 (бит NMI взведён): FAIL as expected (('nc', 'access log (order/addr/value)', [('R', '0xffffd18150000018', 8, '0xffffb3812d400000'), ('W', '0xffffb3)
- NC7 смещение 0xb0 вместо 0xb4: FAIL as expected (('nc', 'access log (order/addr/value)', [('R', '0xffffd18150000018', 8, '0xffffb3812d400000'), ('W', '0xffffb3)
- NC8 возврат на 0x2bca20 (пропуск ldr w8): FAIL as expected (left the allowed block: pc=0x2bca20)
- NC9 возврат на 0x2bca18 (петля): FAIL as expected (step limit: no stop reached, pc=0x3557a0)
- NC10 исходная str wzr,[x9] выброшена (nop): FAIL as expected (('nc', 'access log (order/addr/value)', [('R', '0xffffd18150000018', 8, '0xffffb3812d400000'), ('W', '0xffffb3)
- NC11 scratch w10 вместо w8 (w10 жив до 0x2bca40): FAIL as expected (('nc', 'x9/x10'))
- NC12 scratch w9 (портит базу): FAIL as expected (('nc', 'access log (order/addr/value)', [('R', '0xffffd18150000018', 8, '0xffffb3812d400000'), ('W', '0x4106',)
- NC13 p1r без правки (эталон p1v): FAIL as expected (('nc', 'trace', ['0x2bca0c', '0x2bca10', '0x2bca14', '0x2bca18']))
- NC14 врезка ведёт в пещеру p1q 0x355780: FAIL as expected (left the allowed block: pc=0x355780)
- NC15 врезка есть, пещера пуста (нули): FAIL as expected (undefined word 00000000 at 0x3557a0)
- NC16 искажённое слово пещеры (capstone != текст): FAIL as expected (capstone 0x3557a4: b900b128 decodes as "str w8, [x9, #0xb0]", want "str w8, [x9, #0xb4]")
- NC17 вход с другим sha1 (1 бит): FAIL as expected (input sha1 mismatch)
- NC18 лишний изменённый байт в .text (гейт diff): FAIL as expected (('unexpected diff set', ['0x1c5b8']))
- NC19 лишний изменённый байт в хвосте PAGE (гейт diff): FAIL as expected (('unexpected diff set', ['0x2c17c0']))
- NC20 испорчено слово пещеры p1q (гейт прежних правок): FAIL as expected (p1q cave word changed at 0x355784)
