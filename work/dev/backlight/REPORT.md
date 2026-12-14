# REPORT.md — backlight (elishbl): подписка на события питания

**Задача:** применить патч из `C:\elish-pc\work\mimo\backlight.report.md` (раздел «## 3. Минимальный патч») к копии elishbl, собрать без подписи.
**Песочница:** `C:\elish-pc\work\dev\backlight\`. Оригинал `C:\elish-pc\data\share\src\elishbl\` не тронут.

---

## 1. Что изменилось

Файл: `elishbl/elishbl.c` (копия). Патч из отчёта mimo применён **без отклонений** — все 5 hunks легли точно.

| # | Где | Что |
|---|-----|-----|
| 1 | Строка 27-29 (глобалы) | +`FAST_MUTEX gLock`, +`volatile LONG gDispOff`, +`PVOID gPwrReg1, gPwrReg2` |
| 2 | Строка 135-162 (перед Ramp) | +GUID_CONSOLE_DISPLAY_STATE, +GUID_MONITOR_POWER_ON, +`PwrSettingCb()` — callback: display off → `RawSet(0)` + запоминание gCur; display on → `RawSet(gCur)`; dimmed = on |
| 3 | Строка 165-180 (Ramp) | Обёрнут в `ExAcquireFastMutex(&gLock)` / `ExReleaseFastMutex`; при `gDispOff` — только обновление цели без записи в железо |
| 4 | Строка 275-282 (DriverEntry) | `ExInitializeFastMutex` + `PoRegisterPowerSettingCallback` на оба GUID (NULL device object, как в elishusb.c:284) |
| 5 | Строка 239-240 (DriverUnload) | `PoUnregisterPowerSettingCallback` для обоих handle'ей (до остановки Worker) |

Файл: `elishbl/build-nosign.sh` — копия `build.sh`:
- Удалён шаг `osslsigncode` (строки 19-21 оригинала) и `ls $OUT/elishbl.sys`
- `OUT` захардкожен на `/mnt/c/elish-pc/work/dev/backlight/out` (вместо `~/elishbl-out`)
- Исходник `elishbl.c` берётся из песочницы (`cd "$(dirname "$0")"`)
- Добавлен `ls -la $OUT/elishbl.unsigned.sys`

Все hunks патча из отчёта mimo совпали с текстом оригинала — **подгонка не потребовалась**.

---

## 2. Unified diff (оригинал → копия)

```diff
--- /mnt/c/elish-pc/data/share/src/elishbl/elishbl.c	2026-11-01 11:50:42.000000000 +0400
+++ /mnt/c/elish-pc/work/dev/backlight/elishbl/elishbl.c	2026-11-05 00:59:24.868160500 +0400
@@ -24,6 +24,9 @@
 static PETHREAD gThread;
 static KEVENT  gStop;
 static ULONG   gCur = 0xFFFFFFFF;
+static FAST_MUTEX gLock;          /* сериализация Ramp / power-callback */
+static volatile LONG gDispOff;    /* !=0: консоль погашена — в железо яркость не пишем */
+static PVOID   gPwrReg1, gPwrReg2;
 static UNICODE_STRING gSvc;
 
 NTSYSAPI NTSTATUS NTAPI ZwCreateEvent(PHANDLE, ACCESS_MASK, POBJECT_ATTRIBUTES, EVENT_TYPE, BOOLEAN);
@@ -129,10 +132,42 @@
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
+    UNREFERENCED_PARAMETER(Setting); UNREFERENCED_PARAMETER(Ctx);
+    if (Value == NULL || Len < sizeof(ULONG)) return STATUS_SUCCESS;
+    ExAcquireFastMutex(&gLock);
+    if (*(PULONG)Value == 0) {                     /* display off */
+        if (!gDispOff) {
+            gDispOff = 1;
+            if (!RawSet(0)) ULog("display off: яркость 0 не записалась");
+            else ULog("display off -> подсветка 0 (было %u)", gCur);
+        }
+    } else {                                       /* on / dimmed */
+        if (gDispOff) {
+            gDispOff = 0;
+            if (gCur != 0xFFFFFFFF) {
+                if (!RawSet(gCur)) ULog("display on: восстановление %u не прошло", gCur);
+                else ULog("display on -> яркость %u", gCur);
+            }
+        }
+    }
+    ExReleaseFastMutex(&gLock);
+    return STATUS_SUCCESS;
+}
 static VOID Ramp(ULONG To)
 {
-    LARGE_INTEGER W; int i; LONG From = (LONG)gCur;
-    if (gCur == 0xFFFFFFFF || gCur == To) { if (gCur != To && !RawSet(To)) ULog("запись яркости не прошла"); gCur = To; return; }
+    LARGE_INTEGER W; int i; LONG From;
+    ExAcquireFastMutex(&gLock);
+    if (gDispOff) { gCur = To; ExReleaseFastMutex(&gLock); return; }  /* экран выключен: цель запомним */
+    From = (LONG)gCur;
+    if (gCur == 0xFFFFFFFF || gCur == To) { if (gCur != To && !RawSet(To)) ULog("запись яркости не прошла"); gCur = To; ExReleaseFastMutex(&gLock); return; }
     W.QuadPart = -10 * 1000 * 15;
     for (i = 1; i <= 10; i++) {
         ULONG V = (ULONG)(From + ((LONG)To - From) * i / 10);
@@ -140,6 +175,7 @@
         KeDelayExecutionThread(KernelMode, FALSE, &W);
     }
     gCur = To;
+    ExReleaseFastMutex(&gLock);
 }
 
 /* ---------------- реестр ---------------- */
