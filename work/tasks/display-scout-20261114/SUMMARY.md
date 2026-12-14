# Комплексная разведка дисплея — 2026-11-14 (три скаута elish-research + проба E1ci)

Бинарник: p1k unsigned sha1 4db6951e…; на планшете подписанный 5cc64078. Статус пунктов: [факт] — по байтам/первоисточнику скаутом, [журнал] — из старых записей, не перепроверено, [гипотеза].

## 1. Эталон (Android DT / UEFI / ACPI)
- [факт] Панель K81_42_02_0a (Novatek NT36523), 1600×2560@120, 2 DSI ctrl + 2 PHY, **C-PHY 3 trio**, video, 24 bpp, **без DSC**, topology lm2/enc0/intf2. INTF 0x6b800 и 0x6c000 (= qcdx index 2 и 3).
- [факт] PCFG в DSDT байт-в-байт = UEFI XML панели (data/xe/elish-gpu/panel/elish_k81_42_02_0a.xml); тайминги совпадают с Android. On-command 188 DCS, финал 0x11 / 0x29.
- [расчёт] pclk/линк 313,1 МГц, ~1,096 Гсимв/с на trio, byte_clk ~156,5 МГц.

## 2. Поиск INTF (C9FD0 / CA098 / C8570)
- [факт] INTF+0x25C = INTF_MUX (привязка к PINGPONG), не тип блока. C9FD0(w0 = PP 1-based) ищет INTF, привязанный к этому PP. CA098 настраивает tear-check (INTF_TEAR_* 0x280..0x2B4), не тайминги.
- [измерено E1ci] MUX: idx1=0xF, idx2→PP1, idx3→PP2; CA098 шёл для PP=1 и PP=2 ⇒ топология двухпайповая.
- [факт] Слот index3 из p1k нужен (C7DE8 = table[idx]-table[2]).
- [не доказано] Основной путь (вызыватели C8570 9AD70/9B224/9BEF4/9C180/B574C/B5A48/B5B24; индекс из [entry+0x1078], таблица 0x191900) включает INTF 3: в статике rid 8/9 sub0=2, sub1=0; 9A988 берёт индекс записи 0 на каждой итерации.

## 3. DSI PHY / ctrl в qcdx
- [факт] Тегов и ветки C-PHY нет (нет строк cphy/trio/phase; таблица парсера RVA 0x1C1A90, 270 записей; список — qcdx-panel-tags.txt). `DSICPhyMode` из PCFG молча игнорируется; также игнорируются VerticalSyncSkew, PanelDescription, BacklightBitWidth, DisplayResetInfo.
- [факт] HAL по DSI_HW_VERSION (128BF8); для 0x20040000 — набор 12C…/12D…: GLBL_CTRL(PHY+0x18)=0x10 (бит 6 C-PHY = 0, 12C5B0), VREG=0x59 (12C5C0), CTRL_2=0x40 (12C6D0), LANE_CTRL0=0x1F (12D04C), CLK_CFG1[1:0]=1 (12D1B8), тайминги D-PHY (12C0A0). DSI_CPHY_MODE_CTRL (ctrl+0x2D8) не пишется (прямые обращения до 0x2B4).
- [факт] Набор v2.4 использует карту регистров PHY v3.0 (10nm): PHY_STATUS +0xEC (12CFC8), LANE_CTRL0 +0x98. [гипотеза] На 7nm PHY v4.1 карта неверна.
- [журнал SETUP-LOG:246] UEFI оставляет GLBL_CTRL=0x40, VREG=0x50, CTRL=0x77.
- [факт] Dual DSI поддержан: ctrl N по +0x2000·N, master/slave PLL (12D0B0), DSIControllerMapping `00 01` → маска 3 (e38d8), деление ширины пополам (f4f88/F501C).
- [журнал 2026-11-03, SETUP-LOG:191-217] open/power-on/modeset всегда перепрограммируют PHY/PLL; точки adopt/HW-skip 128c10, 101c38, f3818; HW-skip f7fb0 гасит ctrl (0x94004 &= ~1).

## Вывод
Рабочая версия причины чёрной панели: qcdx перепрограммирует DSI PHY из C-PHY (UEFI) в D-PHY, причём по карте регистров другого поколения PHY; панель теряет сигнал, подсветка остаётся. Вторая возможная причина — основной путь таймингов не включает INTF 3.

