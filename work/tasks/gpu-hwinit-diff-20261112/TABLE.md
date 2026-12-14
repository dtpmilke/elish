# TABLE: hw-init Adreno 650, kgsl (elish) vs qcdx p1c на ветке 0x71 / chip 0x65a001 (2026-11-13, только чтение)

Метки: **[факт]** = видел в файле/выводе; **[гипотеза]** = вывод/неизвестно статикой.
Файлы: qcdx = work/dev/signed/qcdxkm8250-s4a-p1c.sys, sha1 52ad1a141e7b3409f662d7148b90b241e48d2328 (проверен), база 0x140000000, VA=0x140000000+RVA, дизасм work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt (hw-init 0x2b4be0 = trace/hwinit.txt, CP-старт 0x2b4040).
kgsl: K/ = data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm/ (adreno_a6xx.c sha1 49a1ee83, adreno-gpulist.h 0e296ef7, a6xx_reg.h e50c99bf, adreno_a6xx_gmu.c 0b0dd8b1). Mainline-справка: data/share/drv/linux-ref/v6.6/drivers/gpu/drm/msm/adreno/{a6xx_gpu.c,a6xx.xml.h}.
Смещения регистров: dword от 0x3d00000 (как в a6xx_reg.h); байтовое смещение в дизасме = dword*4. Таблицы qcdx прочитаны скриптом из PE (scratchpad hw_tables.py, hw2.py, hw3.py), не по памяти.

## 0. Что выбрано и порядок (важно для интерпретации)
- [факт] Семейство [ctx+0x1198]=0x71, chip [ctx+0x1130]=0x65a001 (hyp23-tsb-tables.md §2; в 0x2b5520 HW-id 0x51 даёт литерал 0x2b55c8=0x65a001), [ctx+0x1138]=0x5002b2 (A690) -> A690-блок hw-init 0x2b516c.
- [факт] Таблицы для 0x65a001: reglist1 VA 0x14014d5d0 (выбор 0x2b8798->0x2b87c8), GBIF VA 0x14014d580 (0x2b8868->0x2b8898), hwcg VA 0x14014df10 (0x2b893c->0x2b8970), protect VA 0x1401b03c0 (csel 0x2b53dc-0x2b53ec по [1138]==0x5002b2).
- [факт] ПОРЯДОК qcdx (0x2b4be0): TSB (0x2b4e8c) -> ZAP-auth bl 0x2b9068 (0x2b4ee4) -> LLC 0x3c01/02 -> A690-блок/NC/UCHE (0x2b516c-0x2b52ac) -> reglist1 (0x2b52e8) -> ADDR_MODE (0x2b52fc-0x2b536c) -> UCHE_GMEM_RANGE (0x2b539c-0x2b53c4) -> CP_PROTECT (0x2b53d0-0x2b5440) -> **bl 0x2b4040 (0x2b5444): CP-старт, кольцо ME_INIT/.../SECURE_MODE 0/WFI, ожидание idle** -> **только после успеха**: hwcg bl 0x2b8900 (0x2b5494, при [15c8]&0x2d), 0x50b=-1 (0x2b54a0), 0x500=1 (0x2b54a8). Единственный вызов 0x2b8900 (grep по full.disasm.txt). При зависании idle-ожидание возвращает 0 -> hwcg/0x50b/0x500 НЕ пишутся (лог 0x10fb, 0x2b544c).
- [факт] kgsl (a6xx_start, adreno_a6xx.c:413-628): hwcg ПЕРВЫМ (:428), затем GBIF, GPU_BUSY_MASKED, UCHE..., PERFCTR_CNTL (:501), protect (:611) ДО rb_start (:860-911: RB/APRIV/SQE_BASE/SQE_CNTL=1 -> ME_INIT+spin -> zap_load -> SECURE_MODE 0 отдельным 2-dword submit+spin, adreno.c:1928-1948).
- [факт] ME_INIT идентичен kgsl (_set_ordinals adreno_a6xx.c:699-737): mask 0x16f, 3, 0x20000000, 0, 0, 0, 2, pwrup_lo, pwrup_hi, 0 (qcdx RVA 0x2b9698, `mov w11,#0x16f` 0x2b96c8). 11-й ординал: kgsl 0, qcdx дельта счётчика (0x2b97d0-0x2b97ec); ординал зарезервирован [гипотеза].

