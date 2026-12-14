# REPORT — bt-d3: скрипты инспекции/установки/отката для QCOM2571

Дата: 2026-11-07. Рабочий каталог: `C:\elish-pc\work\dev\bt-d3`.
Целевая машина: планшет elish, Windows 11 ARM64, Windows PowerShell 5.1.
Запуск: через `scriptblock`, файлы `.ps1` в UTF-8 с BOM.

## 1. Кратко

Сделано:

1. `bt-d3-inspect.ps1` — read-only инспекция: экземпляры `ACPI\QCOM2571`, значение `Driver`, вычисленный ключ `Control\Class\{e0cbf06c-...}\<NNNN>`, все значения `NNNN`, `NNNN\Parameters`, `Services\QcBluetooth\Parameters`, `Enum\...\{Parameters,Device Parameters,Device Parameters\Parameters,Device Parameters\WDF}`, PnP-статус BT/UR18 и сводка ключевых значений по всем копиям.
2. `bt-d3-set.ps1 -DoNotEnterD3 <0|1> [-RadioRtD2Enabled <0|1>]` — запись **только** в `Class\{e0cbf06c-...}\<NNNN>\Parameters`, с baseline-backup в `C:\elish\diag\bt-d3-backup.json`, read-back, `-WhatIf`; устройства не включает/не отключает, службу не перезапускает.
3. `bt-d3-rollback.ps1` — восстановление baseline из backup; запись только в тот же ключ класса, путь проверяется regex; backup не удаляет.
4. `README.md` — порядок эксперимента, команды, ожидаемый эффект, неизвестные, откат.
5. `REPORT.md` — этот отчёт.

Проверено локально:

* Parser PowerShell 5.1: **0 ошибок** во всех трёх `.ps1`.
* AST-проверка: нет вызовов `ssh/scp/adb/fastboot/kd/osslsigncode/pnputil/Invoke-Expression/Start-Process/Remove-Item/Set-ItemProperty`, нет `exit`.
* BOM: `EF BB BF` у всех `.ps1`.
* На локальной машине без QCOM2571 `inspect` корректно предупреждает и не падает; `set` и `rollback` отказываются работать до записи (нет устройства / нет backup).
* Синтетический backup + `-WhatIf`: план отката строится, записи нет.

Не проверено (и не могло быть проверено в этом режиме): реальная запись в HKLM на планшете, реальные значения `DoNotEnterD3`/`RadioRtD2Enabled`, PnP-статусы, фактический уход UR18 в F1. Это ограничение среды, а не «всё работает».

## 2. Файлы и хэши

| Файл | Байт | SHA-256 |
|---|---:|---|
| `bt-d3-inspect.ps1` | 31071 | `7B187AF0397FED4B17982B50D56831DF98FB89BCADB41785F01D90FEDF7521C0` |
| `bt-d3-set.ps1` | 24670 | `0754C24898BE0CB53402DD5F068C0E5B87D1524E4B9D64BA0BA380A22BF43D0C` |
| `bt-d3-rollback.ps1` | 17504 | `524CECDAD0B9C64C450CB80892F90E85AB9B697F79FAD944B4C01433A417A5E3` |
| `README.md` | 23890 | `1808DA2B37F2DF3BC7B6FCFF6EA5F4463CB3B9E99728C925C39373A58AC1F4F5` |

Строк: inspect 702, set 610, rollback 451, README 268.

## 3. Что именно делают скрипты

### 3.1. `bt-d3-inspect.ps1` (только чтение)

Порядок:

1. Печатает компьютер, версию PowerShell, признак администратора, GUID класса, ключ класса, путь backup.
2. Перечисляет `HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM2571\*`; для каждого читает `Driver`, `Service`, `DeviceDesc`, `ConfigFlags` (`Get-BtInstances`, `bt-d3-inspect.ps1:242-272`).
3. Для каждого экземпляра показывает:
   * ключ `Enum\...`;
   * `Enum\...\Parameters`;
   * `Enum\...\Device Parameters`;
   * `Enum\...\Device Parameters\Parameters`;
   * `Enum\...\Device Parameters\WDF`;
   * вычисленный `Driver`-ключ `Class\{guid}\<NNNN>` и его `Parameters`, `Device Parameters`, `WDF`.
