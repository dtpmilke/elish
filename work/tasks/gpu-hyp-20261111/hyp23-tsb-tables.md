# Гипотезы 2 (TSB/SECVID) и 3 (таблицы A690) — только анализ, 2026-11-11

Анализируемый файл: work/dev/signed/qcdxkm8250-s4a-p1c.sys, sha1 52ad1a141e7b3409f662d7148b90b241e48d2328 (совпал). Дизасм: llvm-objdump. kgsl: data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm/. VA = 0x140000000+RVA. ФАКТ = видел в файле/выводе; ГИПОТЕЗА = вывод.

## 0. RBBM_STATUS = 0x00800005 (ФАКТ; drivers/gpu/drm/msm/adreno/a6xx.xml.h:506-530)
- бит 0 = CP_AHB_BUSY_CX_MASTER (kgsl A650 busy_mask=0xfffffffe и qcdx loop2 (v&~1) его маскируют);
- бит 2 = CP_BUSY; бит 23 = GPU_BUSY_IGN_AHB.
- Биты 3..21 (все блоки) = 0 и бит 22 (IGN_AHB_CP) = 0 => занят только сам CP. Запись в docs/GPU-BRINGUP-V2.md (биты 0,2,31) ошибочна: бит 31 не установлен, второй бит это 23.
- ГИПОТЕЗА: ни один блок не держит занятость; CP стоит на WAIT_FOR_IDLE/ожидании ZAP-перехода secure->unsecure.

## 1. Гипотеза 2: TSB/SECVID

### kgsl (ФАКТ)
| что | где | значение |
|---|---|---|
| _set_secvid: CNTL=0; BASE_LO/HI; SIZE | adreno.c:1906-1926 | только при mmu.secured; вызов в hw-init adreno.c:2082 (после HFI start, перед enable_64bit) |
| BASE = GLOBAL_MEM_BASE64 (0xfc000000) - 256M = 0xEC000000 (HI=0); SIZE = 0x10000000 | kgsl_iommu.h:12-25 | макросы, НЕ из DT; qcom,secure-* в dtsi kona/elish нет (secure CB только в downstream-dts, в data/ лишь бинарные образы) |
| TSB_ADDR_MODE(0xF810)=1 | adreno_a6xx.c:227 | a6xx_enable_64bit, сразу после _set_secvid |
| SECVID_TRUST_CNTL(0xF400)=0 | adreno.c:1970 | только если ZAP НЕ загружен; при zap_loaded - ринг-пакет CP_SET_SECURE_MODE 0 (adreno.c:1928-1948), отдельной подачей из 2 dword |
| порядок | adreno_a6xx.c:880-910 | SQE base -> SQE_CNTL=1 -> ME_INIT -> a6xx_zap_load -> SECURE_MODE 0 -> post_start |

Регистры (a6xx_reg.h:430-435): TRUST_CNTL 0xF400 (CPU 0x3d000); TSB_BASE_LO/HI/SIZE/CNTL 0xF800..0xF803 (0x3e000..); TSB_ADDR_MODE 0xF810 (0x3e040).

### qcdx p1c (ФАКТ)
- Запись TSB: RVA 0x2b4e8c..0x2b4ec4 (hw-init, x21=ctx): если [ctx+0x117c]!=0: reg 0xF800 <- [ctx+0x13f0] (lo), 0xF801 <- hi, 0xF802 <- [ctx+0x13f8]. CNTL 0xF803 не пишется (читается 0). Writer = 0x140018d18(dev=[ctx+0x10], idx, val).
- TSB_ADDR_MODE(0x3e040)=1: RVA 0x2b5370-0x2b5380 (если [ctx+0x15c8] bit0), в блоке ADDR_MODE_CNTL всех блоков (0x2b5300-0x2b536c). Читаемое 1 совпадает.
- Источник значений: RVA 0x29c50c-0x29c534: base=[ctx+0x4128] (4К-выровнено), size=[ctx+0x4130] -> [ctx2+0x13f0], [+0x117c]=1, [+0x13f8]. Это сегмент Dxgk, не константа. Под kd: BASE=0x88_00000000, SIZE=0xc0000000, CNTL=0.
- Чтение 0x3e008 (SIZE) на 0x2b4e48: проверка TSB уже запрограммирован (ненулевой -> [ctx+0x15c8] bit0 -> bit2). Запись TRUST_CNTL(0x3d000)=0: RVA 0x2b4f14-0x2b4f1c, только в ветке ZAP-load вернул ошибку, бит15 есть, бит14 нет (аналог kgsl !zap_loaded). В загрузке 6 ZAP успешен (бит14 поставлен), TRUST_CNTL не пишется - как у kgsl при zap_loaded.
- Порядок qcdx: TSB -> ZAP (0x2b4ee4 -> 0x2b9068) -> регистры/reglist/GBIF/hwcg -> CP start/ring (0x2b4040) -> таймаут. kgsl: TSB -> CP start/ME_INIT -> ZAP -> SECURE_MODE 0. ГИПОТЕЗА: порядок безвреден, если между ZAP-auth и SET_SECURE_MODE нет сброса GX/GPU.

