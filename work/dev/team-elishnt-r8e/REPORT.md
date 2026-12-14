# elishnt r8e — итоговый отчёт (r7 → r8e, ARM64, неподписанная сборка)

**Статус:** исходник r8e и собранный неподписанный бинарник готовы; механическая
приёмка `driver-checks.ps1` — `ИТОГ: PASS=17 FAIL=0` (exit code 0). Драйвер
**не подписывался, не устанавливался и не запускался на планшете** — это
запрещено условиями задачи и делается человеком-координатором. Поэтому **все
утверждения о поведении на живом устройстве в этом отчёте — ГИПОТЕЗЫ**;
живого лога с устройства нет.

**Рабочий каталог:** `C:\elish-pc\work\dev\team-elishnt-r8e` (единственное
записываемое место).
**База:** r7, `C:\elish-pc\work\dev\elishnt-r7`, `src\elishnt.c` 115669 байт,
3242 строки, sha1 `cfc766942466385241a41d2c3ef259ecbdfd4b44`.
**Дата:** 2026-11-07.
**Сборка/проверки:** builder-qa (независимо от разработчика), итоговые
доказательства в `evidence\QA-FINAL.txt` и `evidence\BUILD-FINAL.txt`.

---

## 0. Короткий итог

1. **ФАКТ:** в `src\elishnt.c` (r8e: 121927 байт, 3364 строки, sha1
   `d060dfa6871bf64ad1036ba0eede543ac7db6c11`) внесены четыре изменения
   (STEP1..STEP4), перечисленные в §1; реальный diff r7→r8e — 287 вставок /
   165 удалений (см. §3).
2. **ФАКТ:** сборка `build-elishnt.ps1` завершилась с exit code 0; clang exit 0,
   lld-link exit 0, 15 предупреждений и все из заголовков WDK (в самом
   `elishnt.c` предупреждений нет).
3. **ФАКТ:** `out\elishnt.unsigned.sys` — 112640 байт, sha1
   `9c83675e755ebc52283765a8c43e5c161b9d3269`; PE: COFF-ARM64,
   `IMAGE_FILE_MACHINE_ARM64 (0xAA64)`, `IMAGE_SUBSYSTEM_NATIVE (0x1)`,
   точка входа 0x1000; импорты только `ntoskrnl.exe` и `HAL.dll`.
4. **ФАКТ:** механическая приёмка: 17 правил `ACCEPTANCE.txt` — все PASS,
   итоговая строка ровно `ИТОГ: PASS=17 FAIL=0`, exit code 0. Базовая линия
   pristine r7 была `PASS=8 FAIL=9` (`evidence\qa-integrity.txt`).
5. **ФАКТ:** `sha1` == `sha1.txt` == `out\sha1` == `out\sha1.txt` (четыре
   побайтово одинаковых файла по 300 байт) и совпадают с SHA1-строками
   `build.log`; `build.log` == `out\build.log`. `BUILD-RESULT.txt` создаётся
   внешним конвейером и в рабочем каталоге на момент отчёта отсутствует.
6. **DEVIATION (ФАКТ):** epoch power callback (`GUID_LOW_POWER_EPOCH`) в r8e
   **сознательно не регистрируется**: GUID читается из `.rdata` ntoskrnl по
   RVA 0x147C0 только после UBR/version-гейта, а колбэки разрешено
   регистрировать только из `Start()`. Поле журнала `epoch_guid=` и формат
   записей `src=epoch` сохранены; `src=epoch`-записей в r8e не будет
   (см. §2).
7. **ГИПОТЕЗА (не проверено):** поведение на живом устройстве (реальные
   `T=`/`Q=`-строки, +3-секундный отложенный сброс, 120×5-секундное окно UBR,
   отсутствие epoch-записей) не проверялось: нет runtime-тестов, нет Verifier,
   нет циклов `pnputil /restart-device`. См. §9.

---

## 1. Что сделано (STEP1..STEP4)

Все правки — только в `src\elishnt.c`. `ACCEPTANCE.txt`, `driver-checks.ps1`,
`build-elishnt.ps1`, `elishnt.inf`, `elishnt_system.cmd`, `INSTALL.md` не
менялись (хэши см. §4.4 и §5).

### 1.1. STEP1 — порядок полей стартового заголовка журнала

Было (r7, `r7\src\elishnt.c:2712-2714`):

```
# elishnt start ver=r7 build=<Build> ubr=<Ubr> ...
```

Стало (r8e, `src\elishnt.c:2839-2842`; diff hunk `@@ -2709,9 +2836,9 @@`):

```
# elishnt start build=<Build> ver=r8 ubr=<Ubr> ubr_hex=0x... ntsize=0x... timestamp=0x... interval=... loglines=... sleepflush=... qcpep=ok|missing
```

`ver=` переехал **после** `build=`; `SbU64(&B, E->Build)` и
`SbU64(&B, E->Ubr)` сохранены (правило ACCEPTANCE `must:SbU64\(&B,\s*E->Ubr\)`
PASS). Остальные поля заголовка и все строки `T=`/`Q=` не менялись.

### 1.2. STEP2 — неблокирующий `Start()`, UBR/version-гейт и
`PerformInitialization()` в рабочем потоке

- **`Start()` теперь неблокирующий** (`src\elishnt.c:3064-3185`). Он делает
  только неблокирующую настройку: сброс состояния (`:3080-3125`), один
  `AllocResources` (`:3127`), `OpenParams` (`:3133`; `Guard` сохраняется в
  `E->ParamGuard`, `:3151`), `RtlGetVersion` → `E->Build` (`:3154-3158`),
  однократная инициализация событий `KeInitializeEvent(&E->StopEvent/&E->WakeEvent)`
  (`:3160-3163`; больше нигде не инициализируются), регистрация display-колбэка
  `PoRegisterPowerSettingCallback` (`:3165-3171`), `StartThread` (`:3173`),
  `E->Started = TRUE` (`:3183`). **`Start()` не читает UBR, не ждёт, не
  возвращает `STATUS_REVISION_MISMATCH`** (правило
  `nocall:Start:ReadUbr` PASS).
- **UBR-фаза в `ThreadProc`** (`src\elishnt.c:2362-2441`): до версии-гейта
  ничего не читается. Каждая попытка — прерываемое ожидание
  `KeWaitForMultipleObjects(1, {&E->StopEvent}, WaitAny, ..., 5 s)`
  (`:2373-2377`), затем `ReadUbr(&E->Ubr)` (`:2380`). Всего до 120 попыток
  (`:2391`), т.е. окно до 120×5 с = 10 минут.
  - `Build == 26100` и `UBR ∈ {4343, 4349}` → `InitDone = TRUE` и вызов
    `PerformInitialization(E)` (`:2430`).
  - build/UBR не совпали → `SawMismatch = TRUE` (`:2384-2388`); решение
    принимается только по истечении полного окна: пишется **дословный
    r7-текст** `# elishnt version mismatch: build=... ubr=... (0x...)
    expected=26100.4343|26100.4349; no reads` (`:2399-2409`).
  - UBR не читается вовсе → та же точка, но строка
    `# elishnt ubr-unavailable: build=... ubr=... (0x...) no reads`
    (`:2411-2417`) пишется **один раз** (`E->UbrUnavailableLogged`, `:2421`).
  - После терминальной строки — `KeWaitForSingleObject(&E->StopEvent, ...)`
    (`:2423-2425`) и `goto ThreadExit` (`:2645-2650`): без чтений, без
    освобождения ресурсов и без завершения по собственной инициативе —
    ресурсы освобождает только `Stop()`.
  - Ошибка `PerformInitialization` (`:2431-2438`): причина уже в журнале,
    поток не освобождает ресурсы, ждёт `StopEvent` и выходит.
  - Если регистрация display-колбэка не удалась в `Start()`, поток после
    успешной инициализации один раз пишет
    `# elishnt display callback registration failed` (`:2439-2440`).
- **`PerformInitialization()`** (`src\elishnt.c:2944-3062`) — блок r7
  `Start():2920-3029`, перенесённый в поток почти дословно: проверка
  `E->ParamGuard != 0` → `guard=1 blocked` (`:2957-2965`); взвод
  `Guard=1` + `ZwFlushKey` (`:2969-2974`); поиск базы ntoskrnl
  (`ExportNtBase`/`QueryNtBase`, `:2978-2995`), `ValidateImage` (`:2992`),
  `CheckRvas` (`:3004-3016`), `ReadEpochGuid` (`:3019`), первый полный цикл
  `ReadValues` + запись `SRC_START` (`:3022-3031`), `ReadPlatformStatics`
  (`:3034`), `QcpepInit(TRUE)` (`:3038`), снятие `Guard=0` + flush
  (`:3041-3048`), `FirstCycleOk = TRUE` (`:3049`), затем `LogStartHeader`,
  `LogStaticLine`, `LogOptFails`, `FlushLog(TRUE)`, первая `Q=`-строка
  `QcpepTick(TRUE)`, `LastFlush = Now` (`:3051-3059`).
  По правилам ACCEPTANCE функция **не вызывает** `KeInitializeEvent`,
  `PoRegisterPowerSettingCallback`, `ReadUbr`, `KeDelayExecutionThread` и
  **не вызывает `ReleaseResources` ни на одной ошибке** — все четыре
  `nocall:PerformInitialization:*` PASS.
