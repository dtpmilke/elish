# Аудит D — ACPI/INF/реестр GPU против эталонов (скаут elish-research aeb89ff61a5206b90, 2026-11-16 ~20:15; сохранено координатором)

## Итог
Единого «ключа», который объясняет все симптомы, в ACPI/INF/реестре нет. Блок GPU0 в нашем DSDT совпадает с вендорским MTP-шаблоном, кроме **11 значений REGR, которые мы поставили сами 03.11 в режиме «--safe» и потом не пересматривали**, плюс замены _CRS/RESI через SSDT. INF и SMMU-карта SID/CB совпадают с Android DT. Самые весомые расхождения: связка настроек кэша/когерентности и таблицы perf/BW для HFI. Обе — гипотезы, прогонов не было.

## Как сверял
[факт] Развёрнутый DSDT: work/tasks/pep-h0-20261112/DSDT-h0on.aml (sha1 dd20bc307f83…), декомпил work/tasks/display-scout-20261114/acpi/h0on.dsl (ee3e7b81…). Эталон: data/xe/elish-gpu/ref/acpi_extract/8250_MTP_GPU0.dsl (d35c0fd4…). Побайтно совпадают _DEP, ENGS (MMUINFO, PAGETABLES, GmemSize=0x100000), PMCL и все P001–P007. Различия: REGR (11 значений), панельный _ROM, _CRS/RESI (у нас XCRS/XESI, настоящие в work/dev/pep-gpu0-12comp/SSDT_pep12b.asl:39-75); MMU1._CRS идентичен вендорскому.

## Таблица расхождений
| # | Параметр | Эталон / Android | У нас | Файл:строка | Связь |
|---|---|---|---|---|---|
| 1 | GRAPHICS\EnableSystemCache, EnableSysCacheForGpuhtw, VIDEO\EnableSystemCache | vendor = 1 (regr-orig.txt); Android gpu_llc_slice_enable=1 | 0 / 0 / 0 | h0on.dsl:89283,89289,89391; ANDROID_LIVE.md:9 | [г] симптомы 1, 2, 4 |
| 2 | SupportsCacheCoherency | DSDT и vendor = 1; kgsl A650v2 ADRENO_IOCOHERENT; вендорский IORT для GPU0 даёт CCA=0 | DSDT=1, но драйвер насильно 0 (p1j) | h0on.dsl:89238; adreno-gpulist.h:1234; IORT.dsl:263-275; ANDROID_LIVE.md:11 | [г] симптомы 1, 4 |
| 3 | ZeroFlagSupportInPTE | vendor = 1 | 0 (zf0, из-за 0x101); ZeroPageLowAddr=0x85F40000 не тронут | h0on.dsl:89232,89262; SETUP-LOG.md:126-141 | [г] слабая |
| 4 | A6x: DisableICG, DisableGmuCG, DisableGmuACD, EnableFallbackToDisableSecureMode, DisableCPCrashDump | vendor и nabu = 0; kgsl A650v2 включает ACD и LM | все 1 | h0on.dsl:89356-89380; regr-live.txt:38-42 | [г] симптомы 3, 5 |
| 5 | PreventPowerCollapse | vendor = 0 | 1; у nabu при этом ForceActive=1 | h0on.dsl:89172; regr-nabu.txt:4 | симптом 5 |
| 6 | Таблица частот GPU (PMCL) | Android, бин elish: 670/587/525/490/441,6/400/305 МГц; 670 МГц на corner 0x140 | P004 (670/625/595/530/392/315/235/156 МГц; 670 МГц на corner 0x1A0) | h0on.dsl:77996, выбор :78677-78698; live.dts:38933-38967 | [г] симптом 3 |
| 7 | Таблица BW (PMCL) | Android: 12 ступеней до 10,7 ГБ/с (ddr8) | P007: 11 ступеней до 8,37 ГБ/с | h0on.dsl:78519; live.dts:38297 | [г] симптом 3 |
| 8 | ACD-константы | Android 0x802b5ffd/0xa02b5ffd | PMCL 0x802C5FFD/0x802D5FFD/0xA02C5FFD (при DisableGmuACD=1 не используются) | live.dts:38363+ | вторично |
| 9 | SMMU: параметры CB | Android: qcom,actlr 0x32b для SID GPU, no-dynamic-asid | Windows: prefetch GPU выключен (INF), ACTLR в буфере сбоя = 3 | live.dts:11783,11794; qcsmmu8250.inf | [г] слабая |
| 10 | ZAP-область | DT pil_gpu_region 0x8681a000/0x2000 | GFXSUC {0x1000, 0x86820000, 0x1000} | live.dts:39999; CHECKPOINT.md:203,228 | ZAP грузится, не влияет |
| 11 | PDC/TCS | kgsl A650 (pdc_in_aop): TCS1/TCS3, SEQ_START и ENABLE_PDC=0x80000001 пишет на каждом старте GMU | в нашей ветке 0x71 TCS не программируются | adreno_a6xx_gmu.c:187-276; STEP0_REPORT.md:98 | [г] симптомы 3, 5 |
| 12 | Ресурсы DT, которых нет в _CRS | isense_cntl 0x3d8b000, qdss_gfx 0x6900000, IRQ GMU 0x130/0x131 | отсутствуют | live.dts:38257,38862 | [факт] нет и в вендорских шаблонах |
| 13 | idle-timeout | Android 0x50 (80 мс), no-nap | у драйвера ключа нет; уход в F1 решает dxgkrnl | live.dts:38264; PLAN.md:131 | симптом 5 |
| 14 | Ключи реестра | INF для GPU ничего не настраивает | DxKMD содержит лишь пустые DCVS и VIDEO | qcdx8250.inf:401-436 | вся настройка только из ACPI REGR |

Совпадает с эталоном: карта SID/CB для GPU в INF (SID 0/mask 0x401 → CB0, 2/0x400 → CB1, 4 → CB2, 5 → CB3) = Android DT; адреса GMU/PDC/RSCC в SSDT = DT.

## Что важно знать
1. [факт] Семейство и chip id в ACPI не задаются: драйвер зашивает 0x57/0x154, у нас патч 0x71. Нативной ветки A650 в драйвере нет.
2. [факт] SIDT=0x0E (soid-fix-20261112/RESULT.md:62): ветки P001–P003 не выбираются, выбирается P004. Что означает 0x0E, не выяснено.
3. [г] Одновременно выключены системный кэш/когерентность, а таблицы страниц пишутся CPU без сброса кэша (PLAN.md:251,258). Android ходит с IOCOHERENT и некогерентным обходом. Могут стоять за симптомами 1, 2, 4.
4. [г] Пара perf 9 / bw 0xa при HFI-таймауте — 670 МГц на corner 0x1A0 и 8,37 ГБ/с. Android держит 670 МГц на corner 0x140. Рычаг без подписи: MinClampPstate / AutoEnableStablePowerState (PLAN.md:210).

## Не проверено
Живой реестр планшета сейчас; фактический SIDT; PEP-компоненты GPU0 по пунктам; эффект любого отдельного ключа REGR; читает ли драйвер GmemSize из ACPI; смысл PAGETABLEUSAGE; установленный qcsmmu INF.
