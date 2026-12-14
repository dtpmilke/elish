# sleep-ready — отчёт

**Дата:** 2026-11-06  
**Рабочая папка:** `C:\elish-pc\work\dev\sleep-ready`  
**Режим:** только написание/проверка на ПК. На планшете ничего не запускалось; `ssh/scp/adb/fastboot/kd`, `C:\kd\in.txt`, `secrets\` и подпись не использовались.  
**Запреты соблюдены:** BCD, драйверы и qcpep не менялись; за пределы рабочей папки ничего не писалось.

---

## 1. Короткий вывод

1. Написаны пять PowerShell 5.1-скриптов: `power-sleep-on.ps1`, `tasks-sleep-friendly.ps1`, `bt-d3-test.ps1`, `sleep-snapshot.ps1`, `rollback.ps1`. Все — UTF-8 с BOM, self-contained, без внешних модулей.
2. `power-sleep-on.ps1` ставит `VIDEOIDLE=120/60 c`, `STANDBYIDLE=300/300 c`, `HIBERNATEIDLE=0/0`, `HYBRIDSLEEP=0/0`, `RTCWAKE=0/0`, сохраняет старые значения и проверяет read-back. Известный источник сброса — служба `elishlink` (`elishlink.c:628-630`); без её отключения скрипт честно завершается кодом 2 и пишет, что значения не переживут перезагрузку. Для гарантии есть явный `-DisableElishlink` (обратимо, state.json).
3. `tasks-sleep-friendly.ps1` по умолчанию **только проверяет** три задачи и печатает, что/когда они запускают и мешают ли сну. Ничего не удаляет. Единственное изменение — отключение `\elish-gpu-wd` по явному `-Apply -DisableGpuWatchdog` и только при отсутствии `C:\elish\gpu\armed`.
4. `bt-d3-test.ps1` переключает `DoNotEnterD3` (0/1) в service- и device-копиях `QcBluetooth`, делает бэкап/read-back и **не перезапускает устройства**; после записи требует перезагрузку.
5. `sleep-snapshot.ps1` — read-only снимок в одну папку: `powercfg /a`, `/requests`, `/sleepstudy`, Kernel-Power 506/507, `nvtbb.log`, `elishsleepst Sleep_*`, события qcwlan/BT, активные ETW, BCD. `rollback.ps1` откатывает любой из трёх изменяющих скриптов по `state.json`.

**Главный риск:** `VIDEOIDLE>0` может погасить экран, а Modern Standby без драйверов пробуждения может его не вернуть — это прямо записано в `elishlink.c:627`. Первый прогон — при живом SSH и заряженной батарее.

---

## 2. Что прочитано (ФАКТ)

| Источник | Что взято | Строки |
|---|---|---|
| `C:\elish-pc\work\deepseek\20261106-144227-audit-leftovers.answer.md` | ревизия: LPM/PEP, «никогда не спать», задачи, BT D3, грабли | 8–12, 88–105, 141–148, 206–219, 248–249, 269 |
| `C:\elish-pc\work\runs\audit-20261106\power-scheme-current.txt` | текущие значения схемы | 45–83, 140–149 |
| `C:\elish-pc\work\runs\audit-20261106\tasks.txt` | три задачи и их действия | 1–3 |
| `C:\elish-pc\work\runs\audit-20261106\bcd.txt` | `testsigning`, `debug`, kd-запись | 24–36, 58 |
| `C:\elish-pc\work\runs\audit-20261106\svc-params.txt` | параметры qc*/elish*; **QcBluetooth в снимке отсутствует** | — (пробел снимка; audit:78,263) |
| `C:\elish-pc\work\runs\audit-20261106\drivers.csv` | `QcBluetooth` Running, образ `qcbtfmuart8250.sys` | 188 |
| `C:\elish-pc\data\share\drv\kona\Drivers\Bluetooth\BTFMUART\qcbtfmuart8250.inf` | service `QcBluetooth`; `HKR, Parameters, ...` — ключ устройства | 84–86, 114–120, 125–164 |
| `C:\elish-pc\data\share\src\elishlink\elishlink.c` | `Diag()` при старте ставит timeout=0; комментарий про экран | 627–630, 655 |
| `C:\elish-pc\data\xe\elish-gpu\deploy\install-watchdog.ps1` | разово ставит monitor/standby=0; задачу ставит только gpu-wd | 5–10 |
| `C:\elish-pc\data\xe\elish-gpu\deploy\gpu-watchdog.ps1` | 10 мин по 10 с, QCDX Start=4, armed → disable + reboot | 8–23 |
| `C:\elish-pc\data\xe\elish-release\elish-drivers-1.1\wifi\wifi-retry.ps1` | до 20 попыток, settle 90 с, `elishpcie Mode 0x1000` | 34–46 |
| `C:\elish-pc\work\dev\pack1\pack-install.ps1` | стиль: `-Apply`/DRY-RUN, state.json, read-back, registry flush, `Write-VolumeCache` | 14–17, 100–116, 166–172 |
| `C:\elish-pc\work\dev\pack1\sleep-base-start.ps1`, `sleep-base-end2.ps1` | состав снимка: powercfg, sleepstudy, nvtbb, Sleep_*, события | 8–14; 4–9 |

---

## 3. Исходное состояние (ФАКТ)

### 3.1. Схема питания

| Настройка | AC | DC | Источник | Комментарий |
|---|---:|---:|---|---|
| `STANDBYIDLE` | 0 | 0 | `power-scheme-current.txt:48–54` | «сон после» выключен |
| `HYBRIDSLEEP` | 1 | 1 | `:57–63` | включён, хотя гибернация выключена |
| `HIBERNATEIDLE` | 0 | 0 | `:66–72` | автогибернации нет |
| `RTCWAKE` | 0 | 0 | `:75–83` | таймеры пробуждения уже выключены |
| `VIDEOIDLE` | 0 | 0 | `:143–149` | экран не гаснет |

Причина нулей — не выбор пользователя: `install-watchdog.ps1:9–10` и `elishlink.c:628–630` (audit:92–93). `install-watchdog.ps1` — разовый установщик, задачу `\elish-gpu-wd` он ставит на `gpu-watchdog.ps1`, а не на себя (`install-watchdog.ps1:5–7`). `elishlink` — служба; её `Diag()` вызывается из `Worker` при каждом старте (`elishlink.c:655`).

**ГИПОТЕЗА:** если `elishlink` установлена как Automatic, после перезагрузки она снова поставит timeout=0. Это единственный известный автоматический источник сброса в текущем снимке; `install-watchdog.ps1` в задачах не значится (`tasks.txt:1–3`).

### 3.2. Задачи

| Задача | Состояние | Действие | Что важно |
|---|---|---|---|
| `\elish-gpu-wd` | Ready | `gpu-watchdog.ps1` | AtStartup; 10 мин по 10 с; `QCDX Start=4`; при `armed` — `pnputil /disable-device` + `shutdown /r` (`gpu-watchdog.ps1:8–23`) |
| `\elishaudinst` | Ready | `C:\elish\adsp\aud_go.cmd` | содержимого в комплекте нет; может держать ADSP (audit:142) |
| `\elish\WiFiRetry` | Ready | `wifi-retry.ps1` | до 20 попыток × ~95 с; при плохом Wi-Fi держит PCIe/Wi-Fi до ~30 мин (audit:143) |

### 3.3. BCD и годность замера

- `testsigning Yes` (`bcd.txt:26`), `nointegritychecks Yes` (`:25`) — нужны для своих драйверов, не трогаем.
- Основная запись: `debug No` (`bcd.txt:36`) — для замеров сна годна.
- Запись `Windows 11 (kd)`: `debug Yes` (`bcd.txt:58`) — **под kd DRIPS не мерить** (audit:248).
- `bootlog Yes` (`:35`), `recoveryenabled No` (`:24`), `bootstatuspolicy IgnoreAllFailures` (`:34`) — к питанию не относятся; не меняем.

### 3.4. QcBluetooth

- Служба `QcBluetooth` Running, образ `qcbtfmuart8250.sys` (`drivers.csv:188`).
- `DoNotEnterD3=1` — из журнала/ревизии (audit:12,218); в снимке `svc-params.txt` параметров `QcBluetooth` нет (audit:78,263). Поэтому скрипт не полагается на снимок, а читает обе копии на планшете.
- INF: `[QCABTUART.NT] AddReg=BTUART.AddReg` (`qcbtfmuart8250.inf:84–86`), `AddService=QcBluetooth` (`:114–120`), а `[BTUART.AddReg]` пишет `HKR, Parameters, ...` (`:125–164`). В DDInstall-секции `HKR` — это ключ устройства, т.е. `Enum\ACPI\QCOM2571\<instance>\Parameters`. Это **ФАКТ** по правилам INF; на планшете скрипт дополнительно проверяет совместимую копию `Device Parameters\Parameters`, если она уже существует.

---

## 4. Скрипты

Все скрипты:
- `#requires -Version 5.1`, Windows PowerShell 5.1;
- по умолчанию **DRY-RUN**, изменения только с `-Apply`;
- требуют администратора для `-Apply` (dry-run предупреждает);
- пишут лог с временем; в `-Apply` лог лежит рядом со `state.json` (у `tasks`/`bt` — в `Pkg`, state — в `backup-sleepready`);
- проверяют read-back;
- сохраняют старые значения **до** изменения;
- не трогают BCD/драйверы/qcpep.