## A. kgsl пишет, qcdx не пишет
Формулировка = «не найдено в 0x2b4be0/0x2b4040/0x2b8760/0x2b8830/0x2b8900». GMU-путь 0x2bc680 и прочие потоки не разбирались.
| Регистр (dword) | kgsl A650: значение, file:line | qcdx | Релевантность SECURE_MODE 0 |
|---|---|---|---|
| RBBM_SECVID_TSB_CNTL 0xF803 | 0, adreno.c:1914 (только mmu.secured; _set_secvid :1906-1926) | не пишется, читается =0 (hyp23 §1) [факт] | низкая [гипотеза] |
| GPU_GMU_AO_GPU_CX_BUSY_MASK 0x23B0E; GMU_CX_GMU_POWER_COUNTER_SELECT_0 0x1F841 (rmw 0xff,0x20); _ENABLE 0x1F840=1; SELECT_1 0x1F842 (rmw 0xff,0x4) | 0xff000000 / 0x20 / 1 / 0x4; adreno_a6xx.c:607-609, 505-506 | не найдено | счётчики, на CP не влияют |
| RBBM_INT_0_MASK 0x38 (adreno_irqctrl) | A6XX_INT_MASK, adreno.c:2221, a6xx.c:1419-1433 | не в 0x2b4be0/0x2b4040; другие места не искал | низкая |
| UCHE_GBIF_GX_CONFIG 0xE3A | 0x10200F9 только при quirk LIMIT_UCHE_GBIF_RW, a6xx.c:434-435 | не найдено | quirk из DT (DT elish в дереве нет) [гипотеза] |
| CP_PROTECT_REG+47 и TPL1_BICUBIC в pwrup-reglist | a650_pwrup_reglist a6xx.c:92-100 | списки qcdx (0x14019e440 x37 + 0x1401a8110 x30) без +47 (0x87F) и 0xb608-0xb60c [факт] | только IFPC/preempt-restore |
| perfcounter restore/start, coresight_start, mmu_clear_fsr, soft_reset + deassert GBIF halt | adreno.c:2041, 2053, 2205, 2219, 2223, 2226 | не искал [не проверено] | |
| enable_lm | a6xx.c:627 | не искал (GMU-сторона) | |

