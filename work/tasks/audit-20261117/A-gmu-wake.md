# A — путь пробуждения GMU: kgsl/mainline A650 против qcdx p1v (qwen §3.2). Офлайн, 2026-11-17

Метки: **[факт]** = видел в файле/байтах (RVA, файл:строка), **[г]** = гипотеза.
Устройство, kd, adb, ssh не трогались; ничего не собиралось/не подписывалось. Писалось только в `work/tasks/audit-20261117/` и scratchpad.

## Вывод (кратко)
Гипотеза «ветка 0x71 не программирует путь пробуждения» **подтверждается лишь частично, а в части RSCC/TCS/PDC опровергается**:
- **[факт]** RSCC-секвенсор ветка 0x71 грузит полностью и побайтно как kgsl для A650 (0x2bc1f8..0x2bc2fc).
- **[факт]** TCS1/TCS3 и PDC-seq у kgsl на A650 **тоже не пишутся** (`pdc_in_aop = true` → `goto done`, adreno_a6xx_gmu.c:187-188). Формулировка D п.11 и qwen §3.2 «kgsl пишет TCS1/TCS3 на каждом старте» для A650 неверна: pdc_in_aop = true только у a650/a650v2 (adreno-gpulist.h:1224, 1253), т.е. TCS пишут все остальные ядра, но не A650.
- **[факт]** Реальные расхождения: (1) FAL10-вето снято нашей правкой v2m (в вендорском оригинале запись была); (2) `ENABLE_PDC` = **1**, а не 0x80000001 (нет бита 31); (3) «TCM retention» GENERAL_7 для ветки 0x71 / модели 0x5002b2 и на старте (0x2bc6d8), и на остановке (0x21fd4, 0x22000) адресуется на GMU+0x3e100, а не +0x1e730; на старте 1 пишется только при бите0 состояния, а на остановке S/R пишется 0 (0x22000) и на рестарте S/R не взводится обратно, тогда как kgsl пишет 1 на каждом COLD_BOOT и не обнуляет; (4) ожидания RSC/HFI короче (номинально, по 1 мкс на итерацию без учёта задержки MMIO: HFI_CTRL_STATUS 0,7 мс, RSC-сон 1 мс, RSC-wake 7,2 мс против 100 мс), а ack HFI — 1 с против 100 мс.
- **[факт]** Период сторожа GMU не программируют ни kgsl, ни qcdx; единственная запись — WDOG_CTRL=0 в cooperative reset (одинаково).
- **[г]** RSCC/PDC у нас такие же, как у kgsl (кроме бита 31), поэтому «GMU молчит» вряд ли объясняется только ими. Дешёвые кандидаты в p1w — FAL10, GENERAL_7, ENABLE_PDC (см. «Кандидаты»).

## Файлы и sha1
| файл | sha1 |
|---|---|
| work/dev/p1v/qcdxkm8250-s4a-p1v.unsigned.sys (ARM64 PE, base 0x140000000) | 3858ca933d6af964390cb3f976257168680e329a |
| data/xe/elish-gpu/work/bin/qcdxkm8250.sys (вендорский оригинал) | acb5d43fdae36840f0950489ef55ef20cdd33b5e |
| data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm/adreno_a6xx_gmu.c (kgsl, Android) | 0b0dd8b132370575b16b2a3d852d0742d2e8fa7c |
| .../msm/adreno-gpulist.h | 0e296ef77f99d91e2a3618a895bb051fc66463f4 |
| .../msm/kgsl_gmu.c | 328cfdfa7a4bf79fdacac6e99b2b1cbeb6792724 |
| .../msm/kgsl_hfi.c | b2764295f2947aa0d0393c13eda09a67081ed4e9 |
| .../msm/kgsl_hfi.h | 20a23b76cbac46f4949e5d1b9439190940880292 |
| .../msm/a6xx_reg.h | e50c99bf348c4f5056051e9d860c957ab86d1460 |
| data/share/drv/linux-ref/v6.6/drivers/gpu/drm/msm/adreno/a6xx_gmu.c (mainline) | 77e682fa7c123a68398b056d1857c6dbc7ed76f6 |
| data/share/live.dts | bb6976775c4b9675b31c2b5cd45d48900693c190 |
| work/dev/pep-gpu0-12comp/SSDT_pep12b.asl | 6b930567e057c64f3ce356933aa788e5f3df4350 |