### 4.1. `power-sleep-on.ps1`

Меняет только текущую схему, по GUID-ам (не по локализованным именам):

| Настройка | AC | DC | Зачем |
|---|---:|---:|---|
| `VIDEOIDLE` | 120 c | 60 c | экран гаснет через 2 мин / 1 мин |
| `STANDBYIDLE` | 300 c | 300 c | сон через 5 мин |
| `HIBERNATEIDLE` | 0 | 0 | автогибернации нет |
| `HYBRIDSLEEP` | 0 | 0 | гибридный сон выключен |
| `RTCWAKE` | 0 | 0 | таймеры пробуждения не будят |

Порядок работы:
1. Читает активную схему и все старые значения (`powercfg /query`, берутся **последние два** `0x`-значения — AC и DC; это устойчиво к русской локализации).
2. Проверяет известные источники сброса: службу `elishlink` (Automatic/Boot/System — блокер; Manual — предупреждение) и политики `HKLM\SOFTWARE\Policies\Microsoft\Power\PowerSettings\<sub>\<setting>`.
3. С `-DisableElishlink` останавливает и переводит `elishlink` в Disabled; состояние службы сохраняется.
4. По одной настройке: сохраняет `acBefore/dcBefore` в state.json, вызывает `powercfg /setacvalueindex` + `/setdcvalueindex`, делает read-back.
5. `powercfg /setactive`, финальный read-back всех пяти, flush `Control\Power` и `User\PowerSchemes\<scheme>`, `Write-VolumeCache`.
6. Если остался Automatic-источник сброса или политика — **exit 2** с объяснением; иначе exit 0.

