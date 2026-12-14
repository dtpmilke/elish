# REPORT.md — backlight2 (elishbl): замок KEVENT, ULog только на PASSIVE, восстановление через \Callback\PowerState

**Задача:** доделать dev-backlight2 (сессия прервалась до отчёта): проверить elishbl по чек-листу (DriverUnload без зависаний, дисциплина gLock, DISPATCH-безопасность PsCb, отсутствие утечек замка), исправить найденное, пересобрать, отчитаться.
**Песочница:** `C:\elish-pc\work\dev\backlight2\`. Правился ТОЛЬКО этот каталог. Оригинал `C:\elish-pc\data\share\src\elishbl\elishbl.c` (sha1 AB908FA5) не тронут, планшет/подпись/docs — не тронуты.

**Статус:** проверка выполнена, **1 ошибка найдена и исправлена** (путь ошибки в DriverEntry оставлял зарегистрированные callback'и), пересобрано. sha1 итогового `out\elishbl.unsigned.sys` = `CC78B7069C89A3EE373E9311971FCE9F434CC7E0`.

---

## 1. Что изменилось

### 1a. Относительно оригинала (`data\share\src\elishbl\elishbl.c`, 255 строк → итог 355 строк)

Сводка (полный diff — Приложение A, файл `diff-vs-orig.txt`, 8 hunks):

| # | Где (итог. строки) | Что |
|---|-----|-----|
| 1 | 27-33 (глобалы) | +`KEVENT gLock` (SynchronizationEvent-замок вместо FAST_MUTEX), +`KEVENT gWake`, +`volatile LONG gDispOff`, +`gPwrReg1/gPwrReg2`, +`gPsObj/gPsReg` |
| 2 | 46 (ULog) | +страховка `if (KeGetCurrentIrql() != PASSIVE_LEVEL) return;` — ZwCreateFile/ZwWriteFile/ZwClose только на PASSIVE |
| 3 | 141-182 (перед Ramp) | +GUID_CONSOLE_DISPLAY_STATE / GUID_MONITOR_POWER_ON, +`PwrSettingCb()` (display off → RawSet(0), display on → RawSet(gCur); ULog ПОСЛЕ снятия замка), +`PsCb()` — обработчик `\Callback\PowerState`, только `KeSetEvent(&gWake)` |
| 4 | 183-215 (Ramp) | обёрнут в gLock; паузы ramp'а БЕЗ замка; при `gDispOff` во время ramp'а — цель запоминается; при вызове при погашенной консоли — «форсированный» вывод яркости |
| 5 | 232-282 (Worker) | wait-массив из 3 объектов (+gWake); обработчик gWake в Worker'е восстанавливает яркость при возврате в S0; событие реестра при `gDispOff` — страховка от «тёмного экрана навсегда» |
| 6 | 290-306 (DriverUnload) | снятие PoRegister ×2, ExUnregisterCallback, ObDereferenceObject(gPsObj), остановка потока + ожидание выхода |
| 7 | 334-347, 351-352 (DriverEntry) | инициализация gLock/gWake, регистрация callback'ей; **(правка этой сессии)** пути ошибки вызывают DriverUnload (см. п.3) |

### 1b. Относительно прошлой задачи (`work\dev\backlight\elishbl\elishbl.c`) — то, что делало ядро backlight2

| Что | Было (backlight) | Стало (backlight2) | Зачем |
|---|---|---|---|
| Замок | `FAST_MUTEX gLock` (удержание = APC_LEVEL, APC заблокированы) | `KEVENT gLock` (SynchronizationEvent, TRUE=свободен); под ним остаёмся на PASSIVE_LEVEL | Гипотеза прошлой ошибки: ULog (Zw*) под FAST_MUTEX → deadlock, «экран вкл» не доходил, unload вис |
| ULog под замком | вызовы ULog внутри критической секции | ULog только после `KeSetEvent(&gLock)` (стр.165-169, 194-195, 208-209, 272-273) + IRQL-guard в самом ULog (стр.46) | Убрать deadlock-кандидат |
| Паузы ramp'а | `KeDelayExecutionThread` под FAST_MUTEX (весь ramp ~150 мс) | пауза БЕЗ замка (стр.210); замок держится только на время одного RawSet | Callback не ждёт весь ramp |
| «Экран вкл» | только `PwrSettingCb` (GUID) | запасной канал: `PsCb` (`\Callback\PowerState`, возврат в S0) → `gWake` → Worker пишет яркость (стр.263-274) | Событие GUID на планшете не доходило |
| Выгрузка | не снимался `gPsReg`/`gPsObj` (их ещё не было) | DriverUnload снимает всё (стр.293-302) | корректная выгрузка |

---

## 2. Проверка чек-листа (п.1 задания) — факты с номерами строк

Нумерация строк — итоговый `elishbl\elishbl.c` (355 строк).

### 2.1 DriverUnload (стр.290-306) — без возможности зависания

- **FACT (стр.293-296, 297-302, 303):** порядок корректен: сначала снятие всех подписок (`PoUnregisterPowerSettingCallback` ×2, `ExUnregisterCallback`, `ObDereferenceObject(gPsObj)`), затем остановка потока (`KeSetEvent(&gStop)` + `KeWaitForSingleObject(gThread)`), и только потом `Unmap()`. После `Unmap` MMIO никто не трогает: callback'и уже сняты, поток мёртв.
- **FACT:** `PoUnregisterPowerSettingCallback` ждёт завершения выполняющегося callback'а. Если `PwrSettingCb` в этот момент ждёт `gLock` (стр.151) — его держит только Worker (Ramp/обработчик wake), удержание ограничено одним `RawSet` (bit-bang: `BbSclHigh` ≤ 2000×5 мкс = 10 мс на такт, `Xfer` ≤ 3 попытки, стр.102-114) → ожидание конечно (единицы–сотни мс). Циклической зависимости нет: Worker ничего не ждёт от DriverUnload.
- **FACT:** `ExUnregisterCallback` ждёт `PsCb`; тело `PsCb` (стр.177-182) — только `KeSetEvent(&gWake)` → мгновенно.
- **FACT (стр.257):** `ZwNotifyChangeKey(..., TRUE)` — асинхронный (10-й параметр), Worker не блокируется в ожидании уведомления реестра.
- **FACT (стр.249, 260-261, 281):** `gStop` — `NotificationEvent` (стр.349, остаётся сигнализированным); `KeWaitForMultipleObjects(WaitAny)` при нескольких сигнализированных объектах возвращает младший индекс — `gStop` (индекс 0) всегда побеждает → `goto out` → `PsTerminateSystemThread`. Выход потока гарантирован, `KeWaitForSingleObject(gThread)` виснуть не может.
- **FACT (стр.239-248, 277-281):** все ветки `goto out` в Worker'е завершаются освобождением ресурсов и `PsTerminateSystemThread` — тупиков нет.
- **FACT (стр.46, 165-169 и др.):** ULog никогда не вызывается под gLock; кроме того, ULog сам выходит при `IRQL != PASSIVE_LEVEL`. Это закрывает гипотезу прошлого deadlock'а (ULog/Zw* под FAST_MUTEX на APC_LEVEL).

### 2.2 KeWaitForSingleObject на gLock — только на PASSIVE_LEVEL

- **FACT:** все точки взятия gLock: `PwrSettingCb` стр.151 (POWER_SETTING_CALLBACK документирован на PASSIVE_LEVEL), `Ramp` стр.186, 204, 212 (системный поток Worker — PASSIVE), обработчик wake в Worker'е стр.265 (PASSIVE). Взятий замка с DISPATCH/APC из `Xfer`/DPC — нет.
- **FACT (стр.103, 113):** `Xfer` поднимает IRQL до DISPATCH_LEVEL и возвращает обратно; gLock в этот момент удерживается, но замок — KEVENT и от APC-доставки не зависит; `KeSetEvent` легален до DISPATCH_LEVEL.

### 2.3 Callback PowerState (PsCb) может прийти на DISPATCH

- **FACT (стр.177-182):** `PsCb` выполняет только `KeSetEvent(&gWake)` — легально до DISPATCH_LEVEL (ExNotifyCallback зовёт CALLBACK_FUNCTION на IRQL до DISPATCH_LEVEL). Никакого ULog, MMIO, ожиданий, памяти из пула.
- **FACT:** семантика Arg1/Arg2 (`PO_CB_SYSTEM_STATE_LOCK`, 0=уходит из S0, 1=вернулась в S0) совпадает с задеплоенным и работающим `elishusb.c:74-82`; регистрация — тот же паттерн `ExCreateCallback(OBJ_PERMANENT)+ExRegisterCallback` (elishusb.c:280-282).
- **HYPOTHESIS:** `PwrSettingCb` документирован на PASSIVE_LEVEL (WDK, POWER_SETTING_CALLBACK), поэтому в нём допустим `KeWaitForSingleObject`. Если данное ядро вызовет его выше APC_LEVEL — это будет нелегальный wait (BSOD 0xA/0x9F). Эквивалент в elishusb в PwrSettingCb вообще не ждёт (только Interlocked). Если при тесте будет BSOD при выключении экрана — первое подозрение сюда.

### 2.4 Нет пути, где gLock не отпускается (ранний return)

- **FACT (PwrSettingCb, стр.146-170):** единственные return: стр.150 — ДО взятия замка; стр.170 — ПОСЛЕ `KeSetEvent` (стр.164). Все ветки (off ok/fail, on ok/fail, no-op) проходят через отпускание. ULog — после отпускания.
- **FACT (Ramp, стр.183-215):** три выхода: стр.196 (замок отпущен на 193), стр.208 (отпущен на 207), конец функции (отпущен на 214). В цикле каждая итерация парная (взять 204 / отдать 207) — и `break` (209), и `return` (208) идут после отпускания. `KeDelayExecutionThread` (210) — без замка.
- **FACT (Worker, стр.265-271):** взятие/отпускание парные, ULog после отпускания (272-273).
- **FACT:** рекурсивных/вложенных захватов gLock нет (Ramp только из Worker; PwrSettingCb — чужой контекст) — deadlock «замок сам на себя» невозможен.

---

## 3. Найденная ошибка и исправление (правка этой сессии)

**FACT (ошибка):** в исходном состоянии backlight2 при ошибке `PsCreateSystemThread` (бывш. стр.350-351) DriverEntry делал `Unmap(); return St;` **после** регистрации callback'ей (стр.336-346). При ошибке DriverEntry `DriverUnload` НЕ вызывается системой → в ядре остаются зарегистрированными два `PoRegisterPowerSettingCallback` и `ExRegisterCallback`, указывающие на код выгружаемого образа драйвера → use-after-free при следующем событии питания (вероятный BSOD). Дополнительно: `gSvc.Buffer` не освобождался ни на одном пути ошибки (319/330/332/351) — утечка пула при неудачной загрузке.

**Исправление** (4 строки в DriverEntry): все выходы по ошибке/диагностике теперь идут через `DriverUnload(Drv)` (он NULL-guarded и идемпотентен — `Unmap` в стр.285-289 защищён проверками), плюс лог ошибки потока:

```diff
-    if (!gMapSda || !gMapScl) { ULog("не отобразил TLMM"); Unmap(); return STATUS_INSUFFICIENT_RESOURCES; }
+    if (!gMapSda || !gMapScl) { ULog("не отобразил TLMM"); DriverUnload(Drv); return STATUS_INSUFFICIENT_RESOURCES; }
-    if (!RawGet(&gCur)) { ULog("KTZ8866 не отвечает — ничего не пишу"); Unmap(); return STATUS_DEVICE_DOES_NOT_EXIST; }
+    if (!RawGet(&gCur)) { ULog("KTZ8866 не отвечает — ничего не пишу"); DriverUnload(Drv); return STATUS_DEVICE_DOES_NOT_EXIST; }
-    if (Mode == 1) { Unmap(); return STATUS_UNSUCCESSFUL; }
+    if (Mode == 1) { DriverUnload(Drv); return STATUS_UNSUCCESSFUL; }
     St = PsCreateSystemThread(&Th, THREAD_ALL_ACCESS, NULL, NULL, NULL, Worker, NULL);
