# Гипотеза 1 (питание/такт GX/SPTP/GMU) — офлайн-разбор kgsl, 2026-11-11

Только чтение источников; к устройству и kd не обращались.
K/ = data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm/ ; gmu.c = K/adreno_a6xx_gmu.c ; reg.h = K/a6xx_reg.h.
Метки: ФАКТ (источник) / ГИПОТЕЗА.

## 0. Короткий вывод
1. ФАКТ: qcdx использует полный путь GMU (GMU boot w23=1, HFI BW/DCVS, OOB(0,3) пройдены — docs/GPU-BRINGUP-V2.md:32,68; CHECKPOINT.md:218). rgmu/no-gmu не используется.
2. ФАКТ: у A650 в kgsl НЕТ SPTPRAC GDSC: adreno_has_sptprac_gdsc() true только для a630/a615 (K/adreno.h:1775-1781) -> a6xx_gmu_sptprac_enable() для A650 сразу return 0 (gmu.c:772-774), a6xx_sptprac_is_on() всегда true (K/adreno_a6xx.c:939-940). Часть гипотезы про SPTP для A650 неприменима: kgsl его не включает.
3. ФАКТ: GX поднимает GMU по OOB oob_gpu=0 (K/adreno.c:2070; K/kgsl_gmu_core.h:63-68); qcdx делал OOB(0,3) успешно (BRINGUP-V2:32).
4. ГИПОТЕЗА (довод против гипотезы 1): CP (домен GX) уже прочитал кольцо до idx31, ROQ=0x28001f, CP_REG_TO_MEM записал 3 значения в память (RESULT.md, загр.4), GX-регистры RBBM/CP читаются без SEA -> GX запитан и тактируется. Проверка дешёвая (раздел 4).
5. ФАКТ: в kgsl CP_SET_SECURE_MODE 0 шлётся ПОСЛЕ a6xx_zap_load и ждёт idle через adreno_ringbuffer_submit_spin (K/adreno.c:1927-1946, 1966-1967; K/adreno_a6xx.c:896-910); пакет - 2 dword, отдельного CP_WAIT_FOR_IDLE в нём нет (K/adreno_ringbuffer.c:448-458). У нас WAIT_FOR_IDLE (idx31) идёт сразу после SET_SECURE_MODE 0 и висит. ГИПОТЕЗА: после выхода из secure CP остаётся busy; при GMU kgsl считает idle по биту23 GPUBUSYIGNAHB в GMU AO_GPU_CX_BUSY_STATUS (K/adreno_a6xx.c:1021-1031), у нас RBBM_STATUS=0x00800005 (бит23+бит2+бит0); соответствие RBBM_STATUS[23] и CX_BUSY[23] не проверено.

## 1. Таблица регистров (kgsl)
Адресация (ФАКТ): K/kgsl_gmu.c:1345 gmu2gpu_offset=(gmu_phys-gpu_phys)>>2; DT data/share/drv/linux-ref/sm8250.dtsi: gpu@3d00000 reg 0x3d00000/0x40000 (:2934-2938); gmu@3d6a000 reg 0x3d6a000/0x30000, rscc 0x3de0000, gmu_pdc 0xb290000, gmu_pdc_seq 0xb490000 (:3006-3013); gpucc@3d90000 0x3d90000/0x9000 (:3046-3048; попадает в окно GMU).
PA = 0x3d00000 + dw-offset*4 (a6xx_reg.h даёт dw-offset от 0x3d00000 для GPU, GMU, GPUCC, RSCC). Базы qcdx - раздел 3.