## B. Пишут оба, значения/условия различаются
| Регистр (dword) | kgsl A650 (значение, file:line) | qcdx 0x71/0x65a001 (значение, источник, RVA) | Комментарий |
|---|---|---|---|
| **CP_RB_CNTL 0x802** | A6XX_CP_RB_CNTL_DEFAULT = (ilog2(4)<<8) / ilog2(DW/2): BLKSZ=2; bit27 только без APRIV; a6xx.h:155, a6xx.c:2413, rb_start :878 | RMW: (old & 0x77ffe0c0) / (0x100 если [1b60]==0, иначе 0x08000100) / log2 & 0x3f; RVA 0x2b4130, литералы 0x2b45f8, 0x2b45fc | BLKSZ=1 против 2; NO_UPDATE зависит от [ctx+0x1b60] (runtime) |
| CP_SQE_CNTL 0x808 | write 1, a6xx.c:895 | RMW bits[1:0]=1, 0x2b4270 | равно по сути |
| CP_APRIV_CNTL 0x844 | 0x6e, a6xx.c:885, 853 | 0x6e, 0x2b517c | равно (порядок: в hw-init, до кольца) |
| ADDR_MODE_CNTL x12 (CP 0x842, UCHE 0xE00, PC 0x9E01, HLSQ 0xBE05, VFD 0xA601, VPC 0x9601, GRAS 0x8601, SP 0xAE01, TPL1 0xB601, RB 0x8E05, VSC 0xC01, TSB 0xF810) | 1, a6xx.c:212-228 | ([ctx+0x1178]!=0), 0x2b52fc-0x2b536c; TSB_ADDR_MODE только при [15c8]bit0 (0x2b5380) | runtime [гипотеза]; TSB_ADDR_MODE под kd =1 (hyp23) |
| RBBM_SECVID_TSB_TRUSTED_BASE/SIZE 0xF800-2 | BASE=0xEC000000, SIZE=0x10000000 (kgsl_iommu.h), adreno.c:1916-1922 | BASE=[ctx+0x13f0] (под kd 0x88_00000000), SIZE=[ctx+0x13f8] (0xC0000000), 0x2b4e94-0x2b4ec4 | иная VA-раскладка; hyp23: <=5% |
| CP_PROTECT_CNTL 0x84F | 0xb (1/2/8) ДО таблицы, a6xx.c:193-194 | 0xf ДО таблицы (0x2b53d0), затем 0xb ПОСЛЕ таблицы (0x2b5440) | бит2 не описан (a6xx.xml.h:1169-1171) [факт]; низкая |
| CP_PROTECT_REG+26 (0x86A) | [0xae50..0xb17f] noacc=1 -> 0x8cbcae50 | [0xae50..0xaf7f] -> 0x84bcae50 | таблица 0x1401b03c0 (file 0x1adbc0) |
| +28 (0x86C) | [0xb608..0xb60f] 0x801cb608 | [0xb608..0xb60e] 0x8018b608 | |
| +30 (0x86E) | [0xbe20..0xd5ff] 0xdf7cbe20 | [0xbe20..0xbf7f] 0x857cbe20 | 0xbf80-0xcfff не защищено |
| +31 (0x86F) | [0xf000..0xfbff] noacc=1 | [0xd000..0xd5ff] noacc=1 | |
| +32 (0x870) | [0xfc00..0x11bff] noacc=0, 0x7ffcfc00 | [0xec00..0xfbff] noacc=1, 0xbffcec00 | SECVID 0xF400/0xF800 под noacc=1 у обоих |
| +33 (0x871) | нет | [0xfc00..0x11bff] noacc=0 | сдвиг |
| +47 (0x87F) | [0x11c00..0x11c00] noacc=1, 0x80011c00 | [0x11c00..0x0] noacc=1, закод. 0x90011c00 | при LAST_SPAN_INF_RANGE (бит3) count игнорируется; низкая |
| PC_DBG_ECO_CNTL 0x9E00 | prim_fifo 0x00300000 (gpulist:1213/1242), rmw bit9 (disable_tseskip gpulist:1227/1256, a6xx.c:588-589) = 0x00300200 | 0x00800200 (reglist1 VA 0x14014d5d0+0x18, значение по file 0x14b9ec) | A680-таблица 0x14014d508: 0x00400200 |
| RBBM_GBIF_CLIENT_QOS_CNTL 0x11 | 3 (a650_gbif_regs gpulist:993) | 0 (GBIF-список VA 0x14014d580) | |
| GBIF_QSB_SIDE0..3 0x3C03-0x3C06 | 0x00071620 x4 (gpulist:989-992) | 0x00050620 x4 (VA 0x14014d580) | |
| RBBM_CLOCK_CNTL 0xAE | 0x8AA8AA82 (a6xx.c:240), пишется последним в hwcg_set :340 | 0x8aa8a282 (в hwcg-таблице VA 0x14014df10; нет бита 0x800) | пишется ПОСЛЕ кольца и только при успехе |
| RBBM_CLOCK_CNTL_TP0 0xC0 | 0x02222222 (gpulist:1155) | 0x22222222 | |
| RBBM_CLOCK_MODE_VFD 0x111 | 0x2222 (:1176) | 0x22222222 | |
| RBBM_CLOCK_DELAY_VFD 0x112 | 0x2222 (:1181) | 0x22222222 | |
| RBBM_CLOCK_DELAY_TSE_RAS_RBBM 0x109 | 0x4000 (:1180) | 0 | |
| RBBM_CLOCK_HYST_TEX_FCHE 0x122 | 0x777 (:1190) | 0 | |
| GPU_GMU_AO_GMU_CGC_MODE_CNTL 0x23B09 | 0x20202 (a6xx.c:251, 296-297) | 0x20200 (в той же hwcg-таблице; запись через 0x140018d18, окно dev=[ctx+0x10]) | |
| GMU_CX_GMU_WFI_CONFIG 0x1F802 | 2 (a650: a6xx.c:276-283, 302) | 0 | |
| RBBM_INTERFACE_HANG_INT_CNTL 0x1F | (1<<30)/hang_detect: 0x4003ffff (A650v2, gpulist:1254) или 0x40cfffff (v1, :1225) | 0x44ffffff, 0x2b5230 | ревизия чипа не установлена [гипотеза]; mainline 0x1fffff |
| RB_NC_MODE_CNTL 0x8E08 / TPL1_NC 0xB604 / SP_NC 0xAE02 | (rgb565<<11)/(upper<<10)/(amsbc<<4)/(mal<<3)/(lower<<1)/mode (a6xx.c:543-560); mal, mode из DT (в дереве нет) | та же форма без mal; UBWC-код [ctx+0x1974]=5 -> rgb565=1; SP: 0x20 всегда в A690-блоке; RVA 0x2b51ec / 0x2b5200 / 0x2b5218 | runtime/DT [гипотеза]; kgsl A650+LPDDR4X: highest_bank_bit=15 (a6xx.c:145) |
| UCHE_MODE_CNTL 0xE01 | (mal<<23)/(lower<<21), a6xx.c:562 | lower<<21 (0x2b5228) | |
| UCHE_CLIENT_PF 0xE19 | 1, a6xx.c:568 | (([ctx+0x1080]>>28)&0x7f) / 0x80, 0x2b5244 | runtime |
| LLC GBIF_SCACHE_CNTL0 0x3C01 / CNTL1 0x3C02 | rmw только при активном LLC-слайсе, a6xx.c:1243-1258 | полная запись 0x3c01=(scid&0x1f)<<10, 0x3c02=5xscid, только если [14f0]!=0xffff (ветка 0x65a001, 0x2b4fb0/0x2b4fd8) | runtime; вероятно не пишется [гипотеза] |
| CP_MEM_POOL_SIZE 0x8C3 | 128 (:490) | 0x80 (reglist1) | РАВНО |
| CP_ROQ_THRESHOLDS_1/2 0x8C1/0x8C2 | 0x8040362C / 0x02000140 (:471-472) | те же | РАВНО |
| UCHE_WRITE_RANGE_MAX, WRITE_THRU, TRAP 0xE05-0xE0A | 0xffffffc0/0x1ffff; 0xfffff000/0x1ffff x2 (:444-449) | те же, RVA 0x2b5264-0x2b5294 | РАВНО |
| UCHE_FILTER_CNTL 0xE18 / CACHE_WAYS 0xE17 | 0x804 / 4 (:466-467) | 0x804 / 4 (0x2b52ac / 0x2b52a0) | РАВНО |
| CP_AHB_CNTL 0x98D | 1 (:498) | 1 (0x2b525c) | РАВНО |
| RBBM_PERFCTR_CNTL 0x500; PERFCTR_GPU_BUSY_MASKED 0x50B | 1 (:501); 0xFFFFFFFF (:438) — ДО кольца | 1 (0x2b54a8); -1 (0x2b54a0) — ПОСЛЕ кольца и только при успехе | значения равны, ПОРЯДОК разный |
| TPL1_BICUBIC_WEIGHTS_TABLE_0..4 0xB608-0xB60C | 0 / 3FE05FF4 / 3FA0EBEE / 3F5193ED / 3F0243F0 (:571-581) | те же (литералы 0x2b550c-0x2b5518; 0x2b5188-0x2b51c8) | РАВНО |
| hwcg: остальные 43 записи + GMU_GX/ISDB/RAC/SP_HYST | a650_hwcg_regs gpulist:1150-1200 | совпадают по значению [факт, скриптом hw2.py] | РАВНО |
| hwcg: условия | первым в a6xx_start; SP-clock off/on через GMU_GX_SPTPRAC_CLOCK_CONTROL 0x1A880 (:320-337); early-exit если RBBM_CLOCK_CNTL уже on (:306-312) | 0x2b8900: [ctx+0x18]+0xa200 бит0 очищается до и ставится после (если [1164]bit4) — то же; ПОСЛЕ кольца; флаги [1164] bit1/3/5/8/9 -> RMW 0xf0,0xf1,0xae,0xb4-0xb7,0xc0-0xc3 (0x2b8a0c-0x2b8b50) | runtime [гипотеза] |

