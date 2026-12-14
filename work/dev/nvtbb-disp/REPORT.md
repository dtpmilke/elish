# nvtbb-disp (P3b) — отчёт

Задача: парковка потока опроса тачскрина NT36523 при выключенном экране (Modern Standby, DRIPS 0%),
через `PoRegisterPowerSettingCallback(GUID_CONSOLE_DISPLAY_STATE)`, поверх базы nvtbb-d0fix.

## База и sandbox

- Sandbox: `C:\elish-pc\work\dev\nvtbb-disp\` (копия `C:\elish-pc\work\dev\fixes\nvtbb-wdt\`, он же nvtbb-d0fix).
- FACT: sha1 базы `out\nvtbb-wdt\nvtbb-d0fix.unsigned.sys` = `1A0091EE14BA0ADF949EE8784B63D5AEF0BCA46C` — совпадает с указанным в задании (1A0091EE).
- Оригиналы вне sandbox не трогались (только чтение).

## Что изменено (всё под `#ifdef NVT_FIX_DISP`, сборка `-DNVT_RELEASE -DNVT_FIX_D0 -DNVT_FIX_DISP`)

`nvtbb.c` (номера строк — в копии sandbox):

1. **:57-62** — документация `-DNVT_FIX_DISP` в шапке.
2. **:626-633** — поля `DEVICE_CONTEXT`: `StateLock` (KSPIN_LOCK), `PowerCb`, `D0Active`, `DispOn`, `GateUp`, `PollArmed`, `CbLive`.
3. **:788-912** — новый блок после `NvtTimerResOff`:
   - `:800` — свой экземпляр GUID_CONSOLE_DISPLAY_STATE `{6fe69556-704a-47a0-8f24-c28d936fda47}` (в wdm.h он `DEFINE_GUID` = extern без INITGUID; чтобы не тащить INITGUID на все GUID wdm.h — локальный `static const GUID`).
   - `:809 NvtGateSet(Ctx, D0Active, DispOn)` — единый gate: `WantUp = D0Active && DispOn`; переход вниз → `gMmioOff=1` (только если `PollArmed`), `KeClearEvent(Parked/Resume)`, `KeSetEvent(Pause)`; переход вверх → `gMmioOff=0`, `KeClearEvent(Pause)`, `KeSetEvent(Resume)`. Всё под `StateLock`, без лога/ожидания внутри; замок отпускается на всех путях (одна точка выхода). Возврат: 0 = без изменений, 1 = парковка, 2 = возобновление.
   - `:848 NvtDispCallback` — `POWER_SETTING_CALLBACK` (возвращает `NTSTATUS`; Value — `PVOID`, DWORD: 0=off, 1=on, 2=dim). State 0 → gate вниз + `NvtTimerResOff` + ожидание `ParkedEvent` ≤ **200 мс** + лог; 1/2 → gate вверх + лог. Лог только через `NvtLog` (он сам пишет лишь на PASSIVE) и **не под замком**.
4. **:1044-1045 / :1237-1238** — `PollArmed=1` перед циклом опроса, `PollArmed=0` после (через `InterlockedExchange`).
5. **:1088** — комментарий у проверки `if (gMmioOff) continue` перед WDT-перезаливкой (теперь покрывает и disp-off).
6. **:1361-1375** — регистрация callback в конце `EvtPrepareHardware` (после создания потока; контекст/события/поток готовы к первому немедленному вызову). При ошибке регистрации — лог, драйвер работает как d0fix.
7. **:1388-1399 EvtD0Exit** — безусловный `gMmioOff=1` (как было), затем `NvtGateSet(Ctx,0,-1)`; если gate уже внизу (парковка по экрану) — ранний выход без повторного ожидания (иначе был бы 2-секундный timeout). Иначе `NvtTimerResOff` + прежнее ожидание 500+1500 мс с прежними строками `d0: park timeout…`.
8. **:1419-1426 EvtD0Entry** — только `NvtGateSet(Ctx,1,-1)`: возобновление происходит лишь когда И D0 активен И экран вкл; если экран выключен — поток остаётся припаркованным.
9. **:1439-1455 EvtReleaseHardware** — снятие callback (`PoUnregisterPowerSettingCallback`) **до** остановки потока: под замком `CbLive=0` и извлечение handle, затем unregister (PASSIVE).
10. **:1506-1513 EvtDeviceAdd** — после создания контекста: `KeInitializeSpinLock`, инициализация `D0Active=1, DispOn=1, GateUp=1` (первый callback при регистрации немедленно уточняет `DispOn`), `PollArmed=CbLive=0`.

