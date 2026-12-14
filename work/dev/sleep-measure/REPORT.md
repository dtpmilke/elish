# Отчёт: замер сна на батарее (measure-start / measure-end)

Рабочий каталог: `C:\elish-pc\work\dev\sleep-measure`
Дата локальных проверок: 2026-11-07, Windows PowerShell 5.1.26100.9711 (x64).
Планшет (Windows 11 ARM64) в этой сессии **недоступен**: ssh/adb/fastboot/kd,
подпись и запуск на планшете запрещены. Всё, что зависит от планшета, помечено
ниже как **ГИПОТЕЗА**; проверено только то, что можно проверить локально.

## 1. Что сделано

* `measure-start.ps1` — метка старта, UBR, батарея через `root\wmi`,
  размер `C:\Windows\elishnt.log`, список отключённых PnP-устройств,
  `start.json`, инструкция «вынуть кабели / погасить экран на N минут».
* `measure-end.ps1` — `powercfg /sleepstudy`, разбор JSON внутри `ss.html`,
  выбор самой длинной сессии > 60 с после метки, расход mWh, средняя мощность W,
  разбор `elishnt.log` (`src=sleeptick`), `RESULT`, `result.json`,
  строка в `measure-log.csv`.
* `README.md` — последовательность запуска и методика сравнения прогонов.
* `verify/crosscheck.py` — независимая проверка разбора на Python.
* Локальные прогоны и протоколы — `test/`, `evidence/`.

Скрипты ничего не настраивают в системе. Пишут только внутрь каталога
диагностики (`C:\elish\diag` по умолчанию): `measure-*`, `ss.html`,
`result.json`, `disabled-pnp.txt`, `measure-log.csv`. `powercfg` пишет во
временный `ss.tmp.html`, который заменяет `ss.html` только при успехе.

## 2. Файлы и контрольные суммы

| Файл | Размер | SHA-256 | Назначение |
|---|---:|---|---|
| `measure-start.ps1` | 15 350 | `717EA80EC9B1DE7E187D988514989F546D62F43FDBC5ACF4834C76D70218E6E1` | старт |
| `measure-end.ps1` | 25 023 | `3615D4E393B41B68EC460D06802049700AAF924E464792C41490A902C0AC50B7` | конец/разбор |
| `README.md` | 13 309 | `6A3FE7A86574428CD1147B21ABEDAC5DA2F1E733455619DBBACBDA5BD4CA9D52` | инструкция |
| `verify/crosscheck.py` | 4 293 | `A1DA1CDBBDDFE249A85B42CF0362919C1B5AF07C6EFD3F4975F1679D35C3C96D` | Python-проверка |
| `samples/elishnt-5.log` | 8 853 | `7194E2078F7E6C2CFAEA737582F779F3330E5E6072B9A24BAB328C149070B28C` | копия образца лога |

Оба `.ps1` — UTF-8 **с BOM** (`EF BB BF`); проверено по первым байтам.
Копия `samples/elishnt-5.log` побайтно совпадает с исходным
`C:\elish-pc\work\runs\sleep-20261106b\elishnt-5.log` (одинаковый SHA-256).

## 3. Реализация

### 3.1. measure-start.ps1

* Параметры: `-BaseDir` (по умолчанию `C:\elish\diag`), `-Minutes` (30),
  `-Label`, `-ElishntLog` — `measure-start.ps1:31-36`.
* Каталог `measure-<метка>`; при совпадении добавляется `-2`, `-3` —
  `measure-start.ps1:273-283`.
* WMI `root\wmi`: `BatteryStatus` (`RemainingCapacity`, `PowerOnline`,
  `Charging`, `Discharging`, `Voltage`) и `BatteryFullChargedCapacity`
  (`FullChargedCapacity`). Ёмкости суммируются по экземплярам, в `start.json`
  пишутся и сумма, и `instances` — `measure-start.ps1:48-114`.
  Ошибка доступа/отсутствие класса не роняет скрипт, а пишется в
  `battery.error` — `measure-start.ps1:63-82`.
* UBR: `HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion` (`CurrentBuildNumber`,
  `UBR`, `ProductName`, `DisplayVersion`) — `measure-start.ps1:218-228`.
* Размер лога: `(Get-Item C:\Windows\elishnt.log).Length` — `:237-245`, в JSON
  `elishntLog.sizeBytes` — `:322`.