| Регистр | dw-offset | PA | База qcdx+смещение | Ожидание "включено" | Где kgsl (файл:строка) |
|---|---|---|---|---|---|
| GMU_SPTPRAC_PWR_CLK_STATUS | 0x1F8D0 (reg.h:1030) | 0x3d7e340 | [ctx+0x18]+0x1e340 | GX on: бит6=0 и бит7=0 (is_on, gmu.c:820-835). SPTP (только a630/a615): бит2=0, бит4=0; poweron бит3=1 | gmu.c:779-782, 811-814, 833, 863, 939, 951 |
| GMU_GX_SPTPRAC_POWER_CONTROL | 0x1A881 (reg.h:989) | 0x3d6a204 | [ctx+0x18]+0xa204 | запись 0x778000 on / 0x778001 off; GX-блок GMU, kgsl читает только при gx_is_on (gmu.c:1663-1673) - не читать | gmu.c:755-756, 775 (A650 не вызывается) |
| GPU_CC_GX_GDSCR | 0x24403 (reg.h:1113) | 0x3d9100c | [ctx+0x58]+0x100c | bit31 PWR_ON=1, bit0 SW_COLLAPSE=0; до старта 0x00222001 (off), CHECKPOINT.md:327,394 | gmu.c:804 (RETAIN_FF bit11) |
| GPU_CC_GX_DOMAIN_MISC | 0x24542 (reg.h:1114) | 0x3d91508 | [ctx+0x58]+0x1508 | бит0 (clamp)=0; до старта 0x003c0001 (clamp=1) | в kgsl не читается; gate BRINGUP-V2.md:260 |
| GPU_CC_CX_GDSCR | 0x2441B (reg.h:1115) | 0x3d9106c | [ctx+0x58]+0x106c | бит31=1; у нас 0xF8222000 | gmu.c:841-846 |
| GPU_CC GMU CBCR (нет в reg.h) | - | 0x3d91098 | [ctx+0x58]+0x1098 | бит0=1, бит31=0; до старта 0x80004220 (off) | BRINGUP-V2.md:258; CHECKPOINT.md:327 |
| GMU_RPMH_POWER_STATE | 0x1F8EC (reg.h:1034) | 0x3d7e3b0 | [ctx+0x18]+0x1e3b0 | 0 = GPU_HW_ACTIVE (K/kgsl_gmu_core.h:80); 2 SPTP_PC, 3 IFPC | gmu.c:937, 950, 1327, 1716-1723 |
| GMU_CM3_FW_INIT_RESULT | 0x1F81C (reg.h:1008) | 0x3d7e070 | [ctx+0x18]+0x1e070 | (v&0x1FF)==0x100 после boot | gmu.c:363-373, 391-393, 1093, 1690-1703 |
| GMU_CM3_SYSRESET | 0x1F800 (reg.h:1003) | 0x3d7e000 | [ctx+0x18]+0x1e000 | 0 | gmu.c:388 |
| GMU_PWR_COL_KEEPALIVE | 0x1F8C3 (reg.h:1044) | 0x3d7e30c | [ctx+0x18]+0x1e30c | нужен для достоверности gx_is_on (gmu.c:824-827) | комментарии к is_on |
| GMU2HOST_INTR_INFO / HOST2GMU_INTR_SET | 0x1F992 / 0x1F994 (reg.h:1054,1056) | 0x3d7e648 / 0x3d7e650 | +0x1e648 / +0x1e650 | OOB gpu(0): set BIT30, ждать BIT31 | gmu.c:598-640 |
| GMU_AO_GPU_CX_BUSY_STATUS/2 | 0x23B0C/0D (reg.h:1090-1091) | 0x3d8ec30/34 | [ctx+0x18]+0x2ec30/34 | бит23=0 - idle; до GMU-старта читалось 0x30000000/0x12 (SETUP-LOG.md:283) | K/adreno_a6xx.c:1021-1031; K/adreno.c:3085-3095 |
| GMU_AO_AHB_FENCE_CTRL | 0x23B10 (reg.h:1093) | 0x3d8ec40 | +0x2ec40 | 0 | gmu.c:1240, 1338, 1665-1668 |
| GMU_RBBM_INT_UNMASKED_STATUS | 0x23B15 (reg.h:1096) | 0x3d8ec54 | +0x2ec54 | 0 | gmu.c:960 |
| GMU_RSCC_CONTROL_REQ/ACK | 0x23B07/08 (reg.h:1105-1106) | 0x3d8ec1c/20 | +0x2ec1c/20 | ACK бит1 после REQ=2 | SETUP-LOG.md:262,283 |
| RBBM_INT_0_STATUS | 0x201 (reg.h:122) | 0x3d00804 | [ctx]+0x804 | 0 | K/adreno.c:3073-3076 |
| RBBM_STATUS / STATUS3 | 0x210 / 0x213 (reg.h:123-124) | 0x3d00840 / 84c | [ctx]+0x840 / 0x84c | busy_mask 0xfffffffe=0 (без GMU); у нас 0x00800005 | K/adreno.c:2896-2920; K/adreno-gpulist.h:1210 |
| CP_CP2GMU_STATUS | 0x812 (reg.h:53) | 0x3d02048 | [ctx]+0x2048 | читалось =4 (CHECKPOINT.md:418) | - |
| RBBM_SECVID_TRUST_CNTL | 0xF400 (reg.h:430) | 0x3d3d000 | [ctx]+0x3d000 | kgsl пишет 0 ТОЛЬКО если ZAP не загружен; при ZAP - CP_SET_SECURE_MODE 0 | K/adreno.c:1966-1970 |
| RBBM_SECVID_TSB_CNTL / ADDR_MODE | 0xF803 / 0xF810 (reg.h:434-435) | 0x3d3e00c / 0x3d3e040 | [ctx]+0x3e00c / 0x3e040 | _set_secvid: TSB_CNTL=0, TRUSTED_BASE/SIZE; у нас ADDR_MODE=1, BASE=0x88_0, SIZE=0xc0000000 (RESULT.md, загр.5) | K/adreno.c:1906-1926, 2082 |
| GBIF_HALT | 0x3c45 (reg.h:885) | 0x3d0f114 | [ctx]+0xf114 | 0 | gmu.c:380-381 |