`build-nosign.sh`: флаги `-DNVT_RELEASE -DNVT_FIX_D0 -DNVT_FIX_DISP`, выход `out\nvtbb-disp.unsigned.sys` (см. diff ниже).

Полные unified diff-ы приложены в конце отчёта (дубли файлами `nvtbb.c.diff`, `build-nosign.sh.diff`).

## Разбор путей

### IRQL callback
- FACT (wdm.h:43884-43898, WDK 10.0.28000): `POWER_SETTING_CALLBACK` возвращает `NTSTATUS`, сигнатура `(LPCGUID, PVOID Value, ULONG ValueLength, PVOID Context)`; `PoRegisterPowerSettingCallback`/`PoUnregisterPowerSettingCallback` — `_IRQL_requires_max_(APC_LEVEL)`.
- FACT (wdm.h:28730): `ExSetTimerResolution` — `_IRQL_requires_max_(APC_LEVEL)`; FACT (описание KeWaitForSingleObject): ожидание с ненулевым таймаутом — не выше APC_LEVEL.
- HYPOTHESIS (документация MS к POWER_SETTING_CALLBACK): callback вызывается на PASSIVE_LEVEL. Код защищён: при IRQL > APC_LEVEL callback меняет только состояние под spinlock (без таймера/ожидания/лога), при ≤ APC_LEVEL — полный путь; лог в любом случае только на PASSIVE (`NvtLog` сам отбрасывает выше PASSIVE) и вне замка.

### Согласование D0 и экрана (гонки)
- Состояние `D0Active/DispOn/GateUp` и все манипуляции событиями — под одним `StateLock`; внутри критической секции нет лога, ожиданий и `ExSetTimerResolution`. Все пути выхода из `NvtGateSet` проходят через единственный `KeReleaseSpinLock`.
- Парковка выполняется только на фронте 1→0 общего gate, возобновление — только на фронте 0→1. Поэтому пары «экран off + D0Exit» не дают двойного ожидания `ParkedEvent` (второй источник получает Action=0 и выходит сразу), а «D0Entry при выключенном экране» не будит поток (gate остаётся внизу). Это, собственно, и есть требование «поток работает только если и D0 активен, и экран вкл».
- Переход «вниз» ставит `gMmioOff=1` только при `PollArmed=1` (поток уже в цикле опроса): в этом случае перезаливка/WDT не начинаются (существующая проверка `if (gMmioOff) continue` перед перезаливкой, :1088) и чтение кадра прерывается. Если же gate закрыт до входа в цикл (первый callback при загрузке с выключенным экраном), `gMmioOff` НЕ ставится — иначе инициализация потока (chip check/заливка прошивки) превратилась бы в no-op и поток бы завершился с `NT36523 not detected`. В этом режиме поток доезжает до первого `NvtWaitTick` и паркуется там (PauseEvent уже установлен); окно в миллисекунды, когда он до цикла «дозаливает» прошивку при выключенном экране, безопасно (железо запитано, 8-мс опрос ещё не начат).
- Парность `ExSetTimerResolution` сохранена: gate-вниз делает `NvtTimerResOff` (CAS), pause-ветка `NvtWaitTick` делает `NvtTimerResOff` повторно (идемпотентно), возобновление — как в d0fix (`NvtTimerResOn` в resume-ветке при активном темпе 8 мс).
- Гонка «callback и ReleaseHardware»: `CbLive=0` под замком в начале выгрузки отсекает новые вызовы; опоздавший вызов, прошедший проверку до этого, максимум подождёт `ParkedEvent` 200 мс (контекст жив до cleanup устройства, события валидны) и получит timeout — безвредно. HYPOTHESIS: `PoUnregisterPowerSettingCallback` дожидается завершения выполняющегося callback (документация это не гарантирует явно) — защита через `CbLive` делает этот вопрос некритичным.

