# REPORT.md — fixes (elish-dev): патчи 1–6 из fixes.report.md

Песочница: `C:\elish-pc\work\dev\fixes\`. Оригиналы в `data\share\src\*` и `data\xe\elish-gpu\*` **не изменялись**
(все правки — только по путям песочницы; FACT — по журналу инструмента). Планшет не трогался, ничего не подписывалось.

Состав песочницы:
- `elishbat\`, `nvtbb-wdt\`, `elishlink\`, `elishusb\` — копии исходников + добавленные `build-nosign.sh`;
- `scripts\` — 4 скрипта деплоя (6а–6г);
- `out\<драйвер>\` — собранные неподписанные бинарники;
- `diffs\*.diff` — unified diff каждого изменённого файла против оригинала (дублируются ниже).

Сборка: WSL Ubuntu-24.04, `wsl -d Ubuntu-24.04 bash /mnt/c/elish-pc/work/dev/fixes/<каталог>/build-nosign.sh`
(clang-cl + lld-link, WDK/SDK 10.0.28000, как в исходных build.sh, **без** osslsigncode).

## Сводка сборок

| Выход (unsigned) | sha1 | Размер | Заменяет в `data\xe\elish-power\out\` | sha1 текущего |
|---|---|---|---|---|
| `out\elishbat\elishbat.unsigned.sys` | `FB60D181CC12E007DD26148454415395983B013B` | 11776 | `elishbat-pwr.sys` | `40C08746440C321602C58970516AF17A6A3E34E9` |
| `out\nvtbb-wdt\nvtbb-d0fix.unsigned.sys` | `1A0091EE14BA0ADF949EE8784B63D5AEF0BCA46C` | 331264 | `nvtbb-d0.sys` | `8C7BB7A576138A9C28A8E28517B745E1EB764319` |
| `out\elishlink\elishlink.unsigned.exe` | `9FE35DFFFED1DD8B07630B2AA199F55257471AB7` | 20480 | `elishlink.exe` | `7D5D050264D912A1C2AEEC5963A0DEDC52D8150F` |
| `out\elishusb\elishusb.unsigned.sys` | `A1B72D9AFC645820118481A4C7276B8A56C5C61F` | 8192 | `elishusb.sys` | `8658C5294A17FBE20F40BAE780A85E876AAF4219` |

FACT: sha1 текущих `nvtbb-d0.sys` (8c7bb7a5) и `elishusb.sys` (8658c529) совпадают с POWER-PLAN/CLAUDE.md — сравнивались
с теми самыми эталонами. Все выходы **неподписанные** — подпись делает координатор.

## Проверка IRQL (по каждому патчу)

Общее правило задания: ни файлового лога (ZwCreateFile/ZwWriteFile), ни Zw* под FAST_MUTEX/спинлоком (прецедент —
зависание elishbl). Проверено по каждому патчу:

- **п.1 (elishbat):** `GuardSet` (ZwOpenKey/ZwSetValueKey/ZwFlushKey/ZwClose) вызывается из `PollWork` (work item,
  PASSIVE) **после** возврата `Refresh` — мьютекс `E->Lock` уже отпущен. Внутри `Refresh` под FAST_MUTEX только
  `ReadCell`/`ReadWord` (бит-бангинг I2C + KeStallExecutionProcessor) и `SpmiRead` (MMIO) — Zw* и логов там нет.
  Файлового лога в elishbat нет вовсе. **Нарушений нет.**
- **п.2 (gMmioOff):** проверки флага — чтения `volatile LONG`, допустимы на любом IRQL. Ранние `return` в
  `PinOut`/`Bb*`/`NvtWriteRaw`/`NvtReadRaw` не пропускают `ATOMIC_END` (он в вызывающих `NvtWriteRaw`/`NvtReadRaw`
  после тела цикла — при раннем return из тела цикла вызывающий всё равно дойдёт до `ATOMIC_END`; в
  `NvtWriteRaw`/`NvtReadRaw` ранний return стоит **до** `ATOMIC_BEGIN`). `NvtLog` (Zw*) не вызывается внутри
  `ATOMIC_*` и сам гейтится на PASSIVE (`nvtbb.c:110`). FAST_MUTEX/спинлоков в драйвере нет. **Нарушений нет.**
- **п.3 (TimerRes):** `ExSetTimerResolution` вызывается только из `NvtTimerResOn/Off`, точки вызова — поток опроса
  (PASSIVE, вне ATOMIC), `NvtWaitTick` (PASSIVE), `EvtD0Exit` (PASSIVE). CAS исключает двойные вызовы. Локов нет.
  **Нарушений нет.**
- **п.4 (elishlink):** user-mode .exe — IRQL неприменим. `DiagEnabled` (реестр) и `TerminateProcess` — обычные Win32.
- **п.5а (elishusb):** `MmUnmapIoSpace` в пути ошибки `DriverEntry` (PASSIVE). `ULog` вызывается до unmap, тоже
  PASSIVE (свой гейт на IRQL есть, `elishusb.c:97`). **Нарушений нет.**
- **п.6 (скрипты):** user-mode PowerShell — неприменимо.

---

# 1. elishbat.c — Guard: «3 подряд успешных»

Статус: **исправлено, применено как в отчёте** (hunk'и легли без подгонок). Файл: `elishbat\elishbat.c`.

```diff
--- a/data/share/src/elishbat/elishbat.c
+++ b/work/dev/fixes/elishbat/elishbat.c
@@ -57,7 +57,8 @@
 DRIVER_INITIALIZE DriverEntry;
 static UNICODE_STRING gReg;
 
-/* Защита от цикла падений: Guard=1 пишется до запуска железа и снимается после 3 удачных опросов.
+/* Защита от цикла падений: Guard=1 пишется до запуска железа и снимается после 3 ПОДРЯД удачных опросов
+   (удачный = Refresh реально прочитал обе ячейки в этом цикле, Cell[0].Ok && Cell[1].Ok; неудача сбрасывает счётчик).
    Если при старте Guard уже 1 — прошлый запуск уронил систему, устройство не стартует (сброс: Guard=0). */
 static ULONG GuardGet(VOID)
 {
@@ -182,7 +183,7 @@
 }
 
 /* ---------------- опрос ---------------- */
