# План «фундамент по порядку» (2026-11-05) — собирается по мере аудитов

Принцип (решение пользователя): сначала фундамент по Android DT и эталону SM8250, потом подсистемы. Порядок слоёв:
0 память (UEFI MemoryMapLib) → 1 ACPI-база SoC (адреса/IRQ/SMMU/IORT) → 2 PEP (клоки/питание/ICB/GDSC) → 3 температура → 4 подсистемы (звук DSP, GPU, дисплей, сон).
Аудит → сверка Haiku → план → поблочно mimo -Dev (work\dev\<блок>\) → сверка → подпись/деплой координатором, одна правка на загрузку, под kd, снизу вверх.

## Слой 0 — карта памяти (аудит work\mimo\ddr-map.report.md, сверен Haiku: данные подтверждены)
ФАКТЫ:
- MemoryMapLib.c — две копии идентичны (sha256 d442324a…), 35 записей.
- «PIL Reserved» 0x86200000/0xC500000 = ровно сумма Android pil_* + cdsp_secure_heap — совпадает.
- Windows RAM (RESOURCEMAP, 21 дескриптор, 6 042 443 776 Б) включает:
  - 0x80600000–0x8085FFFF (дескр.1) = Android **xbl_aop_region** reg 0x80600000/0x260000 no-map (live.dts:39939). В MemoryMapLib записи НЕТ. Часть страниц Windows держит в Reserved (9 кусков 0x80600000–0x808AFFFF), остальное — обычная RAM. **Риск высокий** (AOP — питание/клоки; GMU говорит с AOP через mbox).
  - 0xB0400000–0xB13FFFFF (внутри дескр.20) = **disp_rdump_region** no-map (live.dts:40095). Записи нет. Риск средний (дисплей).
  - 0x80890000–0x80893FFF = хвост **res_xbl_uefi_log** 0x80880000/0x14000 (live.dts:39952); у нас «GPU PRR» 0x80880000/0x10000. Риск низкий.
  - runtime: qcpil MmAddPhysicalMemory 0x8E004000/0xFC000 = pil_spss_region (no-map в Android). Безопасно, пока SPSS выключен.
- Дыра 0xBCC00000–0xBFFFFFFF (52 МБ): не RAM и не Reserved в Windows, не описана в Android — происхождение неизвестно (вероятно карв XBL/TZ). Не трогать.
- Display Reserved 0x9C000000/0x2400000 vs Android cont_splash 0x9C000000/0x2300000 (+dfps 0x9E300000/0x100000) — совпадает по сумме.
- GPU: у GMU в Android нет фиксированной памяти (динамика iommu, live.dts:38857–38888); pil_gpu_region phandle нигде не используется.
ПРЕДЛОЖЕНИЕ (блок dev «mem0»): в MemoryMapLib.c добавить Reserv «XBL AOP» 0x80600000/0x260000 и «Disp RDump» 0xB0400000/0x1000000, «GPU PRR» → 0x14000. Пересборка UEFI-образа (fastboot boot, не flash). Потеря ~18 МБ RAM.
РАСХОЖДЕНИЕ АУДИТОВ: ddr-map предполагает TZ mem_assign при выделении GFXSUC; gpu-after-e1 (сверено) — на старте TZ-вызовов нет. Опираться на gpu-after-e1.

