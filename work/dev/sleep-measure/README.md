# Замер сна на батарее (Elish PC, Windows 11 ARM64)

Два скрипта PowerShell 5.1 для воспроизводимого замера энергопотребления
в состоянии сна на батарее:

| Файл | Назначение |
|---|---|
| `measure-start.ps1` | Ставит метку старта, сохраняет UBR, состояние батареи, размер `elishnt.log`, список отключённых PnP-устройств, печатает инструкцию. |
| `measure-end.ps1` | Делает `powercfg /sleepstudy`, разбирает `ss.html` и `elishnt.log`, считает расход/мощность, печатает `RESULT`, дописывает CSV и `result.json`. |
| `verify/crosscheck.py` | Независимая проверка того же разбора на Python (только для разработки, на планшете не нужен). |
| `samples/elishnt-5.log` | Копия образца лога для локальной проверки. |
| `test/`, `evidence/` | Локальные прогоны и их протоколы (не нужны на планшете). |

Скрипты **ничего не настраивают** в системе. Пишут только в каталог
диагностики (`C:\elish\diag` по умолчанию): подкаталог `measure-*`,
`ss.html`, `result.json`, `disabled-pnp.txt`, общий `measure-log.csv`.

## Требования

* Windows 11 ARM64, Windows PowerShell 5.1.
* Запуск **от администратора**: `powercfg /sleepstudy`, WMI-классы батареи
  и чтение `C:\Windows\elishnt.log` без прав могут быть недоступны.
* Файлы `.ps1` должны остаться в **UTF-8 с BOM**: иначе PowerShell 5.1
  при чтении файла исказит кириллицу.
* `powercfg.exe`, `pnputil.exe` — штатные, в `PATH`.
* Скрипты не используют `$PSScriptRoot`: работают и через `[scriptblock]::Create`, и обычным запуском файла.

## Последовательность

Скопируйте `measure-start.ps1` и `measure-end.ps1`, например, в `C:\elish\diag`.
Откройте PowerShell **от администратора** и перейдите в этот каталог.

### 1. Старт

```powershell
cd C:\elish\diag
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 .\measure-start.ps1))) -Minutes 30
```

Можно и обычным запуском файла (BOM для этого и нужен):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\measure-start.ps1 -Minutes 30
```

Скрипт создаст `C:\elish\diag\measure-<метка>\` (`<метка>` = `yyyyMMdd-HHmmss`
или `-Label`), запишет `start.json`, `disabled-pnp.txt` и напечатает:
время, UBR, ёмкости батареи, размер лога, число отключённых устройств и
дальнейшую инструкцию.

### 2. Сам замер

1. Выньте зарядное устройство и **все** кабели (USB-C, док-станция, внешние диски).
2. Погасите экран (кнопка питания / закрытие крышки), планшет не выключайте.
3. Не трогайте планшет не менее `-Minutes` минут.
4. Разбудите планшет.

### 3. Конец

```powershell
cd C:\elish\diag
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 .\measure-end.ps1))) -Change "что менялось в этом прогоне"
```

Без `-Dir` берётся последний каталог `measure-*` с `start.json` в `C:\elish\diag`
(или в `-BaseDir`). Можно указать явно:

```powershell
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 .\measure-end.ps1))) `
    -Dir "C:\elish\diag\measure-20261107-015738" `
    -Change "базовая линия, Wi-Fi on, яркость 30%"
```

Скрипт:
* запускает `powercfg /sleepstudy /output <каталог>\ss.html` (нужен админ;
  при ошибке старый `ss.html` не затирается);
* берёт самую длинную сессию **дольше 60 с**, начавшуюся после метки;
* печатает длительность, `OnAc`, ёмкости вход/полная/выход, расход mWh,
  среднюю мощность (только при `OnAc=false`);
* разбирает `C:\Windows\elishnt.log` в окне [метка, выход из сессии]:
  доли времени `engaged=1/0`, число переходов, значения `idx/mask/pdc/ref2`;
* дописывает строку в `C:\elish\diag\measure-log.csv` и пишет `result.json`;
* последняя строка — `RESULT W=... engaged%=...`.

Полезные параметры `measure-end.ps1`:

| Параметр | Смысл |
|---|---|
| `-Dir <путь>` | конкретный каталог замера |
| `-BaseDir <путь>` | где искать `measure-*` и куда писать CSV (по умолчанию `C:\elish\diag`) |
| `-MinDurationSec 60` | минимальная длительность сессии (строго больше) |
| `-Change "..."` | «что менялось» — попадёт в CSV |
| `-Comment "..."` | произвольный комментарий в CSV |
| `-SsFile <ss.html>` | разобрать готовый файл, `powercfg` не запускать |
| `-LogFile <путь>` | другой путь к `elishnt.log` |
| `-NoCsv` | не трогать CSV |

## Что и где лежит

```
C:\elish\diag\
  measure-20261107-015738\
    start.json          метка, UBR, батарея, размер лога, PnP
    disabled-pnp.txt    попытки pnputil и сырой вывод
    ss.html             отчёт sleepstudy (появляется после measure-end)
    result.json         машинный итог разбора
  measure-log.csv       одна строка на каждый запуск measure-end