### Callback до старта потока / после остановки
- До старта: регистрация — последним шагом `EvtPrepareHardware` после `PsCreateSystemThread`, т.е. к первому (немедленному) вызову `Ctx->Thread != NULL`. Если callback приходит до создания потока (не наш порядок, но код устойчив): `NvtGateSet` обновляет состояние/события (они инициализированы в `EvtDeviceAdd`/начале `PrepareHardware`), ожидание пропускается, лог `disp: off -> park pending (no thread)`.
- После остановки: unregister выполняется ДО `KeSetEvent(StopEvent)`, дальше `CbLive=0` не даёт callback-у трогать состояние; `EvtD0Exit/EvtD0Entry` традиционно защищены `Ctx->Thread != NULL`.
- Выгрузка: `EvtReleaseHardware` (callback снять → поток остановлен → MMIO unmapped). `PoUnregisterPowerSettingCallback` вызывается на PASSIVE (ReleaseHardware) — в пределах APC_LEVEL-аннотации. KSPIN_LOCK инициализируется в `EvtDeviceAdd` до любого использования; нулевой (zeroed) KSPIN_LOCK тоже валиден «открыт», так что даже гипотетический вызов `ReleaseHardware` без `PrepareHardware` не ломает замок.

### Во время парковки / после возобновления
- Пока поток припаркован, он спит в `NvtWaitTick` и не выполняет ни заливку, ни WDT-перезаливку (по построению). Запрошенная парковка прерывает начатую перезаливку через `gMmioOff` (записи SPI становятся no-op, `NvtDownloadOnce` выходит с FALSE); после возобновления самовосстановление через обычный WDT-путь (FD/FE кадры → перезаливка). Первый кадр после resume может быть «мусорным» — как после `EvtD0Entry` (resume-ветка делает `BbSetup`), это норма.
- Строки `d0: poll parked` / `d0: poll resumed` из `NvtWaitTick` сохранены без изменений (ими подтверждался d0fix) — парковка от экрана тоже сопровождается ими.

## Сборка

- `wsl bash /mnt/c/elish-pc/work/dev/nvtbb-disp/build-nosign.sh`, WDK 10.0.28000 / KMDF 1.17 / clang-cl + lld-link, как в базе.
- Результат: **0 ошибок, 30 warnings** — все предсуществующие (заголовки WDK: `intrin_type`, `no_init_all`, visibility и т.п.; unused-переменные PollThread из-за `NVT_RELEASE`) — новых warning-ов от изменённого кода нет.
- Выход: `out\nvtbb-disp.unsigned.sys`, 332800 байт.
  - **sha1 = F381BB157F405AFAB6157A3757921C617617BE97**
  - sha1 базы для сверки: 1A0091EE14BA0ADF949EE8784B63D5AEF0BCA46C (nvtbb-d0fix.unsigned.sys).
- FACT (nvtbb.map): в импортах `ntoskrnl:PoRegisterPowerSettingCallback`, `ntoskrnl:PoUnregisterPowerSettingCallback`, `ntoskrnl:ExSetTimerResolution` — разрешены lld-link без stubs.
- Подпись не выполнялась (по заданию).

## Как проверять на планшете (для координатора)

Заменить nvtbb.sys (rename + grant, см. RUNBOOK), загрузить под kd, затем:

1. **Строки в `C:\Windows\nvtbb.log`:**
   - при загрузке: `disp: display power callback registered` (или `disp: PoRegisterPowerSettingCallback failed %08x` — тогда disp-fix мёртв);
   - **выключить экран** (питание/таймаут): ожидать `disp: off -> parked` (или `disp: off -> park timeout`, если поток был в заливке — тогда парковка произойдёт чуть позже) и следом `d0: poll parked`;
   - **включить экран**: `disp: on -> resumed` и `d0: poll resumed`;
   - при выключенном экране строк `report`/`frames:`/`reload` быть не должно (поток спит).
2. **DRIPS:** `powercfg /energy /duration 60` (или sleepstudy) при выключенном экране — доля DRIPS должна стать ненулевой (было 0% из-за опроса 8 мс и таймера 1 мс; проверять по сравнению с текущим поведением nvtbb-d0fix).
3. Быстрое мигание экраном off/on/off/on — не должно быть зависаний/BSOD (гонки закрыты замком); тач после включения должен работать сразу или после перезаливки (FD/FE → `reload N: ok`).
4. Кнопка питания → сон → пробуждение: комбинация D0Exit/D0Entry + disp не должна приводить к двойному `d0: park timeout` (D0Exit при закрытом gate выходит сразу) и к «проснувшемуся» потоку при выключенном экране.

