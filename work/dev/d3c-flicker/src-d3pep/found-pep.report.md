# Отчёт «фундамент-PEP» (клоки / питание / ICB / GDSC / сон)

Обозначения: `live.dts` = `C:\elish-pc\data\share\live.dts`; `DSDT-эталон` = `data\xe\elish-gpu\ref\acpi_oem_qcom_common\8250\src\DSDT_8250_MTP.dsl`; `DSDT-тек` = `work\mimo\acpi-cur\elish-v8g-h1only-DSDT.dsl`; `отчёт-фикс` = `data\xe\elish-pep\sm8250_fix_report.txt`; `icb3-отчёт` = `data\xe\elish-gpu\pep\icb3-file\REPORT.md`; `INF` = `data\share\drv\kona\Drivers\SOC\PowerManagement\qcpep.wd8250.inf`; `AeoB` = `data\xe\elish-gpu\ref\acpi_oem_qcom_common\8250-AeoB\src\*.aeobsl`.

---

## 1. Что содержит текущий qcpep8250 и что в нём от 8150

**ФАКТ: структура BSP-таблиц внутри qcpep8250.sys** — корень 0x140189850: регионы (7 шт. MmMapIoSpaceEx), рельсы (rail_cx/mmx/…), **427 узлов тактов** (шаг 0x60: имя, CBCR/BCR/vote PA), 0xb7 доменов RCG, 18 PLL, 39 GDSC, TLMM — evidence: `data\xe\elish-pep\gen_sm8250_fix.py:8-27`.

**ФАКТ: генератор фикса даёт 580 dword-патчей**: clk_cbcr=126, clk_vote=56, clk_bcr=10, clk_neutral=134, rcg=62, rcg_neutral=37, ftbl=4, pll=5, gdsc=8, gdsc_neutral=18, region=2, tlmm=4 — evidence: `отчёт-фикс:1-2`.

**ФАКТ: адреса 8150 → 8250 (ключевое):**
| объект | было (8150) | стало (8250 = Android DT) | evidence |
|---|---|---|---|
| база GPUCC + pll0/pll1 | 0x2c90000 | 0x3d90000 | `отчёт-фикс:264-265`; `live.dts:3725` `qcom,gpucc@3d90000` |
| GDSC CX / GX | 0x2c9106c / 0x2c9100c | 0x3d9106c / 0x3d9100c | `отчёт-фикс:271-273`; `live.dts:3988` `gpu_cx_gdsc`, `:4014` `gpu_gx_gdsc` |
| GEM NOC | 0x9680000 | 0x9100000 | `icb3-отчёт:§3 п.10`; `live.dts:8330-8331` `gem_noc-base 0x9100000` |
| TLMM база/тайлы/ngpios | 0x03000000, тайлы {0,0xd00000,…}, 0xBE | 0x0F000000, {NORTH/SOUTH/WEST}, 0xB5 | `отчёт-фикс:281-282` |
| vote gpll0/qupv3 | 0x152004/0x15200c | 0x152000/0x152008 | `отчёт-фикс:49-54, 62-67` |
| VIDEOCC | 0xab00000 | 0xabf0000 | `gen_sm8250_fix.py:158`; `live.dts:3687` `qcom,videocc@abf0000` |

**ФАКТ: BCM-имена — профиль SM8150.** Группа 2 qcpep (`+0x1a9c20`) ищет в cmd-db: `ACV ALC MC0 SH0 MM0 CO0 CE0 CN0 MM1 QUP0 SH2 MM2 SH3 SN0 SN1 SN2 CO2 IP0 SN3 SN4 SN8 SN9 SN11 SN14 SN15`; cmd-db SM8250 (`data\elish-port\dump\full\aop_a.img` @0x1e4e0, 37 записей) = MC0-1, SH0-5, MM0-3, SN0-SN12, CO0-4, CE0, IP0, CN0, QUP0, ACV, ALC, NU0 — **SN14/SN15 отсутствуют** → поиск возвращает 1 → init арбитра обрывается (state=1) — evidence: `docs\GPU-PLAN-ICB-2026-11-04.md` (секция «2026-11-04 ~10:30»), подтверждено живьём (там же, 10:16).