## C. qcdx пишет, kgsl A650 не пишет
| Регистр (dword) | qcdx: значение, RVA/источник | kgsl / mainline | Релевантность |
|---|---|---|---|
| **CP_CHICKEN_DBG 0x841** | **0x28801** при [1138]==0x5002b2, иначе 0x28800; RVA 0x2b42a4 (литералы 0x2b4600, 0x2b4608) | kgsl: только A702 (1<<24), a6xx.c:595-596; mainline: 0x1 только A660-семейство, a6xx_gpu.c:1368-1369 | **ВЫСОКАЯ**: CP-внутренний регистр, пишется непосредственно перед SQE_CNTL/ME_INIT; есть и в pwrup-list |
| **0x9B2** | 0x3ffff, 0x2b51d4 (A690-блок) | нет ни в kgsl, ни в a6xx.xml.h v6.6 (имя неизвестно) | СРЕДНЯЯ: неизвестный регистр в диапазоне CP 0x800-0x9ff [гипотеза] |
| **UCHE_CMDQ_CONFIG 0xE3C** | 0x66906, 0x2b51dc (A690-блок) | kgsl нет; mainline только A660 (a6xx_gpu.c:1374-1375, dualQ + disable afull) | СРЕДНЯЯ: UCHE-очередь, на A650 регистр не подтверждён |
| CP_LPAC_PROG_FIFO_SIZE 0xB34 | 0x20 (reglist1 VA 0x14014d5d0+0x20) | mainline: только A660-семейство (a6xx_gpu.c:1298-1299) | низкая (LPAC на A650 нет) |
| RBBM_LPAC_GBIF_CLIENT_QOS_CNTL 0x5FF | 0 (GBIF-список) | a6xx.xml.h:1942 | низкая |
| hwcg 0x12C=5, 0x12D/0x12E/0x12F=0 | VA 0x14014df10 (LPAC-клоки [гипотеза]) | имён нет | низкая |
| **UCHE_GMEM_RANGE_MIN/MAX 0xE0B-0xE0E** | MIN=[ctx+0x1158] (lo/hi); MAX=([1158]+[1154]-1) & 0x1fffffff000; RVA 0x2b539c, 0x2b53ac, 0x2b53bc, 0x2b53c4 | kgsl: только если uche_gmem_base!=0, а для A650-семейства он не задаётся (adreno.c:840-842, a6xx.c:456-464); mainline: пропуск для A650-family (a6xx_gpu.c:1274-1280) | **ВЫСОКАЯ**: значения runtime (не снимались); UCHE трактует диапазон как GMEM и не ходит в DDR |
| RBBM_NC_MODE_CNTL 0x534 | = ([149c]&0x7f800 == 0x4000), 0x2b5220 | в kgsl-A6XX нет (mainline: A7XX) | низкая |
| 0x10E (RBBM_CLOCK_CNTL4_UCHE, v6.6 xml:1904) | read и запись обратно, 0x2b4278-0x2b428c | нет | низкая (no-op) |
| RB_CONTEXT_SWITCH_GMEM_SAVE_RESTORE 0x8E50 | 1 безусловно, 0x2b42b0 | kgsl только при preemption (a6xx.c:598-601); A650 v1 без PREEMPTION, v2 с (gpulist:1204-1207, 1233-1236) | низкая |
| UCHE 0xE12 | пишется только в ветке 0x650001 (0x2b52b4-0x2b52e0); на 0x65a001 НЕ пишется [факт]; читается в pwrup-list | mainline: UCHE_UNKNOWN_0E12 | нет |
| pwrup-list: UCHE 0xE12, UCHE_CLIENT_PF 0xE19 | VA 0x1401a8110 | kgsl-список без них | низкая |