4. Показывает все ключи класса Bluetooth (`Get-ClassKeyInfos`, `:284-313`) — чтобы поймать неверный `<NNNN>`.
5. Показывает `Services\QcBluetooth` и `Services\QcBluetooth\Parameters`.
6. Собирает PnP-статус для `ACPI\QCOM2571*`, `ACPI\QCOM2518*`, `QCA_SHB*`: `Status`, `ConfigManagerErrorCode`, текстовый вывод «ОТКЛЮЧЕНО/включено/проблема»; `CM_PROB_DISABLED=22` трактуется как «ОТКЛЮЧЕНО» (`Get-DeviceState`, `:356-...`; fallback `DEVPKEY_Device_ProblemCode`).
7. Строит сводную таблицу `DoNotEnterD3`, `RadioRtD2Enabled`, `DynamicSwitch`, `SWInBandSleepEnabled`, `ExplicitRtsWakeup`, `BaudRate`, `IsRome`, `IdleInWorkingState` и др. по всем копиям; для class-`Parameters` помечает «читается драйвером (по коду)», для `Services`/`Enum` — «копия; драйвер не читает (гипотеза)» (`:602-...`).
8. В конце интерпретирует: отсутствие `DoNotEnterD3` = эффективное 0; `RadioRtD2Enabled` отсутствует = INF-дефолт 1 (D2); печатает предлагаемые команды `set`, но не выполняет их.

Read-only подтверждено AST: в inspect нет `New-Item`, `Set-*`, `Remove-*`, `SetValue`, `pnputil`, `Start-Process`, `exit`.

### 3.2. `bt-d3-set.ps1`

Ключевые решения:

* Цель выбирается из `Enum\ACPI\QCOM2571\<inst>\Driver`; если экземпляров несколько — `-InstanceId` или фильтр по `Service=QcBluetooth` + present (`Select-BtInstance`, `bt-d3-set.ps1:158-197`).
* Путь: `$classKey + '\Parameters'`; `Get-SubKeyPath` принимает только `HKLM:\...` (`:199-203`).
* Запись — только `DoNotEnterD3` и, если указан, `RadioRtD2Enabled`, тип `DWord` (`:554`). Другие значения и другие ключи не трогаются.
* Backup сохраняется **до** записи (`:537`), baseline фиксируется один раз на пару `(key,name)`; повторные запуски сохраняют исходный baseline, а историю пишут в `history` (`:459-523`).
* `-WhatIf` — предпросмотр без записи и без создания backup (`:527-531`).
* Read-back после записи; при расхождении — throw, backup остаётся (`:560-...`).
* Устройства/служба не перезапускаются; печатается, что нужна перезагрузка или `pnputil /disable-device` + `/enable-device` BTH0 и `QCA_SHB` (`:599-606`).

Фрагмент (фактический код):

```powershell
$target = Select-BtInstance -Requested $InstanceId
$classKey = Get-DriverKeyPath -DriverValue $target.Driver
...
$paramsPath = $classKey + '\Parameters'
$subKey = Get-SubKeyPath -Path $paramsPath
...
$key = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($subKey, $true)
if (-not $key) {
    $key = [Microsoft.Win32.Registry]::LocalMachine.CreateSubKey($subKey)
}
foreach ($ch in $changes) {
    if ($ch.Same) { continue }
    $key.SetValue($ch.Name, [int]$ch.New, [Microsoft.Win32.RegistryValueKind]::DWord)
}
$key.Flush()
```

### 3.3. `bt-d3-rollback.ps1`

* Читает `C:\elish\diag\bt-d3-backup.json`, проверяет `tool`, `version`, `computer` (`Read-Backup`, `bt-d3-rollback.ps1:106-132`).
* Для каждой записи baseline проверяет путь regex:

```powershell
$script:AllowedKeyRegex =
  '^SYSTEM\\CurrentControlSet\\Control\\Class\\\{e0cbf06c-cd8b-4647-bb8a-263b43f0f974\}\\\d+\\Parameters$'
```

  Это отсекает `Services\...`, `Enum\...`, `...\Parameters\x` и любые другие ключи (`:49`, `:269`).
