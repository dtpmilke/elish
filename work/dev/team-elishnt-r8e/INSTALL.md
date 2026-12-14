# elishnt — установка, первый запуск БЕЗ kd, журнал, откат

`elishnt.sys` — WDM-драйвер ARM64 для Xiaomi Pad 5 Pro (elish), Windows
11 ARM64 **26100.4343** (UBR `0x10F7`) или **26100.4349** (UBR `0x10FD`).
Root-enumerated `ROOT\ELISHNT`, demand-start.

Драйвер **только читает** неэкспортируемые глобалы ntoskrnl:

| Символ | Тип | RVA |
|---|---|---|
| `nt!PpmDripsStateIndex` | DWORD | `0x00C091B0` |
| `nt!PopDeepSleepDisengageReasonMask` | DWORD | `0x00D7B1E0` |
| `nt!PopPdcIdleResiliency` | BYTE | `0x00D7ECD0` |
| `nt!PopDeepSleepIsEngaged` | BYTE | `0x00D7B1B9` |
| `nt!PopDeepSleepIsEnabled` | BYTE | `0x00D7B1B8` |
| `nt!PopPlatformAoAc` | BYTE | `0x00C57294` |
| `nt!PpmPlatformStates` (указатель) | PTR64 | `0x00E08AD0` |
| `(*PpmPlatformStates).StateCount` | DWORD | `+0x00` |
| `(*PpmPlatformStates).State[i].RefCount` | volatile LONG | `+0x80 + i*0x200 + 0x180` |

RVA вычислены по `ntkrnlmp.pdb` (GUID `7AE893B7-9C19-48E2-0E2B-F34293720B52`)
и сверены с живым kd-логом `C:\kd\out-20261106-1844.log`; подробности и
доказательства — в `REPORT.md`. По результатам независимой проверки на
реальном планшете (`CurrentBuild=26100`, `UBR=0x10FD`=4349) символы этого
PDB совпали с kd; локально UBR с устройства не читался, поэтому 4349 —
факт независимой проверки, а не измерение в этом каталоге.

Драйвер **ничего не пишет** в ntoskrnl, в MMIO и в неизвестные адреса.
Единственная запись — собственный журнал `\SystemRoot\elishnt.log` и
`Services\elishnt\Parameters\Guard`.

---

## 0. Что нужно

- Windows 11 ARM64 на планшете, ядро `26100` с UBR **4343** (`0x10F7`) или
  **4349** (`0x10FD`). На другой сборке/UBR драйвер напишет
  `version mismatch` и **не будет читать** глобалы.
- Права администратора для установки.
- Подпись `elishnt.sys` / `elishnt.cat` — **координатор**. Разработчик
  подпись не делает. При включённом testsigning можно ставить
  неподписанный драйвер, но это решает координатор.
- `elishnt_system.cmd` запускается только от SYSTEM (через Task Scheduler):
  запись в `Enum` из-под администратора может быть запрещена.

Файлы блока: `out\elishnt.unsigned.sys`, `elishnt.inf`,
`elishnt_system.cmd`, `INSTALL.md`, `sha1.txt`.

---

## 1. Установка (registry-вариант, без pnputil)

Команды — из каталога с файлами, в PowerShell/CMD от администратора.

1. Скопировать драйвер (старый, если есть, сохранить):
   ```
   copy /y out\elishnt.unsigned.sys %SystemRoot%\System32\drivers\elishnt.sys
   ```
2. Создать службу (demand-start):
   ```
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishnt /v Type /t REG_DWORD /d 1 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishnt /v Start /t REG_DWORD /d 3 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishnt /v ErrorControl /t REG_DWORD /d 1 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishnt /v ImagePath /t REG_EXPAND_SZ /d "\SystemRoot\System32\drivers\elishnt.sys" /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishnt /v DisplayName /t REG_SZ /d "elish PPM/deep-sleep observer (read-only)" /f
   ```
3. Создать `Parameters` и **разрешить первый цикл**:
   ```
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishnt\Parameters /v Guard /t REG_DWORD /d 0 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishnt\Parameters /v IntervalMs /t REG_DWORD /d 500 /f
   ```
   `Guard=0` — единственное состояние, в котором драйверу разрешено читать.
   Перед первым чтением он сам поставит `Guard=1` + flush, а после успешного
   первого цикла вернёт `0`. Если планшет упадёт в этом первом цикле,
   `Guard` останется `1` и следующий старт будет заблокирован — это защита,
   а не ошибка.

   Необязательно: `LogLines` (DWORD, по умолчанию 64, максимум 256) —
   сколько самых старых записей писать за один обычный сброс; `SleepFlush`
   (DWORD, по умолчанию 0) — `1` возвращает старое поведение с записью на
   диск во сне (для сравнения/отладки), `0` — во сне диск не трогается.

