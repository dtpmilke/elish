# IBDEC-E1DA-557 — декод служебного IB 557 (E1da) и кандидаты вставки до смены корня
Дата: 2026-11-16 ~17:10. Автор: агент elish-research (a9687ea48f18679a7), сохранено координатором дословно по смыслу. Только чтение; устройство не трогалось.
Вход: work/runs/e1da-ib-dump.txt (sha1 d00779af3cedc2556c5365612ea32815e6c595e3), ibdec.py (запуск из scratchpad, проект не менялся).

## Вывод
IB 557 — единственная отрисовка: текстурная RECTLIST-копия 2560x1600 (TEX_CONST 8888 linear, pitch 10240, база 0x00_067e0000 -> RB_MRT[0] 8888 linear база 0x00_00420000). Задаёт только VS/FS (программы в зоне 0x80_), HS/DS/GS/CS выключает. Адресов 0x29_ нет. Старый шейдер — в состоянии от батча 556, которое IB 557 переписывает поздно. Механизм по дампу не доказан [г].

## Q1. Последовательность IB 557 [факт] (индекс dword)
- [0] SET_MARKER BYPASS; [2] WAIT_FOR_IDLE; [3..24] 11 регистров (SP_FLOAT_CNTL 0xae04, SP_AE03, VPC_9602, RB_8E04=0x100000, SP_AE00, TPL1_B600, VPC_9600=0x02000000, GRAS_8600, RB_8E01, HLSQ_BE04, RB_8E09).
- [25] HLSQ_INVALIDATE_CMD (0xbb08) = 0x0007ffff (VS..CS_STATE, CS_IBO, GFX_IBO, GFX_SHARED_CONST, BINDLESS 0x1f; бит 19 CS_SHARED_CONST не стоит).
- [27] CP_SET_DRAW_STATE: одна группа 0x00040000 (DISABLE_ALL_GROUPS), адрес 0.
- [31..213] состояние; [214] LOAD_STATE6 DIRECT константы VS; [234] шейдер VS; [240] шейдер FS; [273]/[372] сэмплер/TEX_CONST (NOP-вставки 0x8824420/0x8824580); [403] константы VS.
- [415] CP_DRAW_INDX_OFFSET RECTLIST AUTO_INDEX 2 индекса 1 экземпляр — единственная отрисовка; CP_BLIT/EVENT BLIT нет.
- [419..439] события 0x1c, 0x1d (на 0x80_00002000), 0x18, 0x19, 0x04 CACHE_FLUSH_TS, WFI, 0x31.
- Байты 0xfc — regid 252 («не используется»), не заливка.

## Q2. Стадии [факт]
| Стадия | SP_xS_CTRL_REG0 | SP_xS_CONFIG (dw) | HLSQ_xS_CNTL (dw) | SP_xS_OBJ_START (dw) | INSTRLEN | LOAD_STATE6 ST6_SHADER |
|---|---|---|---|---|---|---|
| VS | 0x00020182 | 0x00060700 EN (111) | 0x142 EN (98) | 0x80_00003480 (146) | 2 | INDIRECT, 2, 0x80_00003480 |
| FS | 0x04520080 (238) | 0x00860700 EN (113) | 0x13e EN (103) | 0x80_00003580 (180) | 1 | INDIRECT, 1, 0x80_00003580 |
| HS/DS/GS | — | 0 (115/117/119) | 0 (98) | — | — | — |
| CS | — | 0 (121) | 0 (105) | — | — | — |
Окно старого состояния: VS/FS включаются в [98]/[103]/[111]/[113], OBJ_START пишутся только в [146]/[180] — до этого регистры держат значения от 556 [г: читает ли железо программу по записи этих регистров].

## Q3. IB 556 и IB2 (0x29_00830000, 0x29_00eb0010, 0x29_01ba0000) [факт]
- Нет LOAD_STATE6 / SP_xS_OBJ_START / CONFIG / INSTRLEN; шейдеры задают группы SET_DRAW_STATE 0x29_005a537c..0x29_005a6520 (не сняты). Пары 01ab0000 00000029 в дампе нет.
- memstore +0x18 = 0x1c54 (следующий пакет после IB в кольце); [г] CP уже в IB 557 или сразу после входа.
- В кольце E1da 50 переключений на служебный корень; перед 18 стояли батчи с отрисовкой, 17 прошли без сбоя [г: гонка по времени].

## Q4. Mesa/kgsl
- turnip/freedreno локально нет; по памяти [г]: restore-IB = CACHE_INVALIDATE, 0xbb08, WFI (тот же приём, что в IB 557).
- 0xbb08 = SP_UPDATE_CNTL в kernel/a6xx.xml:4874 (тот же регистр): «clears pending loads queued up by CP_LOAD_STATE6».
- kgsl adreno_iommu.c: WFM, пустой IB_PFE, WFI, WFI, WFM; SMMU_TABLE_UPDATE 4 слова; MEM_WRITE; WFM; WFI; SET_DRAW_STATE 0x40000 0 0; CACHE_INVALIDATE. 0xbb08 в kgsl/Linux a6xx не пишется.

## Q5. Кандидаты (вставка ДО смены корня, под старым корнем)
- A (2–3 слова): `40bb0801 0007ffff` перед существующим WAIT_FOR_IDLE (окно PROT0) или `40bb0801 0007ffff 70268000` после WFI. Проверяет: отложенные LOAD_STATE6 прошлого контекста переживают WFI. Риск низкий.
- B (~21 слово, если A не поможет): после WFI до смены обнулить стадии: `48b80004 0 0 0 0` (HLSQ_VS..GS_CNTL), `40bb1001 0` (HLSQ_FS_CNTL), `40b98701 0` (HLSQ_CS_CNTL); SP_xS_CONFIG: `48a82301 0`, `48ab0401 0`, `48a83b01 0`, `40a86301 0`, `48a89401 0`, `48a9bb01 0`. Проверяет: устаревшие ENABLED+OBJ_START читаются до перезаписи. Риск средний (запись SP вне IB; ср. гипотезу SPTPRAC).
- Приёмка: ≥30 мин нагрузки без SMMU-сбоя и БЕЗ bu13.

## Не проверено
op55 (CP_SET_AMBLE, 0x80_004a9028, 10 слов) и SET_PSEUDO_REG между сменой корня и IB; группы SET_DRAW_STATE 0x29_005a5xxx/6xxx; IB 0x15f E1dc; реальное положение CP (MMIO не читался).