@@ -200,6 +236,8 @@
 static VOID DriverUnload(PDRIVER_OBJECT Drv)
 {
     UNREFERENCED_PARAMETER(Drv);
+    if (gPwrReg1) { PoUnregisterPowerSettingCallback(gPwrReg1); gPwrReg1 = NULL; }
+    if (gPwrReg2) { PoUnregisterPowerSettingCallback(gPwrReg2); gPwrReg2 = NULL; }
     if (gThread) {
         KeSetEvent(&gStop, 0, FALSE);
         KeWaitForSingleObject(gThread, Executive, KernelMode, FALSE, NULL);
@@ -237,6 +275,12 @@
     ULog("текущая яркость %u (%u%%)", gCur, RawToPct(gCur));
     if (Mode == 1) { Unmap(); return STATUS_UNSUCCESSFUL; }   /* только чтение: не остаёмся в памяти */
 
+    ExInitializeFastMutex(&gLock);
+    if (!NT_SUCCESS(St = PoRegisterPowerSettingCallback(NULL, &gGuidDisp, PwrSettingCb, NULL, &gPwrReg1)))
+        ULog("PoRegister(disp) %08x", St);
+    if (!NT_SUCCESS(St = PoRegisterPowerSettingCallback(NULL, &gGuidMon, PwrSettingCb, NULL, &gPwrReg2)))
+        ULog("PoRegister(mon) %08x", St);
+
     KeInitializeEvent(&gStop, NotificationEvent, FALSE);
     St = PsCreateSystemThread(&Th, THREAD_ALL_ACCESS, NULL, NULL, NULL, Worker, NULL);
     if (!NT_SUCCESS(St)) { Unmap(); return St; }
```

---

## 3. Сборка

**Команда:** `wsl -d Ubuntu-24.04 bash /mnt/c/elish-pc/work/dev/backlight/elishbl/build-nosign.sh`
**Результат:** успешно, exit code 0.

**Выходные файлы** (`C:\elish-pc\work\dev\backlight\out\`):
| Файл | Размер |
|------|--------|
| `elishbl.unsigned.sys` | **11264 байт** |
| `elishbl.obj` | 20048 байт |
| `elishbl.map` | 9900 байт |

**SHA1 `elishbl.unsigned.sys`:** `81D71AF17DF11B977D506431EEE96E5EFD304E62`

**Предупреждения компилятора:** 17 штук, **все из заголовков WDK** (arm64_neon.h — `__declspec(intrin_type)` not supported ×5, wdm.h — microsoft-enum-forward-reference / visibility ×4, ntddk.h — no_init_all / visibility / unused-but-set-variable ×8). Из `elishbl.c` — **0 предупреждений, 0 ошибок**. Предупреждения стандартные для clang-cl + WDK 10.0.28000, были и до патча.

---

## 4. Как проверить на планшете

(по отчёту mimo; координатор выполняет самостоятельно)

1. **Первый запуск — под kd** (правило 3). Замена .sys: rename старого + grant на папку (правило 6), затем `sc stop elishbl` / `sc start elishbl` (драйвер выгружаемый, DriverUnload есть).
2. **Проверить регистрацию callback'ов:** в `%SystemRoot%\elishbl.log` НЕ должно быть строк `PoRegister(disp) %08x` / `PoRegister(mon) %08x` (их появление = callback не зарегистрирован).
3. **Тест гашения:** `powercfg /change standby-timeout-ac 1` → вход в сон. Ожидание: подсветка гаснет; в логе строка `display off -> подсветка 0 (было N)`. Выход из сна: подсветка восстанавливается; в логе `display on -> яркость N`. Значение `HKLM\SOFTWARE\elish\Brightness` не менялось.
4. **Регресс:** ползунок «Яркость» (brightness.ps1) работает как раньше. При желании — `Services\elishbl\Mode=1` для дампа регистров KTZ8866 (0x00–0x15) в лог.
5. **Откат:** `sc stop/start` с прежним `.sys.old`. При debug on без kd — ребут (правило 5).

---

## 5. Риски

- **HYPOTHESIS:** при Modern Standby Windows пришлёт `GUID_CONSOLE_DISPLAY_STATE=0`. Если не придёт — подсветка не погаснет. Запасной канал: `GUID_MONITOR_POWER_ON` (подписан оба) и/или `\Callback\PowerState` (elishusb.c:75-82) — но это уже не минимальный патч.
- **FACT:** `PoRegisterPowerSettingCallback(NULL, ...)` — без девобъекта (не-PnP драйвер). Прецедент: elishusb.c:284, задеплоен и работает (docs/POWER-PLAN-2026-11-04.md:46).
- **FACT:** мьютекс `FAST_MUTEX` удерживается во всём `Ramp` (до ~150 мс при плавном переходе). Callback подождёт — это корректно, но callback на время ramp'а блокируется. На практике 150 мс — приемлемо.
- **FACT:** `KeDelayExecutionThread` при `ExAcquireFastMutex` (IRQL=APC_LEVEL) — документально допустимо (IRQL <= APC_LEVEL), но APC-доставка заблокирована на время сна в цикле ramp'а. Короткие интервалы (15 мс × 10), допустимо.
- **HYPOTHESIS:** если `RawSet(0)` не полностью гасит подсветку (утечка/остаточная яркость), может потребоваться управление рег. 0x09 (enable) — но битовая карта неизвестна (см. отчёт mimo п.1). Это уже за рамками минимального патча.