-    if (!NT_SUCCESS(St)) { Unmap(); return St; }
+    /* при ошибке DriverEntry DriverUnload не вызовется: callback'и уже зарегистрированы — снимаем сами */
+    if (!NT_SUCCESS(St)) { ULog("PsCreateSystemThread %08x", St); DriverUnload(Drv); return St; }
```

Побочный эффект: на путях ошибки/Mode=1 в лог попадает строка `выгружен` — это корректно (драйвер не остаётся в памяти).

---

## 4. Сборка

**Команда:** `wsl -d Ubuntu-24.04 bash /mnt/c/elish-pc/work/dev/backlight2/elishbl/build-nosign.sh`
(тот же способ, что в `work\dev\backlight\REPORT.md`, п.3; скрипт `build-nosign.sh` — без подписи, OUT=/mnt/c/elish-pc/work/dev/backlight2/out)
**Результат:** успешно, exit code 0.

| Файл (`out\`) | Размер |
|------|--------|
| `elishbl.unsigned.sys` | 12800 байт |
| `elishbl.obj` | 23419 байт |
| `elishbl.map` | 11406 байт |

**SHA1 `out\elishbl.unsigned.sys`: `CC78B7069C89A3EE373E9311971FCE9F434CC7E0`**
(для сравнения: прошлая сборка `work\dev\backlight\out` — 11264 байт, sha1 81D71AF17DF11B977D506431EEE96E5EFD304E62)

**Предупреждения:** 17 штук, **все из заголовков WDK** (arm64_neon.h `intrin_type` ×5, wdm.h enum-forward/visibility ×4, ntddk.h no_init_all/visibility/unused-but-set ×8). Из `elishbl.c` — **0 предупреждений, 0 ошибок**. Набор идентичен прошлой сборке (стандартен для clang-cl + WDK 10.0.28000).

---

## 5. Риски

1. **HYPOTHESIS:** если ядро вызовет `PwrSettingCb` выше APC_LEVEL (вопреки документации POWER_SETTING_CALLBACK = PASSIVE_LEVEL), `KeWaitForSingleObject(&gLock)` на стр.151 станет нелегальным → BSOD при событии питания. Косвенный признак — крэш только при выкл/вкл экрана. Запасной вариант на такой случай — убрать ожидание из callback'а (как в elishusb: только флаги) и писать железо из Worker.
2. **HYPOTHESIS:** событие «экран вкл» (GUID_CONSOLE_DISPLAY_STATE=1) на планшете может не приходить (так и было). Страховки: (а) `GUID_MONITOR_POWER_ON` (тот же обработчик), (б) `\Callback\PowerState` возврат в S0 → `wake: яркость восстановлена N`, (в) событие реестра при `gDispOff` → форсированный вывод (стр.187, 253-255). Если не сработает ни одна — экран останется тёмным до изменения яркости.
3. **FACT:** выгрузка (`sc stop`) может занять до ~секунды: `PoUnregister` ждёт in-flight callback, Worker завершает ramp (≤ ~250 мс), ULog пишет файл. Это норма, не зависание; при тесте выдерживать паузу.
4. **HYPOTHESIS (унаследовано от оригинала):** асинхронный `ZwNotifyChangeKey` при выходе потока может оставить pending-уведомление реестра (утечка одного event-объекта до перезагрузки). Не зависание и не крэш; не чинилось (вне рамок задачи).
5. **FACT:** `Mode=1` (диагностика регистров) теперь заканчивается строкой `выгружен` в логе — не пугаться.
6. **FACT:** подпись и деплой в этой задаче НЕ делались — `elishbl.unsigned.sys` нужно подписывать координатору (правило задачи).

---

## 6. Как проверять на планшете (выполняет координатор)

Первый запуск — **под kd** (правило 3). Замена .sys: rename старого + grant на папку (правило 6), затем `sc stop elishbl` / `sc start elishbl`.

Смотреть `C:\Windows\elishbl.log` (все строки — с временными метками):

1. **Старт:** `старт, mode 0; gpio60 cfg ...`, дамп `ktz8866:`, `текущая яркость N (P%)`. В логе НЕ должно быть: `PoRegister(disp) %08x`, `PoRegister(mon) %08x`, `ExRegisterCallback(PowerState) не зарегистрировался`.
2. **Выкл экрана** (таймаут консоли / кнопка питания / `powercfg`): строка `display off -> подсветка 0 (было N)` — физическая подсветка гаснет. Если строка `display off: яркость 0 не записалась` — проблема в I2C/KTZ8866.
3. **Вкл экрана:** одна из строк `display on -> яркость N` (основной канал GUID) ИЛИ `wake: яркость восстановлена N` (запасной, `\Callback\PowerState`). Подсветка возвращается к прежней яркости. Строки `display on: восстановление N не прошло` / `wake: восстановление N не прошло` быть не должно.
4. **Цикл сна** (`powercfg /change standby-timeout-ac 1` → сон → пробуждение): гашение при засыпании, восстановление при пробуждении (одна из строк п.3).
5. **Выгрузка (главный симптом прошлой ошибки!):** `sc stop elishbl` возвращается за секунды (не виснет), в логе последней строкой `выгружен`. Затем `sc start elishbl` — снова работает. Повторить stop/start 2-3 раза.
6. **Регресс:** ползунок «Яркость» (brightness.ps1) работает как раньше, в логе `яркость P% -> R`. При `Services\elishbl\Mode=1` — дамп регистров KTZ8866 0x00-0x15 в лог (и `выгружен` в конце — см. п.5 рисков).
7. **Откат:** прежний `.sys.old`; при debug on без kd — ребут (правило 5). После загрузки старого образа — `startoverride-fix.ps1` (правило 7).

---

## Приложение A. Unified diff (оригинал → итог)

Файл `diff-vs-orig.txt` (git diff --no-index, 8 hunks; оригинал `data\share\src\elishbl\elishbl.c` sha1 AB908FA5B25E6401236D8EEEC4EE3355740A2FD2, итог `work\dev\backlight2\elishbl\elishbl.c` sha1 6A4A26F0D5D01A9884417212CFB3B8209B6EAED5). Diff относительно прошлой версии — `diff-vs-prev.txt`.

```diff
diff --git a/elish-pc/data/share/src/elishbl/elishbl.c b/elish-pc/work/dev/backlight2/elishbl/elishbl.c
index 0761e0c..e96681e 100644
--- a/elish-pc/data/share/src/elishbl/elishbl.c
+++ b/elish-pc/work/dev/backlight2/elishbl/elishbl.c
@@ -24,6 +24,13 @@ static PVOID   gMapSda, gMapScl;
 static PETHREAD gThread;
 static KEVENT  gStop;
 static ULONG   gCur = 0xFFFFFFFF;