* PnP:
  1. `pnputil.exe /enum-devices /disabled` — `:141`;
  2. если код возврата не 0 — `pnputil.exe /enum-devices /problem 22`
     (`22 = CM_PROB_DISABLED`) — `:160`;
  3. дополнительно `Get-PnpDevice | Where Status -eq 'Disabled'` — `:181`.
  В `disabled-pnp.txt` пишутся точные команды, коды возврата, note и сырой
  вывод; ничего не «додумывается» — `:144-209`.
* `start.json`: `schema`, `scriptVersion`, `label`, `dir`, `startUtc`
  (UTC, по нему фильтрация), `startLocal`, `minutesPlanned`, `user`,
  `computer`, `isAdmin`, `os.{productName,displayVersion,build,ubr,architecture}`,
  `battery.*`, `elishntLog.*`, `disabledPnp.*` — `:300-329`.
* Печать: каталог, метка, UBR, батарея, лог, PnP, предупреждение о правах и
  инструкция «вынуть кабели / погасить экран / не трогать N минут» —
  `:354-372`.

Замечание: `os.productName` на Windows 11 может быть `Windows 10 Pro`
(значение из реестра). Ориентироваться нужно на `build`/`ubr`; в локальном
прогоне так и вышло: `build 26300`, ProductName `Windows 10 Pro`.

### 3.2. measure-end.ps1

* Каталог: `-Dir`, иначе последний `measure-*` с `start.json` в `-BaseDir`
  (`measure-end.ps1:218-232`).
* `powercfg /sleepstudy /output ss.tmp.html`, затем `Move-Item` на `ss.html`
  только при коде 0 и наличии файла — `:307-340`. При ошибке старый `ss.html`
  не затирается, печатается код и текст ошибки, `ssError` попадает в
  `result.json`.
* Чтение `ss.html`/лога: `StreamReader` с `detectEncodingFromByteOrderMarks=$true`,
  поэтому UTF-8 (с BOM и без), UTF-16 LE/BE с BOM читаются одинаково —
  `:68-75`. Локально проверены UTF-8 без BOM (`ss6.html`) и UTF-16 LE с BOM
  (`test/mini-utf16.html`, байты `FF FE`).
* Регулярка сессий — `:60` (поля идут в порядке вывода `powercfg`):
  `Type`, `SessionId`, `EntryTimestamp`, `ExitTimestamp`, `Duration`,
  `OnAc`, `EntryRemainingCapacity`, `EntryFullChargeCapacity`,
  `ExitRemainingCapacity`. `Duration` — **микросекунды**, делится на 1e6
  (`:338-356`).
* Выбор: `EntryUtc >= startUtc`, `DurationSec > MinDurationSec` (60),
  сортировка по `DurationSec` убыв., берётся первая —
  `:388-390`.
* Мощность: `used = EntryMWh - ExitMWh`;
  `W = used * 3.6 / durationSec`; только при `OnAc=false` и `used > 0` —
  `:428-440`, `:495-499`.
* `elishnt.log`: только строки `src=sleeptick`; окно `[startUtc, ExitUtc]`
  выбранной сессии (если сессии нет — `[startUtc, now]`); каждая строка
  взвешивается интервалом до следующей `sleeptick`; последняя строка не
  продлевается. Считаются `engaged=1/0` по времени, число строк, переходы
  (0→1, 1→0), `idx/mask/pdc/ref2` с частотами — `:99-212`.
* CSV: `measure-log.csv` в `-BaseDir`, разделитель `;`, UTF-8, десятичная
  точка, `Export-Csv -Append` — `:533-563`. Строка пишется на каждый запуск
  (кроме `-NoCsv`), `status` = `ok` / `no_session` / `ss_error`.
* `result.json` — машинный итог, `RESULT W=... engaged%=...` печатается
  последней строкой — `:571-608`.

Отдельно: `Type` — номер из `SESSION_TYPE_NAMES` в `ss.html`
(`0 Active, 1 Screen Off, 2 Sleep, 3 Standby, 4 Hybrid Sleep, 5 Hibernate,
6 Hybrid Shutdown, 7 Shutdown, 8 System Sleep Transition, 9 Abnormal Shutdown,
10 Bugcheck, 11 Report Generated`). По заданию фильтра по типу нет: берётся
самая длинная сессия > 60 с. Если `Type != 2`, печатается предупреждение,
чтобы не принять за сон Hibernate/Shutdown — `measure-end.ps1:406-409`.