- **`Stop()`** (`src\elishnt.c:3187-3214`) сохранён по логике r7: снятие
  display-колбэка (`:3194-3197`), `KeSetEvent(&E->StopEvent)` + ожидание
  потока + `ObDereferenceObject` (`:3199-3204`), финальные `FlushLogEx(TRUE,TRUE)`
  и `QFlush(TRUE)`, строка `# elishnt stop`, затем `ReleaseResources`
  (`:3206-3213`). Блок снятия epoch-колбэка удалён вместе с самой функцией
  `EpochCallback` (см. §2).
- `KeDelayExecutionThread` в коде нет — идентификатор встречается только в
  двух комментариях (`src\elishnt.c:2364` и `:2941`), что для проверки
  `driver-checks` несущественно (комментарии вырезаются).

### 1.3. STEP3 — отложенный единый `UnifiedFlush` через +3 с после display-on

- Новая константа `WAKE_FLUSH_DELAY_100NS (3LL * 10000000LL)` —
  `src\elishnt.c:285-287`.
- Новые поля `EXT` (`src\elishnt.c:418-498`): `ParamGuard` (`:427`),
  `WakeFlushPending` (`:476`), `WakeFlushAt` (`:477`),
  `UbrUnavailableLogged` (`:478`), `DisplayCbFailed` (`:479`).
- При display-on в `ThreadProc` теперь **не** вызываются
  `FlushLogEx(TRUE,TRUE)`/`QFlush(TRUE)`: вместо них выставляются
  `E->WakeFlushAt = Now + 3 s` и `E->WakeFlushPending = TRUE`
  (`src\elishnt.c:2530-2535`). При display-off отложенный сброс снимается
  (`:2537-2539`), как и в r7 выполняется `FlushLog(E, TRUE)` (при выключенном
  экране это no-op без `SleepFlush=1`).
- Пока `WakeFlushPending`, файловые записи запрещены: ранние выходы в
  `QFlush` (`:1469`) и `FlushLogEx` (`:2148`), а `LogWrite` уводит текст в
  `DeferBuf` (`:1975`). Условие везде `&& !E->Stopping`, поэтому `Stop()`
  обходит гейт и гарантированно дописывает журнал.
- Флаш по epoch-событию и контрольный `src=display2` через 2 с выполняются
  только если `!E->WakeFlushPending` (`:2551-2554`, `:2604-2607`);
  периодический сброс тоже под этим гейтом (`:2635`).
- Ожидание потока укорачивается до дедлайна `WakeFlushAt` (`:2482-2489`).
- Новая функция `UnifiedFlush()` (`src\elishnt.c:2215-2225`): снимает
  `WakeFlushPending`, затем `FlushLogEx(E, TRUE, TRUE)` (сначала отложенный
  текст и записи кольца) и `QFlush(E, TRUE)` (затем строки `Q=`). Вызывается
  только из рабочего потока и только после дедлайна (`:2628-2633`).
- Следствие (ГИПОТЕЗА, не проверено на устройстве): в окне display-on+0..+3 с
  драйвер не пишет на диск ни одной строки журнала; после дедлайна — один
  «единый» сброс. Строки `start`/ошибки до/после окна ведут себя как в r7.

### 1.4. STEP4 — переименование макросов qcpep sleep-set

`QCPEP_CTX_SLEEP_COUNT` → `QCPEP_SOBJ_SLEEP_COUNT` (`src\elishnt.c:168`),
`QCPEP_CTX_SLEEP_ARRAY` → `QCPEP_SOBJ_SLEEP_ARRAY` (`:169`); обновлены оба
употребления (`:1316`, `:1320`). Значения и комментарии те же. Проверено:
`QCPEP_CTX_SLEEP_` в файле — 0 вхождений (правило `forbid:QCPEP_CTX_SLEEP_`
PASS). Смысл: имена отражают, что смещения отсчитываются от
`QCPEP_SOBJ_RVA` (=`&DAT_1401c8ad0`), а не от `ctx`.

### 1.5. Что НЕ менялось

- Формат записей `T=` (порядок полей) и строк `Q=` — `FormatRecord`
  (`src\elishnt.c:2028-2122`) в diff не входит.
- `OpenParams` (`:705-742`), Guard-протокол, правило «во сне нет файлового
  I/O», все чтения ntoskrnl/qcpep, RVA-константы, `SleepFlush`-контракт.
- Параметры реестра: тех же четырёх имён и значений по умолчанию нет
  изменений; `Guard` теперь читается в `Start()`, но применяется (взвод/снятие)
  в потоке.
- `build-elishnt.ps1`, `elishnt.inf`, `elishnt_system.cmd`, `INSTALL.md`,
  `ACCEPTANCE.txt`, `driver-checks.ps1` — без изменений (см. §4.4, §5).

---

## 2. DEVIATION: epoch power callback сознательно не регистрируется

**ФАКТ (r7):** GUID `GUID_LOW_POWER_EPOCH` не выдумывается, а читается из
`.rdata` ntoskrnl по RVA `0x147C0` (`RVA_GUID_LOW_POWER_EPOCH`,
`src\elishnt.c:137`; чтение — `ReadEpochGuid`, `:2906-2926`). Вызов
`ReadEpochGuid` находится в блоке, который в r7 выполнялся **после**
UBR/version-гейта. Регистрация колбэка в r7 делалась в `Start()` уже после
этого блока (`r7\src\elishnt.c:3047-3055`).

**ФАКТ (r8e):** в r8e `Start()` обязан быть неблокирующим и не имеет права
читать UBR/ядро до гейта, а `PerformInitialization()` — не имеет права
вызывать `PoRegisterPowerSettingCallback`. Поэтому epoch-колбэк не
регистрируется:
- функция `EpochCallback` удалена — идентификатор `EpochCallback` в
  `src\elishnt.c` встречается 0 раз; вместо неё оставлен комментарий
  (`:2249-2252`);
- в `Start()` регистрируется **только** `GUID_CONSOLE_DISPLAY_STATE`
  (`:3165-3171`); это же правило `mustcall:Start:PoRegisterPowerSettingCallback`
  делает PASS;
- в `Stop()` нет снятия epoch-колбэка (осталось только снятие display-колбэка,
  `:3194-3197`);
- `ReadEpochGuid` сохранён и вызывается в `PerformInitialization` (`:3019`)
  **только** для поля `epoch_guid=yes|no` второй строки заголовка
  (`:2858-2861`). Поле и формат сохранены.
- Поля `EpochGuid`/`EpochHandle` в `EXT` (`:435`, `:482`) и ветка
  `SRC_EPOCH` (`:348`, `:2116`, `:2549`) сохранены для совместимости формата;
  `EpochHandle` всегда NULL. Благодаря этому формат журнала не меняется.

**ФАКТ (следствие кода):** поскольку `PendingEpoch`/`EpochValue` теперь никто
не выставляет, ветка `src=epoch` в `ThreadProc` недостижима.

**ГИПОТЕЗА (не проверено на устройстве):** на живом планшете в журнале r8e
не будет строк `src=epoch`; строка `epoch_guid=yes|no` будет заполнена по
факту чтения GUID после гейта (значение GUID — из `.rdata` ntoskrnl, его
содержимое локально не проверялось). Это осознанное отклонение, а не дефект:
альтернатива — нарушить запрет «никаких чтений ядра до version-гейта» или
«колбэки только из `Start()`».

---

## 3. Реальный diff r7 → r8e

Команда (из `C:\elish-pc\work\dev\team-elishnt-r8e`):

```powershell
git diff --no-index -- C:\elish-pc\work\dev\elishnt-r7\src\elishnt.c src\elishnt.c 2>$null
```

Статистика: **287 insertions(+), 165 deletions(-)**. Полный вывод сохранён в
`evidence\r8e-src.diff` (29593 байта, 694 строки) и приведён ниже целиком.
Содержимое побайтово соответствует коду, собранному в финальный SYS
(sha1 src `d060dfa6…`), и построчно совпадает с diff, который независимо
проверил builder-qa (`evidence\QA-DIFF-FINAL.txt`: 694 строки, 0 отличий;
различие только в переводах строк/кодировке файла). Никакой «придуманный»
код в отчёт не вставлен.

`build-elishnt.ps1` и `elishnt.inf` относительно r7 не изменялись:
sha1 `84761956b2bdcd207e4b16c36a28ba8ce6cbc3fc` и
`43b1e534093ed45920d74fc9f8aefb68044fcca8` соответственно (полные sha1 — §5).
`elishnt_system.cmd` и `INSTALL.md` также побайтово совпадают с r7-версиями
(проверено `Get-FileHash`).

