# QCDX: запись сбоя SMMU и выравнивание выделений (агент elish-research, 2026-11-16; записал координатор из отчёта агента)
Рабочие материалы агента (scratchpad, могут быть стёрты): C:\Users\localuser\AppData\Local\Temp\claude\61877f75a4604995\94947bd1-c483-478d-b342-92cfb01c6602\scratchpad\fr\ (qcdx_signed.dis, qcsmmu_stock.dis, umd11.dis, ca.txt, gs.txt, qai.txt, upt.txt).
Файлы (RVA = адрес − 0x140000000): qcdx p1n work/dev/signed/qcdxkm8250-s4a-p1n.sys sha1 c5f37785…ed5 (код = work/dev/p1n/qcdxkm8250-s4a-p1n.unsigned.sys 64bc9507…, отличие 5 байт заголовка + подпись); qcsmmu stock data/share/drv/signed/qcsmmu/qcsmmu8250.sys a7aa8b82…; UMD data/share/drv/signed/qcdx/qcdx11arm64um8250.dll 493f4b2d….

## Выводы
### B (выравнивание)
1. [факт] qcdx нигде не задаёт 64 КиБ. Alignment = степень двойки ≥ max(4 КиБ, UMD private+0x18); для стандартных выделений 0x1000. Единственная большая ветка — 1 МиБ.
2. [факт] Запаса (guard) в Size нет: Size = round4K(размер из UMD). В E1cz выделения вплотную: 0x24_00407000..0x24_0048bfff, следом 0x24_0048c000.
3. [факт] Базы выровнены на 4 КиБ (0x…48c000 — 16 КиБ, 0x…4976000 — 8 КиБ). Use64KBPages в 5010 строках [U] E1cz нет. GPUMMUCAPS: LargePageSupported = 0, SysMem64KBPageSupported = 0.
4. [г] Сбой = окно 64 КиБ: блок FSYNR1=4 обращается к началу 64-КиБ блока, содержащего базу поверхности; если нижний сосед снят/не отображён — промах. Образцы: 0x…48c000 -> …480000; 0x…4976000 -> …4970000.
5. [факт] Другой класс: E1cw FSYNR1 = 1 (лог 5d4: a1=1, a4=1), FAR 0x9_019C8000 (кратно 32 КиБ). «CCU» относится только к E1cy/E1cz.
6. НЕ доказано, что Alignment из CreateAllocation определяет базу GPU VA (в WDDM2 адрес выдаёт VidMm/UMD при Map). Правку Alignment не считать проверенной ручкой.

### A (запись сбоя)
- [факт] +0x18 = FSYNR1 (CB+0x6c) = 4; +0x14 = FSYNR0 = 0x00050003.
- [факт] FAR обрезан до 36 бит в коде qcsmmu: and x9,x8,#0xfffffffff (qcsmmu 0x18e54).
- Новая команда kd не нужна: FSYNR1 уже в дампе sp+0x20 (dd @sp+0x38 L1). UCHE_CLIENT_PF для mid=4 не нужен.

## A. Путь и поля
Путь: DPC qcsmmu (0x3b7c) -> колбэк qcdx -> qcdx+0x48a4 -> метод vtable 0x14bfe8+0x20 = 0x3ac0 -> [[x21+0xd0]+0x130]([obj+8], &buf). Слот +0x130 интерфейса qcsmmu (структура на стеке, qcsmmu 0x7100..0x7388, размер 0x198) = RVA 0x34f90 -> 0x30fe0 -> 0x189f8 [факт]; 0x189f8 читает регистры контекстного банка через read32(MMIO + page*0x1000 + off) (0x11ad0), 64-бит парой (0x11b28).

| буфер | E1cz | регистр | помощник |
|---|---|---|---|
| +0x00 | 0x402 | FSR (CB+0x58) | 0x129e0 |
| +0x08 | 0x4_00480000 | FAR (CB+0x60), маска 36 бит | 0x12a98; маска 0x18e54 |
| +0x10 | 0 | CBFRSYNRA (GR1+0x400+4·cb), SID 0 | 0x13060 |
| +0x14 | 0x00050003 | FSYNR0 (CB+0x68) | 0x130d0 |
| +0x18 | **4** | **FSYNR1 (CB+0x6c)** | 0x13130 |
| +0x1c | 3 | ACTLR (CB+0x4) | 0x12f08 |
| +0x20 | 0x2069 | SCTLR (CB+0x0) | 0x12470 |
| +0x28 | 0xccd3b000 | TTBR0 (CB+0x20) | 0x126e0 |
| +0x30 | 0x00010001_ffed2000 | TTBR1 (CB+0x28), ASID 1 | 0x12740 |
| +0x38 | 0 | PAR (CB+0x50) | 0x12af8 |

