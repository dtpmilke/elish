# IBDEC-E1CZ — декод буферов команд Adreno 650 (A6xx): батч 664 (E1cz) и IB2 E1cy

Дата: 2026-11-16. Офлайн-разбор файлов, устройство не трогалось. Инструмент: work/tasks/nokd-20261115/ibdec/ibdec.py (python -I, только stdlib).
Метки: **[Ф]** — факт (декодировано по справочнику/данным дампа, проверяемо повторным запуском скрипта); **[г]** — гипотеза (раскладка пакета или смысл взяты не из выданных справочников, либо вывод не следует из дампа однозначно).

## 0. Вывод

1. **[Ф] Прямого пути к сбойному адресу в IB нет:** ни одна пара слов (lo,hi, включая маски дескрипторов) в 17 снятых буферах (10 E1cz + 7 E1cy) не попадает в диапазон проверки (E1cz 0x24_00407000..0x24_0048bfff; E1cy 0x24_04900000..0x24_04975fff — верхняя граница задания 0x24_04976000 исключена, подробности в разделе 1); покрытие неполное: E1cz VBIN 11 %, REND 38 %; E1cy не сняты RT-группа 0x29_006de010 и ещё 13 IB2-вызовов (раздел 6.1).
2. **[Ф] Косвенный путь — окно 64 КиБ:** единственный адрес 0x24 в батче E1cz — 0x24_0048c000 (RB_2D_DST, RB_MRT[0].BASE, RB_BLIT_DST x2), его & ~0xFFFF = 0x24_00480000 = FAR; в E1cy три адреса (RB_2D_DST 0x24_04976000, RB_BLIT_FLAG_DST 0x24_0497c000, RB_BLIT_DST 0x24_0497e000) лежат в одном окне, floor64K = FAR = 0x24_04970000 (раздел 3.3).
3. **[Ф] Регистры 64 КиБ не ослабляют:** максимум align в xml — 256 Б (RB_2D_DST/BLIT_DST/DEPTH/*_FLAG_* — 64 Б, RB_MRT.BASE — 1 Б); все записанные ненулевые адреса 0x24 кратны 4 КиБ и не кратны 64 КиБ (смещения в окне 0xc000, 0x6000, 0xe000, 0x1000, 0x4000) — округление до 64 КиБ делает CCU, а не кодировка регистра **[г]** (раздел 5).
4. **[Ф] Пиксели блита ниже базы не трогают:** все 4 CP_BLIT (E1cz 1, E1cy 3) — SOLID_COLOR-заливка без источника, прямоугольники на/выше базы (E1cz: [0x24_0050a000, 0x24_00542000) консервативно; E1cy: 1 страница от базы); чтение на 12 (E1cz) / 6 (E1cy) страниц ниже базы объясняется окном 64 КиБ, не блитом (раздел 4).
5. **[г] Вероятный блок — CCU/RB (FSYNR1=4);** пакеты-кандидаты: CP_BLIT в IB2 «ASYN» (первый IB батча), RB_MRT[0] (REND), RB_BLIT_DST (CP_EVENT_WRITE BLIT в LOAD/STOR); какой шёл на остановке, по дампам не определить — нужны CP_IB1/IB2/SDS/MRB_BASE (раздел 8).
6. **[Ф+г] E1cy согласуется:** из трёх блитов ASYN окно с нижними страницами в диапазоне проверки только у 2-го (0x24_04976000); после каждого блита в IB стоят CCU-flush события и CP_WAIT_MEM_GTE на метку (0x1e1/0x1e2, 0x1e3/0x1e4, 0x1e5/0x1e6), т.е. блит #1 (окно 0x24_03380000) завершается до начала #2, и сбой на нём не зафиксирован.
7. **Что читает память по адресам, которых нет в IB (раздел 6.2):** bindless-наборы (5 x 5 draw; в них могут быть базы текстур 0x24_*), 307 групп SET_DRAW_STATE (E1cz, ≈22 КиБ) / 62 (E1cy, ≈4,5 КиБ), UBO по 0x29_002d8000/0x29_003ae000 (64 КиБ), шейдеры, вершины 0x28_*, индексы 0x27_00000000, префикс START_BIN 0x29_000aa000, остатки VBIN/REND.
8. **[Ф] CP_ILLEGAL_INSTR (за 0,07 мс до SMMU) в снятых IB не виден:** все заголовки PKT4/PKT7 валидны по чётности; но опкоды 0x14/0x19/0x1a в справочнике Xiaomi — UNK, 0x50/0x51 — иные (A5) имена, маркеры 0xc/0x15/0x16 им не покрыты (имена по Mesa [г]); VBIN/REND неполны, дамп снят после сбоя.

## 1. Входы, метод, пределы

Входы: work/runs/e1cz-ib-dump.txt (IB1 0x29_00218000 pa 0xd9271000 + 9 IB2), work/runs/e1cy-ib2-dump.txt (6 IB2) и work/runs/e1cy-ib-0x290039c000.txt (плоский дамп IB1 E1cy: «!dd [wc] 9b719000 L0x300» для VA 0x29_0039c000; заголовка «=== IB1» нет — VA/PA взяты из имени файла и команды; 768 dw в дампе, но размер IB1 = 0x2bf (703) dw: исполнялся батч fence 235 @0x049f, IB 0x29_0039c000 + 0x2bf слов (gpuring.py e1cy-gpuring-flt.bin; PLAN.md, ИТОГ E1cy); слова дампа 703..767 — остаток прежнего, большего батча в переиспользуемом буфере (кольцо знает размеры 0x6c2/0x5da для того же VA), в разборе отброшены. Конец IB1 (CCU-flush, CACHE_FLUSH_TS, EVENT 0x3f) подтверждает границу). Справочник регистров — work/scout/refs-a650-20261109/envytools-master/registers/adreno/a6xx.xml (названия RB_2D_DST_INFO/SP_PS_2D_SRC/..., типы address/waddress/align, enum, bitset). Смещения сверены с data/share/drv/linux-ref/v6.6/.../a6xx.xml.h: RB_2D_BLIT_CNTL 0x8c00, RB_2D_DST_INFO 0x8c17, RB_2D_DST 0x8c18, RB_2D_DST_PITCH 0x8c1a, RB_2D_DST_PLANE1/PITCH/PLANE2 0x8c1b/1d/1e, RB_2D_DST_FLAGS 0x8c20 (+PITCH 0x8c22), RB_2D_SRC_SOLID_C0..3 0x8c2c..2f, UCHE_CLIENT_PF 0x0e19, RB_UNKNOWN_8E01 0x8e01, RB_DBG_ECO_CNTL 0x8e04 — совпадают. Справочник Xiaomi (adreno_pm4.xml.h/a6xx.xml.h, 2018) старый и неполный: RB_BLIT_INFO бит 1 там FAST_CLEAR, в envytools-xml — GMEM; поля RB_BLIT_DST_INFO (TILE_MODE бит 0-1, FLAGS бит 2, COLOR_FORMAT бит 7+) совпадают с xml, но enum формата там называется a6xx_color_fmt.

Раскладка пакетов: **[Ф]** по Xiaomi adreno_pm4.xml.h — CP_LOAD_STATE6_{0,1,2}; CP_SET_DRAW_STATE (3 dw на группу: COUNT бит 0-15, DIRTY 16, DISABLE 17, DISABLE_ALL_GROUPS 18, LOAD_IMMED 19, ENABLE_MASK 20-23, GROUP_ID 24-28; ADDR lo, hi); CP_EVENT_WRITE_0..3 (EVENT 0-7, TIMESTAMP бит 30; dw1/dw2 = адрес; dw3); CP_BLIT_0 (OP 0-3); enum'ы state_block/type/src, имена опкодов и event-типов; по v6.6 a6xx_gpu.c (a6xx_submit) — CP_INDIRECT_BUFFER_PFE = (lo, hi, size), CP_EVENT_WRITE cnt=4 = (event|флаги, lo, hi, значение). **[г]** (по памяти Mesa adreno_pm4.xml, не в выданных справочниках): CP_START_BIN (BIN_COUNT, PREFIX_ADDR lo/hi, PREFIX_DWORDS, BODY_DWORDS) и сама привязка опкода 0x50/0x51 (в справочнике Xiaomi 0x50/0x51 = CP_SET_BIN_MASK/SELECT, A5); CP_WAIT_MEM_GTE (0x14, справочник: CP_UNK_A6XX_14; раскладка reserved, POLL_ADDR lo/hi, REF); имена маркеров CP_SET_MARKER: справочник даёт a6xx_render_mode 1=BYPASS, 2=BINNING, 4=GMEM, 5=BLIT2D, 6=RESOLVE, в IB встречаются 0x1, 0x2, 0x7, 0xc, 0x15 (=5|0x10), 0x16 (=6|0x10); 0xc = BLIT2DSCALE (стоит перед CP_BLIT), 7 = YIELD, 5 = ENDVIS — по Mesa; КОНФЛИКТ: справочник называет 5 BLIT2D, но маркер 0x15 в IB1 стоит между REND и RESOLVE без блита рядом — по контексту ENDVIS; ENABLE_MASK группы SET_DRAW_STATE разложен на BINNING/GMEM/SYSMEM по Mesa; CP_DRAW_INDX_OFFSET с 64-бит INDX_BASE и MAX_INDICES (в Xiaomi-заголовке dw4=INDX_BASE 32 бит, dw5=INDX_SIZE; в данных dw5=0x27, dw6=NUM_INDICES=6/8000 — бьётся только с 64-бит раскладкой); STATE_TYPE (2 бита; ST6_UBO=2), STATE_SRC (SS6_BINDLESS=1, SS6_UBO=3), UBO-дескриптор (BASE_LO, hi: BASE_HI бит 0-16 + SIZE в старших 15 бит), DESC_SIZE в нижних 2 битах BINDLESS_BASE; имена событий 0x1a/0x1c/0x1d/0x25/0x31 (справочник Xiaomi: 0x1c/0x1d = UNK_1C/UNK_1D).

Контроль декодирования **[Ф]**: все заголовки PKT4/PKT7 прошли проверку чётности (cnt, reg/opcode); никаких «не PKT» слов; полнота разбора до конца снятого фрагмента каждого IB; обрезаны дампом два IB2 E1cz (VBIN, REND). Подробный пакет-за-пакетом листинг: ibdec/decoded-e1cz.txt, ibdec/decoded-e1cy.txt (≈ 2900 и 1300 строк); все адреса: ibdec/addrs-e1cz.tsv, ibdec/addrs-e1cy.tsv.

### 1.1 Покрытие снятых буферов

**E1cz (батч 664):**

| # | вид | GPU VA | PA (дамп) | declared dw | снято dw | % снято | тег NOP | пакетов | примечание |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | IB1 | 0x29_00218000 | 0xd9271000 | 275 | 275 | 100.0 | DX11 IBOS | 98 |  |
| 1 | IB2 | 0x29_00239000 | 0xdda71000 | 112 | 112 | 100.0 | DX11 ASYN | 36 |  |
| 2 | IB2 | 0x29_00152000 | 0xa7c91000 | 713 | 713 | 100.0 | DX11 VPRE | 127 |  |
| 3 | IB2 | 0x29_0062e010 | 0x1912ee010 | 127 | 127 | 100.0 | - | 30 | без NOP-тега: похоже на группу состояния (IB вызывается дважды) |
| 4 | IB2 | 0x29_00414000 | 0xcac98000 | 9123 | 1024 | 11.2 | DX11 VBIN | 314 | СНЯТ ТОЛЬКО НАЧАЛЬНЫЙ БЛОК; остаток 8099 dw = 32396 B |
| 5 | IB2 | 0x29_00321000 | 0xa7c95000 | 68 | 68 | 100.0 | DX11 LOAD | 29 |  |
| 6 | IB2 | 0x29_00435000 | 0x150b99000 | 263 | 263 | 100.0 | DX11 PREA | 82 |  |
| 7 | IB2 | 0x29_0062e010 | 0x1912ee010 | 127 | 127 | 100.0 | - | 30 | без NOP-тега: похоже на группу состояния (IB вызывается дважды) |
| 8 | IB2 | 0x29_0060d000 | 0x14d6cc000 | 2721 | 1024 | 37.6 | DX11 REND | 60 | СНЯТ ТОЛЬКО НАЧАЛЬНЫЙ БЛОК; остаток 1697 dw = 6788 B; последний пакет +0xfdc (op 0x43 cnt=60) обрезан: есть 8 из 60 dw |
| 9 | IB2 | 0x29_00342000 | 0xe4c96000 | 68 | 68 | 100.0 | DX11 STOR | 29 |  |

Размеры в байтах: VBIN 0x23a3 dw = 36 492 Б ≈ 9 страниц, снята 1 (первые 4096 Б: дамп «!dd [wc] pa L0x400»); REND 0xaa1 dw = 10 884 Б (3 страницы), снята 1, последний снятый пакет CP_SET_DRAW_STATE (+0xfdc, cnt=60) обрезан на 8 dw из 60 (20 групп, адреса групп неизвестны).

**E1cy (IB1 плоским дампом + 6 IB2):**

| # | вид | GPU VA | PA (дамп) | declared dw | снято dw | % снято | тег NOP | пакетов | примечание |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | IB1 | 0x29_0039c000 | 0x9b719000 | 703 | 703 | 100.0 | DX11 IBOS | 272 | плоский дамп L0x300; размер IB1 = 0x2bf dw по кольцу (батч fence 235, PLAN.md), слова 703..767 дампа — остаток прежнего батча, не декодируются |
| 1 | IB2 | 0x29_004c5000 | 0x1b9922000 | 264 | 264 | 100.0 | DX11 ASYN | 74 |  |
| 2 | IB2 | 0x29_0083d000 | 0xb2386000 | 697 | 697 | 100.0 | DX11 VPRE | 125 |  |
| 3 | IB2 | 0x29_005f3000 | 0x940cf000 | 72 | 72 | 100.0 | DX11 LOAD | 30 |  |
| 4 | IB2 | 0x29_01f1d000 | 0x187b32000 | 263 | 263 | 100.0 | DX11 PREA | 82 |  |
| 5 | IB2 | 0x29_0085e000 | 0xca587000 | 135 | 135 | 100.0 | DX11 REND | 6 |  |
| 6 | IB2 | 0x29_00614000 | 0xc91fd000 | 72 | 72 | 100.0 | DX11 STOR | 30 |  |

Не снято в E1cy: RT-группа 0x29_006de010 (127 dw; пять вызовов 0x29_006de010/20c/408/604/800, аналог 0x29_0062e010 в E1cz), поэтому RB_MRT/RB_DEPTH/RB_*_FLAG_BUFFER батча E1cy неизвестны; известны только 2D-цели и RB_BLIT_*. Не сняты и ещё 13 IB2-вызовов из IB1 E1cy (0x29_00407504 470 dw; PREA-подвызовы 0x29_01f1d41c/828/c34/e040 по 259 dw; REND-подвызовы 0x29_0085e21c 134 dw и 0x29_0085e434/568/69c по 77 dw) — полный список в 6.2. Конвенция диапазонов: для E1cz диапазон реально снят (ZERO за 0,21 с до сбоя, PLAN.md); для E1cy 0x24_04900000..0x24_04976000 — диапазон проверки из задания (верхняя граница исключена), его отображение входами не установлено; в колонках «в снятом диапазоне / floor64K в снятом» для E1cy читать «в диапазоне проверки».

## 2. Что за батч (структура)

**[Ф]** IB1 E1cz (теги NOP-заголовка: DX11 IBOS = IB1; DX11 ASYN/VPRE/VBIN/LOAD/PREA/REND/STOR = имена IB2, **[г]** расшифровка: async-заливка, предварительные состояния, проход видимости/биннинга, load, подготовка, рендер, store). Порядок исполнения (по IB1, маркеры/события из разбора):

- **IB1 0x29_00218000 (DX11 IBOS)**: IB->00239000 > SKIP_IB2=1 > EVT:CACHE_INVALIDATE? > EVT:UNK_3F > EVT:PC_CCU_INVALIDATE_DEPTH > EVT:PC_CCU_INVALIDATE_COLOR > EVT:LRZ_FLUSH > IB->00152000 > MARKER:RM6_BINNING > EVT:UNK_2C > IB->0062e010 > IB->00414000 > EVT:UNK_2D > EVT:CACHE_FLUSH_TS@0x29_00000000=0x0 > EVT:UNK_3F > START_BIN > IB->00321000 > IB->00435000 > IB->0062e010 > SKIP_IB2=1 > IB->0060d000 > SKIP_IB2=0 > MARKER:RM6_ENDVIS(0x15) > MARKER:RM6_RESOLVE(0x16) > IB->00342000 > MARKER:RM6_YIELD > END_BIN > EVT:PC_CCU_RESOLVE_TS?@0x29_00000008=0x0 > EVT:UNK_3F > EVT:LRZ_FLUSH > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_00000000=0xdead0000 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_00000000=0xdead0001 > EVT:UNK_3F > SKIP_IB2=0 > EVT:CACHE_FLUSH_TS@0x29_00000000=0xdead0000 > EVT:UNK_3F
- **IB2 0x29_00239000 (DX11 ASYN)**: MARKER:RM6_BYPASS > MARKER:RM6_BLIT2DSCALE > BLIT_OP:SCALE > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_00000008=0xdd > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_00000008=0xde > EVT:UNK_3F > WAIT_MEM_GTE@0x29_00000008>=0xde
- **IB2 0x29_00152000 (DX11 VPRE)**: 
- **IB2 0x29_0062e010 (без тега)**: 
- **IB2 0x29_00414000 (DX11 VBIN)** [частично]: EVT:UNK_3F > DRAW > DRAW > DRAW > DRAW > DRAW
- **IB2 0x29_00321000 (DX11 LOAD)**: EVT:BLIT
- **IB2 0x29_00435000 (DX11 PREA)**: 
- **IB2 0x29_0062e010 (без тега)**: 
- **IB2 0x29_0060d000 (DX11 REND)** [частично]: EVT:UNK_3F > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW
- **IB2 0x29_00342000 (DX11 STOR)**: EVT:BLIT

**[Ф+г]** Тайловый рендер в одну цель: RB_MRT[0] = A8_UNORM, TILE6_2, pitch 1792 Б, BASE 0x24_0048c000, без UBWC-флагов, без глубины/трафарета/LRZ (IB2 0x29_0062e010, вызывается дважды: перед VBIN и перед REND). Поверхность 1728x1632 (RB_BLIT_SCISSOR_BR=(1727,1631)); RB_BIN_CONTROL: BINW=896, BINH=864 -> сетка 2x2 = 4 бина = BIN_COUNT=4 в CP_START_BIN (0x29_000aa000, 0x20 dw префикс). RB_CCU_CNTL=0x40000288 (COLOR_OFFSET=0x80000 — смещение цветового кэша CCU в GMEM, единицы 4 КиБ; к адресам VA не относится), пишется в IB1 5 раз (+0x80, +0x25c, +0x370, +0x398, +0x3c0).

**[Ф]** E1cy (IB1 0x29_0039c000 по плоскому дампу, 0x2bf dw): тот же скелет, что у E1cz — ASYN (три 2D-заливки по 4 КиБ, после каждой CCU-flush события 0x1c/0x1d и CP_WAIT_MEM_GTE на метку 0x29_002ad008: >= 0x1e2, 0x1e4, 0x1e6), VPRE, RT-группа 0x29_006de010 (не снята), VBIN-аналог 0x29_00407504 (470 dw, не снят), CP_START_BIN BIN_COUNT=2 (RB_BIN_CONTROL BINW=384, BINH=448 для поверхности 768x448 -> 2x1 бина) с префиксом 0x29_00357000, LOAD, PREA, RT-группа, REND, STOR. **Дальше (E1cy-отличие от E1cz):** после END_BIN в IB1 идут ещё четыре прохода с маркером RM6_BYPASS (по Mesa — рендер без тайлов прямо в sysmem, CCU работает как кэш цели **[г]**): PREA-подвызовы +0x41c/+0x828/+0xc34/+0x1040 (259 dw), RT-группы +0x20c/+0x408/+0x604/+0x800, REND-подвызовы 0x29_0085e21c (134 dw) и 0x29_0085e434/568/69c (77 dw); IB1 заканчивается обычным концом (CCU-flush 0x1c/0x1d, CACHE_FLUSH_TS, 0x3f) на 0x2bf dw. Поверхность 768x448 8_8_8_8 TILE6_3 с UBWC-флагами (RB_BLIT_DST 0x24_0497e000, FLAG_DST 0x24_0497c000, pitch 3072).

## 3. Таблица всех 64-битных адресов GPU

Источник — ibdec/addrs-*.tsv (по одной строке на каждое появление: IB, смещение в слове и байтах, VA пакета, регистр/пакет, R/W, блок GPU, размер, addr&0xFFFF, floor64K, флаги проверки). Блок GPU — **[г]** по префиксу регистра/типу пакета. Ниже: семейства (все адреса сгруппированы; ненулевые), затем ВСЕ адреса зоны 0x24 построчно. Полные построчные таблицы всех ненулевых адресов (357 уникальных E1cz, 85 E1cy): ibdec/addr-table-e1cz.md, ibdec/addr-table-e1cy.md. Нулевые адреса (NULL) в таблицы не включены (VFD_FETCH[2..31], MRT[1..7], depth, LRZ, SP_PS_2D_SRC* — все нули).

Зоны (по биту 32+): 0x24 — поверхности (RT, 2D-назначения, UBWC-флаги); 0x27 — индексные буферы (0x27_00000000); 0x28 — вершинные буферы; 0x29 — команды/состояния/шейдеры/UBO/метки/bindless. Это **[г]** по характеру обращений; других зон в IB нет (0x23 — ложное срабатывание эвристики, убрано).

### 3.1 E1cz — семейства

| семейство (регистр/пакет) | записей | уникальных адресов | зоны | R/W | блок [г] | мин..макс адрес | в 0x24-диапазонах E1cz/E1cy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CP_INDIRECT_BUFFER | 9 | 8 | 0x29 | R | CP(IB fetch) | 0x29_00152000 .. 0x29_0062e010 | floor64K в снятом: 0 |
| RB_2D_DST | 1 | 1 | 0x24 | W | RB/CCU | 0x24_0048c000 | floor64K в снятом: 1 |
| EVENT_WRITE PC_CCU_FLUSH_DEPTH_TS? | 2 | 2 | 0x29 | W | RB/CCU/CP(ts write) | 0x29_00000000 .. 0x29_00000008 | floor64K в снятом: 0 |
| EVENT_WRITE PC_CCU_FLUSH_COLOR_TS? | 2 | 2 | 0x29 | W | RB/CCU/CP(ts write) | 0x29_00000000 .. 0x29_00000008 | floor64K в снятом: 0 |
| CP_WAIT_MEM_GTE POLL_ADDR | 1 | 1 | 0x29 | R | CP(poll) | 0x29_00000008 | floor64K в снятом: 0 |
| SP_VS_OBJ_START | 5 | 2 | 0x29 | R | SP | 0x29_002d7000 .. 0x29_003ad000 | floor64K в снятом: 0 |
| LOAD_STATE6 INDIRECT ST6_SHADER SB6_VS_SHADER | 5 | 2 | 0x29 | R | CP/HLSQ(state load) | 0x29_002d7000 .. 0x29_003ad000 | floor64K в снятом: 0 |
| LOAD_STATE6 DIRECT UBO[i] SB6_VS_SHADER | 5 | 2 | 0x29 | R | SP(UBO fetch) | 0x29_002d8000 .. 0x29_003ae000 | floor64K в снятом: 0 |
| VFD_FETCH[i].BASE | 10 | 5 | 0x28 | R | VFD | 0x28_00000000 .. 0x28_0003b000 | floor64K в снятом: 0 |
| SP_BINDLESS_BASE[i].ADDR | 25 | 25 | 0x29 | R | SP | 0x29_00062000 .. 0x29_0051c000 | floor64K в снятом: 0 |
| HLSQ_BINDLESS_BASE[i].ADDR | 25 | 25 | 0x29 | R | SP/HLSQ | 0x29_00062000 .. 0x29_0051c000 | floor64K в снятом: 0 |
| VSC_DRAW_STRM_SIZE_ADDRESS | 1 | 1 | 0x29 | W | VSC/CP | 0x29_00f17800 | floor64K в снятом: 0 |
| VSC_PRIM_STRM_ADDRESS | 1 | 1 | 0x29 | W | VSC/CP | 0x29_00f18000 | floor64K в снятом: 0 |
| VSC_DRAW_STRM_ADDRESS | 1 | 1 | 0x29 | W | VSC/CP | 0x29_0071f000 | floor64K в снятом: 0 |
| RB_MRT[i].BASE | 2 | 1 | 0x24 | W | RB/CCU | 0x24_0048c000 | floor64K в снятом: 1 |
| DRAW_INDX_OFFSET INDX_BASE (SRC=DMA) | 11 | 1 | 0x27 | R | PC/VFD(index fetch) | 0x27_00000000 | floor64K в снятом: 0 |
| EVENT_WRITE CACHE_FLUSH_TS | 2 | 1 | 0x29 | W | RB/CCU/CP(ts write) | 0x29_00000000 | floor64K в снятом: 0 |
| CP_START_BIN PREFIX_ADDR | 1 | 1 | 0x29 | R | CP(prefix IB fetch) | 0x29_000aa000 | floor64K в снятом: 0 |
| RB_BLIT_DST | 2 | 1 | 0x24 | W | RB/CCU | 0x24_0048c000 | floor64K в снятом: 1 |
| SET_DRAW_STATE group N | 307 | 307 | 0x29 | R | CP(state IB fetch) | 0x29_0008c528 .. 0x29_000a4d18 | floor64K в снятом: 0 |
| EVENT_WRITE PC_CCU_RESOLVE_TS? | 1 | 1 | 0x29 | W | RB/CCU/CP(ts write) | 0x29_00000008 | floor64K в снятом: 0 |

### 3.2 E1cy — семейства

| семейство (регистр/пакет) | записей | уникальных адресов | зоны | R/W | блок [г] | мин..макс адрес | в 0x24-диапазонах E1cz/E1cy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CP_INDIRECT_BUFFER | 21 | 20 | 0x29 | R | CP(IB fetch) | 0x29_00407504 .. 0x29_01f1e040 | floor64K в снятом: 0 |
| RB_2D_DST | 3 | 3 | 0x24 | W | RB/CCU | 0x24_023f4000 .. 0x24_04976000 | floor64K в снятом: 1 |
| EVENT_WRITE PC_CCU_FLUSH_DEPTH_TS? | 8 | 2 | 0x29 | W | RB/CCU/CP(ts write) | 0x29_002ad000 .. 0x29_002ad008 | floor64K в снятом: 0 |
| EVENT_WRITE PC_CCU_FLUSH_COLOR_TS? | 8 | 2 | 0x29 | W | RB/CCU/CP(ts write) | 0x29_002ad000 .. 0x29_002ad008 | floor64K в снятом: 0 |
| CP_WAIT_MEM_GTE POLL_ADDR | 3 | 1 | 0x29 | R | CP(poll) | 0x29_002ad008 | floor64K в снятом: 0 |
| SP_VS_OBJ_START | 1 | 1 | 0x29 | R | SP | 0x29_00657000 | floor64K в снятом: 0 |
| LOAD_STATE6 INDIRECT ST6_SHADER SB6_VS_SHADER | 1 | 1 | 0x29 | R | CP/HLSQ(state load) | 0x29_00657000 | floor64K в снятом: 0 |
| VFD_FETCH[i].BASE | 1 | 1 | 0x28 | R | VFD | 0x28_0007a000 | floor64K в снятом: 0 |
| SP_BINDLESS_BASE[i].ADDR | 5 | 5 | 0x29 | R | SP | 0x29_00308400 .. 0x29_01bbe000 | floor64K в снятом: 0 |
| HLSQ_BINDLESS_BASE[i].ADDR | 5 | 5 | 0x29 | R | SP/HLSQ | 0x29_00308400 .. 0x29_01bbe000 | floor64K в снятом: 0 |
| VSC_DRAW_STRM_SIZE_ADDRESS | 1 | 1 | 0x29 | W | VSC/CP | 0x29_0281a800 | floor64K в снятом: 0 |
| VSC_PRIM_STRM_ADDRESS | 1 | 1 | 0x29 | W | VSC/CP | 0x29_0281b000 | floor64K в снятом: 0 |
| VSC_DRAW_STRM_ADDRESS | 1 | 1 | 0x29 | W | VSC/CP | 0x29_02022000 | floor64K в снятом: 0 |
| EVENT_WRITE CACHE_FLUSH_TS | 6 | 1 | 0x29 | W | RB/CCU/CP(ts write) | 0x29_002ad000 | floor64K в снятом: 0 |
| CP_START_BIN PREFIX_ADDR | 1 | 1 | 0x29 | R | CP(prefix IB fetch) | 0x29_00357000 | floor64K в снятом: 0 |
| RB_BLIT_FLAG_DST | 2 | 1 | 0x24 | W | RB/CCU | 0x24_0497c000 | floor64K в снятом: 1 |
| RB_BLIT_DST | 2 | 1 | 0x24 | W | RB/CCU | 0x24_0497e000 | floor64K в снятом: 1 |
| SET_DRAW_STATE group N | 62 | 46 | 0x29 | R | CP(state IB fetch) | 0x29_00350498 .. 0x29_00351680 | floor64K в снятом: 0 |
| DRAW_INDX_OFFSET INDX_BASE (SRC=DMA) | 2 | 1 | 0x27 | R | PC/VFD(index fetch) | 0x27_00000000 | floor64K в снятом: 0 |
| EVENT_WRITE PC_CCU_RESOLVE_TS? | 1 | 1 | 0x29 | W | RB/CCU/CP(ts write) | 0x29_002ad008 | floor64K в снятом: 0 |

### 3.3 Все адреса зоны 0x24 (оба эпизода)

| эп. | адрес | регистр/пакет | IB (тег)+смещение | addr&0xFFFF | страниц до адреса в окне 64К | floor64K | в снятом диапазоне / floor64K / ==FAR |
| --- | --- | --- | --- | --- | --- | --- | --- |
| e1cz | 0x24_0048c000 | RB_2D_DST | 0x29_00239000 DX11 ASYN +0x134 | 0xc000 | 12 | 0x24_00480000 | нет / ДА / ДА |
| e1cz | 0x24_0048c000 | RB_MRT[0].BASE | 0x29_0062e010  +0x10 | 0xc000 | 12 | 0x24_00480000 | нет / ДА / ДА |
| e1cz | 0x24_0048c000 | RB_BLIT_DST | 0x29_00321000 DX11 LOAD +0xd8 | 0xc000 | 12 | 0x24_00480000 | нет / ДА / ДА |
| e1cz | 0x24_0048c000 | RB_MRT[0].BASE | 0x29_0062e010  +0x10 | 0xc000 | 12 | 0x24_00480000 | нет / ДА / ДА |
| e1cz | 0x24_0048c000 | RB_BLIT_DST | 0x29_00342000 DX11 STOR +0xd8 | 0xc000 | 12 | 0x24_00480000 | нет / ДА / ДА |
| e1cy | 0x24_03381000 | RB_2D_DST | 0x29_004c5000 DX11 ASYN +0x134 | 0x1000 | 1 | 0x24_03380000 | нет / нет / нет |
| e1cy | 0x24_04976000 | RB_2D_DST | 0x29_004c5000 DX11 ASYN +0x264 | 0x6000 | 6 | 0x24_04970000 | нет / ДА / ДА |
| e1cy | 0x24_023f4000 | RB_2D_DST | 0x29_004c5000 DX11 ASYN +0x394 | 0x4000 | 4 | 0x24_023f0000 | нет / нет / нет |
| e1cy | 0x24_0497c000 | RB_BLIT_FLAG_DST | 0x29_005f3000 DX11 LOAD +0xd4 | 0xc000 | 12 | 0x24_04970000 | нет / ДА / ДА |
| e1cy | 0x24_0497e000 | RB_BLIT_DST | 0x29_005f3000 DX11 LOAD +0xe8 | 0xe000 | 14 | 0x24_04970000 | нет / ДА / ДА |
| e1cy | 0x24_0497c000 | RB_BLIT_FLAG_DST | 0x29_00614000 DX11 STOR +0xd4 | 0xc000 | 12 | 0x24_04970000 | нет / ДА / ДА |
| e1cy | 0x24_0497e000 | RB_BLIT_DST | 0x29_00614000 DX11 STOR +0xe8 | 0xe000 | 14 | 0x24_04970000 | нет / ДА / ДА |

Какие пакеты/регистры с адресами в снятых IB ВСТРЕЧАЮТСЯ **[Ф]**: CP_INDIRECT_BUFFER (0x3f), CP_SET_DRAW_STATE (0x43; в снятой части E1cz/E1cy все группы — адреса 0x29; DISABLE_ALL_GROUPS-группы без адреса не учтены), CP_LOAD_STATE6_GEOM (0x32: SRC=INDIRECT шейдер, SRC=DIRECT с UBO-дескрипторами, SRC=UBO), CP_EVENT_WRITE (0x46, записи меток), CP_DRAW_INDX_OFFSET (0x38, INDX_BASE), CP_START_BIN (0x50), CP_WAIT_MEM_GTE (0x14), регистры: RB_2D_DST*, RB_MRT[i].BASE, RB_BLIT_DST/FLAG_DST, SP_PS_2D_SRC*, SP_*_OBJ_START, SP_(HLSQ_)BINDLESS_BASE[i], VFD_FETCH[i].BASE, VSC_*_STRM_ADDRESS. НЕ встречаются **[Ф]**: CP_REG_TO_MEM, CP_MEM_TO_REG, CP_MEM_WRITE, CP_COND_EXEC/COND_WRITE/COND_REG_EXEC, CP_WAIT_REG_MEM, CP_DRAW_INDIRECT/INDX_INDIRECT/INDIRECT_MULTI/AUTO, CP_EXEC_CS, CP_SET_CTXSWITCH_IB, LOAD_STATE6 с SRC=BINDLESS, inline-дескрипторы A6XX_TEX_CONST (текстурные базы в IB не пишутся — они только в bindless-наборах вне IB), RB_DEPTH/STENCIL/*_FLAG_BUFFER с ненулевым адресом.

Прочие замечания по адресам:
- SP_BINDLESS_BASE[i]/HLSQ_BINDLESS_BASE[i]: младшие 2 бита значения = 3 (**[г]** DESC_SIZE=64 Б по Mesa); адрес набора = значение & ~3. Пять наборов на draw; от draw к draw базы растут шагом (набор0 +0x4000, набор1 +0x2000, набор2 +0x800, набор3 +0x780, набор4 +0x180): дескрипторы нарезаются из кольца/кучи. Содержимое наборов в IB отсутствует.
- События записи метки/fence: E1cz — 0x29_00000000 (IB1: CACHE_FLUSH_TS и CCU-flush с 0xdead0000/0xdead0001) и 0x29_00000008 (ASYN: CCU-flush 0xdd/0xde); E1cy — 0x29_002ad000 (IB1, те же значения-заглушки) и 0x29_002ad008 (ASYN: 0x1e1..0x1e6): одна страница меток процесса, +0 для IB1 и +8 для ASYN **[г]**. CP_WAIT_MEM_GTE (0x14) ждёт на 0x29_...008 значение >= 0xde (E1cz) / >= 0x1e2, 0x1e4, 0x1e6 (E1cy) **[г]**.
- Запись CP_INDIRECT_BUFFER: 0x29_00239000 (ASYN, 112 dw), 0x29_00152000 (VPRE, 713), 0x29_0062e010 (state, 127) x2, 0x29_00414000 (VBIN, 9123), 0x29_00321000 (LOAD, 68), 0x29_00435000 (PREA, 263), 0x29_0060d000 (REND, 2721), 0x29_00342000 (STOR, 68). Размеры из пакета совпадают с n в заголовках дампа **[Ф]**.
- Индексы: DRAW_INDX_OFFSET (SRC=DMA, 16 бит) INDX_BASE=0x27_00000000 для всех 11 draw E1cz (MAX_INDICES=6 = квады, NUM_INSTANCES 66/5/22/36/1/7/1/1) и 2 draw E1cy (MAX_INDICES=8000) **[Ф раскладка 64-бит — г]**. Вершины: VFD_FETCH[0] 0x28_0003b000 (SIZE 0x10, STRIDE 4) и VFD_FETCH[1] 0x28_000065e8/6a08/6a58 (SIZE ~0x343a4, STRIDE 0x10).

## 4. 2D-блиты и цели рендера

### 4.1 E1cz — 2D-блит (единственный CP_BLIT)

**2D-блит #1: e1cz IB2 0x29_00239000 +0x174 (пакет CP_BLIT, op=3 SCALE)**

- RB_2D_BLIT_CNTL=0x00f00280: ROTATE=ROTATE_0 SOLID_COLOR COLOR_FORMAT=FMT6_A8_UNORM MASK=0xf IFMT=R2D_RAW
- RB_2D_DST_INFO=0x302: формат=FMT6_A8_UNORM, тайлинг=TILE6_3, FLAGS(UBWC)=0, SRGB=0
- RB_2D_DST=0x24_0048c000 (кратность 64 КиБ: НЕТ; addr&0xFFFF=0xc000); PITCH=1792 B (raw 0x1c << 6)
- прямоугольник назначения GRAS_2D_DST_TL/BR (BR включительно): X 856..1590, Y 318..388 = 735x71 px; bpp=1
- [г консервативно] тайлинг TILE6_3: строки округлены до 32 -> [0x24_0050a000, 0x24_00542000) (229376 B)
- FLAGS: RB_2D_DST_FLAGS(0x8c20..) в пакетах НЕ записывается (блок 0x8c17 cnt=9 покрывает 0x8c17..0x8c1f); FLAGS-бит INFO=0; плоскости PLANE1/2=0x00_00000000/0x00_00000000 (нулевые)
- источник: SOLID_COLOR=1 -> источник НЕ читается (заливка цветом C0..C3=0x0,0x0,0x0,0x0); SP_PS_2D_SRC_INFO=0x0, SP_PS_2D_SRC=0x00_00000000, SIZE=0x0, PITCH raw 0x0, SP_PS_2D_SRC_FLAGS=0x00_00000000; SRC_TL/BR X/Y=[0, 0, 0, 0]
- SP_2D_DST_FORMAT(0xacc0)=0x0000f181
- окно CCU 64 КиБ: [0x24_00480000, 0x24_00490000); страниц до RB_2D_DST внутри окна: 12; FAR 0x24_00480000; floor64K(RB_2D_DST)==FAR: ДА; floor64K в диапазоне снятом [0x24_00407000..0x24_0048bfff]: ДА

### 4.2 E1cy — 2D-блиты (три в ASYN)

**2D-блит #1: e1cy IB2 0x29_004c5000 +0x174 (пакет CP_BLIT, op=3 SCALE)**

- RB_2D_BLIT_CNTL=0x05f00580: ROTATE=ROTATE_0 SOLID_COLOR COLOR_FORMAT=FMT6_8_UINT MASK=0xf IFMT=R2D_INT8
- RB_2D_DST_INFO=0x5: формат=FMT6_8_UINT, тайлинг=TILE6_LINEAR, FLAGS(UBWC)=0, SRGB=0
- RB_2D_DST=0x24_03381000 (кратность 64 КиБ: НЕТ; addr&0xFFFF=0x1000); PITCH=64 B (raw 0x1 << 6)
- прямоугольник назначения GRAS_2D_DST_TL/BR (BR включительно): X 0..63, Y 0..63 = 64x64 px; bpp=1
- [Ф по формуле] линейный: затрагивает [0x24_03381000, 0x24_03382000) (4096 B, 1 стр.)
- строки RMW: границы по строке в пределах pitch; все адреса >= RB_2D_DST (смещения неотрицательны)
- FLAGS: RB_2D_DST_FLAGS(0x8c20..) в пакетах НЕ записывается (блок 0x8c17 cnt=9 покрывает 0x8c17..0x8c1f); FLAGS-бит INFO=0; плоскости PLANE1/2=0x00_00000000/0x00_00000000 (нулевые)
- источник: SOLID_COLOR=1 -> источник НЕ читается (заливка цветом C0..C3=0x0,0x0,0x0,0x0); SP_PS_2D_SRC_INFO=0x0, SP_PS_2D_SRC=0x00_00000000, SIZE=0x0, PITCH raw 0x0, SP_PS_2D_SRC_FLAGS=0x00_00000000; SRC_TL/BR X/Y=[0, 0, 0, 0]
- SP_2D_DST_FORMAT(0xacc0)=0x0000f02d
- окно CCU 64 КиБ: [0x24_03380000, 0x24_03390000); страниц до RB_2D_DST внутри окна: 1; FAR 0x24_04970000; floor64K(RB_2D_DST)==FAR: нет; floor64K в диапазоне проверки [0x24_04900000..0x24_04975fff]: нет

**2D-блит #2: e1cy IB2 0x29_004c5000 +0x2a4 (пакет CP_BLIT, op=3 SCALE)**

- RB_2D_BLIT_CNTL=0x05f00580: ROTATE=ROTATE_0 SOLID_COLOR COLOR_FORMAT=FMT6_8_UINT MASK=0xf IFMT=R2D_INT8
- RB_2D_DST_INFO=0x5: формат=FMT6_8_UINT, тайлинг=TILE6_LINEAR, FLAGS(UBWC)=0, SRGB=0
- RB_2D_DST=0x24_04976000 (кратность 64 КиБ: НЕТ; addr&0xFFFF=0x6000); PITCH=64 B (raw 0x1 << 6)
- прямоугольник назначения GRAS_2D_DST_TL/BR (BR включительно): X 0..63, Y 0..63 = 64x64 px; bpp=1
- [Ф по формуле] линейный: затрагивает [0x24_04976000, 0x24_04977000) (4096 B, 1 стр.)
- строки RMW: границы по строке в пределах pitch; все адреса >= RB_2D_DST (смещения неотрицательны)
- FLAGS: RB_2D_DST_FLAGS(0x8c20..) в пакетах НЕ записывается (блок 0x8c17 cnt=9 покрывает 0x8c17..0x8c1f); FLAGS-бит INFO=0; плоскости PLANE1/2=0x00_00000000/0x00_00000000 (нулевые)
- источник: SOLID_COLOR=1 -> источник НЕ читается (заливка цветом C0..C3=0x0,0x0,0x0,0x0); SP_PS_2D_SRC_INFO=0x0, SP_PS_2D_SRC=0x00_00000000, SIZE=0x0, PITCH raw 0x0, SP_PS_2D_SRC_FLAGS=0x00_00000000; SRC_TL/BR X/Y=[0, 0, 0, 0]
- SP_2D_DST_FORMAT(0xacc0)=0x0000f02d
- окно CCU 64 КиБ: [0x24_04970000, 0x24_04980000); страниц до RB_2D_DST внутри окна: 6; FAR 0x24_04970000; floor64K(RB_2D_DST)==FAR: ДА; floor64K в диапазоне проверки [0x24_04900000..0x24_04975fff]: ДА

**2D-блит #3: e1cy IB2 0x29_004c5000 +0x3d4 (пакет CP_BLIT, op=3 SCALE)**

- RB_2D_BLIT_CNTL=0x05f00580: ROTATE=ROTATE_0 SOLID_COLOR COLOR_FORMAT=FMT6_8_UINT MASK=0xf IFMT=R2D_INT8
- RB_2D_DST_INFO=0x5: формат=FMT6_8_UINT, тайлинг=TILE6_LINEAR, FLAGS(UBWC)=0, SRGB=0
- RB_2D_DST=0x24_023f4000 (кратность 64 КиБ: НЕТ; addr&0xFFFF=0x4000); PITCH=64 B (raw 0x1 << 6)
- прямоугольник назначения GRAS_2D_DST_TL/BR (BR включительно): X 0..63, Y 0..63 = 64x64 px; bpp=1
- [Ф по формуле] линейный: затрагивает [0x24_023f4000, 0x24_023f5000) (4096 B, 1 стр.)
- строки RMW: границы по строке в пределах pitch; все адреса >= RB_2D_DST (смещения неотрицательны)
- FLAGS: RB_2D_DST_FLAGS(0x8c20..) в пакетах НЕ записывается (блок 0x8c17 cnt=9 покрывает 0x8c17..0x8c1f); FLAGS-бит INFO=0; плоскости PLANE1/2=0x00_00000000/0x00_00000000 (нулевые)
- источник: SOLID_COLOR=1 -> источник НЕ читается (заливка цветом C0..C3=0x0,0x0,0x0,0x0); SP_PS_2D_SRC_INFO=0x0, SP_PS_2D_SRC=0x00_00000000, SIZE=0x0, PITCH raw 0x0, SP_PS_2D_SRC_FLAGS=0x00_00000000; SRC_TL/BR X/Y=[0, 0, 0, 0]
- SP_2D_DST_FORMAT(0xacc0)=0x0000f02d
- окно CCU 64 КиБ: [0x24_023f0000, 0x24_02400000); страниц до RB_2D_DST внутри окна: 4; FAR 0x24_04970000; floor64K(RB_2D_DST)==FAR: нет; floor64K в диапазоне проверки [0x24_04900000..0x24_04975fff]: нет

Сводка по 2D-блитам **[Ф]**: за каждым блитом в IB идут события 0x1c, 0x1d (CCU flush depth/color с записью метки), 0x3f и CP_WAIT_MEM_GTE на метку (E1cz: 0xdd/0xde; E1cy: 0x1e1/0x1e2, 0x1e3/0x1e4, 0x1e5/0x1e6) — CP ждёт сброса CCU после каждого блита **[г: семантика]**; все 4 — CP_BLIT OP=SCALE(3), RB_2D_BLIT_CNTL SOLID_COLOR=1, цвет 0, MASK=0xf, SCISSOR=0; ROTATE_0; RB_2D_DST_FLAGS (0x8c20..) не записывается ни в одном из пакетов (блок 0x8c17 cnt=9 покрывает 0x8c17..0x8c1f; FLAGS-бит INFO=0), так что утверждение «адрес RB_2D_DST_FLAGS записан нулём» (Codex, E1cz-заметка) по дампу не подтверждается: он НЕ записан, значение берётся из предыдущего состояния (неизвестно). Бит FLAGS=0 => флаговый буфер не должен использоваться **[г]**. E1cy: info=0x5 = FMT6_8_UINT, TILE6_LINEAR — ЛИНЕЙНЫЙ (Codex прав); E1cz: info=0x302 = FMT6_A8_UNORM, TILE6_3 (НЕ линейный: тайловый).

### 4.3 RB_BLIT (CP_EVENT_WRITE BLIT=0x1e в IB2 LOAD и STOR)

RB_BLIT_DST/RB_BLIT_FLAG_DST — адреса из регистров 0x88d8/0x88dc (waddress, align 64). Направление чтения/записи по xml не определяется: RB_BLIT_INFO=0x203 (LOAD: UNK0|GMEM(xml)/FAST_CLEAR(заголовок Xiaomi, бит 1)) и 0x200 (STOR) **[г]**; охват — по строкам, консервативно, с округлением до 32 строк (**[г]**).

E1cz:

| IB (тег) | пакет | RB_BLIT_INFO | DST_INFO (формат/тайл/FLAGS) | RB_BLIT_DST | PITCH B | FLAG_DST | SCISSOR TL..BR | охват по строкам [г] | addr&0xFFFF | floor64K | флаги проверки |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0x29_00321000 DX11 LOAD | +0x108 CP_EVENT_WRITE BLIT | 0x203 [UNK0 GMEM UNK8=0x2] | 0x103 [TILE_MODE=TILE6_3 COLOR_FORMAT=FMT6_A8_UNORM] | 0x24_0048c000 | 1792 | 0x00_00000000 | (0,0)..(1727,1631) | [0x24_0048c000, 0x24_00756000) | 0xc000 | 0x24_00480000 | FLOOR64K_IN_FREED,WIN64K_OVERLAPS_FREED,FLOOR64K==FAR |
| 0x29_00342000 DX11 STOR | +0x108 CP_EVENT_WRITE BLIT | 0x200 [UNK8=0x2] | 0x103 [TILE_MODE=TILE6_3 COLOR_FORMAT=FMT6_A8_UNORM] | 0x24_0048c000 | 1792 | 0x00_00000000 | (0,0)..(1727,1631) | [0x24_0048c000, 0x24_00756000) | 0xc000 | 0x24_00480000 | FLOOR64K_IN_FREED,WIN64K_OVERLAPS_FREED,FLOOR64K==FAR |

E1cy:

| IB (тег) | пакет | RB_BLIT_INFO | DST_INFO (формат/тайл/FLAGS) | RB_BLIT_DST | PITCH B | FLAG_DST | SCISSOR TL..BR | охват по строкам [г] | addr&0xFFFF | floor64K | флаги проверки |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0x29_005f3000 DX11 LOAD | +0x118 CP_EVENT_WRITE BLIT | 0x203 [UNK0 GMEM UNK8=0x2] | 0x1807 [TILE_MODE=TILE6_3 FLAGS COLOR_FORMAT=FMT6_8_8_8_8_UNORM] | 0x24_0497e000 | 3072 | 0x24_0497c000 | (0,0)..(767,447) | [0x24_0497e000, 0x24_04ace000) | 0xe000 | 0x24_04970000 | FLOOR64K_IN_FREED,WIN64K_OVERLAPS_FREED,FLOOR64K==FAR |
| 0x29_00614000 DX11 STOR | +0x118 CP_EVENT_WRITE BLIT | 0x200 [UNK8=0x2] | 0x1807 [TILE_MODE=TILE6_3 FLAGS COLOR_FORMAT=FMT6_8_8_8_8_UNORM] | 0x24_0497e000 | 3072 | 0x24_0497c000 | (0,0)..(767,447) | [0x24_0497e000, 0x24_04ace000) | 0xe000 | 0x24_04970000 | FLOOR64K_IN_FREED,WIN64K_OVERLAPS_FREED,FLOOR64K==FAR |

### 4.4 Цели рендера E1cz (IB2 0x29_0062e010, оба вызова идентичны)

RB_MRT[0]: BUF_INFO=0x202 (A8_UNORM, TILE6_2), PITCH=1792, BASE=0x24_0048c000 (align=1 в xml), BASE_GMEM=0; RB_MRT_FLAG_BUFFER[0]=0 (нет UBWC); MRT[1..7] — нули; RB_DEPTH_BUFFER_INFO=DEPTH6_NONE, BASE=0; RB_DEPTH_FLAG_BUFFER_BASE=0; GRAS_LRZ_BUFFER_BASE=0, GRAS_LRZ_FAST_CLEAR_BUFFER_BASE=0; GRAS_2D_BLIT_INFO=A8 **[Ф]**. Расхождение тайлинга: MRT0 использует TILE6_2, а 2D-блит и RB_BLIT_DST — TILE6_3 над теми же 0x24_0048c000 и pitch 1792 **[Ф]**; смысл различия — **[г]** (в Mesa TILE6_2 — вариант для мелких/1-байтных форматов). Полный перечень RB_* регистров и значений: ibdec/rb-regs-inventory.md.

## 5. Выравнивание 64 КиБ: регистры и адреса (дополнение координатора: CCU читает base & ~0xFFFF)

**[Ф] Адресные регистры, участвующие в целях рендера/блитов (xml: envytools a6xx.xml):**

| регистр (offset) | тип в xml | align (байт) | нижних бит игнорируется | игнорирует 16 бит? | shr/low-поля | записан в IB (E1cz / E1cy) | значения: addr&0xFFFF |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0x8c18 RB_2D_DST | waddress | 64 | 6 (<= 64 B) | нет | - | e1cz: 0x24_0048c000(0xc000); e1cy: 0x24_023f4000(0x4000), 0x24_03381000(0x1000), 0x24_04976000(0x6000) | 0xc000; 0x1000; 0x6000; 0x4000 |
| 0x8c1b RB_2D_DST_PLANE1 | waddress | 64 | 6 (<= 64 B) | нет | - | e1cz: 0x00_00000000(0x0000); e1cy: 0x00_00000000(0x0000) | - |
| 0x8c1e RB_2D_DST_PLANE2 | waddress | 64 | 6 (<= 64 B) | нет | - | e1cz: 0x00_00000000(0x0000); e1cy: 0x00_00000000(0x0000) | - |
| 0x8c20 RB_2D_DST_FLAGS | waddress | 64 | 6 (<= 64 B) | нет | - | не записывался | - |
| 0x8c23 RB_2D_DST_FLAGS_PLANE | waddress | 64 | 6 (<= 64 B) | нет | - | не записывался | - |
| 0x88d8 RB_BLIT_DST | waddress | 64 | 6 (<= 64 B) | нет | - | e1cz: 0x24_0048c000(0xc000); e1cy: 0x24_0497e000(0xe000) | 0xc000; 0xc000; 0xe000; 0xe000 |
| 0x88dc RB_BLIT_FLAG_DST | waddress | 64 | 6 (<= 64 B) | нет | - | e1cy: 0x24_0497c000(0xc000) | 0xc000; 0xc000 |
| 0x8825 RB_MRT[0].BASE | waddress | 1 | 0 (<= 1 B) | нет | - | e1cz: 0x24_0048c000(0xc000) | 0xc000; 0xc000 |
| 0x8903 RB_MRT_FLAG_BUFFER[0].ADDR | waddress | 64 | 6 (<= 64 B) | нет | - | e1cz: 0x00_00000000(0x0000) | - |
| 0x8875 RB_DEPTH_BUFFER_BASE | waddress | 64 | 6 (<= 64 B) | нет | - | e1cz: 0x00_00000000(0x0000) | - |
| 0x8884 RB_STENCIL_BUFFER_BASE | waddress | 64 | 6 (<= 64 B) | нет | - | не записывался | - |
| 0x8900 RB_DEPTH_FLAG_BUFFER_BASE | waddress | 64 | 6 (<= 64 B) | нет | - | e1cz: 0x00_00000000(0x0000) | - |
| 0x88f1 RB_UNK_FLAG_BUFFER_BASE | waddress | 64 | 6 (<= 64 B) | нет | - | не записывался | - |
| 0x8927 RB_SAMPLE_COUNT_ADDR | waddress | 16 | 4 (<= 16 B) | нет | - | не записывался | - |
| 0x8e51 RB_UNKNOWN_8E51 | waddress | 1 | 0 (<= 1 B) | нет | - | не записывался | - |
| 0x8103 GRAS_LRZ_BUFFER_BASE | waddress | 256 | 8 (<= 256 B) | нет | - | e1cz: 0x00_00000000(0x0000) | - |
| 0x8106 GRAS_LRZ_FAST_CLEAR_BUFFER_BASE | waddress | 64 | 6 (<= 64 B) | нет | - | e1cz: 0x00_00000000(0x0000) | - |
| 0xb4c2 SP_PS_2D_SRC | address | 16 | 4 (<= 16 B) | нет | - | e1cz: 0x00_00000000(0x0000); e1cy: 0x00_00000000(0x0000) | - |
| 0xb4ca SP_PS_2D_SRC_FLAGS | address | 16 | 4 (<= 16 B) | нет | - | e1cz: 0x00_00000000(0x0000); e1cy: 0x00_00000000(0x0000) | - |

Факты **[Ф]** по этой таблице и xml:
- В xml у reg64-адресов (всего 67 reg64; 175 в kernel a6xx.xml) значения align: 1 (3 шт.), 16, 32, 64, 128, 256 — максимум 256 Б. Ни одного поля адреса с low=16/shr=16 (типа «биты 0..15 игнорируются») нет ни в envytools-xml, ни в kernel/a6xx.xml. Поля с shr 12 (RB_MRT[i].BASE_GMEM, RB_CCU_CNTL.COLOR_OFFSET) — смещения в GMEM (4 КиБ), не VA.
- RB_CCU_CNTL (0x8e07) = 0x40000288 (COLOR_OFFSET=0x80000, GMEM=0), пишется только в IB1 (E1cz: 5 раз; E1cy: то же значение в снятой части IB1); не содержит VA. RB_UNKNOWN_8E01 (kernel xml: RB_RBP_CNTL)=0, 0x8e04 (v6.6: RB_DBG_ECO_CNTL)=0x00100000, 0x8e09 (в envytools-xml «invalid», в kernel a6xx.xml RB_UNKNOWN_8E09 для A7XX)=4, 0x0e11 (UCHE_UNKNOWN_0E11)=0, 0xaaf2 (SP_UNKNOWN_AAF2)=0xc00000 — записываются в IB2/IB1, все скалярные значения, не адреса. RB_UNKNOWN_8E51 (единственный RB-регистр с type=waddress, align=1: «GMEM save/restore для preemption», 32-бит) в IB НЕ записывается. RB_NC_MODE_CNTL (0x8e08, поля LOWER_BIT/UPPER_BIT = highest bank bit) в IB тоже не пишется (инициализация, не в IB).
- Не кратны 64 КиБ ВСЕ записанные ненулевые адреса зоны 0x24 (раздел 3.3): 0x24_0048c000 (смещение 0xc000, в окне 12 страниц до базы), 0x24_04976000 (0x6000, 6 страниц), 0x24_0497c000 (0xc000), 0x24_0497e000 (0xe000), 0x24_03381000 (0x1000), 0x24_023f4000 (0x4000). Кратных 64 КиБ адресов 0x24 нет (нулевые базы — отсутствие поверхности).
- Из них floor64K = FAR у 4 из 6 (E1cz — единственный адрес; E1cy — 3 из 5 адресов, остальные два (0x24_03381000, 0x24_023f4000) имеют окна вне диапазона проверки).

**[г] Объяснение «почему CCU читает по base & ~0xFFFF»:** XML не даёт механизма на уровне регистров; по данным — CCU/RB работает с окном 64 КиБ, в которое попадает база поверхности (выравнивание до окна = 1<<16). Совместимое наблюдение: в mainline a6xx_gpu.c (v6.6, a6xx_set_ubwc_config) для A650/A660 hbb_lo=3, hbb_hi=0 => highest bank bit = 13+3 = 16 (**[Ф] по исходнику v6.6; значение, запрограммированное qcdx, в RB_NC_MODE_CNTL/TPL1_NC_MODE_CNTL/SP_NC_MODE_CNTL/UCHE_MODE_CNTL не снято**): банковая перестановка тайлов/кэш-окно CCU завязаны на биты адреса <= 16, т.е. естественная гранулярность 64 КиБ. Если база не выровнена до окна, обращение CCU к первой строке/метке окна (floor64K) попадает в нижние страницы окна, которые принадлежат СОСЕДНЕМУ выделению (E1cz: 12 страниц 0x24_00480000..0x24_0048bfff — ровно хвост снятого диапазона; E1cy: 6 страниц до RB_2D_DST, 0x24_04970000..0x24_04975fff — хвост диапазона проверки; то, что эти страницы не отображены, входами не установлено). Это объясняет оба сбоя одним механизмом: ОС сняла отображение выделения, вплотную предшествующего поверхности, а поверхность (и её 64 КиБ окно) осталась отображённой частично.

Проверяемые следствия **[г]**: (i) на E1cz окно 0x24_00480000..0x24_0048ffff = 12 неотображённых + 4 отображённые страницы (0x8c..0x8f в L3) — первое же обращение к окну даёт сбой на 0x24_00480000 (так и было, FAR ровно на нижней границе); (ii) блиты E1cy #1 и #3 не падают, если страницы их окон отображены (проверка по таблицам RAM после остановки не делалась); (iii) выровненная до 64 КиБ база (либо охранные отображённые страницы в окне) устраняет сбой без изменения команд.

## 6. Ответ на вопрос (4): пути к снятому диапазону

### 6.1 Прямой поиск по всем словам IB

E1cz (диапазон 0x24_00407000..0x24_0048bfff) — совпадений ПО САМОМУ диапазону нет; есть 4 пары слов с адресом 0x24_0048c000 (floor64K в диапазоне; сам адрес вне диапазона):

- 0x29_00239000 +0x134 -> 0x24_0048c000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff
- 0x29_0062e010 +0x10 -> 0x24_0048c000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff
- 0x29_00321000 +0xd8 -> 0x24_0048c000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff
- 0x29_00342000 +0xd8 -> 0x24_0048c000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff

E1cy (диапазон проверки 0x24_04900000..0x24_04975fff; в задании верхняя граница 0x24_04976000 — трактую как исключённую, при включительной трактовке RB_2D_DST=0x24_04976000 даёт попадание на границу):

- 0x29_004c5000 +0x264 -> 0x24_04976000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff
- 0x29_005f3000 +0xd4 -> 0x24_0497c000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff
- 0x29_005f3000 +0xe8 -> 0x24_0497e000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff
- 0x29_00614000 +0xd4 -> 0x24_0497c000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff
- 0x29_00614000 +0xe8 -> 0x24_0497e000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff

Окно 64 КиБ, содержащее FAR, — какие адреса IB в нём лежат:
- E1cz [0x24_00480000, 0x24_00490000):
- 0x24_0048c000: RB_2D_DST@DX11 ASYN; RB_MRT[0].BASE@0x29_0062e010; RB_BLIT_DST@DX11 LOAD; RB_MRT[0].BASE@0x29_0062e010; RB_BLIT_DST@DX11 STOR
- E1cy [0x24_04970000, 0x24_04980000):
- 0x24_04976000: RB_2D_DST@DX11 ASYN
- 0x24_0497c000: RB_BLIT_FLAG_DST@DX11 LOAD; RB_BLIT_FLAG_DST@DX11 STOR
- 0x24_0497e000: RB_BLIT_DST@DX11 LOAD; RB_BLIT_DST@DX11 STOR

**[Ф] Вывод (4):** прямых ссылок в диапазон нет; адреса, чьё 64-КиБ окно задевает диапазон — только перечисленные выше. Остальные адреса (E1cz 356, E1cy 80) лежат в зонах 0x27/0x28/0x29 (floor64K ни одного в диапазоне проверки, колонка «floor64K в снятом: 0» в таблицах 3.1/3.2).

### 6.2 Пакеты, читающие память по адресу, которого в IB нет: что дочитать

Что именно уже известно (адреса в IB есть), но содержимое памяти в дампе отсутствует — читать на следующей остановке (только ОЗУ; страницы GPU VA переводить в PA обходом таблиц процесса, как в ptwalk.py). Колонки: VA, длина B, зачем. Построчные адреса групп SET_DRAW_STATE — в конце ibdec/addr-table-e1cz.md и addr-table-e1cy.md. Для E1cy в таблице первыми идут 14 НЕ снятых вызовов IB2 из IB1.

**E1cz** (bindless-наборы повторяются по draw: 5 наборов x 5 draw — 1 в VPRE и 4 в снятой части VBIN):

| VA | длина | что |
| --- | --- | --- |
| 0x29_00415000 | 0x7e8c | остаток IB2 0x29_00414000 (DX11 VBIN): слов 1024..9122 из 9123; страницы ВА надо переводить в ФА обходом (дамп был одной страницей [wc]) |
| 0x29_0060e000 | 0x1a84 | остаток IB2 0x29_0060d000 (DX11 REND): слов 1024..2720 из 2721; страницы ВА надо переводить в ФА обходом (дамп был одной страницей [wc]) |
| 0x29_00000000 | 0x1000 | страница меток/fence (EVENT_WRITE PC_CCU_FLUSH_DEPTH_TS?...) |
| 0x29_003ad000 | 0x100 | шейдер/состояние для LOAD_STATE6 INDIRECT (NUM_UNIT=2 DST_OFF=0x0) |
| 0x29_003ae000 | 0x10000 | UBO (LOAD_STATE6 DIRECT UBO[18] SB6_VS_SHADER), размер из дескриптора |
| 0x28_0003b000 | 0x10 | вершинный буфер (VFD_FETCH[0].BASE) SIZE=0x10 B STRIDE=0x4 |
| 0x28_000065e8 | 0x343a4 | вершинный буфер (VFD_FETCH[1].BASE) SIZE=0x343a4 B STRIDE=0x10 |
| 0x29_00384000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[0] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00466000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[1] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_004ff000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[2] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00062000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[3] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_002ecc00 | 0x1000 | bindless-набор SP_BINDLESS_BASE[4] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00f17800 | 0x100 | буфер VSC (VSC_DRAW_STRM_SIZE_ADDRESS) |
| 0x29_00f18000 | 0x100 | буфер VSC (VSC_PRIM_STRM_ADDRESS) |
| 0x29_0071f000 | 0x100 | буфер VSC (VSC_DRAW_STRM_ADDRESS) |
| 0x27_00000000 | 0xc | индексный буфер: MAX_INDICES=6 idx=16bit |
| 0x29_002d7000 | 0x100 | шейдер/состояние для LOAD_STATE6 INDIRECT (NUM_UNIT=1 DST_OFF=0x0) |
| 0x29_002d8000 | 0x10000 | UBO (LOAD_STATE6 DIRECT UBO[18] SB6_VS_SHADER), размер из дескриптора |
| 0x29_00388000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[0] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00468000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[1] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_004ff800 | 0x1000 | bindless-набор SP_BINDLESS_BASE[2] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00062780 | 0x1000 | bindless-набор SP_BINDLESS_BASE[3] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_002ecd80 | 0x1000 | bindless-набор SP_BINDLESS_BASE[4] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x28_00000000 | 0x3a98c | вершинный буфер (VFD_FETCH[0].BASE) SIZE=0x3a98c B STRIDE=0xc |
| 0x29_0038c000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[0] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_0046a000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[1] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00500000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[2] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00062f00 | 0x1000 | bindless-набор SP_BINDLESS_BASE[3] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_002ecf00 | 0x1000 | bindless-набор SP_BINDLESS_BASE[4] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x28_00006a08 | 0x33f84 | вершинный буфер (VFD_FETCH[1].BASE) SIZE=0x33f84 B STRIDE=0x10 |
| 0x29_00390000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[0] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_0046c000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[1] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00500800 | 0x1000 | bindless-набор SP_BINDLESS_BASE[2] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00063680 | 0x1000 | bindless-набор SP_BINDLESS_BASE[3] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_002ed080 | 0x1000 | bindless-набор SP_BINDLESS_BASE[4] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00394000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[0] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_0046e000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[1] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00501000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[2] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_0051c000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[3] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_002ed200 | 0x1000 | bindless-набор SP_BINDLESS_BASE[4] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x28_00006a58 | 0x33f34 | вершинный буфер (VFD_FETCH[1].BASE) SIZE=0x33f34 B STRIDE=0x10 |
| 0x29_000aa000 | 0x80 | префикс CP_START_BIN (PREFIX_DWORDS=0x20) |

Группы SET_DRAW_STATE E1cz (307 групп, читает CP по COUNT dw каждая), объединённые экстенты:
- 0x29_0008c528 .. 0x29_0008dfe4 (6844 B, групп: 72)
- 0x29_000a1000 .. 0x29_000a4d20 (15648 B, групп: 235)

**E1cy:**

| VA | длина | что |
| --- | --- | --- |
| 0x29_006de010 | 0x1fc | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x1d8, но НЕ СНЯТ (size=127 dw) |
| 0x29_00407504 | 0x758 | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x1e8, но НЕ СНЯТ (size=470 dw) |
| 0x29_01f1d41c | 0x40c | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x4d4, но НЕ СНЯТ (size=259 dw) |
| 0x29_006de20c | 0x1fc | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x4fc, но НЕ СНЯТ (size=127 dw) |
| 0x29_0085e21c | 0x218 | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x53c, но НЕ СНЯТ (size=134 dw) |
| 0x29_01f1d828 | 0x40c | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x694, но НЕ СНЯТ (size=259 dw) |
| 0x29_006de408 | 0x1fc | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x6bc, но НЕ СНЯТ (size=127 dw) |
| 0x29_0085e434 | 0x134 | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x6fc, но НЕ СНЯТ (size=77 dw) |
| 0x29_01f1dc34 | 0x40c | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x854, но НЕ СНЯТ (size=259 dw) |
| 0x29_006de604 | 0x1fc | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x87c, но НЕ СНЯТ (size=127 dw) |
| 0x29_0085e568 | 0x134 | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x8bc, но НЕ СНЯТ (size=77 dw) |
| 0x29_01f1e040 | 0x40c | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0xa14, но НЕ СНЯТ (size=259 dw) |
| 0x29_006de800 | 0x1fc | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0xa3c, но НЕ СНЯТ (size=127 dw) |
| 0x29_0085e69c | 0x134 | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0xa7c, но НЕ СНЯТ (size=77 dw) |
| 0x29_002ad000 | 0x1000 | страница меток/fence (EVENT_WRITE PC_CCU_FLUSH_DEPTH_TS?...) |
| 0x29_00657000 | 0x100 | шейдер/состояние для LOAD_STATE6 INDIRECT (NUM_UNIT=1 DST_OFF=0x0) |
| 0x28_0007a000 | 0x27100 | вершинный буфер (VFD_FETCH[0].BASE) SIZE=0x27100 B STRIDE=0x20 |
| 0x29_01b59000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[0] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_01b8d000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[1] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_01bbe000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[2] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_01b79300 | 0x1000 | bindless-набор SP_BINDLESS_BASE[3] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00308400 | 0x1000 | bindless-набор SP_BINDLESS_BASE[4] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_0281a800 | 0x100 | буфер VSC (VSC_DRAW_STRM_SIZE_ADDRESS) |
| 0x29_0281b000 | 0x100 | буфер VSC (VSC_PRIM_STRM_ADDRESS) |
| 0x29_02022000 | 0x100 | буфер VSC (VSC_DRAW_STRM_ADDRESS) |
| 0x29_00357000 | 0x80 | префикс CP_START_BIN (PREFIX_DWORDS=0x20) |
| 0x27_00000000 | 0x3e80 | индексный буфер: MAX_INDICES=8000 idx=16bit |

Группы SET_DRAW_STATE E1cy (62 группы), экстент:
- 0x29_00350498 .. 0x29_00351688 (4592 B, групп: 62)

Приоритет дочитывания **[г]**: (0) E1cy: RT-группа 0x29_006de010 (127 dw) — покажет RB_MRT[0].BASE/DEPTH/FLAG батча E1cy (аналог 0x29_0062e010 в E1cz) и четыре RM6_BYPASS-прохода (REND 0x29_0085e21c…); (1) остатки VBIN/REND E1cz (там возможны RB_*/блиты и 20 групп DRAW_STATE из обрезанного пакета); (2) bindless-наборы — единственное место для базовых адресов текстур 0x24_*, которых нет в IB; (3) группы SET_DRAW_STATE (в них регистровые записи состояния, в т.ч. возможно VFD_FETCH/SP_*_TEX_*); (4) UBO/шейдеры — вряд ли содержат 0x24, но малы.

