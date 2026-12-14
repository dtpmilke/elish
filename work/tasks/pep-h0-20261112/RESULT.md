# Путь A: включить компонент 0 (MDP) GPU0 в PEP «лёгким» H0MD — подготовка (офлайн, НЕ загружено), 2026-11-12
## Отчёт разведчика ac05ae6e (проверено мной где отмечено)
- qcpep AcceptDeviceNotification (RVA 0x6c310): 0x1C QUERY_CAPABILITIES → TRUE по умолчанию, FALSE если нет устройства / компонент ≥[dev+0x40] / не найден / [comp+0x130]==NULL (нет PSTATE_SET); 0x20 REGISTER → проверяет SetCount==[[comp+0x130]+0x18] и Discrete.Count==[entry+0x30] для КАЖДОГО набора; ИМЕНА НЕ сравниваются, ключ — индекс; несовпадение → KeBugCheckEx(0x14E,'qpe0',0x1B) (не тихий отказ).
- qcdx 0x284490 регистрирует только записи с [rec+0x30]==0 (PSTATE_SET, парсер 0x280258); ENGINE_PSTATE_SET (0x27fd70, [rec+0x30]==1) пропускает. PMCL компонент 0 (PRIMDISPLAY, HW_BLOCK_MDP): 6 PSTATE_SET, состояний [2,2,5,10,50,2]; компонент 1 (GRAPHICS): 2 PSTATE_SET [2,2].
- ПРИЧИНА [проверено: live.dsl PEP0.STNX 2721 содержит "DM1H" и "XMPC"; docs/CHECKPOINT.md:49]: в живом DSDT H0 выключен (XMPC вместо DM0H) — у GPU0 в PEP описан только компонент 1; компонент 0 PEP не знает → QUERY/REGISTER для него «нет» → NOT_IMPLEMENTED. Выключали сознательно, потому что включённый H0MD давал BSOD 0x14E на disp_cc_mdss_mdp_clk (PEP включал MDP-такты; предположительно PLL Lucid vs Trion).
- Правило qcpep про смешивание PStates/PStateSets/Discoverable нарушено НЕ в GPU0.
## Что подготовлено
- [проверено] H0MD «лёгкий» (data/xe/elish-gpu/next/SSDT_ELSHGPU.h0lite.asl, 19 CLOCK-строк против 94) и обычный дают те же счётчики наборов компонента 0: [2,2,5,10,50,2] — совпадает с PMCL.
- SSDT_h0lite_resi14.aml (sha1 7d426443…): h0lite + RESI на 14 записей (iasl 0 ошибок). DSDT-h0on.aml (dd20bc30…): DSDT-dcvs1 с STNX XMPC→DM0H (отличия 4 байта: 3 имени + checksum).
- Образ `Mu-elish-dcvs1-h0lite-soid3.img` (sha1 819aa594…; DSDT и SSDT в образе совпали; BdsDxe с исправлением SOID), `tools/boot/boot-h0lite.sh`.
## Риск и критерий
- Риск: BSOD 0x14E (qpe0) на включении C0 — возможен, если h0lite всё ещё трогает проблемные MDP-такты; тогда .reboot и вернуть базу soid3 (образ dcvs1-resi14-soid3, 18e58857).
- Критерий успеха: загрузка с gpu-arm без SKIP-RPM-обхода: PoFxRegisterComponentPerfStates возвращает 0 для компонента 0, APC остаётся -3, BSOD 0x20 уходит. Пресет — preset-e1ao.kd (зонды) без SKIP-RPM.

## Загрузка h0lite (образ 819aa594, preset-e1ao.kd) — РЕЗУЛЬТАТ (20:40)
- Загрузка штатная (SSH ~60 с), 0x14E на старте нет. gpu-arm → снова BSOD 0x20; последовательность зондов та же (CtlReq#2 → APC −3→−4), кольцо: seq157 `PoFxRegisterComponentPerfStates` → c0000002 для компонента 0.
- ВАЖНО: что DM0H/H0MD реально подхвачены, этим прогоном НЕ доказано (по замечанию Fable) — вывод «включили, не помогло» НЕ записывается.
## ФАКТ с замороженной цели (dt nt!_POP_FX_DEVICE ffffc10dcee5a8a0 = [ctx+0x4570], DeviceId "\_SB.GPU0")
- **Plugin = NULL, PluginHandle = NULL, AcpiPlugin = NULL** — ни один PEP не принял устройство \_SB.GPU0 в PoFx (qcpep не владеет GPU0 целиком).
- **ComponentCount = 0xc (12)**: qcdx зарегистрировал 12 компонентов (по 12 COMPONENT-узлам PMCL), а в PEP0-описании GPU0 (G0MD/G1MD/H0MD/H1MD) только компоненты 0 и 1.
- Вывод [следует из двух фактов, гипотеза о механизме отказа PEP — по отчётам]: PEP отказывает всему устройству, потому что число/состав компонентов не совпадает; регистрация перф-состояний → NOT_IMPLEMENTED; PoFx без PEP → стена №5/№6.
- Правильное исправление: описание ВСЕХ 12 компонентов GPU0 в PEP0 (как в штатном DSDT SM8250): индексы и число PSTATE_SET/PSTATE должны совпасть с PMCL (comp0 PRIMDISPLAY [2,2,5,10,50,2], comp1 GRAPHICS [2,2], остальные — по PMCL). Начать можно с «пустых» (без реальных операций) PSTATE для незадействованных блоков (video, rotator, none), чтобы PEP принял устройство; затем добавлять реальные операции GFX/MDP.
- Не решено пользователем: дисплей через qcdx или нет (компонент 0 — дисплейный).
