# devstatus — read-only статус планшета (elish)

Одноразовый read-only инструмент: определяет, где сейчас находится планшет и что с ним
происходит (Android / fastboot / Windows / kernel debugger / загрузка / нет устройства),
и печатает одну JSON-строку плюс короткую человекочитаемую сводку.

Ничего не устанавливает, не пишет на диск и не меняет состояние хоста. Установка не
требуется — достаточно запустить `.ps1` файл.

## Файлы

| файл | назначение |
|---|---|
| `devstatus.ps1` | сам инструмент (PowerShell 5.1, исходник в чистом ASCII + UTF-8 BOM) |
| `README.md` | этот документ |
| `SAMPLE-OUTPUT.txt` | реальный вывод одного запуска на этом ПК (state WINDOWS_UP) |
| `PROGRESS.md` | журнал работы над задачей (в рабочей папке) |

## Требования

- Windows, Windows PowerShell 5.1 (проверено на 5.1.26100).
- `adb.exe` и `fastboot.exe` в PATH (platform-tools). Если их нет — соответствующие
  проверки вернут `unavailable`, скрипт продолжит работу.
- Windows OpenSSH `C:\WINDOWS\System32\OpenSSH\ssh.exe` (или ssh в PATH).
- Файлы ключа и known_hosts, если используется SSH-проверка:
  `C:\elish-pc\secrets\elish_ed25519`, `C:\elish-pc\secrets\known_hosts.elish`.
  Содержимое ключа скрипт НЕ читает — путь передаётся только в `ssh`.
- Доступ на чтение к `C:\kd` (журнал `out.log`).

## Использование

Обычный запуск (JSON + 6 строк сводки, exit 0 при любом валидном state):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\devstatus.ps1
```

Только JSON (удобно для парсинга):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\devstatus.ps1 -AsJson
```

Явные параметры (все необязательные, значения по умолчанию совпадают с текущим стендом):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\devstatus.ps1 `
  -KdDir 'C:\kd' -TabletIp '192.0.2.1' -TabletMac '02:00:00:00:00:00' `
  -AdbSerial 'ELISH_SERIAL' -SshUser 'user' -SshHostAlias '192.0.2.1' `
  -SshKeyPath 'C:\elish-pc\secrets\elish_ed25519' `
  -SshKnownHostsPath 'C:\elish-pc\secrets\known_hosts.elish' -KdFreshSeconds 900