## 7. Что последнее перед концом каждого IB (маркеры, события)

Последние пакеты каждого IB (для частично снятых VBIN/REND — хвост снятого фрагмента, не конец IB):

### 7.1 E1cz

- **IB1 0x29_00218000 (DX11 IBOS)**:
  - +0x41c CP_EVENT_WRITE(0x46) cnt=1 EVENT=UNK_3F
  - +0x424 CP_WAIT_FOR_IDLE(0x26) cnt=0
  - +0x428 CP_SKIP_IB2_ENABLE_GLOBAL(0x1d) cnt=1
  - +0x430 CP_EVENT_WRITE(0x46) cnt=4 EVENT=CACHE_FLUSH_TS ADDR=0x29_00000000
  - +0x444 CP_EVENT_WRITE(0x46) cnt=1 EVENT=UNK_3F
- **IB2 0x29_00239000 (DX11 ASYN)**:
  - +0x174 CP_BLIT(0x2c) cnt=1
  - +0x17c CP_EVENT_WRITE(0x46) cnt=4 EVENT=PC_CCU_FLUSH_DEPTH_TS? ADDR=0x29_00000008
  - +0x190 CP_EVENT_WRITE(0x46) cnt=4 EVENT=PC_CCU_FLUSH_COLOR_TS? ADDR=0x29_00000008
  - +0x1a4 CP_EVENT_WRITE(0x46) cnt=1 EVENT=UNK_3F
  - +0x1ac CP_UNK_A6XX_14(0x14) cnt=4