**ФАКТ: PLL-конфиги — Trion (8150)**, на 8250 Lucid/Zonda CONFIG_CTL иные, все 18 PLL «не патчатся» — evidence: `отчёт-фикс:614-625` (секция «РИСКИ», строки `PLL cam_cc_pll0 … SM8150 Trion … CONFIG_CTL иные`).

**ФАКТ: 215 тактов «НЕ СОПОСТАВЛЕНО» обнулены** (cam_cc_ife_2/3, ipe_1, disp_cc_mdss_dp_crypto*, spdm-* и т.п. — их нет в sm8250) — evidence: `отчёт-фикс:340+` (`vote 0x0 … нет в sm8250, ОБНУЛЁН`).

**ФАКТ: регуляторы/PMIC.** В PPPP текущего DSDT суффиксы `_A` = PM8150 (S4A→pm8150-s4), `_C` = PM8150A (S1C_LEVEL=pm8150a-s1 = **VDD_GFX**, S4C=VDD_MMCX, S6C=EBI — `live.dts:40535-40545`), `_F` = PM8009 (`live.dts:5534` `qcom,pm8009@a`, `:6659-6795` smpf1/2, ldof1-7). PM8150L есть в DT (`live.dts:2395` `pm8150l_tz`, `:4225` vph-lvl) — это зарядный/BCL-контур, PPP-рельс не имеет.

**ФАКТ: рабочие памятные патчи qcpep** (pepargs.sh): QMP DPC+очистка IPCC (0x12528c), LDCV CHIP_INFO для 0x164 (0x20b5d8), TSENS assert → ret (0x101e80), AOP load_state «cdsp on» → ret (0x145938), LMh DCVS → ret (0x5c50), бесконечный UPDATE RCG → nop (0xff7f0), пропуск AcceptProcessorNotification (0x215624) — evidence: `data\xe\elish-pep\pepargs.sh:1-13`.

---

## 2. Таблица расхождений