## 4. Проверка

### 4.1. Синтаксис и загрузка

`evidence/syntax.txt` (Windows PowerShell 5.1.26100.9711):

```
measure-start.ps1: 15350 байт, BOM=EFBBBF
  Parser: tokens=2210, errors=0
  [scriptblock]::Create: OK, AST param blocks=1

measure-end.ps1: 25023 байт, BOM=EFBBBF
  Parser: tokens=4115, errors=0
  [scriptblock]::Create: OK, AST param blocks=1
```

То есть `[System.Management.Automation.Language.Parser]::ParseFile` — 0 ошибок,
и оба файла успешно создаются через
`[scriptblock]::Create((Get-Content -Raw -Encoding UTF8 ...))`, как будет
запускать координатор. Ссылки: `evidence/syntax.txt:4`, `:8`.

### 4.2. Разбор ss6.html + elishnt-5.log

Команда (сокращённо):

```powershell
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 .\measure-end.ps1))) `
    -Dir .\test\measure-sample -BaseDir .\test\diag `
    -SsFile C:\elish-pc\work\runs\sleep-20261106b\ss6.html `
    -LogFile .\samples\elishnt-5.log `
    -Change "образец: ss6.html + elishnt-5.log"
```

Ключевые строки вывода (`evidence/sample-run.txt`):

```
26: ss.html: 6,941,542 байт; сессий в отчёте: 661
27: после метки: 20; длиннее 60 c: 5
30: Type=2 SessionId=651
32: длительность: 654.2 c (10.9 мин)
33: OnAc: False
34: ёмкость вход/полная/выход: 28977 / 29302 / 28711 mWh
43: СРЕДНЯЯ МОЩНОСТЬ: 1.464 W
48: engaged=1: 41.7% (150.0 c, строк 6); engaged=0: 58.3% (210.1 c, строк 7)
49: переходы: 10 (0->1: 5, 1->0: 5)
57: RESULT W=1.464 engaged%=41.7
```

Проверка арифметики: `(28977 - 28711) = 266 mWh`;
`266 * 3.6 / 654.17 = 1.4637... W` → `1.464`.
`Duration` в исходном JSON: `654169800` мкс = `654.1698` с.

Важно: `покрытие 360.1 c (17.4%)` — следствие тестового fixture: метка
искусственно стоит `2026-11-06T20:00:00Z`, а образец лога начинается только
в `20:23:03Z`. В реальном прогоне метка ставится до сна, и покрытие должно
быть близко к 100%. Это не ошибка разбора: все 13 `sleeptick` в окне
`[20:00, 20:34:28]` учтены, 3 более поздние — за пределами сессии.

### 4.3. Независимая проверка на Python

`python verify/crosscheck.py` (тот же ss6, тот же лог, та же метка) —
`evidence/crosscheck.txt:1-6`:

```
ss.html: 6941542 bytes, sessions=661, after_mark=20, over_60s=5
selected: type=2 sid=651 entry=2026-11-06T20:23:34+00:00 exit=2026-11-06T20:34:28+00:00 dur=654.2s ac=False
capacity: 28977 / 29302 / 28711 mWh; used=266 mWh; W=1.464
log: size=8853 ticks_total=16 ticks_window=13
engaged=1 41.7% (150.0s), engaged=0 58.3% (210.1s), transitions=10 (up=5, down=5)
RESULT W=1.464 engaged%=41.7
```

Совпадение с PowerShell по всем числам: 661 / 20 / 5, 654.2 с, 266 mWh,
1.464 W, 41.7%, 10 переходов.

### 4.4. UTF-16

`test/mini-utf16.html` — 1 006 байт, первые байты `FF FE` (UTF-16 LE BOM),
внутри один реальный объект сессии, извлечённый из `ss6.html`.
`measure-end.ps1 -SsFile ... -NoCsv` определил кодировку и разобрал его:
`evidence/utf16-run.txt:26` — `сессий в отчёте: 1`, `:51` —
`RESULT W=1.464 engaged%=41.7`. То есть UTF-8 без BOM и UTF-16 LE с BOM
обрабатываются одинаково.

### 4.5. Крайние случаи

* **Нет сессии после метки.** Метка `2026-11-07T00:00:00Z`, ss6:
  `после метки: 0; длиннее 60 c: 0`, `RESULT W=n/a engaged%=n/a`, код не
  падает. В CSV добавлена строка `status=no_session` —
  `test/diag-empty/measure-log.csv:2`.