- **IB2 0x29_00152000 (DX11 VPRE)**:
  - +0xaf4 PKT4 reg 0x8100 GRAS_LRZ_CNTL cnt=1
  - +0xafc PKT4 reg 0xa00e VFD_INDEX_OFFSET cnt=1
  - +0xb04 PKT4 reg 0xa00f VFD_INSTANCE_START_OFFSET cnt=1
  - +0xb0c CP_UNKNOWN_1A(0x1a) cnt=1
  - +0xb14 CP_SET_DRAW_STATE(0x43) cnt=3
- **IB2 0x29_0062e010 (без тега)**:
  - +0x1bc PKT4 reg 0x8900 RB_DEPTH_FLAG_BUFFER_BASE cnt=3
  - +0x1cc PKT4 reg 0x8881 RB_STENCIL_INFO cnt=1
  - +0x1d4 PKT4 reg 0x8098 GRAS_SU_DEPTH_BUFFER_INFO cnt=1
  - +0x1dc PKT4 reg 0x8103 GRAS_LRZ_BUFFER_BASE cnt=5
  - +0x1f4 PKT4 reg 0x8102 GRAS_2D_BLIT_INFO cnt=1
- **IB2 0x29_00414000 (DX11 VBIN)** [СНЯТ ЧАСТИЧНО: хвост снятого фрагмента, НЕ конец IB]:
  - +0xfd8 PKT4 reg 0xa863 SP_DS_CONFIG cnt=1
  - +0xfe0 PKT4 reg 0xa894 SP_GS_CONFIG cnt=1
  - +0xfe8 PKT4 reg 0xa824 SP_VS_INSTRLEN cnt=1
  - +0xff0 PKT4 reg 0xa822 SP_VS_TEX_COUNT cnt=1
  - +0xff8 PKT4 reg 0x8001 GRAS_VS_CL_CNTL cnt=1