4. Удалить старый журнал (чистый захват), затем создать устройство
   `ROOT\ELISHNT\0000` от SYSTEM:
   ```
   del %SystemRoot%\elishnt.log 2>nul
   copy /y elishnt_system.cmd %SystemRoot%\Temp\elishnt_system.cmd
   schtasks /create /tn elishnt_setup /ru SYSTEM /sc once /st 00:00 /tr "\"%SystemRoot%\Temp\elishnt_system.cmd\" install" /f
   schtasks /run /tn elishnt_setup
   ```
   Дождаться `%SystemRoot%\Temp\elishnt_system.done` со строкой
   `OK: device ROOT\ELISHNT\0000`, затем:
   ```
   schtasks /delete /tn elishnt_setup /f
   ```
5. Перезагрузка. Root-enumerated устройство поднимется при загрузке,
   служба demand-start загрузится для устройства.

Альтернатива после подписи каталога:
`pnputil /add-driver elishnt.inf /install` (узел `ROOT\ELISHNT` всё равно
создаётся шагом 4).

---

## 2. Первый запуск — БЕЗ kd

**kd/ssh/adb не подключать.** Защита первого запуска:

1. Проверка версии: `RtlGetVersion().dwBuildNumber == 26100` и
   `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\UBR` равен **4343**
   (`0x10F7`) или **4349** (`0x10FD`). Не совпало — в журнал пишется
   `version mismatch` с фактическими build/UBR (`ubr` и `ubr_hex`),
   глобалы не читаются.
2. `Guard`: при старте читается `Parameters\Guard`. Если он не `0` —
   в журнал пишется `guard=1 blocked`, глобалы не читаются, устройство
   не стартует (Code 10).
3. Если `Guard=0`: драйвер пишет `Guard=1` + `ZwFlushKey`, затем находит
   базу ntoskrnl, проверяет PE-заголовки и что все RVA лежат в
   недискардабельных секциях, и только после этого делает первый цикл.
   В первом цикле **сначала** проверяется правдоподобие
   `nt!PpmPlatformStates`: указатель — kernel-VA, выровнен на 8,
   `MmIsAddressValid`, а `StateCount` — в `1..8`. Если нет (плохой
   указатель или счетчик вне диапазона) — в журнал пишется
   `# elishnt sanity fail: ... pointer/StateCount implausible`, чтений
   больше нет, `Guard` остаётся `1`.
4. После успешного первого цикла `Guard` сбрасывается в `0` + flush.
5. Дальше системный поток:
   - при включённом экране — сэмпл каждые `IntervalMs` (500 мс);
   - при погашенном экране (`GUID_CONSOLE_DISPLAY_STATE == 0`) — не
     опрашивает глобалы каждые 500 мс, а ждёт события display/epoch/Stop
     с таймаутом 30 с; по таймауту делает одно read-only чтение и
     добавляет `src=sleeptick` в кольцо в памяти только если значения
     изменились. **Во сне драйвер не обращается ни к файловой системе,
     ни к реестру на запись**: журнал и диагностические строки копятся
     в памяти и сбрасываются на диск при включении экрана (сразу после
     первого сэмпла) и при Stop. Если чтение не удалось — одна строка
     `# elishnt sleeptick read fail=` попадёт в журнал при следующем
     разрешённом сбросе, до включения экрана чтений больше нет.
     При включении экрана — сэмпл сразу и ещё раз через 2 с
     (`src=display2`), epoch — сразу.
   Периодический сброс: 5 с при display on. При display off таймер
   периода не делает I/O; накопленное уходит при включении экрана или
   Stop (не более `LogLines` записей за обычный сброс; при пробуждении/
   Stop — все, пачками по размеру буфера). `SleepFlush=1` возвращает
   старую запись во сне (`FILE_WRITE_THROUGH` + `ZwFlushBuffersFile`).

Проверка после загрузки (без kd):
```
type %SystemRoot%\elishnt.log
reg query HKLM\SYSTEM\CurrentControlSet\Services\elishnt\Parameters
sc query elishnt
```

Ожидаемо:
- в журнале есть строка `# elishnt start build=... ubr=... ubr_hex=...
  ntsize=... timestamp=... loglines=... sleepflush=...` и хотя бы одна
  строка `T=... idx=...`;
- `Guard` = `0` (после успешного первого цикла);
- служба `RUNNING` (или устройство работает; `sc query` для demand-start
  может показать `STOPPED`, если PnP ещё не стартовал — тогда смотреть
  `pnputil /enum-devices /instanceid ROOT\ELISHNT\0000`).