**Почему exit 2, а не молчаливый успех:** при Automatic `elishlink` значения не переживут перезагрузку. Это честный сигнал; для гарантии нужен `-DisableElishlink` (или ручное отключение службы). `-DisableElishlink` — отдельная обратимая правка, поэтому при строгом «одна правка на загрузку» её лучше делать отдельным запуском/загрузкой.

### 4.2. `tasks-sleep-friendly.ps1`

По умолчанию **read-only**:
- находит `\elish-gpu-wd`, `\elishaudinst`, `\elish\WiFiRetry`;
- печатает state, principal, actions, triggers, `WakeToRun`, `DisallowStartIfOnBatteries`, `StopIfGoingOnBatteries`, `ExecutionTimeLimit`, `MultipleInstances`, `StartWhenAvailable`, last/next run;
- добавляет эвристики: «может будить», «разрешён старт от батареи», «не остановится при переходе на батарею», «стартует при загрузке/входе»;
- для gpu-wd отдельно: `armed`, 10-минутный опрос, возможный `pnputil` + `shutdown /r`;
- для WiFiRetry: до 20 попыток, до ~30 мин;
- для aud: `aud_go.cmd`, возможное удержание ADSP.

Единственное изменение:
- `-Apply -DisableGpuWatchdog` и **только** если `C:\elish\gpu\armed` отсутствует.
- Перед `Disable-ScheduledTask` пишется state.json (`wasEnabled=true`, `nowEnabled=false`), после — read-back `State=Disabled`.
- Если `armed` есть — отказ, exit 1, задача не трогается.
- Задачи не удаляются: `Unregister-ScheduledTask`/`Remove-Item` не вызываются.
- `Disable-ScheduledTask` не останавливает **уже запущенный** экземпляр: если gpu-wd сейчас работает, он доработает свои 10 минут. Для чистого теста — перезагрузка после отключения.