- **IB2 0x29_00321000 (DX11 LOAD)**:
  - +0x0d0 PKT4 reg 0x88d7 RB_BLIT_DST_INFO cnt=5
  - +0x0e8 PKT4 reg 0x88d5 RB_MSAA_CNTL cnt=2
  - +0x0f4 PKT4 reg 0x88d0 RB_UNKNOWN_88D0 cnt=1
  - +0x0fc PKT4 reg 0x88d1 RB_BLIT_SCISSOR_TL cnt=2
  - +0x108 CP_EVENT_WRITE(0x46) cnt=1 EVENT=BLIT
- **IB2 0x29_00435000 (DX11 PREA)**:
  - +0x2c4 CP_UNKNOWN_1A(0x1a) cnt=1
  - +0x2cc CP_SET_DRAW_STATE(0x43) cnt=3
  - +0x2dc CP_SET_MODE(0x63) cnt=1
  - +0x2e4 CP_SET_DRAW_STATE(0x43) cnt=75
  - +0x414 CP_SET_MODE(0x63) cnt=1
- **IB2 0x29_0062e010 (без тега)**:
  - +0x1bc PKT4 reg 0x8900 RB_DEPTH_FLAG_BUFFER_BASE cnt=3
  - +0x1cc PKT4 reg 0x8881 RB_STENCIL_INFO cnt=1
  - +0x1d4 PKT4 reg 0x8098 GRAS_SU_DEPTH_BUFFER_INFO cnt=1
  - +0x1dc PKT4 reg 0x8103 GRAS_LRZ_BUFFER_BASE cnt=5
  - +0x1f4 PKT4 reg 0x8102 GRAS_2D_BLIT_INFO cnt=1