```diff
diff --git "a/C:\\elish-pc\\work\\dev\\elishnt-r7\\src\\elishnt.c" "b/src\\elishnt.c"
index 756e0ab..080efb8 100644
--- "a/C:\\elish-pc\\work\\dev\\elishnt-r7\\src\\elishnt.c"
+++ "b/src\\elishnt.c"
@@ -51,25 +51,29 @@
  *     "# elishnt sleeptick read fail" line is buffered in memory and no
  *     further reads are attempted until the display turns on again.  A
  *     display change is sampled immediately and, after the display turns on,
- *     once more 2 s later; the first sample on display-on drains the whole
- *     buffered journal to disk.  Epoch events are sampled as they arrive.
+ *     once more 2 s later; after display-on all journal writes are deferred
+ *     until +3 s, then one UnifiedFlush drains the whole buffered journal
+ *     (records and deferred text first, then the Q= lines).  No epoch
+ *     callback is registered in r8e, so no epoch event records are produced.
  *     The periodic flush interval is 30 s while the display is off (5 s
  *     while it is on), but it performs no I/O while the display is off.
  *   - The oldest unflushed records (at most Parameters\LogLines per ordinary
  *     flush, default 64) are appended to \SystemRoot\elishnt.log with
- *     ZwWriteFile at PASSIVE_LEVEL; a display-on drain or Stop keeps writing
- *     batches until the ring is empty.  The file is opened with
+ *     ZwWriteFile at PASSIVE_LEVEL; the +3 s wake UnifiedFlush or Stop keeps
+ *     writing batches until the ring is empty.  The file is opened with
  *     FILE_WRITE_THROUGH; event writes (display / epoch / start / stop /
  *     errors) additionally call ZwFlushBuffersFile.  Periodic ticks rely on
  *     FILE_WRITE_THROUGH and do not force an extra cache flush.  Records
  *     overwritten in the ring before they reach the file are reported by
  *     "# ring overflow: dropped N oldest records" at the start of the next
  *     block.
- *   - PoRegisterPowerSettingCallback on GUID_CONSOLE_DISPLAY_STATE (always) and
- *     on GUID_LOW_POWER_EPOCH (the GUID itself is read from ntoskrnl .rdata at
- *     RVA 0x147C0, so no invented GUID). A callback only signals the system
- *     thread; the thread takes a fresh sample and writes an event record with
- *     the same fields.
+ *   - PoRegisterPowerSettingCallback on GUID_CONSOLE_DISPLAY_STATE only, once,
+ *     from Start; a callback only signals the system thread, which takes a
+ *     fresh sample and writes an event record.  GUID_LOW_POWER_EPOCH is read
+ *     from ntoskrnl .rdata at RVA 0x147C0 only after the UBR/version gate and
+ *     is used solely for the journal header epoch_guid= field; no epoch
+ *     callback is registered (r8e deviation: callbacks may only be registered
+ *     from Start, which must not read the gated epoch GUID).
  *
  * Safety
  * ------
@@ -161,8 +165,8 @@
 #define QCPEP_CTX_MODE_COUNT            0x00000620UL  /* ULONG */
 #define QCPEP_SOBJ_RVA                  0x001C8AD0UL  /* sleep-set object (&DAT_1401c8ad0), NOT ctx */
 #define QCPEP_SOBJ_BYTES                0x000000A8UL  /* through +0xA0 + 8 */
-#define QCPEP_CTX_SLEEP_COUNT           0x00000098UL  /* ULONG, relative to QCPEP_SOBJ_RVA */
-#define QCPEP_CTX_SLEEP_ARRAY           0x000000A0UL  /* ptr -> 0x158 records */
+#define QCPEP_SOBJ_SLEEP_COUNT          0x00000098UL  /* ULONG, relative to QCPEP_SOBJ_RVA */
+#define QCPEP_SOBJ_SLEEP_ARRAY          0x000000A0UL  /* ptr -> 0x158 records */
 #define QCPEP_SLEEP_STRIDE              0x00000158UL
 #define QCPEP_SLEEP_DESC_OFF            0x00000038UL
 #define QCPEP_SLEEP_DESC_SIZE           0x00000028UL
@@ -278,6 +282,9 @@ static const ULONG gAllowedUbr[] = { 4343UL, 4349UL };
    the screen may already be off; poll no faster than this. */
 #define DISPLAY_UNKNOWN_WAIT_100NS      (5LL * 10000000LL)
 #define POST_ON_SAMPLE_100NS            (2LL * 10000000LL)
+/* r8e STEP3: after display-on the whole wake journal write is deferred until
+   this deadline; one UnifiedFlush then drains records and Q= lines. */
+#define WAKE_FLUSH_DELAY_100NS          (3LL * 10000000LL)
 
 #define KERNEL_VA_MIN                   0xFFFF800000000000ULL
 
@@ -417,6 +424,7 @@ typedef struct _EXT {
     ULONG IntervalMs;
     ULONG LogLines;
     ULONG SleepFlush;              /* Parameters\SleepFlush == 1: old on-disk sleep log */
+    ULONG ParamGuard;              /* Parameters\Guard, read by Start, used in thread */
 
     ULONG64 NtBase;
     ULONG NtSize;
@@ -465,6 +473,10 @@ typedef struct _EXT {
     BOOLEAN PostOnPending;         /* need a +2 s sample after display on */
     LARGE_INTEGER PostOnAt;        /* absolute KeQuerySystemTime deadline */
     BOOLEAN SleepReadFailed;       /* sleeptick read failed: no reads this sleep */
+    BOOLEAN WakeFlushPending;      /* display-on flush deferred to WakeFlushAt */
+    LARGE_INTEGER WakeFlushAt;     /* absolute KeQuerySystemTime deadline */
+    BOOLEAN UbrUnavailableLogged;  /* one-line "# ubr-unavailable" written */
+    BOOLEAN DisplayCbFailed;       /* display callback registration failed */
 
     PVOID DisplayHandle;
     PVOID EpochHandle;
@@ -1301,11 +1313,11 @@ static ULONG QcpepBuildLine(PEXT E, const LARGE_INTEGER *Now,
            to the object returned by FUN_140035338 = &DAT_1401c8ad0
            (qcpep8250.c:19921, used by 0x30B10), NOT to ctx 0x1C7780. */
         ArrOk = RvaInImage((PVOID)E->QcpepBase, QCPEP_SOBJ_RVA, QCPEP_SOBJ_BYTES) &&
-                SafeRead64(E->QcpepBase + QCPEP_SOBJ_RVA + QCPEP_CTX_SLEEP_ARRAY, &SleepArr) &&
+                SafeRead64(E->QcpepBase + QCPEP_SOBJ_RVA + QCPEP_SOBJ_SLEEP_ARRAY, &SleepArr) &&
                 SleepArr && IsKernelVa(SleepArr) && (SleepArr & 7) == 0 &&
                 MmIsAddressValid((PVOID)SleepArr);
         if (!RvaInImage((PVOID)E->QcpepBase, QCPEP_SOBJ_RVA, QCPEP_SOBJ_BYTES) ||
-            !SafeRead32(E->QcpepBase + QCPEP_SOBJ_RVA + QCPEP_CTX_SLEEP_COUNT, &Sn)) {
+            !SafeRead32(E->QcpepBase + QCPEP_SOBJ_RVA + QCPEP_SOBJ_SLEEP_COUNT, &Sn)) {
             SbStr(&B, " sl=na");
             ++Bad;
         } else {
@@ -1454,6 +1466,7 @@ static VOID QFlush(PEXT E, BOOLEAN DrainAll)
     ULONG64 First, Lost, S, LastGood;
 
     if (!E->QRing || !E->LogBuf) return;
+    if (E->WakeFlushPending && !E->Stopping) return;
     if (SleepIoSuppressed(E)) return;
 
     for (;;) {
@@ -1956,9 +1969,10 @@ static BOOLEAN LogWrite(PEXT E, const char *Text, ULONG Len, BOOLEAN Flush)
 
     if (!Text || Len == 0) return FALSE;
 
-    /* Never touch the file system while the display is off: buffer the text
-       in memory and let the next allowed flush write it. */
-    if (SleepIoSuppressed(E)) {
+    /* Never touch the file system while the display is off or while a wake
+       flush is deferred: buffer the text in memory and let the next allowed
+       flush write it. */
+    if (SleepIoSuppressed(E) || (E->WakeFlushPending && !E->Stopping)) {
         DeferAppend(E, Text, Len);
         return FALSE;
     }
@@ -2131,6 +2145,7 @@ static VOID FlushLogEx(PEXT E, BOOLEAN Flush, BOOLEAN DrainAll)
     ULONG64 Head, First, S, LastGood, Lost, Batch, Pending;
 
     if (!E->LogBuf) return;
+    if (E->WakeFlushPending && !E->Stopping) return;
     /* No file-system access while the display is off, unless the old
        behaviour was requested (SleepFlush=1) or this is the Stop flush. */
     if (SleepIoSuppressed(E)) return;
@@ -2197,6 +2212,18 @@ static VOID FlushLog(PEXT E, BOOLEAN Flush)
     FlushLogEx(E, Flush, FALSE);
 }
 
+/* r8e STEP3: one deferred wake flush.  Every journal/disk write for a
+   display-on wake is postponed until WakeFlushAt (display on + 3 s); this
+   drains the deferred diagnostic text and the records first, then the Q=
+   lines.  Runs only from the worker thread, only after the deadline; it
+   clears the gate before flushing so the file paths proceed. */
+static VOID UnifiedFlush(PEXT E)
+{
+    E->WakeFlushPending = FALSE;
+    FlushLogEx(E, TRUE, TRUE);
+    QFlush(E, TRUE);
+}
+
 /* ------------------------------------------------------------------ */
 /* power setting callbacks                                             */
 /* ------------------------------------------------------------------ */
@@ -2219,22 +2246,10 @@ static NTSTATUS DisplayCallback(LPCGUID SettingGuid, PVOID Value,
     return STATUS_SUCCESS;
 }
 
-static NTSTATUS EpochCallback(LPCGUID SettingGuid, PVOID Value,
-                              ULONG ValueLength, PVOID Context)
-{
-    PEXT E = (PEXT)Context;
-    ULONG V = 0;
-
-    UNREFERENCED_PARAMETER(SettingGuid);
-    if (!E) return STATUS_SUCCESS;
-    if (Value && ValueLength >= sizeof(ULONG)) {
-        RtlCopyMemory(&V, Value, sizeof(V));
-        E->EpochValue = (LONG)V;
-        InterlockedIncrement(&E->PendingEpoch);
-        KeSetEvent(&E->WakeEvent, IO_NO_INCREMENT, FALSE);
-    }
-    return STATUS_SUCCESS;
-}
+/* r8e: the epoch power callback is intentionally NOT registered.  Its GUID is
+   a gated ntoskrnl .rdata read (ReadEpochGuid), and callbacks may only be
+   registered from Start, before the version gate has run.  The epoch_guid=
+   header field and SRC_EPOCH record path are kept for journal compatibility. */
 
 /* ------------------------------------------------------------------ */
 /* system thread                                                       */
@@ -2332,9 +2347,98 @@ static BOOLEAN ReadOrLog(PEXT E, PVALUES V, const LARGE_INTEGER *Now)
     return FALSE;
 }
 
+/* r8e: run by the worker thread after the UBR/version gate passes.  Defined
+   after UbrAllowed(); declared here for ThreadProc. */
+static BOOLEAN UbrAllowed(ULONG Ubr);
+static NTSTATUS PerformInitialization(PEXT E);
+
 static VOID ThreadProc(PVOID Context)
 {
     PEXT E = (PEXT)Context;
+    BOOLEAN InitDone = FALSE;
+    BOOLEAN SawMismatch = FALSE;
+    ULONG Attempts = 0;
+
+    /* r8e: the UBR read and the whole version gate live here, not in Start.
+       Every wait is interruptible by StopEvent and there is no
+       KeDelayExecutionThread.  Nothing is read before the gate passes. */
+    while (!InitDone) {
+        PVOID Obj[1];
+        KWAIT_BLOCK Wb[1];
+        LARGE_INTEGER T;
+        NTSTATUS Wst;
+        NTSTATUS Ust;
+        SB B;
+
+        Obj[0] = &E->StopEvent;
+        T.QuadPart = -50000000LL;              /* 5 s, interruptible by Stop */
+        Wst = KeWaitForMultipleObjects(1, Obj, WaitAny, Executive, KernelMode,
+                                       FALSE, &T, Wb);
+        if (Wst == STATUS_WAIT_0) goto ThreadExit;   /* Stop: no reads */
+        ++Attempts;
+
+        Ust = ReadUbr(&E->Ubr);
+        if (NT_SUCCESS(Ust) && E->Build == EXPECTED_BUILD &&
+            UbrAllowed(E->Ubr)) {
+            InitDone = TRUE;
+        } else if (NT_SUCCESS(Ust)) {
+            /* Per spec a version mismatch is not terminal by itself: remember
+               it, keep retrying, and decide after the full 120 x 5 s window. */
+            SawMismatch = TRUE;
+        }
+
+        if (!InitDone) {
+            if (Attempts >= 120) {
+                /* Terminal right after the 120th failed attempt (no extra
+                   wait): exactly one line, once, then no reads at all. */
+                if (!E->UbrUnavailableLogged) {
+                    if (E->LogBuf) {
+                        SbInit(&B, E->LogBuf, E->LogBufSize);
+                        if (SawMismatch) {
+                            /* r7 text, verbatim. */
+                            SbStr(&B, "# elishnt version mismatch: build=");
+                            SbU64(&B, E->Build);
+                            SbStr(&B, " ubr=");
+                            SbU64(&B, E->Ubr);
+                            SbStr(&B, " (0x");
+                            SbHex(&B, E->Ubr, 8);
+                            SbStr(&B, ") expected=");
+                            SbU64(&B, EXPECTED_BUILD);
+                            SbStr(&B, ".4343|");
+                            SbU64(&B, EXPECTED_BUILD);
+                            SbStr(&B, ".4349; no reads\n");
+                        } else {
+                            SbStr(&B, "# elishnt ubr-unavailable: build=");
+                            SbU64(&B, E->Build);
+                            SbStr(&B, " ubr=");
+                            SbU64(&B, E->Ubr);
+                            SbStr(&B, " (0x");
+                            SbHex(&B, E->Ubr, 8);
+                            SbStr(&B, ") no reads\n");
+                        }
+                        LogWrite(E, B.Buf, B.Len, TRUE);
+                    }
+                    E->UbrUnavailableLogged = TRUE;
+                }
+                KeWaitForSingleObject(&E->StopEvent, Executive, KernelMode,
+                                      FALSE, NULL);
+                goto ThreadExit;
+            }
+            continue;
+        }
+
+        Wst = PerformInitialization(E);
+        if (!NT_SUCCESS(Wst)) {
+            /* PerformInitialization already wrote the reason.  Never read
+               further, never free resources and never terminate here:
+               Stop() owns the cleanup. */
+            KeWaitForSingleObject(&E->StopEvent, Executive, KernelMode,
+                                  FALSE, NULL);
+            goto ThreadExit;
+        }
+        if (E->DisplayCbFailed)
+            LogString(E, "# elishnt display callback registration failed");
+    }
 
     for (;;) {
         KWAIT_BLOCK Wb[2];
@@ -2375,6 +2479,14 @@ static VOID ThreadProc(PVOID Context)
             Rem = E->PostOnAt.QuadPart - Clock.QuadPart;
             if (Rem < Wait100ns) Wait100ns = Rem;
         }
+        /* A deferred wake flush shortens the wait to its deadline as well. */
+        if (!DisplayOff && E->WakeFlushPending) {
+            LARGE_INTEGER Clock;
+            LONGLONG Rem;
+            KeQuerySystemTime(&Clock);
+            Rem = E->WakeFlushAt.QuadPart - Clock.QuadPart;
+            if (Rem < Wait100ns) Wait100ns = Rem;
+        }
         if (Wait100ns < 10000LL) Wait100ns = 10000LL;   /* never busy-spin */
         Timeout.QuadPart = -Wait100ns;
 
@@ -2415,13 +2527,16 @@ static VOID ThreadProc(PVOID Context)
                 E->PostOnPending = TRUE;
                 /* New wake period: allow one sleep-tick attempt again. */
                 E->SleepReadFailed = FALSE;
-                /* Display is on: write everything buffered during sleep
-                   right after this first sample. */
-                FlushLogEx(E, TRUE, TRUE);
-                /* Drain the Q= lines buffered during sleep as well. */
-                QFlush(E, TRUE);
+                /* r8e STEP3: defer every journal/disk write of this wake
+                   (records, deferred diagnostics and Q= lines) until the
+                   +3 s deadline; one UnifiedFlush then drains it all. */
+                E->WakeFlushAt.QuadPart = Now.QuadPart +
+                                          WAKE_FLUSH_DELAY_100NS;
+                E->WakeFlushPending = TRUE;
             } else {
                 E->PostOnPending = FALSE;
+                E->WakeFlushPending = FALSE;
+                E->WakeFlushAt.QuadPart = 0;
                 /* Suppressed while the display is off (no-op unless
                    SleepFlush=1). */
                 FlushLog(E, TRUE);
@@ -2433,8 +2548,10 @@ static VOID ThreadProc(PVOID Context)
         if (DidEpoch) {
             AppendRecord(E, &V, SRC_EPOCH, (ULONG)E->EpochValue,
                          0, &Now, &Qpc);
-            FlushLog(E, TRUE);
-            E->LastFlush = Now;
+            if (!E->WakeFlushPending) {
+                FlushLog(E, TRUE);
+                E->LastFlush = Now;
+            }
         }
 
         /* Display off, plain timeout: one read-only sample, appended to the
@@ -2484,8 +2601,10 @@ static VOID ThreadProc(PVOID Context)
             E->HavePrev = TRUE;
             E->PostOnPending = FALSE;
             DidPostOn = TRUE;
-            FlushLog(E, TRUE);
-            E->LastFlush = Now;
+            if (!E->WakeFlushPending) {
+                FlushLog(E, TRUE);
+                E->LastFlush = Now;
+            }
         }
 
         /* Regular polling only while the display is on (or before the first
@@ -2506,7 +2625,14 @@ static VOID ThreadProc(PVOID Context)
            is buffered, so no I/O and no extra wakeups are added. */
         QcpepTick(E, &Now, FALSE);
 
-        if (!SleepIoSuppressed(E)) {
+        /* r8e STEP3: the single deferred wake flush, only after its deadline
+           (deferred text + records first, then the Q= lines). */
+        if (E->WakeFlushPending && Now.QuadPart >= E->WakeFlushAt.QuadPart) {
+            UnifiedFlush(E);
+            E->LastFlush = Now;
+        }
+
+        if (!SleepIoSuppressed(E) && !E->WakeFlushPending) {
             LONGLONG Period = DisplayOff ? FLUSH_PERIOD_OFF_100NS
                                          : FLUSH_PERIOD_ON_100NS;
             if (Now.QuadPart - E->LastFlush.QuadPart >= Period) {
@@ -2516,6 +2642,7 @@ static VOID ThreadProc(PVOID Context)
         }
     }
 
+ThreadExit:
     /* Drain whatever is left before the thread exits; suppressed while the
        display is off unless Stop is already in progress. */
     FlushLogEx(E, TRUE, TRUE);
@@ -2709,9 +2836,9 @@ static VOID LogStartHeader(PEXT E)
 
     if (!E->LogBuf) return;
     SbInit(&B, E->LogBuf, E->LogBufSize);
-    SbStr(&B, "# elishnt start ver=r7 build=");
+    SbStr(&B, "# elishnt start build=");
     SbU64(&B, E->Build);
-    SbStr(&B, " ubr=");
+    SbStr(&B, " ver=r8 ubr=");
     SbU64(&B, E->Ubr);
     SbStr(&B, " ubr_hex=0x");
     SbHex(&B, E->Ubr, 8);
@@ -2808,15 +2935,17 @@ static BOOLEAN UbrAllowed(ULONG Ubr)
     return FALSE;
 }
 
-static NTSTATUS Start(PEXT E)
+/* r8e: every kernel-memory read and the first-cycle journal happen here, in
+   the worker thread, AFTER the UBR/version gate in ThreadProc.  Start() stays
+   non-blocking.  This function must NOT call KeInitializeEvent,
+   PoRegisterPowerSettingCallback, ReadUbr or KeDelayExecutionThread, and must
+   NOT call ReleaseResources on any error path: it only logs the reason and
+   returns; Stop() frees the resources later. */
+static NTSTATUS PerformInitialization(PEXT E)
 {
     NTSTATUS St;
-    ULONG Guard = 1, Interval = DEFAULT_INTERVAL_MS, Lines = LOG_DEFAULT_LINES;
-    ULONG SleepFlush = 0;
     ULONG64 Base1 = 0, Base2;
     ULONG Size = 0, TimeStamp = 0;
-    ULONG Build = 0, Ubr = 0xFFFFFFFFUL;
-    RTL_OSVERSIONINFOW Vi;
     VALUES V;
     ULONG FailId = 0;
     ULONG64 FailAddr = 0;
@@ -2824,101 +2953,8 @@ static NTSTATUS Start(PEXT E)
     ULONG BadRva = 0;
     const char *BadName = NULL;
 
-    if (E->Started) return STATUS_SUCCESS;
-
-    E->WriteSeq = 0;
-    E->FlushedSeq = 0;
-    E->HavePrev = FALSE;
-    E->OptDisabled = 0;
-    E->OptLogged = 0;
-    E->OptFailNew = 0;
-    RtlZeroMemory(E->OptAddr, sizeof(E->OptAddr));
-    E->StaticTried = FALSE;
-    E->StaticN = 0;
-    RtlZeroMemory(E->Static, sizeof(E->Static));
-    E->GuardArmed = FALSE;
-    E->FirstCycleOk = FALSE;
-    E->ImageOk = FALSE;
-    E->HaveEpochGuid = FALSE;
-    E->PendingDisplay = 0;
-    E->PendingEpoch = 0;
-    E->DisplayValue = 0;
-    E->DisplayKnown = FALSE;
-    E->EpochValue = 0;
-    E->PostOnPending = FALSE;
-    E->PostOnAt.QuadPart = 0;
-    E->SleepReadFailed = FALSE;
-    E->Stopping = FALSE;
-    E->SleepFlush = FALSE;
-    E->DeferLen = 0;
-    E->DeferBuf[0] = 0;
-    E->QcpepTried = FALSE;
-    E->QcpepFound = FALSE;
-    E->QcpepReason = QREASON_NONE;
-    E->QcpepBase = 0;
-    E->QcpepSize = 0;
-    E->QcpepTimeStamp = 0;
-    E->QcpepRetryAt.QuadPart = 0;
-    E->QcpepLastLog.QuadPart = 0;
-    E->QWriteSeq = 0;
-    E->QFlushedSeq = 0;
-
-    St = AllocResources(E);
-    if (!NT_SUCCESS(St)) return St;
-
-    St = OpenParams(E, &Guard, &Interval, &Lines, &SleepFlush);
-    if (!NT_SUCCESS(St)) {
-        SB B;
-        if (E->LogBuf) {
-            SbInit(&B, E->LogBuf, E->LogBufSize);
-            SbStr(&B, "# elishnt cannot open Parameters (0x");
-            SbHex(&B, (ULONG)St, 8);
-            SbStr(&B, "), no reads\n");
-            LogWrite(E, B.Buf, B.Len, TRUE);
-        }
-        ReleaseResources(E);
-        return St;
-    }
-    E->IntervalMs = Interval;
-    E->LogLines = Lines;
-    /* Literal parameter contract: exactly 1 restores the old on-disk sleep
-       log; the default 0 (and any other value) keeps sleep I/O suppressed. */
-    E->SleepFlush = (SleepFlush == 1) ? TRUE : FALSE;
-
-    /* ---- version gate: no kernel-memory reads before this passes ---- */
-    RtlZeroMemory(&Vi, sizeof(Vi));
-    Vi.dwOSVersionInfoSize = sizeof(Vi);
-    St = RtlGetVersion(&Vi);
-    if (NT_SUCCESS(St)) Build = Vi.dwBuildNumber;
-    {
-        NTSTATUS Ust = ReadUbr(&Ubr);
-        if (!NT_SUCCESS(Ust)) Ubr = 0xFFFFFFFFUL;
-    }
-    E->Build = Build;
-    E->Ubr = Ubr;
-    if (!NT_SUCCESS(St) || Build != EXPECTED_BUILD || !UbrAllowed(Ubr)) {
-        SB B;
-        if (E->LogBuf) {
-            SbInit(&B, E->LogBuf, E->LogBufSize);
-            SbStr(&B, "# elishnt version mismatch: build=");
-            SbU64(&B, Build);
-            SbStr(&B, " ubr=");
-            SbU64(&B, Ubr);
-            SbStr(&B, " (0x");
-            SbHex(&B, Ubr, 8);
-            SbStr(&B, ") expected=");
-            SbU64(&B, EXPECTED_BUILD);
-            SbStr(&B, ".4343|");
-            SbU64(&B, EXPECTED_BUILD);
-            SbStr(&B, ".4349; no reads\n");
-            LogWrite(E, B.Buf, B.Len, TRUE);
-        }
-        ReleaseResources(E);
-        return STATUS_REVISION_MISMATCH;
-    }
-
     /* ---- Guard: nonzero means "the previous first cycle died" ---- */
-    if (Guard != 0) {
+    if (E->ParamGuard != 0) {
         SB B;
         if (E->LogBuf) {
             SbInit(&B, E->LogBuf, E->LogBufSize);
@@ -2926,7 +2962,6 @@ static NTSTATUS Start(PEXT E)
                       "(set Parameters\\Guard=0 to arm one cycle)\n");
             LogWrite(E, B.Buf, B.Len, TRUE);
         }
-        ReleaseResources(E);
         return STATUS_DEVICE_CONFIGURATION_ERROR;
     }
 
@@ -2935,7 +2970,6 @@ static NTSTATUS Start(PEXT E)
     if (NT_SUCCESS(St)) St = ZwFlushKey(E->ParamsKey);
     if (!NT_SUCCESS(St)) {
         LogString(E, "# elishnt cannot arm Guard=1, no reads");
-        ReleaseResources(E);
         return STATUS_DEVICE_CONFIGURATION_ERROR;
     }
     E->GuardArmed = TRUE;
@@ -2952,14 +2986,12 @@ static NTSTATUS Start(PEXT E)
         } else {
             LogString(E, "# elishnt cannot locate ntoskrnl, no reads "
                          "(Guard stays 1)");
-            ReleaseResources(E);
             return STATUS_NOT_FOUND;
         }
     }
     if (!Base1 || !ValidateImage((PVOID)Base1, &Size, &TimeStamp)) {
         LogString(E, "# elishnt ntoskrnl PE validation failed, no reads "
                      "(Guard stays 1)");
-        ReleaseResources(E);
         return STATUS_INVALID_IMAGE_FORMAT;
     }
     E->NtBase = Base1;
@@ -2980,7 +3012,6 @@ static NTSTATUS Start(PEXT E)
             SbStr(&B, " (Guard stays 1)\n");
             LogWrite(E, B.Buf, B.Len, TRUE);
         }
-        ReleaseResources(E);
         return STATUS_INVALID_IMAGE_FORMAT;
     }
     E->ImageOk = TRUE;
@@ -2993,7 +3024,6 @@ static NTSTATUS Start(PEXT E)
     if (!ReadValues(E, &V, &FailId, &FailAddr)) {
         LogReadError(E, FailId, FailAddr, &Now);
         LogString(E, "# elishnt first cycle failed, Guard stays 1");
-        ReleaseResources(E);
         return STATUS_IO_DEVICE_ERROR;
     }
     AppendRecord(E, &V, SRC_START, 0, 0xFFFFFFFFUL, &Now, &Qpc);
@@ -3028,30 +3058,126 @@ static NTSTATUS Start(PEXT E)
     QcpepTick(E, &Now, TRUE);
     E->LastFlush = Now;
 
-    KeInitializeEvent(&E->StopEvent, NotificationEvent, FALSE);
-    KeInitializeEvent(&E->WakeEvent, NotificationEvent, FALSE);
-    St = StartThread(E);
+    return STATUS_SUCCESS;
+}
+
+/* r8e: Start() is non-blocking.  It owns only the non-blocking setup: state
+   reset, buffers/key, parameters, RtlGetVersion->Build, the events and the
+   display power callback (initialized/registered exactly once, here), then the
+   worker thread.  The UBR read, the version gate, every kernel read and the
+   first cycle run in ThreadProc/PerformInitialization, so Start never waits,
+   never reads the UBR and never returns STATUS_REVISION_MISMATCH. */
+static NTSTATUS Start(PEXT E)
+{
+    NTSTATUS St;
+    ULONG Guard = 1, Interval = DEFAULT_INTERVAL_MS, Lines = LOG_DEFAULT_LINES;
+    ULONG SleepFlush = 0;
+    ULONG Build = 0;
+    RTL_OSVERSIONINFOW Vi;
+
+    if (E->Started) return STATUS_SUCCESS;
+
+    E->WriteSeq = 0;
+    E->FlushedSeq = 0;
+    E->HavePrev = FALSE;
+    E->OptDisabled = 0;
+    E->OptLogged = 0;
+    E->OptFailNew = 0;
+    RtlZeroMemory(E->OptAddr, sizeof(E->OptAddr));
+    E->StaticTried = FALSE;
+    E->StaticN = 0;
+    RtlZeroMemory(E->Static, sizeof(E->Static));
+    E->GuardArmed = FALSE;
+    E->FirstCycleOk = FALSE;
+    E->ImageOk = FALSE;
+    E->HaveEpochGuid = FALSE;
+    E->PendingDisplay = 0;
+    E->PendingEpoch = 0;
+    E->DisplayValue = 0;
+    E->DisplayKnown = FALSE;
+    E->EpochValue = 0;
+    E->PostOnPending = FALSE;
+    E->PostOnAt.QuadPart = 0;
+    E->SleepReadFailed = FALSE;
+    E->Stopping = FALSE;
+    E->SleepFlush = FALSE;
+    E->DeferLen = 0;
+    E->DeferBuf[0] = 0;
+    E->QcpepTried = FALSE;
+    E->QcpepFound = FALSE;
+    E->QcpepReason = QREASON_NONE;
+    E->QcpepBase = 0;
+    E->QcpepSize = 0;
+    E->QcpepTimeStamp = 0;
+    E->QcpepRetryAt.QuadPart = 0;
+    E->QcpepLastLog.QuadPart = 0;
+    E->QWriteSeq = 0;
+    E->QFlushedSeq = 0;
+    E->Build = 0;
+    E->Ubr = 0xFFFFFFFFUL;
+    E->WakeFlushPending = FALSE;
+    E->WakeFlushAt.QuadPart = 0;
+    E->UbrUnavailableLogged = FALSE;
+    E->DisplayCbFailed = FALSE;
+    E->ParamGuard = 0;
+    E->EpochHandle = NULL;
+    E->DisplayHandle = NULL;
+    E->Thread = NULL;
+
+    St = AllocResources(E);
     if (!NT_SUCCESS(St)) {
-        LogString(E, "# elishnt PsCreateSystemThread failed (Guard already 0)");
+        ReleaseResources(E);          /* single cleanup on a partial alloc */
+        return St;
+    }
+
+    St = OpenParams(E, &Guard, &Interval, &Lines, &SleepFlush);
+    if (!NT_SUCCESS(St)) {
+        SB B;
+        if (E->LogBuf) {
+            SbInit(&B, E->LogBuf, E->LogBufSize);
+            SbStr(&B, "# elishnt cannot open Parameters (0x");
+            SbHex(&B, (ULONG)St, 8);
+            SbStr(&B, "), no reads\n");
+            LogWrite(E, B.Buf, B.Len, TRUE);
+        }
         ReleaseResources(E);
         return St;
     }
+    E->IntervalMs = Interval;
+    E->LogLines = Lines;
+    /* Literal parameter contract: exactly 1 restores the old on-disk sleep
+       log; the default 0 (and any other value) keeps sleep I/O suppressed. */
+    E->SleepFlush = (SleepFlush == 1) ? TRUE : FALSE;
+    E->ParamGuard = Guard;
+
+    /* Build only; the UBR read and the version gate are done by the thread. */
+    RtlZeroMemory(&Vi, sizeof(Vi));
+    Vi.dwOSVersionInfoSize = sizeof(Vi);
+    St = RtlGetVersion(&Vi);
+    if (NT_SUCCESS(St)) Build = Vi.dwBuildNumber;
+    E->Build = Build;
+
+    /* Dispatcher objects are initialized here, exactly once, before the
+       thread is created; PerformInitialization never touches them. */
+    KeInitializeEvent(&E->StopEvent, NotificationEvent, FALSE);
+    KeInitializeEvent(&E->WakeEvent, NotificationEvent, FALSE);
 
     St = PoRegisterPowerSettingCallback(E->Self, &gDisplayStateGuid,
                                         DisplayCallback, E,
                                         &E->DisplayHandle);
     if (!NT_SUCCESS(St)) {
         E->DisplayHandle = NULL;
-        LogString(E, "# elishnt display callback registration failed");
+        E->DisplayCbFailed = TRUE;
     }
-    if (E->HaveEpochGuid) {
-        St = PoRegisterPowerSettingCallback(E->Self, &E->EpochGuid,
-                                            EpochCallback, E,
-                                            &E->EpochHandle);
-        if (!NT_SUCCESS(St)) {
-            E->EpochHandle = NULL;
-            LogString(E, "# elishnt epoch callback registration failed");
+
+    St = StartThread(E);
+    if (!NT_SUCCESS(St)) {
+        if (E->DisplayHandle) {
+            PoUnregisterPowerSettingCallback(E->DisplayHandle);
+            E->DisplayHandle = NULL;
         }
+        ReleaseResources(E);
+        return St;
     }
 
     E->Started = TRUE;
@@ -3069,10 +3195,6 @@ static VOID Stop(PEXT E)
         PoUnregisterPowerSettingCallback(E->DisplayHandle);
         E->DisplayHandle = NULL;
     }
-    if (E->EpochHandle) {
-        PoUnregisterPowerSettingCallback(E->EpochHandle);
-        E->EpochHandle = NULL;
-    }
 
     if (E->Thread) {
         KeSetEvent(&E->StopEvent, IO_NO_INCREMENT, FALSE);
```