Если в журнале `version mismatch` — ядро/UBR вне набора `{4343, 4349}`;
**ничего не читать**, зафиксировать build/UBR из строки журнала.
Если `guard=1 blocked` — предыдущий первый цикл не завершился успешно;
не сбрасывать `Guard` вслепую, сначала разобрать журнал/дамп.
Если `sanity fail` — указатель/`StateCount` не прошли проверку
правдоподобия; это защита от неверных RVA/сборки, чтения остановлены.

### 2.1. Как проверить Guard

`Guard` — DWORD в `HKLM\SYSTEM\CurrentControlSet\Services\elishnt\Parameters`.

Проверка:
```
reg query HKLM\SYSTEM\CurrentControlSet\Services\elishnt\Parameters /v Guard
```
Ожидаемое значение в штатном режиме — `0x0`. Значение `0x1` означает:
- предыдущий первый цикл не завершился (ошибка `sanity fail`/`read-error`
  или падение) — драйвер заблокирован;
- либо драйвер в данный момент выполняет самый первый цикл (окно между
  `Guard=1` и успешным завершением).

Дополнительно посмотреть журнал:
```
findstr /i "guard sanity version mismatch stop" %SystemRoot%\elishnt.log
```
Если `Guard=1` и в журнале есть `sanity fail`/`read-error`/`version
mismatch` — **не сбрасывать вслепую**: сохранить `%SystemRoot%\elishnt.log`
и разобрать причину. Сброс (только после разбора, при необходимости
разрешить один новый цикл):
```
reg add HKLM\SYSTEM\CurrentControlSet\Services\elishnt\Parameters /v Guard /t REG_DWORD /d 0 /f
pnputil /restart-device ROOT\ELISHNT\0000
```
После успешного первого цикла драйвер сам вернёт `Guard=0`.

---

## 3. Формат журнала

Файл: `C:\Windows\elishnt.log` (NT-путь `\SystemRoot\elishnt.log`),
текст, дописывается. `T` — UTC ISO-8601 с миллисекундами.

Строки-комментарии начинаются с `#`:
```
# elishnt start build=26100 ubr=4349 ubr_hex=0x000010fd ntsize=0x... timestamp=0x... interval=500 loglines=64
# ntbase=0xFFFFF80116400000 epoch_guid=yes
# rva idx=0x00C091B0 mask=0x00D7B1E0 pdc=0x00D7ECD0 engaged=0x00D7B1B9 enabled=0x00D7B1B8 aoac=0x00C57294 states=0x00E08AD0
# elishnt version mismatch: build=... ubr=... (0x...) expected=26100.4343|26100.4349; no reads
# elishnt guard=1 blocked: ...
# elishnt sanity fail: PpmPlatformStates=0x... pointer/StateCount implausible; no further reads at T=...
# elishnt read-error fail=... addr=0x... at T=...
# elishnt stop
```

Заголовок `# elishnt start` содержит `build`, `ubr`, `ubr_hex`, `ntsize`,
`timestamp`; вторая строка — `ntbase`/`epoch_guid`.

Строки данных:
```
T=2026-11-07T12:34:56.789Z idx=-1 mask=0x00000041 pdc=0 engaged=0 enabled=1 aoac=1 cnt=3 ref0=0x00000000 ref1=0x00000000 ref2=0x00000000 qpc=0x0000000000000000 src=sample
```

Поля:
| Поле | Смысл |
|---|---|
| `idx` | `PpmDripsStateIndex`, знаковое (в норме `-1` / `0xffffffff`) |
| `mask` | `PopDeepSleepDisengageReasonMask` |
| `pdc` | `PopPdcIdleResiliency` |
| `engaged` | `PopDeepSleepIsEngaged` |
| `enabled` | `PopDeepSleepIsEnabled` |
| `aoac` | `PopPlatformAoAc` |
| `cnt` | `PpmPlatformStates->StateCount` (sanity: 1..8) |
| `ref0..2` | `State[0..2].RefCount` (hex) |
| `qpc` | `KeQueryPerformanceCounter` в момент сэмпла |
| `src` | `start`, `sample`, `display`, `display2`, `sleeptick`, `epoch` |
| `display` | значение `GUID_CONSOLE_DISPLAY_STATE` (0=off, 1=on, 2=dim) |
| `epoch` | значение `GUID_LOW_POWER_EPOCH` |
| `refs_valid=0` | `StateCount < 3`, часть `refN` не читалась |

Пишутся **только изменения** (плюс первая запись `src=start`, события
экрана/epoch, контрольный `src=display2` через 2 с после включения и
`src=sleeptick` при изменении значений во сне раз в 30 с).
Сброс — раз в 5 с при display on; при display off I/O нет, накопленное
сбрасывается при включении экрана и при остановке устройства. Обычный
сброс — не более `LogLines` самых старых записей за раз; при пробуждении/
Stop — все накопленные (пачками по размеру буфера 96 КиБ). При
переполнении кольца — строка `# ring overflow: dropped N oldest records`.
Журнал открывается с `FILE_WRITE_THROUGH`; записи на событиях
display/epoch, `sleeptick` (при `SleepFlush=1`), а также start, stop,
ошибки дополнительно проходят `ZwFlushBuffersFile`. Периодические тики
дополнительный flush не делают.