- [факт] qcdx 0x3ca4..0x3cac режет buf+0x18 на байты [7:0], [23:16], [31:24] для лога 5d4.
- [г] младший байт FSYNR1 = MID блока GPU, 4 = CCU — по таблице Linux v6.6 a6xx_gpu.c:1594..1604 (0 CP, 4 CCU, 6 CDP Prefetch, иначе UCHE-клиент; ветки «7 = GMU» в v6.6 нет); на железе не проверено.
- [факт] Linux v6.6 пишет UCHE_CLIENT_PF = 1 при инициализации (1343), в обработчике только читает (1580). qcdx сам пишет 0x80 | ((q[H+0x1080]>>28)&0x7f) в GPU+0x3864 при инициализации (RVA 0x2b5238..0x2b5244).
- Биты SCTLR/FSYNR0 — по памяти: 0x2069 = M, бит 3, CFRE, CFIE, бит 13; CFCFG=0, HUPCF=0.
- Команда на остановке qcdx+0x3bac (только ОЗУ, не прогонялась): .printf "[FLT-DEC] fsr=%x far36=%I64x cbfrsynra=%x fsynr0=%x fsynr1=%x actlr=%x sctlr=%x ttbr0=%I64x ttbr1=%I64x\n", dwo(@sp+0x20), qwo(@sp+0x28), dwo(@sp+0x30), dwo(@sp+0x34), dwo(@sp+0x38), dwo(@sp+0x3c), dwo(@sp+0x40), qwo(@sp+0x48), qwo(@sp+0x50)
- qcsmmu xblfix (data/share/gpu/qcsmmu8250.xblfix.unsigned.sys) меняет только 0x215ec..0x2162b, 0x3e98d..e, 0x3e9d5 — цепочку чтения не трогает. Какой qcsmmu на планшете — не проверено.

## B. Код
DDI-таблица (DriverEntry 0x132e8): CreateAllocation 0x262ee0; DescribeAllocation 0x263c20; GetStandardAllocationDriverData 0x263cd0; OpenAllocation 0x264070; BuildPagingBuffer 0x27b610 (UpdatePageTable 0x27c698).
CreateAllocation 0x262ee0: x21 = UMD private (≥0x130, +4 = CRC32 0x04C11DB7, проверка 0x262f84..0x262fdc). Поля: +0x10 размер, +0x18 выравнивание (ldr w24,[x21,#0x18] @0x2630b0), +0x3c флаги, +0xb4 доп. часть. Размер x26 = round4K(priv+0x10) (0x2630c8/cc); x27 = round4K(+0x10 + +0xb4) -> [alloc+0x98] (0x263168). Выравнивание: цикл 0x263138..0x26316c (cmp x24,#1,lsl #12; b.ls; затем 1<<(12+w9) до ≥ x24) -> [alloc+0x28] = 0x1000<<w9. DXGK_ALLOCATIONINFO (шаг 0x58): Alignment stur w8,[x22,#-0x4c] @0x263410 (info+0xc); Size stur x8,[x22,#-0x48] @0x263418 (info+0x10) = x26; PitchAlignedSize = 0 (0x263400).
Ветка 1 МиБ (0x263100..0x263230): бит 14 в [x21+0x3c] И [A+0x422c]==0 И [A+0x520]!=0 -> флаг 0x10000 в [alloc+8], выравнивание и размер ≥ 1 МиБ; [A+0x520]==0 -> отказ (лог 0x195, 0x263878).
Стандартные (0x263cd0 -> 0x263da0, 0x264868/0x26488c): private+0x18 = 0x1000, размер = pitch·высота, ширина/высота до 32.
GPUMMUCAPS (QueryAdapterInfo 0x296800..0x29684c): Flags = 7 | (когерентность<<4); LargePage (бит 6) и SysMem64KB (бит 9) = 0; UpdateMode = 0 (CPU); VA bits = 9·N+12; LeafSize64K = 0x1000.
UpdatePageTable 0x27c728..0x27c7e8 умеет Use64KBPages (бит 3: 16 одинаковых PTE + бит 52 contiguous); в E1cz не исполнялась (флаги [U]: 0:2071, 1:1954, 2:664, 3:321).
WDK shared/d3dkmddi.h 3997..4005: Alignment — union с {MinimumPageSize, RecommendedPageSize} [г: трактовка ОС не проверена].
[факт] MAP-старты E1cz (уровень 0, не Repeat): из 2269 кратных только 4К — 909, 8К — 403, 16К — 168, 64К — 90 (это старты операций, не обязательно начала выделений). Сосед 0x85 стр. не кратен 64 КиБ.
UMD: конструктор private (qcdx11arm64um8250.dll RVA 0x54718): priv+0x18 = [param+0x20]; priv+0x10 = round_up(size, caps[0xe8]) + caps[0xec] (VA 0x180054738..0x180054760). Источник param+0x20 и caps[0xe8]/[0xec] не установлен.

## Кандидат эксперимента (НЕ проверен, нужна сверка arm64-reviewer)
Минимум 64 КиБ в CreateAllocation: 0x263138 52800009 -> 52800089 (mov w9,#4); 0x26313c f140071f -> f140431f (cmp x24,#0x10,lsl #12); 0x263144 52800009 -> 52800089. Влияние на базу VA не доказано. Опровержение гипотезы — сбой при базе цели, кратной 64 КиБ.

## Не проверено
Влияние Alignment на GPU VA (dxgkrnl/VidMm); трактовка Alignment как Min/RecommendedPageSize; источники UMD priv+0x18, caps[0xe8]/[0xec]; читатели [alloc+0x98]; версия qcsmmu на планшете; биты SCTLR/FSYNR0 по arm-smmu.h; «CCU» по FSYNR1=4 на железе; какой пакет IB обратился к FAR.