---

## 4. Верификация

### 4.1. Механическая приёмка: точный вывод `driver-checks.ps1`

Источник: `evidence\QA-FINAL.txt` (независимый финальный прогон builder-qa;
проверено мной повторно — файл и строка итога совпадают). Команда:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File driver-checks.ps1 -Src src\elishnt.c -Rules ACCEPTANCE.txt
```

Точный вывод (18 строк, последняя — итог), exit code 0:

```
PASS noblock Start
PASS nocall Start 'ReadUbr'
PASS forbid 'WRITE_REGISTER\w+'
PASS forbid 'PAGE_READWRITE'
PASS forbid 'QCPEP_CTX_SLEEP_'
PASS must 'ver=r8'
PASS must 'ubr-unavailable'
PASS must 'RtlGetVersion'
PASS mustcall Start 'StartThread'
PASS mustcall Start 'PoRegisterPowerSettingCallback'
PASS nocall PerformInitialization 'KeInitializeEvent'
PASS nocall PerformInitialization 'KeDelayExecutionThread'
PASS nocall PerformInitialization 'PoRegisterPowerSettingCallback'
PASS nocall PerformInitialization 'ReadUbr'
PASS must 'E->Build\s*=\s*[^=\s]'
PASS must 'SbU64\(&B,\s*E->Ubr\)'
PASS must 'UnifiedFlush'
ИТОГ: PASS=17 FAIL=0
```

**Важно:** в `ACCEPTANCE.txt` **17 правил, а не 18**: строка 1 — заголовочный
комментарий `# приёмка elishnt r8 v3`, правила начинаются со строки 2. Это
подтверждается арифметикой базовой линии: `PASS=8 FAIL=9` (8+9=17). Поэтому
корректный финальный критерий — `ИТОГ: PASS=17 FAIL=0`, а не «PASS=18».
Базовая линия pristine r7 (для сравнения): `ИТОГ: PASS=8 FAIL=9`
(`evidence\qa-integrity.txt:37`), 9 FAIL — ровно те правила, которые закрывают
STEP1..STEP4.

