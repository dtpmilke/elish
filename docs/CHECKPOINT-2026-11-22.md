# Checkpoint 2026-11-22 — Xiaomi Pad 5 Pro (`elish`, SM8250-AC) Windows 11 ARM64

## Текущее проверенное состояние на планшете (ELISH_SERIAL)
- **Загрузка**: `Mu-elish-dcvs1-pep12c-soid3.img` (`E3A1EA06`, временно через `tools/boot/boot-pep12c.ps1`), режим `NODEBUG`, NTFS чист (`autochk` пройден), 0 сбросов `PS_HOLD` (`ACPI\QCOM0597\0` `ConfigFlags=1`).
- **GPU (`qcdxkm8250.sys`, релиз `p2e`)**:
  - `SHA1: 1128d8eb3ede9d69fc6d4243069af21f05ce5017` (`Valid`, `OK / CM_PROB_NONE`, `Qualcomm(R) Adreno(TM) 650 GPU`).
  - Архив: `work/releases/gpu-p2e-stable/`, исходники: `work/dev/p2{a,b,c,d,e}/`, коммит в `release/`: `dfcb91a`.
  - Включает поверх `p1z`: `p2a` (фикс чёрного дедлока `D+0x1098` при TDR/сне: `0x099f60`, `0x2980c0`, `0x297e94`), `p2b/p2c` (фикс полосатых шрифтов GDI+UMD: `0x263ef0`, `0x263618`), `p2d` (4 NOP на `UCHE_GMEM_RANGE`: `0x2b539c..c4`), `p2e` (KGSL A650 `GBIF QSB 0x71620 / QoS 3`, `PC_DBG_ECO_CNTL=0x300200`, NOP `0x9b2`/`UCHE_CMDQ_CONFIG`).
  - D3D 11.1 HW (`FL=0xB100`, 200 итераций `1024×1024` = **48 мс**), `1600×2560 @ 120 Гц`, чистые шрифты в Пуске/Поиске/Диспетчере задач.
- **SMMU (`qcsmmu8250.sys`, `HUPCF=1`)**:
  - `SHA1: c118d21156ccf07ca6457322159077b7f7f56075` (`Valid`, `Running`, RVA `0x00a784`: `SCTLR.HUPCF=1`).
  - Исходник: `work/dev/smmu-hupcf/`, патчер в `release/display/patch_qcsmmu_hupcf.py` (коммит `449106c`).
- **Тачскрин (`nvtbb.sys`, `IDLEPOLL + DISP + D0`)**:
  - `SHA1: e9754395c2266b5c6ab7b20b02292f88c936ef6b` (`Valid`, `OK`), исходник: `work/dev/nvtbb-idlepoll/`.
  - Снизил расход CPU `System (PID 4)` в простое с ~35% ядра до ~5.6%.
- **Сон по кнопке питания (Modern Standby S0ix)**:
  - **Работает!** `PBUTTONACTION = 1` (Sleep) от сети и батареи + `elishbl.sys` гасит/восстанавливает KTZ8866 + `nvtbb` паркуется + `p2e` сохраняет 7nm C-PHY DSI. Проверено 3× подряд (`Kernel-Power 506 -> 507`), мгновенное пробуждение с картинкой, яркостью и тачем.
- **CPU + Термоконтроль (`elishtsens.sys`)**:
  - `Running / OK`, `Guard = 0`, `ThermCtl = 1`, `elishepss` `Disabled`.
  - Реальные частоты EPSS (`elishepss\Parameters`: `Silver=16 / 1805 МГц`, `Gold=17 / 2419 МГц`, `Prime=19 / 2842 МГц`), подтверждено бенчмарком (`Gold/Prime = 1.173`, теор. `1.175`), `ThermState = 0`, `Tmax ~ 44–53°C`.
  - Включены `SCHEDPOLICY = 2` и `SHORTSCHEDPOLICY = 2` (Prefer performant).
- **Реестр GPU**:
  - `DxKMD`: `DDRHighestBankBit=15`, `UBWCEnable=1`, `GmemSize=0x120000`, `PreventPowerCollapse=1`, `DISPLAY\DisableExternal=4`, `GRAPHICS\GRAPHICS_FREQ_CONTROL\MaxClampPstate=8`, `GRAPHICS\EnableSystemCache=1`, `GRAPHICS\EnableSysCacheForGpuhtw=1` (`FlushTLBOnEverySubmit` удалён, `ForceActive` удалён).
  - `Control\GraphicsDrivers`: `TdrLevel=3`, `Scheduler\EnablePreemption=0`, `Power\EnableRuntimePowerManagement=0`.
- **Периферия и сеть**:
  - Wi-Fi (`QCA6390` + задача `\elish\WiFiRetry`), Яркость (`elishbl` + задача `elish-brightness-sync`), SSH (`user@192.0.2.1`, `DelayedAutostart=0`, `#ListenAddress`), Звук (`CS35L41 x8`), Bluetooth, Батарея (`bq27z561 x2`) — все `OK`. `elishdiag.bat` убран из автозагрузки в `C:\elish\disabled_startup\`.

## Следующий этап (для нового чата)
**Этап 3 — Нативный CPU DVFS + корректное отображение частот (`1.8 / 2.42 / 3.19 ГГц`) в Диспетчере задач**:
- Разработать и собрать минимальный кастомный Windows Processor PEP-драйвер **`elishpep.sys`** (WDK 10.0.28000 / clang-cl в WSL, подпись `~/nvtbb-cert2`), который регистрируется через `PoFxRegisterPluginEx` (при `qcpep EnableProcessorManagement=0`):
  1. `PEP_NOTIFY_PPM_QUERY_CAPABILITIES` / `PEP_NOTIFY_PPM_QUERY_PERF_CAPABILITIES` (Silver `300–1805`, Gold `710–2419`, Prime `844–3187 МГц`).
  2. `PEP_NOTIFY_PPM_PERF_SET` -> запись LUT индекса в `EPSS +0x320` (`0x18591000 / 2000 / 3000`) с термолимитом TSENS.
  3. `PEP_NOTIFY_PPM_QUERY_FEEDBACK_COUNTERS` -> согласованные `Delivered` / `Reference` счётчики.
- Цель: убрать `Kernel-Processor-Power 54`, получить `Event 55 PerformanceImplementation = PEP`, реальные частоты в Диспетчере задач и гарантированное планирование `ShellHost`/UI на Prime/Gold ядрах.
