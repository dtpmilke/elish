# elishnt — WDM-наблюдатель PPM/PDC/deep-sleep (ARM64, 26100.4343 / 26100.4349)

**Статус:** исходники и `out\elishnt.unsigned.sys` собраны; драйвер статически
проверен (PE/импорты/дизассемблер) и сверен с живыми kd-логами. По сообщению
координатора о **первом прогоне на планшете** драйвер работает, но журнал
покрыл только первые ~6 с сна (при display off опроса не было). Устройство,
kd/ssh/adb, установка и подпись в этой роли недоступны, поэтому правки раундов
3–6 локально проверены только сборкой, исходником и дизассемблером (§2.3,
§2.4, §11, §12).

Дата: 2026-11-06. Рабочий каталог: `C:\elish-pc\work\dev\elishnt`.
Правки раунда 1 (UBR 4349 + sanity, режим display off, долговечность
журнала) — §2.1; правки раунда 2 (append-offset в `ZwWriteFile`, опрос не
чаще 5 с при неизвестном display, UBR 4343/4349 в шапке INF) — §2.2;
правки раунда 3 (read-only sleeptick раз в 30 с при display off, запись
только при изменении, однократная ошибка чтения) — §2.3; правки раунда 4
(во сне — ни файлового I/O, ни записи в реестр: только ring в памяти;
сброс при включении экрана и Stop; `Parameters\SleepFlush`) — §2.4;
правки раунда 5 (новые PPM-поля) — §11; правки раунда 6 (адрес встроенного
`_KPRCB` вместо ошибочного разыменования `PCR+0x980`; `Exp`/`Acct` больше
не порождают записи при display on) — §12.
Всё пересобрано, хэши в §1.

---

## 1. Артефакты

| Файл | Размер | SHA1 |
|---|---|---|
| `out\elishnt.unsigned.sys` | 83 456 | `618b24a644883cfa7848950e6ebe9c914ee283c0` |
| `src\elishnt.c` | 90 857 | `b291047f65f8d56911bda86ccacce4c720164d16` |
| `build-elishnt.ps1` | 6 035 | `84761956b2bdcd207e4b16c36a28ba8ce6cbc3fc` |
| `elishnt.inf` | 1 134 | `780bd54f0303a7052aa88129acfa8b890265e4a3` |
| `elishnt_system.cmd` | 2 474 | `be1a48dc14bd509252f7c52c013b7c1b577828ec` |
| `INSTALL.md` | 21 292 | `4ff65bc381981a9b974c221ed027e55df4ea6f46` |
| `evidence\RVA-EVIDENCE.md` | 15 464 | — (документ) |
| `evidence\elishnt.disasm.txt` | 749 088 | `fb188229c3b43010d0fa7c5801da202da3d73e4e` |
| `evidence\round5-src.diff` | 27 668 | `49ec8e55003e2a2d373d0d57056ebfc98bc43c34` |
| `evidence\round6-src.diff` | 6 940 | `9800a23e78db3b245167ba0bbabb882bd4234ef3` |
| `evidence\ROUND4-STATIC.md` | 10 662 | — (документ) |
| `tools\dump-rva.ps1` | 3 102 | `12a01e1af06dc980bdf982ccff68c6a11067e386` |