+static KEVENT  gLock;             /* замок на SynchronizationEvent: под ним остаёмся на PASSIVE_LEVEL с APC,
+                                     в отличие от FAST_MUTEX (APC_LEVEL, APC заблокированы) */
+static KEVENT  gWake;             /* сигнал из \Callback\PowerState — восстановление яркости делает Worker */
+static volatile LONG gDispOff;    /* !=0: консоль погашена — в железо яркость не пишем */
+static PVOID   gPwrReg1, gPwrReg2;
+static PCALLBACK_OBJECT gPsObj;   /* \Callback\PowerState */
+static PVOID   gPsReg;
 static UNICODE_STRING gSvc;
 
 NTSYSAPI NTSTATUS NTAPI ZwCreateEvent(PHANDLE, ACCESS_MASK, POBJECT_ATTRIBUTES, EVENT_TYPE, BOOLEAN);
@@ -36,6 +43,7 @@ static VOID ULog(const char *Fmt, ...)
     char Buf[512]; int N, Hdr; va_list Ap;
     UNICODE_STRING Name; OBJECT_ATTRIBUTES Oa; IO_STATUS_BLOCK Iosb; HANDLE H;
     LARGE_INTEGER Now, Local; TIME_FIELDS Tf;
+    if (KeGetCurrentIrql() != PASSIVE_LEVEL) return;   /* ZwCreateFile/ZwWriteFile/ZwClose требуют PASSIVE_LEVEL */
     KeQuerySystemTime(&Now); ExSystemTimeToLocalTime(&Now, &Local); RtlTimeToTimeFields(&Local, &Tf);
     Hdr = _snprintf(Buf, sizeof(Buf), "%02u:%02u:%02u.%03u ", Tf.Hour, Tf.Minute, Tf.Second, Tf.Milliseconds);
     va_start(Ap, Fmt); N = _vsnprintf(Buf + Hdr, sizeof(Buf) - Hdr - 3, Fmt, Ap); va_end(Ap);