## Слой 1 — ACPI (аудит work\mimo\found-acpi.report.md, сверен Haiku 7/7, поправлены только номера строк)
ФАКТЫ:
- Текущий DSDT (v8g-h1only) = эталон DSDT_8250_MTP + ~30 правок: 155 Device (148 уникальных имён, 7 повторов) в обоих, наборы имён совпадают; 110 устройств совпадают по ресурсам байт-в-байт.
- Наследие 8150 в САМОМ эталоне (CUR==REF): UR20 база 0x00C94000 (CUR:64173, _STA нет, в DT узла нет); I2C8 0x0089C000/IRQ 0x280 (узла в DT нет); I2C5 0x890000 с IRQ 0x27D=637 (это GSIV i2c@990000, live.dts:33334; свой GSIV 618=0x26A); SPI4 — так же смешан.
- GLNK: _DEP \_SB.IPCB (CUR:90497-90498) — устройства IPCB нет (только External). 8 из 9 IRQ = REF, 9-й 0x1A5 (CUR:90516) vs REF 0x17C (REF:91442) — мост elishipcc.
- PEP0 IRQ 0x105=261 (CUR:2564) = DT ipcc@408000 (live.dts:5861); REF 0x1A5 (REF:2624). Наш вернее.
- GPU0: _CRS→XCRS (CUR:67434), _ESI→XESI (CUR:67490). Ресурсы: 0x0AE00000, 0x088E0000, 0x02C00000, 0x02C60000, 0x0B280000, 0x0B480000, 0x02C90000, 0x0C200000, 0x0AA00000; IRQ 0x73/0x14C/0xCE/0xCF. Ядра GPU 0x3D00000 нет; DT kgsl-3d0 reg 0x3d00000/0x3d61000/0x3de0000/0x3d8b000/0x6900000 (live.dts:38258), IRQ 0x14C.
- Верно у нас (не трогать): TLMM окно 0x0F000000/0x1000000, UR18 BT, UFS, SMMU MMU0/MMU1, USB0 (0xA3 — наша правка, проверить hsphy).
- Намеренные отклонения (журнал): CDSP/SCSS/SPSS/QSM/SLM1/SDC2/URS1 _STA=0; _DEP UFS0/PCI → GIO0 вместо PEP0; TLMM GpioInt/GpioIo массово вырезаны; QCOX2518 маска; IORT нет (SID в INF qcsmmu).
ПОРЯДОК (блоки dev «acpi-*»): 1) QUP: UR20/I2C8 _STA=0, I2C5/SPI4 — выключить или исправить IRQ по DT; 2) GLNK _DEP битый (IPCB) — сверить с data\xe\elish-audio\ipcc\PLAN-IPCC.md; 3) GPU0 ресурсы по DT (под kd, слой 4 по смыслу, но в ACPI); 4) hsphy IRQ, IORT-решение, PPTT/APIC/GTDT/CSRT через kd !acpi. Формализовать: эталон REF + список патчей (patch_v7*.py).
## Слой 2 — PEP (аудит work\mimo\found-pep.report.md, сверен Haiku: 5 ДА, 2 частично, поправки ниже)
ФАКТЫ:
- qcpep8250.sys несёт BSP-таблицы SM8150 (корень 0x140189850: ~427 тактов, RCG, 18 PLL, 39 GDSC, TLMM — gen_sm8250_fix.py:8-27). Чинились патчем gen_sm8250_fix (отчёт: «580 патчей», но категории в строке 2 дают 466 — уточнить) + патчами в памяти (pepargs.sh: 12528c, 20b5d8, 101e80, 145938, 5c50, ff7f0, 215624) + icb3/GEM/QoS/B2.
- 8250-AeoB ≡ 8150-AeoB (все 32 файла, sha1). В kona отдельных .aeob нет — блобы зашиты в qcpep.wd8250.inf и совпадают с builtin (кроме второго блока SRDL 847 Б, sha1 e12738cc — не совпадает). AeoB содержит имена, не адреса → «эталонного» PEP SM8250 нет, чинить только .sys.
- BCM: qcpep ищет SN14/SN15, в cmd-db SM8250 их нет → арбитр ICB не стартует; лечит icb3 (в памяти; файл qcpep8250.icb3-b2.signed.sys acb46d6f не ставился).
- PLL: sm8250_fix_report.txt:653-662 — 10 PLL (cam_cc_pll0…gpu_cc_pll1) с конфигами Trion (8150), «программируется драйвером… значения CONFIG_CTL иные»; адреса :262-267.
- ftbl: нет частот (sm8250_fix_report.txt:614-625: disp_cc/gcc «нет 12800000…»), gpu_cc_gmu_clk_src без 400 МГц (по отчёту).
- PPPP: в REF 4 рельса PM8009 (LDO2_F, LDO5_F, LDO6_F, SMPS2_F, REF:2757-3066), в CUR 0 (CUR:2688-2977). PM8009 в DT есть (live.dts:5534, 5561).
- NSTC.aeobsl: только DEV_05xx (053B…056B, 059C–059E, 05D9–05DB); HLCB = DEV_055B; QCOM055B/255B нет ни в CUR, ни в REF; INF qcpep биндится на QCOM253B…259E; в CUR из них только 259D/259E.
- STNX: в CUR скрыты XMPB/XM2G…XMKG/XMLG/QMEP (GPU/UFS/PCI), REF — DMPB/DM2G…/DMEP.
УТОЧНЕНИЕ по исходникам (work\mimo\src-clk.report.md, сверен Haiku 8/9 ДА):
- HAL PLL в qcpep уже Lucid/Zonda (запись L +0x04, ALPHA +0x40, OPMODE +0x38, CONFIG_CTL +0x18…; cam_cc_pll2 — Zonda) — разбор mimo, не сверен дизассемблером Haiku. Регистры kona — clk-alpha-pll.c:111-139.
- Значения kona: Lucid config 0x20485699/0x00002261/0x329A699C, user_hi 0x805 (camcc-kona.c:178-188, dispcc-kona.c:209-219, gpucc-kona.c:69-79); cam_cc_pll2 v2 Zonda 0x08200920/0x05002015 (camcc-kona.c:324-346). elish = camcc/videocc **v2** (live.dts:3688, 3701).
- В qcpep8250.orig.sys: L/α (0x3E/0x8000) есть; 0x20485699 — 2 вхождения, 0x00002261 и 0x329A699C — 0 → config-тройки kona в файле отсутствуют, их надо записать (где и кто их передаёт в writer — выяснить kd read-back base+0x18..0x2c).
- ftbl: «нехватки» byte/pclk/esc/mock_utmi — наследие 8150 (kona: byte0 только 19.2M, byte1/pclk без ftbl, mock_utmi 19.2M); GMU на kona 19.2/200/500 МГц (gpucc-kona.c:103-108), 400 нет; добавить gcc_cpuss_ahb 50/100 МГц (gcc-kona.c:282-287). gpll0/gpll9 fixed — не трогать.
- BCM DT: 29 имён (live.dts:8353-8668), SN14/SN15 нет. Пути: GFX3D(0x1a)→llcc SH0→ebi MC0+ACV; MDP(0x16/0x17) MM1; APPS SH4.
ПОРЯДОК (блоки dev «pep-*»): 1) файловый qcpep icb3-b2 (acb46d6f) вместо патчей в памяти — сверить, что включает и pepargs-патчи (иначе собрать файл со всеми); 2) PLL Trion→Lucid/Zonda по DT; 3) ftbl (GMU 400 МГц, disp byte/pclk, usb mock_utmi); 4) PPPP + PM8009 _F; 5) NSTC/HLCB 05xx↔25xx (проверить в kd); 6) сон: дисплей off (MDSS), load_state/HWDRIPS, вернуть STNX.
## Слой 3 — температура + происхождение (found-thermal.report.md — оборван на части 2; часть 1 сверена Haiku 6/6; провенанс собран Haiku: scratchpad\kona-provenance.csv)
ФАКТЫ:
- TSENS: tsens@c222000 (reg 0xc222000/0x4, 0xc263000/0x1ff, IRQ 0x1fa/0x1fc, phandle 0x19) и tsens@c223000 (0xc223000, 0xc265000, IRQ 0x1fb/0x1fd, 0x1a) — live.dts:8002-8021. GPU: gpuss-0 = tsens0 ch 0x0f (live.dts:781), gpuss-1 = tsens1 ch 0x08 (:989).
- В DSDT нет _TMP (0); qctsens в паке нет; TSENS/ADC (QCOM255C/255D, QCOM2562…) привязаны к Pep_Device (qcpep.wd8250.inf:50-83) → температуры отдаёт qcpep (данные 8150, assert TSENS отключён патчем 0x101e80) → вероятно температур нет, троттлинг слепой.
- PMIC FG выключен (live.dts:4726-4732), батарея — свой elishbat (bq27z561).
- Происхождение пака kona: 52 .sys, OriginalFilename с «8250» — 0; 8180 — 38, 8150 — 6, 850 — 2, без номера — 6. Имя файла «8250» ничего не значит.
РЕШЕНИЕ: свой драйвер elishtsens (по tsens Xiaomi/mainline). Разбор work\mimo\src-tsens.report.md, сверен Haiku (регистры/формат/калибровка ДА; поправки строк):
- Регистры tsens2xxx.c:18-66 (= mainline tsens-v2.c:12-26): SROT+0x4 CTRL (бит0 TSENS_EN, биты 3..18 сенсоры); TM+0xa0+4n Sn_STATUS ([11:0] код, бит21 VALID); TM+0xe4 TRDY (Xiaomi бит3); пороги TM+0x20/0x60+4n; INT TM+0x4..0x1c; MIN_TEMP 0xec; WDOG 0x13c.
- Формат: 12 бит со знаком (0x800), ×100 → милли°C (tsens2xxx.c:55-56, 73-83).
- Калибровки в ПО нет: ops_tsens2xxx без .calibrate (:888-895), eeprom-ресурса в DT нет (msm-tsens.c:178-196); mainline tsens_v2_feat.adc=0 (tsens-v2.c:35).
- TSENS_EN проверяется, иначе -ENODEV (:92-96); включает TZ через SCM TSENS_INIT_ID 0x5 (:70, :230-231) — из Windows не делать.
- Каналы: gpuss-0 tm0 ch0x0f (live.dts:781), gpuss-1 tm1 ch0x08 (:989), ddr tm1 ch0x03 (:873).
- ГИПОТЕЗА: TZ-устройства (QCOM255C/255D…) FAILED_ADD из-за qcpep (статус FAILED_ADD подтверждён, причина — нет).
ПЛАН: шаг0 — мини-драйвер чтения под kd (TSENS_EN, TRDY, Sn_STATUS; TSENS0 map 0x1000 — CTRL на +0x4); A — elishtsens (опрос 2 с → реестр, только чтение, Guard); B — SSDT _TMP (+_PSV) для TZ0/TZ2 → штатный ACPI-троттлинг CPU. Не писать в TSENS, не SCM, не читать TSENS из kd напрямую.