### Вывод по гипотезе 2
- Значения не совпадают с kgsl (0xEC000000/0x10000000 против 0x88_00000000/0xC0000000). ФАКТ: у qcdx своя VA-раскладка (кольцо 0x80_00008000, TSB-сегмент 0x88_...); несовпадение само ошибкой не считаю.
- ГИПОТЕЗА: TSB задаёт доверенный VA-диапазон secure-буферов и на исполнение SET_SECURE_MODE 0/ZAP не влияет; вероятность причины <=5%. Кандидата правки по TSB нет.

## 2. Гипотеза 3: таблицы по семейству 0x71 (ФАКТ)
Цепочка: семейство [ctx+0x1198]=0x71 (0x2b55d8..0x2b5670) -> core-id [ctx+0x1130]=0x65a001 (литерал RVA 0x2b5c48, file 0x221c48) -> ветка 0x2b58dc: [ctx+0x1138]=0x5002b2 (A690), [ctx+0x113c]=0x2b2000a, [ctx+0x1140]=0x2b2 (=690), [ctx+0x1974]=5. Core-id: 0x612001, 0x61d001, 0x650001 (A680, family 0x57, [1140]=0x2a8), 0x65a001 (A690, family 0x71). Заметка: work/dev/gpu-qcdx-p1c/RESULT.md:22 называет 0x71 A650 - по коду это A690.
Селекторы (сравнение [ctx+0x1130] с литералами 0x612001/0x61d001/0x650001/0x65a001):

| таблица | функция / селектор | для 0x65a001 | для 0x650001 (A680, ближе к kgsl A650) |
|---|---|---|---|
| reglist1 (ROQ/MEM_POOL/PC_DBG_ECO) | 0x2b8760, ветка 0x2b87c8 | VA 0x14014d5d0 (file 0x14b9d0) | 0x14014d508 |
| reglist2 (GBIF) | 0x2b8830, ветка 0x2b8898 | VA 0x14014d580 (file 0x14b980) | 0x14014d530 |
| hwcg on/off | 0x2b8900, ветка 0x2b8970 | VA 0x14014df10 (file 0x14c310), 58 троек {reg,on,off} | 0x14014e1e0 |
| protect CP_PROTECT_REG | 0x2b53e0..0x2b542c; csel: [ctx+0x1138]==0x5002b2 -> 0x1401b03c0, иначе 0x1401a8260 | 0x1401b03c0 (file 0x1adbc0) | 0x1401a8260 |
| SQE (ME_INIT) | 0x2b57d4 (по семейству 0x71) | слот 0x19e580 | - |
| REG_TO_MEM | 0x2b5c00 (бит17 [ctx]) | 0x19e568 / 0x19e428 | - |

### 2.1 reglist1 vs kgsl A650 (adreno_a6xx.c:427-480; adreno-gpulist.h:1245-1257)
| reg | qcdx A690 | kgsl A650 | вердикт |
|---|---|---|---|
| CP_MEM_POOL_SIZE 0x8c3 | 0x80 | 128 | равно |
| CP_ROQ_THRESHOLDS_2 0x8c2 / _1 0x8c1 | 0x2000140 / 0x8040362c | то же | равно |
| PC_DBG_ECO_CNTL 0x9e00 | 0x00800200 | prim_fifo 0x00300000 + bit9 = 0x00300200 | РАЗЛИЧИЕ |
| CP_LPAC_PROG_FIFO_SIZE 0xb34 | 0x20 | нет (LPAC только A660/A690) | лишняя запись |

### 2.2 reglist2 (GBIF) vs a650_gbif_regs (adreno-gpulist.h:987-993)
| reg | qcdx A690 | kgsl A650 |
|---|---|---|
| GBIF_QSB_SIDE0..3 (0x3c03..0x3c06) | 0x00050620 | 0x00071620 |
| RBBM_GBIF_CLIENT_QOS_CNTL 0x11 | 0 | 3 |
| 0x5ff (RBBM_LPAC_GBIF_CLIENT_QOS_CNTL) | 0 | нет |

Таблица A680 (0x14014d530) = kgsl A650 точно (0x71620 x4, QOS 3).