* Восстанавливает значение с исходным типом; если значения не было — удаляет его; если `Parameters` был создан скриптом set и опустел — удаляет **только пустой** `Parameters` (`:266-...`, `:247-...`).
* Проверяет чтением обратно, включая тип и значение (`Test-ValueEqual`, `:224-...`).
* По умолчанию очищает baseline и ставит `restoredUtc`; `-KeepBaseline` оставляет baseline для повторного отката.
* Устройства/службу не трогает; backup не удаляет.

### 3.4. Формат backup

```json
{
  "tool": "bt-d3-set",
  "version": 1,
  "computer": "ELISH",
  "createdUtc": "...",
  "updatedUtc": "...",
  "baseline": [
    {
      "hive": "HKLM",
      "key": "SYSTEM\\CurrentControlSet\\Control\\Class\\{e0cbf06c-...}\\0001\\Parameters",
      "name": "DoNotEnterD3",
      "keyExisted": true,
      "existed": true,
      "kind": "DWord",
      "value": 1,
      "capturedUtc": "..."
    }
  ],
  "history": [ { "action": "set", "changes": [ ... ] } ],
  "lastRun": { ... },
  "restoredUtc": null
}
```

`value` для DWord — число, для Binary — base64, для MultiString — массив, для QWord — строка (чтобы не терять точность в JSON).

## 4. Доказательства (ФАКТ / ГИПОТЕЗА)

### 4.1. ФАКТЫ по INF

| Утверждение | Источник |
|---|---|
| Класс Bluetooth `{e0cbf06c-cd8b-4647-bb8a-263b43f0f974}` | `data\share\drv\kona\Drivers\Bluetooth\BTFMUART\qcbtfmuart8250.inf:10` |
| Служба `QcBluetooth`, `StartType=3` | там же `:114-122` |
| Параметры пишутся как `HKR, Parameters, ...` | там же `:125-164` |
| `RadioRtD2Enabled` по умолчанию 1 | там же `:146` |
| `DynamicSwitch` по умолчанию 0 | там же `:162` |
| `SWInBandSleepEnabled` 1 | там же `:154` |
| `ExplicitRtsWakeup` 1 | там же `:140` |
| `BaudRate` 3200000 | там же `:138` |
| `IsRome` 1 | там же `:153` |
| `A2dpOffloadEnabled` 0 | там же `:163` |
| `DoNotEnterD3` в INF отсутствует | поиск по INF; в `[BTUART.AddReg]` его нет |

### 4.2. ФАКТЫ по декомпиляции `qcbtfmuart8250.c`

Файл: `data\xe\elish-bt\qcbtfmuart8250.c` (идентичная копия `data\xe\elish-windows\blobs\re\bt-decomp\qcbtfmuart8250.c`).

| Утверждение | Строки |
|---|---|
| `DoNotEnterD3` инициализируется 0 | `9998` (`local_a10 = 0`) |
| Чтение: `WdfDeviceOpenRegistryKey(..., 2, ...)` затем `"Parameters"` | `11894-11902` |
| При ошибке чтения копируется 0 | `11960` |
| Лог `DoNotEnterD3 = 0x%X` в `DriverDeviceAdd` | `13061` |
| PDO: при `DoNotEnterD3 == 0` и previous/target `>= D3` вызывается `WdfDeviceAssignS0IdleSettings`; иначе — пропуск | `33226`, `33334` |
| PDO D0Entry: `DxState=3` (D2), `IdleTimeout=0`, `IdleTimeoutType=1` (SystemManaged) | `33241-33248` |
| PDO D0Exit: `DxState=4` (D3), `IdleTimeout=0`, `IdleTimeoutType=1` | `33374-33376` |
| FDO: при `DynamicSwitch==0 && RadioRtD2Enabled!=0` → `DxState=3` (D2); иначе → `DxState=4` (D3) | `15176-15228` |
| FDO idle settings: поле `Enabled` в обеих ветках = 0 (`WdfFalse`) | `15229-15232` |
| FDO `D0Exit` при target `< D3` только шлёт `IOCTL 0x1b00cc` и не доходит до остановки target | `22740-22773` |
| FDO `D0Exit` при target `>= D3` доходит до «Serial I/O target stopped» | `22765-22777` |
| `PLUGPLAY_REGKEY_DRIVER = 2` | `work\dev\elishpcie-gpio20\winsdk\microsoft.windows.wdk.arm64.10.0.28000.2526\c\Include\10.0.28000.0\km\wdm.h:39642-39643` |