Варианты: (A) «перенять» тракт UEFI — не трогать PHY/PLL/ctrl (малый патч, точки из журнала надо перепроверить на p1k); (B) дописать C-PHY в PHY HAL (GLBL_CTRL бит 6, VREG 0x51/0x50, LANE_CTRL0=0x17, CLK_CFG1|=3, ctrl 0x2D8=1, тайминги и PLL C-PHY) — большой патч.

## 4. Adopt-разведка (скаут 4, файлы adopt/)
- [факт] Штатного seamless/continuous-splash для DSI в p1k нет (строк Splash/Handoff/SkipInit/DisplayFlags нет; ForceSeamlessBootTransition — только SMMU/pagetable, уже =1 в реестре; UEFIDisplayInfo — только framebuffer). Данными PHY/PLL не отключить.
- [факт] Единственный handoff-флаг [ctx+0xe08] (пишет ae4c0 по состоянию железа, читает f7fb0) закрывает только ops+0; power-on f2e08, модсет f3668, f3188, f59a8 перепрограммируют DSI безусловно. Поправка к журналу: teardown ctrl в f7fb0 (f8030) — только при повторном adopt.
- [факт] Кандидат p1l = 13 слов в 11 местах (adopt/patches.txt, проверка adopt/verify_patches.py): HAL-select, skip-биты open, release, тайминги ctrl, cmd4 PHY/PLL, отправка DCS. Не покрыто: DSI IRQ, яркость/ESD по DCS, опрос f6fa8 (до 150×20 мс), клоки (disp_cc_mdss_* — кто включает/выключает, не найдено).
- [факт, свободная проверка] В кольцах ошибок e1ch (cvp/svis) кода 0x2015 (таймаут PHY_STATUS) нет ⇒ гипотеза «карта регистров PHY 10nm» ослаблена.
- [факт] Ни один локальный Windows qcdx (8150 rs3/rs4/rs5, 8250 и варианты, 8350) не содержит строк CPhy/CPHY ⇒ донора C-PHY среди Windows-драйверов нет. В UEFI RawFiles C-PHY: K81 35_02_0b, K81 42_02_0a, nt36860 wqhd (эталонная панель Qualcomm MTP).
- DSDT текущей загрузки: fw.ps1 len=436203 sha1=75F7FFDF; DSDT-h0on.aml той же длины, sha1 dd20bc30 — снять живой (tools/dsdtdump.ps1) и сравнить.

## 5. Замер E1cj (preset-e1cj.kd)
Точки: [HALSEL] 128c0c, [OPEN-SKIP] 101c38, [CTRL-EN] 101d8c, [GLBL] 12c5b0, [PLL] 12d0b0, [CMD4] 100990, [DCS] f5078, [PCB] 9fb98, [ADOPT] f7fec, [F3888] f3888, [C8570]+lr+[x1+0x40]. Вопросы: исполняется ли D-PHY-программирование при gpu-arm; версия HAL; значения skip/adopt; шлётся ли init; кто вызывает C8570 с индексом 3.

## 6. E1cj на железе (кратко, подробно RESULT-E1aw.md)
- При старте: adopt (флаг=1), open со skip, PHY/PLL/ctrl/DCS-init НЕ трогаются. Сразу события панели 0x40000 → 0x20000 [гипотеза ON → OFF], затем непрерывный цикл DCS (x3=0x50, lr F6478) с событиями 0x10000000/0x20000000/0x40000000.
- После нажатия power: OFF → ON → полная переинициализация DSI как D-PHY (GLBL_CTRL=0x10 на обоих PHY) → через ~3 мин deadlock: поток VSync dxgkrnl в qcdx (DdiControlInterrupt2 → 0x2a0ddc … 0x2c7750) ждёт событие, VSync не приходят.