Метод: capstone (skipdata) дизассемблер всего p1v в текст; линейный трекер баз `[ctx+0x18]` (GMU), `[ctx+0x68]` (RSCC), `[ctx+0x28]` (PDC cfg), `[ctx+0x38]` (PDC seq), `[ctx+0x58]` (GPUCC) с `add #imm,lsl #12` и `str/ldr [..,#off]`; поиск 32-битных литералов всех констант kgsl (movz/movk/ldr-literal/слова файла); побайтный diff с вендорским оригиналом на 0x2bc000..0x2bd200, 0x22000..0x22600, 0x2b6700..0x2b6a00. Скрипты и дампы: `C:/Users/localuser/AppData/Local/Temp/claude/61877f75a4604995/94947bd1-c483-478d-b342-92cfb01c6602/scratchpad/A_gmuwake/` (pe.py, full.py, track.py, consts.py, consts2.py, allacc.py; p1v.dis.txt, allacc.txt). Запуск `python -I` с `sys.path.insert` каталога скриптов.
Усиление строк «НЕТ»: помимо линейного трекера выполнены (1) независимый текстовый проход: `str/ldr [..,#off]` в окне 10 инструкций после `add ..,#0x1e|0x2e,lsl #12` для смещений FAL_INTF 0x3c0, FALNEXT 0x3c4, WDOG 0x4c, GMU2HOST_MASK 0x64c, AO_HOST_MASK 0xc18, CP_RESP 0x404, GENERAL_7 0x730; (2) поиск по всему образу 4-байтных слов и movz/movk-последовательностей со значениями 0x1e3c0, 0x1e3c4, 0x1e04c, 0x1e64c, 0x2ec18, 0x1e404 и номерами регистров 0x1F8F0, 0x1F8F1, 0x1F813, 0x1F993, 0x23B06, 0x1F901 (consts2.py; контроль: те же формы находят литералы 0x1e730 @0x22358 и 0x3e100 @0x22360). Результат: FAL_INTF, FALNEXT, CP_RESP не найдены ни в одной форме; WDOG только @0x2b6854; GMU2HOST_MASK @0x222e8/0x2bc738; AO_HOST_MASK @0x1bab8(чтение)/0x1bad0/0x222f4; GENERAL_7 только @0x2bc6e4. Остаётся неохваченным: база GMU, скопированная в другой регистр с индексом из нестандартного вычисления.

## Перевод адресов
GMU-смещение qcdx = `kgsl_reg*4 - 0x60000` (база Windows `GFX_REG_CONT` 0x3D60000, SSDT_pep12b.asl:35; kgsl-база DT 0x3d6a000). **[факт]** сверено на 6 регистрах: SYSRESET 0x1F800 = +0x1e000; FW_INIT_RESULT 0x1F81C = +0x1e070; CM3_CFG 0x1F82D = +0x1e0b4; WDOG_CTRL 0x1F813 = +0x1e04c; FAL_INTF 0x1F8F0 = **+0x1e3c0**; RSCC_CONTROL_REQ 0x23B07 = +0x2ec1c.
Ресурсы ctx (сопоставление имён 0x2ac460..0x2ac5d4, **[факт]**): +0x18 = `GFX_REG_CONT` (GMU), +0x28 = ACPI-имя `GPU_PDC_SEQ_MEM` 0x0B290000, +0x38 = `GPU_PDC_REGS` 0x0B490000, +0x48 = `GPU_RPMH_CPRF`, +0x58 = `GPU_CC`, +0x68 = `GPU_RSCC` 0x03DE0000. Имена PDC в ACPI перепутаны относительно DT: live.dts:38861 `kgsl_gmu_pdc_cfg` = 0xb290000, `kgsl_gmu_pdc_seq` = 0xb490000; код qcdx пишет seq-ucode в ctx+0x38 (0xb490000), TCS и ENABLE_PDC в ctx+0x28 (0xb290000), т.е. по факту верно.
Выбор ветки: `[ctx+0x1198]==0x71` (константа вшита правкой v2 @0x2aee94 `movk x8,#0x71`).