@@ -129,17 +137,81 @@ static ULONG RawToPct(ULONG R)
     for (P = 0; P < 100 && PctToRaw(P + 1) <= R; P++) ;
     return P;
 }
+
+/* GUID_CONSOLE_DISPLAY_STATE (0 off, 1 on, 2 dimmed) и GUID_MONITOR_POWER_ON (0/1) —
+   как в elishusb.c:51-52; callback POWER_SETTING_CALLBACK вызывается на PASSIVE_LEVEL. */
+static const GUID gGuidDisp = { 0x6fe69556, 0x704a, 0x47a0, { 0x8f, 0x24, 0xc2, 0x8d, 0x93, 0x6f, 0xda, 0x47 } };
+static const GUID gGuidMon  = { 0x02731015, 0x4510, 0x4526, { 0x99, 0xe6, 0xe5, 0xa1, 0x7e, 0xbd, 0x1a, 0xea } };
+
+static NTSTATUS PwrSettingCb(LPCGUID Setting, PVOID Value, ULONG Len, PVOID Ctx)
+{
+    ULONG Prev; int Msg = 0;                 /* 1 off ok, 2 off fail, 3 on ok, 4 on fail */
+    UNREFERENCED_PARAMETER(Setting); UNREFERENCED_PARAMETER(Ctx);
+    if (Value == NULL || Len < sizeof(ULONG)) return STATUS_SUCCESS;
+    KeWaitForSingleObject(&gLock, Executive, KernelMode, FALSE, NULL);
+    Prev = gCur;
+    if (*(PULONG)Value == 0) {                     /* display off */
+        if (!gDispOff) {
+            gDispOff = 1;
+            Msg = RawSet(0) ? 1 : 2;
+        }
+    } else {                                       /* on / dimmed */
+        if (gDispOff) {
+            gDispOff = 0;
+            if (gCur != 0xFFFFFFFF) Msg = RawSet(gCur) ? 3 : 4;
+        }
+    }
+    KeSetEvent(&gLock, 0, FALSE);
+    /* лог ПОСЛЕ снятия замка: ULog (Zw*) нельзя вызывать под gLock */
+    if (Msg == 1) ULog("display off -> подсветка 0 (было %u)", Prev);
+    else if (Msg == 2) ULog("display off: яркость 0 не записалась");
+    else if (Msg == 3) ULog("display on -> яркость %u", Prev);
+    else if (Msg == 4) ULog("display on: восстановление %u не прошло", Prev);
+    return STATUS_SUCCESS;
+}
+
+/* \Callback\PowerState (elishusb.c:73-82): Arg1 == PO_CB_SYSTEM_STATE_LOCK,
+   Arg2: 0 — система покидает S0, 1 — вернулась в S0.
+   ExNotifyCallback зовёт обработчик на IRQL до DISPATCH_LEVEL (wdm.h: CALLBACK_FUNCTION _IRQL_requires_same_,
+   ExNotifyCallback _IRQL_requires_max_(DISPATCH_LEVEL)) — здесь только KeSetEvent; яркость пишет Worker. */
+static VOID PsCb(PVOID Ctx, PVOID Arg1, PVOID Arg2)
+{
+    UNREFERENCED_PARAMETER(Ctx);
+    if ((ULONG_PTR)Arg1 == PO_CB_SYSTEM_STATE_LOCK && (ULONG_PTR)Arg2 == 1)
+        KeSetEvent(&gWake, 0, FALSE);
+}
 static VOID Ramp(ULONG To)
 {
-    LARGE_INTEGER W; int i; LONG From = (LONG)gCur;
-    if (gCur == 0xFFFFFFFF || gCur == To) { if (gCur != To && !RawSet(To)) ULog("запись яркости не прошла"); gCur = To; return; }
+    LARGE_INTEGER W; int i, Msg = 0; LONG From; ULONG Cur; BOOLEAN Forced = FALSE;
+    KeWaitForSingleObject(&gLock, Executive, KernelMode, FALSE, NULL);
+    if (gDispOff) { gDispOff = 0; Forced = TRUE; }  /* яркость просили при погашенной консоли: пользователь
+                                                       крутит яркость — значит экран включён, пишем в железо */
+    Cur = gCur;
+    if (Forced || Cur == 0xFFFFFFFF || Cur == To) {
+        if (Forced || Cur != To) Msg = RawSet(To) ? 1 : 2;
+        gCur = To;
+        KeSetEvent(&gLock, 0, FALSE);
+        if (Forced) ULog("ramp при gDispOff: экран считаем включённым, пишу %u", To);
+        if (Msg == 2) ULog("запись яркости не прошла");
+        return;
+    }
+    KeSetEvent(&gLock, 0, FALSE);
+    From = (LONG)Cur;
     W.QuadPart = -10 * 1000 * 15;
     for (i = 1; i <= 10; i++) {
         ULONG V = (ULONG)(From + ((LONG)To - From) * i / 10);
-        if (!RawSet(V)) { ULog("запись яркости не прошла (%u)", V); break; }
-        KeDelayExecutionThread(KernelMode, FALSE, &W);
+        BOOLEAN Ok = FALSE, Stop = FALSE;
+        KeWaitForSingleObject(&gLock, Executive, KernelMode, FALSE, NULL);
+        if (gDispOff) { Stop = TRUE; gCur = To; }   /* консоль погасла во время перехода: цель запомним */
+        else Ok = RawSet(V);
+        KeSetEvent(&gLock, 0, FALSE);
+        if (Stop) { ULog("ramp прерван display off, цель %u запомнена", To); return; }
+        if (!Ok) { ULog("запись яркости не прошла (%u)", V); break; }
+        KeDelayExecutionThread(KernelMode, FALSE, &W);   /* пауза БЕЗ замка — callback не ждёт весь ramp */
     }
+    KeWaitForSingleObject(&gLock, Executive, KernelMode, FALSE, NULL);
     gCur = To;
+    KeSetEvent(&gLock, 0, FALSE);
 }
 
 /* ---------------- реестр ---------------- */