## D. Эквивалентное (для полноты)
ME_INIT, APRIV 0x6e, ROQ, MEM_POOL, UCHE write/trap/thru, FILTER/WAYS, CP_AHB_CNTL, значения PERFCTR, bicubic, 43+ значений hwcg, SQE (тот же Android a650_sqe, work/tasks/gpu-zap-secure-20261112/SCOUT.md: sqe 130a0df5, ver&0xfff=0x093). ZAP-образ = Android a650_zap (там же, 60172e9e), PAS-auth по этому же SCOUT успешен.

## E. Топ-5 кандидатов (ранжировано по влиянию на CP/SQE/ZAP; всё [гипотеза], статикой причина не доказывается)
Различитель: RBBM_STATUS 0x800005 = занят только CP (hyp23 §0).
1. **CP_CHICKEN_DBG=0x28801** (0x2b42a4): CP-регистр, только в A690-ветке; ни kgsl-A650, ни mainline-A650 его не пишут; пишется прямо перед SQE_CNTL/ME_INIT. Проверка: убрать str на 0x2b42a4 (одна правка).
2. **UCHE_GMEM_RANGE 0xE0B-0xE0E**: у kgsl/mainline на A650 не пишется; qcdx пишет runtime-диапазон. Если он перекрывает адреса кода ZAP/колец, SP/UCHE идут в GMEM, а не в DDR. Проверка без правки: kd dd [ctx]+0x382c..0x3838 и [ctx+0x1154/0x1158] (не снимались).
3. **0x9B2=0x3ffff и UCHE_CMDQ_CONFIG=0x66906**: регистры A660-семейства, семантика на A650 неизвестна; пишутся до запуска CP.
4. **GBIF QSB 0x50620 / QOS 0 / 0x5ff** вместо 0x71620 / 3: приоритеты и outstanding фабрики. kgsl-точная таблица у qcdx есть как A680 (VA 0x14014d530); одна правка из hyp23 §3 п.1.
5. **Порядок и состав кольца**: у qcdx ZAP-auth до SQE, всё в одном кольце (ME_INIT, PROT0, WFI, REG_TO_MEM, PROT1, SECURE_MODE 0, WFI), hwcg/PERFCTR после кольца (на зависании не применяются), CP_RB_CNTL BLKSZ=1 и NO_UPDATE по [1b60]; kgsl: hwcg/UCHE до кольца, ZAP после успешного ME_INIT+idle, SECURE_MODE 0 отдельным 2-dword submit.
Низко: значения hwcg (не применяются до кольца, при сбросе кластеры не гейтятся), protect-диапазоны (нарушение даёт fault, а не зависание; SECVID 0xF400 под noacc у обоих), TSB (hyp23: <=5%), HANG_INT.

## F. Не проверено
- DT elish (ubwc-mode, min-access-length, quirks, gmem-base) отсутствует в дереве: NC_MODE/mal/quirk-значения неизвестны.
- Runtime-значения [ctx+0x1154, 0x1158, 0x1178, 0x14f0, 0x1b60, 0x1164, 0x1080] нужен kd.
- GMU-путь (0x2bc680), RBBM_INT_0_MASK, perfcounter restore, soft_reset/GBIF-halt, enable_lm не разбирались.
- Имя регистра 0x9B2 не найдено (kgsl, v6.6).
- Правки не применялись, сборок не было.
