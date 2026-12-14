# elishgpu — установка, поэтапный запуск, откат

`elishgpu.sys` — WDM-драйвер **только для чтения** MMIO GPU SM8250
(Adreno 650) на Xiaomi Pad 5 Pro (elish), Windows ARM64 26100.4343/4349.
Root-enumerated `ROOT\ELISHGPU`, demand-start.

Драйвер **ничего не пишет в железо**: в коде нет `WRITE_REGISTER_*`, нет
записи через отображённое окно, нет сбросов и управления питанием. Он только
читает регистры, но чтение обесточенного домена само по себе может повесить
шину, поэтому каждый следующий этап закрыт gate'ом (см. ниже).

> **Подпись, установка и kd — не задача разработчика.** Этот файл описывает
> действия координатора/оператора. Разработчик собрал `out\elishgpu.unsigned.sys`;
> подпись (`osslsigncode`/каталог) и первый запуск под kd выполняет координатор.

## 1. Что нужно

- Windows 11 ARM64 на elish, testsigning (включает координатор).
- Файлы: `elishgpu.sys`, `elishgpu.inf`, `elishgpu_system.cmd`, `INSTALL.md`.
- Администратор. Команды — из каталога с файлами.
- **Первый запуск — под kd** (правило проекта): до первого старта полезно
  поставить `bu nt!MmMapIoSpaceEx` и считать число вызовов. На одной загрузке
  выполняются только разрешённые этапы: A+B — 9 окон (QFPROM, CX, `gpu_cc_ahb`,
  2 SMMU, 4 GPUCC); A+C — до 20 окон (5 + 4 gate-слова + 11 тела C, включая
  breadcrumb). B и C одновременно не выполняются.
- Одна рискованная загрузка — один этап B или C.

## 2. Установка без pnputil

1. Скопировать драйвер (старый файл, если есть, сохранить как `.old`):
   ```
   copy /y elishgpu.sys %SystemRoot%\System32\drivers\elishgpu.sys
   ```

2. Создать службу (demand-start):
   ```
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /v Type /t REG_DWORD /d 1 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /v Start /t REG_DWORD /d 3 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /v ErrorControl /t REG_DWORD /d 1 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /v ImagePath /t REG_EXPAND_SZ /d "\SystemRoot\System32\drivers\elishgpu.sys" /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /v DisplayName /t REG_SZ /d "elish GPU MMIO observer (read-only, gated)" /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /v OneShot /t REG_DWORD /d 1 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /v Snap /t REG_DWORD /d 0 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /v StageB /t REG_DWORD /d 0 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /v StageC /t REG_DWORD /d 0 /f
   ```
   **`Guard` при чистой установке** — только если точно известно, что
   предыдущего аварийного запуска не было:
   ```
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /v Guard /t REG_DWORD /d 0 /f
   ```
   Если драйвер уже стоял и оставил `Guard=1`, **не сбрасывать его вслепую**:
   сначала прочитать `C:\Windows\elishgpu.log`, `Snap_GuardStuck`, WHEA/дамп.
   Сброс `Guard=0` — это разрешение на новую попытку MMIO.

   `OneShot=1` — один снимок на каждый Start, без таймеров и потоков.
   `Snap=1` — разовый запрос: снимок будет сделан при следующем Start, после
   чего драйвер сам сбросит `Snap` в 0. При `OneShot=1` снимок делается и без
   `Snap`.

3. Создать устройство `ROOT\ELISHGPU\0000` (запись в `Enum` — только от SYSTEM):
   ```
   del %SystemRoot%\Temp\elishgpu_system.done 2>nul
   copy /y elishgpu_system.cmd %SystemRoot%\Temp\elishgpu_system.cmd
   schtasks /create /tn elishgpu_setup /ru SYSTEM /sc once /st 00:00 /tr "\"%SystemRoot%\Temp\elishgpu_system.cmd\" install" /f
   schtasks /run /tn elishgpu_setup
   type %SystemRoot%\Temp\elishgpu_system.done
   schtasks /delete /tn elishgpu_setup /f
   ```
   Ожидается строка `OK: device ROOT\ELISHGPU\0000, class instance ...`.
   `elishgpu_system.cmd` **не трогает** `Guard` — это сделано намеренно.

4. Подписать `.sys`/`.cat` (координатор; разработчику подпись запрещена).
   Без подписи загрузка возможна только в testsigning-режиме, и то не всегда.

5. Загрузиться (или перезапустить устройство):
   ```
   pnputil /restart-device ROOT\ELISHGPU\0000
   ```
   Если команда недоступна — перезагрузка. **Первый запуск — под kd.**

Альтернатива после подписи каталога: `pnputil /add-driver elishgpu.inf /install`.
Узел `ROOT\ELISHGPU` всё равно создаётся шагом 3.