## Что делает kgsl A650 на старте
`a6xx_gmu_fw_start` adreno_a6xx_gmu.c:1045-1162; `gmu_start` (kgsl_gmu.c:1594-1683) на INIT/SUSPEND/SLUMBER/RESET всегда зовёт FW_START с GMU_COLD_BOOT.
1. L1055-1057: `if (veto_fal10)` запись FAL_INTF (0x1F8F0, qcdx +0x1e3c0) = 1. veto_fal10 = true у a650 (adreno-gpulist.h:1223) и a650v2 (:1252); также у a620 (:1057).
2. L1062: GENERAL_7 (0x1F9CC, qcdx +0x1e730) = 1 («turn on TCM retention») на COLD_BOOT, т.е. на каждом старте.
3. L1064-1068: `if (!test_and_set_bit(GMU_BOOT_INIT_DONE)) _load_gmu_rpmh_ucode()` — RSC и PDC один раз за жизнь драйвера; иначе `a6xx_rpmh_power_on_gpu()` (RSC wake, только если стоит GMU_RSCC_SLEEP_SEQ_DONE, L439).
4. `a6xx_load_rsc_ucode` L70-112 (A650: `rscc = rscc_virt`, DT "rscc" 0x3de0000, live.dts:38258): RSCC STATUS0_DRV0 (+0x10) = BIT(24); PDC_SLAVE_ID (+0x2c) = 1; HIDDEN_TCS CMD0 DATA (+0x38) / ADDR (+0x34) = 0, +8 байт: 0 / 0, +16 байт: DATA = 0x80000000 / ADDR = 0; OVERRIDE_START_ADDR (+0x400) = 0; PDC_SEQ_START_ADDR (+0x20) = 0x4520; MATCH_VALUE_LO (+0x24) = 0x4510; HI (+0x28) = 0x4514; SEQ_MEM_0..4 (+0x600..0x610) = 0xEAAAE5A0, 0xE1A1EBAB, 0xA2E0A581, 0xECAC82E2, 0x0020EDAD.
5. `a6xx_load_pdc_ucode` L114-282: **`if (pdc_in_aop) goto done` (L187-188)**; pdc_in_aop = true у a650/a650v2 (gpulist:1224/1253), поэтому пропускаются PDC seq-ucode (L208-212), TCS1 (L217-240), TCS3 (L242-271). Пишутся только `PDC_GPU_SEQ_START_ADDR` (0x1148, cfg+0x4520) = 0 (L275) и `PDC_GPU_ENABLE_PDC` (0x1140, cfg+0x4500) = 0x80000001 (L276). Mainline v6.6 то же: a6xx_gmu.c:518-524 (pdc_in_aop для a650), :569, :614-615; mainline дополнительно пишет FALNEXT_INTF (:754) и зовёт rpmh_init один раз из init (:1715).
6. L1093-1101: FW_INIT_RESULT = 0, BOOT_CONFIG, HFI_QTBL_ADDR/INFO (=1), AHB_FENCE_RANGE_0 = 0x80A008A0. **L1103-1108: CM3_CFG (+0x1e0b4) = 0x4052** (комментарий: сброс NMI-бита). L1123 HFI_SFR_ADDR = chipid; L1128-1129 PWR_COL_CP_MSG; L1132 power_config (L311-357).
7. `a6xx_gmu_start` L363-408: GBIF_HALT = 0 (L381), PWR_COL_CP_RESP = log_wptr_retention (L384), SYSRESET = 0 (L388), опрос FW_INIT_RESULT 100 мс (GMU_START_TIMEOUT, L292) под маской 0x1FF. L1155 `hfi_start`: HFI_CTRL_INIT = 1, опрос HFI_CTRL_STATUS bit0 100 мс (L414-430).
8. Сторож: A6XX_GMU_CX_GMU_WDOG_CTRL пишется только в cooperative reset: L1683 `= 0`, затем HOST2GMU_INTR_SET = BIT(17) (L1684). Периода/включения в старте нет (grep WDOG по msm/*.c,*.h: a5xx-имена, ISR kgsl_gmu.c:922-928 и L1683).
9. Таймауты: GMU_IDLE/START/GPU_START_TIMEOUT = 100 мс (L291-293); ack HFI: `hfi_send_cmd` опрашивает GMU2HOST_INTR_INFO до HFI_RSP_TIMEOUT = 100 мс (kgsl_hfi.h:49, kgsl_hfi.c:315-316).
10. irq_enable (L664-675, adreno.c:3301-3319): GMU2HOST_INTR_CLR / AO_HOST_INTERRUPT_CLR = ~0, затем размаскирование GMU2HOST_INTR_MASK и AO_HOST_INTERRUPT_MASK.

## Таблица: запись | kgsl A650 | qcdx p1v | путь
Пути qcdx. **[факт]** `[ctx+0x15c8]`: 0x2b4c28 пишет 1 на первом старте; 0x2bd14c пишет 0x20 при штатной остановке; 0x2b69bc пишет 8 при сбросе (TDR); бит0 переходит в бит2 на 0x2b4e5c только если `[GFX+0x3e008]` не 0 (0x2b4e48). Другие писатели `[15c8]` [факт]: 0x2b7498 пишет 0x10 и 0x2b74ac пишет 0x20 в DdiSetPowerState-подобной ф-ции (аргумент 1 или 2, при модели `[0x1138]` равной литералу 0x500276 @0x2b74d8; затем `bl 0x21e28`); 0x2b766c пишет w23 = 3 (`mov w23,#3` @0x2b7538, путь возобновления питания; бит0 и бит1, т.е. снова грузятся RSCC/PDC и ветка 0x3e100). Этот четвёртый путь (**P**, состояние 3) подробно не разбирался. Обозначения: **I** = первый холодный старт (бит0), **S** = рестарт после чистой остановки F1 в F0 (0x20), **R** = рестарт после сброса (8); **P** = состояние 3, как I по условиям `[15c8]&1`. Функция старта 0x2bc680 зовётся из 0x2b4e0c на всех трёх путях.

| # | Запись (qcdx-смещение) | kgsl A650 (файл:строка) | qcdx p1v | путь qcdx / kgsl |
|---|---|---|---|---|
| 1 | RSCC STATUS0_DRV0 +0x10 = 0x1000000 | L81 | **есть**, 0x2bc22c (ф-я 0x2bc1f8, зовётся 0x2bc6ec) | I (повтор, если бит0 не снят) / kgsl раз за жизнь |
| 2 | RSCC SLAVE_ID +0x2c = 1 | L84 | **есть** 0x2bc234 | то же |
| 3 | RSCC HIDDEN_TCS +0x34/0x38/0x3c/0x40/0x44 = 0, +0x48 = 0x80000000 | L85-92 | **есть** 0x2bc23c..0x2bc264 | то же |
| 4 | RSCC OVERRIDE_START +0x400 = 0 | L93 | **есть** 0x2bc270 | то же |
| 5 | RSCC SEQ_START +0x20 = 0x4520; MATCH_LO +0x24 = 0x4510; HI +0x28 = 0x4514 | L94-96 | **есть** 0x2bc278 / 0x2bc280 / 0x2bc288 | то же |
| 6 | RSCC SEQ_MEM +0x600..0x610 (A650: EAAAE5A0 E1A1EBAB A2E0A581 ECAC82E2 0020EDAD) | L99-104 | **есть**; выбор cmp w8,#0x71 @0x2bc294; слова 0x2bc4d0..0x2bc4e0 (набор 8150 в 0x2bc4e4..0x2bc4f4 на 0x71 не используется) | то же |
| 7 | PDC seq-ucode (5 слов) | не для A650 (L187-188) | на 0x71 не пишется (b.eq 0x2bc4b0 @0x2bc308); для не-0x71 0x2bc310..0x2bc360 | нет у обоих |
| 8 | PDC TCS1 (cfg+0x55cc..), TCS3 (cfg+0x575c..) | не для A650 (L187-188) | на 0x71 не пишутся; для не-0x71 TCS1 0x2bc36c..0x2bc3f4, TCS3 0x2bc410..0x2bc4a8 (адреса 0x30000/0x30010/0x30080/0x30090 зашиты, не из cmd-db) | нет у обоих |
| 9 | PDC SEQ_START_ADDR cfg+0x4520 = 0 | L275 | **есть** `str wzr,[x8,x15]` 0x2bc4b8 (x15 = 0x4520 @0x2bc224; x8 = [ctx+0x28]) | I / раз за жизнь |
| 10 | PDC ENABLE_PDC cfg+0x4500 = **0x80000001** | L276 | пишется **1** (`str w12,[x9,x10]` 0x2bc4c4; x10 = 0x4500 @0x2bc4b4; w12 = 1 @0x2bc200), **без бита 31**; хвост 0x2bc4b0 общий для всех семейств (вендор пишет 1 и там, где драйвер работал; отмечено в docs/GPU-77C-ANALYSIS-2026-11-04.md:34, низкий приоритет) | I / раз за жизнь |
| 11 | FAL_INTF +0x1e3c0 = 1 (FAL10-вето) | L1055-1057; gpulist:1223/1252 | **НЕТ.** В вендорском оригинале была: `str w23,[x9,#0x3c0]` @0x2bc6b8 (diff с acb5d43f); v2m заменил на `str w23,[x9]` (SYSRESET=1). Других записей в +0x1e3c0 в p1v нет | оригинал: каждый вызов 0x2bc680 при 0x71 (I,S,R); kgsl: каждый старт |
| 12 | GENERAL_7 (TCM retention) +0x1e730 = 1 | L1062, каждый COLD_BOOT; нигде не обнуляется | **в ветке 0x71 / модели 0x5002b2 регистр другой: GMU+0x3e100.** Старт: `[15c8]&1` @0x2bc6bc, при family 0x71 `str w23,[x8,#0x100]` на базе +0x3e000 @0x2bc6d8 (+0x1e730 только для не-0x71 @0x2bc6e4). Остановка 0x21e28 (selector `[ctx+0x1138]==0x5002b2`: литералы 0x1e730 @0x22358, 0x3e100 @0x22360, csel @0x21fd0): состояние бит4 (0x10) пишет 1 @0x21fd4, состояния 8/0x20 (S, R) пишут **0** @0x22000 | I: 1 (только при бите0); S, R: на остановке 0, на рестарте не взводится / kgsl: 1 на каждом старте (I,S,R) |
| 13 | CM3_CFG +0x1e0b4 = 0x4052 | L1103-1108 | **есть только в p1v**: пещера 0x3557a0..0x3557ac (mov w8,#0x4052; str w8,[x9,#0xb4]; str wzr,[x9]; b 0x2bca1c), врезка b 0x3557a0 @0x2bca18; до p1v записей не было, кроме RMW с ИЛИ 0x200 (NMI) @0x2b68cc/0x2b68e4 в 0x2b6808 | I, S, R (каждый проход 0x2bc680, перед отпусканием SYSRESET) |
| 14 | WDOG_CTRL +0x1e04c = 0 | L1683 (только cooperative reset) | **есть** тот же `str wzr,[x9,#0x4c]` @0x2b6854, затем HOST2GMU_INTR_SET = 0x20000 @0x2b6864 | R (coop reset). Периода/включения сторожа нет ни у кого |
| 15 | HFI_QTBL_INFO +0x1e610 = 1 / ADDR +0x1e614 | L1096-1098 | **есть** 0x2be788 / 0x2be7a4 (ф-я 0x2be180, зовётся 0x2bc7e4) | I, S, R |
| 16 | RSC wake: REQ +0x2ec1c = 2, ACK +0x2ec20 bit1, SEQ_BUSY (RSCC+0x404) = 0, REQ = 0 | L448-469 (`a6xx_rpmh_power_on_gpu`, только если SLEEP_SEQ_DONE) | **есть**: ф-я 0x22378 (REQ=2 @0x223b8; ACK @0x223c4; SEQ_BUSY @0x2241c; REQ=0 @0x22470); зовётся на каждом 0x2bc680 (0x2bc6fc), выполняется если `[ctx+0x15cc]` не 0 (флаг ставит остановка @0x22310). Опрос 0x1c20 итераций KeStallExecutionProcessor(1) ≈ 7,2 мс (kgsl 100 мс). В оригинале 0x2bc214 `str w12,[x0,#0x15cc]` взводил флаг при заполненной PDC; v2i = nop (на I флаг не взводится) | S, R / kgsl: S, R при SLEEP_SEQ_DONE |
| 17 | RSC sleep: SYSRESET=1, REQ=1, опрос STATUS0 bit16, REQ=0, AO_SPARE_CNTL=0 | L492-520 (`a6xx_rpmh_power_off_gpu`, на штатной остановке) | 0x22200 / 0x2220c / опрос @0x22214 (0x3e8 итераций ≈ 1 мс; kgsl 100 мс) / 0x22264 / 0x22270; **зовётся и на пути сброса**: 0x2b69bc (state=8), `bl 0x21e28` @0x2b69c0 | S; **R: различие**, kgsl [факт по исходнику]: a6xx_reset (adreno_a6xx.c:1135-1147) только `kgsl_pwrctrl_change_state(RESET)` (kgsl_pwrctrl.c:3030-3031 это простая смена состояния, без gmu_stop) и `adreno_start`; в gmu_start RESET (kgsl_gmu.c:1658-1672) идёт `gmu_suspend` (kgsl_gmu.c:1518-1555: irq_disable, hfi_stop, a6xx_gmu_suspend, выключение clk и CX GDSC), RSC-сна нет; у qcdx наоборот нет выключения CX, но есть RSC-сон |
| 18 | Ожидание ack HFI | опрос GMU2HOST_INTR_INFO **100 мс** (kgsl_hfi.h:49; kgsl_hfi.c:315-316) | **KeWaitForSingleObject(event), таймаут -10 000 000 x 100 нс = 1 с**: литерал `ff676980..ff` @0x2bed08, вызов @0x2bec20; doorbell HOST2GMU_INTR_SET = 1 @0x2bebc8; по 0x102 ++[H+0x196c], код 0x497 @0x2bec30..0x2bec58 | все |
| 19 | Опрос HFI_CTRL_STATUS bit0 | 100 мс (L420-424) | 0x2bc итераций ≈ 0,7 мс (@0x2bcc20..0x2bcc44, код 0x7fc) | I, S, R |
| 20 | Опрос FW_INIT_RESULT | 100 мс, маска 0x1FF | 100000 x 1 мкс (литерал @0x2bd118) ≈ 100 мс; сравнение без маски 0x1ff (@0x2bca60) | все |
| 21 | Размаскирование прерываний GMU (GMU2HOST_INTR_MASK +0x1e64c, AO_HOST_INTERRUPT_MASK +0x2ec18) | adreno.c:3301-3319, до FW_START | **записей-размаскирования нет** (прямые формы): только маскирование -1 @0x2bc738, 0x222e8, 0x222f4 и ИЛИ 1 в ISR @0x1bad0 | [г]: ack HFI идёт не через IRQ (в `_CRS` нет SPI 0x130/0x131: SSDT_pep12b.asl:27-47, live.dts:38862) |
| 22 | PWR_COL_CP_RESP +0x1e404 = log_wptr_retention | L384 | **НЕТ** (+0x1e404 не встречается; PWR_COL_CP_MSG +0x1e400 пишется @0x2bc644) | нет |
| 23 | GBIF_HALT = 0 в старте | L381 | в пути старта не найдено (0xf114 пишется только значением 2 @0x2baf14 в 0x2bae88 на остановке/сбросе) | нет |
| 24 | AHB_FENCE_RANGE_0, HYST, SYS_BUS/ICACHE/DCACHE_CONFIG | L1100, L338-345, L319-321 | совпадают: 0x80a008a0 @0x2bc900; 0xa1680 @0x2bc86c/0x2bc878; =1 @0x2bc818/0x2bc824/0x2bc834 | I, S, R |

TCS-статусы `a6xx_complete_rpmh_votes` (kgsl L739-753, на suspend) в GPU-пути p1v не найдены [факт, слабый скан прямых форм].

## Особо: ожидание ack HFI и сторож
- **Ack HFI [факт]**: у qcdx 1 с события (0x2bed08 / 0x2bec20), у kgsl 100 мс опроса. [г] Это только момент, когда драйвер объявляет таймаут; на поведение GMU не влияет. WDOG_BITE приходит через ~0,5 с (E-gmu-hfi, CODEX-E1DG), то есть раньше таймаута qcdx; ISR (0x1ba..) читает AO_HOST_INTERRUPT_STATUS (+0x2ec14), очищает, на bit0 логирует 0xbd3 и маскирует сторож (ИЛИ 1 @0x1bad0), как kgsl_gmu.c:922-928.
- **Сторож [факт]**: период/включение сторожа не программируется ни в kgsl (grep WDOG), ни в qcdx p1v (единственное обращение к +0x1e04c: значение 0 @0x2b6854). [г] Период, по-видимому, задаёт прошивка GMU (программирования хостом нет; grep -i wdog|watchdog по kgsl_gmu.c, kgsl_hfi.c, adreno_a6xx*.c, a6xx_reg.h даёт только L1683, ISR 922-938 и макросы). Файл audit-20261116/CODEX-WATCHDOG.md посвящён хостовой задаче elish-gpu-wd, к сторожу GMU отношения не имеет. Пункт qwen §3.2.2 «период watchdog у qcdx от A690 или не программируется вовсе»: «не программируется» верно, но kgsl тоже не программирует; различия нет.
- [г] 1 с против 100 мс влияет лишь на то, как долго драйвер ждёт после 0x497; GMU к этому моменту уже укушен сторожем.

## Проверка гипотезы qwen §3.2 по пунктам
| утверждение | вердикт |
|---|---|
| ветка 0x71 не программирует RSCC | **опровергнуто [факт]**: 0x2bc1f8..0x2bc2fc, все записи совпадают с kgsl A650 (строки 1-6) |
| не программирует TCS1/TCS3, PDC seq | **верно, но это норма A650 [факт]**: kgsl пропускает их тем же способом (pdc_in_aop), PDC программирует AOP |
| не пишет SEQ_START | **опровергнуто [факт]** (0x2bc4b8) |
| не пишет ENABLE_PDC = 0x80000001 | **частично [факт]**: пишет, но значение 1 (без бита 31). Значимость бита 31 [г], документации нет |
| не пишет FAL10-вето | **подтверждено [факт]** (v2m снял; в оригинале была) |
| CM3_CFG | в p1v есть на каждом старте [факт]; в p1s и раньше не было |
| период сторожа | **различия нет [факт]** |
| таймаут ack 1 с против 100 мс | **подтверждено [факт]**; смысл [г] |
| GENERAL_7 (нет в списке qwen) | **новое [факт]**: для 0x71 и старт, и остановка адресуют +0x3e100 вместо +0x1e730; на S/R остановка пишет 0 и старт не взводит (kgsl: 1 на каждом старте). Эффект [г] |
| RSC-сон на пути сброса (нет в списке qwen) | **новое [факт]**: qcdx на R делает RSC sleep с последующим wake, kgsl нет |

**Итог.** «Ветка 0x71 не программирует путь пробуждения» в сформулированном виде **не подтверждается**: RSCC/PDC эквивалентны kgsl (TCS не нужны). Подтверждаются узкие расхождения: FAL10 (снято нами), ENABLE_PDC без бита 31, GENERAL_7 по другому адресу (+0x3e100), обнуляемый на S/R и не взводимый на рестартах, короткие таймауты RSC/HFI-старта, RSC-сон на пути сброса.
[г] Молчание GMU именно на голосах GX_BW_PERF вряд ли объясняется регистрами хоста, совпадающими с kgsl: голос заставляет прошивку голосовать в RPMh через TCS RSC и AOP, и ответ зависит от AOP/cmd-db/таблиц, а не от PDC-регистров хоста. Чтобы проверить, нужен снимок состояния RSC/PDC на первом 497 (в KICK-контексте).

## Кандидаты для p1w (офлайн-проект, НЕ собирались; нужна сверка arm64-reviewer; одна переменная на загрузку)
1. **FAL10**: не заменять SYSRESET, а добавить запись в пещеру p1v (свободно 0x3557b0..0x3557ff): перед `str wzr,[x9]` добавить `mov w8,#1; str w8,[x9,#0x3c0]` (x9 = GMU+0x1e000; w8 свободен, w10 живой до 0x2bca40). [г] порядок «непосредственно перед отпусканием CM3» допустим (kgsl пишет раньше, но вето читается прошивкой в работе).
2. **GENERAL_7** (retention): kgsl держит +0x1e730 = 1 на каждом старте и не обнуляет; у qcdx на 0x71 адрес +0x3e100 и на S/R обнуление. Чтобы повторить kgsl нужны три слова: `b.ne #0x2bc6e0` @0x2bc6d0 в `b #0x2bc6e0` (14000004) (старт пишет +0x1e730), литерал @0x22360 с 0x3e100 в 0x1e730 (остановка/селектор), и `str wzr,[x9,x8]` @0x22000 в `str w24,[x9,x8]` (не обнулять); либо одна пещера. Первоначальное замечание о +0x3e100: docs/GPU-77C-ANALYSIS-2026-11-04.md:30. Оговорка [г]: смысл регистра +0x3e100 (физ. 0x3D9E100, вне GPUCC 0x3D90000+0x9000) неизвестен; эффект нужно проверять прогоном.
3. **ENABLE_PDC**: `str w12,[x9,x10]` @0x2bc4c4 переделать на запись 0x80000001 (нужна пещера: w12 используется как константа 1 для SLAVE_ID и т.д.).
RSCC/PDC/TCS перепрограммировать не нужно.

## Что не удалось проверить
- Смысл бита 31 ENABLE_PDC и регистра +0x3e100 (документации нет, [г]).
- Индексные формы и копии базы GMU не сканировались. Запись по номерам регистров из `[ctx+0x1a94/0x1a98]` (@0x2bc7a4..0x2bc7cc) на 0x71 не исполняется: эти поля ненулевые только при `[ctx+0x1198]==0x67` (0x2b60ec..0x2b6114) [факт].
- Живые значения: `[ctx+0x15c8]`, `[ctx+0x15cc]`, регистры RSCC/PDC/GMU на первом 497 (MMIO из kd только в KICK-контексте).
- HFI RX-поток (как ack-событие сигналится без IRQ) не разбирался; см. E-gmu-hfi.
- Разобран только p1v unsigned; подписанный p1v считаем равным по коду (work/dev/p1v/PATCH.md).
