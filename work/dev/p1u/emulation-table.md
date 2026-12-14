# p1u: эмуляция слов готового файла (build_p1u.py; интерпретатор исполняет слова файла, литералы читаются из образа)

## B. Мини-эмуляция 0x2965b4..0x2965d8 (x = значение на входе and w11, w10, w12 @0x2965cc)

| w11 на входе | [A+0x4230] (w9) | x | p1r PresentationCaps | p1u PresentationCaps | бит 2 p1r / p1u | p1u == p1r & ~4 |
|---|---|---|---|---|---|---|
| 00000000 | 0 | 20000000 | 282000f6 | 282000f2 | 1 / 0 | да |
| 00000000 | 1 | 00000000 | 082000f6 | 082000f2 | 1 / 0 | да |
| ffffffff | 0 | ffffffff | bcaffff6 | bcaffff2 | 1 / 0 | да |
| ffffffff | 1 | dfffffff | 9caffff6 | 9caffff2 | 1 / 0 | да |
| 00000004 | 0 | 20000004 | 282000f6 | 282000f2 | 1 / 0 | да |
| 00000004 | 1 | 00000004 | 082000f6 | 082000f2 | 1 / 0 | да |
| 2006dc00 | 0 | 2006dc00 | 2826dcf6 | 2826dcf2 | 1 / 0 | да |
| 2006dc00 | 1 | 0006dc00 | 0826dcf6 | 0826dcf2 | 1 / 0 | да |

Плюс 2000 случайных (w11, w9): те же утверждения (assert).

## A. Реальный поток 0x296468..0x2965d8: буфер DRIVERCAPS обнулён (memset @0x296464), [A+0x3b80]&7 = 0..7, [A+0x4230] = 0 / не 0

| [A+0x3b80]&7 | [A+0x4230] | x @0x2965cc | p1r | p1u |
|---|---|---|---|---|
| 0 | 0 | 20001c00 | 28201cf6 | 28201cf2 |
| 0 | !=0 | 00001c00 | 08201cf6 | 08201cf2 |
| 1 | 0 | 20025c00 | 28225cf6 | 28225cf2 |
| 1 | !=0 | 00025c00 | 08225cf6 | 08225cf2 |
| 2 | 0 | 20049c00 | 28249cf6 | 28249cf2 |
| 2 | !=0 | 00049c00 | 08249cf6 | 08249cf2 |
| 3 | 0 | 2006dc00 | 2826dcf6 | 2826dcf2 |
| 3 | !=0 | 0006dc00 | 0826dcf6 | 0826dcf2 |
| 4 | 0 | 20091c00 | 28291cf6 | 28291cf2 |
| 4 | !=0 | 00091c00 | 08291cf6 | 08291cf2 |
| 5 | 0 | 200b5c00 | 282b5cf6 | 282b5cf2 |
| 5 | !=0 | 000b5c00 | 082b5cf6 | 082b5cf2 |
| 6 | 0 | 200d9c00 | 282d9cf6 | 282d9cf2 |
| 6 | !=0 | 000d9c00 | 082d9cf6 | 082d9cf2 |
| 7 | 0 | 200fdc00 | 282fdcf6 | 282fdcf2 |
| 7 | !=0 | 000fdc00 | 082fdcf6 | 082fdcf2 |

x = 0x1c00 | (t<<14) | (t<<17) | (бит 29, если [A+0x4230]==0), t = [A+0x3b80]&7; биты 0..9 x всегда 0 (ещё 300 случайных сценариев: число/флаги записей [P+0xf10], [P+0xf80], [P+0xf28], [A+0x600], [Q+0x2c], мусор в неживых регистрах).
Значит в реальном потоке бит 2 в x не бывает: формально хватило бы одного OR-литерала (вариант «только OR» проходит A), AND-литерал правится как страховка.

## H. Гипотетически грязный буфер (как если бы memset не обнулил [x19+0x34]) - первые строки

| исходное [x19+0x34] | x @0x2965cc | p1r | p1u |
|---|---|---|---|
| 00000004 | 20001c04 | 28201cf6 | 28201cf2 |
| 00000004 | 00001c04 | 08201cf6 | 08201cf2 |
| 00000004 | 20025c04 | 28225cf6 | 28225cf2 |
| 00000004 | 00025c04 | 08225cf6 | 08225cf2 |
| 00000004 | 000fdc04 | 082fdcf6 | 082fdcf2 |
| 00000004 | 20091c04 | 28291cf6 | 28291cf2 |
| ffffffff | ef701eff | ac201ef6 | ac201ef2 |
| ffffffff | cf701eff | 8c201ef6 | 8c201ef2 |
| ffffffff | ef725eff | ac225ef6 | ac225ef2 |

Всего 168 сценариев: бит 2 исходного значения проходит через AND-путь в x (маска p1r его сохраняет), p1u даёт бит 2 = 0 и остальные биты как p1r.

## Отрицательные контроли (в памяти)

- NC1 только OR-литерал (AND как в p1r), x с битом 2: FAIL as expected (B: bit 2 is set (x=ffffffff -> bcaffff6))
- NC1b только OR-литерал, грязный буфер: FAIL as expected (H: bit 2 is set (x=20001c04 caps=28201cf6))
- NC2 только AND-литерал (OR как в p1r): FAIL as expected (A: bit 2 is set (x=20001c00 caps=28201cf6))
- NC3 p1r без правки: FAIL as expected (A: bit 2 is set (x=20001c00 caps=28201cf6))
- NC4 не тот бит (бит 1: ...f4/...f4): FAIL as expected (B: bit 2 is set (x=20000000 -> 282000f4))
- NC5 лишний бит снят в OR (0x080000f2: бит 21): FAIL as expected (B: other bits differ from p1r (x=20000000: p1r 282000f6 new 280000f2))
- NC6 лишний бит снят в AND (0xbcaff7f2: бит 11): FAIL as expected (A: other caps bits differ from p1r (p1r 28201cf6 new 282014f2))
- NC7 вторая ldr-ссылка на 0x2978b8 (подставлена @0x2965dc): FAIL as expected (('literal loads', [('0x2965b4', '0x2978b8', 4, 'ldr-literal w'), ('0x2965d0', '0x2978bc', 4, 'ldr-literal w'),)
- NC8 64-битная literal-загрузка 0x2978b4 (накрывает 0x2978b8): FAIL as expected (('literal loads', [('0x296390', '0x2978b4', 8, 'ldr-literal x'), ('0x2965b4', '0x2978b8', 4, 'ldr-literal w'),)
- NC9 тронут соседний литерал 0x2978b4: FAIL as expected (('unexpected diff set', ['0x2038b4']))
- NC10 тронут соседний литерал 0x2978c0: FAIL as expected (('unexpected diff set', ['0x2038c0']))
- NC11 checksum не пересчитан: FAIL as expected (output checksum invalid)
- NC12 вход уже с новым литералом (проверка старых слов): FAIL as expected (old literal mismatch at 2978bc: 082000f2)
- NC13 заголовок с переставленным битом (бит 3): FAIL as expected (('SupportKernelModeCommandBuffer', (3, 1)))
- NC14 искажённое слово кода 0x2965cc (and -> orr): FAIL as expected (code mismatch at 2965cc: 2a0c014b orr w11, w10, w12)