-static VOID ReadCell(BUS *B, CELL *C)
+static BOOLEAN ReadCell(BUS *B, CELL *C)
 {
     USHORT V;
     CELL N = *C;
@@ -196,24 +197,30 @@
     Ok &= ReadWord(B, 0x06, &N.Temp);
     if (!C->Ok || !C->Dc) { if (ReadWord(B, 0x3C, &V)) N.Dc = V; }
     if (ReadWord(B, 0x2A, &V)) N.Cycles = V;
-    if (Ok && N.Soc <= 100 && N.Mv > 2500 && N.Mv < 5000 && N.Fcc) { N.Ok = TRUE; N.Fail = 0; *C = N; }
-    else if (++C->Fail >= 4) C->Ok = FALSE;   /* разовый сбой шины — держим прошлые значения */
+    if (Ok && N.Soc <= 100 && N.Mv > 2500 && N.Mv < 5000 && N.Fcc) { N.Ok = TRUE; N.Fail = 0; *C = N; return TRUE; }
+    if (++C->Fail >= 4) C->Ok = FALSE;   /* разовый сбой шины — держим прошлые значения */
+    return FALSE;
 }
-static VOID Refresh(PEXT E, BOOLEAN Force)
+static BOOLEAN Refresh(PEXT E, BOOLEAN Force)
 {
     LARGE_INTEGER Now;
     ULONG V;
+    BOOLEAN Ok0, Ok1;
     Now.QuadPart = (LONGLONG)KeQueryInterruptTime();   /* не системное время: NTP его двигает */
-    if (!Force && E->DispOff && E->Stamp.QuadPart) return;   /* дисплей выключен — отдаём кэш */
+    if (!Force && E->DispOff && E->Stamp.QuadPart) return E->Cell[0].Ok && E->Cell[1].Ok;   /* дисплей выключен — отдаём кэш */
     ExAcquireFastMutex(&E->Lock);
     if (Force || Now.QuadPart - E->Stamp.QuadPart > 2 * 10000000LL) {
-        ReadCell(&E->Bus[0], &E->Cell[0]);
-        ReadCell(&E->Bus[1], &E->Cell[1]);
+        Ok0 = ReadCell(&E->Bus[0], &E->Cell[0]);
+        Ok1 = ReadCell(&E->Bus[1], &E->Cell[1]);
         if (!SpmiRead(E, E->ApidUsb, 0x10, &V)) E->Online = (V & 0x10) != 0;
         if (!SpmiRead(E, E->ApidChg, 0x06, &V)) E->ChgState = V & 7;
         E->Stamp = Now;
+    } else {
+        Ok0 = E->Cell[0].Ok;
+        Ok1 = E->Cell[1].Ok;
     }
     ExReleaseFastMutex(&E->Lock);
+    return Ok0 && Ok1;
 }
 static ULONG MwH(ULONG MaH) { return MaH * NOMINAL_MV / 1000; }
 
@@ -335,10 +342,13 @@
     ULONG D, F, R, Mv, T, Cy, S;
     LONG Mw, Amw;
     UNREFERENCED_PARAMETER(Dev);
-    Refresh(E, TRUE);
+    if (Refresh(E, TRUE) && E->Cell[0].Ok && E->Cell[1].Ok) {
+        if (E->GoodPolls < 3 && ++E->GoodPolls == 3) GuardSet(0);
+    } else {
+        E->GoodPolls = 0;   /* неудача — серия обнуляется */
+    }
     Totals(E, &D, &F, &R, &Mv, &Mw, &Amw, &T, &Cy);
     S = PowerState(E, Mw, R, F);