## Исходники (скачаны 2026-11-05)
- Xiaomi elish-r-oss (msm-4.19, 52a2f180): data\share\drv\linux-ref\xiaomi-elish-r-oss (kgsl GMU/HFI, clk *-kona, soc/qcom, thermal…), SOURCE.txt.
- Mainline v6.6: data\share\drv\linux-ref\v6.6 (41 файл).
- Разборы по исходникам (mimo pro): src-gpu (запуск A650/GMU/HFI/ZAP vs qcdx), src-clk (PLL Lucid, ftbl, BCM → генератор v2 для qcpep), src-tsens (свой драйвер).
## Слой 4 — подсистемы (готовые разборы)
- Звук: work\mimo\audio-parity.report.md (сверен), work\codex\answer-cspl-silence.md (сверен 10/10). Главный кандидат тишины DSP: ASPRX/VMON/IMON после CORE_EN (dsp.h:470-486).
- GPU: docs\GPU-RUN-Z2-2026-11-04.md (E1 + разбор после E1, E4 предложен, отложен).
- GPU по исходникам Xiaomi (work\mimo\src-gpu.report.md, сверен Haiku: ядро ДА, поправки):
  - HFI qcdx = kgsl HFI v2 байт-в-байт: 0x41E = GX_BW_PERF_VOTE (id30, 4 dw, {hdr, ack=1, freq, bw}, kgsl_hfi.h:388-393), 0xA003 BW_TBL, 0x3B04 PERF_TBL, 0x20E CORE_FW_START.
  - Порядок kgsl для elish (kgsl_hfi.c:695-780): PERF_TBL → BW_TBL → [ACD/LM у a650v2] → CORE_FW_START → GMU_HFI_ON; FW_VER ПРОПУСКАЕТСЯ (версия из DTCM 0xFF8 = 0x20010008, kgsl_hfi.c:628); голос 0x41E — после HFI_ON (kgsl_gmu.c:515-518, 1625-1630). У qcdx 0x41E = «сообщение №3» — подозрение: голос до CORE_FW_START.
  - chipid DT 0x6050002 (live.dts:38263) → ядро a650v2 (patchid ANY), features +PREEMPTION|ACD|LM; SFR chipid 0x06050200.
  - GMU старт: CM3_SYSRESET=0, poll CM3_FW_INIT_RESULT&0x1FF==0x100, 100 мс (adreno_a6xx_gmu.c:388-401).
  - a650_gmu.bin: блоки/prealloc совпадают с разметкой qcdx v2k (CACHE 0x4000/0x144000/0x157000, persist 0x60000000/0x1000).
  - ZAP a650_zap.mdt: 1 PT_LOAD paddr 0x5000 size 0x68C flags 0x08000007 (relocatable) → нужна 1 страница, а не 0x8000. pil_gpu_region (phandle 0x649) не используется.
  - SQE a650_sqe.fw 0x7B90, версия dword[1]=0x16DD093, грузится с offset 4. qcdx несёт встроенные GMU/SQE от A660/A690.
  - ПЛАН GPU (слой 4): v2l+ = GMU a650 + chipid 0x06050200 + SQE a650 (новое) → kd-инвентаризация всех HFI-сообщений vs порядок kgsl → E4 (регион ZAP 0x86820000/0x1000) → сверка PERF/BW-таблиц с DT (gpu-bus-table, gpu-pwrlevels).