## 3. Поэтапный запуск

Драйвер делает снимок **один раз за Start**. Чтобы сделать новый снимок,
нужно перезапустить устройство (`pnputil /restart-device ...`) или загрузиться.
Никакого опроса, таймеров, DPC и IOCTL нет: `IRP_MJ_DEVICE_CONTROL` всегда
возвращает `STATUS_INVALID_DEVICE_REQUEST`.

### Этап A — всегда, без параметров

Читает:
1. QFPROM `0x00784198` — speed-bin (биты 29..31).
2. GPUCC CX GDSCR `0x03D9106C` — **ровно одно чтение**.
3. Только если CX on (`bit31==1`, значение не `0xFFFFFFFF`): GPUCC
   `gpu_cc_ahb` CBCR `0x03D91078` — `bit0` ENABLE, `bit31` CLK_OFF.
4. SMMU sCR0 `0x03DA0000` и ID0..ID3 `0x03DA0020` (4 слова) — **только если
   CX on И `0x03D91078`: bit0==1 && bit31==0** (`AhbClk_GateOk=1`).

Если CX выключен (`bit31==0`) или GPUCC не ответил (`0xFFFFFFFF`), SMMU
**не читается**, в лог пишется `gate closed: smmu cx_off` / `cx_noresp`.
Если CX on, но `gpu_cc_ahb` выключен/остановлен, SMMU тоже **не читается**,
в лог пишется `gate closed: gpu_cc_ahb clock off`. Это не ошибка, а результат.

Проверить:
```
type C:\Windows\elishgpu.log
```
или:
```powershell
$p = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishgpu\Snap
$p | Format-List Snap_*, Qfprom_*, CxGdscr_*, Smmu_*
[DateTime]::FromFileTimeUtc([int64]$p.Snap_T)
```

Критерий перехода к B: `CxGdscr_PwrOn=1` (и `CxGdscr_Raw` не `0xFFFFFFFF`).
Если CX выключен — **B и C не включать**: это нормальный результат «чистого»
старта без PEP/GMU.

### Этап B — `StageB=1`, `StageC=0`

Отдельная загрузка. Читает остальные регистры GPUCC:
`0x03D91540`, `0x03D9100C`, `0x03D91508`, `0x03D91098`.
Перед этапом снова пишется `Guard=1` с flush; после успешного чтения — `Guard=0`.

```
reg add HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /v StageB /t REG_DWORD /d 1 /f
reg add HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /v StageC /t REG_DWORD /d 0 /f
pnputil /restart-device ROOT\ELISHGPU\0000
```

Смотреть `GxGdscr_*`, `GxMisc_Clamp`, `GmuClk_*`, `GxGate_Ok`,
`GmuGate_Ok`, `Gpu_C_Gate_Ok`, `StageB_Reason`.

Критерий перехода к C: `GxGdscr_PwrOn=1`, `GxMisc_Clamp=0`,
`GmuClk_Enable=1`, `GmuClk_ClkOff=0` (то есть `Gpu_C_Gate_Ok=1`).
Если нет — C не включать; в логе будет `gate closed: stageB ...`.

### Этап C — `StageB=0`, `StageC=1`

Отдельная загрузка. Сначала **сам** перечитывает четыре входа gate
(`0x03D9100C`, `0x03D91508`, `0x03D91098`, `0x03D91064`), потому что ему
нужно принять решение в этой же загрузке. `0x03D91064` — CBCR
`gpu_cc_gx_gmu_clk`: `bit0` ENABLE, `bit31` CLK_OFF; gate требует
`bit0==1 && bit31==0`. Если gate зелёный, читает RSCC, GMU и GPU core:
`0x03DE0010`, `0x03DE0404`, `0x03D7E000`, `0x03D7E070`, `0x03D7E600`,
`0x03D00840`, `0x03D3D000`, `0x03D0F114`, `0x03D02020`, `0x03D020C0` (2 слова);
breadcrumb `0x03D73FDC` (по независимой проверке; расхождение с буквальной
арифметикой ядра — `REPORT.md` §13.1) — только если `CM3_SYSRESET==0` и
`FW_INIT_RESULT==0`.

```
reg add HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /v StageB /t REG_DWORD /d 0 /f
reg add HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /v StageC /t REG_DWORD /d 1 /f
pnputil /restart-device ROOT\ELISHGPU\0000
```

**Не включать B и C одновременно.** Если оба равны 1, B выполнится, а C
будет пропущен с `gate closed: stageC stageB_and_stageC_both_set`:
одна рискованная загрузка — один этап. Это осознанное ограничение.

## 4. Как читать значения