* **powercfg без администратора.** `powercfg` вернул код 1 с текстом
  «требуются права администратора»; скрипт напечатал это, не затёр старый
  `ss.html` (`test/measure-powercfg/ss.html:1` = `OLD-SS-CONTENT`), записал
  `status=ss_error` в `result.json` — `evidence/powercfg-fail.txt:26-28`,
  `test/measure-powercfg/result.json:5`.
* **pnputil `/disabled` не поддерживается.** На проверенной сборке 26300
  команда вернула код 1 и справку; сработал fallback `/problem 22`, найдено
  1 отключённое устройство — `test/diag/measure-starttest3/disabled-pnp.txt:4-20`,
  `evidence/start-run.txt:30`.
* **Нет прав на WMI/Get-PnpDevice.** В локальном не-админском прогоне
  `BatteryStatus`/`BatteryFullChargedCapacity` и `Get-PnpDevice` дали
  «Отказано в доступе»; скрипт продолжил работу и записал ошибки в
  `start.json`/`disabled-pnp.txt` — `evidence/start-run.txt:27-30`.
  Строки 19-21 этого протокола — **пойманные** (caught) исключения, которые
  Start-Transcript фиксирует как `TerminatingError`; падения нет, работа
  продолжилась (строки 22-40).

### 4.6. Кодировки образцов

`evidence/encoding.txt:1-3`:

```
ss6.html: 6941542 байт; first bytes=3C 21 44; UTF-8 BOM=False
samples\elishnt-5.log: 8853 байт; first bytes=23 20 65; UTF-8 BOM=False
test\mini-utf16.html: 1006 байт; first bytes=FF FE; UTF-16 LE BOM=True
```

## 5. Доказательства: ФАКТ / ГИПОТЕЗА

| Утверждение | Тип | Доказательство |
|---|---|---|
| В `ss6.html` 661 сессия, поля лежат в ожидаемом порядке | ФАКТ | `ss6.html:4697` (строка содержит `"ScenarioInstances"` и выбранную сессию); счёт 661 — `evidence/sample-run.txt:26` |
| Выбранная сессия: 20:23:34→20:34:28, 654.17 с, OnAc=false, 28977/29302/28711 mWh | ФАКТ | `ss6.html:4697`; `test/measure-sample/result.json:19-31`; `evidence/sample-run.txt:29-34` |
| Расход 266 mWh, средняя мощность 1.464 W | ФАКТ | `evidence/sample-run.txt:41-43`; `evidence/crosscheck.txt:3`; арифметика в §4.2 |
| В логе 16 `sleeptick`, в окне 13; engaged 41.7%, 10 переходов | ФАКТ | `elishnt-5.log:23` (первый tick), `:24` (engaged=0), `:36` (epoch перед пробуждением); `evidence/sample-run.txt:46-49` |
| `Type=2` — это `Sleep` | ФАКТ | `ss6.html:1103` — начало `SESSION_TYPE_NAMES`, `ss6.html:1109` — `'Sleep',` (индекс 2) |
| Parser: 0 ошибок; scriptblock создаётся | ФАКТ | `evidence/syntax.txt:4`, `:8` |
| UTF-16 LE с BOM читается | ФАКТ | `evidence/encoding.txt:3`; `evidence/utf16-run.txt:26`, `:51` |
| `pnputil /enum-devices /disabled` не работает на сборке 26300 | ФАКТ | `test/diag/measure-starttest3/disabled-pnp.txt:4-7` (`exit: 1`, справка) |
| Fallback `/problem 22` даёт список отключённых | ФАКТ | `test/diag/measure-starttest3/disabled-pnp.txt:9-20`; `evidence/start-run.txt:30` |
| `powercfg /sleepstudy` требует администратора | ФАКТ | `evidence/powercfg-fail.txt:26` (код 1, текст про права) |
| Старый `ss.html` не затирается при ошибке | ФАКТ | `test/measure-powercfg/ss.html:1` = `OLD-SS-CONTENT`; `evidence/powercfg-fail.txt:28` |
| На планшете `powercfg`/WMI/лог отработают | ГИПОТЕЗА | планшет недоступен; API штатные, но ARM64/26100 не проверялись |
| `BatteryStatus.RemainingCapacity` в мВт·ч | ГИПОТЕЗА (стандарт WMI) | локально батареи нет, WMI вернул «Отказано в доступе»; сверить `start.json` на планшете |
| На 26100 `/enum-devices /disabled` может поддерживаться | ГИПОТЕЗА | проверено только на 26300; при поддержке скрипт использует её, иначе fallback |
| Сон на планшете даст сессию > 60 с и `OnAc=false` | ГИПОТЕЗА | зависит от сценария; проверяется по `RESULT`/`ss.html` |
| `engaged%` на образце 41.7% репрезентативен для планшета | НЕТ | это тест разбора; покрытие 17.4% из-за fixture (метка раньше начала лога) |