## БАЗА ОБРАЗА (уточнено 2026-11-05 14:50)
Текущий образ zf0-resi14 (85747f1d) = DSDT data\xe\elish-gpu\next\step6\zf0\elish-v8g-h1only-zf0-DSDT.aml (f605f7c2; от h1only отличается 1 байтом REGR @399969 0x01→0x00 + checksum) + SSDT data\xe\elish-gpu\next\step6\b3\SSDT_ELSHGPU.resi14.aml (c651f6cd). Подтверждено живым DSDT планшета (work\acpi-live-20261105, байт 399969 = 0x00). Сборка: build_pepoff.sh <имя> <zf0 DSDT> <resi14 SSDT>.
ВНИМАНИЕ: D2 запущен с базой h1only — его патчи переносить на zf0 (разница — 1 байт REGR, вне правок D2).

## Итоги dev (обновляется)
- D1 mem0 — ✅ ПРИНЯТ 14:58 (образ Mu-elish-v8g-h1only-zf0-resi14-mem0.img 6b50f19b; RAM −0x1264000; тач/звук/подсветка ОК).
- D2 acpi — найдено: I2C5/I2C8/IC10/SPI4 УЖЕ скрыты SSDT_ELSHI2C (Scope _STA Zero); `Name(_STA)` в DSDT для них → коллизия имён с SSDT (риск потери SSDT и звука) → НЕ делать. GLNK _DEP IPCB не битый (IPCB в SSDT_ELSHIPCC, ELSH0408). Остаётся только UR20: d2-zf0-ur20-DSDT.aml (f2422b93, база zf0 f605f7c2, +1 строка). Образ mem0+ur20 — в сборке.
- D4 elishtsens — сверен (только чтение MMIO, константы = Xiaomi); найдены гонка Stop/DPC и Guard «по любым опросам» → D4b ✅ сверен Haiku (elishtsens.unsigned.sys 8f7f9b4f): CAS→Started→IoQueueWorkItem в DPC, Stop: Started=FALSE→CancelTimer→FlushQueuedDpcs→ждать WorkBusy→Unmap; Guard только по валидным опросам (OneShot снимает Guard сразу — допустимо для шага 0; IoQueueWorkItem держит ссылку на DeviceObject до возврата рутины). Готов к подписи; ставить после D3 (слой 2).