### 4.2. Сборка

Источник: `evidence\BUILD-FINAL.txt`, `build.log`, `out\build.log`
(файлы побайтово одинаковы). Команда:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File build-elishnt.ps1
```

- BUILD EXIT CODE: **0**; `clang exit: 0`; `lld-link exit: 0`.
- clang-cl + lld-link; WDK 10.0.28000.2526
  (`C:\elish-pc\work\dev\elishpcie-gpio20\winsdk\...`), SDK
  10.0.28000.2957; `--driver-mode=cl --target=aarch64-pc-windows-msvc /kernel
  /GS- /O2 /Zl /W3`; линковка `/DRIVER /SUBSYSTEM:NATIVE,10.0
  /ENTRY:DriverEntry /MACHINE:ARM64 /NODEFAULTLIB /RELEASE /OPT:REF`,
  `ntoskrnl.lib` + `hal.lib`.
- 15 предупреждений, **все** из заголовков WDK (`arm64_neon.h`, `wdm.h`,
  `ntddk.h`); предупреждений, указывающих на `elishnt.c`, — 0.
- Выход: `out\elishnt.unsigned.sys`, 112640 байт.

### 4.3. PE-факты собранного SYS

Источник: `out\pe.txt`, `evidence\BUILD-FINAL.txt`, `build.log`.

| Параметр | Значение |
|---|---|
| Формат | `COFF-ARM64`, `Arch: aarch64`, `AddressSize: 64bit` |
| Machine | `IMAGE_FILE_MACHINE_ARM64 (0xAA64)` |
| Optional Header Magic | `0x20B` (PE32+) |
| Subsystem | `IMAGE_SUBSYSTEM_NATIVE (0x1)`, MajorSubsystemVersion 10 |
| AddressOfEntryPoint | `0x1000` (`/ENTRY:DriverEntry`) |
| ImageBase | `0x140000000`, SizeOfImage 126976, 5 секций |
| TimeDateStamp | `2026-11-07 10:30:02 (0x6AEEFDAA)` |
| Импорты | **только `ntoskrnl.exe` + `HAL.dll`** (HAL: `KeGetCurrentIrql`, `KeQueryPerformanceCounter`, `KfLowerIrql`, `KfRaiseIrql`) |
| Размер файла | 112640 байт |

Новых API/импортов не появилось: `PoRegisterPowerSettingCallback`/
`PoUnregisterPowerSettingCallback`, `KeWaitForMultipleObjects`,
`ZwOpenKey`/`ZwQueryValueKey` и остальные символы — из уже разрешённого
набора r7 (`evidence\imports.txt`).

### 4.4. Неизменность защищённых входов

Сверка с базой `evidence\qa-integrity.txt` (T1, до правок) и с r7:

| Файл | sha1 | Статус |
|---|---|---|
| `ACCEPTANCE.txt` (530 Б) | `3AD3901A6D57BFFB983C431B463989FE44A14A5E` | == базовой линии |
| `driver-checks.ps1` (5316 Б) | `1C8640DB4DE898293D124E3ADF0A476A22AE9FC7` | == базовой линии |
| `build-elishnt.ps1` (6035 Б) | `84761956B2BDCD207E4B16C36A28BA8CE6CBC3FC` | == r7 и базовой линии |
| `elishnt.inf` (1187 Б) | `43B1E534093ED45920D74FC9F8AEFB68044FCCA8` | == r7 (`DriverVer 11/07/2026,7.0.0.0`) |
| `elishnt_system.cmd` | побайтово == r7 | не менялся |
| `INSTALL.md` | побайтово == r7 | не менялся |

---

## 5. Хэши, размеры и целостность артефактов

| Артефакт | Размер | SHA1 |
|---|---|---|
| `src\elishnt.c` | 121927 байт (3364 строки) | `d060dfa6871bf64ad1036ba0eede543ac7db6c11` |
| `out\elishnt.unsigned.sys` (unsigned) | 112640 байт | `9c83675e755ebc52283765a8c43e5c161b9d3269` |
| `build-elishnt.ps1` | 6035 байт | `84761956b2bdcd207e4b16c36a28ba8ce6cbc3fc` |

Точные строки `sha1.txt` (и `sha1`, `out\sha1`, `out\sha1.txt` — все четыре
файла побайтово одинаковы, по 300 байт, проверено):

```
9c83675e755ebc52283765a8c43e5c161b9d3269  C:\elish-pc\work\dev\team-elishnt-r8e\out\elishnt.unsigned.sys
d060dfa6871bf64ad1036ba0eede543ac7db6c11  C:\elish-pc\work\dev\team-elishnt-r8e\src\elishnt.c
84761956b2bdcd207e4b16c36a28ba8ce6cbc3fc  C:\elish-pc\work\dev\team-elishnt-r8e\build-elishnt.ps1
```

- `build.log` SHA1-строки: `SHA1 SYS: 9C83675E…`, `SHA1 source: D060DFA6…`,
  `SHA1 build: 84761956…` — совпадают с таблицей (регистр hex не важен).
- `build.log` == `out\build.log` (побайтово).
- **`BUILD-RESULT.txt` создаётся внешним конвейером приёмки и на момент
  написания отчёта в рабочем каталоге отсутствовал** (поиск по дереву не
  нашёл файла); сравнение с ним не выполнялось.
- SYS-хэш r8e (`9c83675e…`) отличается от r7-хэша `8cde93ac…` и по размеру
  (112640 против 108544 байт — добавлен код STEP2/STEP3), и по PE
  `TimeDateStamp`. При этом в базовой пересборке pristine r7 (T1) SYS
  отличался от r7-out только `TimeDateStamp`, при том же размере и
  байт-идентичном исходнике (`cfc76694…`).

---

## 6. Установка и откат

Драйвер — **неподписанный ARM64 WDM** для Xiaomi Pad 5 Pro (elish), Windows
11 ARM64 26100.4343/4349. Подпись, каталог, установку и запуск выполняет
**человек-координатор**; разработчик подпись не делал (osslsigncode не
запускался), на этом хосте SYS не устанавливался и не загружался.
Инструкция — `INSTALL.md` (файл не менялся относительно r7).

- Вариант установки из `INSTALL.md:51-101`: скопировать
  `out\elishnt.unsigned.sys` в `%SystemRoot%\System32\drivers\elishnt.sys`,
  создать службу (`Type=1`, `Start=3`, `ErrorControl=1`, `ImagePath`),
  создать `Parameters` (`Guard=0`, `IntervalMs=500`), создать узел
  `ROOT\ELISHNT\0000` от SYSTEM через `elishnt_system.cmd`/schtasks, перезагрузка.
  Альтернатива после подписи каталога: `pnputil /add-driver elishnt.inf /install`
  (`INSTALL.md:99-101`).
- Первый запуск — **без kd**: проверка 26100.4343/4349; если UBR/сборка не те,
  пишется `version mismatch` и чтений нет; `Guard` при старте: 0 — разрешён
  один цикл (драйвер сам ставит 1 до первого чтения и возвращает 0 после
  успешного первого цикла), иначе `guard=1 blocked` и Code 10
  (`INSTALL.md:105-153`). Sanity-проверка `PpmPlatformStates`/`StateCount`
  1..8 и `sanity fail` сохранены.
- Остановка/откат (`INSTALL.md:264-299`): `pnputil /restart-device` /
  `/disable-device` для перезапуска; полное удаление — `pnputil /remove-device
  /instanceid ROOT\ELISHNT\0000`, `sc stop/delete elishnt`, удаление ветки
  реестра службы, удаление Enum-узла через `elishnt_system.cmd uninstall` от
  SYSTEM, удаление `elishnt.sys` и журнала, перезагрузка. Откат на подписанный
  r7: `C:\elish-pc\work\dev\signed\elishnt-r7.sys` (по указанию координатора).
  **Не оставлять `Guard=1` без разбора**: сначала сохранить
  `%SystemRoot%\elishnt.log` и дамп.
- `Guard`/`IntervalMs`/`LogLines`/`SleepFlush` — те же имена и семантика, что
  в r7 (`OpenParams`, `src\elishnt.c:705-742`): `IntervalMs` 500 по умолчанию
  (100..60000), `LogLines` 64 по умолчанию (1..256), `SleepFlush` ровно 1
  включает старое дисковое поведение во сне, иначе 0. Новых параметров нет.

---

## 7. Формат журнала

Файл: `\SystemRoot\elishnt.log` (`C:\Windows\elishnt.log`), текст,
дописывается; `T` — UTC ISO-8601 с миллисекундами.

- Строки данных `T=` и `Q=` **не менялись**: `FormatRecord`
  (`src\elishnt.c:2028-2122`) и `QcpepBuildLine` в diff не входят. Порядок
  полей `T=`: `T idx mask pdc engaged enabled aoac cnt ref0 ref1 ref2 vb svb
  pidle intr exp hint menu ent cpu [acctN] qpc src [display|epoch] [refs_valid=0]`;
  значения `src=` — `start`, `sample`, `display`, `display2`, `sleeptick`,
  `epoch`. `Q=`-формат — как в r7.
- Строки-комментарии `#`: изменён **только порядок** первой строки заголовка:
  `# elishnt start build=<Build> ver=r8 ubr=<Ubr> ubr_hex=0x... ntsize=0x...
  timestamp=0x... interval=... loglines=... sleepflush=... qcpep=ok|missing`
  (`src\elishnt.c:2839-2857`). Вторая строка `# ntbase=0x... epoch_guid=yes|no`
  (`:2858-2862`), третья `# qcpep base=...` (`:2863-2873`), четвёртая
  `# rva ...` (`:2874-2891`) — без изменений. Поле `epoch_guid=` сохранено.