**ГИПОТЕЗА (сильная):** из этих строк следует, что фактический ключ —
`HKLM\SYSTEM\CurrentControlSet\Control\Class\{e0cbf06c-...}\<NNNN>\Parameters`.
Снимка этого ключа с планшета нет; проверка — `bt-d3-inspect.ps1`, а доказательство чтения — Procmon boot log / `DbgPrint` (см. README §4).

**ГИПОТЕЗА (цепочка):** `DoNotEnterD3=0` + `RadioRtD2Enabled=0` → FDO D3 → остановка serial-target → qcuart отпускает UR18 comp0 → F1/IDLE при выключенном экране → снимается вето `platform.DRIPS`.

### 4.3. ФАКТЫ по состоянию планшета (из прежних работ)

| Утверждение | Источник |
|---|---|
| UR18 = `ACPI\QCOM2518\12`, BTH0 = `ACPI\QCOM2571\2&daba3ff&0` | `docs\CHECKPOINT.md:300,310-311` |
| `pnputil /disable-device` на UR18 — отказ | `docs\CHECKPOINT.md:300` |
| disable BTH0 + `QCA_SHB\UART_H4_CHE\3&3953b287&0&4097` отпускает UR18 comp0/1 в F1/IDLE | `docs\CHECKPOINT.md:306,311` |
| `DoNotEnterD3=1` известен из журнала/ревизии, а не из снимка | `work\dev\sleep-ready\REPORT.md:76`; `work\deepseek\20261106-144227-audit-leftovers.answer.md:216-219`; `docs\memory\project-elish-mu-silicium.md:97` |
| В `work\runs\audit-20261106\svc-params.txt` раздела `QcBluetooth` нет | проверено `Select-String`: 0 совпадений |
| Прежний `bt-d3-test.ps1` писал service- и Enum-копии | `work\dev\sleep-ready\bt-d3-test.ps1:11-13` |
| С kd прошлые сны сбрасывались; чистый замер без kd не дал DRIPS-данных | `docs\CHECKPOINT.md:311-312,315` |
| BT-аудио/HID в проекте не подтверждены; A2DP-offload выключен | `work\deepseek\20261106-211521-bt-idle.answer.md:94`; INF `:163` |
| У BTH0 `_PRW={0,0}`; пробуждение по BT маловероятно | `work\deepseek\20261106-211521-bt-idle.answer.md:79` |

## 5. Гипотезы и способы проверки

1. **Какой ключ читает драйвер.**
   * ГИПОТЕЗА: `Class\{e0cbf06c-...}\<NNNN>\Parameters\DoNotEnterD3`.
   * Проверка A: Procmon boot log, фильтр `Path contains DoNotEnterD3`; ожидаем путь `...\Class\{guid}\<NNNN>\Parameters\DoNotEnterD3`.
   * Проверка B: `DbgPrint`/DebugView: строка `DoNotEnterD3 = 0x%X` из `DriverDeviceAdd` (`qcbtfmuart8250.c:13061`).
   * Проверка C (косвенная): записать 0, перезагрузиться, смотреть `!fxdevice`/сон; но отрицательный результат не отделяет «не тот ключ» от «не та цепочка».

2. **Достаточно ли D3, чтобы отпустить UART.**
   * ГИПОТЕЗА: да, потому что `FdoDevD0Exit` при `>= D3` останавливает serial-target (`:22765-22777`).
   * Проверка: `!fxdevice` для UR18 comp0 (`curF=F1`, `Active/Idle=IDLE`), `RefCount` состояния 2 без бита UR18, `FXAVAIL(2,1)`; плюс sleepstudy без kd.

3. **Текущее значение `DoNotEnterD3`.**
   * ГИПОТЕЗА: 1 (по журналу), но снимка нет.
   * Проверка: `bt-d3-inspect.ps1` — покажет наличие/значение в class-`Parameters` и в «неправильных» копиях.