- **IB2 0x29_0060d000 (DX11 REND)** [СНЯТ ЧАСТИЧНО: хвост снятого фрагмента, НЕ конец IB]:
  - +0xea8 CP_DRAW_INDX_OFFSET(0x38) cnt=3 DRAW
  - +0xeb8 CP_SET_DRAW_STATE(0x43) cnt=60
  - +0xfac PKT4 reg 0xa00e VFD_INDEX_OFFSET cnt=1
  - +0xfb4 PKT4 reg 0xa00f VFD_INSTANCE_START_OFFSET cnt=1
  - +0xfbc CP_DRAW_INDX_OFFSET(0x38) cnt=7 DRAW
  - (после снятого фрагмента: обрезанный пакет (1015, 67, 60, 8))
- **IB2 0x29_00342000 (DX11 STOR)**:
  - +0x0d0 PKT4 reg 0x88d7 RB_BLIT_DST_INFO cnt=5
  - +0x0e8 PKT4 reg 0x88d5 RB_MSAA_CNTL cnt=2
  - +0x0f4 PKT4 reg 0x88d0 RB_UNKNOWN_88D0 cnt=1
  - +0x0fc PKT4 reg 0x88d1 RB_BLIT_SCISSOR_TL cnt=2
  - +0x108 CP_EVENT_WRITE(0x46) cnt=1 EVENT=BLIT

