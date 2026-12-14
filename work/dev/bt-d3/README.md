# bt-d3: эксперимент DoNotEnterD3 / RadioRtD2Enabled для QCOM2571

Рабочий каталог: `C:\elish-pc\work\dev\bt-d3`.
Целевая машина: планшет elish, Windows 11 ARM64, Windows PowerShell 5.1, запуск от администратора.
Скрипты можно запускать как файлом, так и через `scriptblock` (так они и проверялись).

## 0. Что лежит в каталоге

| Файл | Назначение | Пишет? |
|---|---|---|
| `bt-d3-inspect.ps1` | только чтение: экземпляр QCOM2571, его `Driver`/`<NNNN>`, все значения класса, `Parameters`, `Services\QcBluetooth`, `Enum\...\Device Parameters`, PnP-статус BT/UR18 | нет |
| `bt-d3-set.ps1` | запись `DoNotEnterD3` (обязательно) и `RadioRtD2Enabled` (опционально) **только** в `Control\Class\{e0cbf06c-...}\<NNNN>\Parameters`; backup в `C:\elish\diag\bt-d3-backup.json`; read-back | да, только этот ключ + backup |
| `bt-d3-rollback.ps1` | восстановление baseline из backup; запись только в тот же ключ класса | да, только этот ключ + backup |
| `README.md` | этот файл | — |
| `REPORT.md` | отчёт разработчика: что сделано, доказательства, ограничения | — |

Скрипты **не** включают/не отключают устройства, **не** перезапускают службу `QcBluetooth`, **не** перезагружают систему и **не** вызывают `pnputil`. Команды `pnputil` в README/выводе скриптов — только текст для человека.

## 1. Короткая картина и главная гипотеза

**ФАКТ (по декомпиляции и INF):**

* BTH0 (`ACPI\QCOM2571\...`) обслуживает `qcbtfmuart8250.sys`, служба `QcBluetooth` (`data\share\drv\kona\Drivers\Bluetooth\BTFMUART\qcbtfmuart8250.inf:114-122`).
* INF пишет параметры через `HKR, Parameters, ...` (`qcbtfmuart8250.inf:125-164`); `DoNotEnterD3` в INF **нет**, `RadioRtD2Enabled` по умолчанию **1** (`:146`).
* В драйвере `DoNotEnterD3` читается так: `WdfDeviceOpenRegistryKey(Device, 2 /*PLUGPLAY_REGKEY_DRIVER*/, KEY_READ, ...)`, затем подключа `Parameters` (`data\xe\elish-bt\qcbtfmuart8250.c:11894-11902`; константа 2 — `wdm.h:39642-39643`).
* Если значение не прочитано, `DoNotEnterD3` остаётся **0** (`qcbtfmuart8250.c:9998`, `:11960`).
* `DoNotEnterD3` — гейт вызова `WdfDeviceAssignS0IdleSettings` для PDO: при `!= 0` вызов пропускается (`:33226`, `:33334`).
* `RadioRtD2Enabled` выбирает политику FDO: `!= 0` → D2, `0` → D3 (`:15176-15228`).
* FDO `FdoDevD0Exit` при целевом состоянии **< D3** только шлёт `IOCTL 0x1b00cc` (гашение клоков) и не останавливает serial-target; при **>= D3** доходит до остановки (`:22765-22777`).

**ГИПОТЕЗА (сильная, но не подтверждённая снимком с планшета):**
драйвер читает `DoNotEnterD3` именно из
`HKLM\SYSTEM\CurrentControlSet\Control\Class\{e0cbf06c-cd8b-4647-bb8a-263b43f0f974}\<NNNN>\Parameters`,
где `<NNNN>` — второе поле значения `Driver` в
`HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM2571\<instance>`.
Прежний `work\dev\sleep-ready\bt-d3-test.ps1` писал `Services\QcBluetooth\Parameters` и `Enum\...\Parameters`; по коду это, вероятно, **не те копии**.

**ФАКТ (журнал/ревизия, не снимок):** `DoNotEnterD3=1` упоминается в `work\dev\sleep-ready\REPORT.md:76`, `work\deepseek\20261106-144227-audit-leftovers.answer.md:216-219`, `docs\memory\project-elish-mu-silicium.md:97`. В снимке `work\runs\audit-20261106\svc-params.txt` раздела `QcBluetooth` нет. Поэтому первый шаг — `bt-d3-inspect.ps1`.