## Блоки mimo -Dev и порядок установки (предложение 2026-11-05 ~14:35, ждёт согласия)
Разработка (оффлайн, параллельно, каждый в work\dev\<блок>\, оригиналы не трогаются):
| Блок | Слой | Что | Выход |
|---|---|---|---|
| D1 mem0 | 0 | MemoryMapLib.c: +Reserv «XBL AOP» 0x80600000/0x260000, +«Disp RDump» 0xB0400000/0x1000000, «GPU PRR» 0x10000→0x14000; сборка UEFI-образа от базы zf0-resi14 | Mu-elish-…-mem0.img + REPORT/diff |
| D2 acpi-qup | 1 | патч DSDT поверх текущего (v8g-h1only): UR20/I2C8 _STA=0, I2C5/SPI4 — выключить (или IRQ по DT), GLNK _DEP IPCB → верный путь (по PLAN-IPCC); скрипт «эталон+патчи» | AML + REPORT; образ = mem0 + acpi |
| D3 pep-v2 | 2 | (а) RE: кто передаёт config-тройки PLL (ops[12] FUN_140100770) и формат полей +0x2c..0x34; (б) gen_sm8250_v2.py из *-kona.c + live.dts (v2 camcc/videocc); (в) файловый qcpep: icb3/GEM/QoS/B2 + pepargs-патчи в файле, PLL-значения kona — отдельной сборкой | qcpep8250.v2a (только файл-перенос патчей памяти) и v2b (+PLL kona) + REPORT |
| D4 elishtsens | 3 | шаг0-читалка (TSENS_EN/TRDY/Sn_STATUS) + драйвер фаза A (опрос → реестр, только чтение, Guard) по стилю elishbat | .sys unsigned + REPORT |
Позже (слой 4, после 0–3): D5 звук (dsp.h: ASPRX/VMON до CORE_EN; DspRawDump=0 по умолчанию), D6 GPU v2l+ (GMU a650 + chipid + SQE a650), SSDT _TMP/_PSV.
Установка (координатор, под kd, одна правка на загрузку, после каждой — регресс: тач/Wi-Fi/батарея/звук/USB/подсветка):
1) образ mem0 → 2) образ mem0+acpi → 3) qcpep v2a (файл вместо памяти) → 4) kd read-back PLL → qcpep v2b → 5) elishtsens шаг0 → фаза A → 6) слой 4.
Перед шагом 3 (qcpep) — бэкап раздела win (правило 2).
- D3 pep — готов (work\dev\d3-pep\REPORT.md): v2a = icb3-b2 без подписи (1EF5962E), diff 1216d3ca→acb46d6f = ровно icb3+GEM+QoS+B2 (+checksum/подпись). pepargs: 18/20 уже в файле 1216d3ca; 0x145938 и 0x215624 — только в памяти (в обычных загрузках не применяются, система работает без них). RE: config-writer PLL берёт 9 dword из Source+0xA0 → общий Lucid-блоб 0x140171690 (13 PLL) и Zonda-блоб 0x140170590 (cam_cc_pll2); gpll0/7/9 — NULL (не пишутся). v2b (F52C4B62) пишет и нули → НЕ как Linux: Xiaomi clk_lucid_pll_configure (clk-alpha-pll.c:2021) пишет только ненулевые поля и не трогает уже включённый PLL → заказан D3b v2b-min (только ненулевые поля kona) + проверка, смотрит ли qcpep is_enabled.
- Бэкап win 2026-11-05 15:16 → backup\win-p36-20261105.img.gz (dd|gzip -1|nc, ~51 МиБ/с, сжатие ~2.5×); после сверки sha1 — удалить старый win-p36.img (решение пользователя).
- D5 audio — сверен Haiku: p1 пуст (дефолт DspRawDump уже 0, dsp.h:239; на планшете в реестре явно =1 → чинить удалением значения ELSH3541\0\Device Parameters\DspRawDump + перезапуск устройства); p2 (elishwav-p2.unsigned.sys 72ebd9c5) — один hunk DspAmpUp: SP_ENABLES RX1/RX2 + PWR_CTRL2_DSP_MONITORS до MPU/CORE_EN (как DAPM K81:1909-1926, 2021-2035), CLASSH на месте, громкость/буст не тронуты. Риск: при провале до CORE_EN входы/мониторы остаются включены (DspFallback делает AmpReset). Ставить на слое 4.
- D3 бинарники сверены Haiku независимым скриптом: v2a (1EF5962E) = 1216d3ca + ровно icb3/GEM/QoS/B2 (+CheckSum, без подписи); v2b-min (34EFABB7) = v2a + ровно 5 dword (Lucid 0x171694 0x2261, 0x171698 0x329A699C; Zonda 0x170590 0x08200920, 0x170594 0x05002015, 0x1705b0 0x100); CheckSum = pefile. Нюанс Linux: lucid CAL_L пишется всегда (LUCID_PLL_CAL_VAL при cal_l=0) — в qcpep CAL_L пишет ops[11] из PLLConfig-записи (+0x10 от Source+0x78), не трогали. qcpep не проверяет is_enabled перед writer (риск был всегда). Порядок: v2a → kd read-back блобов/PLL → v2b-min.