4. **Семантика `DoNotEnterD3`.**
   * Из кода: при 0 и переходе из/в D3 PDO получает S0-idle настройки (D2 в D0Entry, D3 в D0Exit); при 1 эти вызовы пропускаются. Это **не** очевидный «флаг D3», поэтому ожидание эффекта — гипотеза, а не гарантия.
   * **Сомнение по `RadioRtD2Enabled`:** в `FdoSetIdleSettings` поле `Enabled` в обеих ветках равно `0` (`WdfFalse`, `qcbtfmuart8250.c:15229-15232`). Возможно, FDO S0-idle вообще выключен, и `RadioRtD2Enabled=0` меняет только неиспользуемый `DxState`. Тогда вариант B — no-op; это проверяется экспериментом.

5. **Поведение BT.**
   * ГИПОТЕЗА: при D3 BT может потерять соединение/профиль; HID/аудио в сне/после простоя могут не работать; пробуждение по BT невозможно из-за `_PRW={0,0}`.

## 6. Проверки, выполненные локально

### 6.1. Синтаксис Parser 5.1

```text
PowerShell: 5.1.26100.9711
bt-d3-inspect.ps1: PARSE OK (0 errors)
bt-d3-set.ps1:     PARSE OK (0 errors)
bt-d3-rollback.ps1: PARSE OK (0 errors)
```

Команда:

```powershell
$tokens = $null; $errors = $null
[void][System.Management.Automation.Language.Parser]::ParseFile($path, [ref]$tokens, [ref]$errors)
$errors.Count
```

### 6.2. BOM

```text
bt-d3-inspect.ps1: EF BB BF
bt-d3-set.ps1:     EF BB BF
bt-d3-rollback.ps1: EF BB BF
```

### 6.3. AST-проверка запрещённых команд

Проверено: в трёх скриптах нет CommandAst с именами
`ssh`, `scp`, `adb`, `fastboot`, `kd`, `osslsigncode`, `pnputil`,
`Invoke-Expression`, `Start-Process`, `Remove-Item`, `Set-ItemProperty`,
`New-ItemProperty`; нет `exit`.

`pnputil` встречается только внутри строк `Write-Host` (подсказки человеку), не как команда.

### 6.4. Smoke-тесты на локальной машине без QCOM2571

```text
inspect -NoPnp:
  ПРЕДУПРЕЖДЕНИЕ: Экземпляры ACPI\QCOM2571 не найдены...
  ... Конец bt-d3-inspect (ничего не изменено)

set -DoNotEnterD3 0 -RadioRtD2Enabled 0 -WhatIf:
  THREW: Экземпляры ACPI\QCOM2571 не найдены. Скрипт запущен не на планшете...

rollback -WhatIf (нет backup):
  THREW: Backup не найден: C:\elish\diag\bt-d3-backup.json...
```

`inspect` без `-NoPnp`:
```text
Get-PnpDevice: Отказано в доступе
Get-CimInstance: Отказано в доступе
```
Это ограничение sandbox локальной машины; скрипт корректно ловит и продолжает. На планшете под администратором эти вызовы должны работать.

### 6.5. Синтетический backup + `-WhatIf`

Создан временный JSON с baseline `DoNotEnterD3=1` для `...\Class\{guid}\0001\Parameters`; запущен `rollback -BackupPath <временный> -WhatIf`:

```text
Baseline: 1 записей
WhatIf: Выполнение операции "восстановить 1 значений из baseline"...
WhatIf/отмена: в реестр ничего не записано, backup не изменён.
```

Это проверяет разбор JSON, форму baseline, построение плана и защиту `-WhatIf`. Временные файлы после проверки удалены.

### 6.6. Function-level проверки (без записи в реестр)

* `Show-KeySnapshot` / `Get-KeySnapshot` / `Get-ClassKeyInfos` вызваны на реальном локальном ключе
  `HKLM:\SYSTEM\CurrentControlSet\Control\Class\{e0cbf06c-...}\0000`:
  значения `DriverDate`, `DriverDesc`, `InfPath`, `IncludedInfs` и др. выведены с типами;
  `Get-ClassKeyInfos` вернул 6 ключей. Ошибок нет.
* Backup round-trip: `New-Backup` → `Save-Backup` → `Read-Backup` (временный файл в рабочем каталоге):
  `baseline.Count=1`, `name=DoNotEnterD3`, `value=1`, `history.Count=1`. Временный файл удалён.