### 7.2 E1cy

- **IB1 0x29_0039c000 (DX11 IBOS)**:
  - +0xac0 CP_EVENT_WRITE(0x46) cnt=4 EVENT=PC_CCU_FLUSH_COLOR_TS? ADDR=0x29_002ad000
  - +0xad4 CP_EVENT_WRITE(0x46) cnt=1 EVENT=UNK_3F
  - +0xadc CP_WAIT_FOR_IDLE(0x26) cnt=0
  - +0xae0 CP_EVENT_WRITE(0x46) cnt=4 EVENT=CACHE_FLUSH_TS ADDR=0x29_002ad000
  - +0xaf4 CP_EVENT_WRITE(0x46) cnt=1 EVENT=UNK_3F
- **IB2 0x29_004c5000 (DX11 ASYN)**:
  - +0x3d4 CP_BLIT(0x2c) cnt=1
  - +0x3dc CP_EVENT_WRITE(0x46) cnt=4 EVENT=PC_CCU_FLUSH_DEPTH_TS? ADDR=0x29_002ad008
  - +0x3f0 CP_EVENT_WRITE(0x46) cnt=4 EVENT=PC_CCU_FLUSH_COLOR_TS? ADDR=0x29_002ad008
  - +0x404 CP_EVENT_WRITE(0x46) cnt=1 EVENT=UNK_3F
  - +0x40c CP_UNK_A6XX_14(0x14) cnt=4