`sha1` и `sha1.txt` (корень и `out\`) содержат sys/source/build. После правок
раунда 6 пересобрано: sys 83 456 байт, `SizeOfImage=0x19000`,
`TimeDateStamp=0x6AEE4C5B`; `ZwFlushBuffersFile` остаётся в импорте ntoskrnl.
(TimeDateStamp меняется при каждой пересборке; хэш sys в таблице — от
финальной сборки раунда 6, `evidence\elishnt.disasm.txt` и `out\pe.txt` сняты
с неё же. `ROUND4-STATIC.md` — исторический документ раунда 4; его номера
строк относятся к disasm раунда 4. `out\elishnt.round5.c` — исходник раунда 5,
от которого построен `evidence\round6-src.diff`.)

PE: `IMAGE_FILE_MACHINE_ARM64 (0xAA64)`, `IMAGE_SUBSYSTEM_NATIVE`,
`SizeOfImage=0x19000`, `TimeDateStamp=0x6AEE4C5B`.
Импорты — только `ntoskrnl.exe` и `HAL.dll` (`out\pe.txt`), в том числе
`__C_specific_handler` (SEH), `ZwQuerySystemInformation`, `ZwWaitForSingleObject`,
`ZwFlushBuffersFile`, `RtlGetVersion`, `PoRegisterPowerSettingCallback`,
`MmIsAddressValid`, `RtlTimeToTimeFields`, `KeQueryPerformanceCounter`,
`RtlCompareMemory`, `KeGetCurrentIrql`, `KfRaiseIrql`, `KfLowerIrql`.

---

## 2. Что сделано

Номера строк в §2.1–§2.4 и §9 — исторические (по исходнику раунда 4);
после вставок раунда 5 они сдвинулись. Актуальные номера для текущей
сборки — в §11.9. Верхние пункты §2 ниже описывают состояние раунда 4;
новые чтения и их доказательства — в §11.

- WDM-драйвер ARM64, root-enumerated `ROOT\ELISHNT`, demand-start
  (`elishnt.inf`, `StartType=3`).
- Системный поток (`PsCreateSystemThread`, `src\elishnt.c:1304`):
  - пока экран включён — сэмпл каждые `Parameters\IntervalMs` (500 мс,
    clamp 100..60000, `OpenParams` `:462`, `:494`); пока состояние экрана
    неизвестно или display-callback не зарегистрировался — не чаще раза в
    5 с (`DISPLAY_UNKNOWN_WAIT_100NS` `:148`, условие `:1334`–`:1337`);
  - пока экран погашен (`DisplayValue == 0` и состояние уже пришло) —
    периодического опроса нет; ожидание display/epoch/Stop с таймаутом 30 с
    (`DISPLAY_OFF_WAIT_100NS` `:145`, `:1323`–`:1329`). По таймауту
    выполняется одно read-only чтение `ReadValues`; запись `src=sleeptick`
    добавляется только если значения отличаются от последней записи в ring
    (`:1412`–`:1437`, `LastRecordValues` `:979`). **На диск во сне она не
    пишется** — остаётся в ring до включения экрана (`:1389`) или Stop
    (`:1888`); исключение — `SleepFlush=1` (старое поведение). Ошибка
    чтения — одна строка `# elishnt sleeptick read fail=...`, накопленная в
    памяти (`LogSleepReadFail` `:1272`), после чего чтения в этом сне
    прекращаются (`:1420`–`:1422`), защёлка снимается при включении экрана
    (`:1386`) и на старте (`:1674`);
  - при смене display — немедленный сэмпл `src=display` (`:1378`–`:1395`),
    после включения — ещё один через 2 с `src=display2` (`:1439`–`:1454`);
    epoch — `src=epoch` (`:1399`–`:1403`).
- Кольцевой буфер 4096 записей по 56 Б (`:1514`–`:1518`), запись при любом
  изменении полей (`DiffValues` `:931`, `AppendRecord` `:949`), метки
  `KeQuerySystemTime`/`KeQueryPerformanceCounter` (`:1360`–`:1361`).
- Сброс в `\SystemRoot\elishnt.log`: при display on периодически раз в 5 с;
  при display off файловых операций нет вообще. Обычный сброс — не более
  `LogLines` самых старых записей; при включении экрана и Stop — все
  накопленные пачками (`FlushLogEx` `:1130`, `LogWrite` `:1002`, флаги
  `FILE_WRITE_THROUGH` `:1023`–`:1032`, flush `:1055`–`:1062`). Строки
  `# ...`, не поместившиеся на диск во сне, копятся в `DeferBuf` 1 КиБ
  (`:413`, `:1015`). При переполнении ring — `# ring overflow: dropped N
  oldest records` (`:1148`–`:1168`).
- `PoRegisterPowerSettingCallback`:
  - `GUID_CONSOLE_DISPLAY_STATE` — всегда (`:1843`);
  - `GUID_LOW_POWER_EPOCH` — если удалось прочитать сам GUID из
    ntoskrnl `.rdata` по RVA `0x147C0` (`ReadEpochGuid` `:1610`);
  - callback только сигналит событие и кладёт значение; поток делает свежий
    сэмпл и пишет `src=display` / `src=display2` / `src=epoch`
    (`DisplayCallback` `:1206`, `EpochCallback` `:1224`, `:1378`–`:1454`).
- Версия: `RtlGetVersion().dwBuildNumber == 26100` и
  `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\UBR` из набора
  `{4343, 4349}` (`gAllowedUbr` `:119`, `ReadUbr` `:501`, проверка
  `:1713`). Не совпало — в журнал `version mismatch` с build/UBR, глобалы
  не читаются.
- UBR-независимая проверка правдоподобия (`ReadValues` `:851`): сначала
  читается `nt!PpmPlatformStates`, проверяется kernel-VA, выравнивание на 8
  и `MmIsAddressValid`; затем `StateCount` должен быть в `1..8`. Иначе —
  `# elishnt sanity fail ...`, дальнейших чтений и продолжения нет
  (`:863`–`:886`).
- `Guard`: если `Parameters\Guard != 0` — `guard=1 blocked`, чтения нет
  (`:1735`). Если `0` — `Guard=1` + `ZwFlushKey` до первого чтения
  (`:1748`), и `Guard=0` + flush только после успешного первого полного
  цикла (`:1818`). При падении/ошибке первого цикла `Guard` остаётся `1`.
- База ntoskrnl: `ZwQuerySystemInformation(SystemModuleInformation)` с
  поиском `ntoskrnl` (`QueryNtBase` `:661`), cross-check
  `MmGetSystemRoutineAddress(L"PsInitialSystemProcess") - RVA` (`:717`).
  PE проверяется на MZ/PE/ARM64/PE32+ (`ValidateImage` `:730`), все целевые
  RVA — на попадание в недискардабельную секцию (`RvaInImage` `:761`,
  `CheckRvas` `:821`); целевые секции (`.data`, `ALMOSTRO`, `.rdata`) —
  nonpaged.
- Все чтения — `MmIsAddressValid` на обоих концах + `__try/__except`
  (`SafeRead8/32/64/Bytes` `:540`–`:599`). Записей в ntoskrnl/MMIO нет.
- PnP/WDM-каркас: `AddDevice` `:1905`, `DispPnp` `:1938`, `DispPower`,
  `DispCreateClose`, `Unload`; STOP/REMOVE останавливают поток, сбрасывают
  журнал и снимают callbacks (`Stop` `:1864`).
- `elishnt_system.cmd` — создание/удаление `Enum\ROOT\ELISHNT\0000` от
  SYSTEM по шаблону elishobs.
- `INSTALL.md` — установка, первый запуск **без kd**, формат журнала,
  проверка Guard, откат; `evidence\RVA-EVIDENCE.md` — доказательства RVA;
  `evidence\ROUND4-STATIC.md` — статические доказательства раунда 4
  (гейт, единственная точка I/O, ёмкость ring).

---

## 2.1. Правки по результатам независимой проверки

Номера строк в §2.1–§2.3 — по исходнику на момент соответствующего раунда;
после раунда 4 они сдвинулись. Ссылки на `evidence\elishnt.disasm.txt` там —
по прежним сборкам (файл пересобран под раунд 4). Актуальные номера — в
§2.4 и §9. Код, описанный в §2.1–§2.2, в раундах 3–4 не менялся, кроме
перечисленного в §2.3/§2.4. В частности, описанный ниже режим display off
(ожидание 60 с без опроса) заменён в §2.3 на 30 с + read-only sleeptick, а
запись во сне — в §2.4 на ring-only.

Источник: задание «внеси три правки по результатам независимой проверки» от
2026-11-06 и независимая проверка, сообщившая реальные
`CurrentBuild=26100`, `UBR=0x10FD (4349)`. Устройство в этой роли недоступно,
поэтому UBR 4349 — **ФАКТ независимой проверки**, а не локальное измерение;
локально подтверждены только PDB/kd-совпадение RVA и сборка.

### 2.1.1. UBR 4349 и sanity-проверка без привязки к UBR

**Что изменено:**

- Вместо `EXPECTED_UBR 4343` — массив `gAllowedUbr[] = {4343, 4349}`
  (`src\elishnt.c:104`), проверка `UbrAllowed()` `:1437`, гейт `:1509`.
- В журнал при mismatch пишутся `build`, `ubr`, `ubr_hex` и ожидаемый набор
  (`:1509`–`:1522`).
- В заголовок успешного старта выводятся `build`, `ubr`, `ubr_hex`,
  `ntsize`, `timestamp` одной строкой (`LogStartHeader` `:1360`,
  `:1365`–`:1377`).
- В `ReadValues` (`:782`) порядок изменён: **сначала** `PpmPlatformStates`
  и `StateCount` (`:794`–`:817`), только потом остальные глобалы
  (`:819`–`:842`) и `RefCount` (`:844`). Проверки: kernel-VA
  (`IsKernelVa`), `(P & 7) == 0`, `MmIsAddressValid(P)`, затем
  `StateCount ∈ [1..8]` (`SANE_STATE_COUNT_MIN/MAX` `:106`–`:107`).
- При неправдоподобии (указатель не kernel-VA/не выровнен/не mapped **или**
  `StateCount` вне `1..8`) `ReadValues` возвращает `FAIL_SANITY` (`:779`),
  `LogReadError` пишет `# elishnt sanity fail: PpmPlatformStates=0x...
  pointer/StateCount implausible; no further reads` (`:1122`–`:1127`),
  поток останавливается; в первом цикле `Guard` остаётся `1`
  (`Start` `:1603`–`:1608`).

**Доказательства:**

- **ФАКТ (исходник):** `src\elishnt.c:104` — оба UBR; `:1509` — гейт;
  `:801`–`:802` — плохой указатель → `FAIL_SANITY`;
  `:813`–`:815` — диапазон `StateCount` и `FAIL_SANITY`.
- **ФАКТ (бинарь):** `evidence\elishnt.disasm.txt:1132` —
  `mov w8, #0x10f7` (4343); `:1135` — `mov w8, #0x10fd` (4349).
  `ReadValues` по `0x140004e04` (`:3976`): `:3990`/`:3993` — загрузка
  `0xE08AD0`; `:4030`/`:4032` — `sub w9,w8,#9` + `cmn w9,#9`
  (диапазон 1..8); `:4014` — `and x8, x21, #0xffff800000000007`
  (kernel-VA + выравнивание). Это статическое доказательство кода, не
  runtime-поведения.
- **ГИПОТЕЗА:** `StateCount ∈ 1..8` — достаточный признак «того самого»
  `_PPM_PLATFORM_STATES`; в kd-логе с планшета
  `C:\kd\out-20261106-2003.log:363` наблюдалось `3` (независимая проверка
  относит это ядро к 26100.4349). Но проверка «неверный, но валидный
  указатель → count вне 1..8» статистическая, не криптографическая.
  Окончательно подтверждается только запуском.

### 2.1.2. Наблюдатель не мешает сну

**Что изменено (`ThreadProc`, `src\elishnt.c:1156`):**

- При `DisplayValue == 0` (и уже известном состоянии display) таймаут
  ожидания — 60 с (`DISPLAY_OFF_WAIT_100NS` `:119`, `:1175`–`:1180`), а
  периодический сэмпл не выполняется: ветка обычного опроса требует
  `!DisplayOff` (`:1267`). Пробуждение — только `StopEvent`/`WakeEvent`
  (display/epoch callback), таймаут 60 с — страховка.
- При display on — прежний опрос раз в `IntervalMs`.
- При событии display — немедленный сэмпл `src=display` (`:1228`–`:1239`);
  если новое значение не 0, ставится дедлайн `+2 с`
  (`POST_ON_SAMPLE_100NS` `:123`, `:1232`–`:1234`), и по нему пишется
  `src=display2` (`:1250`–`:1262`). Событие epoch сэмплируется сразу
  (`:1243`–`:1247`).
- Периодический `FlushLog` — 5 с при display on и 30 с при display off
  (`FLUSH_PERIOD_ON/OFF_100NS` `:117`–`:118`, выбор `:1277`–`:1282`);
  событийные записи flush'атся немедленно.
- Пока display-callback не зарегистрировался (`DisplayHandle == NULL`) или
  ещё не пришёл (`DisplayKnown == FALSE`), опрос ограничен снизу 5 с:
  `DISPLAY_UNKNOWN_WAIT_100NS` `:120`–`:122`, условие `:1185`–`:1188`.
  Это не отменяет событийные сэмплы: callback будит поток немедленно.
  Состояние «off» по-прежнему только `DisplayKnown && DisplayValue == 0`
  (`:1175`, `:1216`).

**Доказательства:**

- **ФАКТ (исходник):** `src\elishnt.c:1175`–`:1198` — выбор 60 с/Interval;
  `:1267` — обычный сэмпл только при `!DisplayOff`; `:1278` — 30 с/5 с;
  `:155` и `:1002` — `SRC_DISPLAY2`.
- **ФАКТ (бинарь):** `evidence\elishnt.disasm.txt:11946`/`:11947` —
  `mov w8,#0x4600` + `movk w8,#0x23c3` = `0x23C34600` = 60 с;
  `:12181`/`:12184` — `0xA300` + `movk #0x11e1` = `0x11E1A300` = 30 с;
  `:12032`/`:12033` — `0x2D00` + `movk #0x131` = `0x01312D00` = 2 с;
  `:11929`/`:11930` — `0x2FAF080` = 5 с (нижняя граница при неизвестном
  display), сравнения `:11927` и `:11943`.
- **ГИПОТЕЗА:** `PoRegisterPowerSettingCallback(GUID_CONSOLE_DISPLAY_STATE)`
  вызывает callback при регистрации с текущим значением, поэтому
  `DisplayKnown` станет TRUE сразу. Если нет — опрос идёт не чаще раза в
  5 с (а не 500 мс) до первого callback'а; это гарантирует, что
  неизвестное состояние экрана не держит CPU активным. Проверить можно
  только на устройстве (`display=`/`src=sample` в журнале).

### 2.1.3. Долговечность журнала

**Что изменено:**

- `ZwCreateFile` в `LogWrite` открывает журнал с доступом
  `FILE_APPEND_DATA | FILE_WRITE_DATA | SYNCHRONIZE` (write-доступ нужен
  `ZwFlushBuffersFile`) и опциями
  `FILE_SYNCHRONOUS_IO_NONALERT | FILE_NON_DIRECTORY_FILE |
  FILE_WRITE_THROUGH` (`src\elishnt.c:928`–`:935`).
- После успешной записи на событиях display/epoch (а также start/stop/ошибки)
  вызывается `ZwFlushBuffersFile` (`:955`–`:966`); периодические тики
  передают `Flush=FALSE` (`:1281`) и дополнительный flush не делают.
- `FlushLog` (`:1015`) теперь ведёт `LastGood` (`:1050`): `FlushedSeq`
  сдвигается только на последнюю **полностью** отформатированную запись
  (`:1047`–`:1070`). При `B.Ovf` частичная запись откатывается
  (`:1057`–`:1063`), блок не переписывается целиком на следующем flush'е.
  Это исправляет прежний баг: при `B.Ovf` `FlushedSeq` не двигался, и
  следующий flush писал те же записи повторно.

**Доказательства:**

- **ФАКТ (исходник):** `src\elishnt.c:934` — `FILE_WRITE_THROUGH`;
  `:960` — `ZwFlushBuffersFile`; `:1069` — `FlushedSeq = LastGood`.
- **ФАКТ (бинарь):** `evidence\elishnt.disasm.txt:3276` — `mov w8,#0x62`
  (`FILE_WRITE_THROUGH|FILE_SYNCHRONOUS_IO_NONALERT|FILE_NON_DIRECTORY_FILE`);
  `pe.txt` — импорт `ZwFlushBuffersFile`; в `LogWrite` на `0x14000438c`
  стоит `tst w21,#0xff` и условный вызов `ZwFlushBuffersFile`
  (`evidence\elishnt.disasm.txt:3308`–`:3315`).
- **ГИПОТЕЗА:** `FILE_WRITE_THROUGH` + `ZwFlushBuffersFile` гарантируют
  доставку на диск при штатном завершении записи; при внезапном
  отключении питания/падении ядра между `ZwWriteFile` и flush последняя
  строка может не дойти. Аппаратно это не проверялось.

**Раунд 2:** независимая проверка нашла здесь блокер — при
`FILE_APPEND_DATA | FILE_WRITE_DATA` и `ByteOffset = NULL` запись идёт с
текущей позиции (0 после `ZwCreateFile`) и затирает начало журнала.
Исправлено передачей `FILE_WRITE_TO_END_OF_FILE`; права не менялись, т.к.
`FILE_WRITE_DATA` нужен `ZwFlushBuffersFile`. Подробности и diff — §2.2.

### 2.1.4. Сводный diff (по смыслу)

```
- #define EXPECTED_UBR 4343UL
+ static const ULONG gAllowedUbr[] = { 4343UL, 4349UL };
+ if (V->StateCount < 1 || V->StateCount > 8) { FAIL_SANITY; return FALSE; }

- Timeout.QuadPart = -((LONGLONG)E->IntervalMs * 10000LL);
+ Wait100ns = DisplayOff ? 60s : IntervalMs;
+ if (!DisplayOff && PostOnPending) Wait100ns = min(Wait100ns, PostOnAt - now);
+ if (!DisplayOff && !DidDisplay && !DidEpoch && !DidPostOn) { normal sample }

- FILE_SYNCHRONOUS_IO_NONALERT | FILE_NON_DIRECTORY_FILE,
+ FILE_SYNCHRONOUS_IO_NONALERT | FILE_NON_DIRECTORY_FILE | FILE_WRITE_THROUGH,
+ if (Flush) ZwFlushBuffersFile(File, &Iosb);

- if (B.Ovf) { SbStr("# log buffer overflow..."); break; }
- if (LogWrite(...) && !B.Ovf) E->FlushedSeq = Head;
+ LastGood = Last;
+ ... FormatRecord; if (B.Ovf) { rollback partial; break; } LastGood = S;
+ if (LogWrite(...)) E->FlushedSeq = LastGood;
```

Полные исходники — `src\elishnt.c`; старые значения и новые строки
перечислены в §2.1.1–§2.1.3.

### 2.2. Правки раунд 2

**Что изменено:**

- **Append-блокер журнала (найден независимой проверкой).** `LogWrite`
  по-прежнему открывает `\SystemRoot\elishnt.log` с `FILE_APPEND_DATA |
  FILE_WRITE_DATA | SYNCHRONIZE` (`src\elishnt.c:928`–`:935`), но
  `ZwWriteFile` теперь получает `ByteOffset` с
  `LowPart=FILE_WRITE_TO_END_OF_FILE (0xFFFFFFFF)`, `HighPart=-1`
  (`:940`–`:949`). Права не менялись: `FILE_WRITE_DATA` нужен
  `ZwFlushBuffersFile` (`:960`). По результатам независимой проверки, без
  этого при обоих правах и `ByteOffset=NULL` запись шла с текущей позиции
  (0 после открытия) и затирала начало `elishnt.log`.
  `FILE_WRITE_TO_END_OF_FILE` — макрос WDK (`wdm.h:7951`, значение
  `0xffffffff`).
- **Опрос при неизвестном display.** В `ThreadProc` таймаут регулярного
  опроса не меньше 5 с, если `DisplayHandle == NULL` (callback не
  зарегистрировался) или `DisplayKnown == FALSE` (значение ещё не пришло):
  `DISPLAY_UNKNOWN_WAIT_100NS` (`:120`–`:122`), условие `:1185`–`:1188`.
  При известном display on остаётся `IntervalMs` (500 мс), display off —
  прежние 60 с ожидания событий.
- **INF.** В шапке `elishnt.inf:2`–`:3` указаны оба UBR: 4343/4349
  (`0x10F7`/`0x10FD`).

**Доказательства:**

- **ФАКТ (исходник):** `src\elishnt.c:945` — `Offset.LowPart =
  FILE_WRITE_TO_END_OF_FILE`; `:946` — `Offset.HighPart = -1`;
  `:948`–`:949` — `ZwWriteFile(..., &Offset, NULL)`; `:929` — права
  `FILE_APPEND_DATA | FILE_WRITE_DATA | SYNCHRONIZE`.
- **ФАКТ (бинарь):** `evidence\elishnt.disasm.txt:3292` —
  `movi v0.2d, #0xffffffffffffffff` (обе половины −1); `:3297` —
  `add x7, sp, #0x18` (8-й аргумент `ByteOffset` — указатель, не NULL);
  `:3303` — `str d0, [sp, #0x18]`; `:3306` — вызов `ZwWriteFile`.
  Для 5-с границы: `:11929`/`:11930` — `0x2FAF080` (5 с),
  `:11927` — `cmp w9,#0x271` (IntervalMs ≥ 5000), `:11943` —
  `cmp w9,#0x270` (ветка `DisplayHandle == NULL`).
- **ФАКТ (INF):** `elishnt.inf:2`–`:3` — `26100.4343 / 26100.4349
  (UBR 0x10F7 / 0x10FD)`.
- **ФАКТ (сборка):** `out\build.log` — `clang exit: 0`,
  `lld-link exit: 0`; `out\pe.txt` — ARM64/NATIVE, импорты только
  ntoskrnl/HAL, `ZwFlushBuffersFile` на месте; SHA1 sys раунда 2
  `ef04c0a1aa302cc1b72f7a15cca5caa799b38216` (текущий — §1/§2.3).
- **ГИПОТЕЗА:** `FILE_WRITE_TO_END_OF_FILE` в `ByteOffset` —
  документированная семантика I/O manager «писать в конец»; на живом
  драйвере не проверялась (установка/запуск в этой роли запрещены).
  Проверка на устройстве: после двух стартов/нескольких событий начало
  `elishnt.log` должно сохранять прежние строки, а не перезаписываться.

**Diff (раунд 2, по смыслу):**

```
  FILE_APPEND_DATA | FILE_WRITE_DATA | SYNCHRONIZE,   // без изменений
+ LARGE_INTEGER Offset;
+ Offset.LowPart  = FILE_WRITE_TO_END_OF_FILE; // 0xFFFFFFFF
+ Offset.HighPart = -1;
- ZwWriteFile(File, ..., (PVOID)Text, Len, NULL, NULL);
+ ZwWriteFile(File, ..., (PVOID)Text, Len, &Offset, NULL);

+ #define DISPLAY_UNKNOWN_WAIT_100NS (5LL * 10000000LL)
  Wait100ns = (LONGLONG)E->IntervalMs * 10000LL;
+ if ((!E->DisplayHandle || !E->DisplayKnown) &&
+     Wait100ns < DISPLAY_UNKNOWN_WAIT_100NS) {
+     Wait100ns = DISPLAY_UNKNOWN_WAIT_100NS;
+ }

  ; elishnt.inf
- ; ... Windows ARM64 26100.4343.
+ ; ... Windows ARM64 26100.4343 / 26100.4349
+ ; (UBR 0x10F7 / 0x10FD).
```

### 2.3. Правки раунд 3

**Контекст.** По результатам первого прогона на планшете (сообщение
координатора) драйвер работает, но журнал показал только первые ~6 с сна:
при `DisplayKnown && DisplayValue == 0` поток не опрашивал глобалы, а ждал
только событий с таймаутом 60 с, поэтому после засыпания записей не было.

**Что изменено:**

- **Таймаут ожидания в сне — 30 с.** `DISPLAY_OFF_WAIT_100NS` изменён с 60 с
  на `30LL * 10000000LL` (`src\elishnt.c:125`–`:128`), используется в ветке
  display off (`:1229`–`:1235`). Остальные таймауты (5 с для неизвестного
  display, 2 с после включения) не менялись.
- **Read-only sleeptick по таймауту.** Если `DisplayOff` и ожидание
  завершилось именно `STATUS_TIMEOUT` (флаг `TimedOut`, `:1259`), без
  одновременных display/epoch событий, поток вызывает прежний
  `ReadValues` (`:1319`) — только чтение уже проверенных глобалов, никаких
  записей в ядро/MMIO. Новых RVA и новых чтений глобалов нет
  (`ReadValues` `:793`–`:871` не менялся).
- **Запись только при изменении.** Свежие значения сравниваются с полями
  последней записи ring, восстановленными `LastRecordValues` (`:921`–`:938`),
  через `DiffValues` (`:873`). Если `Changed != 0` — добавляется запись
  `src=sleeptick` (`SRC_SLEEPTICK = 6`, `:165`; `AppendRecord` `:1326`–
  `:1327`) и сразу `FlushLog(E, TRUE)` (`:1330`): файл открыт с
  `FILE_WRITE_THROUGH` (`:961`–`:968`), плюс явный `ZwFlushBuffersFile`
  (`:993`). Если изменений нет — записи и лишнего flush нет.
- **Ошибка чтения — один раз за сон.** При неудачном `ReadValues` по
  таймауту ставится `SleepReadFailed = TRUE` (`:228`, `:1320`) и пишется
  ровно одна строка `# elishnt sleeptick read fail=<fail> addr=0x<addr> at
  T=<ISO>` (`LogSleepReadFail` `:1178`–`:1193`, формат `:1185`–`:1191`).
  Дальше в этом сне чтения не выполняются: условие `!E->SleepReadFailed`
  (`:1313`–`:1314`). Защёлка снимается только при включении экрана
  (`:1288`–`:1292`) и инициализируется на старте (`:1564`). Общий
  `read-error`/`sanity fail` и остановка потока (`ReadOrLog` `:1198`) для
  таймаута **не** используются, поток продолжает ждать события.
- **События display/epoch/Stop без изменений.** display/display2/epoch
  пишутся и флашатся как раньше (`:1284`–`:1298`, `:1300`–`:1306`,
  `:1336`–`:1349`), Stop — `:1372`–`:1373`. Для sleeptick добавлена только
  ветка формата `src=sleeptick` в `FormatRecord` (`:1038`–`:1039`); в
  журнале при `DisplayKnown && DisplayValue == 0` новых типов записей,
  кроме `sleeptick`, нет. Периодический flush (5 с / 30 с) не менялся
  (`:1363`–`:1369`).

**Доказательства:**

- **ФАКТ (исходник):** `src\elishnt.c:128` — `DISPLAY_OFF_WAIT_100NS`
  `(30LL * 10000000LL)`; `:1308`–`:1334` — блок sleeptick (условие
  `DisplayOff && TimedOut && !DidDisplay && !DidEpoch && !SleepReadFailed`);
  `:1319` — `ReadValues`; `:1323`–`:1324` — сравнение с последней записью;
  `:1326`–`:1330` — `AppendRecord(...SRC_SLEEPTICK...)` + `FlushLog(E,TRUE)`;
  `:1320`–`:1321` — `SleepReadFailed=TRUE` + `LogSleepReadFail`;
  `:921`–`:938` — `LastRecordValues`; `:165` — `SRC_SLEEPTICK 6`.
- **ФАКТ (бинарь, `evidence\elishnt.disasm.txt` снят с этой сборки):**
  - `:12096`–`:12099` — `ldr w9,[x19,#0xe4]` (DisplayValue), затем
    `mov w8,#0xa300` + `movk w8,#0x11e1,lsl #16` = `0x11E1A300` =
    300 000 000 (30 с в единицах 100 нс); при `DisplayValue == 0` (`cbz
    w9`) это значение уходит на общий clamp таймаута (`:12121`–`:12133`);
  - `:12109`–`:12110` — `mov #0xf080` + `movk #0x2fa` = `0x2FAF080` (5 с,
    неизвестный display; не менялось);
  - `:12257`–`:12258` — `ldrb w8,[x19,#0xf8]` (`SleepReadFailed`) и
    `cbz` на sleeptick-ветку при нуле;
  - `:12388` — `bl 0x140004e0c` (`ReadValues`) в этой ветке;
  - `:12399`–`:12422` — вычисление `(WriteSeq-1) & 0xfff`, `*0x38`, чтение
    полей последней записи и сравнение; `:12422` — `b.eq` в обход записи
    при равенстве;
  - `:12514`–`:12518` — `mov w8,#6` и `strb w8,[x9,#0x2c]` (поле `Src`
    записи = `SRC_SLEEPTICK`);
  - `:12247`–`:12249` — общий выход обеих веток: `mov w1,#1` + `bl
    0x1400088f0` (`FlushLog(E, TRUE)`);
  - `:12424`–`:12426` — `ldr x10,[x19,#0xd0]` (`LogBuf`), `mov w8,#1`,
    `strb w8,[x19,#0xf8]` — защёлка ошибки выставляется до записи строки;
  - `:12209` — `strb wzr,[x19,#0xf8]` в ветке display on (сброс защёлки
    при включении экрана; рядом `:12211` — `PostOnPending=1`).
  - `out\elishnt.map:92` — литерал
    `??_C@_0BP@OAFGBIKP@?$CD?5elishnt?5sleeptick?5read?5fail?$DN?$AA@`
    по адресу `0x14000f2a8` (строка `sleeptick read fail`); в
    `.rdata` по `0x14000f2a8` лежит `# elishnt sleeptick read fail=`.
- **ФАКТ (сборка раунда 3; текущая — §1):** `out\build.log:61` —
  `clang exit: 0`; `:62` — `lld-link exit: 0`; `:222` — `SYS: 62464 bytes`.
  `out\pe.txt` — ARM64, `IMAGE_SUBSYSTEM_NATIVE`, `SizeOfImage=0x13000`,
  `TimeDateStamp=0x6AEE2DBD`, импорты только ntoskrnl/HAL,
  `ZwFlushBuffersFile` и `KeQueryPerformanceCounter` на месте.
  SHA1 sys `b058a851793ef28ed468c9a7f3e60c43037b90ab`, source
  `1c5f1da18d8de813eea738b8b9106f8bc71278af` (`sha1`, `sha1.txt`,
  `out\sha1`, `out\sha1.txt`).
- **ГИПОТЕЗА (раунд 3; заменена §2.4):** на живом драйвере при
  погашенном экране журнал будет пополняться не чаще раза в 30 с и только
  при реальном изменении значений; при сбое чтения появится ровно одна
  строка `sleeptick read fail`, после чего до включения экрана чтений не
  будет. Установка/запуск в этой роли запрещены, поэтому проверка —
  следующий прогон на планшете.

**Diff (раунд 3, по смыслу):**

```
- #define DISPLAY_OFF_WAIT_100NS (60LL * 10000000LL)
+ #define DISPLAY_OFF_WAIT_100NS (30LL * 10000000LL)

+ #define SRC_SLEEPTICK 6
+ BOOLEAN SleepReadFailed;

+ static BOOLEAN LastRecordValues(PEXT E, PVALUES V) { ... ring[WriteSeq-1] ... }
+ static VOID LogSleepReadFail(PEXT E, ULONG FailId, ULONG64 FailAddr, ...) { ... }

  St = KeWaitForMultipleObjects(...);
  if (St == STATUS_WAIT_0) break;
+ TimedOut = (St == STATUS_TIMEOUT);

+ if (DisplayOff && TimedOut && !DidDisplay && !DidEpoch &&
+     !E->SleepReadFailed) {
+     if (!ReadValues(E, &V, &FailId, &FailAddr)) {
+         E->SleepReadFailed = TRUE;
+         LogSleepReadFail(E, FailId, FailAddr, &Now);
+     } else {
+         Changed = LastRecordValues(E, &Last) ? DiffValues(&Last, &V)
+                                              : 0xFFFFFFFFUL;
+         if (Changed != 0) {
+             AppendRecord(E, &V, SRC_SLEEPTICK, 0, Changed, &Now, &Qpc);
+             E->Prev = V; E->HavePrev = TRUE;
+             FlushLog(E, TRUE); E->LastFlush = Now;
+         }
+     }
+ }

+ } else if (R->Src == SRC_SLEEPTICK) {
+     SbStr(B, " src=sleeptick");
```

---

### 2.4. Правки раунд 4

**Контекст.** Наблюдение на планшете (сообщение координатора): во сне
(display off) каждый sleeptick (30 с) с изменением писал запись в
`\SystemRoot\elishnt.log` и вызывал `ZwFlushBuffersFile`. Это дисковая
активность UFS, которая, по гипотезе, сама кратковременно удерживает
DRIPS: `engaged` мигает, на тиках с записью видны бит 6 и
`ref2=0x40000001`. Задание: пока `DisplayOff==TRUE`, никаких обращений к
файловой системе (`ZwCreateFile`/`ZwWriteFile`/`ZwFlushBuffersFile`) и
никакой записи в реестр; данные — только в ring в памяти; сброс
накопленного при включении экрана (`DisplayValue != 0`, сразу после первого
сэмпла) и при Stop. Параметр
`Services\elishnt\Parameters\SleepFlush` (DWORD, default 0): `1` — старое
поведение (писать на диск во сне).

**Что изменено:**

1. **Параметр `SleepFlush`.** `OpenParams` читает его вместе с `Guard`,
   `IntervalMs`, `LogLines` (`src\elishnt.c:462`, `:492`), default 0
   (`:475`). В `Start` — строго `SleepFlush = (значение == 1)` (`:1700`):
   ровно `1` включает старое поведение, `0` (и любое другое значение) —
   новое. В шапке журнала печатается `sleepflush=0|1` (`:1573`–`:1574`).
2. **Единый гейт.** `SleepIoSuppressed(E)` истинно, когда
   `DisplayKnown && DisplayValue == 0 && !SleepFlush && !Stopping`
   (`:403`–`:408`). Гейт стоит:
   - в `LogWrite` до `ZwCreateFile` — при истине текст копируется в
     `DeferBuf` (1 КиБ) и функция возвращает FALSE (`:1015`–`:1018`);
   - в `FlushLogEx` до `FlushDeferred`/форматирования — при истине
     немедленный `return`, ни одного `Zw*` (`:1138`).

   Поскольку `LogWrite` — единственное место в образе, где вызываются
   `ZwCreateFile`/`ZwWriteFile`/`ZwFlushBuffersFile` (доказательство —
   `evidence\ROUND4-STATIC.md` §1–3), при display off файловых операций
   нет вообще. Оговорка: `Start` (Guard, версия, заголовок) выполняется до
   первого display-callback, когда `DisplayKnown == FALSE`; это однократная
   инициализация, а не сон. Позже записи в реестр выполняются только в
   `Start` (`Guard`); в потоке их нет.
3. **Sleeptick — только ring.** По таймауту 30 с чтение `ReadValues`
   остаётся. При изменении `AppendRecord(...src=sleeptick...)` пишет
   только в ring (`:1427`–`:1428`); `FlushLog(TRUE)` выполняется только
   если гейт открыт (`:1431`–`:1434`). Периодический flush при display off
   тоже не вызывается (`:1466`–`:1473`). `Flush=TRUE` внутри `LogWrite`
   при display off не доходит до `ZwFlushBuffersFile`.
4. **Диагностика — в память.** `# elishnt sleeptick read fail=...` и любые
   `#`-строки, возникшие во сне, копятся в `DeferBuf` (1024 Б, `:239`,
   `:413`–`:432`) и пишутся первым же разрешённым сбросом
   (`FlushDeferred` `:1115`–`:1123`). Ёмкости 1 КиБ заведомо хватает: во сне
   это одна строка на неудачный sleeptick (защёлка `SleepReadFailed`,
   `:1421`) плюс, реже, `read-error` события.
5. **Сброс при включении экрана.** После первого сэмпла по событию
   display с `DisplayValue != 0` вызывается `FlushLogEx(E, TRUE, TRUE)`
   (`:1389`): `DrainAll` игнорирует `LogLines` и пишет пачки, пока
   `WriteSeq != FlushedSeq` (`:1155`, `:1193`). Порядок — самые старые
   первыми; потери возможны только при переполнении ring (п. 7). Событие
   display=0 само по себе в диск не пишется (остаётся в ring при
   `SleepFlush=0`) — следующий дисковый I/O только при пробуждении/Stop.
6. **Stop.** `Stopping=TRUE` до остановки потока (`:1869`), затем
   `FlushLogEx(E, TRUE, TRUE)` (`:1888`) и строка `# elishnt stop`; в конце
   `Stopping=FALSE` (`:1892`). Это единственный обход гейта, кроме
   `SleepFlush=1`, и он прямо требуется заданием. Поток при выходе тоже
   делает `DrainAll` (`:1478`), но при display off без `Stopping` она
   подавлена.
7. **Ёмкость.** Ring: `RING_RECORDS=4096` (`:127`) × 56 Б = 229 376 Б; при
   1 записи/30 с это 34,1 ч, час = 120 записей = 6 720 Б. Буфер журнала
   `LOG_BUF_SIZE=96 КиБ` (`:128`); форматированная строка — не более 222 Б,
   час = 120×222 = 26 640 Б (запас 3,6×), т.е. записи часового сна
   дренируются одной пачкой (одним `LogWrite` на записи; диагностическая
   строка, если была, — отдельным `LogWrite`). `LogLines` (default 64)
   больше не ограничивает сброс при
   пробуждении/Stop. При переполнении ring (более 4096 неотданных записей)
   в начало следующего блока пишется
   `# ring overflow: dropped N oldest records`, теряются самые старые
   (`:1148`–`:1168`), как и требовалось.
8. **Что не менялось.** Набор читаемых глобалов/RVA, sanity, Guard,
   version gate, callbacks, таймауты 30/5/2 с, формат записей (`src=...`),
   `FILE_WRITE_THROUGH` и `ZwFlushBuffersFile` для обычных (не во сне)
   событий. Чтения глобалов во сне остались — они не делают I/O.
   Единственное отличие и при `SleepFlush=1`: `LogLines` больше не
   отбрасывает старые записи, а ограничивает размер одной пачки; остаток
   уходит следующими сбросами (при пробуждении/Stop — всё сразу).
   `INSTALL.md` обновлён под новое поведение и `SleepFlush`.

**Доказательства:**

- **ФАКТ (исходник):** `SleepIoSuppressed` `src\elishnt.c:403`–`:408`;
  гейт `LogWrite` `:1015`–`:1018`; гейт `FlushLogEx` `:1138`;
  sleeptick-запись `:1427`–`:1428` и её условный flush `:1431`–`:1434`;
  периодический flush под гейтом `:1466`–`:1473`; `DrainAll` при
  display on `:1389`, при выходе потока `:1478`, при Stop `:1888`;
  `Stopping` `:1869`/`:1892`; `SleepFlush` `:492`/`:1700`;
  ring overflow `:1148`–`:1168`.
- **ФАКТ (бинарь, `evidence\elishnt.disasm.txt` снят с этой сборки):**
  - `:3330`, `:3346`, `:3355` — единственные ссылки на импорт-танки
    `ZwCreateFile`/`ZwWriteFile`/`ZwFlushBuffersFile`, все три внутри
    `LogWrite` (`0x140004340`); в `ThreadProc` (`0x14000ceac`) прямых
    вызовов `Zw*` нет: файловый I/O идёт только через `LogWrite`/
    `FlushLogEx`, остальные прямые `bl` — `ReadValues`, `LogReadError`,
    `SbTime` (`ROUND4-STATIC.md` §1).
  - `:3297`–`:3301` — `SleepFlush`/`Stopping`; `:3390`–`:3396` —
    `DisplayKnown`/`DisplayValue` и переход в `DeferAppend` (memcpy), а не
    в `ZwCreateFile`.
  - `:8641`–`:8650` и `:12200`–`:12204` — тот же гейт в `FlushLogEx`:
    при display off ветка уходит в epilogue `0x14000ce64`, не доходя до
    `FlushDeferred`/`LogWrite`.
  - `:12340`–`:12358` — при `DisplayValue!=0` `w2=1` (`DrainAll`) и
    `FlushLogEx(E,1,1)` после первого сэмпла; при `==0` `w2=0`.
  - `:12675`–`:12685` — sleeptick: при display off (`DisplayKnown!=0`,
    `DisplayValue==0`, `SleepFlush==0`, `Stopping==0`) переход в
    `0x14000d194` в обход `FlushLogEx`.
  - `:12464`–`:12472` — периодический flush под тем же гейтом.
  - `:3066`, `:3097`–`:3100`, `:3258`–`:3260` — `Stop`:
    `Stopping=1`, `FlushLogEx(E,1,1)`, `LogWrite("# elishnt stop",...,TRUE)`,
    затем `Started=0`/`Stopping=0`.
  - `:1043`–`:1050` — `SleepFlush = (значение == 1)` (`cset w8,eq`) и
    запись в `[x19,#0x28]`.
  - `out\elishnt.map` — литерал
    `??_C@_0BK@FKKIAMKD@?$CD?5ring?5overflow?3?5dropped?5?$AA@`
    по `0x14000f3a8`; в `.rdata` лежит `# ring overflow: dropped `.
- **ФАКТ (сборка):** `out\build.log:61` — `clang exit: 0`; `:62` —
  `lld-link exit: 0`; `:222` — `SYS: 62976 bytes`. `out\pe.txt` — ARM64,
  `IMAGE_SUBSYSTEM_NATIVE`, `SizeOfImage=0x13000`,
  `TimeDateStamp=0x6AEE375E`, импорты только ntoskrnl/HAL,
  `ZwFlushBuffersFile` на месте. SHA1 sys
  `f9c0a3b8bb85117186e08c40fc6e32be3be34940`, source
  `b1185ae77c4c264332367924b75242b1e50b9f21` (`sha1`, `sha1.txt`,
  `out\sha1`, `out\sha1.txt`).
- **ГИПОТЕЗА (не проверено на устройстве):** после этих правок во сне не
  будет ни открытия `elishnt.log`, ни `ZwFlushBuffersFile`; дисковая
  активность UFS на тиках исчезнет, и `engaged`/бит 6/`ref2` перестанут
  мигать на 30-секундных тиках. Проверка — следующий прогон на планшете
  (установка/запуск в этой роли запрещены).

**Diff (раунд 4, по смыслу):**

```
+ #define DEFER_BUF_SIZE 1024UL
+ ULONG SleepFlush;  BOOLEAN Stopping;
+ char DeferBuf[DEFER_BUF_SIZE];  ULONG DeferLen;
+ static BOOLEAN SleepIoSuppressed(E) {
+     if (E->SleepFlush) return FALSE;
+     if (E->Stopping) return FALSE;
+     return E->DisplayKnown && E->DisplayValue == 0; }
+ static VOID DeferAppend(E, Text, Len) { ... в DeferBuf ... }
+ static BOOLEAN FlushDeferred(E) { ... LogWrite(DeferBuf, TRUE) ... }

  static BOOLEAN LogWrite(E, Text, Len, Flush) {
+     if (SleepIoSuppressed(E)) { DeferAppend(E, Text, Len); return FALSE; }
      ... ZwCreateFile / ZwWriteFile / ZwFlushBuffersFile ...

- static VOID FlushLog(E, Flush) { ... самые новые LogLines ... }
+ static VOID FlushLogEx(E, Flush, DrainAll) {
+     if (SleepIoSuppressed(E)) return;
+     if (!FlushDeferred(E)) return;
+     ... самые старые; Lost -> "# ring overflow: dropped N oldest records"
+     ... DrainAll: пачки, пока WriteSeq != FlushedSeq ... }
+ static VOID FlushLog(E, Flush) { FlushLogEx(E, Flush, FALSE); }

  ThreadProc:
+     if (DisplayValue != 0) { ... FlushLogEx(E, TRUE, TRUE); }   // wake
      ... sleeptick AppendRecord ...
+     if (!SleepIoSuppressed(E)) { FlushLog(E, TRUE); LastFlush = Now; }
+     if (!SleepIoSuppressed(E)) { ... периодический FlushLog ... }
+     FlushLogEx(E, TRUE, TRUE);                                  // exit

  Stop:
+     E->Stopping = TRUE;
+     FlushLogEx(E, TRUE, TRUE);  LogString("# elishnt stop");
+     E->Stopping = FALSE;

  OpenParams/Start:
+     RegGetDword(..., L"SleepFlush", &SleepFlush);   // default 0
+     E->SleepFlush = (SleepFlush == 1);
```

---

## 3. RVA: как вычислены

**ФАКТ:** PDB —
`C:\elish-pc\data\kd\sym\ntkrnlmp.pdb\7AE893B79C1948E20E2BF34293720B521\ntkrnlmp.pdb`,
GUID `{7AE893B7-9C19-48E2-0E2B-F34293720B52}`, age 6.
`llvm-pdbutil.exe` из `C:\Program Files\LLVM\bin` (LLVM 21.1.5).

Метод (`tools\dump-rva.ps1`):

1. `llvm-pdbutil dump --section-headers` — таблица секций PDB с
   `virtual address` (PE RVA секции).
2. `llvm-pdbutil dump --publics` — для каждого символа
   `addr = <section>:<offset>`, где номер секции 1-based, offset —
   **десятичный**.
3. `RVA = section_VA + offset`.

Секции: `.rdata` VA `0x1000`, `.data` VA `0xC00000`, `ALMOSTRO` VA `0xE07000`
(`evidence\pdb-sections.txt:7,9`; `:359,362`; `:375,378`).

| Символ | PDB public | section:offset | RVA |
|---|---|---|---|
| `PpmDripsStateIndex` | `pdb-publics.txt:74804` | `24:37296` | `0x00C091B0` |
| `PopDeepSleepDisengageReasonMask` | `:55418` | `24:1552864` | `0x00D7B1E0` |
| `PopPdcIdleResiliency` | `:20284` | `24:1567952` | `0x00D7ECD0` |
| `PopDeepSleepIsEngaged` | `:78740` | `24:1552825` | `0x00D7B1B9` |
| `PopDeepSleepIsEnabled` | `:90814` | `24:1552824` | `0x00D7B1B8` |
| `PopPlatformAoAc` | `:41700` | `24:357012` | `0x00C57294` |
| `PpmPlatformStates` | `:36558` | `25:6864` | `0x00E08AD0` |
| `PsInitialSystemProcess` (cross-check) | `:61874` | `25:6824` | `0x00E08AA8` |
| `GUID_LOW_POWER_EPOCH` (optional) | `:20766` | `1:79808` | `0x000147C0` |

`evidence\rva-check.txt` — механический вывод `tools\dump-rva.ps1`.

### 3.1. Живая проверка (kd-логи)

**ФАКТ:** `C:\kd\out-20261106-1844.log:48` —
`Kernel base = 0xfffff801`16400000`.

| Символ | Строка лога | Адрес в логе | Адрес − база | RVA |
|---|---|---|---|---|
| `PpmDripsStateIndex` | `:145` | `fffff801`170091b0` | `0xC091B0` | `0x00C091B0` |
| `PopDeepSleepDisengageReasonMask` | `:150` | `fffff801`1717b1e0` | `0xD7B1E0` | `0x00D7B1E0` |
| `PopPdcIdleResiliency` | `:174` | `fffff801`1717ecd0` | `0xD7ECD0` | `0x00D7ECD0` |
| `PopDeepSleepIsEngaged` | `:146` | `fffff801`1717b1b9` | `0xD7B1B9` | `0x00D7B1B9` |
| `PopDeepSleepIsEnabled` | `:151` | `fffff801`1717b1b8` | `0xD7B1B8` | `0x00D7B1B8` |
| `PopPlatformAoAc` | `:176` | `fffff801`17057294` | `0xC57294` | `0x00C57294` |
| `PpmPlatformStates` | `:185` | `fffff801`17208ad0` | `0xE08AD0` | `0x00E08AD0` |
| `StateCount` | `:154` | `ffff9005`eaac8000` = 3 | — | `+0x00` |

`ln` в том же логе: `:196` — `(fffff801`17057294) nt!PopPlatformAoAc`,
`:203` — `(fffff801`1717ecd0) nt!PopPdcIdleResiliency`.

**ФАКТ:** второй лог `C:\kd\out-20261106-2003.log:46` —
база `0xfffff801`ae200000`; `:342` idx `fffff801`aee091b0`,
`:814` mask `fffff801`aef7b1e0`, `:815` pdc `fffff801`aef7ecd0` — те же RVA
при другой базе.

### 3.2. RefCount: тип и живой offset

**ФАКТ (PDB types):** `_PPM_PLATFORM_STATES` — `StateCount` +0, `State` +0x80;
элемент `_PPM_PLATFORM_STATE` sizeof 512 (`0x200`); `RefCount` —
`volatile long` по +0x180 (`evidence\pdb-types.txt:22173,22175,22184,38195,38197`).

**ФАКТ (kd):** `C:\kd\out-20261106-2003.log:363` —
`dt nt!_PPM_PLATFORM_STATES` → `+0x000 StateCount : 3`, `:377` —
`+0x080 State : [1] _PPM_PLATFORM_STATE`; `:392` и `:408` —
`+0x180 RefCount` для двух состояний. Прямые чтения
`dd @$t1+0x80+0x400+0x180 L1` (`:816`, `:1539`) дали `40000001` и
`40000002` (`:821`, `:1541`). Это ровно формула
`PpmPlatformStates + 0x80 + i*0x200 + 0x180`, i=2.

### 3.3. RVA в собранном бинаре

**ФАКТ:** дизассемблер `evidence\elishnt.disasm.txt` (пересобран после
правок раунда 4; `ReadValues` по `0x140004f4c`, строка `:4058`) содержит:
`:4072`/`:4075` — `0xE08AD0` (указатель); `:4094`–`:4115` — проверки
указателя/`StateCount` 1..8; `:4134`–`:4136` — `0xC091B0`; `:4141`–`:4145` —
`0xD7B1B8` и `+0x28` → `0xD7B1E0`; `:4150`–`:4153` — `0xD7ECD0`;
`:4161`–`:4167` — `0xD7B1B9`; `:4184`–`:4188` — `0xC57294`;
`:4201`–`:4203` — `+0x200`.

**ГИПОТЕЗА / не проверено на живых данных:** `GUID_LOW_POWER_EPOCH` по RVA
`0x147C0`; в kd-логах его адреса нет. Драйвер читает 16 байт из `.rdata`
под теми же проверками, при неубедительных байтах callback не регистрирует
(`epoch_guid=no`). Если публичный символ — указатель, драйвер один раз
проверенно разыменовывает его.

---

## 4. Поведение драйвера

### 4.1. Start (PASSIVE)

1. Выделяет ring (4096×56 Б) и буфер журнала 96 КБ (`:1514`–`:1521`).
2. Открывает/создаёт `Services\elishnt\Parameters`, читает `Guard`,
   `IntervalMs`, `LogLines`, `SleepFlush` (`:462`, вызов `:1683`).
3. Версия: `RtlGetVersion` (`:1705`) + UBR (`:1708`); допускаются только
   `26100.4343` и `26100.4349` (`:1713`). Иначе `version mismatch` с
   build/UBR, без чтений, `STATUS_REVISION_MISMATCH` (`:1713`–`:1731`).
4. `Guard != 0` → `guard=1 blocked`, без чтений,
   `STATUS_DEVICE_CONFIGURATION_ERROR` (`:1735`).
5. `Guard=1` + `ZwFlushKey` (`:1748`).
6. База ntoskrnl: module list, иначе export; PE-валидация; cross-check
   (`:1758`–`:1784`).
7. Проверка всех жёстких RVA на попадание в недискардабельную секцию
   (`:1786`).
8. Чтение `GUID_LOW_POWER_EPOCH` (необязательно, `:1802`).
9. Первый полный цикл `ReadValues` (`:1807`); первым делом проверяются
   указатель/`StateCount` (sanity). При любой ошибке — `read-error` или
   `sanity fail`, `Guard` остаётся `1`, выход (`:1808`–`:1811`).
10. Запись `src=start` в ring (`:1813`); `Guard=0` + flush (`:1818`);
    заголовок журнала (build/ubr/ubr_hex/ntsize/timestamp/sleepflush) +
    первый flush (`:1830`); поток (`:1836`); регистрация callbacks
    (`:1843`); `Started=TRUE` (`:1860`).

### 4.2. Чтения

`ReadValues` (`:851`) сначала читает указатель `PpmPlatformStates`
(`:865`), проверяет kernel-VA/выравнивание/`MmIsAddressValid`
(`:870`), затем `StateCount` (`:874`) и его диапазон `1..8`
(`:882`–`:886`). Только после этого читаются
`idx`, `mask`, `pdc`, `engaged`, `enabled`, `aoac` (`:888`–`:911`), затем
`RefCount[0..2]` только для `i < StateCount` (`:913`–`:927`; при
`StateCount=3` — все три). Каждое чтение: `MmIsAddressValid` начала и конца
+ `__try/__except`. Неправдоподобный указатель/`StateCount` → `fail=9`,
строка `sanity fail`, продолжения нет. Набор читаемых глобалов в раундах
3–4 не менялся.

### 4.3. Поток и журнал

`ThreadProc` (`src\elishnt.c:1304`):
- при display on (или пока display-состояние неизвестно) — ждёт
  `StopEvent`/`WakeEvent` с таймаутом `IntervalMs` (`:1331`–`:1347`),
  но при неизвестном display/без callback'а таймаут не меньше 5 с
  (`:1334`–`:1337`);
- при display off (`DisplayKnown && DisplayValue == 0`) — периодического
  опроса нет, таймаут 30 с (`DISPLAY_OFF_WAIT_100NS` `:145`, `:1323`–`:1329`);
- на пробуждении: `KeQuerySystemTime` + `KeQueryPerformanceCounter`
  (`:1360`–`:1361`);
- `ReadValues`; при ошибке в обычном/событийном пути — `read-error`/
  `sanity fail` + flush, останов потока (`:1292`–`:1301`);
- по чистому таймауту при display off (`TimedOut`, без display/epoch) — одно
  read-only чтение; при изменении относительно последней записи ring —
  `src=sleeptick` только в ring, без файлового I/O (`:1412`–`:1437`);
  при ошибке — одна строка `sleeptick read fail`, накопленная в памяти
  (`DeferBuf`), и больше чтений до включения экрана (`:1420`–`:1422`);
- `DiffValues`; при изменении — запись в ring (`:1456`–`:1463`);
- `PendingDisplay`/`PendingEpoch` — событийные записи; display-событие
  пишется сразу (`:1378`–`:1395`), epoch — сразу (`:1399`–`:1403`),
  через 2 с после включения — `src=display2` (`:1439`–`:1452`);
- периодический `FlushLog`: 5 с при display on (`:1466`–`:1473`); при
  display off весь блок пропускается гейтом `SleepIoSuppressed`, 30-с
  период остаётся только для `SleepFlush=1`;
- при включении экрана (`DisplayValue != 0`) — `FlushLogEx(E, TRUE, TRUE)`:
  все накопленные записи, самые старые первыми, пачками по 96 КиБ
  (`:1389`, `:1130`–`:1193`); при Stop — то же (`:1888`); при выходе потока
  — `DrainAll` (`:1478`);
- событийные записи (display/epoch/start/stop) идут с `Flush=TRUE`
  (`ZwFlushBuffersFile`), обычные тики — с `Flush=FALSE`
  (`FILE_WRITE_THROUGH`); во сне не идёт ни то, ни другое, пока
  `SleepFlush=0`.

Формат:
```
T=<ISO> idx=.. mask=0x.. pdc=.. engaged=.. enabled=.. aoac=.. cnt=.. ref0=0x.. ref1=0x.. ref2=0x.. qpc=0x.. src=...
```
`src=start|sample|display|display2|sleeptick|epoch`; для
display/display2/epoch добавляются `display=`/`epoch=`, для sleeptick —
только `src=sleeptick`; `refs_valid=0` при `StateCount < 3`.
Строки `#` — заголовки/ошибки/sanity/`sleeptick read fail`/
`# ring overflow: dropped N oldest records`/`# log buffer overflow, truncated`.
Сброс — обычный: не более `LogLines` (64) самых старых записей за раз; при
пробуждении/Stop — все накопленные. Журнал открывается с
`FILE_WRITE_THROUGH`, событийные записи дополнительно
`ZwFlushBuffersFile`. При `B.Ovf` `FlushedSeq` сдвигается только на
последнюю полную запись, поэтому блок не переписывается повторно.

### 4.4. Guard

`Guard` — единственная запись в реестр с `ZwFlushKey`. Семантика:
`Guard != 0` — «предыдущий первый цикл не завершился», чтения запрещены.
`Guard == 0` — разрешён один цикл: перед ним ставится `1` (`:1748`), после
успеха — `0` (`:1818`). При падении/ошибке первого цикла `1` остаётся,
следующий старт блокируется (`:1735`). `Stop` **не** сбрасывает `Guard`
(иначе защита теряется). Эти записи выполняются только в `Start`; в
`ThreadProc` записей в реестр нет. Восстановление после блокировки — только
после разбора журнала/дампа:
`reg add ...\Parameters /v Guard /t REG_DWORD /d 0 /f`.

---

## 5. Сборка

`build-elishnt.ps1` — копия схемы elishobs: WDK 10.0.28000.2526 из
`C:\elish-pc\work\dev\elishpcie-gpio20\winsdk`, LLVM clang 21.1.5,
`lld-link`.

```
clang-cl --target=aarch64-pc-windows-msvc /c /kernel /GS- /O2 /Zl /W3 /Gy ...
lld-link /DRIVER /SUBSYSTEM:NATIVE,10.0 /MACHINE:ARM64 /NODEFAULTLIB ...
  ntoskrnl.lib hal.lib
```

**ФАКТ:** `out\build.log` — `clang exit: 0`, `lld-link exit: 0`;
`out\pe.txt` — ARM64/NATIVE, `TimeDateStamp=0x6AEE375E`,
`SizeOfImage=0x13000`, импорты только ntoskrnl/HAL; sys 62 976 байт,
SHA1 `f9c0a3b8bb85117186e08c40fc6e32be3be34940`, source SHA1
`b1185ae77c4c264332367924b75242b1e50b9f21`. Предупреждений из
`elishnt.c` нет (в `out\clang.log` только warning'и заголовков WDK).

---

## 6. Отличия от шаблона elishobs (diff по смыслу)

Каркас WDM (`AddDevice`, `DispPnp`, `DispPower`, `DispCreateClose`,
`Unload`, `DriverEntry`, `gRegPath`) повторяет
`work\dev\elishobs\src\elishobs.c` — это проверенный на этой платформе
шаблон. `work\dev\elishsleepst` в этом срезе отсутствует (Path not found),
поэтому использован только elishobs. Отличия:

| elishobs | elishnt |
|---|---|
| one-shot снимок MMIO в `Start` | непрерывный поток + ring 4096 |
| `SnapCmdDb/Rsc/Pdc/Aoss` | `ReadValues` глобал ntoskrnl |
| результат в реестр `Snap\*` | текстовый `\SystemRoot\elishnt.log` |
| Guard снимается после one-shot | Guard снимается только после успешного первого цикла |
| нет power callbacks | `GUID_CONSOLE_DISPLAY_STATE` + `GUID_LOW_POWER_EPOCH` |
| нет таймера | `IntervalMs` (500 мс) только при display on; display off — события + read-only sleeptick раз в 30 с, запись только в ring в памяти (на диск — при включении экрана/Stop); display unknown — не чаще 5 с; flush 5 с при on, при off I/O нет |

Никаких `WRITE_REGISTER_*`, `MmMapIoSpace`, записи по указателям нет.

---

## 7. Что не проверено / ГИПОТЕЗЫ

1. **Драйвер запускался на планшете (по сообщению координатора).** Первый
   прогон: драйвер работает, но журнал покрыл только ~6 с сна — это и есть
   причина правок раунда 3 (§2.3). Второе наблюдение: во сне каждый
   sleeptick с изменением писал в файл и вызывал `ZwFlushBuffersFile`; по
   гипотезе эта дисковая активность UFS кратковременно удерживает DRIPS
   (`engaged` мигает, на тиках с записью — бит 6 и `ref2=0x40000001`). Это
   причина раунда 4 (§2.4). Локально в этой роли проверены только сборка,
   PE, импорты, дизассемблер, RVA по PDB и арифметика ёмкости; отсутствие
   дискового трафика во сне и поведение DRIPS на устройстве ещё не
   наблюдались.
2. **UBR.** Исходно проект брал 4343 из
   `C:\elish-pc\data\xe\elish-windows\docs\kd\kd-idle.txt:2`
   («26100.4343 (boot.wim)»). Независимая проверка сообщила реальные
   `CurrentBuild=26100`, `UBR=0x10FD (4349)`; **ФАКТ независимой проверки**
   (локально UBR с планшета не читался — нет доступа). Поэтому драйвер
   принимает оба UBR: `{4343, 4349}` (`src\elishnt.c:119`, `:1713`).
   Дополнительно, независимо от UBR, работает sanity-проверка
   указателя/`StateCount` (`:863`–`:886`).
3. **`GUID_LOW_POWER_EPOCH`** — RVA `0x147C0` вычислен по PDB, но не
   подтверждён живым kd-логом. **ГИПОТЕЗА:** по адресу лежит сама GUID-
   структура; если указатель — одно проверенное разыменование. При неудаче
   `epoch_guid=no`.
4. **Display off без callback'а.** **ГИПОТЕЗА:** после
   `PoRegisterPowerSettingCallback(GUID_CONSOLE_DISPLAY_STATE)` Windows
   вызывает callback с текущим значением, поэтому `DisplayKnown` сразу
   станет TRUE. Если это не так (или регистрация не удалась), поток
   опрашивает не чаще раза в 5 с (`:1334`–`:1337`); «не мешать сну»
   сохраняется и без callback'а, но sleeptick-ветка (30 с) тогда не
   включается — она требует `DisplayKnown && DisplayValue == 0`.
   Проверяется по журналу на устройстве.
5. **`RefCount`** читается без блокировки, возможен рассинхрон полей;
   это наблюдатель, не синхронизатор.
6. **`PpmPlatformStates`** — пул; если указатель/страницы станут
   невалидными, `MmIsAddressValid`/SEH вернут ошибку. В обычном/событийном
   пути поток остановится; в sleeptick-пути — одна строка
   `sleeptick read fail` и чтения прекращаются до включения экрана, поток
   продолжает работать (`:1412`–`:1437`). Записей в память нет. Sanity
   `1..8` — эвристика, а не гарантия.
7. **`ZwQuerySystemInformation`** — недокументированный, но экспортируемый
   ntoskrnl API; при его отказе есть fallback на
   `PsInitialSystemProcess`. **ГИПОТЕЗА:** на 26100.4343/4349 ARM64 он
   экспортируется (импорт слинкован, `out\pe.txt`).
8. **Журнал** пишется в `C:\Windows\elishnt.log`; при ACL/блокировке
   `ZwWriteFile`/`ZwCreateFile` вернут ошибку, записи будут потеряны
   (в `DbgPrint`), но драйвер не упадёт.
9. **Подпись** не делалась (запрещено). Без подписи/testsigning драйвер
   не загрузится — это зона координатора.

---

## 8. Риски

- **Ложный `version mismatch`**: если на планшете UBR не 4343 и не 4349
  (обновление), драйвер не читает — это by design, но наблюдение не
  начнётся. Значения build/UBR при этом попадут в строку mismatch.
- **Sanity fail на живом ядре**: если указатель `PpmPlatformStates` не
  kernel-VA/не выровнен/не mapped или `StateCount` окажется 0 (например,
  очень ранний старт до инициализации PPM) либо >8, драйвер напишет
  `sanity fail` и не будет читать. Это защита, а не ошибка; при повторении
  смотреть журнал и kd.
- **Display off до первого callback'а**: см. п. 4 в §7 — при неизвестном
  display или без callback'а опрос идёт не чаще раза в 5 с; после первого
  callback'а действует обычный режим (500 мс при on; при off — read-only
  sleeptick раз в 30 с, запись только в ring).
- **Guard=1 после падения первого цикла**: следующий старт блокируется.
  Сбрасывать только после сохранения журнала/дампа.
- **Неверный RVA при другой сборке**: версия-гейт должен отсечь; если
  UBR совпал, а бинарь другой (маловероятно), PE/секция-проверки и
  `MmIsAddressValid`/SEH — последняя линия; чтение всё равно только
  read-only.
- **Потеря событий экрана**: callbacks только сигналят; при нескольких
  переходах подряд между сэмплами в журнал попадёт последнее состояние,
  а не каждое. Для «момента выхода из сна» этого достаточно.
- **Гонка на границе display off**: гейт проверяется перед каждой записью,
  но если `FlushLogEx` уже начал `LogWrite` до прихода callback'а
  `display=0`, одна запись может успеть завершиться. Устойчивого I/O во сне
  после этого нет; для 30-секундных тиков это несущественно.
- **Переполнение ring**: ring — 4096 записей; при 1 записи/30 с это 34 ч
  сна, часовой сон (120 записей) помещается с запасом. Если записей всё же
  больше 4096 до сброса, старые теряются, а в журнале появляется
  `# ring overflow: dropped N oldest records`. Диагностические `#`-строки
  во сне копятся в отдельном буфере 1 КиБ; при его переполнении хвост или
  новые строки теряются (без I/O).
- **`RefCount` — `volatile LONG`**, чтение неатомарно относительно
  нескольких полей; снимок может быть несогласованным.

---

## 9. Карта исходников (для ревью)

| Что | `src\elishnt.c` |
|---|---|
| RVA-константы | `:89`–`:106` |
| UBR-набор / `UbrAllowed` | `:119`, `:1632` |
| `OpenParams` / `ReadUbr` | `:462`, `:501` |
| `QueryNtBase` / `ExportNtBase` | `:661`, `:717` |
| `ValidateImage` / `RvaInImage` / `CheckRvas` | `:730`, `:761`, `:821` |
| `ReadValues` (sanity) / `DiffValues` / `AppendRecord` | `:851`, `:931`, `:949` |
| `LastRecordValues` / `LogSleepReadFail` | `:979`, `:1272` |
| `LogWrite` / `FormatRecord` / `FlushLogEx` / `FlushLog` | `:1002`, `:1068`, `:1130`, `:1197` |
| `SleepIoSuppressed` / `DeferAppend` / `FlushDeferred` | `:403`, `:413`, `:1115` |
| `SleepFlush` / `Stopping` / `DeferBuf` | `:209`, `:224`, `:239` |
| callbacks | `:1206`, `:1224` |
| `ReadOrLog` / `ThreadProc` / `StartThread` | `:1292`, `:1304`, `:1482` |
| `Start` / `Stop` | `:1642`, `:1864` |
| `AddDevice` / `DispPnp` / `DriverEntry` | `:1905`, `:1938`, `:2022` |
| Guard arm/clear | `:1748`, `:1818` |
| version mismatch | `:1713`–`:1731` |
| display off: 30 с / sleeptick / 2 с / flush | `:1323`–`:1329`, `:1412`–`:1437`, `:1439`–`:1452`, `:1466`–`:1473` |
| display unknown: пол 5 с | `:148`, `:1334`–`:1337` |
| ring overflow marker | `:1148`–`:1168` |
| `LogWrite`: `ByteOffset=END_OF_FILE` | `:1042`–`:1046` |

`elishnt.inf` — `ROOT\ELISHNT`, `StartType=3`, `ServiceBinary=%13%\elishnt.sys`;
в шапке (`:2`–`:3`) — 26100.4343 / 26100.4349 (UBR 0x10F7 / 0x10FD).
`elishnt_system.cmd` — `Enum\ROOT\ELISHNT\0000` + class instance, install/uninstall.

---

## 10. Итог

Сделан и собран `out\elishnt.unsigned.sys` (ARM64, WDM, ROOT\ELISHNT,
demand-start), который:

- читает ровно перечисленные неэкспортируемые глобалы ntoskrnl по RVA,
  вычисленным из PDB и **сверенным с двумя живыми kd-логами**;
- ничего не пишет в ntoskrnl/MMIO, все чтения — `MmIsAddressValid` +
  `__try/__except`; перед остальными чтениями — sanity-проверка
  `PpmPlatformStates`/`StateCount` (`1..8`);
- гейтит работу по `26100.4343|26100.4349` и `Guard`, дописывает текстовый
  журнал `\SystemRoot\elishnt.log` в конец (`ByteOffset` =
  `FILE_WRITE_TO_END_OF_FILE`; `FILE_WRITE_THROUGH`, событийный
  `ZwFlushBuffersFile`), ловит смену состояния экрана;
- при погашенном экране не опрашивает глобалы каждые 500 мс: ждёт события
  с таймаутом 30 с и по таймауту делает одно read-only чтение, добавляя
  `src=sleeptick` в ring только при изменении. **Во сне файловый I/O и
  записи в реестр отсутствуют**: журнал и диагностика копятся в памяти и
  сбрасываются при включении экрана (сразу после первого сэмпла) и Stop;
  `SleepFlush=1` возвращает старую запись во сне. Ошибка чтения — одна
  строка `sleeptick read fail` (в памяти) и пауза до включения экрана;
  сэмплирует смену display, epoch и +2 с после включения; при неизвестном
  display/без callback'а — не чаще раза в 5 с;
- собран clang+lld с импортами только ntoskrnl/HAL.

Первый запуск — **без kd**, по `INSTALL.md`; после запуска прислать
`C:\Windows\elishnt.log` и значения `Parameters` (`Guard`, `IntervalMs`,
`SleepFlush`).

---

## 11. Правки раунд 5

### 11.1. Что требовалось и что не менялось

Добавить в уже существующий read-only наблюдатель чтения полей выбора
idle-состояния: `nt!PpmIdleVetoBias`, per-CPU `PState` (`StrictVetoBias`,
`Constraints.ExpectedIdleDuration`, `Constraints.PlatformIdle`, соседний
`+0x2CB`, `CoordinatedMenu.Count/Entries`), статичные поля трёх
платформенных состояний и блок статистики выбора. Все чтения — только
чтение, с `MmIsAddressValid` на обоих концах и `__try/__except`.

**Поведение сна не менялось:** при display off по-прежнему нет файлового и
реестрового I/O, `ReadValues` выполняется раз в 30 с, записи идут только в
ring. Новые диагностические строки при display off попадают в
`DeferBuf` (увеличен с 1 до 2 КиБ, чтобы влезли однократные `read fail`
для всех новых полей) и пишутся только при следующем разрешённом сбросе.
Гейт `SleepIoSuppressed` / `LogWrite` / `FlushLogEx` не изменён.

### 11.2. Что именно читается

| Поле | Адрес/тип | Откуда доказательство |
|---|---|---|
| `nt!PpmIdleVetoBias` | RVA `0x00C091B8`, BYTE | PDB public `evidence\pdb-publics.txt:51326-51327` (`0024:37304`); kd `C:\kd\out-20261106-1844.log:144` (`fffff801`170091b8  00`) и `:48` (base `0xFFFFF80116400000`); RVA = `0xC00000 + 0x91B8` |
| `PState` | `*(prcb + 0x1400)`, где `prcb = KPCR + 0x980` (адрес встроенного `_KPRCB`); это же `@$prcb` в kd | `_KPCR.Prcb` +0x980 — встроенная структура `_KPRCB` (Type 0x1335 = `LF_STRUCTURE _KPRCB`), **не указатель**: `pdb-types.txt:11541`, тип `:3034`; `_KPRCB.PowerState` +0x1400 (`:11952`), `_PROCESSOR_POWER_STATE.IdleStates` +0 (`:42022`, `:30318`); `ppm.c:32` делает ровно `*(prcb+0x1400)` |
| `StrictVetoBias` | `PState+0x10`, BYTE | `pdb-types.txt:30379` (`_PPM_IDLE_STATES.StrictVetoBias` offset 16); `ppm.c:48` читает `*(char*)(lVar4+0x10)` |
| `Constraints.ExpectedIdleDuration` | `PState+0x2B0`, QWORD, 100 нс | `_PPM_IDLE_STATES.Constraints` +0x2A0 (`:30403`) + `_PROCESSOR_IDLE_CONSTRAINTS.ExpectedIdleDuration` +16 (`:31926`) |
| `Constraints.PlatformIdle` | `PState+0x2CC`, BYTE | Constraints +0x2A0 + `PlatformIdle` +44 (`pdb-types.txt:31934`); `ppm.c:1085,1114` |
| `+0x2CB` (`Interruptible`) | `PState+0x2CB`, BYTE | Constraints +0x2A0 + `Interruptible` +43 (`pdb-types.txt:31933`) |
| `CoordinatedMenu.Count` | `PState+0x3F8`, DWORD | `_PPM_IDLE_STATES.CoordinatedMenu` +0x3F8 (`:30408`); `_PPM_SELECTION_MENU.Count` +0 (`:38688-38694`) |
| `CoordinatedMenu.Entries` | `PState+0x400`, pointer | `_PPM_SELECTION_MENU.Entries` +8 (`:38690`); entry stride 24 (`:40259-40269`); `ppm.c:719-723` (`uVar24*0x18`, `entry+1`, `entry+4`) |
| static: `Latency`, `BreakEven`, `Platform`, `Enabled` | `PpmPlatformStates + 0x80 + i*0x200 + {8, 0xC, 0x39, 0x3A}` | `_PPM_PLATFORM_STATE` offsets 8/12/57/58 (`pdb-types.txt:38182-38187`), `sizeof` 512 (`:38200`), `State` at +0x80 (`:22184`) |
| accounting | `*(PpmPlatformStates+0x30) + i*0x400 + 0x58`, 0x40 байт | `Accounting` +0x30 (`:22182`); `_PLATFORM_IDLE_ACCOUNTING.State` +0x28 (`:29534`), element 0x400 (`:29525-29526`); `SelectionStatistics` +0x30 (`:43818`); `0x28+0x30=0x58`; `ppm.c:766` |

`nt!PopFxSystemLatencyHint` **не читается**. В PDB нет ни public-, ни
global-записи с этим именем (`llvm-pdbutil dump --publics/--globals`; сырой
`findstr` по PDB), а единственное kd-упоминание
(`C:\kd\out-20261106-1844.log:142`) входит в составную команду, которая
умирает на `r $q = ...` с `Bad register error` (`:152`) до
`dd poi(nt!PopFxSystemLatencyHint)`. Живого адреса/значения нет, RVA
выдумывать нельзя. Поэтому в каждой записи стоит `hint=na`, а не
подставленный `PopFxSystemLatencyLimit` (другой символ, RVA `0xC091F0`, без
доказанного типа/семантики).

### 11.3. Как читается per-CPU `PState` (IRQL и миграция)

`PState` — это `_PPM_IDLE_STATES`, на который указывает
`_PROCESSOR_POWER_STATE.IdleStates`; сам `_PROCESSOR_POWER_STATE` встроен в
`_KPRCB` по `+0x1400`. `_KPCR.Prcb` по `+0x980` — это **встроенная**
структура `_KPRCB`, а не указатель на неё, поэтому адрес PRCB равен
`KPCR+0x980` (именно это значение kd печатает как `@$prcb`). Отсюда
`PState = *(Prcb + 0x1400)`. В раунде 5 здесь было ошибочное
`SafeRead64(Pcr + 0x980, &Prcb)`, то есть PRCB-указатель читался из памяти
KPCR; раунд 6 это исправил (§12). Проверки сохранены/добавлены:

```c
OldIrql = KeGetCurrentIrql();
if (OldIrql < DISPATCH_LEVEL) {
    KeRaiseIrql(DISPATCH_LEVEL, &SavedIrql);   /* поток не мигрирует */
    Raised = TRUE;
}
Pcr = (ULONG64)(ULONG_PTR)KeGetPcr();
if (Pcr && IsKernelVa(Pcr) && (Pcr & 7) == 0) {
    Prcb = Pcr + 0x980;                       /* адрес _KPRCB = @$prcb */
    if (IsKernelVa(Prcb) && (Prcb & 7) == 0 &&
        MmIsAddressValid((PVOID)Prcb) &&
        SafeRead64(Prcb + 0x1400, &PState) && /* IdleStates */
        ...) {
        CpuOk = SafeRead32(Prcb + 0x24, &Cpu); /* _KPRCB.Number */
        ... SafeRead8/32/64(PState + offset) ...
    }
}
if (Raised) KeLowerIrql(SavedIrql);
```

Под повышенным IRQL нет ни `Zw*`, ни выделений памяти, ни логирования —
только быстрые чтения и `MmIsAddressValid`. Диагностика защёлкивается в
`OptFail()` и пишется позже, уже на PASSIVE_LEVEL. В записи печатается
`cpu=<n>` — номер процессора, на котором исполнялся системный поток в
момент чтения.

### 11.4. Защёлка ошибок: одна строка и поле больше не читается

Для каждого необязательного поля есть бит в `Ext->OptDisabled` и
`Ext->OptLogged` (`src\elishnt.c:283-304`, `:342-343`, `:954-996`,
`:1720-1747`).
При первой ошибке `OptFail()` ставит бит, запоминает адрес; `LogOptFails()`
печатает ровно одну строку:

```
# elishnt read fail <field> addr=0x<16 hex> at T=<time>
```

После этого поле не читается. Ошибка необязательного поля не делает
`ReadValues()` неуспешным и не останавливает наблюдатель; обязательные
поля/`sanity`/Guard/version gate не изменены. При display off `LogWrite`
кладёт эту строку в `DeferBuf`, файлового I/O нет.

### 11.5. Формат записей

К существующей строке добавлены поля (порядок — как в задании, плюс
`intr=` для `+0x2CB` и `cpu=`):

```
... ref2=0x00000000 vb=0 svb=0 pidle=1 intr=1 exp=0x00000000000099ac
    hint=na menu=3 ent=[0:1,1:1,2:1] cpu=0
    acct0=[xxxxxxxx ... 16 слов] acct1=[...] acct2=[...]
    qpc=0x... src=sample
```

При старте отдельной строкой:

```
# static cnt=3 lat0=0x... be0=0x... pl0=0 en0=1 lat1=... be1=...
         pl1=... en1=... lat2=... be2=... pl2=... en2=...
```

`acctN` печатаются как 16 сырых 32-битных hex-слов (0x40 байт) без
интерпретации. `exp` и `acct*` присутствуют в каждой записи, которая
пишется по любой другой причине (refs, display, epoch, sleeptick, start),
но при display on сами по себе записи не порождают: `DiffValues` в режиме
`DIFF_STABLE` их не сравнивает. В sleeptick (display off) сравниваются все
поля, включая `exp`/`acct*` (`DIFF_ALL`). События display/epoch/start, как и
раньше, пишутся всегда. Если поле не прочитано/защёлкнуто — `na`.

### 11.6. Diff (по смыслу)

Полный unified diff: `evidence\round5-src.diff` (исходник раунда 4 —
`out\elishnt.round4.c`). Смысловые изменения:

```
+ #define RVA_PPM_IDLE_VETO_BIAS 0x00C091B8
+ #define KPCR_PRCB_OFF 0x980   /* адрес встроенного _KPRCB = @$prcb */
+ #define PRCB_POWER_STATE_OFF 0x1400
+ #define PPM_IDLE_*_OFF 0x10/0x2B0/0x2CB/0x2CC/0x3F8/0x400
+ #define PPM_STATE_*_OFF 0x08/0x0C/0x39/0x3A
+ #define PPM_ACCOUNTING_* 0x30/0x400/0x58/0x40
+ typedef OBS { Fields, Cpu, MenuCount, Vb, Svb, Pidle, Intr,
+               MenuN/Valid/State[16], AcctN, Exp, Acct[3][0x40] }
+ VALUES.O / SAMPLE_REC.O
+ ReadPState()  — KeRaiseIrql(DISPATCH_LEVEL), Prcb = Pcr+0x980 (адрес
+                 встроенного _KPRCB; в раунде 5 ошибочно читался как
+                 указатель, исправлено в §12), *(Prcb+0x1400) -> PState,
+                 PState+{0x10,0x2B0,0x2CB,0x2CC,0x3F8}, cpu=Prcb+0x24,
+                 KeLowerIrql
+ ReadMenu()    — Count/Buckets pointer, stride 0x18, +1/+4
+ ReadAccounting() — P+0x30 -> Acct, i*0x400+0x58, 0x40 bytes
+ ReadPlatformStatics()/LogStaticLine() — once, "# static ..."
+ OptFail()/LogOptFails() — one line per field, latch
+ FormatRecord() — vb/svb/pidle/intr/exp/hint/menu/ent/cpu/acct
+ DiffValues()/AppendRecord()/LastRecordValues() — include O
+   (раунд 6: DiffValues(..., DIFF_STABLE|DIFF_ALL); см. §12)
+ LogStartHeader() — veto RVA + hint=na
+ DEFER_BUF_SIZE 1024 -> 2048 (one-time diagnostics only)
```

Diff раунда 6 (от `out\elishnt.round5.c`) — `evidence\round6-src.diff`;
разбор — §12.

### 11.7. Доказательства

**ФАКТ (PDB/RVA).**
- `PpmIdleVetoBias`: `evidence\pdb-publics.txt:51326-51327`,
  `addr = 0024:37304`, section 24 VA `0xC00000` → RVA `0x00C091B8`;
  `evidence\rva-check.txt` reproduces the row.
- `_KPCR.Prcb` +2432 (`0x980`): `pdb-types.txt:11541`. Тип члена —
  `0x1335`, а `0x1335` — `LF_STRUCTURE _KPRCB` (`:3034`), т.е. `Prcb`
  встроен в `_KPCR`, **не является указателем**. `_KPRCB.Number` +36:
  `:11763`; `_KPRCB.PowerState` +5120: `:11952`;
  `_PROCESSOR_POWER_STATE.IdleStates` +0: `:42022`; `_PPM_IDLE_STATES`
  sizeof 1400: `:30411-30414`.
- `StrictVetoBias` +16: `:30379`; `Constraints` +672: `:30403`;
  `CoordinatedMenu` +1016: `:30408`.
- `ExpectedIdleDuration` +16: `:31926`; `Interruptible` +43: `:31933`;
  `PlatformIdle` +44: `:31934`.
- `_PPM_SELECTION_MENU` Count/Entries: `:38688-38690`; entry +1/+4 and
  sizeof 24: `:40259-40269`.
- `_PPM_PLATFORM_STATE` 8/12/57/58/384, sizeof 512: `:38182-38200`;
  `_PPM_PLATFORM_STATES.Accounting` +48 and `.State` +128: `:22182-22184`.
- `_PLATFORM_IDLE_ACCOUNTING.State` +40, element 0x400:
  `:29525-29534`; `_PLATFORM_IDLE_STATE_ACCOUNTING.SelectionStatistics` +48,
  sizeof 1024: `:43818-43823`.

**ФАКТ (kd).**
- `C:\kd\out-20261106-1844.log:48` — base `0xFFFFF80116400000`;
  `:144` — `fffff801`170091b8  00`;
  `:145` — `fffff801`170091b0  ffffffff` (`PpmDripsStateIndex`).
  `0xFFFFF801170091B8 - base = 0xC091B8`.
- `:143` — `ffff9005`eaa3e010  00` (output of
  `db poi(@$prcb+0x1400)+0x10`), т.е. живое подтверждение, что
  `*(prcb+0x1400)` — читаемый указатель, а `+0x10` читается. Здесь
  `@$prcb` — **адрес** `_KPRCB` (`KPCR+0x980`), поэтому
  `poi(@$prcb+0x1400)` = `*(KPCR+0x980+0x1400)`; это согласуется с
  исправлением раунда 6, а не с чтением указателя из `PCR+0x980`. То, что
  `+0x10` — именно `StrictVetoBias`, доказывает PDB `:30379`.
- `:152` — `Bad register error` на `r $q`; поэтому `+0x3f8`, `+0x2cc`,
  `+0x2cb`, `+0x2b0` и `PopFxSystemLatencyHint` в этом логе **не** были
  прочитаны.

**ФАКТ (исходник/ppm.c).**
- `ppm.c:32` — `lVar4 = *(longlong *)(param_1 + 0x1400)`; `:48` —
  `*(char *)(lVar4 + 0x10)`; `:719-723` — `*(uint*)(PState+0x3f8)`,
  `*(longlong*)(PState+0x400) + uVar24*0x18`, `+1`, `+4`;
  `:766` — `local_1a8 + uVar18*0x400 + 0x58`.
- `src\elishnt.c:107`, `:123-151` — константы; `:997-1105` —
  `ReadPState` (исправление `Prcb = Pcr+0x980` — `:1024`, проверки
  `:1025-1029`); `:1106-1152` — `ReadMenu`; `:1153-1178` —
  `ReadAccounting`; `:1179-1193` — `ReadOptionals`; `:1275` — вызов из
  `ReadValues`; `:1285-1320` — `DiffValues` с `CompareVolatile`, вызовы
  `:1888` (`DIFF_ALL`) и `:1922` (`DIFF_STABLE`); `:1720-1747` —
  `LogOptFails`; `:2020-2110` — `ReadPlatformStatics`/`LogStaticLine`;
  `:2203`, `:2401-2403` — `Start` и первые строки.

**ФАКТ (бинарь).** `evidence\elishnt.disasm.txt`:
- `:9856` — `#0x91b8`; `:9924` — `add x12, x23, #0x980` (адрес
  встроенного `_KPRCB`; `ldr` из `[PCR,#0x980]` в коде отсутствует);
  `:9991` — `mov w22, #0x1d80` (`Prcb+0x1400`), `:10001` — `ldr` PState
  по этому адресу; `:10011` — `add ..., #0x9a4` (`Prcb+0x24`);
  `:10135` — `#0x2cc`; `:10150` — `#0x2cb`; `:10166` — `#0x2b0`;
  `:10176`/`:10188` — `#0x3f8`; `:10225` — `#0x400`; `:10244` — `#0x18`;
  `:10319` — `+0x30`; `:10350-10351` — `+0x97`/`+0x58`; `:10365` — `#0x400`.
- `DiffValues` `0x1400127d4` (`:17916`): `:17990` — `cbz w22, ...` перед
  сравнением `Exp` (`0x100000`) и `:18027` — `cbz w22, ...` перед
  `RtlCompareMemory` accounting (`0x4000000`); при `w22=0` (`DIFF_STABLE`)
  оба бита не выставляются.
- `ReadPlatformStatics` `0x140005adc`: `:4798` — начало; `:4807` —
  `#0x8ad0`; `:4876` — `i*0x200`; `:4881-4882` — `+0x8c/+0x88`;
  `:4936` — `+0xb9`; `:4958` — `+0xba`.

**ФАКТ (сборка).** `build.log:61` — `clang exit: 0`; `:62` —
`lld-link exit: 0`; `:226` — `SYS: 83456 bytes`; `:227-229` — SHA1.
`out\pe.txt:7` — ARM64, `:37` — `SizeOfImage=102400`, `:40` —
`IMAGE_SUBSYSTEM_NATIVE`, `:9` — `TimeDateStamp=0x6AEE4C5B`.
`sha1`/`sha1.txt`/`out\sha1`/`out\sha1.txt`:
sys `618b24a644883cfa7848950e6ebe9c914ee283c0`, source
`b291047f65f8d56911bda86ccacce4c720164d16`, build
`84761956b2bdcd207e4b16c36a28ba8ce6cbc3fc`.

**ГИПОТЕЗА (не проверено на устройстве).** Драйвер не запускался
(ssh/adb/kd/установка запрещены). Ожидаемое наблюдение: в окне сна
`exp` окажется ниже `0x99AC` (3934 мкс C4), `pidle=1`, `menu=3`,
`ref2=0`; это подтвердит гипотезу №1 из `LPI-WHY-ANSWER.md`. Проверка —
следующий прогон координатора.

### 11.8. Риски и что не проверено

- **PDB-only offsets.** `_KPCR.Prcb +0x980` (встроенный `_KPRCB`, адрес
  `KPCR+0x980`), `_KPRCB.PowerState +0x1400`, `_KPRCB.Number +0x24`,
  `Platform +0x39`, `Enabled +0x3A`, accounting `+0x58` не проверены живым
  kd (в старом логе составная команда до них не дошла). Они подтверждены
  PDB и, где возможно, `ppm.c`.
- **`PpmIdleVetoBias` type/UBR.** PDB public не несёт типа; ширина 1 байт
  доказана `db` в kd и сравнением с `'\0'` в `ppm.c:46,720`. RVA
  `0xC091B8` подтверждён kd-логом 1844 (база 4343); для 4349 он принят по
  тому же PDB/независимому ревью, отдельным kd-логом в этой роли не
  перепроверялся.
- **Защёлка на старте.** Если `PState`/`Accounting` в первый момент ещё
  NULL/не инициализированы, поле будет защёлкнуто до перезапуска драйвера
  (так требует задание «дальше не читать это поле»). На практике драйвер
  грузится после инициализации PPM; это ГИПОТЕЗА, не проверенная на
  устройстве.
- **Повышение IRQL.** Код `KeRaiseIrql(DISPATCH_LEVEL)` →
  `KeLowerIrql` проверен только сборкой/дизассемблером; на устройстве не
  исполнялся. Под повышенным IRQL нет блокирующих вызовов и `Zw*`.
- **Сон.** Новые чтения не делают I/O; единственное изменение в
  sleep-пути — `DeferBuf` 1→2 КиБ и однократные строки `read fail` в нём.
  Гейт `SleepIoSuppressed` не менялся; поведение «раз в 30 с, только
  ring» сохранено.

### 11.9. Карта новых строк (`src\elishnt.c`, финальная версия)

| Что | Строки |
|---|---|
| RVA/offset-константы | `:107`, `:123-151` |
| `OBS` / `VALUES.O` / `SAMPLE_REC.O` | `:217-232`, `:245`, `:280` |
| `OPT_IDX_*`, `PLAT_STATIC` | `:286-304` |
| `gOptNames` / `OptFail` | `:954-966`, `:967-996` |
| `ReadPState` | `:997-1105` |
| `ReadMenu` | `:1106-1152` |
| `ReadAccounting` | `:1153-1178` |
| `ReadOptionals` / вызов из `ReadValues` | `:1179-1193`, `:1275` |
| `DiffValues` / `AppendRecord` / `LastRecordValues` | `:1285-1320`, `:1322-1352`, `:1353-1376` |
| `FormatRecord` | `:1443-1541` |
| `LogOptFails` / `ReadOrLog` | `:1720-1747`, `:1748-1763` |
| `ReadPlatformStatics` / `LogStaticLine` | `:2020-2063`, `:2064-2110` |
| `LogStartHeader` | `:2111-2159` |
| `Start`: reset, first cycle, static, logs | `:2203`, `:2372-2403` |
| sleeptick `LogOptFails` | `:1882` |

Старые ссылки на строки в §2.4/§9 относятся к версии раунда 4 и после
вставок раундов 5–6 сдвинуты; для раунда 6 актуальна таблица выше.

---

## 12. Правки раунд 6

### 12.1. Что требовалось

Независимая проверка раунда 5 нашла две правки:

1. **P0, `ReadPState`:** `SafeRead64(Pcr + KPCR_PRCB_OFF, &Prcb)` читал
   `_KPCR.Prcb` как указатель. На ARM64 `_KPCR.Prcb` (+0x980) — **встроенная
   структура** `_KPRCB`, а не указатель; адрес PRCB равен `KPCR+0x980` (это
   же значение kd называет `@$prcb`), а `PState = *(Prcb+0x1400)`.
2. **P2, частота записей:** при display on `ExpectedIdleDuration` (`Exp`) и
   блок accounting (`Acct`) меняются почти каждый сэмпл (500 мс), поэтому
   `DiffValues` писал запись каждые 500 мс. Требовалось исключить `Exp` и
   `Acct` из сравнения для обычных display-on сэмплов, сохранив их значения
   в каждой записи, которая и так пишется; для sleeptick (display off)
   сравнивать все поля, включая `Exp`/`Acct`.

`INSTALL.md` не содержит упоминаний `_KPCR.Prcb`, `PState`, `0x980`,
`DiffValues`, `Exp` или `Acct`, поэтому в нём правок нет. `REPORT.md` и
комментарии в `src\elishnt.c` исправлены (§11.2, §11.3, §11.5–§11.9, §12).

### 12.2. P0: адрес встроенного `_KPRCB` вместо разыменования

**Доказательство (PDB).** `evidence\pdb-types.txt:11541`:

```text
- LF_MEMBER [name = `Prcb`, Type = 0x1335, offset = 2432, attrs = public]
```

`offset 2432 = 0x980`; `Type = 0x1335` — это `LF_STRUCTURE _KPRCB`
(`pdb-types.txt:3034`, forward ref → `0x133E`, полное определение `:3094`).
То есть поле `Prcb` имеет тип самой структуры `_KPRCB` (встроена в `_KPCR`),
а не `_KPRCB*`.

Примечание: `evidence\RVA-EVIDENCE.md:197` (документ раунда 5) называет тип
`_KPRCB*`; это неверное прочтение того же PDB-дампа. Файл оставлен
историческим артефактом, актуальная трактовка — здесь и в §11.2/§11.3.

**Доказательство (kd).** В `C:\kd\out-20261106-1844.log:143` команда
`db poi(@$prcb+0x1400)+0x10` читает `PState = *(Prcb+0x1400)` и `+0x10`.
`@$prcb` — это адрес `_KPRCB`; следовательно `poi(@$prcb+0x1400)` =
`*(KPCR+0x980+0x1400)`, что совпадает с исправленной формулой (для старой
ошибочной формулы `poi(PCR+0x980)+0x1400` это было бы другое выражение).
Сам PState по `+0x10` живой: `ffff9005`eaa3e010  00` (`:143`), тип
`StrictVetoBias` подтверждён PDB `:30379`.

**Было (раунд 5, `out\elishnt.round5.c` / `evidence\round6-src.diff`):**

```c
Pcr = (ULONG64)(ULONG_PTR)KeGetPcr();
if (Pcr && IsKernelVa(Pcr) && (Pcr & 7) == 0 &&
    SafeRead64(Pcr + KPCR_PRCB_OFF, &Prcb) &&      /* ОШИБКА: Prcb — не указатель */
    Prcb && IsKernelVa(Prcb) && (Prcb & 7) == 0) {
    if (SafeRead64(Prcb + PRCB_POWER_STATE_OFF, &PState) && ...
```

**Стало (раунд 6, `src\elishnt.c:1019-1033`):**

```c
Pcr = (ULONG64)(ULONG_PTR)KeGetPcr();
if (Pcr && IsKernelVa(Pcr) && (Pcr & 7) == 0) {
    /* _KPCR.Prcb (+0x980) is an embedded _KPRCB, not a pointer, so the
       PRCB address is KPCR+0x980 itself; do NOT dereference PCR+0x980. */
    Prcb = Pcr + KPCR_PRCB_OFF;
    if (IsKernelVa(Prcb) && (Prcb & 7) == 0 &&
        MmIsAddressValid((PVOID)Prcb) &&
        SafeRead64(Prcb + PRCB_POWER_STATE_OFF, &PState) &&
        PState && IsKernelVa(PState) && (PState & 7) == 0 &&
        MmIsAddressValid((PVOID)PState)) {
        PtrOk = TRUE;
        *PStateOut = PState;
        CpuOk = SafeRead32(Prcb + PRCB_NUMBER_OFF, &Cpu);
        ...
```

Проверки сохранены/добавлены: канонический kernel-VA и выравнивание на 8
для `Pcr`/`Prcb`/`PState`, `MmIsAddressValid` для `Prcb` и `PState`;
`SafeRead64`/`SafeRead32`/`SafeRead8` дополнительно сами проверяют
`IsKernelVa`, `MmIsAddressValid` начала и конца и оборачивают чтение в
`__try/__except` (`src\elishnt.c:640-677`). Порядок raised IRQL
(`KeRaiseIrql(DISPATCH_LEVEL)` → чтения → `KeLowerIrql`) не изменён.

**Доказательство (бинарь).** `evidence\elishnt.disasm.txt:9924` —
`add x12, x23, #0x980` (вычисление адреса PRCB, а не загрузка указателя);
`:9991` — `mov w22, #0x1d80` (`Prcb+0x1400`), `:10001` — `ldr` PState по
`[x23,x22]`; `:10011` — `add ..., #0x9a4` (`Prcb+0x24`, `_KPRCB.Number`).
Инструкций `ldr ..., [..., #0x980]` в дизассемблере нет
(`Select-String 'ldr.*#0x980'` — 0 совпадений).

### 12.3. P2: `Exp`/`Acct` не порождают записи при display on

`DiffValues` получил третий параметр `BOOLEAN CompareVolatile`
(`src\elishnt.c:1285`) и два режима:

```c
#define DIFF_STABLE     0   /* обычный display-on сэмпл */
#define DIFF_ALL        1   /* sleeptick (display off) */
```

- `Exp` сравнивается только при `CompareVolatile`
  (`src\elishnt.c:1305`: `if (CompareVolatile && A->O.Exp != B->O.Exp)`).
- Блок `Acct` сравнивается только при `CompareVolatile`
  (`src\elishnt.c:1315-1318`).
- `AcctN` сравнивается всегда: он меняется только при неудачном чтении
  блока accounting, что является реальным событием.

Вызовы:

| Путь | Вызов | Сравнение |
|---|---|---|
| обычный display-on сэмпл (`src=sample`) | `DiffValues(&E->Prev, &V, DIFF_STABLE)` — `:1922` | без `Exp`/`Acct` |
| sleeptick, display off (`src=sleeptick`) | `DiffValues(&Last, &V, DIFF_ALL)` — `:1888` | все поля, включая `Exp`/`Acct` |
| `src=display`, `src=epoch`, `src=display2`, `src=start` | `AppendRecord` без `DiffValues` — `:1840`, `:1861`, `:1908`, `:2381` | пишутся всегда, `O` копируется целиком |

`AppendRecord` копирует весь `V->O` в запись (`R->O = V->O`,
`src\elishnt.c:1347`), поэтому `exp` и `acct*` присутствуют в **каждой**
записи, которая пишется по другой причине, включая sleeptick. Меняются
только условия **создания** записи: при display on одни лишь `Exp`/`Acct`
больше не создают запись; при display off sleeptick по-прежнему сравнивает
все поля и пишется при любом изменении (раз в 30 с при наличии изменений).

`DIFF_STABLE` применяется в общей ветке регулярного опроса, которая до
первого display-callback работает с шагом 5 с (состояние экрана ещё
неизвестно). Это осознанно: счётчики не должны порождать записи и в этот
короткий диагностический период; значения всё равно попадут в записи
`src=display`/`src=display2` и в первый же сэмпл с изменением другого поля.
Sleeptick (display off, 30 с) — всегда `DIFF_ALL`.

**Доказательство (бинарь).** `DiffValues` — `0x1400127d4`,
`evidence\elishnt.disasm.txt:17916`. `:17990` — `cbz w22, 0x140012914`:
при `w22=0` (`DIFF_STABLE`) сравнение `Exp` и установка бита `0x100000`
пропускаются. `:18027` — `cbz w22, 0x1400129b0`: при `w22=0` пропускается
`RtlCompareMemory` accounting и бит `0x4000000`. При `w22!=0` (`DIFF_ALL`)
оба сравнения выполняются. Это ровно то, что требует задание.

**ФАКТ (исходник/сборка).**
- `src\elishnt.c:1285-1320` — `DiffValues` с `CompareVolatile`;
  `:1888` — `DIFF_ALL` (sleeptick); `:1922` — `DIFF_STABLE` (sample).
- `evidence\round6-src.diff` — полный unified diff от
  `out\elishnt.round5.c` (исходник раунда 5) к `src\elishnt.c`; 6 940 байт,
  SHA1 `9800a23e78db3b245167ba0bbabb882bd4234ef3`.
- `build.log:61` — `clang exit: 0`; `:62` — `lld-link exit: 0`;
  `:226` — `SYS: 83456 bytes`; `:227-229` — SHA1. Предупреждения clang
  (15) — только из заголовков WDK (`arm64_neon.h`, `wdm.h`, `ntddk.h`),
  новых предупреждений из `elishnt.c` нет.
- `out\pe.txt:7` — `IMAGE_FILE_MACHINE_ARM64`; `:37` —
  `SizeOfImage=102400`; `:40` — `IMAGE_SUBSYSTEM_NATIVE`; `:9` —
  `TimeDateStamp=0x6AEE4C5B`.
- `sha1`/`sha1.txt`/`out\sha1`/`out\sha1.txt` (все четыре совпадают):
  sys `618b24a644883cfa7848950e6ebe9c914ee283c0`,
  source `b291047f65f8d56911bda86ccacce4c720164d16`,
  build `84761956b2bdcd207e4b16c36a28ba8ce6cbc3fc`.
- `evidence\elishnt.disasm.txt` переснят с этой сборки: 749 088 байт,
  SHA1 `fb188229c3b43010d0fa7c5801da202da3d73e4e`; ссылки на строки в
  §11.7 обновлены.

### 12.4. Что не проверено

- **На устройстве не запускалось.** ssh/adb/kd, установка и подпись
  запрещены; проверка только сборкой, исходником, PDB и дизассемблером.
- **Эффект P2 не измерен.** Утверждение, что при display on `Exp`/`Acct`
  меняются почти каждый сэмпл, взято из независимой проверки раунда 5;
  код раунда 5 действительно сравнивал их, поэтому запись на каждые 500 мс
  была возможна. После правки запись при display on создаётся только по
  остальным полям; фактическая частота на планшете не измерялась
  (ГИПОТЕЗА: станет заметно реже).
- **`AcctN` намеренно остаётся в сравнении.** Если чтение accounting
  начнёт сбоить, `AcctN` изменится и запись будет создана — это
  диагностически полезно и не является «обычным» изменением счётчиков.
- **Sleeptick.** Логика «раз в 30 с, только при изменении, только ring без
  дискового I/O» не менялась; добавилось лишь то, что сравнение sleeptick
  теперь явно `DIFF_ALL` (по смыслу — как в раунде 5).