## 6. Ограничения и что проверить на планшете

1. **Планшет не тестировался.** Все утверждения о Windows 11 ARM64 —
   гипотезы. Локальная машина — x64, но PowerShell тот же 5.1.
2. **Права.** Запускать оба скрипта от администратора: иначе `powercfg`
   вернёт код 1, WMI батареи может дать «Отказано в доступе», лог не
   прочитается. Скрипты это переживают, но замер не получится.
3. **Батарея.** Проверить в `start.json`, что
   `battery.remainingCapacity_mWh` и `fullChargeCapacity_mWh` не `null`.
   Если классы `root\wmi` на ARM64 называются иначе — будет `н/д`
   (скрипт не падает).
4. **`pnputil`.** На 26100 ключ `/disabled` может быть, а может не быть;
   файл `disabled-pnp.txt` покажет фактическую команду. Fallback
   `/problem 22` эквивалентен «отключено» (CM_PROB_DISABLED).
5. **Сессия.** После `measure-end` проверить `Type` (ожидается 2 = Sleep),
   `OnAc=false`, длительность и `status=ok` в CSV. Если `Type != 2` —
   скрипт предупредит; значит, самой длинной оказалась не Sleep-сессия.
6. **Время.** Метка и `EntryTimestamp` сравниваются в UTC. Если планшет
   меняет время во сне (NTP/ручная правка), сессия может не попасть в
   фильтр `EntryUtc >= startUtc`. В этом случае поможет `-Dir` с ручной
   меткой или анализ `ss.html` без фильтра.
7. **Короткие сессии.** Для сравнения W берите 20–30+ минут: ёмкость
   квантуется 1 mWh, sleepstudy может дробить сессии.
8. **`engaged%`.** Это время между `sleeptick`, а не аппаратная гарантия.
   Смотрите `покрытие` и `макс. интервал`; при малом покрытии вывод
   осторожный.

## 7. Diff / исходники

Все файлы новые, VCS-diff отсутствует. Полные исходники — в этом каталоге
(`measure-start.ps1`, `measure-end.ps1`, `README.md`, `verify/crosscheck.py`).
Ключевые фрагменты:

* регулярка сессий — `measure-end.ps1:60`;
* фильтр «после метки и > 60 с» — `measure-end.ps1:388-390`;
* `W = used_mWh * 3.6 / duration_s` — `measure-end.ps1:433`, `:497`;
* запись CSV — `measure-end.ps1:563`;
* итоговая строка — `measure-end.ps1:608`;
* PnP `/disabled` → `/problem 22` — `measure-start.ps1:141`, `:160`;
* `start.json` — `measure-start.ps1:300-329`.

`ss6.html` (6.9 МБ) не копировался, анализировался по исходному пути
`C:\elish-pc\work\runs\sleep-20261106b\ss6.html`. `elishnt-5.log` скопирован
в `samples/` без изменений.

## 8. Как воспроизвести локальную проверку

```powershell
cd C:\elish-pc\work\dev\sleep-measure

# 1. Синтаксис
$t=$null; $e=$null
[void][System.Management.Automation.Language.Parser]::ParseFile(
  (Resolve-Path .\measure-end.ps1), [ref]$t, [ref]$e)
$e.Count   # 0

# 2. Образец ss6 + лог
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 .\measure-end.ps1))) `
  -Dir .\test\measure-sample -BaseDir .\test\diag `
  -SsFile C:\elish-pc\work\runs\sleep-20261106b\ss6.html `
  -LogFile .\samples\elishnt-5.log -NoCsv

# 3. Независимая проверка
python .\verify\crosscheck.py
```

Ожидаемо: `RESULT W=1.464 engaged%=41.7` в обоих разборах.