## 7. ACPI (скаут, файлы acpi/)
- [факт] Живой DSDT отличается от h0on 4 байтами (checksum, SOID=0x164, SDFE) ⇒ GPU0._HRV 0xD1E (не 0x11E). PCFG (6 копий) = XML K81 байт-в-байт. В ACPI нет прямых обращений к disp_cc/GDSC/MDSS/DSI.
- [факт] Активный H0MD (SSDT pep12c, живой SSDT не снят): **F1 ENTER компонента 0 выключает mdss_core_gdsc, rail_mmcx=0, disp_cc_xo и gcc_disp_xo**; INIT_FSTATE=1; set1 P1 выключает GDSC; set2 P4 выключает gcc_disp_hf/sf_axi и rscc_ahb. Клоков mdp/pclk/byte/esc нет.
- [факт] nabu: полный G0MD, F1 EXIT/ENTER ещё и LDO5_A 0,88 В (= vdda-0p9 DSI PHY), LDO3_C/LDO1_C/LDO14_A/LDO13_A, TLMM; ForceActive=1, PreventPowerCollapse=0 (у нас 0/1); RESI 17 (с DSI_PANEL_RESET/MODE_SELECT), GPIO6 + I2C в _CRS. PCFG K82 ≈ K81 (все DSI-теги те же, DSICPhyMode=True), отличаются HFP/HBP, хвост init, BacklightDefault; у K82 ещё DSILP11AtInit=True.
- [гипотеза — главная после E1cj] если при старте qcdx компонент 0 (дисплей) уходит в F1 (INIT_FSTATE=1 или idle), F1 ENTER гасит GDSC/MMCX/XO ⇒ всё состояние MDSS от UEFI стирается, а adopt-флаг уже выставлен ⇒ драйвер не перепрограммирует ⇒ чёрный экран с подсветкой. Согласуется и с deadlock: без питания/тактов MDSS VSync не приходят. Проверка: состояние PoFx-компонента 0 по RAM (ctx+0x42d0, [[ctx+0x42c8]+0xf8], _POP_FX_DEVICE из ctx+0x4570) и/или точки на PoFxIdleComponent/PoFxActivateComponent; правка-кандидат — SSDT с пустыми F1 ENTER/EXIT компонента 0 (одна правка на загрузку).

## 8. Стоковый UEFI DisplayDxe (скаут, файлы uefi/)
- [факт] UEFI HAL = PHY v4.1 (7nm) + PLL 7nm, C-PHY реализован (тег DSICPhyMode, ctrl+0x2D8 bit0, ветки 7/16). Принимает только DSI 2.4 (живое 0x20040000). REVISION_ID0 железа = 0x14 (v4.1).
- [факт] qcdx v2.4 пишет по карте PHY v3.0 (10nm) и PLL 10nm: совпадают только CLK_CFG0/1, GLBL_CTRL, RBUF, VREG0, CTRL_0/2; PHY_STATUS +0x140 (UEFI) vs +0xEC (qcdx), LANE_CTRL0 +0xA0 vs +0x98, PLL база 0x94900 vs 0x94A00, lock 0x94AB0 vs 0x94BA0 и т.д. ⇒ полная переинициализация qcdx (как после нажатия power в E1cj) на этом железе не может дать рабочий тракт даже для D-PHY; PLL-записи попадают в чужие регистры ⇒ нет pclk ⇒ нет VSync ⇒ согласуется с deadlock E1cj. «Спящей» C-PHY ветки в qcdx нет.
- [факт] Последовательность UEFI (донор): uefi/02-*.txt (VREG0/1=0x50/0x54, LANE_CTRL0=0x07, CTRL_2=0x40, PEMPH 0x11/0x01, CLK_CFG1[1:0]=3, VCO 1095,8 МГц, GLBL_CTRL=0x40 на этапе timing, ctrl+0x2D8=1). Поправка: в SETUP-LOG:243 «0x2d4» → верно +0x2D8.
- [факт] MDPExitBoot у K81 тракт не гасит (DisplayPrimaryFlags bit24=0); UEFIDisplayInfo — только FB/геометрия.

## Стратегия после E1cj + скаутов
Путь — только adopt: тракт DSI/PHY/PLL от UEFI никогда не перепрограммировать и не обесточивать. Два барьера: (1) первичная чернота при старте — кандидаты: F1 ENTER H0MD (GDSC/MMCX/XO off), OFF-событие 0x20000 в qcdx, DCS-цикл; (2) переинициализация при «экран вкл» после «выкл» — должна стать adopt/skip (или дисплей не должен выключаться вовсе).