@@ -161,7 +233,7 @@ static VOID Worker(PVOID Ctx)
 {
     OBJECT_ATTRIBUTES Oa; UNICODE_STRING K = RTL_CONSTANT_STRING(USER_KEY);
     HANDLE H = NULL, Ev = NULL; PKEVENT EvObj = NULL; IO_STATUS_BLOCK Iosb;
-    PVOID Wait[2]; NTSTATUS St; ULONG P;
+    PVOID Wait[3]; NTSTATUS St; ULONG P;
     UNREFERENCED_PARAMETER(Ctx);
     InitializeObjectAttributes(&Oa, &K, OBJ_KERNEL_HANDLE | OBJ_CASE_INSENSITIVE, NULL, NULL);
     if (!NT_SUCCESS(St = ZwCreateKey(&H, KEY_NOTIFY | KEY_QUERY_VALUE | KEY_SET_VALUE, &Oa, 0, NULL, 0, NULL))) { ULog("ключ SOFTWARE\\elish: %08x", St); goto out; }
@@ -174,15 +246,33 @@ static VOID Worker(PVOID Ctx)
     InitializeObjectAttributes(&Oa, NULL, OBJ_KERNEL_HANDLE, NULL, NULL);
     if (!NT_SUCCESS(ZwCreateEvent(&Ev, EVENT_ALL_ACCESS, &Oa, SynchronizationEvent, FALSE))) goto out;
     if (!NT_SUCCESS(ObReferenceObjectByHandle(Ev, EVENT_ALL_ACCESS, *ExEventObjectType, KernelMode, (PVOID *)&EvObj, NULL))) goto out;
-    Wait[0] = &gStop; Wait[1] = EvObj;
+    Wait[0] = &gStop; Wait[1] = EvObj; Wait[2] = &gWake;
     for (;;) {
         if (QueryDword(USER_KEY, L"Brightness", &P)) {
             ULONG R = PctToRaw(P);
-            if (R != gCur) { Ramp(R); ULog("яркость %u%% -> %u", P > 100 ? 100 : P, R); }
+            /* gDispOff в условии: событие реестра при погашенной консоли — признак включённого экрана
+               (страховка от «тёмного экрана навсегда»): Ramp снимет gDispOff и применит яркость */
+            if (R != gCur || gDispOff) { Ramp(R); ULog("яркость %u%% -> %u", P > 100 ? 100 : P, R); }
         }
         St = ZwNotifyChangeKey(H, Ev, NULL, NULL, &Iosb, REG_NOTIFY_CHANGE_LAST_SET, FALSE, NULL, 0, TRUE);
         if (!NT_SUCCESS(St)) { ULog("ZwNotifyChangeKey %08x", St); break; }
-        if (KeWaitForMultipleObjects(2, Wait, WaitAny, Executive, KernelMode, FALSE, NULL, NULL) == STATUS_WAIT_0) break;
+        for (;;) {
+            St = KeWaitForMultipleObjects(3, Wait, WaitAny, Executive, KernelMode, FALSE, NULL, NULL);
+            if (St == STATUS_WAIT_0) goto out;
+            if (St == STATUS_WAIT_1) break;                     /* реестр: перечитать и переармировать */
+            if (St == STATUS_WAIT_2) {                          /* \Callback\PowerState: вернулись в S0 */
+                int Msg = 0; ULONG Cur = 0;
+                KeWaitForSingleObject(&gLock, Executive, KernelMode, FALSE, NULL);
+                if (gDispOff) {
+                    gDispOff = 0;
+                    Cur = gCur;
+                    Msg = (Cur == 0xFFFFFFFF) ? 0 : (RawSet(Cur) ? 1 : 2);
+                }
+                KeSetEvent(&gLock, 0, FALSE);
+                if (Msg == 1) ULog("wake: яркость восстановлена %u", Cur);
+                else if (Msg == 2) ULog("wake: восстановление %u не прошло", Cur);
+            }
+        }
     }
 out:
     if (EvObj) ObDereferenceObject(EvObj);
@@ -200,6 +290,10 @@ static VOID Unmap(VOID)
 static VOID DriverUnload(PDRIVER_OBJECT Drv)
 {
     UNREFERENCED_PARAMETER(Drv);
+    if (gPwrReg1) { PoUnregisterPowerSettingCallback(gPwrReg1); gPwrReg1 = NULL; }
+    if (gPwrReg2) { PoUnregisterPowerSettingCallback(gPwrReg2); gPwrReg2 = NULL; }
+    if (gPsReg) { ExUnregisterCallback(gPsReg); gPsReg = NULL; }
+    if (gPsObj) { ObDereferenceObject(gPsObj); gPsObj = NULL; }
     if (gThread) {
         KeSetEvent(&gStop, 0, FALSE);
         KeWaitForSingleObject(gThread, Executive, KernelMode, FALSE, NULL);
@@ -222,7 +316,7 @@ NTSTATUS DriverEntry(PDRIVER_OBJECT Drv, PUNICODE_STRING Reg)
 
     Pa.QuadPart = (LONGLONG)(TLMM_S + 60 * 0x1000); gMapSda = MmMapIoSpaceEx(Pa, 0x1000, PAGE_READWRITE | PAGE_NOCACHE);
     Pa.QuadPart = (LONGLONG)(TLMM_S + 61 * 0x1000); gMapScl = MmMapIoSpaceEx(Pa, 0x1000, PAGE_READWRITE | PAGE_NOCACHE);
-    if (!gMapSda || !gMapScl) { ULog("не отобразил TLMM"); Unmap(); return STATUS_INSUFFICIENT_RESOURCES; }
+    if (!gMapSda || !gMapScl) { ULog("не отобразил TLMM"); DriverUnload(Drv); return STATUS_INSUFFICIENT_RESOURCES; }
     gSda = (volatile ULONG *)gMapSda; gScl = (volatile ULONG *)gMapScl;
     gSvSda = gSda[0]; gSvScl = gScl[0];
     ULog("старт, mode %u; gpio60 cfg %08x io %08x, gpio61 cfg %08x io %08x", Mode, gSvSda, gSda[1], gSvScl, gScl[1]);
@@ -233,13 +327,29 @@ NTSTATUS DriverEntry(PDRIVER_OBJECT Drv, PUNICODE_STRING Reg)
         else n += _snprintf(L + n, sizeof(L) - n, " --");
     }
     ULog("%s", L);
-    if (!RawGet(&gCur)) { ULog("KTZ8866 не отвечает — ничего не пишу"); Unmap(); return STATUS_DEVICE_DOES_NOT_EXIST; }
+    if (!RawGet(&gCur)) { ULog("KTZ8866 не отвечает — ничего не пишу"); DriverUnload(Drv); return STATUS_DEVICE_DOES_NOT_EXIST; }
     ULog("текущая яркость %u (%u%%)", gCur, RawToPct(gCur));
-    if (Mode == 1) { Unmap(); return STATUS_UNSUCCESSFUL; }   /* только чтение: не остаёмся в памяти */
+    if (Mode == 1) { DriverUnload(Drv); return STATUS_UNSUCCESSFUL; }   /* только чтение: не остаёмся в памяти */
+
+    KeInitializeEvent(&gLock, SynchronizationEvent, TRUE);   /* TRUE = замок свободен */
+    KeInitializeEvent(&gWake, SynchronizationEvent, FALSE);
+    if (!NT_SUCCESS(St = PoRegisterPowerSettingCallback(NULL, &gGuidDisp, PwrSettingCb, NULL, &gPwrReg1)))
+        ULog("PoRegister(disp) %08x", St);
+    if (!NT_SUCCESS(St = PoRegisterPowerSettingCallback(NULL, &gGuidMon, PwrSettingCb, NULL, &gPwrReg2)))
+        ULog("PoRegister(mon) %08x", St);
+    {
+        OBJECT_ATTRIBUTES Oa;
+        UNICODE_STRING Cn = RTL_CONSTANT_STRING(L"\\Callback\\PowerState");
+        InitializeObjectAttributes(&Oa, &Cn, OBJ_CASE_INSENSITIVE | OBJ_PERMANENT, NULL, NULL);
+        if (NT_SUCCESS(ExCreateCallback(&gPsObj, &Oa, FALSE, TRUE)))
+            gPsReg = ExRegisterCallback(gPsObj, PsCb, NULL);
+        if (!gPsReg) ULog("ExRegisterCallback(PowerState) не зарегистрировался");
+    }
 
     KeInitializeEvent(&gStop, NotificationEvent, FALSE);
     St = PsCreateSystemThread(&Th, THREAD_ALL_ACCESS, NULL, NULL, NULL, Worker, NULL);
-    if (!NT_SUCCESS(St)) { Unmap(); return St; }
+    /* при ошибке DriverEntry DriverUnload не вызовется: callback'и уже зарегистрированы — снимаем сами */
+    if (!NT_SUCCESS(St)) { ULog("PsCreateSystemThread %08x", St); DriverUnload(Drv); return St; }
     ObReferenceObjectByHandle(Th, THREAD_ALL_ACCESS, *PsThreadType, KernelMode, (PVOID *)&gThread, NULL);
     ZwClose(Th);
     return STATUS_SUCCESS;
```