- **Отклонение по содержимому:** без epoch-колбэка строки `src=epoch` на
  устройстве появляться не должны (см. §2); ветка формата `src=epoch`
  (`:2116`) сохранена. Строки `version mismatch` (r7-текст дословно) и
  `# elishnt ubr-unavailable: ... no reads` пишутся один раз после
  120×5 с окна (см. §1.2).
- При включении экрана: sample сразу, затем `src=display2` через 2 с; все
  дисковые записи этого пробуждения отложены до +3 с, затем один
  `UnifiedFlush` (сначала отложенный текст и записи кольца, затем `Q=`
  строки). Пока экран выключен, файлового I/O нет (кроме `SleepFlush=1` и
  `Stop`); при переполнении кольца — `# ring overflow: dropped N oldest records`.
  (Всё это — ожидаемое поведение по коду; на устройстве не проверялось.)
- Примечание: `INSTALL.md` — r7-эпохи и в примере строки `# elishnt start`
  (`INSTALL.md:207`) поля `ver=` нет; текущий r8e-заголовок содержит
  `build` затем `ver=r8` (см. выше). Файл `INSTALL.md` по условию не менялся.

---

## 8. Ключевые факты с привязкой к строкам (r8e)

| Что | `src\elishnt.c` (r8e) |
|---|---|
| `WAKE_FLUSH_DELAY_100NS` = 3 с | `:285-287` |
| Новые поля `EXT` | `:418-498`: `ParamGuard` `:427`, `WakeFlushPending` `:476`, `WakeFlushAt` `:477`, `UbrUnavailableLogged` `:478`, `DisplayCbFailed` `:479` |
| Переименование qcpep sleep-set | `:168-169` (+ использования `:1316`, `:1320`); `QCPEP_CTX_SLEEP_` — 0 вхождений |
| UBR-фаза в `ThreadProc` | `:2362-2441`; ожидание `:2373-2377`; `ReadUbr` `:2380`; 120 попыток `:2391`; `ubr-unavailable` `:2411-2417`; `version mismatch` (r7-текст) `:2399-2409`; ожидание Stop `:2423-2425`, `:2435-2437`; `PerformInitialization` `:2430` |
| `ThreadExit` и финальный сброс | `:2645-2650` |
| `PerformInitialization` (перенос из `Start`) | `:2944-3062`; Guard `:2957-2965`; взвод `:2969-2974`; база nt `:2978-2995`; `CheckRvas` `:3004-3016`; `ReadEpochGuid` `:3019`; первый цикл `:3022-3031`; `QcpepInit` `:3038`; снятие Guard `:3041-3048`; заголовок/сброс `:3051-3059` |
| `Start()` неблокирующий | `:3064-3185`: сброс `:3080-3125`; `AllocResources` `:3127`; `OpenParams` `:3133`; `ParamGuard` `:3151`; `RtlGetVersion` `:3154-3158`; `KeInitializeEvent` ×2 `:3160-3163`; display-колбэк `:3165-3171`; `StartThread` `:3173`; `Started` `:3183` |
| `Stop()` | `:3187-3214`; снятие display-колбэка `:3194-3197`; join `:3199-3204`; финальный сброс `:3206-3210`; `ReleaseResources` `:3213` |
| `LogStartHeader` (r8-порядок) | `:2833-2893`; `build=` затем `ver=r8` `:2839-2842`; `epoch_guid=` `:2858-2862` |
| `ReadEpochGuid` (только для заголовка) | `:2906-2926`; RVA `0x147C0` `:137` |
| `EpochCallback` отсутствует | 0 вхождений; комментарий об отклонении `:2249-2252` |
| Гейты отложенного сброса | `QFlush` `:1469`; `FlushLogEx` `:2148`; `LogWrite` (в `DeferBuf`) `:1975` |
| `UnifiedFlush` | `:2215-2225`; вызов после дедлайна `:2628-2633`; укорачивание ожидания `:2482-2489`; гейты epoch/display2/periodic `:2551`, `:2604`, `:2635` |
| Display-on дефер / display-off сброс | `:2525-2545` |
| `FormatRecord` (не менялся) | `:2028-2122`; `src=epoch` `:2116` |
| `OpenParams` (не менялся) | `:705-742` |
| Проверка отсутствия `KeDelayExecutionThread` в коде | идентификатор только в комментариях `:2364`, `:2941` |

