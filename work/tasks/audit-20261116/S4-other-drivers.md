# S4: инвентарь наших правок вне qcdx (аудит 2026-11-16)

Только чтение. Устройство не трогалось. Источники: work/dev/signed/SIGNED.md, work/dev/*/REPORT.md, PATCH.md, docs/CHECKPOINT.md, work/dev/pack1/pack-install.ps1. Текущее состояние boot_b на 16.11 не проверено: последняя подтверждённая запись о составе - CHECKPOINT 2026-11-07 19:45 и далее.

## 1. Таблица

| Компонент | Версия / sha1 | Что изменено | Что обходит | Влияние на GPU/GMU/дисплей |
|---|---|---|---|---|
| qcpep8250 (PEP) | merged: unsigned 10aecd0d; CHECKPOINT: E5048729, стоит [факт] | base 1216D3CA + ICB v2a (9 BCM SN4->SN3 и др.), GEM base 0x9680000->0x9100000 [факт qcpep-icb/REPORT.md:56,62]; QoS 0x1315b8 stp->ret [факт :63]; B2 0x12f0b0 cbz->b (пропуск replay) [факт :64]; LPI: 0x215624 b.eq->nop, AcceptProcessorNotification всегда ненулевой [факт qcpep-lpi/REPORT.md:24] | проверка пути BCM-голосов, ветка replay, ветка PPM-нотификаций | ДА. BCM/NoC-голоса - тот же путь, что GX_BW_PERF_VOTE через RPMh [г]. Это ровно «ret без работы» и «пропуск» (п.б) |
| qcpep реестр | DisableSystemLPM=1, EnableACPILPIPEP=0, EnableProcessorManagement=0 (снимок 2026-11-06 14:3x) [факт CHECKPOINT:275] | отключение системного LPM и PEP-LPI | проверки qcpep | ДА [г]: PEP-координация идла/перф влияет на GMU; актуальность значений не проверена |
| qcpep AOP load_state 0x145938 | ret (d65f03c0) [факт d3-pep/REPORT.md:59] | функция загрузки состояния AOP возвращает без действий | п.б: заглушка | ДА (AOP, RPMh) если патч накладывается в kd-сессии; в файле не стоит [факт] |
| qcpep PEP-компоненты GPU0 2..11 (pep12/pep12c) | образ pep12 3a88e5a7 (тест: 0x14E), pep12c-soid3 не проверен [факт pep-gpu0-12comp/RESULT.md] | 10 компонентов без FSTATE/PSTATE операций | п.б: заглушка, PoFx видит состояния без действий | ДА: перф/питание GPU0 [г] |
| qcpep v2d (не установлен) | d96820a5 / 73891334 | 2 b.ls -> skip нулевых BCM-голосов | п.б: пропуск голоса | ДА, если установят; сейчас не стоит [факт SIGNED.md] |
| qcpep v2b/v2c PLL (снят) | v2c 13ccad38 | config-dwords disp_cc_pll0 (Lucid) | запись в DISPCC PLL | ДИСПЛЕЙ/DISPCC: был установлен 05.11, откатан (мерцание v2a/v2c) [факт CHECKPOINT:182-201] |
| DSDT zf0 (UEFI) | f2422b93 [факт] | UR20, I2C8, I2C5, SPI4: _STA=0 (d2 p1/p2); patch_v7r: Flags=0 у C2-C4, D4, platform.DRIPS | отключение устройств и глубоких LPI | ДА (косвенно): LPI-Flags и PEP-idle [г] |
| SSDT_ELSHGPU / gpu-prep-acpi | b9b11 [факт gpu-prep-acpi] | убран _HRV alias MMU1 (B9), HFI IRQ GPU0 (B11) | конфликт ACPI | ДА: GPU ACPI [г] |
| DSDT STNX без G?MD (N1) / SOID=0x164 | [факт CHECKPOINT:47-51, 2026-11-12 pep12] | состав компонентов GPU0 в ACPI | выбор компонентов PEP | ДА [г] |
| UEFI mem0 (MemoryMapLib) | ee087782; на диске 3c130a93 (05.11) [факт] | XBL AOP 0x80600000/0x260000 резерв; GPU PRR 0x10000->0x14000; Disp RDump 0xB0400000/0x1000000 | карта памяти | ДА: AOP-регион и GPU PRR [г]; mem0-pep12c 3b33fb4a не проверен |
| qcpil реестр GFXSUC | E4 {0x1000, 0x86820000, 0x1000} [факт CHECKPOINT:203, :357] | ручная запись резервирования памяти GPU-прошивки (GMU/ZAP) | проверка загрузки PIL | ДА: без записи GMU стартует, ZAP нет (E1). Без проверки конфликта с HFI-областью [г] |
| elishtsens tc3 | 7b4fd8ec (установлен 06.11), tc2 2cbf166c подписан [факт] | ThermCtl=1: своя запись EPSS_PERF_STATE (+0x320), Start elishepss=4 | обход одного писателя EPSS | CPU DVFS, не GPU [г]; цепочка до GPU не проверена |
| elishbat chgctl6 | ff55a0a9 [факт SIGNED.md] | SPMI EXT_WRITEL в SMB5 (ICL/зарядка) | запись в PMIC | Нет [г]: запись только в SID2 SMB5; регуляторы CX/MX/GFX не трогает по отчёту |
| elishnt r10 | 451a03d3 [факт] | наблюдатель PPM/PDC/ref-глобалов, только чтение по отчёту | - | Нет, если чтение; риск побочного эффекта при чтении горячих глобалов [г] |
| elishgpu A/B, elishgpu-d | aced5614 (signed), A/B установлен [факт] | read-only MMIO GDSCR GX/CX, CBCR GMU, AHB | - | Нет по коду (только чтение), но параллельное чтение GX/CX во время работы qcdx [г] |
| elishsleepst, elishobs | db87b1d1 (установлен), elishobs не подписан | read-only AOSS/cmd-db | - | Нет по отчёту |
| nvtbb-disp / nvtbb-d0fix | 1c779ea8 (установлен 05.11), dfe249fa | парковка опроса тача при display off (PoRegisterPowerSettingCallback), NT36523 | обход Modern Standby | Косвенно: другой колбэк питания дисплея [г] |
| elishbl-bl2 | a7e4951e / CC78B706 (подписан 'bl2'; стоял старый c4945f7a) | гашение подсветки, I2C по TLMM 60/61 | - | Нет [г] |
| elishwav p3c, elishusb a6, elishpcie gpio20 | 00ad4bb9 / 3bbcc047 / 8ae143f6 | звук, USB, GPIO20 WLAN_EN=0x3C3 | - | Нет |
| elish-gpu-wd (задача) | скрипт gpu-watchdog.ps1 (sleep-ready) | отключает GPU0 и перезагружает по сторожу; сработал 09.11 [факт CHECKPOINT:457] | сторож GPU | ДА: сам сбрасывает сессию GPU [факт] |

Не найдено: отдельных наших драйверов qcrpmh, qcspmi, qcpmic, qcgpi, qci2c, qcuart, qcsmmu «xblfix» (имена в work/dev и data/share/src не найдены; qci2c/qcpilext только как re-проекты в data/xe) [факт]. Правок LLCC/системного кэша вне qcdx нет [факт].

## 2. Пять рисков для GPU

1. qcpep ICB/GEM/QoS ret/B2 skip (BCM-голоса, NoC-адреса). Проверить: BCM-имена и SN3/SN4 против живого cmd-db (elishobs, read-only dump); вызывается ли QoS 0x1315b8 на пути голоса GPU; B2 - при каком условии пропускается replay.
2. qcpep LPI (NOP 0x215624) + реестр DisableSystemLPM/EnableACPILPIPEP/EnableProcessorManagement + Flags=0 в DSDT. Проверить: живые значения реестра, PpmPlatformStates, идут ли PEP-запросы GPU через ветку с ненулевым AcceptProcessorNotification.
3. GFXSUC E4 в qcpil и mem0 (GPU PRR 0x14000, XBL AOP). Проверить: не пересекается ли 0x86820000 с регионом HFI/GMU и PRR; совпадает ли размер PRR с ожиданием qcdx.
4. PEP GPU0 (pep12/pep12c, SSDT_ELSHGPU, STNX). Проверить: компоненты 2..11 с пустыми FSTATE/PSTATE - PoFxRegisterComponentPerfStates возвращает OK, но операций нет; сравнить с pmcl-table.md; pep12c не загружался.
5. Наблюдатели и сторожа на одной машине с qcdx: elishgpu (чтение GDSCR/CBCR во время работы), elishnt (горячие глобалы PPM/PDC), elish-gpu-wd (отключает GPU0, перезагружает). Проверить: в прогонах GMU-таймаутов отключить elishgpu/elishnt/сторож и сравнить HANG-таймлайн; заглушить только с разрешения координатора.

[г] - выводы о связи с GMU/RPMh - предположения; по коду не доказаны.