Конкретные значения GX GDSCR ПОСЛЕ старта в проекте не снимались (ожидание bit31=1/bit0=0, MISC bit0=0 - ГИПОТЕЗА).

## 2. Питание в последовательности старта: kgsl vs наш путь
kgsl (ФАКТ):
1. a6xx_gmu_fw_start (gmu.c:1045-1160): FAL10 veto (A650 veto_fal10=true, K/adreno-gpulist.h:1220), TCM retention (GENERAL_7=1), rpmh ucode/power_on_gpu, загрузка fw в TCM, FW_INIT_RESULT=0, BOOT_CONFIG, HFI_QTBL, AHB_FENCE_RANGE_0, CM3_CFG=0x4052, chipid в HFI_SFR_ADDR, log addr, power_config, a6xx_gmu_start (GBIF_HALT=0, SYSRESET=0, ждать FW_INIT_RESULT&0x1FF==0x100; gmu.c:363-408), sptprac_enable (A650: no-op), hfi_start.
2. adreno.c:2040-2070: soft_reset, снять GBIF halt, clear fault, kgsl_mmu_start, затем oob_set(oob_gpu)=запрос GX on (gmu.c:598-640), hfi_start_msg, _set_secvid (adreno.c:2082).
3. a6xx_start (K/adreno_a6xx.c:~880-910): RB_BASE, APRIV, SQE_INSTR_BASE, SQE_CNTL=1, a6xx_send_cp_init (submit_spin, :761), a6xx_zap_load (a650_zap), adreno_set_unsecured_mode -> CP_SET_SECURE_MODE 0 + submit_spin (adreno.c:1927-1969), post_start.
4. После OOB kgsl питание GX/SPTP на этапе 3 не трогает.

Наш путь:
- ФАКТ: GMU boot OK, HFI, OOB(0,3) (BRINGUP-V2:32); ZAP LOAD/AUTH 0/0, RES=1 (RESULT.md, загр.6); CP исполняет кольцо до idx31.
- ФАКТ: до старта qcdx GX GDSCR=0x00222001 (off), MISC=0x003c0001, GMU CBCR off (CHECKPOINT.md:327,394). Статус GX ПОСЛЕ OOB и на таймауте ни разу не читался (в просмотренных логах не нашёл).
- ГИПОТЕЗА: порядок отличается: у нас SET_SECURE_MODE 0 и WAIT_FOR_IDLE в одном кольце после ME_INIT/REG_TO_MEM; kgsl - отдельный submit после ZAP с idle-ожиданием по GMU busy-биту. Относительный порядок "ZAP загружен vs кольцо отправлено" в RESULT.md не зафиксирован - не проверено.
- ГИПОТЕЗА: таблицы под A690 (форс семейства 0x71): hwcg/protect/параметры (RESULT.md "Что дальше" п.3) не сверены по байтам.