- **IB2 0x29_0083d000 (DX11 VPRE)**:
  - +0xab4 PKT4 reg 0x8100 GRAS_LRZ_CNTL cnt=1
  - +0xabc PKT4 reg 0xa00e VFD_INDEX_OFFSET cnt=1
  - +0xac4 PKT4 reg 0xa00f VFD_INSTANCE_START_OFFSET cnt=1
  - +0xacc CP_UNKNOWN_1A(0x1a) cnt=1
  - +0xad4 CP_SET_DRAW_STATE(0x43) cnt=3
- **IB2 0x29_005f3000 (DX11 LOAD)**:
  - +0x0e0 PKT4 reg 0x88d7 RB_BLIT_DST_INFO cnt=5
  - +0x0f8 PKT4 reg 0x88d5 RB_MSAA_CNTL cnt=2
  - +0x104 PKT4 reg 0x88d0 RB_UNKNOWN_88D0 cnt=1
  - +0x10c PKT4 reg 0x88d1 RB_BLIT_SCISSOR_TL cnt=2
  - +0x118 CP_EVENT_WRITE(0x46) cnt=1 EVENT=BLIT
- **IB2 0x29_01f1d000 (DX11 PREA)**:
  - +0x2c4 CP_UNKNOWN_1A(0x1a) cnt=1
  - +0x2cc CP_SET_DRAW_STATE(0x43) cnt=3
  - +0x2dc CP_SET_MODE(0x63) cnt=1
  - +0x2e4 CP_SET_DRAW_STATE(0x43) cnt=75
  - +0x414 CP_SET_MODE(0x63) cnt=1