**ФАКТ:** BT-устройства сейчас могут быть отключены: `docs\CHECKPOINT.md:306,311` (disable BTH0 и `QCA_SHB\UART_H4_CHE` отпускает UR18 в F1/IDLE). Если BT отключён, после установки значений его нужно включить (или перезагрузиться).

## 2. Безопасность

1. Сначала **только чтение**: `bt-d3-inspect.ps1`, сохраните вывод.
2. `bt-d3-set.ps1` делает backup **до** записи. Backup: `C:\elish\diag\bt-d3-backup.json`. Не удаляйте его до конца эксперимента.
3. Скрипт пишет только `DoNotEnterD3` и (если указан) `RadioRtD2Enabled`; остальные значения не трогает.
4. Не запускайте `pnputil /disable-device` на UR18 (`ACPI\QCOM2518\12`): по `docs\CHECKPOINT.md:300` это отказ, устройство не отключается.
5. Не правьте INF, не добавляйте `IdleTimeout`, не пишите в `Services\QcBluetooth\Parameters` и `Enum\...\Parameters` «для симметрии»: драйвер читает class-ключ (гипотеза из кода), а лишние копии только запутают откат.
6. Если BT нужен для работы — держите под рукой `bt-d3-rollback.ps1` и готовность перезагрузиться.
7. Один эксперимент — одно изменение. Сначала `DoNotEnterD3=0`, затем (если не помогло) `+RadioRtD2Enabled=0`. Иначе не будет видно, что именно сработало.

## 3. Подготовка

Скопируйте три `.ps1` в `C:\elish\diag\bt-d3\` (или запускайте из `C:\elish-pc\work\dev\bt-d3\`, если он доступен на планшете). Файлы должны быть **UTF-8 с BOM**; в поставке они уже такие.

```powershell
New-Item -ItemType Directory -Force C:\elish\diag | Out-Null
```

Запуск через `scriptblock` (рекомендуемый, так проверялось):

```powershell
$dir = 'C:\elish\diag\bt-d3'