## 3. Безопасное чтение: что отображено в VA драйвером
ФАКТ (SETUP-LOG.md:275 "ctx: +0x18 REGCONT 3D60000, +0x28 PDC 0xB290000, +0x38 0xB490000, +0x58 GPUCC 3D90000, +0x68 RSCC 3DE0000"; h4-dump-3.txt [MMIO]: x20=[ctx], RBBM по x20+0x840):
- [ctx+0x00] - окно GPU 0x3d00000. Читается: 0x840/84c/804, CP 0x2018.., 0x20c0, 0x24e4, 0x2520, 0x230c, TSB 0x3e0xx (h4-dump-3.txt; RESULT.md). "Чтение MMIO через VA драйвера БЕЗОПАСНО" (CHECKPOINT.md:412).
- [ctx+0x18] - окно PA 0x3d60000. Драйвер сам ходит: +0x1e000/0x1e070/0x1e600/0x1e650 (BRINGUP-V2:345; GPU-RUN-Z2:51), +0x2ec1c/20/30/34 (SETUP-LOG:283, без SEA). +0x1e3xx и +0x2ec40/54 в том же окне (ГИПОТЕЗА: размер окна >=0x2ed00; точный размер не найден).
- [ctx+0x58] - окно GPUCC 0x3d90000: CX GDSCR +0x106c, AHB +0x1078 читались через маппинг драйвера (SETUP-LOG:283). GX GDSCR +0x100c и MISC +0x1508 - то же окно; elishgpu читал PA 0x3d9100c/0x3d91508 через свой MmMapIoSpaceEx (CHECKPOINT.md:327) безопасно (ФАКТ). Домен CX - не зависит от питания GX.
- ГИПОТЕЗА: значения +0x18/+0x58 в p1c не снимались (дамп [CTX] показывает только [ctx+0]); смещения взяты из RE ранних билдов. Поэтому в ловушке печатаем ctx+0..0x70 и sanity-чтением +0x1e070 (ожидаем &0x1FF==0x100) подтверждаем базу.
- НЕ ЧИТАТЬ (ФАКТ): PDC 0xB290000/0xB490000 ([ctx+0x28]/[ctx+0x38]) - dd уронил планшет 0x124 (SETUP-LOG.md:283-285). Физические !dd/!db не использовать. GMU-GX блок (+0xa204; 0x1A800-0x1A940) kgsl читает только при gx_is_on - пропустить. RSCC [ctx+0x68] для гипотезы не нужен.
- Порядок риска (ГИПОТЕЗА): A - окно GPU [ctx] (читалось); B - GPUCC [ctx+0x58] и GMU CX [ctx+0x18]+0x1e3xx/0x2ecxx (CX-домен, читались ранее по соседним смещениям); C - не трогать.

## 4. Проект kd-команд ТОЛЬКО на чтение (ловушка qcdx+0x1d194)
Основа - рабочая точка h4-on-load.kd (ctx = poi(@sp+0x30), x20 = MMIO). Применять по RUNBOOK (свежий kd; sxe ld:qcdxkm8250, bp по реальному адресу, sxd ld, g; -Force на начальной остановке). Файл в C:\kd не создавался - это проект.

bc 2
bp qcdxkm8250+0x1d194 ".echo [H1-TIMEOUT]; r w1; r x20; r $t0 = poi(@sp+0x30); .echo [CTX-PTRS]; dq @$t0 L0xe; r $t1 = poi(@$t0+0x18); r $t2 = poi(@$t0+0x58); r $t3 = poi(@$t0); .echo [BASES]; ? @$t1; ? @$t2; ? @$t3; .echo [GPU-WIN]; dd @$t3+0x840 L1; dd @$t3+0x84c L1; dd @$t3+0x804 L1; dd @$t3+0x2048 L1; dd @$t3+0x2084 L1; dd @$t3+0x208c L1; dd @$t3+0x2090 L1; dd @$t3+0x2094 L1; dd @$t3+0x2018 L2; dd @$t3+0x24e4 L1; dd @$t3+0x3e00c L1; dd @$t3+0x3e040 L1; .echo [GPUCC-GX-CX]; dd @$t2+0x100c L1; dd @$t2+0x1508 L1; dd @$t2+0x106c L1; dd @$t2+0x1078 L1; dd @$t2+0x1098 L1; .echo [GMU-CX]; dd @$t1+0x1e070 L1; dd @$t1+0x1e340 L1; dd @$t1+0x1e3b0 L1; dd @$t1+0x1e30c L1; dd @$t1+0x1e648 L1; dd @$t1+0x2ec30 L2; dd @$t1+0x2ec40 L1; dd @$t1+0x2ec54 L1; .echo [H1-DONE]; g"
sxd ld
bl

Замечания:
- Только dd @VA (виртуальные адреса драйвера). Если $t1/$t2 после [BASES] окажутся 0 или не kernel-VA - не подставлять другие базы, вернуться к h4-on-load.kd.
- Показателен только первый запуск GPU после загрузки (RESULT.md п.5), поэтому группы собраны в одну ловушку; для снижения риска можно убрать группу [GMU-CX], оставив [GPUCC-GX-CX] и +0x1e070/+0x2ec30 (читались ранее).
- Интерпретация (ГИПОТЕЗА): GX GDSCR bit31=0 или MISC bit0=1 - гипотеза 1 подтверждена; иначе (ожидаемо) смотреть busy-бит CX_BUSY_STATUS[23], SECVID/TSB, порядок ZAP vs кольцо, hw_init-таблицы A690.