Все значения — сырые 32-битные слова, кроме `Snap_T` (QWORD, FILETIME).
`0xFFFFFFFF` для GPU-регистров — **нет ответа**, а не значение. Для QFPROM
`0xFFFFFFFF` — стёртый/непрочитанный fuse (speed-bin 7), это отдельный случай.

| Поле | Смысл |
|---|---|
| `Qfprom_Raw` | dword `0x00784198`; `Qfprom_SpeedBin=(raw>>29)&7` |
| `Qfprom_SpeedBin` | 0 — SM8250 (587 МГц), 1 — SM8250-AC/870 (670 МГц), 2..4 — особые bin, 7 — пустой fuse |
| `CxGdscr_Raw` | `0x03D9106C`; bit31 PWR_ON, bit0 SW_COLLAPSE |
| `AhbClkCbcr_Raw` | `0x03D91078`; `gpu_cc_ahb` CBCR |
| `AhbClk_Enable` | `0x03D91078` bit0: 1 — AHB-клок включён |
| `AhbClk_ClkOff` | `0x03D91078` bit31: 1 — AHB-клок остановлен |
| `AhbClk_GateOk` | 1, если `Enable==1 && ClkOff==0`; иначе SMMU не читается |
| `Smmu_Scr0` | `0x03DA0000`; bit0 CLIENTPD: 1 — трансляции выключены |
| `Smmu_Id0..3` | `0x03DA0020..2C`; не 0 и не `0xFFFFFFFF` — блок отвечает |
| `Smmu_Valid` | 1 — sCR0 прочитан и ID0/ID1 не нулевые |
| `CxHwCtrl_Raw` | `0x03D91540`; bit31 должен совпадать с `CxGdscr_PwrOn` |
| `GxGdscr_Raw` | `0x03D9100C`; bit31 PWR_ON домена GX |
| `GxMisc_Clamp` | `0x03D91508` bit0: 1 — GMEM clamp стоит (GX удержан) |
| `GmuClk_Enable` | `0x03D91098` bit0: 1 — GMU-клок включён |
| `GmuClk_ClkOff` | `0x03D91098` bit31: 1 — клок остановлен |
| `GmuGate_Ok` | 1, если `Enable==1 && ClkOff==0` |
| `GxGmuClkCbcr_Raw` | `0x03D91064`; CBCR `gpu_cc_gx_gmu_clk` (в Kona нет `gpu_cc_gx_gfx3d_clk`) |
| `GxGmuClk_Enable` | `0x03D91064` bit0: 1 — GX GMU-клок включён |
| `GxGmuClk_ClkOff` | `0x03D91064` bit31: 1 — клок остановлен |
| `GxGmuGate_Ok` | 1, если `Enable==1 && ClkOff==0` |
| `GxGate_Ok` | 1, если `GxPwrOn==1 && Clamp==0` |
| `Gpu_C_Gate_Ok` | 1, если все три gate зелёные (`GxGate_Ok`, `GmuGate_Ok`, `GxGmuGate_Ok`) |
| `Rscc_Status0_Raw` | `0x03DE0010`; bit24 — RSC ucode/SDE, bit16 — power-off done |
| `Rscc_SeqBusy_Raw` | `0x03DE0404`; 0 — sequencer idle |
| `Gmu_Cm3Sysreset_Raw` | `0x03D7E000`; 1 — CM3 в reset (холодный baseline), 0 — отпущен |
| `Gmu_FwInitResult_Raw` | `0x03D7E070`; `(v&0x1FF)==0x100` — FW boot OK |
| `Gmu_HfiStatus_Raw` | `0x03D7E600`; bit0 — HFI ready |
| `Gmu_Breadcrumb_Raw` | `0x03D73FDC`, читается только при `Sysreset==0 && FW_INIT==0` |
| `Gpu_RbbmStatus_Raw` | `0x03D00840`; 0 — валидный idle, не `0xFFFFFFFF` |
| `Gpu_SecvidTrust_Raw` | `0x03D3D000`; ненулевой/1 — secure (гипотеза) |
| `Gpu_GbifHalt_Raw` | `0x03D0F114`; 1 — halt, 0 — released |
| `Gpu_CpSqeCntl_Raw` | `0x03D02020`; 0 — SQE halt, 1 — запущен |
| `Gpu_CpSqeBaseLo/Hi` | `0x03D020C0/C4`; 0/0 до KMD |
| `StageB_Reason` / `StageC_Reason` | числовой код причины; текст — в логе (`gate closed: ...`) |
| `Snap_GuardLeft` | 1 — Guard остался 1 после снимка |
| `Snap_GuardStuck` | 1 — драйвер намеренно не сбрасывает Guard (был read/map fail) |
| `Snap_GuardRead` | 0 — значения нет (NOT_FOUND), 1 — прочитано, 2 — нечитаемо/не тот тип (трактуется как `Guard=1`) |
| `Snap_GuardValue` | прочитанное значение `Guard` (0 при `Snap_GuardRead!=1`) |
| `Smmu_GateReason` | 0 none, 1 cx_off, 2 cx_noresp, 12 gpu_cc_ahb_clock_off |