* `Test-SameDword`: `(1,1)=True`, `(1,0)=False`.
* `Convert-JsonToRegValue`: DWord → `Int32 1`; Binary base64 → `01 02 03`; MultiString → `a,b`.
* `Test-ValueEqual`: DWord и Binary — `True`.

### 6.7. Что не проверялось

* Реальная запись `SetValue` в `Control\Class\...` на планшете.
* Реальный read-back после записи.
* Реальный откат на планшете.
* Реальные значения `DoNotEnterD3`/`RadioRtD2Enabled` (нужен `inspect` на планшете).
* PnP-статусы `CM_PROB_DISABLED=22` на планшете.
* Поведение драйвера ARM64 на планшете (только код/INF).

## 7. Diff: старый `bt-d3-test.ps1` → новый набор

| Аспект | Старый `work\dev\sleep-ready\bt-d3-test.ps1` | Новый |
|---|---|---|
| Ключи записи | `Services\QcBluetooth\Parameters` + `Enum\...\Parameters` (+ иногда `Device Parameters\Parameters`) | только `Control\Class\{e0cbf06c-...}\<NNNN>\Parameters` |
| Аргументы | `-Value 0|1`, `-Apply` (по умолчанию dry-run) | `-DoNotEnterD3 0|1`, опционально `-RadioRtD2Enabled 0|1`; по умолчанию запись, `-WhatIf` для предпросмотра |
| Backup | `C:\elish\pkg\backup-sleepready\<ts>\state.json` | `C:\elish\diag\bt-d3-backup.json` (baseline + history) |
| Устройства | не трогал | не трогает (явно) |
| Служба | не трогал | не трогает (явно) |
| Завершение | `exit 0/1` | без `exit` (важно для scriptblock) |
| Инспекция | нет | `bt-d3-inspect.ps1` |
| Откат | отдельный `work\dev\sleep-ready\rollback.ps1` под старый backup | `bt-d3-rollback.ps1` под новый backup |

Фактический старый код, подтверждающий неверные копии: `work\dev\sleep-ready\bt-d3-test.ps1:11-13` (service/device), `:193-233` (targets).

## 8. Ограничения и соблюдение запретов

* В этом режиме не было доступа к планшету: не запускались `ssh/scp/adb/fastboot/kd`, не писалось в `C:\kd\in.txt`, не использовались `secrets/`, не выполнялась подпись `osslsigncode`, не устанавливались пакеты, не использовался веб.
* Все файлы созданы только в `C:\elish-pc\work\dev\bt-d3`. Вне этого каталога ничего не создавалось/не изменялось/не удалялось.
* Скрипты **по заданию** будут писать в HKLM и `C:\elish\diag` при запуске на планшете; локально они этого не делали.
* Проверка синтаксиса — Parser 5.1; это не заменяет прогон на ARM64.
* Локальная машина без QCOM2571, поэтому положительный путь `set`/`rollback` проверен только статически и на синтетическом backup.
* `inspect` не подтверждает, что драйвер читает именно этот ключ; это сильная гипотеза из кода. Способ проверки — Procmon boot log / `DbgPrint` (README §4).
* `DoNotEnterD3` в коде — гейт `WdfDeviceAssignS0IdleSettings`, а не «флаг D3»; ожидаемый эффект цепочки — гипотеза.

## 9. Что делать на планшете (кратко)

1. `bt-d3-inspect.ps1` → сохранить вывод; проверить `<NNNN>`, `DoNotEnterD3`, `RadioRtD2Enabled`, статус BTH0/`QCA_SHB`/UR18.
2. `bt-d3-set.ps1 -DoNotEnterD3 0 -RadioRtD2Enabled 0 -WhatIf` → затем без `-WhatIf`.
   * Если `DoNotEnterD3` уже отсутствует/0, вариант только с `DoNotEnterD3=0` — likely no-op; следующий рычаг — `RadioRtD2Enabled=0` (но см. сомнение про `Enabled=0` в §5).
3. Перезагрузка **или** disable/enable BTH0 + `QCA_SHB\UART_H4_CHE` (порядок в README §6).
4. Замер: display off, `powercfg /sleepstudy`; при наличии kd — `!fxdevice` для UR18 comp0 (F1/IDLE, снятый бит состояния 2).
5. `bt-d3-rollback.ps1` → перезагрузка/disable-enable.

Подробности — в `README.md`.