**Почему не меняются `WakeToRun`/батарейные флаги:** в задании сказано «НИЧЕГО не удалять; только проверка и вывод». Скрипт именно это и делает; если по результатам проверки нужно менять параметры задач — это отдельное решение, а не скрытая правка.

### 4.3. `bt-d3-test.ps1`

- Параметр `-Value 0|1` (по умолчанию 0).
- Цели:
  - service: `HKLM\SYSTEM\CurrentControlSet\Services\QcBluetooth\Parameters`;
  - device: `HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM2571\<instance>\Parameters` (INF `HKR`);
  - совместимые копии `Device Parameters\Parameters` / `Device Parameters`, **только если значение там уже есть**;
  - если `QCOM2571` не найден — fallback WMI `Service='QcBluetooth'`; если и там пусто — меняется только service-копия с предупреждением.
- Для каждой копии: читает `hadValue`/`oldValue`/`oldKind`, пишет state.json, ставит DWORD, read-back, flush.
- **Не перезапускает** устройства/службу: ни `pnputil /restart-device`, ни `Restart-Service`, ни `Disable/Enable-PnpDevice`. В конце печатает: для применения нужна перезагрузка Windows.
- Если все копии уже имели нужное значение — state не создаётся, exit 0.

### 4.4. `sleep-snapshot.ps1`

Read-only; `-Apply` принимается для единообразия и игнорируется. Складывает в `C:\elish\diag\sleep-snapshot-<ts>` (или `-OutDir`):

- `powercfg-a.txt`, `requests.txt`, `lastwake.txt`, `wake-armed.txt`, `active-scheme.txt`;
- `power-scheme-full.txt`, `power-sleep.txt`, `power-video.txt`;
- `sleepstudy.html` + `sleepstudy-cmd.txt` (или `sleepstudy-skipped.txt`);
- `kernel-power-506-507.csv`, `kernel-power-41-42-107-109.csv`;
- `nvtbb.log`, `nvtbb-tail.txt`, `nvtbb-resets.txt` (число `fw wdt reset`);
- `sleepst.csv`, `sleepst.txt` (`Sleep_*`, `Sleep_T` в локальном времени);
- `events-qcwlan.csv`, `events-bt-<provider>.csv`;
- `etw-active.txt`, `qcpep-provider.txt`;
- `bcd-current.txt` / `bcd-all.txt` (с fallback `/store S:\EFI\Microsoft\Boot\BCD`);
- `reg-qcbt-service.txt`;
- `summary.txt` + краткая сводка в консоль.

`-SkipSleepStudy` — быстрый снимок без sleepstudy. `-Hours` (по умолчанию 24) — глубина событий.

### 4.5. `rollback.ps1`

- `-Apply` (иначе DRY-RUN), `-Stamp <метка>` или `-StateFile <path>`; без метки — самая свежая папка с state.json.
- Идёт по `changes` **в обратном порядке**.
- `power`: восстанавливает AC/DC; `powercfg /setactive` — только если исходная схема всё ещё активна (чужой выбор схемы не меняет).
- `reg`: восстанавливает старое значение с прежним типом (`DWord`/`String`/…), либо удаляет значение; созданный пустой ключ удаляет.
- `task`: возвращает `Enabled` (для gpu-wd — включает обратно).
- `service`: возвращает StartType и Running/Stopped для `elishlink`.
- Каждый шаг — read-back; в конце flush и `Write-VolumeCache`; при ошибках — exit 1 и список.

