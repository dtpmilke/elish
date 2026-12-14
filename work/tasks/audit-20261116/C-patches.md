# Аудит C — каталог правок qcdx и обходов (скаут elish-research a77d84502c6e57b0b, 2026-11-16 ~19:25; сохранено координатором)

**1. Вывод.** Драйвер в оригинале — вендорский binary из пака kona (qcdxkm8250.sys = qcdxkm8180), который сам всегда выбирает family 0x57 / id 0x154. Мы собрали из него «хост A690 + прошивки Android A650 + железо A650», а остальные правки — следствия этой конструкции. Все 44 группы байт p1s сверены с вендорским оригиналом, неатрибутированных нет.

**2. Метод и опорные файлы.**
- [факт] Побайтный diff: оригинал data/xe/elish-gpu/work/bin/qcdxkm8250.sys (sha1 acb5d43f…) против p1s unsigned work/dev/p1s/qcdxkm8250-s4a-p1s.unsigned.sys (a86d4a57…); подписанный p1s ef1a0c54… (work/dev/signed/SIGNED.md:85).
- [факт] p1t только собран, не подписан и не стоит.
- [факт] Двоичного diff-а нет для: p1d/p1f (0x2b4588, 0x2b45d8, 0x2b4ee4), p1o (0x2bca18), v2n-icbskip, v2n-chipid, P2, заглушки GetNodePerfData/SKIP-RPM/FIX-IDX. В p1s их нет.
- [факт] preset-e1dd.kd не содержит записей в память.
- Теги: [E→O] — проверка или путь вернули ошибку, мы отключили; [DEF] — умолчание подменено.