-    if (E->GoodPolls < 3 && ++E->GoodPolls == 3) GuardSet(0);
     if (E->Class && (S != E->LastState || (F && (R * 100 / F) != E->LastCap))) {
```

Полный diff: `diffs\elishbat.c.diff`.

**Сборка:** `out\elishbat\elishbat.unsigned.sys`, sha1 `FB60D181CC12E007DD26148454415395983B013B`, 11776 байт.
Warnings: 17, **все из заголовков WDK** (arm64_neon.h / wdm.h / ntddk.h), из elishbat.c — ноль.

**Проверка на планшете:** в ключе устройства (`gReg`) значение `Guard`: после старта 1 → через ~30–45 с (3 опроса × 15 с)
становится 0. Эксперимент с мёртвой шиной (отключённый I2C): Guard остаётся 1 и не снимается (раньше снимался через
3 опроса). Поведение батареи/уведомлений без изменений.

**Риски:**
- FACT (из fixes.report.md): критерий «обеих ячеек» выбран буквально по заданию. Если одна ячейка мертва **постоянно**,
  `GoodPolls` не дойдёт до 3 → Guard останется 1 → **следующая загрузка не стартует батарею** (`Start` →
  `STATUS_DEVICE_CONFIGURATION_ERROR`). Смягчение — одна строка: `Refresh(...) && (E->Cell[0].Ok || E->Cell[1].Ok)`.
  Ручной откат: `Guard=0` в ключе устройства. Решение за координатором.
- Гонки/IRQL: без изменений (см. выше). `GoodPolls` трогает только поток опроса (сериализован `WorkBusy`).

---

# 2 + 3. nvtbb-wdt — флаг «MMIO запрещён» + повторное ожидание в D0Exit; ExSetTimerResolution (CAS + idle/D0Exit)

Статус: **исправлено, применено как в отчёте** (п.3 поверх п.2; все hunks легли без подгонок).
Файл: `nvtbb-wdt\nvtbb.c`. Сборка с флагами `out\nvtbb-d0.sys`: `-DNVT_RELEASE -DNVT_FIX_D0`
(FACT: POWER-PLAN-2026-11-04.md:49).

```diff
--- a/data/share/src/nvtbb-wdt/nvtbb.c
+++ b/work/dev/fixes/nvtbb-wdt/nvtbb.c
@@ -186,6 +186,7 @@
 static volatile ULONG *gTlmm;   /* VA GPIO8 ctl; шаг 0x1000 байт на пин */
 static BOOLEAN         gMosi;   /* текущий уровень MOSI */
 static BOOLEAN         gSlow;   /* запасной медленный режим (обратное чтение после каждой записи) */
+static volatile LONG   gMmioOff; /* 1 = D0Exit: MMIO/SPI запрещён — примитивы не трогают железо */
 
 #define PIN_CTL(n) ((PULONG)(gTlmm + ((n) - 8) * 0x400))
 #define PIN_IO(n)  ((PULONG)(gTlmm + ((n) - 8) * 0x400 + 1))
@@ -193,6 +194,7 @@
 static __forceinline VOID
 PinOut(ULONG Pin, BOOLEAN High)
 {
+    if (gMmioOff) return;
     WRITE_REGISTER_ULONG(PIN_IO(Pin), High ? 2 : 0);
     (VOID)READ_REGISTER_ULONG(PIN_IO(Pin));
 }
@@ -200,6 +202,7 @@
 static VOID
 BbSetup(VOID)
 {
+    if (gMmioOff) return;
     /* выходы: func 0, 2 мА, без подтяжки, OE (bit9); MISO: вход с подтяжкой вниз */
     PinOut(PIN_CS, TRUE);
     PinOut(PIN_CLK, FALSE);
@@ -217,6 +220,7 @@
 {
     ULONG n;
 
+    if (gMmioOff) return;
     PinOut(PIN_CS, TRUE);
     for (n = PIN_MISO; n <= PIN_CS; n++) {
         WRITE_REGISTER_ULONG(PIN_CTL(n), (1 << 2) | (2 << 6));
@@ -232,6 +236,7 @@
 static __forceinline VOID
 BbMosi(BOOLEAN High)
 {
+    if (gMmioOff) return;
     if (High != gMosi) {
         WRITE_REGISTER_ULONG(PIN_IO(PIN_MOSI), High ? 2 : 0);
         gMosi = High;
@@ -245,6 +250,7 @@
     UCHAR In = 0;
 
     for (b = 0; b < 8; b++) {
+        if (gMmioOff) return 0;
         PinOut(PIN_MOSI, (Out & (0x80 >> b)) != 0);
         PinOut(PIN_CLK, TRUE);
         In = (UCHAR)((In << 1) | (READ_REGISTER_ULONG(PIN_IO(PIN_MISO)) & 1));
@@ -266,6 +272,7 @@
     }
 
     for (b = 0; b < 8; b++) {
+        if (gMmioOff) return 0;
         BbMosi((Out & (0x80 >> b)) != 0);
         In = (UCHAR)((In << 1) | (READ_REGISTER_ULONG(PIN_IO(PIN_MISO)) & 1));
         WRITE_REGISTER_ULONG(PIN_IO(PIN_CLK), 2);
@@ -286,6 +293,7 @@
     }
 
     for (b = 0; b < 8; b++) {
+        if (gMmioOff) return;
         BbMosi((Out & (0x80 >> b)) != 0);
         WRITE_REGISTER_ULONG(PIN_IO(PIN_CLK), 2);
         WRITE_REGISTER_ULONG(PIN_IO(PIN_CLK), 0);
@@ -296,6 +304,7 @@
 NvtWriteRaw(UCHAR First, const UCHAR *Data, ULONG Len)
 {
     ULONG i;
+    if (gMmioOff) return;
     ATOMIC_BEGIN();
 
     PinOut(PIN_CS, FALSE);
@@ -312,6 +321,7 @@
 NvtReadRaw(UCHAR Addr, UCHAR *Out, ULONG Len)
 {
     ULONG i;
+    if (gMmioOff) return;
     ATOMIC_BEGIN();
 
     PinOut(PIN_CS, FALSE);
@@ -385,6 +395,7 @@
     NvtWriteAddr(NVT_ENG_RST_ADDR, 0x5A);
     SleepMs(10);
     for (Retry = 0; Retry < 5; Retry++) {
+        if (gMmioOff) return FALSE;
         NvtBootloaderReset();
         NvtReadAt(NVT_CHIP_VER_TRIM_ADDR, Id, 6);
         NvtLog("chip ver trim: %02x %02x %02x %02x %02x %02x\r\n", Id[0], Id[1], Id[2], Id[3], Id[4], Id[5]);
@@ -479,6 +490,7 @@
     UCHAR B[8];
     ULONG List, Sram, Bin, Left, Len, i;
 
+    if (gMmioOff) return FALSE;
     NvtBootloaderReset();
     SetBldCrcBank(ILM_DES_ADDR, gMap[0].SramAddr, ILM_LENGTH_ADDR, gMap[0].Size, G_ILM_CHECKSUM_ADDR, gMap[0].Crc);
     SetBldCrcBank(DLM_DES_ADDR, gMap[1].SramAddr, DLM_LENGTH_ADDR, gMap[1].Size, G_DLM_CHECKSUM_ADDR, gMap[1].Crc);
@@ -511,6 +523,7 @@
     }
 
     for (i = 0; i < 200; i++) {
+        if (gMmioOff) return FALSE;
         NvtReadAt(SPI_DMA_TX_INFO, B, 1);
         if (B[0] == 0) {
             break;
@@ -533,6 +546,7 @@
 
     NvtSetPage(EVENT_BUF_ADDR | EVENT_MAP_RESET_COMPLETE);
     for (i = 0; i <= 50; i++) {
+        if (gMmioOff) return FALSE;
         NvtReadRaw(EVENT_MAP_RESET_COMPLETE, B, 5);
         if (B[0] >= RESET_STATE_INIT && B[0] <= RESET_STATE_MAX) {
             NvtLog("fw reset state %02x after %u0 ms\r\n", B[0], i);
@@ -600,11 +614,11 @@
     PVOID     Thread;
     KEVENT    StopEvent;
     PVOID     TlmmVa;
+    volatile LONG TimerRes;    /* 1 = ExSetTimerResolution(10000,TRUE) выставлен; парность On/Off через Interlocked* */
 #ifdef NVT_FIX_D0
     KEVENT    PauseEvent;     /* notification: D0Exit установил, поток должен припарковаться */
     KEVENT    ResumeEvent;    /* notification: D0Entry установил */
     KEVENT    ParkedEvent;    /* notification: поток припарковался */
-    BOOLEAN   TimerRes;       /* ExSetTimerResolution(10000,TRUE) выставлен потоком */
 #endif
 } DEVICE_CONTEXT, *PDEVICE_CONTEXT;
 
@@ -729,6 +743,7 @@
 {
     UCHAR T[8], R[2], V[2];
 
+    if (gMmioOff) return;
     NvtReadAt(NVT_CHIP_VER_TRIM_ADDR, T, 6);
     NvtReadAt(EVENT_BUF_ADDR | EVENT_MAP_RESET_COMPLETE, R, 1);
     NvtReadAt(EVENT_BUF_ADDR | EVENT_MAP_FWINFO, V, 2);
@@ -740,6 +755,24 @@
            T[0], T[1], T[2], T[3], T[4], T[5], R[0], V[0], V[1]);
 }
 
+/* ExSetTimerResolution — глобальный счётчик запросов: каждому (10000,TRUE) ровно один (0,FALSE).
+   CAS-флаг делает парность конструктивной (кто бы ни вызвал — On/Off ровно по одному разу). */
+static VOID
+NvtTimerResOn(PDEVICE_CONTEXT Ctx)
+{
+    if (InterlockedCompareExchange(&Ctx->TimerRes, 1, 0) == 0) {
+        ExSetTimerResolution(10000, TRUE);
+    }
+}
+
+static VOID
+NvtTimerResOff(PDEVICE_CONTEXT Ctx)
+{
+    if (InterlockedCompareExchange(&Ctx->TimerRes, 0, 1) == 1) {
+        ExSetTimerResolution(0, FALSE);
+    }
+}
+
 #ifdef NVT_FIX_D0
 /* Ожидание следующего витка опроса. TRUE = продолжать, FALSE = остановка. В паузе (D0Exit) таймер ядра отпущен,
    поток спит без таймаута и не трогает SPI. */
@@ -758,10 +791,7 @@
         return FALSE;
     }
     /* пауза */
-    if (Ctx->TimerRes) {
-        ExSetTimerResolution(0, FALSE);
-        Ctx->TimerRes = FALSE;
-    }
+    NvtTimerResOff(Ctx);
     NvtLog("d0: poll parked\r\n");
     KeSetEvent(&Ctx->ParkedEvent, IO_NO_INCREMENT, FALSE);
     Obj[1] = &Ctx->ResumeEvent;
@@ -769,8 +799,10 @@
     if (St == STATUS_WAIT_0) {
         return FALSE;
     }
-    ExSetTimerResolution(10000, TRUE);
-    Ctx->TimerRes = TRUE;
+    if (Timeout->QuadPart == -80000) {   /* активный темп (8 мс): 1 мс снова нужен; idle включится в витке */
+        NvtTimerResOn(Ctx);
+    }
+    BbSetup();   /* транзакция могла быть прервана посреди байта: CS/пины в известное состояние */
     NvtLog("d0: poll resumed\r\n");
     return TRUE;
 }
@@ -866,10 +898,7 @@
            (B[4] << 8) | B[5], (B[6] << 8) | B[7]);
     NvtDiag("after fw");
 
-    ExSetTimerResolution(10000, TRUE);
-#ifdef NVT_FIX_D0
-    Ctx->TimerRes = TRUE;
-#endif
+    NvtTimerResOn(Ctx);
     Timeout.QuadPart = -80000;   /* 8 мс */
 #ifdef NVT_WDT_STATS
     StartMs = KeQueryPerformanceCounter(NULL).QuadPart * 1000 / Freq.QuadPart;
@@ -897,9 +926,11 @@
         /* темп следующего ожидания; решение на входе витка, чтобы работало и на «мусорных» кадрах (continue) */
         if (WdtRun == 0 && NowMs - LastActiveMs >= NVT_IDLE_AFTER_MS) {
             Timeout.QuadPart = -(LONGLONG)NVT_IDLE_POLL_MS * 10000;
+            NvtTimerResOff(Ctx);   /* 60 мс квантуется и так: 1 мс в простое держит DRIPS=0 */
             SlowPolls++;
         } else {
             Timeout.QuadPart = -80000;
+            NvtTimerResOn(Ctx);    /* активность —1 мс снова нужен опросу */
         }
 #endif
         /* статистика: каждые ~2 с первые 2 минуты, потом каждые ~20 с */
@@ -918,6 +949,7 @@
            перезаливаем. Постоянный «мусор» до первого касания после загрузки прошивки — норма.
         */
         if (WdtRun >= NVT_WDT_FRAMES) {
+            if (gMmioOff) continue;   /* D0Exit: перезаливку не начинаем, идём парковаться */
             Reloads++;
 #ifdef NVT_WDT_STATS
             if (Reloads <= 2000 || Reloads % 100 == 0) {
@@ -932,6 +964,7 @@
 #ifdef NVT_FIX_IDLEPOLL
             LastActiveMs = KeQueryPerformanceCounter(NULL).QuadPart * 1000 / Freq.QuadPart;
             Timeout.QuadPart = -80000;
+            NvtTimerResOn(Ctx);    /* перезаливка = активность */
 #endif
             BbSetup();
             for (Try = 0; Try < 3 && !NvtDownloadOnce(gNvtFw); Try++) {
@@ -956,6 +989,7 @@
             NvtReadRaw(0x00, P, POINT_DATA_LEN);
             ATOMIC_END();
         }
+        if (gMmioOff) continue;   /* D0Exit: не разбираем кадр, идём парковаться в NvtWaitTick */
 
         Frames++;
         for (i = 0; i < 6 && (P[i] == 0xFD || P[i] == 0xFE); i++) {
@@ -1064,14 +1098,7 @@
         }
     }
 
-#ifdef NVT_FIX_D0
-    if (Ctx->TimerRes) {
-        ExSetTimerResolution(0, FALSE);
-        Ctx->TimerRes = FALSE;
-    }
-#else
-    ExSetTimerResolution(0, FALSE);
-#endif
+    NvtTimerResOff(Ctx);
     NvtLog("poll stop: reports %u, bad frames %u\r\n", Reports, BadFrames);
 
 out:
@@ -1204,12 +1231,18 @@
 
     UNREFERENCED_PARAMETER(TargetState);
     if (Ctx->Thread != NULL) {
+        InterlockedExchange(&gMmioOff, 1);   /* MMIO/SPI запрещены ДО паузы: поток допишет текущий байт и остановится */
+        NvtTimerResOff(Ctx);                 /* 1 мс снять уже здесь — даже если поток не успел припарковаться */
         KeClearEvent(&Ctx->ParkedEvent);
         KeClearEvent(&Ctx->ResumeEvent);
         KeSetEvent(&Ctx->PauseEvent, IO_NO_INCREMENT, FALSE);
         W.QuadPart = -10 * 1000 * 500;   /* до 500 мс: поток может быть посреди SPI-транзакции */
         if (KeWaitForSingleObject(&Ctx->ParkedEvent, Executive, KernelMode, FALSE, &W) == STATUS_TIMEOUT) {
-            NvtLog("d0: park timeout\r\n");
+            NvtLog("d0: park timeout, retry\r\n");
+            W.QuadPart = -10 * 1000 * 1500;   /* повторное ожидание: поток мог быть в SleepMs заливки/перезаливки */
+            if (KeWaitForSingleObject(&Ctx->ParkedEvent, Executive, KernelMode, FALSE, &W) == STATUS_TIMEOUT) {
+                NvtLog("d0: park timeout (hard); mmio flag keeps thread off hardware\r\n");
+            }
         }
     }
     return STATUS_SUCCESS;
@@ -1222,6 +1255,7 @@
 
     UNREFERENCED_PARAMETER(PreviousState);
     if (Ctx->Thread != NULL) {
+        InterlockedExchange(&gMmioOff, 0);   /* сначала разрешить MMIO, затем будить */
         KeClearEvent(&Ctx->PauseEvent);
         KeSetEvent(&Ctx->ResumeEvent, IO_NO_INCREMENT, FALSE);
     }
```

Полный diff: `diffs\nvtbb.c.diff` (277 строк, идентичен приведённому).

**Сборка:** `out\nvtbb-wdt\nvtbb-d0fix.unsigned.sys`, sha1 `1A0091EE14BA0ADF949EE8784B63D5AEF0BCA46C`, 331264 байт,
флаги `NVT_DEFS="-DNVT_RELEASE -DNVT_FIX_D0"`. Warnings: 30; из наших файлов — `nvtbb.c:609` (missing-braces в
инициализаторе `gHidDesc`) и `nvtbb.c:820–821` (set-but-unused `Frames/Idle/Valid/Tick/BadRun` — они используются
только в `#ifndef NVT_RELEASE`-статистике). FACT: все эти предупреждения **предсуществующие** (есть и в исходном
коде при тех же -D), патчи их не добавляли. Остальные 24 — заголовки WDK/WDF.

**Проверка на планшете:**
- Сон/пробуждение многократно: в `nvtbb.log` либо `d0: poll parked` (штатно), либо `d0: park timeout, retry` /
  `d0: park timeout (hard); mmio flag keeps thread off hardware` — и после этого **никаких** `stat/report/fw wdt
  reset` до `d0: poll resumed`. CLOCK_WATCHDOG отсутствует, тач после пробуждения работает.
- DRIPS: sleepstudy/powercfg /energy при простое >500 мс — DRIPS ненулевые (было 0). В `nvtbb.log` при
  NVT_FIX_IDLEPOLL-сборках — `idlepoll: ...`, `wdtstat ... (idle-rate N)`, idle-rate > 0. **Оговорка:** собран один
  вариант `-DNVT_RELEASE -DNVT_FIX_D0` (как nvtbb-d0.sys); ветки `NVT_FIX_IDLEPOLL` в этой сборке выключены, поэтому
  idle-снятие таймера здесь не задействуется — оно проверяется только в сборке с IDLEPOLL (см. риски).
- В `wdtstat` нет роста `wdt resets`.

**Риски:**
- Гранулярность gMmioOff: после установки флага возможен остаточный доступ в пределах одной итерации бит-цикла
  (~мкс) — осознанный компромисс (было — сотни мс непрерывных чтений). Прерванная транзакция оставляет CS низким —
  на resume вызывается `BbSetup()`.
- `EvtD0Exit` намеренно возвращает `STATUS_SUCCESS` и после жёсткого таймаута (отказ D0Exit заблокировал бы сон);
  флаг уже гарантирует «железо не трогаем». Strict-вариант (`STATUS_UNSUCCESSFUL`) — только с проверкой на железе.
- Побочный эффект п.3: после resume при idle-темпе одно ожидание 60 мс может пройти без 1 мс — безвредно.
- В сборке без `NVT_FIX_IDLEPOLL` поведение таймера сводится к прежнему (всегда активный темп), но D0Exit/exit уже
  снимают таймер — это главный эффект для DRIPS в целевой сборке nvtbb-d0fix.
- Нетронутое замечание вне объёма: при `gMmioOff=0` и одновременном ReleaseHardware (stop) гонок не добавилось —
  порядок событий прежний.

---

# 4. elishlink.c — Diag под ключ реестра, TerminateProcess по таймауту, честный STOP

Статус: **исправлено, применено как в отчёте** (hunk'и легли без подгонок). Файл: `elishlink\elishlink.c`
(user-mode .exe — IRQL неприменим).

```diff
--- a/data/share/src/elishlink/elishlink.c
+++ b/work/dev/fixes/elishlink/elishlink.c
@@ -43,6 +43,7 @@
 static SERVICE_STATUS_HANDLE gSsh;
 static SERVICE_STATUS        gSs;
 static volatile LONG         gStop;
+static HANDLE                gDone;                /* Worker завершился (для корректного STOP) */
 static UCHAR                *gRx, *gTx, *gWork;   /* gWork: 1 МБ для вывода EXEC и данных GET */
 static ULONG                 gLogLines;
 
@@ -612,7 +613,11 @@
     lstrcatW(Line, Cmd);
     lstrcatW(Line, L") >> C:\\Windows\\elishdiag.txt 2>&1\"");
     if (CreateProcessW(NULL, Line, NULL, NULL, FALSE, CREATE_NO_WINDOW, NULL, NULL, &Si, &Pi)) {
-        WaitForSingleObject(Pi.hProcess, WaitMs);
+        if (WaitForSingleObject(Pi.hProcess, WaitMs) == WAIT_TIMEOUT) {
+            Log("run: timeout %u ms, kill", WaitMs);
+            TerminateProcess(Pi.hProcess, 1);
+            WaitForSingleObject(Pi.hProcess, 2000);   /* дать умереть до закрытия хендлов */
+        }
         CloseHandle(Pi.hProcess);
         CloseHandle(Pi.hThread);
     }
@@ -620,6 +625,24 @@
 
 #define FDEV L"\"URS\\VEN_QCOM&DEV_0597&SUBSYS_MTP08250&FUNCTION\\3&4281cf3&0&0\""
 
+/* разовая диагностика USB (logman/restart-device/tracerpt) — только по явному ключу DiagEnable=1 */
+static BOOL
+DiagEnabled(VOID)
+{
+    HKEY  K;
+    DWORD V = 0, N = sizeof(V), T = 0;
+
+    if (RegOpenKeyExW(HKEY_LOCAL_MACHINE, L"SYSTEM\\CurrentControlSet\\Services\\elishlink", 0,
+                      KEY_QUERY_VALUE, &K) != 0) {
+        return FALSE;
+    }
+    if (RegQueryValueExW(K, L"DiagEnable", NULL, &T, (LPBYTE)&V, &N) != 0 || T != REG_DWORD) {
+        V = 0;
+    }
+    RegCloseKey(K);
+    return V != 0;
+}
+
 static VOID
 Diag(VOID)
 {
@@ -630,6 +653,10 @@
     Run(L"powercfg /change hibernate-timeout-ac 0 & powercfg /change hibernate-timeout-dc 0", 20000);
     Run(L"powercfg /setacvalueindex SCHEME_CURRENT SUB_VIDEO VIDEOCONLOCK 0 & powercfg /setdcvalueindex SCHEME_CURRENT SUB_VIDEO VIDEOCONLOCK 0 & powercfg /setactive SCHEME_CURRENT", 20000);
     Run(L"sc query elishusb", 10000);
+    if (!DiagEnabled()) {
+        Log("diag: usb trace/restart skipped (set DiagEnable=1 to run)");
+        return;
+    }
     Run(L"logman start elishtr -p Microsoft-WindowsPhone-Ufx 0xffffffffffffffff 0xff -o C:\\Windows\\elishtr.etl -ets", 20000);
     Run(L"logman update elishtr -p Microsoft-WindowsPhone-UfxSynopsys 0xffffffffffffffff 0xff -ets", 20000);
     Run(L"pnputil /restart-device " FDEV, 30000);
@@ -680,6 +707,9 @@
         Log("session ended");
         Sleep(1000);
     }
+    if (gDone != NULL) {
+        SetEvent(gDone);   /* Session() гарантированно дошла до DEACTIVATE_USB_BUS в out: */
+    }
     return 0;
 }
 
@@ -691,9 +721,21 @@
     (VOID)Type; (VOID)Data; (VOID)Ctx;
     if (Ctl == SERVICE_CONTROL_STOP || Ctl == SERVICE_CONTROL_SHUTDOWN) {
         gStop = 1;
+        gSs.dwCurrentState = SERVICE_STOP_PENDING;
+        gSs.dwControlsAccepted = 0;
+        gSs.dwWaitHint = 15000;
+        SetServiceStatus(gSsh, &gSs);
+        if (gDone != NULL && WaitForSingleObject(gDone, 10000) == WAIT_OBJECT_0) {
+            /* Worker вышел: сессия закрыта (DEACTIVATE) — процесс завершит Entry после dispatcher */
+            gSs.dwCurrentState = SERVICE_STOPPED;
+            gSs.dwWin32ExitCode = 0;
+            SetServiceStatus(gSsh, &gSs);
+            return NO_ERROR;
+        }
+        Log("handler: worker did not stop in 10 s, force exit");
         gSs.dwCurrentState = SERVICE_STOPPED;
         SetServiceStatus(gSsh, &gSs);
-        ExitProcess(0);
+        ExitProcess(0);   /* крайний случай */
     }
     return NO_ERROR;
 }
@@ -708,6 +750,8 @@
     gSs.dwControlsAccepted = SERVICE_ACCEPT_STOP | SERVICE_ACCEPT_SHUTDOWN;
     SetServiceStatus(gSsh, &gSs);
     Worker(NULL);
+    gSs.dwCurrentState = SERVICE_STOPPED;
+    SetServiceStatus(gSsh, &gSs);
 }
 
 void __cdecl
@@ -720,6 +764,7 @@
     DWORD  One = 1;
 
     Log("entry: %S", Cl);
+    gDone = CreateEventW(NULL, TRUE, FALSE, NULL);
     if (RegCreateKeyExW(HKEY_LOCAL_MACHINE, L"SYSTEM\\CurrentControlSet\\Services\\elishlink", 0, NULL, 0, KEY_SET_VALUE, NULL, &K, NULL) == 0) {
         RegSetValueExW(K, L"EntryCalled", 0, REG_DWORD, (const BYTE *)&One, 4);
         RegFlushKey(K);
```

Полный diff: `diffs\elishlink.c.diff`.

**Сборка:** `out\elishlink\elishlink.unsigned.exe`, sha1 `9FE35DFFFED1DD8B07630B2AA199F55257471AB7`, 20480 байт.
Warnings: 40; единственный с указанием на elishlink.c — `elishlink.c:22` (`#include <windows.h>` case-sensitive path),
**предсуществующий** (в исходнике так и было, патч строки 22 не трогал). Остальные — заголовки SDK.

**Проверка на планшете:**
- Старт службы: в `elishlink.log` — `diag: usb trace/restart skipped (set DiagEnable=1 to run)`; `C:\Windows\elishtr.etl`
  не создаётся, URS-устройство не перезапускается, задержки старта нет (раньше ~15+ с). Строки `powercfg`/`sc query`
  выполняются как раньше (рабочая политика — намеренно вне ключа).
- `net stop elishlink`: в логе `session ended` (DEACTIVATE отработал), процесс исчезает, SCM без ошибки 1067.
- С `DiagEnable=1` (DWORD в `Services\elishlink`) старое поведение сохраняется.

**Риски:**
- `Handler` держит поток диспетчера SCM до 10 с (норма 2–3 с); при SHUTDOWN задерживает выключение — приемлемо.
- `TerminateProcess` убивает только `cmd.exe` — внук (`pnputil`/`logman`) может выжить (в `DoExec` для этого Job object;
  сюда не мера — не просили).
- Жёсткий kill процесса обходит `gDone`/DEACTIVATE — но тогда DEACTIVATE и не нужен.

---

# 5. elishusb.c — откат частичного маппинга (5а)

Статус: **исправлено, применено** с одной минимальной подгонкой: в diff добавлены касты `(PVOID)` к аргументам
`MmUnmapIoSpace` — без них clang выдал 2 новых предупреждения из нашего файла (`volatile UCHAR *` → `PVOID`
discard qualifiers). Поведение не меняется. Файл: `elishusb\elishusb.c`.

```diff
--- a/data/share/src/elishusb/elishusb.c
+++ b/work/dev/fixes/elishusb/elishusb.c
@@ -268,6 +268,8 @@
     gQs = (volatile UCHAR *)MmMapIoSpaceEx(Pa, 0x1000, PAGE_READWRITE | PAGE_NOCACHE);
     if (gDwc == NULL || gQs == NULL) {
         ULog("map failed\r\n");
+        if (gDwc != NULL) { MmUnmapIoSpace((PVOID)gDwc, DWC3_LEN); gDwc = NULL; }
+        if (gQs != NULL)  { MmUnmapIoSpace((PVOID)gQs, 0x1000); gQs = NULL; }   /* gQs ещё база: смещение не добавлено */
         return STATUS_INSUFFICIENT_RESOURCES;
     }
     gQs += QSCRATCH_PA & 0xFFF;
```

Полный diff: `diffs\elishusb.c.diff`.

**Сборка:** `out\elishusb\elishusb.unsigned.sys`, sha1 `A1B72D9AFC645820118481A4C7276B8A56C5C61F`, 8192 байт.
Warnings: 17, **все из заголовков WDK**; после кастов из elishusb.c — ноль (до кастов было 2, описаны выше).

**Проверка:** код-ревью; на железе ошибку маппинга форсировать нельзя — проверяется чтением (нормальный старт не
изменился: `elishusb.log` → `Mapped`, `pwr callbacks`).

**Риски:** минимальные; `MmUnmapIoSpace` — тот же ntoskrnl. Вне объёма (не лечил): путь ошибки `PsCreateSystemThread`
(`:289–292`) тоже не откатывает маппинги/колбэки.

## 5б. Гашение по VBUS/кабелю — НЕ реализовано (только предложение, как просили)

FACT: в коде гашения опроса по VBUS/кабелю **нет** — только `gQuiet` по дисплею/S0 (`elishusb.c:43–45, 57–71, 208–211`).
HYPOTHESIS (гипотеза аудита, без железа не подтверждена): при отключении кабеля при живом экране PEP снимает питание
USB-блока, опрос каждые 200 мс читает DWC3/qscratch → зависание шины → вклад в 0x101.

Предложение из fixes.report.md переносится дословно (кандидат на будущее, накладывается **поверх 5а**):
- Минимальное без новых зависимостей — опрашивать PMIC (как elishbat: SPMI observer, USBIN INT_RT_STS бит 4 «кабель»;
  прецедент: `elishbat.c` `SpmiRead`/`FindApid`).
- Регионы: `SPMI_CORE 0x0C440000` (0x1100), `SPMI_OBS 0x0E600000` (0x100000); `FindApid(0x213)` (USBIN PM8150B);
  `VbusPresent()` через EXT_READL; в цикле Worker: `if (!VbusPresent()) { delay; continue; }`; при ошибке чтения —
  не гасить (прежнее поведение); в ошибке маппинга — откатывать и новые регионы.
- Риски предложения (проверять на железе): новый MMIO-регион для elishusb (прецедент в elishbat есть); ложное
  срабатывание бита приведёт к паузе опроса (vbus override не пропишется до подключения кабеля — приемлемо).
  Альтернатива (реестр от elishbat) — хуже (связка драйверов). **Если гипотеза аудита неверна — фикс не нужен;
  сначала проверить воспроизведение 0x101 на новом elishusb (шаг P1 из POWER-PLAN) без этого гейта.**
- Полный diff-кандидат 5б — в `C:\elish-pc\work\mimo\fixes.report.md`, раздел «## 5б» (сюда не дублирую целиком:
  задание просило только перенести предложение).

---

# 6. Скрипты деплоя (6а–6г)

Все четыре скрипта скопированы в `scripts\` и исправлены. Подгонки: при копировании/правке редактор снял UTF-8 BOM
у `gpu-arm.ps1` и `ds-replace.ps1` (в diff видно как замена первой строки) — **BOM восстановлен** (EF BB BF),
итоговые diff содержат только hunks патчей. Проверка синтаксиса PowerShell не выполнялась (не просили); правки —
конструктивно простые (перенос строки, try/finally, ветка восстановления).

## 6а. gpu-v2m-rollback.ps1 — armed снимать после восстановления

Источник: `data\xe\elish-gpu\work\v2m-20261104\package-v2m-32ea6acaf92a\gpu-v2m-rollback.ps1`.

```diff
--- a/package-v2m-32ea6acaf92a/gpu-v2m-rollback.ps1
+++ b/work/dev/fixes/scripts/gpu-v2m-rollback.ps1
@@ -1,7 +1,6 @@
 $ErrorActionPreference='Stop'
 $svc='HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
 Set-ItemProperty $svc Start 4
-Remove-Item C:\elish\gpu\armed -ErrorAction SilentlyContinue
 if((Get-Service QCDX).Status -ne 'Stopped'){throw 'Driver still loaded'}
 $target=(Get-ItemProperty $svc).ImagePath -replace '^\\SystemRoot',$env:SystemRoot
 $backup='C:\elish\gpu\backup\v2m-pretest-20261104\qcdxkm8250.sys'
@@ -9,6 +8,8 @@
 if((Get-FileHash $backup -Algorithm SHA256).Hash -ne $expected){throw 'Backup hash mismatch'}
 Copy-Item -LiteralPath $backup -Destination $target -Force
 if((Get-FileHash $target -Algorithm SHA256).Hash -ne $expected){throw 'Rollback hash mismatch'}
+# файл восстановлен и проверен — только теперь снимаем armed (иначе сторож разоружен при плохом файле)
+Remove-Item C:\elish\gpu\armed -ErrorAction SilentlyContinue
 'Rollback complete'
```

Проверка: програть rollback на планшете — `armed` в выводе становится `False` только после `Rollback complete`;
при сломанном бэкапе (не на живом!) `armed` остаётся True. Рисков нет (порядок операций).

## 6б. gpu-v2m-deploy.ps1 — откат из бэкапа при несовпадении хеша

Источник: тот же package-каталог.

```diff
--- a/package-v2m-32ea6acaf92a/gpu-v2m-deploy.ps1
+++ b/work/dev/fixes/scripts/gpu-v2m-deploy.ps1
@@ -21,6 +21,12 @@
 icacls $target /grant '*S-1-5-32-544:F' | Out-Null
 if($LASTEXITCODE -ne 0){throw 'icacls failed'}
 Copy-Item -LiteralPath $new -Destination $target -Force
-if((Get-FileHash $target -Algorithm SHA256).Hash -ne $expected){throw 'Deployed hash mismatch'}
+if((Get-FileHash $target -Algorithm SHA256).Hash -ne $expected){
+  # полуправленный .sys в DriverStore недопустим: возвращаем v2a из проверенного бэкапа
+  Copy-Item -LiteralPath "$backup\qcdxkm8250.sys" -Destination $target -Force
+  $hb=(Get-FileHash $target -Algorithm SHA256).Hash
+  if($hb -ne $baseline){throw "Deployed hash mismatch AND restore failed ($hb)"}
+  throw 'Deployed hash mismatch; original restored from backup'
+}
 Get-AuthenticodeSignature $target | Format-List Status,StatusMessage | Out-String
```

Проверка: штатный прогон — вывод без изменений; на сбойном сценарии (искусственно) — target снова под
`425BF182…`, в выводе `original restored from backup`. Риск: восстановление тоже может упасть — тогда сообщение
содержит оба факта (`restore failed`), файл трогать вручную.

## 6в. gpu-arm.ps1 — try/finally вокруг Start 3→4

Источник: `data\xe\elish-gpu\deploy\gpu-arm.ps1`.

```diff
--- a/elish-gpu/deploy/gpu-arm.ps1
+++ b/work/dev/fixes/scripts/gpu-arm.ps1
@@ -13,9 +13,13 @@
 Set-Content C:\elish\gpu\armed (Get-Date -f s)
 Start-ScheduledTask elish-gpu-wd -EA SilentlyContinue   # сторож мог уже выйти (не взведён 10 мин)
 Set-ItemProperty $svc Start 3
-pnputil /enable-device "$($dev.InstanceId)" | Out-Null
-pnputil /restart-device "$($dev.InstanceId)"
-Set-ItemProperty $svc Start 4          # сразу назад: следующая загрузка без qcdx
+try {
+    pnputil /enable-device "$($dev.InstanceId)" | Out-Null
+    pnputil /restart-device "$($dev.InstanceId)"
+}
+finally {
+    Set-ItemProperty $svc Start 4   # гарантированно назад: следующая загрузка без qcdx
+}
 Start-Sleep 15
```

Проверка: парсинг `[scriptblock]::Create((Get-Content -Raw -Encoding UTF8 gpu-arm.ps1))` без исполнения; после
прогона на планшете `Get-ItemProperty …QCDX).Start` всегда 4, даже если `pnputil` упал. Риск: `finally` не
выполнится при жёстком kill PowerShell — тогда помогает только `elish-gpu-wd`.

## 6г. ds-replace.ps1 — восстановление из бэкапа при несовпадении хеша

Источник: `data\xe\elish-gpu\deploy\ds-replace.ps1`.

```diff
--- a/elish-gpu/deploy/ds-replace.ps1
+++ b/work/dev/fixes/scripts/ds-replace.ps1
@@ -17,5 +17,9 @@
   Copy-Item $New $t.FullName -Force
   $h2 = (Get-FileHash $t.FullName -Algorithm SHA1).Hash.ToLower()
   "{0}  {1}  (резерв {2})" -f $h2, $t.FullName, $bak
-  if ($h2 -ne $h) { throw "копия не совпала: $($t.FullName)" }
+  if ($h2 -ne $h) {
+    # несовпадение: откатываем файл из бэкапа, не оставляем полукопию в DriverStore
+    Copy-Item -LiteralPath $bak -Destination $t.FullName -Force
+    throw "копия не совпала: $($t.FullName) — исходный файл восстановлен из $bak"
+  }
 }
```

Проверка: штатный прогон — вывод тот же; на сбойном — target по SHA1 равен `$bak`, в throw «исходный файл
восстановлен». Риск: если `$bak` сам битый (прошлый неудачный прогон до фикса) — восстановление вернёт плохой файл,
но сообщение укажет путь; права takeown/icacls, как и раньше, не откатываются (просили не это).

Полные diff'ы: `diffs\gpu-v2m-rollback.ps1.diff`, `diffs\gpu-v2m-deploy.ps1.diff`, `diffs\gpu-arm.ps1.diff`,
`diffs\ds-replace.ps1.diff`.

---

# Итог и порядок проверки на планшете

1. Все пункты 1–4, 5а, 6а–6г — **исправлены** (не были исправлены в исходниках — FACT из fixes.report.md подтверждён
   при сверке контекста). П.5б — только предложение (по заданию).
2. Ничего не подписано. Замена в `data\xe\elish-power\out\` после подписи координатором:
   `elishbat-pwr.sys`, `nvtbb-d0.sys`, `elishlink.exe`, `elishusb.sys` (см. таблицу в начале).
3. Правило «одна правка на одну загрузку»: порядок — как в POWER-PLAN (P1 elishusb → P2 elishbat-pwr → P3 nvtbb-d0),
   elishlink — отдельно (user-mode, без перезагрузки). Первый запуск каждого .sys — под kd.
4. Резюме рисков: (а) elishbat Guard при постоянно мёртвой ячейке — см. п.1 (решить `&&` vs `||`); (б) nvtbb D0Exit
   после hard-timeout продолжает возвращать SUCCESS (осознанно); (в) idle-снятие таймера активно только в
   IDLEPOLL-сборках — для nvtbb-d0fix эффект даёт снятие в D0Exit/exit; (г) скрипты GPU — изменения порядка
   операций, без изменения логики.
5. Предупреждения компилятора из наших файлов: только предсуществующие (elishlink.c:22 case-path; nvtbb.c:609
   missing-braces; nvtbb.c:820–821 unused-under-NVT_RELEASE). Новых после подгонки `(PVOID)` — нет.