| Объект | Android DT (путь:строка) | Эталон 8250 (путь:строка) | Текущее (путь:строка) | ФАКТ/ГИП. | Влияние | Исправление | Риск |
|---|---|---|---|---|---|---|---|
| BCM SN14/SN15 в qcpep | cmd-db: SN0-SN12, нет SN14/15 (GPU-PLAN-ICB, aop_a.img@0x1e4e0); BCM-узлы `live.dts:8353-8670` | DSDT-эталон не хранит список BCM (он в cmd-db/AOP) | qcpep: пул имён 0x17eb8e, список группы 2 (GPU-PLAN-ICB:10:30) | **ФАКТ** (живой kd 10:16) | Ломает init ICB-арбитра → тихий выход GPU на ctx+0x15dc=0 (прогон10, `docs\GPU-RUN*`); «живёт» только с патчем | icb3-ремап 9 имён (SH2→SH5, SH3→SH4, SN3→CO3, SN4→SN3, SN8→SN6, SN9→SN7, SN11→SN8, SN14→SN12, SN15→SN11) — `icb3-отчёт:§3` | низкий; регрессия elishbat Code 10 (icb3-отчёт:§7.4) |
| GEM NOC база | `live.dts:8330-8331` gem_noc-base=0x9100000 | idem (DSDT не содержит) | qcpep 0x9680000 → патч 0x9100000 (icb3-отчёт:§3.10) | **ФАКТ** | без патча NoC-доступ в пустоту | уже в qcpep8250.icb3-b2 (`acb46d6f`) | низкий |
| GPUCC/GX GDSC | `live.dts:3725, 3988, 4014` (3d90000 / 3d9106c / 3d9100c) | DSDT-эталон: `qcom,gdsc@3d9106c` и др. (idem) | починено этапами a–f: `elish-gpu\pep\stages\sm8250_fix_gpu_*.txt` (0x3d91xxx) | **ФАКТ** | было — смерть ядра при доступе PEP к 0x2c9xxxx | сделано; остался ftbl `gpu_cc_gmu_clk_src` без 400 МГц (`отчёт-фикс:РИСКИ`) | средний (частоты GMU) |
| PLL CONFIG_CTL | — | 8250 = Lucid/Zonda | Trion-конфиги 8150, не патчены (`отчёт-фикс:614-625`) | **ФАКТ** | неверные частоты cam/video/disp PLL при их программировании | перегенерировать PLLConfig под Lucid | **высокий** (мигание/отказ дисплея при modeset) |
| vote-регистры GCC (gpll0, qupv3, pcie) | GCC `live.dts:3665` | idem | 8150 0x152004/0x15200c → 8250 0x152000/0x152008 (`отчёт-фикс:49-67`) | **ФАКТ** | было: HW-сброс при set-frequency UART (журнал п.16) | починено gen_sm8250_fix | низкий |
| TLMM база/тайлы | pinctrl-sm8250 0x0F000000, 180 пинов (`отчёт-фикс:282`) | — | починено (stage1): 0x0F000000, ngpios 0xB5 | **ФАКТ** | было: чтение 0x03D1xxxx (GPU) → вешало ядро | сделано | низкий |
| PPPP: PM8009 (`_F`) рельсы | PM8009 присутствует (`live.dts:5534, 6659-6795`) | PPPP DSDT-эталон:2757 содержит SMPS2_F, LDO2_F, LDO5_F, LDO6_F | PPPP DSDT-тек:2688 — **ни одного `_F`** | **ФАКТ** | PEP не управляет питанием PM8009-цепей (питают кам./периферию — точное назначение у elish не проверено) | добавить `_F`-рельсы в PPPP по эталону | средний |
| NSTC: TSENS ID | в DT HIDs 25xx (`DSDT-тек:95770` QCOM259D, `:95854` QCOM259E) | `NSTC.aeobsl:4+` — ID формы `ACPI\VEN_QCOM&DEV_053B…0558, 059C-059E` (**05xx** = схема 8150) | INF:34-70 binds Pep_Device на `ACPI\QCOM253B…259E` (25xx); в DSDT-тек QCOM253B/253C/2558/259C **не найдены** | **ФАКТ** расхождения схем ID; **ГИПОТЕЗА**: NSTC-маппинг термодатчиков может не матчиться | термозащита/DRIPS-тепловые события могут не привязаться | сверить NSTC-строки с реальными HID DSDT, при необходимости перегенерировать NSTC (AeoBUtils) | низкий |
| HLCB/VRDL → /icb/arbiter | — | `HLCB.aeobsl:1-2` и `VRDL.aeobsl:1-2`: `ACPI\VEN_QCOM&DEV_055B` → HLOS_DRV `/icb/arbiter`, DISPLAY_DRV `/icb/arbiter/display`; устройство 055B **нет ни в DSDT-эталоне, ни в DSDT-тек** | тот же блоб в INF (проверено байт-в-байт) | **ФАКТ** отсутствия устройства; **ГИП.**, что клиент /icb/arbiter создаётся через cmd-db/BCM, а не через 055B (GPU-PLAN-ICB: init FUN_140132288) | если матчинг всё же нужен — ICB-клиенты дисплея не создадутся | проверить в kd, нужен ли HLCB-матчинг | средний |
| QoS-запись NoC | — | — | FUN_1401315b8 пишет QoS по смещениям 8150 → заменён на `ret` (icb3-отчёт:§3.11) | **ФАКТ** | QoS GPU/NoC не настраивается (риск деградации, не падения) | вернуть после сверки смещений QoS SM8250 | средний |
| camcc/dispcc хвост | — | — | 215 тактов обнулены, 106 рисков (нет BCR, нет ftbl-частот: byte/pclk 12.8/19.2 МГц, usb mock_utmi 20/40/60 МГц и др.) — `отчёт-фикс:557-663` | **ФАКТ** | камера не работает (ожидаемо); дисплей: нет частот byte/pclk в ftbl | точечные ftbl по DT/8250, по мере надобности | низкий, если не трогать |
| STNX-конфиги PEP | — | `DSDT-эталон` STNX: DMSB, DMPB, DM0G…DM9G, DMKG, DMLG, DMEP | `DSDT-тек:2637`: XMPB, XM2G…XMKG, XMLG, QMEP, DM2I, DM1H, DMUB (скрыты UFS/GPU/PCI от PEP) | **ФАКТ** (журнал п.10: «PEP переворачивает имена STNX») | PEP не переводит GPU/UFS/PCI в низкие состояния → часть DRIPS | вернуть имена после стабилизации GPU | средний для сна |
| AeoB-ресурсы (LVDD/LPDC/LPCU/LDCV/VRDL/NSTC/DSGP/DMPP/GBDL/CCGP/HLCB/SRDL) | — | `8250-AeoB\src\*.aeobsl` | INF-блобы = **байт-в-байт** эти же .aeob (проверено Get-FileHash/побайтно: все 11 + SRDL) | **ФАКТ** | — | замена AeoB ничего не даст (см. §3) | — |