- **IB2 0x29_0085e000 (DX11 REND)**:
  - +0x010 CP_SET_DRAW_STATE(0x43) cnt=63
  - +0x110 CP_EVENT_WRITE(0x46) cnt=1 EVENT=UNK_3F
  - +0x118 CP_DRAW_INDX_OFFSET(0x38) cnt=7 DRAW
  - +0x138 CP_SET_DRAW_STATE(0x43) cnt=48
  - +0x1fc CP_DRAW_INDX_OFFSET(0x38) cnt=7 DRAW
- **IB2 0x29_00614000 (DX11 STOR)**:
  - +0x0e0 PKT4 reg 0x88d7 RB_BLIT_DST_INFO cnt=5
  - +0x0f8 PKT4 reg 0x88d5 RB_MSAA_CNTL cnt=2
  - +0x104 PKT4 reg 0x88d0 RB_UNKNOWN_88D0 cnt=1
  - +0x10c PKT4 reg 0x88d1 RB_BLIT_SCISSOR_TL cnt=2
  - +0x118 CP_EVENT_WRITE(0x46) cnt=1 EVENT=BLIT

Последовательности маркеров/событий (CP_SET_MARKER, CP_EVENT_WRITE, WAIT_MEM_GTE, BLIT, DRAW, IB-вызовы), E1cy:

- **IB1 0x29_0039c000 (DX11 IBOS)**: IB->004c5000 > SKIP_IB2=1 > EVT:CACHE_INVALIDATE? > EVT:UNK_3F > EVT:PC_CCU_INVALIDATE_DEPTH > EVT:PC_CCU_INVALIDATE_COLOR > EVT:LRZ_FLUSH > IB->0083d000 > MARKER:RM6_BINNING > EVT:UNK_2C > IB->006de010 > IB->00407504 > EVT:UNK_2D > EVT:CACHE_FLUSH_TS@0x29_002ad000=0x0 > EVT:UNK_3F > START_BIN > IB->005f3000 > IB->01f1d000 > IB->006de010 > SKIP_IB2=1 > IB->0085e000 > SKIP_IB2=0 > MARKER:RM6_ENDVIS(0x15) > MARKER:RM6_RESOLVE(0x16) > IB->00614000 > MARKER:RM6_YIELD > END_BIN > EVT:PC_CCU_RESOLVE_TS?@0x29_002ad008=0x0 > EVT:UNK_3F > EVT:LRZ_FLUSH > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_002ad000=0xdead0000 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_002ad000=0xdead0001 > EVT:UNK_3F > SKIP_IB2=0 > EVT:CACHE_FLUSH_TS@0x29_002ad000=0xdead0000 > EVT:UNK_3F > SKIP_IB2=0 > EVT:CACHE_INVALIDATE? > EVT:UNK_3F > EVT:PC_CCU_INVALIDATE_DEPTH > EVT:PC_CCU_INVALIDATE_COLOR > EVT:LRZ_FLUSH > MARKER:RM6_BYPASS > IB->01f1d41c > IB->006de20c > SKIP_IB2=1 > IB->0085e21c > SKIP_IB2=0 > EVT:LRZ_FLUSH > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_002ad000=0xdead0000 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_002ad000=0xdead0001 > EVT:UNK_3F > EVT:CACHE_FLUSH_TS@0x29_002ad000=0xdead0000 > EVT:UNK_3F > SKIP_IB2=0 > EVT:CACHE_INVALIDATE? > EVT:UNK_3F > EVT:PC_CCU_INVALIDATE_DEPTH > EVT:PC_CCU_INVALIDATE_COLOR > EVT:LRZ_FLUSH > MARKER:RM6_BYPASS > IB->01f1d828 > IB->006de408 > SKIP_IB2=1 > IB->0085e434 > SKIP_IB2=0 > EVT:LRZ_FLUSH > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_002ad000=0xdead0000 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_002ad000=0xdead0001 > EVT:UNK_3F > EVT:CACHE_FLUSH_TS@0x29_002ad000=0xdead0000 > EVT:UNK_3F > SKIP_IB2=0 > EVT:CACHE_INVALIDATE? > EVT:UNK_3F > EVT:PC_CCU_INVALIDATE_DEPTH > EVT:PC_CCU_INVALIDATE_COLOR > EVT:LRZ_FLUSH > MARKER:RM6_BYPASS > IB->01f1dc34 > IB->006de604 > SKIP_IB2=1 > IB->0085e568 > SKIP_IB2=0 > EVT:LRZ_FLUSH > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_002ad000=0xdead0000 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_002ad000=0xdead0001 > EVT:UNK_3F > EVT:CACHE_FLUSH_TS@0x29_002ad000=0xdead0000 > EVT:UNK_3F > SKIP_IB2=0 > EVT:CACHE_INVALIDATE? > EVT:UNK_3F > EVT:PC_CCU_INVALIDATE_DEPTH > EVT:PC_CCU_INVALIDATE_COLOR > EVT:LRZ_FLUSH > MARKER:RM6_BYPASS > IB->01f1e040 > IB->006de800 > SKIP_IB2=1 > IB->0085e69c > SKIP_IB2=0 > EVT:LRZ_FLUSH > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_002ad000=0xdead0000 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_002ad000=0xdead0001 > EVT:UNK_3F > EVT:CACHE_FLUSH_TS@0x29_002ad000=0xdead0000 > EVT:UNK_3F
- **IB2 0x29_004c5000 (DX11 ASYN)**: MARKER:RM6_BYPASS > MARKER:RM6_BLIT2DSCALE > BLIT_OP:SCALE > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_002ad008=0x1e1 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_002ad008=0x1e2 > EVT:UNK_3F > WAIT_MEM_GTE@0x29_002ad008>=0x1e2 > MARKER:RM6_BYPASS > MARKER:RM6_BLIT2DSCALE > BLIT_OP:SCALE > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_002ad008=0x1e3 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_002ad008=0x1e4 > EVT:UNK_3F > WAIT_MEM_GTE@0x29_002ad008>=0x1e4 > MARKER:RM6_BYPASS > MARKER:RM6_BLIT2DSCALE > BLIT_OP:SCALE > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_002ad008=0x1e5 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_002ad008=0x1e6 > EVT:UNK_3F > WAIT_MEM_GTE@0x29_002ad008>=0x1e6
- **IB2 0x29_0083d000 (DX11 VPRE)**: 
- **IB2 0x29_005f3000 (DX11 LOAD)**: EVT:BLIT
- **IB2 0x29_01f1d000 (DX11 PREA)**: 
- **IB2 0x29_0085e000 (DX11 REND)**: EVT:UNK_3F > DRAW > DRAW
- **IB2 0x29_00614000 (DX11 STOR)**: EVT:BLIT

Замечания **[Ф]**: ASYN в обоих эпизодах кончается событиями CCU flush (0x1c, 0x1d) + 0x3f + WAIT_MEM_GTE на метку; LOAD и STOR кончаются CP_EVENT_WRITE BLIT; концы IB1 E1cz и E1cy (после 0x2bf dw — полный конец, тот же шаблон) — CCU-события (RESOLVE_TS 0x1a, FLUSH_DEPTH/COLOR 0x1c/0x1d, CACHE_FLUSH_TS 0x04) с записью меток на 0x29_00000000/8. Имена событий 0x1a/0x1c/0x1d/0x25/0x31 — **[г]** (Mesa); в справочнике Xiaomi: 0x18/0x19 = PC_CCU_INVALIDATE_DEPTH/COLOR, 0x1e = BLIT, 0x26 = LRZ_FLUSH, 0x1c/0x1d = UNK_1C/UNK_1D.

## 8. Гипотезы, что их различит, и чтения для следующей остановки

| # | гипотеза | за | против/неизвестно |
| --- | --- | --- | --- |
| H1 | CCU/RB обращается к окну 64 КиБ, содержащему базу поверхности; нижние страницы окна принадлежат снятому соседнему выделению (основная) | FAR = floor64K(базы) в 2 из 2; три адреса E1cy в одном окне; FSYNR1=4 (CCU); блит лежит выше базы; все базы не кратны 64 КиБ | механизм в xml/заголовках не описан; не знаем, какой пакет исполнялся |
| H2 | чтение идёт через bindless-дескриптор/UBO (ссылка вне IB) на снятое выделение | наборы не сняты | FAR = floor64K(база) — случайное совпадение дважды маловероятно; FSYNR1=4 |
| H3 | CP-ERR (illegal instruction) — следствие того же сбоя или протухших данных IB2, а SMMU-сбой — вторичный | LOAD/STOR отображены за 1,8/0,8 мс до CP-ERR (PLAN) | снятое содержимое валидно (после сбоя); VBIN/REND не дочитаны |

Что различит **[г]** (чтения без правок, решение координатора; MMIO по правилам kd — только в KICK-контексте): 
1. CP_IB1_BASE/_HI/_REM_SIZE (0x0928..0x092a), CP_IB2_BASE (0x092b..0x092d), CP_SDS_BASE (0x092e..0x0930), CP_MRB_BASE (0x0931..0x0933) — какой IB/какая группа/какое чтение CP были текущими; один этот набор отвечает, ASYN это, LOAD, REND или STOR.
2. Значения RB_NC_MODE_CNTL (0x8e08), TPL1_NC_MODE_CNTL (0xb604), SP_NC_MODE_CNTL (0xae02), UCHE_MODE_CNTL (0x0e01), RBBM_NC_MODE_CNTL (0x0534) — highest bank bit, запрограммированный qcdx (без MMIO — из трассы инициализации qcdx).
3. Для каждой 64-КиБ-невыровненной поверхности в батче — отображены ли ВСЕ страницы окна floor64K..+0xFFFF (по таблицам RAM): для E1cy блитов #1 (0x24_03380000..) и #3 (0x24_023f0000..) — ожидаем «отображены».
4. Дочитывание из 6.2 (остатки VBIN/REND, bindless-наборы, группы).
5. Опровергающий прогон H1 (одна правка): выровнять в KMD базу поверхностей, использующих CCU/RB (RT и цели 2D-заливок), до 64 КиБ либо оставлять отображёнными страницы окна — сбой на floor64K должен исчезнуть; не делалось.

## 9. Воспроизведение и файлы

    python -I work/tasks/nokd-20261115/ibdec/ibdec.py

Создаёт в work/tasks/nokd-20261115/ibdec/: decoded-e1cz.txt, decoded-e1cy.txt (полный листинг пакет-за-пакетом: регистры по имени с полями, значения, 64-бит адреса), addrs-e1cz.tsv, addrs-e1cy.tsv (все адреса со смещением/пакетом), addr-table-e1cz.md, addr-table-e1cy.md (полные таблицы уникальных адресов + все группы SET_DRAW_STATE + экстенты), rb-regs-inventory.md (все RB_* значения), report-tables.md (исходные таблицы для этого отчёта). Скрипт читает work/runs/*-ib*-dump.txt и xml справочника, ничего не пишет вне своей папки; устройство не нужно.

Известные ограничения скрипта: имена опкодов/событий 0x14/0x50/0x51/0x1a/0x1c/0x1d/0x25/0x31 и раскладки пакетов — по памяти Mesa (помечены [г]); блок GPU — по префиксу регистра; тайловые охваты блитов — консервативные оценки (строки, округлённые до 32); раскладку TILE6_2/TILE6_3 по байтам не моделирует.