---

## 5. state.json

Путь: `C:\elish\pkg\backup-sleepready\<yyyyMMdd-HHmmss>\state.json`.  
Пишется **до** изменения; после read-back обновляется. Пример структуры (не готовый файл):

```json
{
  "tool": "power-sleep-on",
  "version": 1,
  "ts": "20261106-153000",
  "apply": true,
  "computer": "ELISH",
  "scheme": "381b4222-f694-41f0-9685-ff5bb260df2e",
  "schemeName": "Сбалансированная",
  "schemeWasActive": true,
  "changes": [
    {
      "kind": "power",
      "scheme": "381b4222-f694-41f0-9685-ff5bb260df2e",
      "sub": "238c9fa8-0aad-41ed-83f4-97be242c8f20",
      "setting": "29f6c1db-86da-48c5-9fdb-f2b67b1f44da",
      "alias": "STANDBYIDLE",
      "unit": "сек",
      "acBefore": 0, "dcBefore": 0,
      "acAfter": 300, "dcAfter": 300,
      "acReadBack": 300, "dcReadBack": 300
    },
    {
      "kind": "reg",
      "role": "service",
      "path": "HKLM:\\SYSTEM\\CurrentControlSet\\Services\\QcBluetooth\\Parameters",
      "name": "DoNotEnterD3",
      "hadKey": true, "hadValue": true,
      "oldValue": 1, "oldKind": "DWord",
      "newValue": 0, "keyCreated": false, "readBack": 0
    },
    {
      "kind": "task",
      "taskPath": "\\", "taskName": "elish-gpu-wd",
      "wasEnabled": true, "nowEnabled": false,
      "action": "disable", "readBackState": "Disabled"
    },
    {
      "kind": "service",
      "name": "elishlink",
      "startBefore": "Automatic", "stateBefore": "Running",
      "startAfter": "Disabled", "stateAfter": "Stopped",
      "changed": true
    }
  ]
}
```

`rollback.ps1` понимает все четыре `kind`. Состояние одного запуска не смешивается с другим: у каждого скрипта своя метка.

---

## 6. Порядок запуска (одна правка на загрузку)