| # | Тег | Правка (RVA) | Что обходит | Симптомы |
|---|---|---|---|---|
| 1 | DEF | v2 0x2aee94/98 family→0x71 в ctx; adapter+0x46a8 остаётся 0x57 (gpu-family-scout-20261113/SCOUT.md:53,56) | Выбор ветки по SoC. Идёт A690-ветка (model 0x5002b2). | 1–5 |
| 2 | DEF | GMU: слот 0x171790 ← a650_gmu.bin, длина 0x2bbc24, chipid 0x2bc938/40=0x06050200, окна v2k 0x29b614/0x29b6a4 | Родной GMU-образ ветки. Модель [1140] осталась 690. | 3, 5 |
| 3 | DEF | v2m 0x2bc6b8: str w23,[x9,#0x3c0] → str w23,[x9] | Это был FAL_INTF 0x1F8F0 (veto_fal10 для A650, adreno_a6xx_gmu.c:1056; a6xx_reg.h:1081). Veto снесён. | 3, 5 |
| 4 | DEF | SQE ← a650_sqe.fw[4:] (0x19bd80); ME_INIT 0x2b96c9/0x2b97f9..19 (12→11 слов, mask 0x16f); ZAP = a650_zap под именем suc8280.mbn | Родные прошивки и пакеты Windows-хоста. | 1, 3, 6 |
| 5 | E→O | s4a 0x2b5594: HW-id (GPU+8=0x034e48a3→0x4E, нет в {42,47,49,51}) больше не пишет −1; p1h 0x2bb0b5 литерал 0x650001→0x65a001 | Детект чипа и селектор таблицы 0x14b0. Пригодность таблицы не доказана (gpu-65a001-dispatch/RESULT.md:4). | 1, 3 |
| 6 | DEF | p1g 0x2b42a4 CP_CHICKEN_DBG 0x28801→0 | A690-значение; у kgsl A650 регистра нет (gpu-hwinit-diff-20261112/TABLE.md:72) | 3 |
| 7 | **E→O** | p1i 0x2b5434 CP_PROTECT_CNTL 0xb→0 | С 0xb первый же батч виснет, CP_PROTECT_STATUS=0x00608e04/0x0060ae04 (RESULT-E1aw.md:199,209). | 3 (маска), 4 |
| 8 | DEF | p1j 0x261820 SupportsCacheCoherency (ACPI) игнорируется → 0 | Android A650 — ADRENO_IOCOHERENT (adreno-gpulist.h:1204). | 4, 1 [г] |
| 9 | обход | p1q 0x26316c+cave 0x355780 (Alignment≥64К); p1r 0x1c6fc/04, 0x1e014.. (WFM+CACHE_INVALIDATE); p1s 0x1dfb8.. (HLSQ_INVALIDATE+WFI) | Контракт смены корня (см. топ-2). Причины не объясняют. | 1, 2, 4 |
| 10 | DEF | v2i 0x2bc214 nop (RSC wake); p1n 0x2b6e2c SleepMode 3→0 | RSCC/PDC-handshake и IFPC | 3, 5 |
| 11 | E→O | v2d 0x29b008/14 (WinSec игнорируется); p1m SKIP-B3 0x29c604→cave (VIDC 0xAA00000); QCR 0x295030/58 (child0 тип 3→1/HDMI) | Нет питания Venus, нет WinSec, дисплейная топология | косвенно |
| 12 | E→O | Cleanup-пути v2e 0x2c13a0/0x2c14f8, v2h 0x2b9a7c/0x2b9b2c, v2j 0x2c8010 | Только пути отказа | — |
| 13 | DEF | Дисплей: v2f 0xacb88; p1k/p1l 0xcefa8, 0xcf114, 0xc9268, 0xad590, 0xcf30c/10, .data 0x1b6ee0, .rdata 0x191a10 | MDP minor, второй DSI/LM, UBWC на стороне MDSS | 4 [г] |
| 14 | DEF | ACPI/UEFI: DSDT DCVS Enable 0→1 (0x61b69); SSDT_ELSHGPU.asl:33-44 (GPU0 _CRS/RESI переписаны, IRQ HFI/GMU нет); PEP 12 компонентов, 2–11 без операций, импульс cx_gdsc_wa_gemnoc удалён; SOID 0→0x164; qcpep (icb3-имена BCM, GEM, QoS→ret, B2) | Reference-ACPI под 8150 и PoFx/ICB | 3, 5 |

Строки 3 и 5–8 — самые «тихие» замены. Живой DSDT имеет DisableICG/DisableGmuCG/DisableGmuACD/EnableFallback…/DisableCPCrashDump/PreventPowerCollapse = 1 (gpu-pmlc-20261112/live.dsl:89653-89873). В эталонах mtp8250/pipa они = 0 (data/share/mtp8250-DSDT.dsl:90163-90187). Откуда в нашем DSDT единицы — не выяснено.

**3. Топ-5 «недоделок фундамента».**
1. **Идентичность чипа** (корень, остальное — следствия). Хост берёт A690-таблицы для A650. Расхождения с kgsl: GBIF QSB 0x50620 против 0x71620 и QoS 0 против 3, PC_DBG_ECO 0x00800200 против 0x00300200, регистры 0x9B2 и UCHE_CMDQ_CONFIG, UCHE_GMEM_RANGE, protect-таблица A690 (TABLE.md:28-83). Бит4 [1164] (клок SP) никто не ставит, SPTPRAC для 0x5002b2 — ранний выход, hwcg идёт после старта CP (gpu-sp-clock-scout-20261113/SCOUT.md:10-14). Не разобраны чтения [1138] на 0x1aba0, 0x22474 и ветки 0x2bc*; 0x21edc/0x21f7c/0x21fb0 в пути остановки GMU: model-зависимый csel (0x1e730 против 0x3e100). Охват: 3, 4, 5; для 1 и 2 — [г].
2. **Контракт смены контекста с Linux-SQE.** qcdx шлёт 70d38003 count 3 {lo, hi, 0} — форму a5xx. kgsl a6xx — count 4 с cb_num (adreno_iommu.c:232,265). Нет cb_num, ASID=0, SCTLR=0x2069 (HUPCF=0), SCM-аналог kgsl не проверен (gpu-smmu-scout-20261113/SCOUT.md:26-28). p1q/p1r/p1s/p1t — слепые обходы вокруг пакета, который сам не приведён к формату прошивки. Для 1, 2, 4, 6 — [г], самый прямой кандидат.
3. **GMU/HFI-контракт.** У qcdx GX_BW_PERF_VOTE {0x41e,1,perf,(bw&0xff)|(bw2&0xff)<<8}, у kgsl одно поле bw (kgsl_hfi.h:388-393; PLAN.md:146). Нет veto FAL10. Нет CM3_CFG=0x4052 (p1o готов, не влит) — после TDR GMU не стартует. HFI поллится без IRQ (PLAN.md:143); nop RSC-wake. Охват: 3 и 5.
4. **CP_PROTECT и когерентность выключены, а не объяснены (p1i/p1j).** [факт] 0xae04 вне SP-диапазонов статической A690-таблицы (A650-RENDER-PATH.md:9), но CP_PROTECT_STATUS указывает на него: действующая защита ≠ та, что читаем. Артефакт текста (4) может быть той же природы: cache-coherency через p1j + UBWC GPU-стороны (RB/TPL1/SP_NC_MODE не снимались) [г].
5. **Питание и PoFx (PEP).** PEP знает компоненты 0/1, остальные пустые. CX имеет двух владельцев: MMU1._PS0 и PEP F1 (PLAN.md:141). Каждый F0↔F1 при выключенном IFPC — полный рестарт GMU. Опровергнуто прогонами: F1/ForceActive как первичная причина (E1cw), IFPC (E1cv), «устаревшие записи таблиц в DRAM» (E1cy).

**4. Не проверено.** Рантайм-значения [ctx+0x1164/0x1154/0x1158/0x14f0], NC_MODE/UBWC GPU-стороны, GMU+0xa200/0xa204; размерность bw2; что в 0x21e24–0x21fb0 делает на A650 A690-ветка; происхождение единиц в DSDT-REGR.