## Риски

1. HYPOTHESIS: фактический IRQL callback на этой сборке Win11 ARM64 может отличаться от документированного PASSIVE_LEVEL; код деградирует без сбоев (при >APC_LEVEL просто фиксирует состояние), но парковка с ожиданием/логом может не сработать — это будет видно по отсутствию строк `disp:` при живой регистрации.
2. HYPOTHESIS: `PoUnregisterPowerSettingCallback` может не синхронизироваться с выполняющимся callback — тогда на выгрузке возможен единичный `disp: off -> park timeout` в логе; безвредно (см. разбор).
3. При загрузке с уже выключенным экраном первые ~1-2 с поток всё же заливает прошивку (так задумано: иначе init умирает), затем паркуется; если экран включат в момент заливки — возможен лог `disp: off -> park timeout`, после чего всё выравнивается.
4. Парковка по экрану не означает снятие питания с панели — это только убирает опрос/таймер (так и требуется для DRIPS). Если панель продолжает будить SoC чем-то ещё (не наш таймер) — DRIPS останется ниже ожидаемого; тогда смотреть другие драйверы.
5. Сборка unsigned — подпись/деплой делает координатор.

---

## Diff: nvtbb.c (против fixes\nvtbb-wdt\nvtbb.c)

```diff
diff --git "a/C:\\elish-pc\\work\\dev\\fixes\\nvtbb-wdt\\nvtbb.c" "b/C:\\elish-pc\\work\\dev\\nvtbb-disp\\nvtbb.c"
index 4f95301..a6a603a 100644
--- "a/C:\\elish-pc\\work\\dev\\fixes\\nvtbb-wdt\\nvtbb.c"
+++ "b/C:\\elish-pc\\work\\dev\\nvtbb-disp\\nvtbb.c"
@@ -57,6 +57,9 @@
     -DNVT_FIX_IDLEPOLL после NVT_IDLE_AFTER_MS без касаний опрос раз в NVT_IDLE_POLL_MS, при касании снова 8 мс
     -DNVT_FIX_D0       EvtDeviceD0Exit паркует поток опроса и снимает ExSetTimerResolution (таймер 1 мс мешает DRIPS),
                        EvtDeviceD0Entry возвращает; независим от ATOMIC/IDLEPOLL
+    -DNVT_FIX_DISP     (требует NVT_FIX_D0) PoRegisterPowerSettingCallback на GUID_CONSOLE_DISPLAY_STATE: экран off (0)
+                       паркует поток как D0Exit (но callback ждёт парковку не дольше 200 мс), on/dim (1/2) возобновляет
+                       как D0Entry; поток работает только при D0Active && DispOn (единый gate под StateLock)
   Без этих define код ведёт себя как rel12.
 */
 #if defined(NVT_FIX_ATOMIC) || defined(NVT_FIX_IDLEPOLL)
@@ -620,6 +623,15 @@ typedef struct {
     KEVENT    ResumeEvent;    /* notification: D0Entry установил */
     KEVENT    ParkedEvent;    /* notification: поток припарковался */
 #endif
+#ifdef NVT_FIX_DISP
+    KSPIN_LOCK StateLock;     /* один замок на всё состояние gate D0/экран; без лога и ожидания внутри */
+    PVOID      PowerCb;       /* handle PoRegisterPowerSettingCallback */
+    LONG       D0Active;      /* под замком: 1 = устройство в D0 */
+    LONG       DispOn;        /* под замком: 1 = экран on/dim */
+    LONG       GateUp;        /* под замком: 1 = поток опроса должен работать (D0Active && DispOn) */
+    volatile LONG PollArmed;  /* 1 = поток в цикле опроса (только тогда gate ставит gMmioOff) */
+    volatile LONG CbLive;     /* 1 = callback дисплея зарегистрирован */
+#endif
 } DEVICE_CONTEXT, *PDEVICE_CONTEXT;
 
 WDF_DECLARE_CONTEXT_TYPE_WITH_NAME(DEVICE_CONTEXT, GetCtx)
@@ -773,6 +785,127 @@ NvtTimerResOff(PDEVICE_CONTEXT Ctx)
     }
 }
 
+#ifdef NVT_FIX_DISP
+/*
+  Совместный gate D0/экран: поток опроса работает, только когда D0Active && DispOn.
+  Источники — EvtD0Exit/EvtD0Entry и PoRegisterPowerSettingCallback(GUID_CONSOLE_DISPLAY_STATE).
+  Изменения состояния и событий — под StateLock, без лога и ожидания внутри; ожидание
+  ParkedEvent, снятие таймера и лог — после отпускания замка. ExSetTimerResolution и ожидание
+  с таймаутом требуют IRQL <= APC_LEVEL (см. wdm.h), поэтому выше APC_LEVEL callback
+  меняет только состояние.
+*/
+
+/* {6FE69556-704A-47A0-8F24-C28D936FDA47} GUID_CONSOLE_DISPLAY_STATE; в wdm.h он через
+   DEFINE_GUID (extern без INITGUID) — здесь свой экземпляр */
+static const GUID NvtGuidConsoleDisplayState =
+    { 0x6fe69556, 0x704a, 0x47a0, { 0x8f, 0x24, 0xc2, 0x8d, 0x93, 0x6f, 0xda, 0x47 } };
+
+/*
+  NvtGateSet: вызывающий выставляет D0Active/DispOn (-1 = не менять), функция пересчитывает gate.
+  Возврат: 0 = без изменений, 1 = перешли в парковку (вызывающему: NvtTimerResOff + ожидание
+  ParkedEvent + лог), 2 = перешли в работу (gMmioOff=0 и события уже сделаны).
+*/
+static LONG
+NvtGateSet(PDEVICE_CONTEXT Ctx, LONG D0Active, LONG DispOn)
+{
+    KIRQL   Old;
+    LONG    Action = 0;
+    BOOLEAN WantUp;
+
+    KeAcquireSpinLock(&Ctx->StateLock, &Old);
+    if (D0Active >= 0) {
+        Ctx->D0Active = D0Active;
+    }
+
+    if (DispOn >= 0) {
+        Ctx->DispOn = DispOn;
+    }
+
+    WantUp = Ctx->D0Active != 0 && Ctx->DispOn != 0;
+    if (WantUp && !Ctx->GateUp) {
+        Ctx->GateUp = TRUE;
+        InterlockedExchange(&gMmioOff, 0);       /* сначала разрешить MMIO, затем будить */
+        KeClearEvent(&Ctx->PauseEvent);
+        KeSetEvent(&Ctx->ResumeEvent, IO_NO_INCREMENT, FALSE);
+        Action = 2;
+    } else if (!WantUp && Ctx->GateUp) {
+        Ctx->GateUp = FALSE;
+        if (Ctx->PollArmed) {
+            InterlockedExchange(&gMmioOff, 1);   /* поток в цикле: SPI гасим сразу, перезаливка не начнётся */
+        }
+
+        KeClearEvent(&Ctx->ParkedEvent);
+        KeClearEvent(&Ctx->ResumeEvent);
+        KeSetEvent(&Ctx->PauseEvent, IO_NO_INCREMENT, FALSE);
+        Action = 1;
+    }
+
+    KeReleaseSpinLock(&Ctx->StateLock, Old);
+    return Action;
+}
+
+static NTSTATUS
+NvtDispCallback(LPCGUID SettingGuid, PVOID Value, ULONG ValueLength, PVOID Context)
+{
+    PDEVICE_CONTEXT Ctx = (PDEVICE_CONTEXT)Context;
+    LARGE_INTEGER   W;
+    ULONG           State;
+    LONG            Action;
+    KIRQL           Old;
+    BOOLEAN         Live;
+
+    UNREFERENCED_PARAMETER(SettingGuid);
+
+    KeAcquireSpinLock(&Ctx->StateLock, &Old);
+    Live = Ctx->CbLive != 0;
+    KeReleaseSpinLock(&Ctx->StateLock, Old);
+    if (!Live) {
+        return STATUS_SUCCESS;   /* ReleaseHardware снимает регистрацию — не трогаем состояние */
+    }
+
+    if (Value == NULL || ValueLength < sizeof(ULONG)) {
+        return STATUS_INVALID_PARAMETER;
+    }
+
+    State = *(const ULONG *)Value;   /* GUID_CONSOLE_DISPLAY_STATE: 0 = off, 1 = on, 2 = dim */
+    if (State > 2) {
+        return STATUS_INVALID_PARAMETER;
+    }
+
+    /* По документации POWER_SETTING_CALLBACK вызывается на PASSIVE_LEVEL; выше APC_LEVEL
+       недопустимы ожидание с таймаутом и ExSetTimerResolution — только состояние под замком,
+       без лога (NvtLog пишет лишь на PASSIVE) */
+    if (KeGetCurrentIrql() > APC_LEVEL) {
+        (VOID)NvtGateSet(Ctx, -1, State == 0 ? 0 : 1);
+        return STATUS_SUCCESS;
+    }
+
+    if (State == 0) {
+        Action = NvtGateSet(Ctx, -1, 0);
+        if (Action == 1) {
+            NvtTimerResOff(Ctx);
+            if (Ctx->Thread != NULL) {
+                W.QuadPart = -10 * 1000 * 200;   /* до 200 мс: callback не должен блокироваться надолго */
+                if (KeWaitForSingleObject(&Ctx->ParkedEvent, Executive, KernelMode, FALSE, &W) == STATUS_TIMEOUT) {
+                    NvtLog("disp: off -> park timeout\r\n");
+                } else {
+                    NvtLog("disp: off -> parked\r\n");
+                }
+            } else {
+                NvtLog("disp: off -> park pending (no thread)\r\n");
+            }
+        }
+    } else {
+        Action = NvtGateSet(Ctx, -1, 1);
+        if (Action == 2) {
+            NvtLog("disp: on -> resumed\r\n");
+        }
+    }
+
+    return STATUS_SUCCESS;
+}
+#endif
+
 #ifdef NVT_FIX_D0
 /* Ожидание следующего витка опроса. TRUE = продолжать, FALSE = остановка. В паузе (D0Exit) таймер ядра отпущен,
    поток спит без таймаута и не трогает SPI. */
@@ -908,6 +1041,9 @@ PollThread(PVOID Context)
     NvtLog("idlepoll: after %u ms idle poll every %u ms\r\n", NVT_IDLE_AFTER_MS, NVT_IDLE_POLL_MS);
 #endif
 #endif
+#ifdef NVT_FIX_DISP
+    InterlockedExchange(&Ctx->PollArmed, 1);   /* gate может гасить gMmioOff и парковать нас */
+#endif
 #ifdef NVT_FIX_D0
     while (NvtWaitTick(Ctx, &Timeout)) {
 #else
@@ -949,7 +1085,7 @@ PollThread(PVOID Context)
           перезаливаем. Постоянный «мусор» до первого касания после загрузки прошивки — норма.
         */
         if (WdtRun >= NVT_WDT_FRAMES) {
-            if (gMmioOff) continue;   /* D0Exit: перезаливку не начинаем, идём парковаться */
+            if (gMmioOff) continue;   /* D0Exit/disp-off: перезаливку не начинаем, идём парковаться */
             Reloads++;
 #ifdef NVT_WDT_STATS
             if (Reloads <= 2000 || Reloads % 100 == 0) {
@@ -1098,6 +1234,9 @@ PollThread(PVOID Context)
         }
     }
 
+#ifdef NVT_FIX_DISP
+    InterlockedExchange(&Ctx->PollArmed, 0);
+#endif
     NvtTimerResOff(Ctx);
     NvtLog("poll stop: reports %u, bad frames %u\r\n", Reports, BadFrames);
 
@@ -1219,6 +1358,21 @@ EvtPrepareHardware(WDFDEVICE Device, WDFCMRESLIST Raw, WDFCMRESLIST Translated)
     ObReferenceObjectByHandle(Thread, THREAD_ALL_ACCESS, *PsThreadType, KernelMode, &Ctx->Thread, NULL);
     NvtLog("PrepareHardware: tlmm va %p, thread started\r\n", Ctx->TlmmVa);
     ZwClose(Thread);
+#ifdef NVT_FIX_DISP
+    /* Первый вызов callback приходит сразу при регистрации (м.б. внутри PoRegister): к этому
+       моменту контекст/события/поток готовы, CbLive уже выставлен. */
+    Ctx->CbLive = 1;
+    Status = PoRegisterPowerSettingCallback(WdfDeviceWdmGetDeviceObject(Device), &NvtGuidConsoleDisplayState,
+                                            NvtDispCallback, Ctx, &Ctx->PowerCb);
+    if (!NT_SUCCESS(Status)) {
+        Ctx->PowerCb = NULL;
+        Ctx->CbLive  = 0;
+        NvtLog("disp: PoRegisterPowerSettingCallback failed %08x\r\n", Status);
+    } else {
+        NvtLog("disp: display power callback registered\r\n");
+    }
+
+#endif
     return STATUS_SUCCESS;
 }
 
@@ -1232,10 +1386,17 @@ EvtD0Exit(WDFDEVICE Device, WDF_POWER_DEVICE_STATE TargetState)
     UNREFERENCED_PARAMETER(TargetState);
     if (Ctx->Thread != NULL) {
         InterlockedExchange(&gMmioOff, 1);   /* MMIO/SPI запрещены ДО паузы: поток допишет текущий байт и остановится */
+#ifdef NVT_FIX_DISP
+        if (NvtGateSet(Ctx, 0, -1) == 0) {
+            return STATUS_SUCCESS;   /* уже припаркованы по экрану — повторно не ждём */
+        }
+#endif
         NvtTimerResOff(Ctx);                 /* 1 мс снять уже здесь — даже если поток не успел припарковаться */
+#ifndef NVT_FIX_DISP
         KeClearEvent(&Ctx->ParkedEvent);
         KeClearEvent(&Ctx->ResumeEvent);
         KeSetEvent(&Ctx->PauseEvent, IO_NO_INCREMENT, FALSE);
+#endif
         W.QuadPart = -10 * 1000 * 500;   /* до 500 мс: поток может быть посреди SPI-транзакции */
         if (KeWaitForSingleObject(&Ctx->ParkedEvent, Executive, KernelMode, FALSE, &W) == STATUS_TIMEOUT) {
             NvtLog("d0: park timeout, retry\r\n");
@@ -1255,9 +1416,14 @@ EvtD0Entry(WDFDEVICE Device, WDF_POWER_DEVICE_STATE PreviousState)
 
     UNREFERENCED_PARAMETER(PreviousState);
     if (Ctx->Thread != NULL) {
+#ifdef NVT_FIX_DISP
+        /* возобновляем только при включённом экране (гейт D0Active && DispOn) */
+        (VOID)NvtGateSet(Ctx, 1, -1);
+#else
         InterlockedExchange(&gMmioOff, 0);   /* сначала разрешить MMIO, затем будить */
         KeClearEvent(&Ctx->PauseEvent);
         KeSetEvent(&Ctx->ResumeEvent, IO_NO_INCREMENT, FALSE);
+#endif
     }
     return STATUS_SUCCESS;
 }
@@ -1270,6 +1436,23 @@ EvtReleaseHardware(WDFDEVICE Device, WDFCMRESLIST Translated)
 
     UNREFERENCED_PARAMETER(Translated);
 
+#ifdef NVT_FIX_DISP
+    /* Снять callback ДО остановки потока: новых событий экрана не будет. CbLive=0 под замком
+       отсекает опоздавшие вызовы; PoUnregisterPowerSettingCallback выполняется на PASSIVE. */
+    {
+        KIRQL Old;
+        PVOID Handle;
+
+        KeAcquireSpinLock(&Ctx->StateLock, &Old);
+        Ctx->CbLive = 0;
+        Handle = Ctx->PowerCb;
+        Ctx->PowerCb = NULL;
+        KeReleaseSpinLock(&Ctx->StateLock, Old);
+        if (Handle != NULL) {
+            PoUnregisterPowerSettingCallback(Handle);
+        }
+    }
+#endif
     if (Ctx->Thread != NULL) {
         KeSetEvent(&Ctx->StopEvent, IO_NO_INCREMENT, FALSE);
         KeWaitForSingleObject(Ctx->Thread, Executive, KernelMode, FALSE, NULL);
@@ -1320,6 +1503,15 @@ EvtDeviceAdd(WDFDRIVER Driver, PWDFDEVICE_INIT DeviceInit)
     }
 
     Ctx = GetCtx(Device);
+#ifdef NVT_FIX_DISP
+    KeInitializeSpinLock(&Ctx->StateLock);
+    Ctx->D0Active  = 1;   /* уточняется EvtD0Entry/EvtD0Exit */
+    Ctx->DispOn    = 1;   /* уточняется первым же callback сразу при регистрации */
+    Ctx->GateUp    = 1;
+    Ctx->PollArmed = 0;
+    Ctx->CbLive    = 0;
+    Ctx->PowerCb   = NULL;
+#endif
 
     WDF_IO_QUEUE_CONFIG_INIT_DEFAULT_QUEUE(&Qc, WdfIoQueueDispatchParallel);
     Qc.EvtIoInternalDeviceControl = EvtIoInternalDeviceControl;
```