Для захвата выхода из сна: оставить драйвер работать, перевести экран в
сон и разбудить; во сне при изменении значений в кольце появятся
`src=sleeptick` (в файле — после пробуждения, одной пачкой), а после
пробуждения — `src=display display=1`, затем
`src=display2 display=1` (и, если GUID_LOW_POWER_EPOCH прочитан,
`src=epoch epoch=...`) с текущими полями.

---

## 4. Остановка и откат

Перезапустить/остановить устройство (без удаления):
```
pnputil /restart-device ROOT\ELISHNT\0000
```
или `pnputil /disable-device /instanceid ROOT\ELISHNT\0000`.

Полное удаление:
1. Остановить/удалить устройство:
   ```
   pnputil /remove-device /instanceid ROOT\ELISHNT\0000
   ```
2. Удалить службу:
   ```
   sc stop elishnt
   sc delete elishnt
   reg delete HKLM\SYSTEM\CurrentControlSet\Services\elishnt /f
   ```
3. Удалить Enum-узел от SYSTEM:
   ```
   copy /y elishnt_system.cmd %SystemRoot%\Temp\elishnt_system.cmd
   schtasks /create /tn elishnt_setup /ru SYSTEM /sc once /st 00:00 /tr "\"%SystemRoot%\Temp\elishnt_system.cmd\" uninstall" /f
   schtasks /run /tn elishnt_setup
   schtasks /delete /tn elishnt_setup /f
   ```
4. Удалить файл и журнал:
   ```
   del %SystemRoot%\System32\drivers\elishnt.sys
   del %SystemRoot%\elishnt.log
   ```
5. Перезагрузка.

При откате **не** оставлять `Guard=1` без разбора: если драйвер успел
упасть в первом цикле, сначала сохранить `%SystemRoot%\elishnt.log` и
дамп, затем удалять.

---

## 5. Ограничения и риски

- Драйвер рассчитан на 26100 с UBR **4343** или **4349**. Другая
  сборка/UBR → `version mismatch`, чтения нет. RVA не «подбираются» на
  ходу; дополнительно работает sanity-проверка
  `PpmPlatformStates`/`StateCount` (1..8).
- `PpmPlatformStates` — указатель; его значение и `StateCount` читаются
  заново каждый сэмпл. Если указатель/страницы станут невалидными,
  `MmIsAddressValid` + `__try/__except` вернут ошибку; в обычном/событийном
  пути драйвер напишет `read-error` и остановит поток, не выполняя запись
  (в sleeptick-пути — одна строка `sleeptick read fail`, без остановки). Если указатель
  не kernel-VA/не выровнен/не mapped или `StateCount` вне `1..8` —
  `sanity fail`, тоже останов.
- Пока экран погашен, драйвер не опрашивает глобалы каждые 500 мс: ждёт
  события display/epoch/Stop с таймаутом 30 с и по таймауту делает одно
  read-only чтение (при изменении — запись только в кольцо в памяти, без
  обращения к диску). При ошибке чтения во сне будет одна строка
  `sleeptick read fail`, накопленная в памяти и записанная при следующем
  разрешённом сбросе; после этого до включения экрана чтений нет; поток
  при этом не останавливается. До первого display-callback состояние
  экрана неизвестно, и опрос идёт не чаще раза в 5 с; после первого
  callback'а режим «не мешать сну» активен.
- `RefCount` — `volatile LONG`; читается без блокировок, поэтому возможен
  «разорванный» снимок нескольких полей. Это наблюдатель, не синхронизатор.
- `GUID_LOW_POWER_EPOCH` читается из `.rdata` ntoskrnl по RVA `0x147C0`;
  если чтение/эвристика не сработали, callback не регистрируется
  (`epoch_guid=no`), остальное работает.
- Журнал пишется в `C:\Windows\elishnt.log` с `FILE_WRITE_THROUGH`;
  событийные записи дополнительно `ZwFlushBuffersFile`. Пока экран
  погашен, файл не открывается вообще: записи копятся в кольце (4096
  записей) и сбрасываются при включении экрана/Stop. При переполнении
  кольца старые записи теряются (в журнале будет
  `# ring overflow: dropped N oldest records`). `SleepFlush=1` возвращает
  старую запись во сне. При внезапном отключении питания последняя
  строка теоретически может не дойти.
- Драйвер не заменяет kd: он показывает только перечисленные поля.