---

## 3. Можно ли собрать PEP-конфиг из эталона 8250-AeoB вместо патчей 8150-таблиц

**ФАКТ: `8250-AeoB` и `8150-AeoB` байт-в-байт идентичны** (все 15 файлов `*.aeobsl` и `*.aeob`, SHA1 совпал) — evidence: Get-FileHash по `ref\acpi_oem_qcom_common\{8150,8250}-AeoB\`.

**ФАКТ: пак kona УЖЕ использует эти же блобы**: `INF` [PEP_Common_Resource_Reg] `HKR, SystemLibResources, LVDD/LPDC/LPCU/LDCV` и `HKR, Resources, VRDL/NSTC/DSGP/DMPP/GBDL/CCGP/HLCB/SRDL` + `ResourceList` — побайтно совпадают с `8250-AeoB\builtin\*.aeob` (проверено в этой сессии). Плюс per-driver: `RSCS.bin` → `qcsubsys_ext_scss8250.inf`, `RCDS.bin` → `qcsubsys_ext_cdsp8250.inf`, `SMMC.bin` → `qcsmmu8250.inf` (найдено grep по kona). Провижининг: `PPMSettings-8250Profiles.wd.ppkg` → `%WinDir%\Provisioning\Packages` (`INF:20,99`).

**ФАКТ: формат AeoB** — текст `*.aeobsl` (ASL-Package) → `AeoBUtils.exe aeobsl2aeob` (`8250-AeoB\rebuild.cmd`). Содержимое — **имена/пути, не адреса**: CLOCK «gcc_qupv3_wrap_1_m_ahb_clk», BUSARB `ICBID_MASTER_BLSP_1→ICBID_SLAVE_EBI1`, NPARESOURCE `/arc/client/rail_mmcx`, PMICVREGVOTE `PPP_RESOURCE_ID_LDO1_A` (`GBDL.aeobsl:20-115`, `SRDL.aeobsl:1-60`, `RSCS.aeobsl:1-40`).

**ВЫВОД (ФАКТ+ГИП.):** замена/сборка AeoB из «эталона 8250» **не лечит** фундамент — эталон AeoB не содержит SoC-специфичных адресов и совпадает с 8150. Адресные таблицы (такты, GDSC, TLMM, BCM-имена, GEM) живут внутри `qcpep8250.sys` (BSP-корень) — их чинят только: (а) патч .sys (`gen_sm8250_fix.py` + icb3), или (б) настоящий SM8250 qcpep, которого в комплекте **нет** (в kona тот же 8150-профиль). AeoB-слой можно править (перегенерировать NSTC/HLCB под 25xx-ID) — риск низкий (registry), но эффект точечный.

---

## 4. Сон (DRIPS 0%): что должно гаситься и что мешает

**ФАКТ: DRIPS=0 во всех сессиях MS**, DripsResidency=0/Transitions=0, ScreenOff=0 — экран не гаснет (GOP-фреймбуфер UEFI сканирует MDP) — evidence: `docs\POWER-PLAN-2026-11-04.md` (факты + P1-тест 2026-11-05).

**ФАКТ: HWDRIPS из INF** (`INF:246-272`): adsp=on, cdsp=on, modem=on (MTP) / off (Hastings), spss=off, slpi=on.

**ФАКТ: что должно сниматься для CXPC/AOSS по DT/эталону:**
- BOOT/optimization-голоса `SRDL.aeobsl:1-60`: `/arc/client/rail_mmcx` (0x40), `disp_cc_xo_clk`, `gcc_disp_xo_clk`, `disp_cc_mdss_rscc_ahb_clk` — SUPPRESSIBLE, должны уходить в DRIPS;
- ICB-голоса BUSARB (напр. `GBDL.aeobsl:70-115` BLSP_1→EBI1, APPSS→EBI1);
- LLCC off (`live.dts:2997` suspendable-llcc-bw-opp-table, `:31373` label "llcc-off");
- MDSS core GDSC (`live.dts:3963` mdss_core_gdsc@af03000), GX/CX GDSC GPU;
- AOSS/QMP: `live.dts:7196` qmp-aop@c300000 (aop_qmp).

**ФАКТ: что мешает (по POWER-PLAN и журналу):**
1. Дисплей никогда не выключается (GOP/MDP) → DRIPS-голоса дисплея не снимаются; **ГИПОТЕЗА №1** POWER-PLAN: при входе в MS PEP снимает голоса шины/DDR/MDSS, пока MDP читает фреймбуфер → NoC-ошибка → сброс без bugcheck;
2. load_state qcpep обрезан до «adsp only» (журнал п.12, sha1-цепочка stage1+gpud-adsponly) + `pepargs.sh` ret на «cdsp on» (0x145938) — AOP не получает полную картину состояний подсистем;
3. STNX GPU0/UFS0/PCI0 скрыты от PEP (DSDT-тек:2637, XMPB/XM2G/QMEP) — PEP не гасит эти блоки;
4. Драйверы: elishusb (опрос MMIO 200 мс — уже починено 8658c529), nvtbb ExSetTimerResolution (nvtbb-d0), elishbat I2C на DISPATCH (elishbat-pwr), elishlink `powercfg /h off` (убрано) — см. таблицу out-файлов POWER-PLAN 2026-11-05;
5. HLCB/NSTC ID-несоответствия 05xx↔25xx (см. таблицу) — **ГИПОТЕЗА**: часть DRIPS-договорённостей не привязывается.

---

## Приоритеты «фундамент — по порядку»

1. **ICB/BCM (SN14/SN15) → задеплоить файловый qcpep8250.icb3-b2 (acb46d6f)** вместо памятных патчей. Это фундамент GPU (арбитр GFX3D→EBI1) и, вероятно, дисплея. Сейчас правка существует, но лежит в `elish-gpu\pep\icb3-file\` и в памяти.
2. **PLL CONFIG_CTL Trion→Lucid** (`отчёт-фикс:614-625`) — единственный крупный «непочиненный» адресный слой; бьёт по дисплею/cam/video при программировании PLL.
3. **ftbl-частоты**: `gpu_cc_gmu_clk_src` 400 МГц, `disp_cc_mdss_byte*/pclk*` 12.8/19.2 МГц, usb mock_utmi 20/40/60 МГц (`отчёт-фикс:РИСКИ`) — без них режимы дисплея/USB не собрать.
4. **PPPP: PM8009 `_F`-рельсы** по эталону (DSDT-эталон:2757 vs DSDT-тек:2688) + проверить назначение PM8009 у elish.
5. **NSTC/HLCB 05xx↔25xx** — сверить/перегенерировать AeoB-строки (AeoBUtils), если kd подтвердит, что матчинг не работает.
6. **Сон**: сначала погасить дисплей (элемент MDSS / запрет MS-перехода питания MDSS/MMCX — план POWER-PLAN), затем load_state/HWDRIPS, затем вернуть STNX GPU0/UFS0 из скрытия.
7. Хвост «НЕ СОПОСТАВЛЕНО» (215 обнулённых camcc-тактов) — не трогать, пока камера не в приоритете.

**Не проверено в этой сессии:** содержимое `PPMSettings-8250Profiles.wd.ppkg`; полный список TSENS-HID в DSDT (выборочно — QCOM253B/2558/259C отсутствуют); работает ли на планшете матчинг NSTC (нужен живой kd — вне моих полномочий).