**Подготовка (на ПК):** скопировать пять `.ps1` в `C:\elish\pkg\sleep-ready\` на планшете. Запуск — от администратора. Если политика запрещает `.ps1`:

```powershell
$b = 'C:\elish\pkg\sleep-ready'
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 "$b\sleep-snapshot.ps1")))
```

### Шаг 0 — базовая точка (read-only)

```powershell
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 "$b\sleep-snapshot.ps1")))
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 "$b\tasks-sleep-friendly.ps1")))
```

Смотреть: `debug No` (не kd), `STANDBYIDLE=0`, `VIDEOIDLE=0`, задачи Ready, `armed`, `elishlink`.

### Шаг 1 — задачи (одна правка, если нужно)

Только если `armed` нет и нужно убрать 10-минутный gpu-wd:

```powershell
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 "$b\tasks-sleep-friendly.ps1"))) -Apply -DisableGpuWatchdog
```

Перезагрузка. Проверить `Get-ScheduledTask \elish-gpu-wd` = Disabled.

### Шаг 2 — питание (одна логическая правка)

```powershell
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 "$b\power-sleep-on.ps1"))) -Apply
```

- Если `elishlink` Automatic — скрипт завершится кодом 2. Для гарантии стойкости:

```powershell
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 "$b\power-sleep-on.ps1"))) -Apply -DisableElishlink
```

- После перезагрузки снова снять snapshot и проверить `STANDBYIDLE=300`, `VIDEOIDLE=120/60`, `HYBRIDSLEEP=0`, `RTCWAKE=0`, `HIBERNATEIDLE=0`.

**Строгое «одна правка»:** отключение `elishlink` — отдельная правка службы. Если хотите строго, отключите её отдельной загрузкой (`sc.exe config elishlink start= disabled` + `sc.exe stop elishlink`), затем на следующей загрузке запускайте `power-sleep-on.ps1 -Apply` (она увидит уже Disabled и не будет менять службу).

### Шаг 3 — BT D3 (одна правка)

```powershell
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 "$b\bt-d3-test.ps1"))) -Value 0 -Apply
```

Перезагрузка (обязательна; скрипт устройства не перезапускает). Snapshot → сравнить DRIPS/счётчики. Если BT сломался — `rollback.ps1 -Apply` вернёт 1 и перезагрузка.

### Шаг 4 — откат

```powershell
# последняя метка
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 "$b\rollback.ps1"))) -Apply
# конкретная
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 "$b\rollback.ps1"))) -Apply -Stamp 20261106-153000
```

После отката — перезагрузка (особенно если менялись BT/служба).

**Не смешивать в одной загрузке:** BT D3, питание и отключение gpu-wd. Иначе непонятно, что дало эффект. Не мерить DRIPS под kd (`bcd.txt:58`).

---

## 7. Проверки, которые выполнены

| Проверка | Результат |
|---|---|
| Синтаксис Windows PowerShell 5.1 (`Parser::ParseFile`) | 5/5 OK |
| `power-sleep-on.ps1` DRY-RUN на ПК | exit 0; прочитал схему, показал before/after; ничего не изменил |
| `tasks-sleep-friendly.ps1` DRY-RUN на ПК | exit 1: задачи отсутствуют на ПК (ожидаемо); логика/вывод работают |
| `bt-d3-test.ps1` DRY-RUN на ПК | exit 1: `QcBluetooth`/`QCOM2571` на ПК нет (ожидаемо); discovery отработал |
| `sleep-snapshot.ps1` на ПК с `-SkipSleepStudy` | exit 0; созданы `powercfg-*`, `requests`, `sleepstudy-skipped`, `kernel-power-*`, `nvtbb-missing`, `sleepst`, `events-*`, `etw-active`, `bcd-*`, `summary.txt` |
| `rollback.ps1` DRY-RUN на синтетическом state.json | exit 0; изменения перебираются в обратном порядке, печатаются планы |
| BOM/CRLF | все `.ps1` — `EF BB BF`, CRLF |
| Записи вне рабочей папки | нет; тестовые артефакты лежали в `work\dev\sleep-ready\_test` и удалены |

**Не проверялось:** реальный `-Apply` на планшете (нет доступа/разрешения), реальный `DoNotEnterD3` на устройстве, полный `sleepstudy` (на ПК нет Modern Standby-данных; запускался только skeleton с `-SkipSleepStudy`). Это ограничение, а не «всё работает».

---

## 8. Риски и ограничения

| Риск | Уровень | Что делать |
|---|---|---|
| `VIDEOIDLE>0` гасит экран, а Modern Standby не возвращает его (`elishlink.c:627`) | **высокий** | первый прогон при SSH и заряженной батарее; кнопка питания под рукой; при чёрном экране — перезагрузка и `rollback.ps1` |
| `STANDBYIDLE=5` вход в MS может привести к зависанию/сбросу (старые 41/сбросы) | **высокий** | одна правка на загрузку; snapshot до/после; не под kd |
| Отключение `elishlink` ломает USB-мост/элишлинк-функции | средний | только по явному `-DisableElishlink`; state.json возвращает службу |
| Отключение `\elish-gpu-wd` убирает страховку от чёрного экрана GPU | средний | только при отсутствии `armed`; после теста включить обратно (`rollback.ps1`) |
| `DoNotEnterD3=0` может сломать BT | средний | один прогон; после перезагрузки проверить BT; `rollback.ps1` вернёт 1 |
| Политика/группа переопределяет питание | низкий | скрипт проверяет `Policies\Microsoft\Power` и завершается кодом 2 |
| `sleepstudy` долгий | низкий | `-SkipSleepStudy` для быстрого снимка |
| Локализованный `powercfg` | низкий | парсятся последние два `0x`-значения; проверено на русской Windows |
| Гибернация | — | `HibernateEnabled=0`; `HIBERNATEIDLE=0` и `HYBRIDSLEEP=0` согласованы; S4 не ожидать |
| BT device key | — | основной путь `Enum\ACPI\QCOM2571\<instance>\Parameters` (INF HKR); если на планшете окажется иначе — скрипт пишет warning и меняет service-копию; проверять `reg query` в snapshot |

**ГИПОТЕЗА:** после `DoNotEnterD3=0` BT-чип сможет уйти в D3 и перестанет быть голосом против DRIPS. Это надо подтвердить одним прогоном с выключенным BT и snapshot; если DRIPS не появился — BT не единственный блокер (audit:219).

---

## 9. Расхождения и принятые решения

1. **`HYBRIDSLEEP`.** В первичном `task-dev-sleepready.txt:3` было «оставить»; в последней формулировке — «выключить». Сделано по последней: `HYBRIDSLEEP=0`.
2. **`RTCWAKE`.** В первичном задании не было; в последней формулировке — отключить таймеры. Сделано `RTCWAKE=0`.
3. **`tasks-sleep-friendly`.** Не меняет `WakeToRun`/батарейные флаги: точное задание — «НИЧЕГО не удалять; только проверка и вывод». Единственное изменение — опциональное отключение gpu-wd.
4. **`sleep-snapshot -Apply`.** Параметр есть для единообразия, но игнорируется: снимок всегда read-only.
5. **Один rollback.** Вместо отдельного rollback на каждый скрипт — один `rollback.ps1`, понимающий `power/reg/task/service`.
6. **Стойкость через перезагрузку.** Автоматически `elishlink` не отключается (это ломает USB-мост). Скрипт обнаруживает Automatic-службу, пишет предупреждение и exit 2; для гарантии — `-DisableElishlink`. Это сознательный безопасный компромисс.

---

## 10. Файлы (исходники/diff)

Все файлы — **новые**, исходных версий нет; diff отсутствует. Вне рабочей папки изменений нет.

| Файл | Байт | Строк | SHA256 |
|---|---:|---:|---|
| `power-sleep-on.ps1` | 22751 | 448 | `9900061745A4D1DB0F164FB6CB17DE7C6137918A870FB0941410A26C75BCF4C2` |
| `tasks-sleep-friendly.ps1` | 13899 | 305 | `EA9C34851D3517E645EA86197E7255DC7367623E121B74001244503519887BC8` |
| `bt-d3-test.ps1` | 15245 | 341 | `5E0705E6912B1D0BE03412A097F02B1E9726162C96D90F1508E00CAA701BBBBF` |
| `sleep-snapshot.ps1` | 13094 | 293 | `BDDDD95234E94DAFC6DA6CE454563225C7DFA4D747F317BA3D9AEEB1160052E2` |
| `rollback.ps1` | 15143 | 335 | `D7A61C6573B783903121B146D45558C89F0C2A740E82DF4C17C8CF19FD0BA80B` |

---

## 11. Что не делалось

- Не запускалось на планшете; не использовались `ssh/scp/adb/fastboot/kd`, `C:\kd\in.txt`, `secrets\`, `osslsigncode`, веб, установка пакетов.
- Не менялись BCD, драйверы, qcpep, `testsigning`/`nointegritychecks`.
- Не проверялся реальный путь `Enum\ACPI\QCOM2571\<instance>` на планшете: в снимке `svc-params.txt` параметров `QcBluetooth` нет. Скрипт обнаруживает ключ на месте и пишет warning, если не нашёл.
- Не проверялся `-Apply` на реальной схеме (на ПК нет прав администратора и нужной схемы); проверены синтаксис, DRY-RUN и rollback-логика на синтетическом state.
- Не запускался полный `sleepstudy` (на ПК нет MS-данных); проверен skeleton с `-SkipSleepStudy`.

---

*Отчёт подготовлен без доступа к планшету. Все выводы о поведении устройства, кроме цитированных ФАКТОВ, помечены как ГИПОТЕЗА и требуют одного проверочного прогона.*