# Инспекция
$code = Get-Content -Raw -Encoding UTF8 "$dir\bt-d3-inspect.ps1"
& ([scriptblock]::Create($code))
```

Если PowerShell ругается на политику выполнения, используйте именно `scriptblock`-форму выше: она не требует `-ExecutionPolicy Bypass` для файла.

## 4. Шаг 1: инспекция (ничего не меняет)

```powershell
$dir = 'C:\elish\diag\bt-d3'
$code = Get-Content -Raw -Encoding UTF8 "$dir\bt-d3-inspect.ps1"
& ([scriptblock]::Create($code)) *>&1 | Tee-Object -FilePath C:\elish\diag\bt-d3-inspect-before.txt
```

Что проверить в выводе:

1. **Экземпляр** `ACPI\QCOM2571\...` и его `Driver` = `{e0cbf06c-cd8b-4647-bb8a-263b43f0f974}\<NNNN>`.
2. **Ключ драйвера**: `HKLM:\SYSTEM\CurrentControlSet\Control\Class\{e0cbf06c-...}\<NNNN>` и его `Parameters`.
3. Есть ли в `Parameters`:
   * `DoNotEnterD3` (и какое значение/тип);
   * `RadioRtD2Enabled` (по INF должно быть 1, если значение не переопределяли);
   * `DynamicSwitch` (по INF 0);
   * `BaudRate`, `SWInBandSleepEnabled`, `ExplicitRtsWakeup`, `IsRome` — для контроля, что вы смотрите на живой ключ.
4. **Статус PnP**: BTH0, дочерний `QCA_SHB\UART_H4_CHE\...`, UR18 `ACPI\QCOM2518\...`. `CM_PROB_DISABLED=22` = устройство отключено. Если BT отключён, это ожидаемо после прошлого эксперимента.
5. **Сводная таблица**: `DoNotEnterD3` в class-ключе помечен «читается драйвером (по коду)»; копии в `Services`/`Enum` — «копия; драйвер не читает (гипотеза)». Если `DoNotEnterD3=1` есть только в `Services`/`Enum`, это объясняет, почему прежний скрипт мог быть no-op.

### Как проверить гипотезу о ключе (если хочется доказать, а не поверить коду)

Способ 1 (предпочтительный, без kd): **Process Monitor, boot logging**. Включите boot log, фильтр `Path contains DoNotEnterD3` (или `Operation is RegQueryValue` + `Path contains QCOM2571`). Если при старте драйвера виден запрос к
`HKLM\SYSTEM\CurrentControlSet\Control\Class\{e0cbf06c-...}\<NNNN>\Parameters\DoNotEnterD3`,
гипотеза подтверждена. Если запрос идёт только к `Services\QcBluetooth\Parameters` — гипотеза неверна, и `bt-d3-set.ps1` надо переделать.

Способ 2 (если есть kd/DebugView): драйвер логирует `DoNotEnterD3 = 0x%X` в `-DriverDeviceAdd registry` (`qcbtfmuart8250.c:13061`). При включённом `DbgPrint` это видно в отладочном выводе. Значение в логе должно совпасть с тем, что вы записали.

Способ 3 (косвенный): записать `DoNotEnterD3=0`, перезагрузиться, проверить снимок `!fxdevice`/сон. Если UR18 остался F0 — это **не** доказывает, что ключ не тот: может не сработать цепочка D2/D3 → UART. Поэтому для разделения причин нужен способ 1 или 2.

## 5. Шаг 2: установка значений

### Вариант A (минимальный): только `DoNotEnterD3=0`

Сначала предпросмотр (ничего не пишет, backup не создаёт):

```powershell
$dir = 'C:\elish\diag\bt-d3'
$code = Get-Content -Raw -Encoding UTF8 "$dir\bt-d3-set.ps1"
& ([scriptblock]::Create($code)) -DoNotEnterD3 0 -WhatIf
```

Запись:

```powershell
& ([scriptblock]::Create($code)) -DoNotEnterD3 0
```

Если `DoNotEnterD3` в ключе **отсутствует**, инспекция покажет «эффективное значение 0». Тогда вариант A, скорее всего, ничего не изменит (скрипт всё равно создаст явное значение 0 — это нормально, backup сохранит «значения не было»). В этом случае переходите к варианту B.

### Вариант B (дополнительный, менее надёжный): `DoNotEnterD3=0` + `RadioRtD2Enabled=0`

```powershell
& ([scriptblock]::Create($code)) -DoNotEnterD3 0 -RadioRtD2Enabled 0 -WhatIf
& ([scriptblock]::Create($code)) -DoNotEnterD3 0 -RadioRtD2Enabled 0
```

Почему оба:

* `DoNotEnterD3=0` разрешает PDO назначить S0-idle настройки при переходе из/в D3;
* `RadioRtD2Enabled=0` меняет `DxState` FDO с D2 на D3 (`qcbtfmuart8250.c:15176-15228`);
* по коду только D3 останавливает serial-target (`:22765-22777`), D2 — только гасит клоки.
* **Но:** в тех же FDO-настройках `Enabled=0` (`WdfFalse`, `:15229-15232`), поэтому FDO S0-idle может быть вообще выключен, и `RadioRtD2Enabled` будет no-op. Это главная неопределённость варианта B.

Скрипт печатает точный ключ, старые/новые значения и backup. Если запрошенное значение уже стоит, он пишет «без изменений» и backup не пересоздаёт.

## 6. Шаг 3: применить (перезагрузка или disable/enable)

Драйвер читает `DoNotEnterD3`/`RadioRtD2Enabled` в `DriverDeviceAdd`, то есть при загрузке драйвера. `Restart-Service QcBluetooth` этого не гарантирует.

### Вариант 1 (чистый): перезагрузка

```powershell
shutdown /r /t 0
```

После загрузки проверьте, что BT-устройства включены (инспекция, `CM_PROB_DISABLED` не должно быть). Если они были отключены — включите (см. ниже).

### Вариант 2: disable/enable BTH0 и дочернего QCA_SHB

Сначала выключить дочерний, потом BTH0:

```powershell
pnputil /disable-device "QCA_SHB\UART_H4_CHE\3&3953b287&0&4097"
pnputil /disable-device "ACPI\QCOM2571\2&daba3ff&0"
```

Затем включить BTH0, потом дочерний (если он не появился сам):

```powershell
pnputil /enable-device "ACPI\QCOM2571\2&daba3ff&0"
pnputil /enable-device "QCA_SHB\UART_H4_CHE\3&3953b287&0&4097"
```

`InstanceId` дочернего может отличаться после переустановки/переэнумерации — берите актуальный из `bt-d3-inspect.ps1` (раздел PnP-статус). Если BT уже включён и вы не хотите перезагружаться, можно сделать disable/enable только BTH0; дочерний обычно пересоздаётся. Если дочерний не появился — перезагрузка.

**Не** запускайте `pnputil /disable-device` на UR18: это отказ (`docs\CHECKPOINT.md:300`).

## 7. Шаг 4: замер сна

1. Включите BT, убедитесь, что BTH0 и `QCA_SHB\UART_H4_CHE` в состоянии OK (инспекция).
2. Выключите экран, оставьте планшет в покое 5–15 минут (для сравнения с прошлым замером — те же условия).
3. Снимите отчёт:

```powershell
powercfg /sleepstudy /output C:\elish\diag\sleepstudy-bt-d3.html
```

4. Если используется kd (эти скрипты его не запускают): в снимке `!fxdevice` для `\_SB.UR18` (`ACPI\QCOM2518\12`) смотрите компонент 0:
   * ожидаем `curF = F1`, `Active/Idle = IDLE`;
   * `RefCount` состояния 2 — без бита, который держал UR18 (в прошлых замерах `0x40000001` → ожидаем `0x40000000`);
   * платформенное состояние `platform.DRIPS` должно стать доступным (`FXAVAIL(2,1)`), а не «вето».

**ФАКТ:** без kd прошлый чистый замер 8,5 мин не дал DRIPS-данных (`docs\CHECKPOINT.md:311`: `HasTraceSessionData=false`, AOSS=0), а с kd были сбросы/зависания (`:312,315`). Поэтому «сон» меряйте без kd (sleepstudy/батарея), а `!fxdevice` — отдельным коротким прогоном, если он вообще нужен.

## 8. Шаг 5: откат

Предпросмотр:

```powershell
$dir = 'C:\elish\diag\bt-d3'
$code = Get-Content -Raw -Encoding UTF8 "$dir\bt-d3-rollback.ps1"
& ([scriptblock]::Create($code)) -WhatIf
```

Откат:

```powershell
& ([scriptblock]::Create($code))
```

Скрипт восстанавливает baseline из `C:\elish\diag\bt-d3-backup.json`, проверяет чтением обратно и очищает baseline (следующий `set` начнёт новый цикл). Если нужен повторный откат без нового `set`, используйте `-KeepBaseline`.

После отката — перезагрузка или disable/enable BTH0 + QCA_SHB, иначе драйвер продолжит работать со старыми значениями.

## 9. Ожидаемый эффект и чего мы не знаем

### Ожидаем (ГИПОТЕЗА, цепочка)

`DoNotEnterD3=0` + `RadioRtD2Enabled=0` → FDO уходит в D3 при простое → `FdoDevD0Exit` останавливает serial-target → qcuart отпускает компонент 0 UR18 → UR18 в F1/IDLE при выключенном экране → снимается вето `platform.DRIPS`.

### Не знаем / может не сработать

* **Главное:** действительно ли драйвер читает class-ключ `<NNNN>\Parameters` (сильная гипотеза из кода, снимка с планшета нет). Проверка — Procmon boot log / `DbgPrint` (см. §4).
* Если `DoNotEnterD3` уже отсутствует/0, вариант A — no-op; эффект может дать только `RadioRtD2Enabled=0`.
* **Важно:** в `FdoSetIdleSettings` поле `Enabled` в обеих ветках читается как `0` (`WdfFalse`, `qcbtfmuart8250.c:15229-15232`). Возможно, FDO вообще не уходит в S0-idle, и `RadioRtD2Enabled=0` меняет только `DxState` неиспользуемой конфигурации. Тогда вариант B не даст эффекта. Это надо проверить экспериментом; более прямой рычаг — `DoNotEnterD3` для PDO.
* Семантика `DoNotEnterD3` в коде неочевидна: при 0 PDO получает настройки с `DxState=D2` в `D0Entry` и `D3` в `D0Exit`; при 1 вызовы пропускаются. Это может означать не то, что подсказывает имя. Поэтому эксперимент, а не «гарантия».
* D2 может не отпускать UART (по коду D2 только гасит клоки, target не останавливает). Если после `DoNotEnterD3=0` UR18 всё ещё F0 — попробуйте `RadioRtD2Enabled=0`.
* BT при уходе в D3 может потерять соединение/профиль; входящие HID/аудио могут не работать. `_PRW={0,0}` у BTH0 (`work\deepseek\20261106-211521-bt-idle.answer.md:79`) означает, что пробуждение по BT, скорее всего, невозможно.
* A2DP-offload в INF выключен (`:163`); BT-аудио/HID в проекте не подтверждены (`work\deepseek\20261106-211521-bt-idle.answer.md:94`).
* Другой держатель DRIPS: после отключения BT в прошлом замерe оставался ещё один (`docs\CHECKPOINT.md:306`). Если UR18 уйдёт в F1, а DRIPS не появится — ищите другого держателя, а не крутите BT дальше.
* Значение читается только при `DriverDeviceAdd`; без перезагрузки/disable-enable изменения не применятся.

## 10. Таблица значений

| Значение | Где | Смысл (по коду/INF) | Источник |
|---|---|---|---|
| `DoNotEnterD3` | `Class\{e0cbf06c-...}\<NNNN>\Parameters` | 0 — разрешить `WdfDeviceAssignS0IdleSettings` для PDO; !=0 — пропустить | `qcbtfmuart8250.c:11894-11902`, `:33226`, `:33334` |
| `RadioRtD2Enabled` | там же | 1 — FDO `DxState=D2`; 0 — `DxState=D3`; в обеих ветках `Enabled=0` (`WdfFalse`) — FDO S0-idle может быть выключен | `qcbtfmuart8250.c:15176-15232`; INF `:146` (1) |
| `DynamicSwitch` | там же | по INF 0; при 0 и `RadioRtD2Enabled!=0` FDO выбирает D2 | INF `:162`; код `:15176` |
| `SWInBandSleepEnabled` | там же | по INF 1; влияет на SW-in-band путь | INF `:154` |
| `ExplicitRtsWakeup` | там же | по INF 1 (в ревизии проекта ставили 0) | INF `:140`; `docs\memory\project-elish-mu-silicium.md:97` |
| `BaudRate` | там же | по INF 3200000; в проекте 3000000 | INF `:138`; memory `:97` |
| `IsRome` | там же | по INF 1 | INF `:153` |
| `IdleInWorkingState` | `Enum\...\Device Parameters\WDF` | WDF-политика; смотреть, не запрещает ли idle | WDF-ключ устройства |

`DoNotEnterD3` в `Services\QcBluetooth\Parameters` и `Enum\...\Parameters` — **не** то, что читает драйвер (гипотеза из кода). Не пишите туда.

## 11. Чего не делать

* Не добавлять `IdleTimeout`/`DeviceIdlePolicy` — их в этой паре никто не читает (`work\deepseek\20261106-211521-bt-idle.answer.md:47-51`).
* Не править INF ради idle: эффект даёт только значение в class-ключе (и то под вопросом).
* Не отключать UR18 через `pnputil` — отказ.
* Не трогать `_DEP`/`_PR0`/`_PR3` в ACPI.
* Не переустанавливать `qcuart`/`qcbtfmuart`: в DriverStore может быть пропатченная копия.
* Не запускать `kd` и не писать в `C:\kd\in.txt` в рамках этого эксперимента, если на планшете нет отдельного разрешения: с kd прошлые сны сбрасывались (`docs\CHECKPOINT.md:312,315`).

## 12. Быстрый troubleshooting

| Симптом | Что проверить |
|---|---|
| «Экземпляры ACPI\QCOM2571 не найдены» | запущено ли на планшете; `Get-PnpDevice -Class Bluetooth`; не отключён ли BTH0 |
| «Ключ драйвера не существует» | значение `Driver` в Enum; все ключи класса в инспекции; возможно, устройство в ghost-состоянии |
| «Нужен запуск от администратора» | запустить PowerShell от имени администратора |
| «Backup сделан на другом компьютере» | не переносить backup между машинами; переименовать/удалить файл вручную (это единственный случай, когда backup надо убрать) |
| Read-back не совпал | ACL/антивирус; посмотреть ключ инспекцией; backup остался, откат возможен |
| UR18 всё ещё F0 после перезагрузки | BT включён? `RadioRtD2Enabled=0` реально в ключе? `DoNotEnterD3=0`? сработал ли драйвер (DriverDeviceAdd)? другой держатель DRIPS? |
| BT пропал после D3 | это ожидаемый риск; `bt-d3-rollback.ps1` + перезагрузка/disable-enable |

## 13. Ссылки на доказательства

* `data\share\drv\kona\Drivers\Bluetooth\BTFMUART\qcbtfmuart8250.inf:10,114-146,153-163`
* `data\xe\elish-bt\qcbtfmuart8250.c:9998,11894-11902,11960,13061,15176-15228,22740-22777,33226,33334`
* `work\dev\elishpcie-gpio20\winsdk\...\wdm.h:39642-39643` (`PLUGPLAY_REGKEY_DRIVER=2`)
* `work\deepseek\20261106-211521-bt-idle.answer.md:35-45,59,65-71`
* `docs\CHECKPOINT.md:300,306,310-312,315`
* `work\dev\sleep-ready\REPORT.md:76`; `work\deepseek\20261106-144227-audit-leftovers.answer.md:216-219`; `docs\memory\project-elish-mu-silicium.md:97`
