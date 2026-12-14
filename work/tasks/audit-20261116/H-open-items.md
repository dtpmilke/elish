# Аудит H — открытые хвосты и противоречия (скаут elish-research ad2b021a7339db8aa, 2026-11-16 ~19:10; сохранено координатором)

**Вывод.** Хвосты сходятся в одном: протокол смены контекста и политика сбоя SMMU (ASID, TLB, cb_num, SMMU_INFO, SQE, HUPCF) ни разу не сверены с реальным поведением прошивки. Симптом 3 — две разные цепочки, склеенные в итогах.

## 1. Не закрыто
- **SMMU/ASID/TLB:** ASID=0 у всех корней, пакет в 3 слова вместо 4 (cb_num), SCM-апертура не найдена: NEXT.md:270,274 (13.11). QCDX-PTSWITCH.md «Не проверено»: 4-е слово, писатель [H+0x1378], маршрут 0x1e500. FLUSH_TLB (оп.12): 989 на 919 оп.11, «как драйвер обрабатывает — не изучено» (PLAN.md:299,344). FlushTLBOnEverySubmit «не применено» (NEXT.md:88), работает только при том же корне. HUPCF=0 / CFCFG=0 [г] (PLAN.md:250). ExplicitPageTableInvalidation=0 [г] (:306). Тип отображения таблиц для CPU «не установлено» (:258). [открыто] контроль соседа (:429).
- **SQE/прошивки:** SQE 0.93 против «0.95 Linux» не проверено (NEXT.md:328). Обработчик SMMU_TABLE_UPDATE в SQE не разбирался (PLAN.md:481,568 п.3). Формат HFI-голоса GMU (bw2, у kgsl одно поле) — PLAN.md:146. Veto FAL10 (GMU+0x1e3c0) не пишется (:142). p1o (CM3_CFG=0x4052) не подписан, слот 0x355780 конфликтует с p1q (NEXT.md:29). hw-init (TABLE.md E#2–5, F) не проверено: UCHE_GMEM_RANGE ([ctx+0x1154/0x1158] не снимались), 0x9B2 / UCHE_CMDQ_CONFIG, GBIF QSB/QOS, 10 значений hwcg, HANG_INT 0x44ffffff.
- **GMU/питание:** ключи без подписи не пробовались: EnableRuntimePowerManagement=0 (PLAN.md:135), AutoEnableStablePowerState / MinClamp (:211), SSDT-вариант B для F1 (:142), DisableICG=1 (NEXT.md:236). «Первичный отказ: выход из сна или работа» не различено (PLAN.md:137). Кто зовёт 0x2b5c90/0x2b6a68 (:101) и что читает 0x26c770 (:84) — не установлено.
- **Preemption:** аппаратный режим (bit26=1) во всех прогонах, кроме E1cx. EnablePreemption=0 (PLAN.md:242) не применялся. op55/SET_AMBLE/PSEUDO_REG из e1dd-ib-dump.txt не разобраны (PLAN.md:589; IBDEC-E1DA-557 «Не проверено»). У E1cx первый эпизод не снят (:192).
- **UBWC/форматы:** артефакт текста, A/B p1q/p1n — [открыто] (NEXT.md:28; PLAN.md:524,576). GPU-сторона NC_MODE/mal не изучена: DT elish нет (TABLE.md F). hbb дисплея 0x10 (RESULT-E1aw.md:395) против kgsl 15 (TABLE.md B) — не сверено [г].
- **TDR:** причина, по которой после сброса не приходит прерывание DSI CMD_DMA_DONE — «не установлено» (PLAN.md:266). B1 без kd: 8-й кадр WAS_STILL_DRAWING без TDR не разобран (PLAN.md:57).
- **Дисплей/реестр:** DisableExternal=4 «не применено» (NEXT.md:82,142). Яркость, автостарт, USB (NEXT.md:123).

## 2. Противоречия
1. «p1q+p1r убрали SMMU-сбои» стоит в NEXT.md:24–37 и PLAN.md:523. Опровергнуто E1da/E1dc (NEXT.md:17); блоки не помечены устаревшими.
2. PLAN.md:520 «bu13 жива» против :533 «на лимите». [факт] В e1db-kd.log [U]=9830 (~49% от 20000 вызовов), всё в пределах ~10 мин InterruptTime. Лимит исчерпан ~09:33. **Последние ~30 мин E1db шли на p1r без bu13 и без сбоя SMMU (но с двумя break-in). Это не использовано.**
3. **[SLEEP-OBS] стоит на qcdx+0x1cd10 — это HW preempt-op (RESULT-E1aw.md:48,57; PLAN.md:64).** PLAN.md:526,559 и preset-e1dc.kd:2 читают её как «перезапуск GMU». [факт] В e1dc-kd.log 9 срабатываний за ~26 с, а [FST] идёт примерно раз в секунду. Привязки к циклам нет; маркер старта GMU — [POLL-1E3B0]. Последний preempt-op за 10,8 с до сбоя: прямой связи с E1dc не видно.
4. «Чип 0x71 (A650)» в gpu-qcdx-p1c/RESULT.md:22 против «0x71=A690, ветки A650 нет» в NEXT.md:264–267.
5. «A650 v1 без ADRENO_PREEMPTION» (NEXT.md:285; TABLE.md) против «Adreno650v3, preemption on» (NEXT.md:254). Аппаратный preempt при этом включён.
6. Симптом 3 — две цепочки: CP-ошибка + SMMU → afb (E1cw, NEXT.md:99) и HFI 497→c88→bd3→afb (E1cu/cv/db/dd, PLAN.md:139). В итогах склеены (NEXT.md:13).
7. «Чужой корень»: в E1da/E1dc корень свой, чужой — адрес. NEXT.md:71 (E1cy) пишет «не подтверждён». Механизм «шейдер прошлого контекста» подтверждён остановкой лишь в 2 из 5 UCHE-эпизодов. У E1cr/E1cs/E1cw уровни обхода 1/2/3 (PLAN.md:236), а у служебного корня валиден только L1[0] — уровни 2–3 невозможны. Формулировка симптома 1 шире, чем данные.
8. GPU-BRINGUP-2026-11-12.md:18,25 («не проверено», «не собрано») давно закрыто (NEXT.md:347). KNOWLEDGE.md:9 всё ещё ведёт на него как на актуальный. PLAN.md:26 («таймер экрана») — e1cy-diag-display.txt показывает VIDEOIDLE=0, итог в PLAN не записан.

## 3. Записано, но не использовано
- FSYNR0[23:16]=5 («банк 5») постоянно (PLAN.md:303,334); не сведено с CB0/CB1 из INF (NEXT.md:270).
- Слово adb a1: 0xc3 (E1cr, E1cw, E1da), 0x5f0 (E1cs), 0xd31 (E1cy, E1cz) — повторяется, не расшифровано (PLAN.md:238,346).
- UCHE_CLIENT_PF: qcdx пишет 0x80|… (0x81), Linux 1. Клиент UCHE-сбоя (TP/SP/HLSQ…) не читали; «не нужен» (QCDX-FAULTREC-ALIGN.md) верно лишь для CCU.
- [факт] (разбор e1*-kd.log): сбой SMMU в E1cy через 0,31 с и в E1da через 1,23 с после F1→F0. В E1cz/E1dc связь скрыта лимитом [FST]=60. Цикл ~1 с при IFPC=off [г] означает полный stop/start GMU раз в секунду (PLAN.md:191); как источник HFI-сбоев (5↔3) не рассматривался.
- WDOG_BITE ровно через 0,50 с после первого c88 (PLAN.md:147) — детерминизм не использован.
- memstore+0x18 = 0x1c54/0x1924 «за нашими словами, возможно упреждение PFP» (PLAN.md:605; IBDEC) — не проверено.
- 04.11 тот же HFI 0x41e без ответа на первом старте (CHECKPOINT.md:111) связали с ICB/BCM (:72, :82; qcpep icb3-ремап). В разборе 497 (PLAN.md:139–149) и в NEXT 12–16.11 ICB/BCM не упомянуты. SIGNED.md:11: v2a = 1216D3CA + ICB, а CHECKPOINT.md:225 ставит 1216D3CA (без ICB) ради мерцания. Какой qcpep стоит сейчас — не проверено.

## 4. Топ-5 забытых хвостов
1. **[1,3,4]** Сверить обработчики SMMU_TABLE_UPDATE / SET_PSEUDO_REG(SMMU_INFO) / SET_AMBLE в Android a650_sqe.fw (130a0df5) с вендорским SQE (слот p1b 016dc079…, work/dev/gpu-qcdx-p1b/out). Мини-дизассемблер afuc или побайтный diff; ответ: сколько dw читается, что делается с cb_num, ASID и TLB.
2. **[1,4]** Дизассемблировать qcdx 0x27cba0 (FLUSH_TLB) и 0x1e098. Выяснить, кто инвалидирует TLB при ASID=0 у всех корней; кандидат — уникальный ASID в hi-слове плюс TLBIALL после смены корня.
3. **[1,2,3]** SCTLR.HUPCF=1 в qcsmmu (одна константа; Linux ставит для GPU — [г]) и чтение UCHE_CLIENT_PF / UCHE_GMEM_RANGE на bu12. Отличит безвредные промахи от каскада «ошибка → illegal instruction → HANG».
4. **[3,5]** Сверить qcpep на планшете (sha1) с ICB-ремапом. Разобрать BW-таблицу PMCL (индексы 9/0xa) и формат голоса bw2. Ключи без подписи — AutoEnableStablePowerState / MinClamp, EnableRuntimePowerManagement=0 — по одному на загрузку.
5. **[1,3,4,6]** TABLE.md E#2–5: RAM-значения [ctx+0x1154/0x1158/0x1974] на KICK без MMIO. Сверить NC_MODE/hbb с kgsl; A/B DisableICG=1.

## Не проверено скаутом
NEXT.md:360–668 — по заголовкам и grep; RESULT-E1aw.md, DISPLAY-HANDOFF, BRIGHTNESS-RESEARCH, CODEX-NOKD — только grep; CHECKPOINT.md частично; «Linux ставит HUPCF=1» — по памяти; какой qcpep сейчас на планшете — не установлено.