`Snap_Log` (REG_BINARY) содержит тот же текст, что дописан в
`C:\Windows\elishgpu.log`; `Snap_LogBytes` — его длина.

## 5. Guard: что делать после аварии

- `Guard=1` при Start → драйвер **не делает ни одного MMIO-чтения**, пишет
  `# elishgpu guard=1 blocked...` и возвращает Code 10
  (`STATUS_DEVICE_CONFIGURATION_ERROR`).
- `Guard` **нечитаем или имеет не тот тип** (не `NOT_FOUND`; например
  REG_SZ, обрезанный REG_DWORD, ошибка доступа) → это трактуется как
  `Guard=1`: драйвер не делает MMIO, пишет `guard_read=2` и возвращает
  Code 10. Только реально отсутствующее значение (`NOT_FOUND`) считается
  `Guard=0`.
- `Guard=1` остаётся, если: предыдущий запуск завис/упал во время чтения;
  `MmMapIoSpaceEx`/`READ_REGISTER_ULONG` дал исключение; не удалось записать
  `Guard=0`. В этих случаях `Snap_GuardStuck=1`.
- Сброс — только после разбора:
  ```
  type C:\Windows\elishgpu.log
  reg query HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /v Guard
  reg add HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /v Guard /t REG_DWORD /d 0 /f
  pnputil /restart-device ROOT\ELISHGPU\0000
  ```
  Если был hang/bugcheck — сначала `!whea`/`!analyze -v` (координатор), потом
  решать, повторять ли этот адрес. **Не сбрасывать Guard вслепую.**

## 6. Откат / снятие

1. Остановить/удалить устройство:
   ```
   pnputil /disable-device ROOT\ELISHGPU\0000
   ```
   (или `pnputil /remove-device ROOT\ELISHGPU\0000`).
2. Удалить Enum и class-ключ: запустить `elishgpu_system.cmd uninstall` через
   schtasks (как шаг 3, аргумент `uninstall`), дождаться `.done`.
3. Удалить службу и файл:
   ```
   reg delete HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /f
   del %SystemRoot%\System32\drivers\elishgpu.sys
   ```
4. По желанию удалить журнал и снимок:
   ```
   del C:\Windows\elishgpu.log
   reg delete HKLM\SYSTEM\CurrentControlSet\Services\elishgpu /f
   ```
   (последняя команда уже удаляет и `Snap`).

## 7. Ограничения и риски

- **Это наблюдатель, а не лечение GPU.** Никаких записей, сбросов, включения
  питания/клоков, загрузки GMU FW и SMMU-настроек драйвер не делает.
- **Чтение обесточенного домена может повесить шину.** Именно поэтому:
  QFPROM и CX GDSCR — первые и всегда-включённые (гипотеза для GPUCC);
  SMMU — только после CX bit31==1 **и** `gpu_cc_ahb` bit0==1/bit31==0;
  B — только после CX on; C — только после GX on + GMU clock on +
  GX GMU clock on. Любой `0xFFFFFFFF` останавливает этап.
- **Gate не является доказательством безопасности.** Если гипотеза о
  питании GPUCC неверна, даже чтение `0x03D9106C` может быть рискованным.
  Первый запуск — под kd, по одному этапу на загрузку.
- **QFPROM может не замапиться** на Windows (MmMapIoSpaceEx вернёт ошибку).
  Тогда Stage A останавливается, `Snap_StageA=0`, Guard остаётся 1; это
  безопасный отказ, но требует сброса Guard после разбора.
- **SMMU ID/статусы** трактуются по PLAN/checks; точная семантика TBU в
  этом драйвере не используется (TBU/TCU не читаются). SMMU также требует
  GCC-клоки 38/39 (`PLAN.md:208`), а gate в `checks\03` — только CX; драйвер
  добавляет к CX ещё `gpu_cc_ahb` (`0x03D91078`), но GCC-клоки отдельно не
  проверяет. Если sCR0 вернёт `0xFFFFFFFF`, ID не читаются, и это
  фиксируется как no-response.
- **Версия ядра** жёстко 26100.4343/4349. На другой сборке драйвер не
  делает MMIO и возвращает `STATUS_REVISION_MISMATCH`.
- **Нет IOCTL и нет опроса.** Один снимок на Start; после пробуждения
  устройство не перезапускается, поэтому «на пробуждении» снимка нет —
  это соответствует `OneShot`. Для нового снимка перезапустить устройство.
