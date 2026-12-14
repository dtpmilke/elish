# RESEARCH-R8E — факты и ограничения для elishnt r8e (r7 + STEP1..STEP4)

Дата: 2026-11-07, срез 14:25. Автор: researcher.
Рабочая папка (единственная записываемая): `C:\elish-pc\work\dev\team-elishnt-r8e`.
Метод: только чтение файлов/кода + запуск штатных read-only проверок (`driver-checks.ps1`, `Get-FileHash`, `Compare-Object`, тест clang-cl). Файл `src\elishnt.c` я не правил; `ACCEPTANCE.txt` и `driver-checks.ps1` не правил.

Сокращения путей:
- **R7** = `C:\elish-pc\work\dev\elishnt-r7\src\elishnt.c` (эталон r7: 115669 байт, 3242 строки, sha1 `cfc766942466385241a41d2c3ef259ecbdfd4b44`).
- **WS** = `C:\elish-pc\work\dev\team-elishnt-r8e\src\elishnt.c` (текущий черновик команды, меняется developer'ом; срез указан отдельно).
- **ACC** = `C:\elish-pc\work\dev\team-elishnt-r8e\ACCEPTANCE.txt`.
- **CHK** = `C:\elish-pc\work\dev\team-elishnt-r8e\driver-checks.ps1`.
- **REV8D** = `C:\elish-pc\work\deepseek\task-dev-team-elishnt-r8d-r1.txt` (вердикт независимой проверки r8d, «НЕ ГОДЕН», D1–D7).
- KB: `C:\elish-pc\work\kb\driver-guide\`.

Прочитано по заданию: KB `02-pnp.md`, `03-threads.md`, `04-wait-sync.md`, `05-registry-file-io.md`, `11-checklist.md` (полностью), дополнительно `00-MUST.md`, `06-power.md`, `10-diagnostics.md`. R7 прочитан в диапазонах, перечисленных ниже; WS — целиком по ключевым местам.

---

## 0. Краткие выводы (что делать / чего не делать)

1. **FACT.** r7-блок `R7:2920-3029` (Guard…LastFlush) действительно переносится в `PerformInitialization`; но часть `R7:2888-2918` (RtlGetVersion + ReadUbr + version-gate) переносится **не в PI, а в ThreadProc**: правило ACC `nocall:PerformInitialization:ReadUbr` (ACC:15) механически запрещает подстроку `ReadUbr` в теле PI. `R7:2811-2898` минус ReadUbr/gate остаётся в Start.
2. **FACT.** Все записи в файл в r7 идут через единственную функцию `LogWrite` (`R7:1948-2012`; ZwCreateFile `:1971`, ZwWriteFile `:1991`, ZwFlushBuffersFile `:2003`). Значит «отложить все записи до UnifiedFlush» реализуется одним гейтом в `LogWrite` + двумя ранними выходами (`FlushLogEx`, `QFlush`), а не правкой каждого вызывающего места.
3. **FACT.** Регистрация epoch-колбэка в r8e невозможна без нарушения требований: GUID лежит в `.rdata` ntoskrnl (RVA 0x147C0) и читается только после version-gate (`R7:2779-2799`, вызов `R7:2988`), а ACC:11 требует `PoRegisterPowerSettingCallback` в Start и ACC:14 запрещает его в PI. Рекомендация: в Start регистрируется только `GUID_CONSOLE_DISPLAY_STATE`; `ReadEpochGuid` остаётся в PI **только** для поля журнала `epoch_guid=`; блок регистрации epoch и функция `EpochCallback` удаляются. Формат журнала сохраняется.
4. **FACT (важная поправка к постановке).** В ACC **17 правил, а не 18**: 18 строк = 1 строка-комментарий + 17 правил. Это подтверждается и арифметикой baseline `PASS=8 FAIL=9` (8+9=17). Финальная строка приёмки будет `ИТОГ: PASS=17 FAIL=0` (exit 0), а НЕ `PASS=18 FAIL=0` как написано в задачах T4/T5/T7. Ждать «PASS=18» нельзя — это ложный критерий.
5. **FACT (срез 14:25, WS sha1 `b0ed78ce…`, 3314 строк).** STEP1 и STEP2 в черновике уже механически проходят: `driver-checks` даёт `PASS=16 FAIL=1`, единственный FAIL — `must 'UnifiedFlush'` (STEP3 ещё не начат). STEP4 в черновике выполнен.
6. **ГИПОТЕЗА (риск ревью).** «Единый» сброс через `UnifiedFlush` физически останется 2–3 последовательными `LogWrite` (deferred-текст, записи кольца, Q-строки): один `ZwCreateFile`/`ZwWriteFile` на пачку. Спецификация требует именно «FlushLog+QFlush одним сбросом», поэтому это допустимо, но ревьюер может повторить претензию D6; см. §3.5.

---

## 1. FACT: карта r7 (путь:строка) — что и куда переносится

### 1.1 Функции и диапазоны R7

| Что | Строки R7 | Роль / что важно для r8e |
|---|---|---|
| `SbInit/SbCh/SbStr/SbU64/SbHex/SbTime` | `R7:499-599` | string builder; `SbU64(&B, E->Ubr)` — десятичный UBR |
| `SleepIoSuppressed` | `R7:634-639` | единственный «сонный» гейт: `SleepFlush=1`/`Stopping` обходят, иначе только при `DisplayKnown && DisplayValue==0` |
| `DeferAppend` | `R7:644-663` | отложенный текст в `E->DeferBuf[2048]`, с обрезкой |
| `LogString` | `R7:665-674` | `LogWrite(...,TRUE)` |
| `ReadUbr` | `R7:732-760` | ZwOpenKey HKLM\...\CurrentVersion + ZwQueryValueKey UBR |
| `QcpepInit` | `R7:1097-1142` | discovery/validation qcpep (read-only) |
| `QcpepBuildLine` | `R7:1163-1427` | формирует Q= строку |
| `QAppend` | `R7:1429-1447` | без QRing — прямой `LogWrite` (`:1437`) |
| `QFlush` | `R7:1451-1493` | сонный гейт `:1457`; `LogWrite` `:1489` |
| `QcpepTick` | `R7:1498-1519` | cadence 5 c; `QAppend`+`QFlush(FALSE)` `:1517-1518` |
| `ReadValues/ReadPState/ReadMenu/...` | `R7:1568-1854` | чтения nt; только после gate |
| `AppendRecord` | `R7:1893-1922` | только память (кольцо) |
| `LogWrite` | `R7:1948-2012` | **единственная точка файлового I/O**; сонный гейт `:1961-1964` |
| `FormatRecord` | `R7:2014-2110` | формат `T=`/`Q=` записей |
| `FlushDeferred` | `R7:2113-2121` | пишет DeferBuf; вызывается только из FlushLogEx |
| `FlushLogEx` | `R7:2128-2193` | сонный гейт `:2136`, `FlushDeferred` `:2137`, `LogWrite` `:2189` |
| `FlushLog` | `R7:2195-2198` | обёртка `FlushLogEx(...,FALSE)` |
| `DisplayCallback` | `R7:2204-2220` | только поля + `KeSetEvent(WakeEvent)` |
| `EpochCallback` | `R7:2222-2237` | в r8e **не регистрируется** (см. §4) |
| `LogReadError` | `R7:2243-2266` | `LogWrite(TRUE)` `:2265` |
| `LogSleepReadFail` | `R7:2270-2285` | `LogWrite(TRUE)` `:2284` |
| `LogOptFails` | `R7:2291-2314` | `LogWrite(TRUE)` `:2310` |
| `ReadOrLog` | `R7:2319-2333` | при ошибке `LogReadError` + `FlushLog(TRUE)` `:2329-2330` |
| **`ThreadProc`** | **`R7:2335-2524`** | главный цикл; выход по `STATUS_WAIT_0` `:2383`; финальный сброс `:2521-2522`; `PsTerminateSystemThread` `:2523` |
| **`StartThread`** | **`R7:2526-2550`** | PsCreateSystemThread/ObReferenceObjectByHandle/ZwClose; fail-path с ожиданием `:2543` |
| **`AllocResources`** | **`R7:2556-2584`** | Ring/LogBuf/QRing; при частичном успехе освобождает вызывающий |
| **`ReleaseResources`** | **`R7:2586-2611`** | закрывает ParamsKey и освобождает все буферы |
| `ReadPlatformStatics` | `R7:2615-2657` | read-only; один раз |
| `LogStaticLine` | `R7:2659-2704` | `# static ...`, `LogWrite` `:2703` |
| **`LogStartHeader`** | **`R7:2706-2766`** | 4 строки заголовка журнала (см. §4.2); `LogWrite` `:2765` |
| `GuidLooksSane` | `R7:2768-2777` | sanity GUID |
| `ReadEpochGuid` | `R7:2779-2799` | nt `.rdata` RVA `RVA_GUID_LOW_POWER_EPOCH` (`R7:133` = 0x147C0) |
| `UbrAllowed` | `R7:2801-2809` | 4343/4349 (`R7:249`) |
| **`Start`** | **`R7:2811-3059`** | см. §1.2 |
| **`Stop`** | **`R7:3061-3092`** | unregister `:3068-3075`; join потока `:3077-3082`; финальный сброс `:3084-3088`; `ReleaseResources` `:3091` |
| EXT | `R7:411-486` | поля состояния; события `:436-438` |
| Константы | `R7:133,156-165,243-280` | `RVA_GUID…`=0x147C0; `QCPEP_CTX_RVA`=0x1C7780 `:156`; `QCPEP_SOBJ_RVA` `:162`; `QCPEP_CTX_SLEEP_COUNT/ARRAY` `:164-165`; `EXPECTED_BUILD` `:243`; `FLUSH_PERIOD_ON_100NS` `:269`; `DISPLAY_OFF_WAIT_100NS` `:276`; `DISPLAY_UNKNOWN_WAIT_100NS` `:279`; `POST_ON_SAMPLE_100NS` `:280` |

### 1.2 FACT: точные диапазоны Start (`R7:2811-3059`) и что с ними делать

| Строки R7 | Содержимое | r8e |
|---|---|---|
| `2811-2826` | сигнатура + локали | Start (сигнатура в одну строку — важно для CHK, §5) |
| `2827` | `if (E->Started) return STATUS_SUCCESS;` | остаётся |
| `2829-2864` | сброс состояния r7 | остаётся; **добавить** сброс новых полей (WakeFlushPending/At, UbrUnavailableLogged, DisplayCbFailed, ParamGuard, EpochHandle/DisplayHandle/Thread=NULL, Build=0, Ubr=0xFFFFFFFF) — анти-D7 |
| `2866-2867` | `AllocResources` | остаётся (+ `ReleaseResources` на ошибке — анти-D7) |
| `2869-2886` | `OpenParams` + диагностика `:2872-2878` + Interval/LogLines/SleepFlush | остаётся; `Guard` → в новое поле `E->ParamGuard` |
| `2888-2892` | `RtlGetVersion` (комментарий «version gate: no kernel-memory reads before this passes» `:2888`) | `RtlGetVersion` остаётся в Start (правило ACC:9 `must:RtlGetVersion`; анти-D5). Никаких UBR/nt-чтений. |
| `2893-2896` | блок `ReadUbr(&Ubr)` | **в ThreadProc (retry), НЕ в Start и НЕ в PI** (ACC:3, ACC:15) |
| `2897-2898` | `E->Build = Build; E->Ubr = Ubr;` | `E->Build = Build` в Start (ACC:16); `E->Ubr` заполняется retry-циклом в ThreadProc |
| `2899-2918` | version-gate; mismatch-строка `:2903-2913`; `return STATUS_REVISION_MISMATCH` `:2917` | логика в ThreadProc после успешного ReadUbr: mismatch-строку в журнал (**verbatim**), затем «no reads» и ожидание Stop. Start **никогда** не возвращает REVISION_MISMATCH (требование (а)) |
| `2920-2941` | Guard!=0 блок; arm Guard=1+ZwFlushKey | → **PI** (штатно) |
| `2943-2970` | ExportNtBase/QueryNtBase/ValidateImage/предупреждение о base mismatch | → **PI** |
| `2972-2986` | CheckRvas | → **PI** |
| `2988` | `(void)ReadEpochGuid(E);` | → **PI** (только для `epoch_guid=` в заголовке) |
| `2990-3004` | первый цикл `ReadValues`+`AppendRecord(SRC_START)`+`ReadPlatformStatics` | → **PI** |
| `3006-3008` | `QcpepInit(TRUE)` под Guard | → **PI** |
| `3010-3019` | disarm Guard=0 + `FirstCycleOk` | → **PI** |
| `3021-3029` | `LogStartHeader; LogStaticLine; LogOptFails; FlushLog(TRUE); QcpepTick(TRUE); LastFlush=Now` | → **PI** |
| `3031-3032` | `KeInitializeEvent(StopEvent/WakeEvent)` | **остаётся в Start, ровно один раз, до создания потока** (анти-D1, ACC:12, MUST 7) |
| `3033-3038` | `StartThread` + fail-path (`LogString` + `ReleaseResources` + return) | остаётся в Start (ACC:10); путь ошибки не менять (см. §7 п.9 — остаточный риск) |
| `3040-3046` | регистрация display-колбэка | остаётся в Start (ACC:11); при ошибке `DisplayCbFailed=TRUE`, а строку журнала пишет поток |
| `3047-3055` | регистрация epoch-колбэка (по `E->HaveEpochGuid`) | **удалить** (см. §4); `PoUnregisterPowerSettingCallback(E->EpochHandle)` в Stop `:3072-3075` — тоже |
| `3057-3058` | `E->Started = TRUE; return STATUS_SUCCESS;` | остаётся |

**FACT.** Ответ на вопрос «какие строки переносить»: в `PerformInitialization` переносится **`R7:2920-3029`** (плюс `ReadEpochGuid` вызов `:2988` уже внутри этого диапазона). В ThreadProc (до PI) переносятся UBR-retry + gate (`R7:2888-2918` по смыслу), в Start остаётся `R7:2827-2892` минус UBR-чтение.

---

## 2. FACT: ограничения STEP2 (non-blocking Start + retry)

1. **События — ровно один раз в Start, до потока** (`R7:3031-3033`). Повторный `KeInitializeEvent` в потоке сбрасывает сигнал Stop → вечный hang STOP/REMOVE (REV8D:64, D1). PI не должен содержать `KeInitializeEvent` — ACC:12.
2. **Retry-цикл прерываемый:** `KeWaitForMultipleObjects(1, {&StopEvent}, WaitAny, Executive, KernelMode, FALSE, &t, Wb)` с `t = -5 s`, без `KeDelayExecutionThread` (ACC:13); после каждого wait — проверка `E->Stopping`/`STATUS_WAIT_0` (MUST 7, 11-checklist:9, REV8D:68 D3). Максимум 120 попыток ≈ 600 c; затем **один раз** строка `# elishnt ubr-unavailable: ... no reads` (ACC:8) и режим «no reads» без падения/без освобождения ресурсов (REV8D:70 D4).
3. **PI не вызывает:** `KeInitializeEvent`, `PoRegisterPowerSettingCallback`, `ReadUbr`, `KeDelayExecutionThread` — ACC:12-15. Внимание: `nocall` матчит **подстроку**, поэтому helper вида `ReadUbrRetry` в теле PI тоже завалит правило.
4. **Ресурсы при неудаче инициализации не освобождает поток.** `ReleaseResources` — только `Stop` после join (`R7:3077-3082`, `:3091`). Иначе UAF/двойное освобождение (REV8D:70 D4, MUST 18).
5. **До успешной проверки UBR — ни одного чтения ntoskrnl/qcpep** (требование (а), `R7:2888`). Ветки «no reads»: Guard!=0, mismatch, ошибки PI — пишут строку и паркуются на StopEvent (не выходят из потока «в никуда»: поток живёт до Stop, Stop join'ит и освобождает).
6. **Все ожидания потока — с таймаутом/событием Stop** (MUST 7). Output: не использовать бесконечный wait без нужды (11-checklist:9); допустимо `KeWaitForSingleObject(&StopEvent,...,NULL)` на PASSIVE, но надёжнее цикл с 30-с таймаутом и проверкой `E->Stopping`.
7. **Порядок в Start:** state reset → AllocResources → OpenParams → RtlGetVersion/Build → **KeInitializeEvent ×2** → register display callback → StartThread → Started=TRUE. Регистрация колбэка до создания потока безопасна: `DisplayCallback` (`R7:2204-2220`) только пишет поля и `KeSetEvent`; `WakeEvent` уже инициализирован (KB `06-power.md:5` — первый вызов бывает **до** возврата из Register). Оба порядка «callback до/после StartThread» механически допустимы; в черновике — callback до StartThread (безопасно).
8. **`E->Started`** в r8e означает «наблюдение запущено» и TRUE даже в режиме «no reads» (Start успешен по требованию (а)); повторный Start без Stop вернёт SUCCESS (как r7) — это штатно для PnP: restart идёт через Stop.
9. **Guard-протокол сохраняется:** Guard читается в Start (`OpenParams`) и передаётся в `E->ParamGuard`; arm `Guard=1` — в PI строго перед первым чтением nt (`R7:2934-2941`), disarm — после первого полного цикла (`R7:3011-3019`). На error-путях PI Guard остаётся 1 (задумано: следующий boot заблокирован).
10. **Журнал: файловые записи только из рабочего потока или из Stop после join** (MUST 10, KB `05-registry-file-io.md:14`). У Start остаётся одна запись — диагностика фатальной ошибки `OpenParams` (`R7:2874-2877`), когда потока ещё нет; r7 делал то же, риск низкий (ГИПОТЕЗА: ревьюер может придраться, но это не новый дефект).

---

## 3. FACT: какие записи на диск возможны в первые 3 с после display-on и как отложить ВСЕ

### 3.1 Инвентаризация путей записи (r7; проверено grep по `LogWrite|FlushLog|FlushLogEx|QFlush|LogString`)

Единственная функция с файловым I/O — `LogWrite` (`R7:1948-2012`: ZwCreateFile `:1971`, ZwWriteFile `:1991`, опционально ZwFlushBuffersFile `:2003`). Все остальные только формируют текст/кольца и вызывают `LogWrite`:

- `FlushLogEx` → `LogWrite` `R7:2189` (батч записей кольца; до этого `FlushDeferred` → `LogWrite` `:2117` для отложенного текста);
- `QFlush` → `LogWrite` `R7:1489` (Q= строки);
- `LogString` → `LogWrite` `R7:673`;
- `LogReadError` `:2265`, `LogSleepReadFail` `:2284`, `LogOptFails` `:2310`, `LogStaticLine` `:2703`, `LogStartHeader` `:2765`, прочие контрольные строки Start/PI `:2877,:2914,:2927,:2981`;
- `QAppend` при отсутствии QRing → `LogWrite` `:1437`.

### 3.2 Что реально может записать на диск в окне [display-on, +3 c] в r7

| Путь (R7) | Когда срабатывает | В окне +3 c? | Как откладывается в r8e |
|---|---|---|---|
| `FlushLogEx(TRUE,TRUE)` `:2420` + `QFlush(TRUE)` `:2422` (ветка `DidDisplay`, экран включился) | сразу на display-on | **да, основной** | заменить на `WakeFlushAt=Now+3 s; WakeFlushPending=TRUE` |
| `FlushLog(TRUE)` `:2487` (пост-он сэмпл +2 c) | через 2 c после on | **да** | гейт `WakeFlushPending` в `FlushLogEx`/`LogWrite` отложит до +3 c |
| `QcpepTick` `:2507` → `QAppend` `:1517` + `QFlush(FALSE)` `:1518` → `LogWrite` `:1489` | первая итерация после on (cadence 5 c) | **да, если Q-кадэнс истёк** | гейт в `QFlush`; Q-строки остаются в `QRing` |
| `FlushLog(TRUE)` `:2330` в `ReadOrLog` (ошибка чтения) + `LogReadError` `:2265` | ошибка чтения в любой итерации | **да** | `LogWrite`-гейт → `DeferAppend` (DeferBuf) |
| `LogSleepReadFail` `:2284`, `LogOptFails` `:2310` | ошибки опциональных чтений | **да** | `LogWrite`-гейт → DeferBuf |
| `LogString` `:673` | напр. «display callback registration failed» из потока | **да** | `LogWrite`-гейт → DeferBuf |
| Периодический сброс `:2509-2516` (`FlushLog(FALSE)`) | если `Now-LastFlush >= 5 c` | обычно нет: на display-on `LastFlush=Now` `:2429` | добавить `&& !WakeFlushPending` (и гейт всё равно страхует) |
| Епох-ветка `FlushLog(TRUE)` `:2436` | epoch-колбэк | в r8e колбэка нет → недостижимо | оставить, гейт страхует |
| Sleep-tick `FlushLog(TRUE)` `:2469` | только при `DisplayOff` | нет | уже под `SleepIoSuppressed` |
| Финальный сброс `:2521-2522` | выход потока по Stop | нет (Stop) | `E->Stopping=TRUE` обходит гейт |

### 3.3 FACT: минимальная и достаточная схема гейта (проверено по всем вызовам)

1. `LogWrite` (`R7:1961-1964`): условие подавления расширить до
   `if (SleepIoSuppressed(E) || (E->WakeFlushPending && !E->Stopping)) { DeferAppend(E, Text, Len); return FALSE; }`.
   Это автоматически откладывает **все** пути из §3.2 (включая ошибки и `LogString`), т.к. другого файлового I/O нет.
2. `FlushLogEx`: **до** вызова `FlushDeferred` (`R7:2136-2137`) добавить `if (E->WakeFlushPending && !E->Stopping) return;`.
   Критично: иначе `FlushDeferred` → `LogWrite` → `DeferAppend` будет дописывать `DeferBuf` в себя же (дублирование/порча). В r7 этой проблемы нет только потому, что вызов `FlushDeferred` уже защищён проверкой `SleepIoSuppressed` (`:2136`). Такой же ранний выход — в `QFlush` (`R7:1456-1457`).
3. Замена `R7:2420-2422`: `E->WakeFlushAt.QuadPart = Now.QuadPart + WAKE_FLUSH_DELAY_100NS (3 c); E->WakeFlushPending = TRUE;` (оставить `PostOnAt/PostOnPending/SleepReadFailed/LastFlush=Now` как r7).
4. Ветка display-off (`R7:2423-2428`): `PostOnPending=FALSE` (r7) **плюс** `WakeFlushPending=FALSE; WakeFlushAt=0` (чтобы не крутиться 1 мс при погашенном экране).
5. Укоротить wait до дедлайна по образцу `R7:2370-2377` (вставить блок с `KeQuerySystemTime` и `Rem = WakeFlushAt - Clock`; нижний кламп `:2378` 10000 нс остаётся).
6. После `QcpepTick` и до периодического сброса (по месту — после вычисления `Now`):
   `if (E->WakeFlushPending && Now.QuadPart >= E->WakeFlushAt.QuadPart) { UnifiedFlush(E); E->LastFlush = Now; }`.
7. `static VOID UnifiedFlush(PEXT E)` (имя обязательно, ACC:17): `{ E->WakeFlushPending = FALSE; FlushLogEx(E, TRUE, TRUE); QFlush(E, TRUE); }` — сначала очистить флаг (иначе гейты заблокируют сам сброс), затем «FlushLog+QFlush одним сбросом».
8. Периодический сброс `R7:2509`: условие `if (!SleepIoSuppressed(E) && !E->WakeFlushPending)`.
9. Сброс новых полей в Start (`WakeFlushPending/WakeFlushAt`) — анти-D7.
10. `E->Stopping` обходит новый гейт: Stop (`E->Stopping=TRUE` `R7:3066`, join, финальный сброс `:3084-3088`) продолжает писать; финальный сброс потока `:2521-2522` тоже.

Проверка «все пути покрыты» — FACT: после п.1–2 ни один путь §3.2 не вызывает `Zw*` до `UnifiedFlush`; данные остаются в nonpaged `Ring`/`QRing`/`DeferBuf` (потеря невозможна, кроме штатного переполнения кольца, которое само репортится строкой `# ring overflow`).

### 3.4 ГИПОТЕЗА/риски STEP3

- **ГИПОТЕЗА (низкий).** `DeferBuf` = 2048 байт (`R7:262`): за 3 c окна диагностик немного; переполнение обрежет последнюю строку (штатное поведение r7).
- **ГИПОТЕЗА (средний, вкус ревьюера).** `UnifiedFlush` = до 3 последовательных `LogWrite` (deferred-текст, записи, Q=). r7-вердикт D6 (REV8D:77) называл «два последовательных вызова» недостатком; здесь останется 2–3, но уже **после** 3-c дедлайна и внутри одной функции. Формально требование (б) — «FlushLog+QFlush одним объединённым сбросом» — выполнено; если ревьюер потребует ровно один `ZwWriteFile`, нужен более крупный рефактор (собирать deferred+records+Q в один `SB` и один `LogWrite`) — механическими правилами не требуется.
- **ГИПОТЕЗА.** Если display-off придёт внутри 3-c окна, `UnifiedFlush` на дедлайне ничего не запишет (`SleepIoSuppressed`), флаг снимется, данные останутся в кольцах и уйдут на следующем display-on/Stop — потерь нет.
- **FACT (поведение):** время появления строк в файле сдвигается на ~3 c относительно r7; поля `T=` записей не меняются.

---

## 4. FACT/ГИПОТЕЗА: epoch-колбэк и формат заголовка журнала

### 4.1 Проверка рассуждения из постановки

- **FACT.** `RVA_GUID_LOW_POWER_EPOCH = 0x000147C0` (`R7:133`), «optional callback».
- **FACT.** `ReadEpochGuid` (`R7:2779-2799`) читает 16 байт из `E->NtBase + 0x147C0` через `RvaInImage`+`SafeReadBytes`, при необходимости разыменовывает один валидный указатель; результат в `E->EpochGuid`/`HaveEpochGuid`.
- **FACT.** Вызов `ReadEpochGuid` — `R7:2988`, строго после version-gate (`R7:2888-2918`) и после получения `E->NtBase` (`R7:2943-2970`). Значит GUID неизвестен в Start до gate.
- **FACT.** Регистрация epoch-колбэка — `R7:3047-3055`, по `&E->EpochGuid`, только если `HaveEpochGuid`.
- **FACT.** В исходнике r7 нет захардкоженного значения GUID — только RVA (`R7:133`); `evidence\RVA-EVIDENCE.md` §7.1/конец: «**ГИПОТЕЗА:** the public symbol is the GUID object itself; if it is a pointer, the driver follows one validated pointer». То есть константа для `PoRegisterPowerSettingCallback` из кода недоказуема.
- **FACT (ACC).** ACC:11 `mustcall:Start:PoRegisterPowerSettingCallback` — регистрация должна быть **в Start**; ACC:14 `nocall:PerformInitialization:PoRegisterPowerSettingCallback` — **не в PI**.
- **FACT (требование (а), постановка + `R7:2888`).** До успешного UBR «ни одного обращения к ntoskrnl/qcpep» → читать `.rdata` nt в Start нельзя, значит и зарегистрировать epoch-колбэк в Start нельзя.

**Вывод (FACT):** одновременно сохранить epoch-колбэк и выполнить ACC/требование (а) невозможно. Регистрация из рабочего потока после PI формально обошла бы ACC:14 (подстрока `PoRegisterPowerSettingCallback` не в PI), но это **воспроизводит UAF из REV8D:66 (D2)**: `Stop` снимает колбэки и ждёт join; колбэк, зарегистрированный после снятия, останется с `Context=E` и после `IoDeleteDevice` → обращение к освобождённой памяти; плюс постановка прямо запрещает регистрацию из потока. **Не делать.**

### 4.2 Рекомендация (совпадает с планом lead в task-3)

1. В Start регистрируется **только** `GUID_CONSOLE_DISPLAY_STATE` (`gDisplayStateGuid`, `R7:286-…`) — ACC:11.
2. `ReadEpochGuid` остаётся в PI после gate — **только** для поля заголовка `epoch_guid=yes|no`.
3. Удалить: `EpochCallback` (`R7:2222-2237`), блок регистрации `R7:3047-3055`, блок unregister epoch в Stop (`R7:3072-3075`). Поле `EpochHandle` можно оставить (обнуляется в Start) — предупреждений за неиспользуемое поле структуры нет; главное — не оставлять неиспользуемую **функцию** (см. §7).
4. `EpochValue/PendingEpoch` и epoch-ветку ThreadProc (`R7:2432-2438`) не трогать: она недостижима, формат записей не меняется; удаление — лишний diff.
5. Обновить устаревшие комментарии r7: `R7:41-57` («Epoch events are sampled as they arrive», «first sample on display-on drains»), `R7:68-72` (про регистрацию epoch-колбэка). Ревью r8d (D5, REV8D:74-75) уже наказывал за комментарии, обещающие удалённое поведение.
6. В REPORT.md — явный раздел DEVIATION: epoch-события в r8e не наблюдаются; GUID-поле заголовка сохранено; формат журнала не изменён.

**ГИПОТЕЗА (не проверено, не использовать):** если бы удалось доказать, что объект по RVA 0x147C0 — константа, известная из документации, можно было бы захардкодить GUID и зерегистрировать в Start. Доказательств в репозитории нет; r7 комментирует «no invented GUID» (`R7:70`). Не делать.

### 4.3 FACT: точный формат заголовка журнала (`LogStartHeader`, `R7:2706-2766`) — сохранить все поля

Строка 1 (`:2712-2730`): `# elishnt start ` + STEP1: `build=` + `E->Build` (десятичное) + ` ver=r8` + ` ubr=` + `E->Ubr` (**десятичное**, `SbU64`) + ` ubr_hex=0x`+hex8 + ` ntsize=0x`+hex8 + ` timestamp=0x`+hex8 + ` interval=`+dec + ` loglines=`+dec + ` sleepflush=`+dec(0/1) + ` qcpep=`+(`ok`|`missing`) + `\n`.
Строка 2 (`:2731-2735`): `# ntbase=0x`+hex16 + ` epoch_guid=`+(`yes`|`no`) + `\n`.
Строка 3 (`:2736-2746`): `# qcpep base=0x`+hex16 + ` size=0x`+hex8 + ` ts=0x`+hex8 + ` ctx_rva=0x`+hex8(`QCPEP_CTX_RVA`=0x1C7780) + ` reason=`+`QcpepReasonName` + `\n`.
Строка 4 (`:2747-2764`): `# rva idx=0x`+… ` mask=0x`… ` pdc=0x`… ` engaged=0x`… ` enabled=0x`… ` aoac=0x`… ` states=0x`… ` veto=0x`… ` hint=na` + `\n`.

STEP1 меняет **только** порядок в строке 1 (`build=` раньше `ver=r8`); STEP4 (переименование макросов `QCPEP_CTX_SLEEP_*`→`QCPEP_SOBJ_SLEEP_*`, `R7:164-165`, использования `:1304,:1308`) **не меняет ни одного печатаемого поля** (`ctx_rva=` печатает `QCPEP_CTX_RVA`, `R7:2743` — не переименовывать). Не потерять десятичный `ubr=` (анти-D5, REV8D:74).

---

## 5. FACT: механика `driver-checks.ps1` и все правила ACC (их 17)

### 5.1 Механика CHK (`CHK:17-77`)

- Предобработка (`CHK:17-34`): `$code` — комментарии **и строковые литералы** вырезаны (строки заменены на `""`), переводы строк сохранены; `$codeS` — только комментарии вырезаны, строки сохранены.
- `forbid`/`must` (`CHK:56-61`) проверяются по `$codeS`: строковые литералы **учитываются** (поэтому `must:ver=r8`, `must:ubr-unavailable` находятся в тексте лог-строк), комментарии — нет.
- `noblock`/`nocall`/`mustcall` (`CHK:62-74`) проверяются по **телу функции**, извлечённому из `$code`: комментарии **и** строки внутри тела не видны. Пример FACT: комментарий в теле PI со словом `ReadUbr` правилу ACC:15 не мешает (текущий черновик это подтверждает).
- `FuncBody` (`CHK:36-48`): regex `(?m)^[A-Za-z_][\w\s\*]*\b<Имя>\s*\(` — совпадение **только с начала строки** (вызовы с отступом не матчатся), затем ищет `{` и `;`; если `;` раньше `{` → это прототип, `continue`; возвращается первое тело. Поэтому forward-прототип безопасен — **FACT, проверено эмпирически** на черновике: прототип `static NTSTATUS PerformInitialization(PEXT E);` (WS:2330) не мешает найти тело (WS:2893), 4 правила `nocall:PerformInitialization:*` дают PASS.
- Требование к сигнатуре: имя функции должно стоять на строке, начинающейся с типа (без отступа), с `(` в той же строке. Многострочная сигнатура или отступ — «функция не найдена» → FAIL.

### 5.2 Все правила ACC (ACC:2-18) и что каждое требует

| # | Строка ACC | Правило | Что ожидается в r8e | Baseline r7 |
|---|---|---|---|---|
| 1 | ACC:2 | `noblock:Start` | тело Start без `KeDelayExecutionThread|KeWaitFor*|KeStallExecutionProcessor` | PASS |
| 2 | ACC:3 | `nocall:Start:ReadUbr` | в Start нет подстроки `ReadUbr` (retry — в ThreadProc) | FAIL |
| 3 | ACC:4 | `forbid:WRITE_REGISTER\w+` | нет write в чужую память/MMIO | PASS |
| 4 | ACC:5 | `forbid:PAGE_READWRITE` | нет отображения чужой памяти | PASS |
| 5 | ACC:6 | `forbid:QCPEP_CTX_SLEEP_` | STEP4: после переименования 0 вхождений | FAIL |
| 6 | ACC:7 | `must:ver=r8` | строка `ver=r8` (в литерале заголовка) | FAIL |
| 7 | ACC:8 | `must:ubr-unavailable` | литерал строки `# elishnt ubr-unavailable: ...` | FAIL |
| 8 | ACC:9 | `must:RtlGetVersion` | вызов RtlGetVersion сохранён (не удалять gate, анти-D5) | PASS |
| 9 | ACC:10 | `mustcall:Start:StartThread` | Start создаёт поток | PASS |
| 10 | ACC:11 | `mustcall:Start:PoRegisterPowerSettingCallback` | display-колбэк регистрируется в Start (анти-D2) | PASS |
| 11 | ACC:12 | `nocall:PerformInitialization:KeInitializeEvent` | события только в Start (анти-D1) | FAIL (нет PI) |
| 12 | ACC:13 | `nocall:PerformInitialization:KeDelayExecutionThread` | retry ждёт событием, не задержкой | FAIL (нет PI) |
| 13 | ACC:14 | `nocall:PerformInitialization:PoRegisterPowerSettingCallback` | в PI нет регистрации колбэков | FAIL (нет PI) |
| 14 | ACC:15 | `nocall:PerformInitialization:ReadUbr` | UBR-retry **вне** PI (подстрока!) | FAIL (нет PI) |
| 15 | ACC:16 | `must:E->Build\s*=\s*[^=\s]` | реальное присваивание `E->Build = Build` (анти-D5) | PASS |
| 16 | ACC:17 | `must:SbU64\(&B,\s*E->Ubr\)` | десятичный `ubr=` в заголовке (анти-D5) | PASS |
| 17 | ACC:18 | `must:UnifiedFlush` | имя функции `UnifiedFlush` в коде (STEP3) | FAIL |

**FACT: итого 17 правил.** Файл ACC = 18 строк: строка 1 — комментарий `# приёмка elishnt r8 v3`, далее ровно 17 правил. Baseline: `PASS=8 FAIL=9` (8+9=17) — точный вывод в §5.3. Следствие: **финальная строка будет `ИТОГ: PASS=17 FAIL=0`**, exit 0. Упоминания «PASS=18 FAIL=0» в задачах T4/T5/T7 — арифметическая ошибка; критерий приёмки — `FAIL=0` и exit 0 (и так записано в постановке REV8D:37).

### 5.3 FACT: фактические прогоны CHK (команда — в Приложении)

Baseline на эталонном r7:
```
PASS noblock Start
FAIL nocall Start: найдено 'ReadUbr'
PASS forbid 'WRITE_REGISTER\w+'
PASS forbid 'PAGE_READWRITE'
FAIL forbid 'QCPEP_CTX_SLEEP_' - строка 164
FAIL must 'ver=r8' - не найдено
FAIL must 'ubr-unavailable' - не найдено
PASS must 'RtlGetVersion'
PASS mustcall Start 'StartThread'
PASS mustcall Start 'PoRegisterPowerSettingCallback'
FAIL nocall PerformInitialization: функция не найдена   (×4: KeInitializeEvent, KeDelayExecutionThread, PoRegisterPowerSettingCallback, ReadUbr)
PASS must 'E->Build\s*=\s*[^=\s]'
PASS must 'SbU64\(&B,\s*E->Ubr\)'
FAIL must 'UnifiedFlush' - не найдено
ИТОГ: PASS=8 FAIL=9
```
Срез черновика WS sha1 `bdcec703…` (STEP1+STEP4) и `b0ed78ce…` (14:25, STEP1+STEP2): `ИТОГ: PASS=16 FAIL=1` — единственный FAIL `must 'UnifiedFlush'`; прототип PI в теле-поиске не мешает. Значит после STEP3 ожидается `PASS=17 FAIL=0`.

### 5.4 FACT: чем v3 отличается от v2 (r8d) — «что конвейер ужесточил»

`C:\elish-pc\work\dev\team-elishnt-r8d\ACCEPTANCE.txt` (v2, 14 правил) → текущий ACC (v3, 17 правил):
- **добавлено:** `nocall:Start:ReadUbr`, `must:RtlGetVersion`, `mustcall:Start:PoRegisterPowerSettingCallback`, `nocall:PerformInitialization:ReadUbr`, `must:UnifiedFlush`;
- **удалено:** `mustcall:PerformInitialization:KeWaitForMultipleObjects|KeWaitForSingleObject`, `mustcall:PerformInitialization:Stopping`.
Смысл: retry-цикл и проверка остановки переехали из PI в ThreadProc (иначе `nocall:PI:ReadUbr` невыполнимо); регистрация колбэка закреплена в Start; удаление version-gate (D5 r8d) запрещено; STEP3 обязателен по имени.

**Противоречие с текстом задач (сообщить lead):** постановка T3 говорит «UBR retry … in thread/PerformInitialization», но ACC:15 запрещает `ReadUbr` в PI → retry должен быть **в ThreadProc** (как в текущем черновике), а не в PI. Это не ошибка кода, а уточнение постановки.

---

## 6. FACT: дефекты r8d (REV8D), которые r8e не должен повторить

| Дефект r8d | Суть (REV8D:строка) | Как r8e его закрывает |
|---|---|---|
| D1 (REV8D:64) | повторный `KeInitializeEvent` в PI сбрасывает Stop → вечный hang STOP/REMOVE | события один раз в Start до потока; ACC:12; PI их не трогает |
| D2 (REV8D:66) | колбэки регистрируются в потоке после возврата Start → UAF/утечка | регистрация display-колбэка в Start до возврата (ACC:11); epoch-колбэк не регистрируется вовсе (§4) |
| D3 (REV8D:68) | UBR-retry `KeDelayExecutionThread` не прерывается Stop | `KeWaitForMultipleObjects` по StopEvent, 5 c, проверка `Stopping`; ACC:13 |
| D4 (REV8D:70) | при неудаче UBR поток умирает, ресурсы освобождаются, `Started`=TRUE | режим «no reads»: строка `ubr-unavailable`/`version mismatch`, парковка на StopEvent, ресурсы только в Stop; ACC:8 |
| D5 (REV8D:72-75) | `E->Build` не присваивался (build=0), потерян десятичный `ubr=`, удалён build-gate | ACC:16, ACC:17, ACC:9 `must:RtlGetVersion`; STEP1 меняет только порядок; `E->Build = Build` из RtlGetVersion |
| D6 (REV8D:77) | не было реальной задержки 3 c; записи в обход; два WRITE_THROUGH подряд | гейт в `LogWrite`+`FlushLogEx`+`QFlush` (§3), `WakeFlushPending`; остаточный «2–3 LogWrite в UnifiedFlush» — ГИПОТЕЗА риска |
| D7 (REV8D:79-86) | повторный Start не сбрасывает новые поля; частичный AllocResources без cleanup; мёртвые поля; устаревшие комментарии/evidence | Start сбрасывает: WakeFlushPending/At, UbrUnavailableLogged, DisplayCbFailed, ParamGuard, handles/Thread=NULL, Build/Ubr; AllocResources-fail → ReleaseResources; удалить мёртвые поля либо использовать; обновить комментарии r7:41-57,68-72; evidence — забота builder-qa/scribe |

Дополнительно из D7 (REV8D:82): `StartThread` fail-path с `ZwWaitForSingleObject(...,NULL)` внутри Start-пути — в r7 `R7:2543`. Оставляем (это очистка создания потока, поток сразу уходит в ожидание StopEvent), но ГИПОТЕЗА: ревьюер может повторно отметить; безопаснее прокомментировать в коде, почему ожидание короткое и неизбежное (утечка/0xCE иначе).

---

## 7. FACT: риски сборки и компилятора

1. **Неиспользуемые static-функции дают предупреждение.** FACT (проверено): `clang --driver-mode=cl /W3 /c -x c - -o NUL` на `static void unused_fn(void) { } int main(void){return 0;}` → `warning: unused function 'unused_fn' [-Wunused-function]`, **exit 0**. В r7 `EpochCallback` использовался в Start; после удаления регистрации его нужно **удалить** (что и сделано в черновике), иначе warning из `elishnt.c` (сборка зелёная, но builder-qa обязан вернуть замечание; эталон r7 — 0 предупреждений из elishnt.c, `build.log:8-60`).
2. **`/WX` нет** (`build-elishnt.ps1:83-92`): `/W3` и предупреждения не валят сборку; но «чистый» build.log — часть приёмки QA.
3. **Forward-прототипы безопасны** и нужны: `ThreadProc` (`R7:2335`) раньше `LogStartHeader` (`R7:2706`) и раньше новой PI; прототип `static NTSTATUS PerformInitialization(PEXT E);` в одну строку с `;` — CHK его пропускает (FACT, §5.1). Так же объявить `UbrWait`, если developer вынесет retry в helper.
4. **Стиль:** r7 объявляет локали в начале блоков; `SB B` внутри блоков; новый код держать в том же стиле (C-режим clang-cl, `/kernel`). Не использовать C++/исключения/FP.
5. **Сигнатуры новых функций — в одну строку с начала строки** (`static NTSTATUS PerformInitialization(PEXT E)`), иначе `FuncBody` не найдёт функцию → FAIL ACC:12-15.
6. **Подстроки в телах:** `nocall` матчит без границ слова — не называть helper'ы с `ReadUbr`-подстрокой и не вызывать их из Start/PI; не писать `KeInitializeEvent`/`PoRegisterPowerSettingCallback` в PI даже в мёртвых ветках.
7. **`UNREFERENCED_PARAMETER`, NTSTATUS-проверки, теги пула** — без изменений.
8. **Не менять:** `src\elishnt.c` структуру кольца/формат `T=`/`Q=` (`FormatRecord` `R7:2014-2110` не трогать), `build-elishnt.ps1`, `elishnt.inf`, ACC, CHK.
9. **Сборка только через** `build-elishnt.ps1` (не raw clang): скрипт пишет `build.log`, `sha1`/`sha1.txt`/`out\sha1*`, `out\pe.txt`.
10. **PE-инварианты** (r7, `build.log`): ARM64, NATIVE, импорты только `ntoskrnl.exe`+`HAL.dll`; не добавлять новых импортов (без новых API, кроме уже используемых).

---

## 8. ГИПОТЕЗЫ/наблюдения по текущему черновику (срез WS sha1 `b0ed78ce…`, 14:25, 3314 строк)

Наблюдения не являются приёмкой; developer продолжает STEP3. Полезно, чтобы не потерять:
1. **FACT.** STEP1 (`# elishnt start build=` … ` ver=r8 ubr=`) и STEP4 (`QCPEP_SOBJ_SLEEP_*`) в черновике есть; STEP2 механически проходит; `UnifiedFlush` отсутствует.
2. **FACT.** Первая попытка `ReadUbr` выполняется **после** первого 5-секундного ожидания (ThreadProc: `KeWaitForMultipleObjects` → затем `ReadUbr`). Требованию «раз в 5 c» не противоречит, но первый опрос откладывается до 5 c. ГИПОТЕЗА: лучше сначала `ReadUbr`, потом wait (цикл всё равно прерываемый).
3. **FACT.** Счётчик попыток: проверка `Attempts >= 120` стоит **до** инкремента и до `ReadUbr`, поэтому после 120-й неудачи будет ещё одно 5-с ожидание перед строкой `ubr-unavailable` (итого ~605 c). ГИПОТЕЗА: не ошибка, но ревью r8d уже отмечал «лишнюю 5-с задержку» (REV8D:96).
4. **ГИПОТЕЗА (низкий/средний).** Ветки «no reads» используют `KeWaitForSingleObject(&StopEvent,…,NULL)` (бесконечное ожидание). На PASSIVE и с событием Stop это допустимо и прерываемо, но 11-checklist:9 требует «все ожидания ограничены»; безопаснее цикл с таймаутом 30 c + проверка `E->Stopping` (или `KeWaitForMultipleObjects` с 30 c).
5. **FACT.** Поле `EpochHandle` осталось в EXT (обнуляется в Start), блок unregister epoch в Stop удалён, `EpochCallback` удалён — компиляционных предупреждений нет; ГИПОТЕЗА: можно удалить поле совсем, но не обязательно.
6. **FACT (устаревшие комментарии):** шапка R7:41-57 и R7:68-72 всё ещё обещают «epoch events are sampled as they arrive», «first sample on display-on drains the whole buffered journal», регистрацию epoch-колбэка. Их надо переписать под r8e (анти-D5-подобное замечание ревьюера).
7. **ГИПОТЕЗА.** Display-колбэк может сработать сразу при регистрации (KB `06-power.md:5`) с `DisplayValue==0`; тогда первые строки заголовка PI будут отложены (сонный гейт) до display-on/Stop. В r7 заголовок писался синхронно в Start. Для реального boot'а экран обычно включён; риск низкий, но в REPORT стоит отметить как возможное поведение.
8. **FACT.** `E->Ubr` инициализируется `0xFFFFFFFF` и заполняется retry-циклом; строка `ubr-unavailable` печатает `build=`/`ubr=` — литерал ACC:8 присутствует.
9. **FACT.** Start при фатальной ошибке `OpenParams` пишет строку в журнал из Start (до создания потока) — как r7; MUST 10 формально «запись только из потока», но это error-path без потока; ГИПОТЕЗА: допустимо, ревьюер может отметить (r7 не отмечал).

---

## 9. Открытые вопросы / что осталось ГИПОТЕЗОЙ

1. **ГИПОТЕЗА:** точное значение GUID по RVA 0x147C0 не проверено (в r7 это объект или указатель — не доказано); поэтому epoch-колбэк не восстанавливается.
2. **ГИПОТЕЗА:** runtime-поведение (реальный Modern Standby, UFS после resume, pnputil restart 50×) в этом окружении не проверялось и не может быть проверено (нет устройства/подписи/установки). В REPORT — без заявлений о runtime-тестах.
3. **ГИПОТЕЗА:** «один объединённый сброс» трактуется как один вызов `UnifiedFlush` (FlushLog+QFlush), а не один `ZwWriteFile`; см. §3.4.
4. **FACT:** финальная механическая проверка — `ИТОГ: PASS=17 FAIL=0`, exit 0 (не PASS=18).

---

## Приложение: команды, которыми получены факты (read-only)

```
# sha1/размеры
Get-FileHash -Algorithm SHA1 C:\elish-pc\work\dev\elishnt-r7\src\elishnt.c
# baseline и текущий прогон приёмки
powershell -NoProfile -ExecutionPolicy Bypass -File driver-checks.ps1 `
  -Src C:\elish-pc\work\dev\elishnt-r7\src\elishnt.c -Rules ACCEPTANCE.txt
powershell -NoProfile -ExecutionPolicy Bypass -File driver-checks.ps1 `
  -Src src\elishnt.c -Rules ACCEPTANCE.txt
# проверка -Wunused-function под /W3 (без записи файлов)
'static void unused_fn(void) { } int main(void){return 0;}' | clang --driver-mode=cl /W3 /c -x c - -o NUL
# diff r7 <-> черновик
Compare-Object (Get-Content R7) (Get-Content WS)
```