### 2.3 hwcg 0x65a001 vs a650_hwcg_regs (adreno-gpulist.h:1150-1203)
Различия (значения on): CLOCK_CNTL_TP0 0x22222222 (kgsl 0x02222222; так же в A680-таблице); CLOCK_DELAY_TSE_RAS_RBBM 0 (kgsl 0x4000); CLOCK_MODE_VFD 0x22222222 (kgsl 0x2222); CLOCK_DELAY_VFD 0x22222222 (kgsl 0x2222); CLOCK_HYST_TEX_FCHE 0 (kgsl 0x777); GMU_AO_CGC_MODE 0x20200 (kgsl 0x20202); GMU_CX_GMU_WFI_CONFIG 0 (kgsl A650: 2, adreno_a6xx.c:~275); RBBM_CLOCK_CNTL 0x8aa8a282 (kgsl 0x8AA8AA82; в A680-таблице тоже 0x8aa8a282); лишние 0x12c=5, 0x12d/0x12e/0x12f=0 (LPAC). Остальные записи равны kgsl. Таблица A680 совпадает с kgsl по VFD/TSE/TEX/WFI/CGC.

### 2.4 protect: table B (0x1401b03c0, A690) vs a620_protected_regs (adreno-gpulist.h:997-1033)
Равны для REG+0..+25. Различия: +26 [0xae50..0xaf7f] (kgsl ..0xb17f); +28 [0xb608..0xb60e] (kgsl ..0xb60f); +30 [0xbe20..0xbf7f] (kgsl ..0xd5ff); +31 [0xd000..0xd5ff]; +32 [0xec00..0xfbff] (kgsl +31 [0xf000..0xfbff]); +33 [0xfc00..0x11bff] noacc=0 (kgsl +32); последний 0x87f [0x11c00..0x0] (kgsl [0x11c00..0x11c00]). Это PROTECT-диапазоны: нарушение даёт fault, а не зависание idle; вероятность причины низкая. CP_PROTECT_CNTL: 0xf (0x2b53d0), затем 0xb (0x2b5440); kgsl (1|2|8)=0xb.

### 2.5 Прочие записи hw-init, отличные от kgsl A650 (ФАКТ; блок A690, [ctx+0x1138]==0x5002b2, RVA 0x2b516c-0x2b51dc)
CP_APRIV_CNTL(0x844)=0x6e (= kgsl A6XX_APRIV_DEFAULT, равно); reg 0x9b2=0x3ffff (нет в kgsl); UCHE_CMDQ_CONFIG(0xe3c)=0x66906 (mainline - только A660, dualQ; в kgsl A650 нет); RBBM_INTERFACE_HANG_INT_CNTL(0x1f)=0x44ffffff (kgsl 0x4003ffff); UCHE_CLIENT_PF=((x>>28)&0x7f)|0x80 (kgsl 1); UCHE_GMEM_RANGE пишется (kgsl - только если DT base!=0). Бикубик-веса = kgsl.

## 3. Кандидаты на одну правку p1d (по убыванию; вероятности - ГИПОТЕЗА, низкие: ни одно различие не объясняет занят только CP)
Базовый sha1 52ad1a14...; перед применением перепроверить байты.
1. GBIF -> kgsl-точная (таблица A680): add x10,x8,#0x50 на VA 0x1402b88a0 (file 0x2248a0): 0a410191 -> 0a010091 (#0x50 -> #0). Даёт QSB 0x71620, QOS 3, без 0x5ff.
2. hwcg -> таблица A680: add x7,x8,#0x6d0 на 0x1402b8978 (file 0x224978): 07411b91 -> 07812691 (#0x6d0 -> #0x9a0).
3. reglist1 -> A680 (PC_DBG_ECO 0x400200, без 0xb34): 0x1402b87d0 (file 0x2247d0): 0a210391 -> 0a010091 (#0xc8 -> #0). Точечно: file 0x14b9ec 00 02 80 00 -> 00 02 30 00 (PC_DBG_ECO 0x300200 как kgsl).
4. Крупно: core-id 0x65a001 -> 0x650001: литерал RVA 0x2b5c48 (file 0x221c48): 01 a0 65 00 -> 01 00 65 00. Весь код идёт по A680-ветке (таблицы A680, protect A, без A690-блока: пропадут APRIV 0x6e, bicubic). SQE/ZAP-выбор по [ctx+0x1198]==0x71 не меняется. Риск высокий.
5. TSB: правки нет.

ГИПОТЕЗА (рекомендация): сначала п.1 (минимальный, kgsl-точный). Более вероятные причины вне таблиц: исполнение ZAP на SP после SET_SECURE_MODE 0 (ринг qcdx: SET_PROTECTED_MODE 1 -> SET_SECURE_MODE 0 -> WFI; у kgsl SET_SECURE_MODE - отдельный 2-dword пакет, без WFI, adreno.c:1928-1948) и питание/такт GX/SPTP.

## 4. Не проверено
- Регистр 0x9b2 и значения [ctx+0x1154/0x1158] (GMEM range) под kd не читались; код emit-а второго WAIT_FOR_IDLE (ring idx 31) не искал.
- Привязка VA 0x88_00000000 к SMMU-раскладке qcdx не проверена; наличие secure CB в DT elish не подтверждено.
- Правки не собирались и не применялись.