## Diff: build-nosign.sh (против fixes\nvtbb-wdt\build-nosign.sh)

```diff
diff --git "a/C:\\elish-pc\\work\\dev\\fixes\\nvtbb-wdt\\build-nosign.sh" "b/C:\\elish-pc\\work\\dev\\nvtbb-disp\\build-nosign.sh"
index 313aa80..bf3dab6 100644
--- "a/C:\\elish-pc\\work\\dev\\fixes\\nvtbb-wdt\\build-nosign.sh"
+++ "b/C:\\elish-pc\\work\\dev\\nvtbb-disp\\build-nosign.sh"
@@ -1,15 +1,15 @@
 #!/bin/bash
 # Сборка nvtbb.sys (ARM64 KMDF) clang-cl + lld-link, БЕЗ подписи.
-# Флаги как у data\xe\elish-power\out\nvtbb-d0.sys: -DNVT_RELEASE -DNVT_FIX_D0 (POWER-PLAN-2026-11-04.md:49).
-# Выход: C:\elish-pc\work\dev\fixes\out\nvtbb-wdt\nvtbb-d0fix.unsigned.sys (замена out\nvtbb-d0.sys)
+# Флаги: -DNVT_RELEASE -DNVT_FIX_D0 -DNVT_FIX_DISP (nvtbb-disp поверх nvtbb-d0fix).
+# Выход: C:\elish-pc\work\dev\nvtbb-disp\out\nvtbb-disp.unsigned.sys
 set -e
 cd "$(dirname "$0")"
 W=~/winsdk/microsoft.windows.wdk.arm64.10.0.28000.2526/c
 S=~/winsdk/microsoft.windows.sdk.cpp.10.0.28000.2957/c
 V=10.0.28000.0
 KMDF=1.17
-OUT=/mnt/c/elish-pc/work/dev/fixes/out/nvtbb-wdt
-NVT_DEFS=${NVT_DEFS:-"-DNVT_RELEASE -DNVT_FIX_D0"}
+OUT=/mnt/c/elish-pc/work/dev/nvtbb-disp/out
+NVT_DEFS=${NVT_DEFS:-"-DNVT_RELEASE -DNVT_FIX_D0 -DNVT_FIX_DISP"}
 mkdir -p $OUT
 clang --driver-mode=cl --target=aarch64-pc-windows-msvc /c /kernel /GS- /O2 /Zl /W3 /Gy \
   -Wno-ignored-pragma-intrinsic -Wno-microsoft-anon-tag -Wno-pragma-pack -Wno-unknown-pragmas \
@@ -22,7 +22,7 @@ clang --driver-mode=cl --target=aarch64-pc-windows-msvc /c /kernel /GS- /O2 /Zl
 rm -rf $OUT/wde && mkdir -p $OUT/wde && (cd $OUT/wde && llvm-ar x $W/Lib/wdf/kmdf/ARM64/$KMDF/wdfdriverentry.lib)
 for o in $OUT/wde/*.obj; do llvm-objcopy --remove-section=.impcall --remove-section=.chks64 "$o" "$o"; done
 lld-link /DRIVER /TSAWARE:NO /SUBSYSTEM:NATIVE,10.0 /ENTRY:NvtImageEntry /MACHINE:ARM64 /NODEFAULTLIB /RELEASE /OPT:REF \
-  /SECTION:.data,RW /MAP:$OUT/nvtbb.map /OUT:$OUT/nvtbb-d0fix.unsigned.sys $OUT/nvtbb.obj $OUT/stubs.obj \
+  /SECTION:.data,RW /MAP:$OUT/nvtbb.map /OUT:$OUT/nvtbb-disp.unsigned.sys $OUT/nvtbb.obj $OUT/stubs.obj \
   $OUT/wde/*.obj $W/Lib/wdf/kmdf/ARM64/$KMDF/wdfldr.lib \
   $W/Lib/$V/km/ARM64/ntoskrnl.lib $W/Lib/$V/km/ARM64/hal.lib
 ls -la $OUT
```