## 9. Поправка (mdp-скаут)
0x40000/0x20000 — PRE/POST-скобки вокруг 99ea0, а не ON/OFF; 99ea0 выходит без работы, если запрошенное = текущему [ctx+0xe08] (текущее состояние питания дисплея). Кандидат «OFF-событие при старте» снят как прочитанный неверно; проверяется [PWR-DO] 99f4c. Если шторм 0x10000000 действительно ISR MDSS, то MDP при чёрном экране был запитан и тактирован ⇒ ставки смещаются к источнику пикселей (Visible, staging пайпа в LM, SSPP/SMMU). Отчёт: mdp/listings-mdp.txt, mdp/points-e1ck.kd.txt. Пресет замера: preset-e1ck.kd.

## 10. E1ck на железе — итог (подробно RESULT-E1aw.md)
ОС всё делает правильно (APDO: кадр UEFI 0x9C000000; SetTimingsFromVidPn с PreserveInherited=1, Active=1; Visible=1 после первого флипа; флипы MPO3; SSPP c6108 перенастраивается на поверхности Windows, трубы 0x17 и 0xd). Питание/timing engine не трогаются, прерывания MDP идут. CTL-staging (c7220), очистка CTL (c78e8) — не вызывались.

## 11. SMMU (скаут, файлы smmu/)
- [факт] qcdx сам SMMU не пишет; через qciommu/qcsmmu. MDP SID 0x820/0x402 → SMR[4] → CB4 (настроен XBL); qcsmmu переиспользует CB4: SetPT + EnableCB (SCTLR M=1), SMR/S2CR не трогает. Дисплейная таблица MdpNonSecurePT (VA 0x100000..), кадр UEFI 0x9C000000 отображается identity ДО активации.
- [факт] **ForceSeamlessBootTransition=1 (и значение по умолчанию) пропускает только 36560/366f0 (сохранение/восстановление CTL-слоёв + CTL reset), не активацию таблиц ⇒ поэтому CTL-staging c7220 не вызывается.**
- [гипотеза] fault'ы SMMU до qcdx не доходят (qcsmmu IRQ CB не обрабатывает) ⇒ «нет fault» ≠ «трансляция ок».
- Черновик точек: smmu/preset-smmu-e1cl.kd.txt.
- [гипотеза координатора] Чёрный экран = LM по-прежнему смешивает только трубу UEFI (CTL-слои от UEFI не перестроены из-за seamless), а кадр UEFI 0x9C000000 к этому моменту чёрный (Basic Display при отдаче владения); трубы Windows 0x17/0xd настроены, но не застейджены. Проверка дешёвая: ForceSeamlessBootTransition=0 в реестре (одна переменная) — после ответа flip-скаута.

## 12. Путь флипа (скаут, файлы flip/)
- [факт] MPO3: DDI b2e0 → 243f8 → 240a8 → 26c80 → 36f80 → b21d8 → c1650 → c1700|c2040 → c6c58 → c6108 (SSPP). Трубы 0xd/0x17 = DMA2 rect0/rect1 (класс 3 = DMA), формат 6 = RGBA8888, вторая плоскость — вероятно UBWC-метаданные.
- [факт] Стейджинг (c7220) вызывается только из c78e8 (a1068 attach, c2d38 dirty, a08c0, a02b0, a21d0); flush-маска копится только при [ctx+0x1060]≠0, [layer+(9+i)*8]≠0, path[+4]≠0 (b0c20); a6d10 → c79f0 только при accum[slot+3]≠0; CTL_FLUSH = CTL+0x2018.
- [факт, снимок UEFI 11-03] CTL_LAYER_0=0x01000005 (VIG0), CTL_LAYER_1=0x01000028 (VIG1), INTF_ACTIVE=6 — DMA2 в микшере нет.
- [факт] ForceSeamless=0 запустил бы 36560 (сохранить стадии + очистить CTL_LAYER + flush) и 366f0 (восстановить трубы UEFI VIG0/1), но не стейджил бы DMA2 ⇒ проверку реестром отменил.
- [гипотеза] Трубы Windows DMA2 настраиваются на каждом флипе, но не стейджатся в LM и/или не флашатся ⇒ LM показывает VIG0/1 UEFI (кадр 0x9C000000, к этому моменту чёрный). Замер: preset-e1cl.kd (ATTACH/CTL-APPLY/STAGE/FLMASK/FLUSH-APPLY/CTL-FLUSH + PATHS + SMMU CB4).