Внешние факты: `evidence\QA-FINAL.txt` (приёмка), `evidence\BUILD-FINAL.txt`
(сборка/PE/хэши), `evidence\QA-DIFF-FINAL.txt` (diff, проверенный builder-qa),
`evidence\qa-integrity.txt` (базовая линия и её `PASS=8 FAIL=9`),
`evidence\imports.txt` (импорты r7), `evidence\rva-check.txt` (RVA и
`GUID_LOW_POWER_EPOCH` = `0x147C0`), `build.log`/`out\build.log`,
`sha1*`/`out\sha1*`.

---

## 9. ГИПОТЕЗЫ и что НЕ проверено (честный список)

**Не выполнялось (запрещено или невозможно здесь):**

- Нет runtime-тестов: SYS **не устанавливался, не загружался и не запускался**
  ни на этом хосте, ни на планшете; никаких `sc start`, `pnputil`, перезагрузок
  устройства и циклов `pnputil /restart-device` не было.
- Нет проверки Driver Verifier, нет проверки на живом журнале
  `C:\Windows\elishnt.log`, нет захвата сна/пробуждения.
- Нет подписи (osslsigncode и каталог не запускались).
- Нет ssh/scp/adb/fastboot/kd, нет web, нет установок пакетов; за пределы
  рабочего каталога ничего не писалось.