```

### start.json

Ключевые поля: `startUtc` (UTC, по нему фильтруются сессии), `startLocal`,
`os.build`, `os.ubr`, `os.architecture`, `battery.remainingCapacity_mWh`,
`battery.fullChargeCapacity_mWh`, `battery.powerOnline`,
`elishntLog.sizeBytes`, `disabledPnp.command/count`.

`os.productName` берётся из реестра и на Windows 11 может отображаться как
`Windows 10 Pro` — ориентируйтесь на `build`/`ubr`, а не на строку ProductName.

### disabled-pnp.txt

Сначала пробуется команда из задания `pnputil /enum-devices /disabled`.
Если сборка её не поддерживает (проверено на 26300: код 1 и справка),
используется `pnputil /enum-devices /problem 22` — код 22 это
`CM_PROB_DISABLED` («Отключено»). Дополнительно делается попытка
`Get-PnpDevice | Where Status -eq 'Disabled'` (может требовать прав).
В файле явно написано, какая команда выполнена, с каким кодом и что она
вернула; ничего не додумывается.

## Как читать результат

* `Duration` в JSON `ss.html` — **микросекунды**, поэтому в отчёте секунды.
* Ёмкости — mWh (целые). `used_mWh = entry - exit`.
* `W = used_mWh * 3.6 / duration_s` (проверка: 266 mWh за 654.17 с = 1.464 W).
* При `OnAc=true` мощность не считается (`n/a`): заряд мог идти от сети.
* При `used_mWh <= 0` или нулевых ёмкостях — тоже `n/a`.
* `engaged%` — доля **времени** между соседними строками `src=sleeptick`
  в окне замера, а не доля строк. Последняя строка не продлевается до
  выхода (её интервал неизвестен), поэтому `coverageSec` и `maxGapSec`
  печатаются отдельно. Переходы считаются между соседними `sleeptick`.
* `type` — номер сценария из `SESSION_TYPE_NAMES` в `ss.html` (0 Active, 1 Screen Off, 2 Sleep, 3 Standby, 4 Hybrid Sleep, 5 Hibernate, 6 Hybrid Shutdown, 7 Shutdown, 8 System Sleep Transition, 9 Abnormal Shutdown, 10 Bugcheck, 11 Report Generated). Скрипт по заданию **не фильтрует** по типу: берёт самую длинную сессию > 60 с; если выбранный `type` не 2, печатается предупреждение и стоит проверить, что это сон.
* Короткие сессии (минуты) дают шумный W: ёмкость квантуется 1 mWh,
  sleepstudy может дробить/склеивать сессии. Для сравнения берите сессии
  от 20–30 минут и одинаковой длительности.

## Сравнение прогонов

CSV: `C:\elish\diag\measure-log.csv`, разделитель `;`, кодировка UTF-8 с BOM,
десятичная точка. Строка добавляется на **каждый** запуск `measure-end`
(если не указан `-NoCsv`, включая неудачные), поле `status`:

| status | значение |
|---|---|
| `ok` | сессия найдена, данные есть |
| `no_session` | после метки нет сессии дольше `-MinDurationSec` |
| `ss_error` | `powercfg`/`ss.html` не отработали |

Колонки: `timestamp;label;status;dir;duration_s;on_ac;entry_mWh;full_mWh;
exit_mWh;used_mWh;avg_W;engaged_pct;transitions;type;session_id;change;comment`.

`change` — то, что вы передали в `-Change`; это главное поле для сравнения.
Пример выгрузки успешных разрядов:

```powershell
Import-Csv C:\elish\diag\measure-log.csv -Delimiter ';' -Encoding UTF8 |
  Where-Object { $_.status -eq 'ok' -and $_.on_ac -eq 'false' } |
  Sort-Object timestamp |
  Select-Object timestamp, label, duration_s, used_mWh, avg_W, engaged_pct, change |
  Format-Table -AutoSize
```

Как сравнивать корректно:

1. Сравнивайте только `status=ok`, `on_ac=false`.
2. Держите длительность сопоставимой (например, 30–40 мин); `avg_W`
   сильно зависит от длительности на коротких сессиях.
3. Меняйте **одно** условие за прогон и пишите его в `-Change`
   (Wi-Fi, яркость, драйвер, фон).
4. Смотрите на `used_mWh` и `avg_W` вместе: `full_mWh` может дрейфовать
   от температуры/износа.
5. `engaged%` — вспомогательная величина: она показывает, как драйвер
   видел сон, но не заменяет измеренную мощность.

## Проверка без планшета

Разбор `ss.html` можно прогнать на готовом файле, не запуская `powercfg`:

```powershell
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 .\measure-end.ps1))) `
    -Dir .\test\measure-sample `
    -BaseDir .\test\diag `
    -SsFile C:\elish-pc\work\runs\sleep-20261106b\ss6.html `
    -LogFile .\samples\elishnt-5.log `
    -Change "образец ss6 + elishnt-5"
```

Ожидаемый итог на этих образцах: `RESULT W=1.464 engaged%=41.7`.
Подробный протокол — в `REPORT.md` и `evidence/`.

## Если что-то пошло не так

| Симптом | Что проверить |
|---|---|
| `powercfg завершился с кодом 1` | запуск не от администратора; старый `ss.html` сохранён |
| `сессий в отчёте: 0` | изменился формат `ss.html`; проверьте `$SessionsPattern` в `measure-end.ps1` |
| `Батарея: н/д`, `Отказано в доступе` | запуск не от администратора или нет классов `root\wmi` |
| `elishnt.log: файл не найден` | драйвер не установлен/лог не создаётся; `engaged%` будет `n/a` |
| `engaged%` низкий, `покрытие` маленькое | в логе мало `sleeptick` в окне; смотрите `coverageSec`/`maxGapSec` |
| кириллица в консоли «кракозябрами» | это кодировка консоли, не файла; файлы должны быть UTF-8 BOM |
| `pnputil /enum-devices /disabled` не работает | это ожидаемо на проверенной сборке; скрипт сам использует `/problem 22` |