```

Переопределение путей инструментов (пусто = автоопределение):

```powershell
... -AdbPath 'C:\tools\platform-tools\adb.exe' -FastbootPath '...' -SshPath '...'
```

## Вывод

Строка 1 — компактный JSON (ровно одна строка). Далее 6 строк ASCII-сводки:
`STATE:`, `adb:`, `fastboot:`, `windows:`, `kd:`, `reason:`.
С флагом `-AsJson` печатается только JSON-строка.

```json
{
  "tool": "devstatus", "version": 1,
  "time": "2026-11-07T20:32:56+04:00", "host": "REDACTED",
  "state": "WINDOWS_UP", "reason": "ssh ok",
  "adb":      { "available": true, "state": "absent", "serial": "ELISH_SERIAL", "detail": "serial not listed" },
  "fastboot": { "available": true, "state": "absent", "detail": "no fastboot devices" },
  "windows":  { "ip": "192.0.2.1", "ip_source": "default", "mac": "02:00:00:00:00:00",
                "arp_match": true, "ping": false, "ping_ms": 23,
                "tcp22": true, "tcp22_ms": 10, "ssh": true, "ssh_ms": 754,
                "ssh_skipped": false, "ssh_error": "" },
  "kd":       { "process": false, "pid": 0, "outlog_exists": true, "outlog_age_s": 878,
                "outlog_bytes": 227259, "in_txt": false, "in_txt_age_s": -1,
                "break_pending": false, "last_event": "reconnect",
                "bugcheck_code": "00000124", "read_error": "" },
  "checks_ms": { "adb": 104, "fastboot": 42, "windows": 883, "kd": 172, "total": 1259 }
}
```

Поля:

| поле | смысл |
|---|---|
| `tool`, `version` | всегда `devstatus`, `1` |
| `time` | локальное время ISO 8601 с часовым поясом |
| `host` | COMPUTERNAME (санитизирован до ASCII) |
| `state`, `reason` | итоговое состояние и краткая причина |
| `adb.available` | найден ли `adb.exe`; `adb.state` = `device/recovery/unauthorized/offline/sideload/absent/error/unavailable/timeout` |
| `fastboot.state` | `present/absent/error/unavailable/timeout` |
| `windows.ip`, `ip_source` | IP планшета; `default` = `-TabletIp`, `arp` = другой IP из ARP-таблицы с тем же MAC |
| `windows.arp_match` | есть ли MAC `-TabletMac` в `arp -a` |
| `windows.ping` | ICMP echo успешен (exit 0 и есть `TTL=`); в этой сессии ICMP заблокирован песочницей, ожидается `false` |
| `windows.tcp22` | сырое TCP-подключение к порту 22 (сразу закрывается) |
| `windows.ssh` | успешный `ssh ... "echo ok"`; `ssh_skipped` = TCP/22 не открылся; `ssh_error` = короткая причина ошибки |
| `kd.process` | найден процесс `kd` (через `Get-Process`, `tasklist` в песочнице запрещён) |
| `kd.outlog_exists`, `outlog_age_s`, `outlog_bytes` | журнал `-KdDir\out.log`, возраст последней записи и размер |
| `kd.in_txt`, `in_txt_age_s` | только наличие/время `in.txt` (содержимое НЕ читается) |
| `kd.break_pending` | только наличие файла `break` |
| `kd.last_event` | `connected/running/stopped/bugcheck/shutdown/reconnect/unknown` — последнее событие по хвосту out.log |
| `kd.bugcheck_code` | hex-код bugcheck (например `00000124`), если найден в хвосте |
| `checks_ms` | длительность каждой проверки и суммарная |

Все строки в выводе принудительно ASCII: не-ASCII символы заменяются на `?`,
переводы строк/табы — на пробелы, длинные значения обрезаются.

## Состояния (state)

| state | значение |
|---|---|
| `ANDROID` | adb видит устройство с ожидаемым серийником в состоянии `device/recovery/unauthorized/offline/sideload` |
| `FASTBOOT` | `fastboot devices` вернул непустую строку (устройство в fastboot) |
| `WINDOWS_UP` | Windows планшета отвечает по SSH (`echo ok`), kd не подтверждён |
| `WINDOWS_UP_UNDER_KD` | Windows отвечает по SSH, и при этом kd присоединён (процесс + свежий out.log + последнее событие `connected/running`) |
| `KD_STOPPED` | SSH не отвечает, свежий out.log показывает реальную остановку отладчика (`Break instruction exception - code 80000003`), и это событие — последнее значимое в хвосте журнала |
| `KD_BUGCHECK` | SSH не отвечает, свежий out.log показывает bugcheck (баннер `*** Fatal System Error: 0x...`, строка `A fatal system error has occurred.` или `Bugcheck code <hex>`) |
| `REBOOTING_OR_UNKNOWN` | сеть планшета доступна (ping или TCP/22), но SSH нет; ЛИБО свежий out.log заканчивается на shutdown/reconnect; ЛИБО есть только совпадение MAC в ARP (stale ARP) |
| `ABSENT` | признаков планшета нет |

`KdFreshSeconds` (по умолчанию 900): out.log считается свежим, если
`outlog_exists=true` и `0 <= outlog_age_s <= KdFreshSeconds`.

## Правила принятия решения (порядок строго такой)

Функция `Get-DevStatusState -Evidence $ev -KdFreshSeconds 900` — чистая, без побочных
эффектов; её можно юнит-тестировать. Порядок:

1. adb state ∈ {device, recovery, unauthorized, offline, sideload} → `ANDROID`,
   reason `adb <state> for <serial>`.
2. fastboot state = `present` → `FASTBOOT`.
3. SSH ok → если `kd.process` И kd fresh И last_event ∈ {connected, running, continue}
   → `WINDOWS_UP_UNDER_KD`, иначе `WINDOWS_UP`.
4. kd fresh И last_event = `bugcheck` → `KD_BUGCHECK` (в reason код, если известен).
5. kd fresh И last_event = `stopped` → `KD_STOPPED`.
6. `kd.process` И kd fresh И last_event ∈ {connected, running, continue} →
   `WINDOWS_UP_UNDER_KD` (reason: kd attached and running, ssh not confirmed).
7. `ping` ИЛИ `tcp22` = true (но SSH нет) → `REBOOTING_OR_UNKNOWN`,
   reason `windows network reachable, ssh not`.
8. kd fresh И last_event ∈ {shutdown, reconnect} → `REBOOTING_OR_UNKNOWN`.
9. `arp_match` = true (и больше ничего) → `REBOOTING_OR_UNKNOWN` (stale ARP).
10. Иначе → `ABSENT`.

Важно: SSH-успех (шаг 3) перекрывает stale-события kd — устаревший `out.log` со старым
bugcheck/reconnect не должен давать `KD_*`, если Windows отвечает по SSH. Именно так
текущая ситуация (out.log последний раз писался раньше, kd-процесса нет, SSH работает)
даёт `WINDOWS_UP`.

### Классификация последнего события kd (по хвосту out.log)

Берётся последняя строка журнала (хвост: последние 64 КБ, затем последние ~250 строк),
событие = маркер с наибольшим номером строки; при равенстве приоритет:
`reconnect > shutdown > bugcheck > stopped > connected > running`.

| маркер в строке | last_event |
|---|---|
| `Shutdown occurred` | `shutdown` |
| `Waiting to reconnect...` | `reconnect` |
| `A fatal system error has occurred` | `bugcheck` |
| `*** Fatal System Error: 0x<hex>` (баннер kd) | `bugcheck` + код (без `0x`) |
| `Bugcheck code <hex>` (вывод `.bugcheck`) | `bugcheck` + код |
| `Break instruction exception - code 80000003` | `stopped` (только если это последнее значимое событие) |
| `Connected to target` / `KDTARGET: Refreshing KD connection` / `DebugService2` | `connected` |
| `>>> g` (эхо kdwrap) | `running` |

Важно 1 (F3): голый промпт `0: kd>` / `kd>` в конце файла НЕ считается остановкой.
В архивных журналах он является артефактом буферизованного сброса kdwrap после выхода
отладчика (перед ним стоят `>>> g` и `kd exited <code>`), а не живым ожиданием ввода.
Поэтому `last_event` в таком случае остаётся тем, что было до промпта (например
`running`). `stopped` ставится ТОЛЬКО по реальной строке
`Break instruction exception - code 80000003`, и только если после неё нет более
поздних `>>> g` / подключения / shutdown/reconnect. Строка `kd exited <code>` тоже не
событие: она не сбрасывает предыдущее значимое событие.

Важно 2 (F4): один архивный файл может содержать несколько загрузок/сессий. Правило
"побеждает маркер с наибольшим номером строки" корректно перекрывает старый bugcheck
более поздними `Connected to target` / `KDTARGET: Refreshing` / `Shutdown occurred` /
`Waiting to reconnect` (например `out-20261104-1108.log`: `*** Fatal System Error:
0x00000101` -> позже `>>> g` -> `Shutdown occurred` -> `Connected to target`; итог
`connected`, а не `bugcheck`). При равенстве номера строки приоритет:
`reconnect > shutdown > bugcheck > stopped > connected > running`.

Важно: эхо kdwrap `>>> [break-in]` НЕ считается остановкой. kdwrap пишет его ДО
инъекции Ctrl+C (`tools/kd/kdwrap.ps1`), и эхо может появиться даже если break-in не
сработал. Состояние `stopped` ставится ТОЛЬКО по реальной строке
`Break instruction exception - code 80000003`, и только если после неё нет более
поздних `>>> g` / подключения / shutdown/reconnect; висячий голый промпт `0: kd>`
остановкой не является (post-exit артефакт kdwrap, см. "Важно 1 (F3)").

Если `out.log` отсутствует/не читается → `last_event=unknown`, `outlog_exists=false`.

## Таймауты (жёсткие, каждый ≤ 3000 мс)

| проверка | команда | лимит |
|---|---|---|
| adb | `adb devices` | 3000 мс |
| fastboot | `fastboot devices` | 3000 мс |
| ARP | `arp -a` | 2000 мс |
| ping | `ping -n 1 -w 1500 <ip>` | 2500 мс |
| TCP/22 | `TcpClient.ConnectAsync` + `Wait(2500)` | 2500 мс |
| SSH | `ssh ... "echo ok"` | 3000 мс |
| kd | чтение файла/Process-опрос | без запуска процессов, мгновенно |

Проверки выполняются последовательно: каждая имеет свой лимит ≤ 3 с, но блок
`windows` (arp + ping + tcp22 + ssh) в худшем случае может занять ~10 с, если все
внешние проверки висят до таймаута. Типично на этом ПК — 1.5–2.5 с на весь скрипт.
`Invoke-ReadonlyCommand` дополнительно ограничивает свой `-TimeoutMs` сверху 3000 мс,
при превышении убивает ТОЛЬКО свой дочерний процесс и помечает `timed_out=true`.

## Read-only гарантии и запрещённые действия

Скрипт НИКОГДА:

- не пишет файлы, не создаёт временные файлы, не меняет `C:\kd\in.txt` и `C:\kd\break`
  (для них только `Test-Path` и метаданные времени);
- не запускает `kd-send`, `kdbreak`, `kdwrap`, не отправляет команды отладчику,
  не делает reboot/reload;
- не меняет реестр, службы, переменные окружения, сеть, firewall, планировщик;
- не устанавливает и не удаляет ПО;
- не убивает чужие процессы (таймаут убивает только собственный дочерний процесс,
  запущенный этой же проверкой);
- не читает содержимое `C:\elish-pc\secrets\*` (ключ и known_hosts только проверяются
  на существование и передаются как пути в `ssh`).

Что скрипт делает (полный белый список):

- spawn: `adb devices`, `fastboot devices`, `ping -n 1 -w 1500 <ip>`, `arp -a`,
  один `ssh -o BatchMode=yes -o ConnectTimeout=3 ... "echo ok"`;
- TcpClient connect на порт 22 (сразу закрывается, данные не отправляются);
- чтение файлов под `-KdDir` (out.log открывается с `FileShare.ReadWrite|Delete`,
  поэтому открытый kdwrap'ом журнал не блокируется; in.txt/break не читаются);
- `Get-Process -Name kd`, `Test-Path`, `Get-Date`, `Get-Command`, `ConvertTo-Json`.

Известный принятый побочный эффект: `adb devices` может запустить adb-сервер на хосте
(это стандартное поведение adb и не меняет состояние планшета).

## Известные ограничения текущей среды

- ICMP заблокирован песочницей для ВСЕХ адресов (даже 127.0.0.1), поэтому
  `windows.ping=false` в этой сессии — это нормально и само по себе НЕ переводит
  состояние в `ABSENT` и не фатально.
- Git ssh (`C:\Program Files\Git\usr\bin\ssh.exe`) сломан под песочницей
  (msys NtCreateDirectoryObject, 0xC0000022). Скрипт специально предпочитает
  `C:\WINDOWS\System32\OpenSSH\ssh.exe`.
- `tasklist` запрещён песочницей — используется `Get-Process -Name kd`.
- kd-процесс может отсутствовать, а out.log быть старым: реальное состояние тогда
  определяется SSH (`WINDOWS_UP`), а `kd.outlog_age_s` показывает устаревание.
- Если `known_hosts` отсутствует, опция `UserKnownHostsFile` не добавляется
  (`StrictHostKeyChecking=accept-new` запрещён: он мог бы записать файл). `BatchMode=yes`
[redacted]
- Строки `kd exited <code>` и висячий `0: kd>` в конце журнала — артефакты kdwrap
  (асинхронный сброс буфера после выхода отладчика), а не состояние отладчика;
  `last_event` определяется последним значимым маркером, а не концом файла.
- `Bugcheck code 00000000` (вывод `.bugcheck` при отсутствии краша) формально является
  маркером bugcheck по спецификации; если kd-процесс есть и out.log свежий, это может
  дать `KD_BUGCHECK` с кодом `00000000`. Смотрите `outlog_age_s` и `process`.

## Unit-тестирование / dot-sourcing

При dot-source (` . .\devstatus.ps1`) main не запускается, все функции доступны:

```powershell
. .\devstatus.ps1
$ev = @{
    adb      = @{ state = 'absent'; serial = 'ELISH_SERIAL' }
    fastboot = @{ state = 'absent' }
    windows  = @{ ssh = $true; ping = $false; tcp22 = $true; arp_match = $true }
    kd       = @{ process = $false; outlog_exists = $true; outlog_age_s = 30;
                  last_event = 'reconnect'; bugcheck_code = '' }
}
(Get-DevStatusState -Evidence $ev -KdFreshSeconds 900).state   # WINDOWS_UP
```

Парсер журнала/проверки отдельно:

```powershell
$log = Read-KdOutLog -Path 'C:\kd\out.log'
$evt = Get-KdLastEvent -Lines $log.tail_lines
Get-AdbEvidence -AdbPath 'C:\path\adb.exe' -Serial 'ELISH_SERIAL'
Get-DevStatusState -Evidence $ev -KdFreshSeconds 900
```

Если main всё же мешает при dot-source, можно подавить его переменной окружения
`DEVSTATUS_NO_MAIN=1`.

Exit code: `0` — отчёт построен и напечатан (любой state); `1` — внутренняя ошибка
(печатается минимальный JSON со `state=REBOOTING_OR_UNKNOWN` и
`reason="internal error: ..."`, сводка не печатается). Запуск с dot-source ничего не
печатает и не вызывает `exit`.

## Troubleshooting

- `state=ABSENT`, хотя планшет включён: проверьте `windows.arp_match`, `windows.tcp22`,
  `windows.ssh_error`, IP (`-TabletIp`) и MAC (`-TabletMac`). Если TCP/22 открыт, а SSH
  нет — смотрите `ssh_error` (ключ, known_hosts, user).
- `ping=false` при рабочем SSH — это ожидаемо (ICMP заблокирован).
- `state=WINDOWS_UP`, но должен быть `WINDOWS_UP_UNDER_KD`: kd-процесс не найден или
  out.log старше `-KdFreshSeconds`, или последнее событие не `connected/running`.
- `state=KD_BUGCHECK` при работающем планшете: out.log может быть просто свежим
  (меньше `-KdFreshSeconds`); сравните `outlog_age_s` и наличие `kd.process`.
- `adb.state=unavailable` — adb нет в PATH; укажите `-AdbPath`.
- `ssh_error` содержит `Permission denied` / `Host key verification failed` —
  проблема в ключе/known_hosts/алиасе; скрипт ничего не меняет и не чинит.

## Установка и откат

Установка не требуется: скрипт запускается из своей папки, ничего не регистрирует и не
копирует. Рекомендуемый запуск — `powershell -NoProfile -ExecutionPolicy Bypass -File`.

Откат: просто удалить папку `C:\elish-pc\work\dev\devstatus` (никаких следов в системе
скрипт не оставляет).

## Безопасность (кратко)

- Не трогает `in.txt`/`break`, не шлёт команды kd, не перезагружает планшет.
- Не пишет на диск, не меняет конфигурацию хоста, не убивает чужие процессы.
- Все внешние команды — из белого списка выше; у каждой жёсткий таймаут ≤ 3 с,
  вывод санитизируется до ASCII и обрезается.