**ГИПОТЕЗЫ (следствия кода, на устройстве не измерены):**

1. На живом устройстве r8e при совпавших build/UBR прочитает те же глобалы,
   что r7, и запишет журнал с заголовком `build=… ver=r8 ubr=…`.
2. В окне +0..+3 с после display-on на диск не будет ни одной записи журнала;
   затем `UnifiedFlush` одним проходом допишет отложенный текст, записи кольца
   и `Q=`-строки (за счёт ранних выходов `QFlush`/`FlushLogEx`/`LogWrite`).
3. Если UBR не читается 120×5 с, появится ровно одна строка
   `# elishnt ubr-unavailable: ... no reads`, после чего чтений не будет;
   при несовпадении — дословная r7-строка `version mismatch`. Поток при этом
   ждёт `Stop`, ресурсы освобождает только `Stop`.
4. Epoch-записей `src=epoch` в r8e не будет; `epoch_guid=` останется в
   заголовке (значение GUID — из `.rdata` ntoskrnl, локально не проверялось).
5. UBR 4349 (`0x10FD`) взят из прежней независимой проверки на планшете
   (`INSTALL.md:24`), а не из измерения в этом каталоге; локально реальный UBR
   не читался.
6. Отсутствие предупреждений из `elishnt.c` при сборке — факт данной сборки;
   воспроизводимость на другой версии WDK/LLVM не гарантируется.
7. `BUILD-RESULT.txt` создаётся внешним конвейером; его содержимое здесь не
   сверялось (файла не было).

**Чего отчёт НЕ утверждает:** что драйвер «работает», «протестирован»,
«проверен на устройстве», «подписан» или «установлен». Всё, что относится к
поведению на планшете, — ГИПОТЕЗЫ до установки координатором.

---

## 10. Соответствие ограничениям задачи

- Не выполнялось: ssh/scp/adb/fastboot/kd, подпись (osslsigncode), установка
  пакетов, web-запросы, запись вне рабочего каталога, запуск/загрузка любого
  `.sys`, установка драйвера, `reg`/`sc`/`powercfg`/`bcdedit`-изменения.
- `src\elishnt.c` правил только developer; `ACCEPTANCE.txt`,
  `driver-checks.ps1`, `build-elishnt.ps1`, `elishnt.inf` не менялись
  (см. §4.4). Собранный SYS ни разу не запускался и не загружался.
- Отчёт написан инструментами write/edit; файлы с русским текстом не
  обрабатывались shell-редиректами.

---

## 11. Файлы и доказательства

```
src\elishnt.c                 r8e-исходник (121927 Б, sha1 d060dfa6…)
out\elishnt.unsigned.sys      собранный неподписанный ARM64 SYS (112640 Б, sha1 9c83675e…)
out\elishnt.map, .obj, pe.txt артефакты сборки
build-elishnt.ps1             сборка (не менялась, sha1 84761956…)
elishnt.inf                   DriverVer 11/07/2026,7.0.0.0 (не менялся)
elishnt_system.cmd            установщик (не менялся)
INSTALL.md                    установка/журнал/откат (не менялся)
sha1, sha1.txt, out\sha1,
  out\sha1.txt                одинаковые SHA1-списки (300 Б)
build.log, out\build.log      журнал сборки (побайтово одинаковы)
evidence\QA-FINAL.txt         точный вывод driver-checks (PASS=17 FAIL=0)
evidence\BUILD-FINAL.txt      финальные доказательства сборки/PE/хэшей
evidence\QA-DIFF-FINAL.txt    проверенный builder-qa diff r7→r8e
evidence\r8e-src.diff         полный diff r7→r8e из этого отчёта (694 строки)
evidence\QA-STEP1.txt,
  evidence\QA-STEP2.txt       промежуточные гейты
evidence\qa-integrity.txt     базовая линия T1 (PASS=8 FAIL=9) и хэши входов
evidence\RESEARCH-R8E.md      исследование r7→r8e (факты/риски)
evidence\imports.txt          импорты r7
evidence\rva-check.txt        RVA, включая GUID_LOW_POWER_EPOCH 0x147C0
evidence\*                    прочие r7-доказательства (PE/PDB/дизасм)
```

---

## 12. Вывод

r8e — это r7 с четырьмя точечными изменениями: (STEP1) новый порядок полей
стартового заголовка с `ver=r8` после `build=`; (STEP2) неблокирующий
`Start()` с переносом UBR/version-гейта и всей инициализации в рабочий поток
(прерываемые ожидания 120×5 с, без `KeDelayExecutionThread`, без освобождения
ресурсов потоком); (STEP3) отложенный до +3 с после display-on единый
`UnifiedFlush` вместо немедленных записей; (STEP4) переименование
`QCPEP_CTX_SLEEP_*` → `QCPEP_SOBJ_SLEEP_*`. Механическая приёмка 17/17 PASS,
сборка зелёная, PE-гигиена и импорты сохранены, защищённые входы не изменены.
Единственное осознанное отклонение — не регистрируется epoch power callback
(из-за гейта GUID), формат журнала при этом сохранён. Драйвер **не подписан,
не установлен и не запускался**; все runtime-утверждения — ГИПОТЕЗЫ, установка
и проверка на Xiaomi Pad 5 Pro — следующий шаг координатора.
