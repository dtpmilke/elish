# chg-probe — первая безопасная проба зарядника PM8150B SMB5 (только чтение)

**Дата:** 2026-11-05. **Агент:** mimo-dev (chg-probe). **Задача:** проба зарядника из Windows — ТОЛЬКО чтение
регистров SMB5 (SID2) через существующий механизм SPMI observer в elishbat, без единой записи в PMIC.
**Каталог:** `C:\elish-pc\work\dev\chg-probe\` (песочница). **Основание:** `work\codex\answer-charger.md`, разделы 3 и 5.

Оригиналы `data\`, `docs\`, `secrets\` не изменялись (ФАКТ: все обращения к ним — только чтение; sha1 оригиналов
в §0). Правки ТОЛЬКО в `work\dev\chg-probe\src\`. Устройство, подпись, веб не использовались.

---

## 0. Состав песочницы и целостность оригиналов

| Файл | SHA1 | Размер | Комментарий |
|---|---|---|---|
| `data\share\src\elishbat\elishbat.c` (оригинал) | `761916E6ED8F01EE583959ED2ECC82662CBACB51` | 22669 | не изменялся (ФАКТ: write-операций к `data\` не было) |
| `data\share\src\elishbat\build.sh` (оригинал) | `C91F26B34E7FD7281B84DC2C116F2546B9BAF2E8` | 1309 | не изменялся |
| `data\share\src\elishbat\elishbat.c.pre-pwr` (оригинал) | `24FFFE5F719684BF54D8B689218AEA293C9575EC` | 20355 | не изменялся, не использовался |
| `src\elishbat.c` (копия, правленая) | `545AE70A35C759F155936D3AF6ADFD153C2074FE` | 27170 | +94 строки / −1 (см. §2) |
| `src\build.sh` (копия, правленая) | `9C95FAE58BE146BD5A403BDA5ADC4D3BA56E8E4D` | 1234 | подпись убрана, выход переименован |
| `src\elishbat.c.pre-pwr` (копия) | `24FFFE5F719684BF54D8B689218AEA293C9575EC` | 20355 | без изменений |
| **`out\elishbat-chgprobe.unsigned.sys`** | **`394DD246D660C9A16CE7C3F660A670080D5C8550`** | **13312** | **результат сборки, без подписи** |
| `out\elishbat-chgprobe.map` | `B8D0DF81A0995ACA26BDB032EE762EF12F6F3430` | 8264 | карта символов |
| `out\elishbat.obj` | `E27E802ACBC8E0FC8DE3131D054272351D5EEECE` | 22807 | объектный файл |
| `out\build-compile.log` | — | 15122 | лог компиляции (17 предупреждений WDK, ошибок нет) |
| `mklog.sh` | — | 874 | вспомогательный скрипт: лог компиляции без перелинковки |
| `smb5-defs.txt` | — | 40262 | рабочая выписка `#define` из smb5-reg.h (для §5) |

Diff-файлы: `diffs\elishbat.c.diff` (13796 Б), `diffs\build.sh.diff` (3846 Б) — полные unified diff
(получены `git diff --no-index` оригинал→копия). Текст diff также приведён в §2.

---

## 1. Что изменено (файл:строка) и почему

### 1.1 `src\elishbat.c`

| # | Строки (нового файла) | Что | Зачем |
|---|---|---|---|
| 1 | :16-17 | `#define CHG_DUMP_MAX 12`, `#define CHG_DUMP_GAP 5` | лимит пробы: не более 12 проходов после старта, не чаще 1 прохода в 5 с (требование задачи) |
| 2 | :57-59 | поля `EXT`: `ChgDump`, `ChgDumpN`, `ChgDumpLast` | флаг пробы, счётчик проходов, время прохода для паузы 5 с |
| 3 | :92-117 | `RegGet()` / `RegSetVal()` | чтение параметра `ChgDump` и запись результатов в реестр; тот же ключ `gReg`, куда elishbat уже пишет диагностику `Guard` (задача: «Parameters … где elishbat уже пишет диагностику») |
| 4 | :195-211 | `SpmiRead` → `SpmiReadSt` + обёртка `SpmiRead` | тот же механизм и тот же opcode `(1<<27)\|((addr&0xFF)<<4)`, добавлен только выход `StOut` (статус observer) для формата `0xFFFFxxxx` при ошибке статуса; существующие вызовы в `Refresh` не изменились (обёртка) |
| 5 | :366-418 | `ChgName`, `ChgDumpPass`, `ChgDumpPoll` | сама проба: чтение 27 регистров SID2, запись `ChgR_*`, `ChgDumpN`, `ChgDumpT`; самоотключение после 12 проходов |
| 6 | :428 | вызов `ChgDumpPoll(E)` в `PollWork` | проба выполняется в существующем таймере опроса (POLL_SEC=15 с), не в QueryXxx — не чаще 5 с и только при ChgDump=1 |
| 7 | :506-508 | в `Start`: `E->ChgDump = RegGet(L"ChgDump", 0)`, сброс `ChgDumpN/ChgDumpLast` | параметр реестра `ChgDump` (DWORD, по умолчанию 0 = выключено, поведение как сейчас); счётчик обнуляется на каждый старт |

### 1.2 `src\build.sh`

| Что | Зачем |
|---|---|
| убраны osslsigncode/`nvtbb-cert2` | подпись запрещена заданием (подпись делает координатор) |
| `/OUT:$OUT/elishbat-chgprobe.unsigned.sys`, `/MAP:…chgprobe.map` | требуемое имя выхода |
| `OUT=${OUT:-../out}` | результат в `C:\elish-pc\work\dev\chg-probe\out\` (скрипт лежит в `src\`) |
| флаги компиляции/линка **без изменений** (`-DWINNT=1` сохранён) | тот же рецепт, что elishbat; WDK/SDK те же (`~/winsdk/…28000.2526`, `…2957`) |

### 1.3 Семантика пробы (что делает код при ChgDump=1)

- Читается параметр `ChgDump` (DWORD) один раз в `Start`. 0/отсутствует = выключено, всё как раньше
  (кроме одного чтения реестра на старте).
- При `ChgDump=1`: в каждом тике существующего таймера опроса (`PollWork`, 15 с) выполняется не более одного
  прохода `ChgDumpPass`, и только если с прошлого прошло ≥5 с (`CHG_DUMP_GAP`). Проходов не более 12
  (`CHG_DUMP_MAX`) после старта драйвера; после 12-го `ChgDump` само сбрасывается в 0 (и в памяти, и в реестре).
- Проход: для каждого из 27 адресов — APID по PPID (`0x200 \| (addr>>8)`, т.е. 0x210/0x211/0x213/0x215/0x216 —
  ровно как существующие `FindApid(0x210)`/`FindApid(0x213)`), затем чтение одного байта **тем же opcode**.
  APID не найден → пишется `0xFFFF`, чтение не выполняется. Ошибка статуса observer → `0xFFFF0000|(St&0xFFFF)`.
  Успех → байт в младших 8 бит DWORD.
- Значения пишутся в реестр: `ChgR_<адрес HEX4>` (DWORD ×27), `ChgDumpN` (DWORD, номер прохода 1..12),
  `ChgDumpT` (QWORD, системное время FILETIME UTC прохода). Ключ — тот же, что у `Guard`:
  `HKLM\SYSTEM\CurrentControlSet\Services\elishbat\` (в коде `gReg`; ФАКТ: elishbat пишет диагностику именно
  туда, `Guard` — elishbat.c:87).
- **Записей в PMIC нет вообще** (доказательство — §4). Никаких IRQ ack, APSD/AICL rerun, watchdog pet,
  изменений FCC/FV/ICL/enable.

---

## 2. Unified diff оригинал→копия

### 2.1 `elishbat.c` (+94 / −1; файл `diffs\elishbat.c.diff`)

```diff
diff --git "a/C:\\elish-pc\\data\\share\\src\\elishbat\\elishbat.c" "b/C:\\elish-pc\\work\\dev\\chg-probe\\src\\elishbat.c"
--- "a/C:\\elish-pc\\data\\share\\src\\elishbat\\elishbat.c"
+++ "b/C:\\elish-pc\\work\\dev\\chg-probe\\src\\elishbat.c"
@@ -13,6 +13,8 @@
 
 #define TAG_POOL      'tbse'
 #define POLL_SEC      15
+#define CHG_DUMP_MAX  12          /* проба зарядника: не более 12 проходов после старта */
+#define CHG_DUMP_GAP  5           /* проба: не чаще одного прохода в 5 с */
 #define NOMINAL_MV    3870
 #define TLMM_N        0x0F900000ull
 #define TLMM_S        0x0F500000ull
@@ -52,6 +54,9 @@ typedef struct {
     BOOLEAN        Started;
     volatile LONG  DispOff;     /* 1 = дисплей выключен: опрос остановлен, отдаём кэш */
     PVOID          PwrCb;
+    ULONG          ChgDump;     /* 1 = проба зарядника: чтение SID2 в таймере опроса */
+    ULONG          ChgDumpN;    /* сделано проходов пробы */
+    LARGE_INTEGER  ChgDumpLast; /* interrupt time прохода — пауза CHG_DUMP_GAP с */
 } EXT, *PEXT;
 
 DRIVER_INITIALIZE DriverEntry;
@@ -84,6 +89,33 @@ static VOID GuardSet(ULONG V)
     ZwClose(H);
 }
 
+/* Значения диагностики (ChgDump/ChgDumpN/ChgDumpT/ChgR_*) — в тот же ключ, что Guard. */
+static ULONG RegGet(PCWSTR Name, ULONG Def)
+{
+    RTL_QUERY_REGISTRY_TABLE Q[2];
+    ULONG V = 0;
+    RtlZeroMemory(Q, sizeof(Q));
+    Q[0].Flags = RTL_QUERY_REGISTRY_DIRECT | RTL_QUERY_REGISTRY_TYPECHECK;
+    Q[0].Name = (PWSTR)Name; Q[0].EntryContext = &V;
+    Q[0].DefaultType = (REG_DWORD << RTL_QUERY_REGISTRY_TYPECHECK_SHIFT) | REG_DWORD;
+    Q[0].DefaultData = &Def; Q[0].DefaultLength = sizeof(ULONG);
+    if (!gReg.Buffer || !NT_SUCCESS(RtlQueryRegistryValues(RTL_REGISTRY_ABSOLUTE, gReg.Buffer, Q, NULL, NULL))) return Def;
+    return V;
+}
+static VOID RegSetVal(PCWSTR Name, ULONG Type, PVOID Data, ULONG Size)
+{
+    OBJECT_ATTRIBUTES Oa;
+    HANDLE H;
+    UNICODE_STRING N;
+    if (!gReg.Buffer) return;
+    RtlInitUnicodeString(&N, Name);
+    InitializeObjectAttributes(&Oa, &gReg, OBJ_KERNEL_HANDLE | OBJ_CASE_INSENSITIVE, NULL, NULL);
+    if (!NT_SUCCESS(ZwOpenKey(&H, KEY_SET_VALUE, &Oa))) return;
+    ZwSetValueKey(H, &N, 0, Type, Data, Size);
+    ZwFlushKey(H);
+    ZwClose(H);
+}
+
 static DRIVER_ADD_DEVICE AddDevice;
 static DRIVER_UNLOAD Unload;
 static DRIVER_DISPATCH DispPnp, DispPower, DispIoctl, DispCreateClose, DispPass;
@@ -160,17 +192,23 @@ static BOOLEAN ReadWord(BUS *B, UCHAR Cmd, USHORT *Out)
 }
 
 /* ---------------- SPMI (только чтение) ---------------- */
-static int SpmiRead(PEXT E, ULONG Apid, ULONG Addr, ULONG *Out)
+/* Единственный opcode — EXT_READL 1 байт: (1<<27)|((addr&0xFF)<<4). Записи в регистры PMIC нет. */
+static int SpmiReadSt(PEXT E, ULONG Apid, ULONG Addr, ULONG *Out, ULONG *StOut)
 {
     ULONG Off = 0x80 * Apid, St = 0, i;
     volatile ULONG *O = (volatile ULONG *)(E->SpObs + Off);
     if (!E->SpObs || Apid == 0xFFFFFFFF || Off + 0x20 > SPMI_OBS_SZ) return -1;
     O[0] = (1u << 27) | ((Addr & 0xFF) << 4);         /* EXT_READL, 1 байт */
     for (i = 0; i < 1000; i++) { St = O[2]; if (St & 1) break; KeStallExecutionProcessor(1); }
+    if (StOut) *StOut = St;
     if (!(St & 1) || (St & 0xE)) return -1;
     *Out = O[6] & 0xFF;
     return 0;
 }
+static int SpmiRead(PEXT E, ULONG Apid, ULONG Addr, ULONG *Out)
+{
+    return SpmiReadSt(E, Apid, Addr, Out, NULL);
+}
 static ULONG FindApid(PEXT E, ULONG Ppid)
 {
     ULONG A, Mp;
@@ -328,6 +366,57 @@ static NTSTATUS SetInformation(PVOID Ctx, ULONG Tag, BATTERY_SET_INFORMATION_LEVEL Level, PVOID Buf)
     return STATUS_NOT_SUPPORTED;
 }
 
+/* ---------------- проба зарядника (ChgDump, только чтение SID2) ---------------- */
+/* Список адресов SMB5 (PM8150B, SID2): CHGR 0x10xx, DCDC 0x11xx, USBIN 0x13xx, TYPEC 0x15xx, MISC 0x16xx.
+   APID ищем по PPID = 0x200 | периферия (0x210/0x211/0x213/0x215/0x216) — как ApidChg/ApidUsb.
+   APID не найден → 0xFFFF (не читаем); ошибка статуса → 0xFFFF0000|St; иначе байт в DWORD. */
+static VOID ChgName(WCHAR *N, USHORT A)
+{
+    static const WCHAR Hx[] = L"0123456789ABCDEF";
+    N[0] = L'C'; N[1] = L'h'; N[2] = L'g'; N[3] = L'R'; N[4] = L'_';
+    N[5] = Hx[(A >> 12) & 15]; N[6] = Hx[(A >> 8) & 15]; N[7] = Hx[(A >> 4) & 15]; N[8] = Hx[A & 15];
+    N[9] = 0;
+}
+static VOID ChgDumpPass(PEXT E)
+{
+    static const USHORT Reg[] = {
+        0x1006, 0x1007, 0x100D, 0x1042, 0x1043, 0x1051, 0x1061, 0x1070, 0x1090,
+        0x1106, 0x1108, 0x110A, 0x110B,
+        0x1307, 0x1308, 0x1310, 0x1340, 0x1342, 0x1362, 0x1365, 0x1366, 0x1370, 0x1380,
+        0x1506, 0x150B, 0x1651, 0x1653
+    };
+    WCHAR N[12];
+    ULONG i, Apid, V, St;
+    if (!E->SpCore || !E->SpObs) return;
+    ExAcquireFastMutex(&E->Lock);
+    for (i = 0; i < sizeof(Reg) / sizeof(Reg[0]); i++) {
+        Apid = FindApid(E, 0x200 + (Reg[i] >> 8));
+        V = 0xFFFF;
+        if (Apid != 0xFFFFFFFF) {
+            St = 0;
+            if (!SpmiReadSt(E, Apid, Reg[i], &V, &St)) V &= 0xFF;
+            else V = 0xFFFF0000 | (St & 0xFFFF);
+        }
+        ChgName(N, Reg[i]);
+        RegSetVal(N, REG_DWORD, &V, sizeof(V));
+    }
+    ExReleaseFastMutex(&E->Lock);
+}
+static VOID ChgDumpPoll(PEXT E)
+{
+    LARGE_INTEGER Now, T;
+    if (!E->ChgDump || E->ChgDumpN >= CHG_DUMP_MAX) return;
+    Now.QuadPart = (LONGLONG)KeQueryInterruptTime();
+    if (E->ChgDumpLast.QuadPart && Now.QuadPart - E->ChgDumpLast.QuadPart < (LONGLONG)CHG_DUMP_GAP * 10000000LL) return;
+    ChgDumpPass(E);
+    E->ChgDumpLast = Now;
+    E->ChgDumpN++;
+    RegSetVal(L"ChgDumpN", REG_DWORD, &E->ChgDumpN, sizeof(E->ChgDumpN));
+    KeQuerySystemTime(&T);
+    RegSetVal(L"ChgDumpT", REG_QWORD, &T, sizeof(T));
+    if (E->ChgDumpN >= CHG_DUMP_MAX) { E->ChgDump = 0; RegSetVal(L"ChgDump", REG_DWORD, &E->ChgDump, sizeof(E->ChgDump)); }
+}
+
 /* ---------------- периодический опрос ---------------- */
 static VOID PollWork(PDEVICE_OBJECT Dev, PVOID Ctx)
 {
@@ -336,6 +425,7 @@ static VOID PollWork(PDEVICE_OBJECT Dev, PVOID Ctx)
     LONG Mw, Amw;
     UNREFERENCED_PARAMETER(Dev);
     Refresh(E, TRUE);
+    ChgDumpPoll(E);   /* проба зарядника: чтение SID2 (ChgDump=1), записи в PMIC нет */
     Totals(E, &D, &F, &R, &Mv, &Mw, &Amw, &T, &Cy);
     S = PowerState(E, Mw, R, F);
     if (E->GoodPolls < 3 && ++E->GoodPolls == 3) GuardSet(0);
@@ -413,6 +503,9 @@ static NTSTATUS Start(PEXT E)
     NTSTATUS St;
     if (GuardGet()) return STATUS_DEVICE_CONFIGURATION_ERROR;
     GuardSet(1);
+    E->ChgDump = RegGet(L"ChgDump", 0);   /* 0 = как раньше, проба выключена */
+    E->ChgDumpN = 0;
+    E->ChgDumpLast.QuadPart = 0;
     St = HwInit(E);
     if (!NT_SUCCESS(St)) { HwFree(E); GuardSet(0); return St; }
     Refresh(E, TRUE);
```

### 2.2 `build.sh` (+6 / −8; файл `diffs\build.sh.diff`)

```diff
diff --git "a/C:\\elish-pc\\data\\share\\src\\elishbat\\build.sh" "b/C:\\elish-pc\\work\\dev\\chg-probe\\src\\build.sh"
--- "a/C:\\elish-pc\\data\\share\\src\\elishbat\\build.sh"
+++ "b/C:\\elish-pc\\work\\dev\\chg-probe\\src\\build.sh"
@@ -1,22 +1,20 @@
 #!/bin/bash
-# Сборка elishbat.sys (ARM64, WDM, battery miniclass) clang-cl + lld-link, подпись той же цепочкой, что nvtbb/elishusb.
+# Сборка elishbat-chgprobe.unsigned.sys (ARM64, WDM, battery miniclass) clang-cl + lld-link.
+# Без подписи — подпись делает координатор. Проба зарядника ChgDump: только чтение SID2.
 set -e
 cd "$(dirname "$0")"
 W=~/winsdk/microsoft.windows.wdk.arm64.10.0.28000.2526/c
 S=~/winsdk/microsoft.windows.sdk.cpp.10.0.28000.2957/c
 V=10.0.28000.0
-OUT=${OUT:-~/elishbat-out}
+OUT=${OUT:-../out}
 mkdir -p $OUT
 clang --driver-mode=cl --target=aarch64-pc-windows-msvc /c /kernel /GS- /O2 /Zl /W3 /Gy \
   -Wno-ignored-pragma-intrinsic -Wno-microsoft-anon-tag -Wno-pragma-pack -Wno-unknown-pragmas \
   -D_ARM64_ -D_ARM64 -DARM64 -D_WIN64 -DWINNT=1 -D_WIN32_WINNT=0x0A00 -DNTDDI_VERSION=0x0A000010 \
   -DPOOL_NX_OPTIN=1 -D_KERNEL_MODE \
   /I$W/Include/$V/km/crt /I$W/Include/$V/km /I$W/Include/$V/shared /I$S/Include/$V/shared \
   /Fo$OUT/ elishbat.c
 lld-link /DRIVER /SUBSYSTEM:NATIVE,10.0 /TSAWARE:NO /ENTRY:DriverEntry /MACHINE:ARM64 /NODEFAULTLIB /RELEASE /OPT:REF \
-  /MAP:$OUT/elishbat.map /OUT:$OUT/elishbat.unsigned.sys $OUT/elishbat.obj \
+  /MAP:$OUT/elishbat-chgprobe.map /OUT:$OUT/elishbat-chgprobe.unsigned.sys $OUT/elishbat.obj \
   $W/Lib/$V/km/ARM64/ntoskrnl.lib $W/Lib/$V/km/ARM64/hal.lib $W/Lib/$V/km/ARM64/battc.lib
-C=~/nvtbb-cert2
-osslsigncode sign -certs $C/chain.pem -key $C/leaf.key -h sha256 -n elishbat \
-  -in $OUT/elishbat.unsigned.sys -out $OUT/elishbat.sys.tmp && mv -f $OUT/elishbat.sys.tmp $OUT/elishbat.sys
-ls -la $OUT/elishbat.sys
+ls -la $OUT/elishbat-chgprobe.unsigned.sys
```

---

## 3. Сборка

**Команда:** `wsl bash /mnt/c/elish-pc/work/dev/chg-probe/src/build.sh` (clang-cl + lld-link, WDK 10.0.28000
из `~/winsdk` в WSL — тот же рецепт, что elishbat и d4-tsens; подписи нет).
**Результат: УСПЕХ.** `out\elishbat-chgprobe.unsigned.sys`, 13312 Б, sha1 `394DD246D660C9A16CE7C3F660A670080D5C8550`.

**Предупреждения: 17, ошибок нет** (полный лог компиляции — `out\build-compile.log`; лог получен повторным
`clang /c` теми же флагами через `mklog.sh`, линковка не выполнялась — sha1 выхода не менялся). Все 17 —
из заголовков WDK: `arm64_neon.h` ignored-attributes `intrin_type` (×5), `wdm.h` microsoft-enum-forward-reference,
visibility `_COMPRESSED_DATA_INFO`/`_IO_MINI_COMPLETION_PACKET_USER` (×3), `ntddk.h` ignored-attributes
`no_init_all` (×2), visibility `_CREATE_DISK`/`_FFA_*` (×5),
unused-but-set-variable `PayloadData`. **В `elishbat.c` предупреждений нет** (проверено: ни одного
`elishbat.c(N,…): warning`; тот же класс, что при сборке исходного elishbat и d4-tsens).

Проверка выхода: в `out\elishbat-chgprobe.map` есть DriverEntry, PollWork, RegSetVal и данные пробы
(`ChgDumpPass.Reg`, `ChgName.Hx`); в самом .sys найдены UTF-16 литералы `ChgDump`/`ChgDumpN`/`ChgDumpT`
(проверено чтением бинаря) — код пробы слинкован. (lld-link не выносит в карту часть static-функций —
`ChgDumpPoll`, а также неизменённые `GuardGet`/`HwInit`/`Start`, отсутствуют в карте и в исходном рецепте.)
Линк — ntoskrnl/hal/battc. Бинарь НЕ подписан — подпись делает координатор той же цепочкой `nvtbb-cert2`,
как в оригинальном `data\share\src\elishbat\build.sh` (этап подписи из копии build.sh удалён).

---

## 4. Доказательство «только чтение»: все обращения к SPMI с opcode

**ФАКТ: в `src\elishbat.c` единственный opcode — `(1u<<27)|((addr&0xFF)<<4)` (EXT_READL, 1 байт). Это команда
ЧТЕНИЯ. Других opcode (запись, IRQ acknowledge) в файле нет.**

Все места, где код трогает SPMI MMIO (новый файл, строки):

| Строка | Что делает | Доступ |
|---|---|---|
| :199-205 (`SpmiReadSt`) | `O[0] = (1<<27)\|((addr&0xFF)<<4)` — запись **командного регистра observer** (запуск транзакции чтения; так же, как исходный elishbat.c:168). `St = O[2]` — чтение status (+8). `*Out = O[6]` — чтение data (+0x18) | единственная запись в MMIO — в командный регистр observer, **не в регистры PMIC** |
| :216 (`FindApid`) | `Mp = *(SpCore + 0x900 + 4*A)` — чтение APID→PPID map | только чтение |
| :250-251 (`Refresh`) | существующие `SpmiRead` ×2 (USBIN 0x10, CHGR 0x06) | только чтение (не менялось) |
| :393, :397 (`ChgDumpPass`) | `FindApid` + `SpmiReadSt` для 27 адресов | только чтение |
| :482-487 (`HwInit`) | `MmMapIoSpaceEx` core/observer + `FindApid` ×2 | маппинг + чтение |
| :496-497 (`HwFree`) | `MmUnmapIoSpace` | unmap |

**Что НЕ делается (ФАКТ — в тексте файла этих действий нет, проверено поиском по адресам):**
запись в `0x1042/0x1043/0x1051/0x1061/0x1070` (enable/pause/inhibit/FCC/FV), `0x1340/0x1370/0x1342/0x1365/0x1366`
(suspend/ICL/override), `0x1643` (watchdog pet), `0x1644` (AICL rerun), `0x1341` (APSD rerun), `0x1343` (HVDCP cmd),
IRQ ack любого периферала, запись JEITA/`0x1090`, OTG, PBS. Все перечисленные адреса — **только в списке чтения**.

Ограничение (ФАКТ из `answer-charger.md:52`): формат WRITE через observer не установлен — поэтому opcode
не менялся. Запись команды в MMIO observer (`O[0]`) есть и в текущем elishbat — это транзакция чтения,
не изменение регистров зарядника (`answer-charger.md:75`). Конкуренция с qcspmi за observer — тот же
неисследованный риск, что уже принят для `Online`/`ChgState` (ГИПОТЕЗА: qcspmi не мешает; не доказано).

---

## 5. Читаемые регистры (27) и назначение по smb5-reg.h

Путь: `data\share\drv\linux-ref\xiaomi-elish-r-oss\drivers\power\supply\qcom\smb5-reg.h` (далее `reg.h:строка`);
`qpnp-smb5.c` — в той же папке `...\qcom\`. Все адреса — регистры SMB5 в PM8150B (SID2).

### CHGR (периферия 0x10, PPID 0x210)

| Адрес | Регистр | Источник | Назначение / биты |
|---|---|---|---|
| 0x1006 | BATTERY_CHARGER_STATUS_1 | reg.h:31, enum reg.h:33-42 | состояние заряда bits2:0: 0 inhibit, 1 trickle, 2 pre, 3 full-on, 4 taper, 5 terminate, 6 pause, 7 disable |
| 0x1007 | BATTERY_CHARGER_STATUS_2 | reg.h:44, bit reg.h:45 | ошибки: bit1 CHARGER_ERROR_STATUS_BAT_OV |
| 0x100D | BATTERY_CHARGER_STATUS_7 | reg.h:52, bits reg.h:53-60 | температурные статусы: soft hot/cold (bits5:4), hard too_hot/too_cold (bits3:2), AFP (bits1:0) |
| 0x1042 | CHARGING_ENABLE_CMD | reg.h:62, bit reg.h:63 | **bit0 CHARGING_ENABLE_CMD** — 1 = заряд разрешён, 0 = запрещён |
| 0x1043 | CHARGING_PAUSE_CMD | reg.h:65, bit reg.h:66 | bit0 CHARGING_PAUSE_CMD — 1 = пауза заряда |
| 0x1051 | CHGR_CFG2 | reg.h:68, bits reg.h:69-72 | bits2:1 recharge-конфиг (VBAT/SOC), **bit0 CHARGER_INHIBIT** |
| 0x1061 | CHGR_FAST_CHARGE_CURRENT_CFG | reg.h:74; кодировка qpnp-smb5.c:113-119 | **FCC**: байт × 50 мА (min 0, max 8000 мА у PM8150B) |
| 0x1070 | CHGR_FLOAT_VOLTAGE_CFG | reg.h:90; кодировка qpnp-smb5.c:120-126 | **FV**: 3600 мВ + байт × 10 мВ (3.60–4.79 В) |
| 0x1090 | JEITA_EN_CFG | reg.h:105, bits reg.h:106-109 | включение HW JEITA: bits3:0 = hot/cold FCV и CCC компенсации |

### DCDC (периферия 0x11, PPID 0x211)

| Адрес | Регистр | Источник | Назначение / биты |
|---|---|---|---|
| 0x1106 | ICL_MAX_STATUS | reg.h:129 | факт. максимум ICL (статус) |
| 0x1108 | AICL_ICL_STATUS | reg.h:131 | факт. ICL после AICL (результат) |
| 0x110A | AICL_STATUS | reg.h:133, bits reg.h:134-135 | **bit0 AICL_DONE**, bit6 SOFT_ILIMIT |
| 0x110B | POWER_PATH_STATUS | reg.h:137, bits reg.h:138-142 | **bit6 USBIN_SUSPEND_STS**, bit4 USE_USBIN, bit3 USE_DCIN, bits2:1 POWER_PATH, bit0 VALID_INPUT_POWER_SOURCE |

### USBIN (периферия 0x13, PPID 0x213)

| Адрес | Регистр | Источник | Назначение / биты |
|---|---|---|---|
| 0x1307 | APSD_STATUS | reg.h:203, bits reg.h:204-211 | **bit0 APSD_DTC_DONE**, bit1 QC_CHARGER, bit2 QC_AUTH, bit4 ENUMERATION_DONE, bit5 SLOW_PLUGIN_TIMEOUT, bit6 HVDCP_CHECK_TIMEOUT |
| 0x1308 | APSD_RESULT_STATUS | reg.h:213, bits reg.h:214-222 | тип источника: bit0 SDP, bit1 OCP, bit2 CDP, bit3 DCP, bit4 FLOAT, bit5 QC2.0, bit6 QC3.0 |
| 0x1310 | USBIN INT_RT_STS (USBIN_BASE+INT_RT_STS_OFFSET) | reg.h:25, bits reg.h:231-238 | **bit4 USBIN_PLUGIN** (кабель), bit6 SOURCE_CHANGE, bit3 OV, bit2 UV, bit0 COLLAPSE |
| 0x1340 | USBIN_CMD_IL | reg.h:240, bit reg.h:241 | **bit0 USBIN_SUSPEND** — 1 = вход USBIN в suspend (заряд с входа идти не будет) |
| 0x1342 | CMD_ICL_OVERRIDE | reg.h:246, bit reg.h:247 | bit0 ICL_OVERRIDE — программное управление ICL |
| 0x1362 | USBIN_OPTIONS_1_CFG | reg.h:284, bits reg.h:285-288 | bit2 HVDCP_EN, bit3 BC1P2_SRC_DETECT, bit5 HVDCP_AUTONOMOUS, bit6 HVDCP_AUTH_ALG |
| 0x1365 | USBIN_LOAD_CFG | reg.h:297, bit reg.h:298 | bit4 ICL_OVERRIDE_AFTER_APSD (часть режима override ICL) |
| 0x1366 | USBIN_ICL_OPTIONS | reg.h:302, bits reg.h:303-305 | bit0 USBIN_MODE_CHG, bit1 USB51_MODE, bit2 CFG_USB3P0_SEL (режим ICL) |
| 0x1370 | USBIN_CURRENT_LIMIT_CFG | reg.h:307; кодировка qpnp-smb5.c:127-133 | **ICL**: байт × 50 мА (min 0, max 5000 мА) |
| 0x1380 | USBIN_AICL_OPTIONS_CFG | reg.h:309, bits reg.h:310-313 | bit7 SUSPEND_ON_COLLAPSE, bit4 AICL_PERIODIC_RERUN_EN, bit3 AICL_ADC_EN, bit2 AICL_EN |

### TYPEC (периферия 0x15, PPID 0x215)

| Адрес | Регистр | Источник | Назначение / биты |
|---|---|---|---|
| 0x1506 | TYPE_C_SNK_STATUS | reg.h:348, bits reg.h:349-357 | что обещает порт: bits6:4 SNK_DAM (500/1500/3000 мА), bits3:0 SNK_RP (STD/1P5/3P0/short) |
| 0x150B | TYPE_C_MISC_STATUS | reg.h:375, bits reg.h:376-381 | bit7 WATER_DETECTION, bit6 SNK_SRC_MODE, bit4 VBUS_ERROR, bit3 TCCDEBOUNCE_DONE, bit1 CC_ORIENTATION, **bit0 CC_ATTACHED** |

### MISC (периферия 0x16, PPID 0x216)

| Адрес | Регистр | Источник | Назначение / биты |
|---|---|---|---|
| 0x1651 | WD_CFG | reg.h:530, bits reg.h:531-533 | bit7 WATCHDOG_TRIGGER_AFP_EN, bit6 BARK_WDOG_INT_EN, **bit1 WDOG_TIMER_EN_ON_PLUGIN** |
| 0x1653 | SNARL_BARK_BITE_WD_CFG | reg.h:535, bits reg.h:536-545 | **bit7 BITE_WDOG_DISABLE_CHARGING**, bits6:4 snarl timeout, bits3:2 bark timeout, bits1:0 bite timeout (0x3 = 8 с; bark=16 с по MIN_WD_BARK_TIME reg.h:546) |

---

## 6. Формат результатов и как интерпретировать

### 6.1 Значения в реестре

Ключ: `HKLM\SYSTEM\CurrentControlSet\Services\elishbat\` (тот же, где лежит `Guard`; ФАКТ: elishbat пишет
диагностику именно сюда, elishbat.c:87).

| Имя | Тип | Смысл |
|---|---|---|
| `ChgDump` | DWORD | параметр: 0 = проба выключена (поведение как раньше), 1 = включена. Читается при старте драйвера; после 12 проходов драйвер сам пишет 0 |
| `ChgDumpN` | DWORD | номер сделанного прохода (1..12) |
| `ChgDumpT` | QWORD | системное время (FILETIME UTC) последнего прохода — для привязки к журналу |
| `ChgR_1006` … `ChgR_1653` | DWORD ×27 | снимок регистра: `0x000000XX` — байт регистра; `0x0000FFFF` — APID по PPID не найден (чтение не выполнялось); `0xFFFFxxxx` — ошибка статуса observer (xxxx = St & 0xFFFF: бит0 done, биты 3:1 — ошибки) |

Имена `ChgR_<адрес HEX4>`: 4 hex-цифры адреса в верхнем регистре, префикс `ChgR_` (ChgName, elishbat.c:373-379).

### 6.2 Интерпретация снимка (suspend / disable / ICL / FCC / FV / AICL / APSD / watchdog)

Порядок разбора одного прохода (ФАКТы по reg.h — §5; сопоставление с политикой Linux — `answer-charger.md` §2):

1. **Есть ли вход (VBUS):** `ChgR_1310` bit4 = 1 (USBIN_PLUGIN) — кабель физически; `ChgR_110B` bit0 —
   валидный источник питания; `ChgR_110B` bit4 (USE_USBIN) / bit3 (USE_DCIN) — какой путь реально используется;
   `ChgR_150B` bit0 (CC_ATTACHED) и bit4 (VBUS_ERROR) — состояние Type-C. Если bit4 в 0x1310 = 0, всё
   остальное — «без кабеля».
2. **Suspend (вход отключён программно):** `ChgR_1340` bit0 = 1 → USBIN в suspend, заряд с входа идти не будет
   (Linux снимает suspend записью 0 в этот бит — `answer-charger.md:30`; мы его только читаем). Косвенно
   `ChgR_110B` bit6 (USBIN_SUSPEND_STS) = 1 подтверждает suspend по факту. Если оба = 0 — вход активен.
3. **Disable (заряд запрещён):** `ChgR_1042` bit0 = 0 (CHG_DISABLE vote) — заряд выключен программно;
   `ChgR_1043` bit0 = 1 — пауза; `ChgR_1051` bit0 = 1 — inhibit (отдельный механизм, не enable).
   Фактическое состояние машины заряда — `ChgR_1006` bits2:0: 0 inhibit, 1..4 фазы заряда, 5 terminate
   (завершён), 6 pause, 7 disable. Сверка: enable=1 при state=7 означает конфликт/запрет от другого модуля.
4. **ICL (входной ток):** программа — `ChgR_1370` (байт × 50 мА, до 5 А); режим задействования —
   `ChgR_1366` (USBIN_MODE_CHG/USB51/USB3), `ChgR_1342` bit0 (override), `ChgR_1365` bit4 (override after APSD).
   Факт — `ChgR_1106` (ICL_MAX_STATUS) и `ChgR_1108` (AICL_ICL_STATUS). Если программа 500 мА, а факт 100 мА —
   кто-то ограничил (AICL/collapse/режим). SDP по политике дерева даёт 500 мА, UNKNOWN/FLOAT — 100 мА
   (`answer-charger.md:27`).
5. **FCC / FV (ток и напряжение заряда):** `ChgR_1061` = FCC/50 мА (до 8 А); `ChgR_1070` = (FV−3600 мВ)/10 мВ
   (до 4.79 В). Типичные значения Android DT: FCC 12.4 А → упирается в 8 А PM8150B (0xA0); FV 4.45/4.50 В →
   0x55/0x5A. Расхождение с ожиданиями = чужая политика или остаточная конфигурация.
6. **AICL:** включённость — `ChgR_1380` bit2 (AICL_EN), bit4 (periodic rerun), bit3 (ADC), bit7
   (suspend-on-collapse; по `answer-charger.md:32` у этого DT ожидается 0x14 по маске 0x9C). Результат —
   `ChgR_110A` bit0 (AICL_DONE), bit6 (SOFT_ILIMIT); сам ток — `ChgR_1108`. Сравнить «задано» (0x1370)
   с «получено» (0x1108): AICL мог опустить входной ток из-за просадки.
7. **APSD (тип источника):** `ChgR_1307` bit0 (DONE) — детекция завершена; bit5/bit6 — таймауты; bit4 —
   enumeration done. `ChgR_1308`: биты SDP/CDP/DCP/FLOAT/QC2/QC3 (один из). Плюс `ChgR_1506` — что обещает
   Type-C порт (Rp: 500/1500/3000 мА). Противоречие APSD-тип ↔ Rp — признак незавершённого PD/BC1.2.
8. **Watchdog:** `ChgR_1651` bit1 (WD запускается при подключении), bit6 (bark IRQ включён), bit7
   (AFP при trigger). `ChgR_1653` bit7 = 1 → bite отключает заряд (штатно для этого DT, `answer-charger.md:64`);
   bits1:0 = 3 → bite 8 с; bits3:2 — bark (16 с). Если WD включён (0x1651 bit1=1) и никто не пишет pet
   (`0x1643`, мы его не пишем) — заряд будет остановлен watchdog-ом; это видно по динамике state в 0x1006
   между проходами.
9. **Температура:** `ChgR_100D` (soft/hard/AFB лимиты) и `ChgR_1090` (включена ли HW JEITA; по
   `answer-charger.md:36` Linux её выключает — 0x1090 = 0 ожидаемо).
10. **Динамика:** сравнить проходы 1..12 по `ChgDumpN`/`ChgDumpT`: plugin (0x1310), смена APSD (0x1307/0x1308),
    AICL_DONE (0x110A), state (0x1006). Проба ничего не пишет в PMIC — изменения между проходами создаются
    только железом и штатными драйверами Windows/Android-загрузчиком.

**Что проба НЕ докажет (ФАКТ из `answer-charger.md:77`):** успешный PD-контракт, отсутствие стороннего writer,
причину watchdog bite по одной конфигурации. Настоящий заряд подтверждается устойчивым положительным током
батареи (Mw > 0 в QueryStatus) и ростом RemainingCapacity.

---

## 7. Как тестировать на устройстве

Делает координатор (агенту запрещены устройство и подпись). По `RUNBOOK.md`/правилам проекта:
одна правка на одну загрузку, первый запуск нового драйвера — под kd.

1. Подписать `out\elishbat-chgprobe.unsigned.sys` цепочкой `nvtbb-cert2` (osslsigncode, как в оригинальном
   build.sh) → получить `elishbat.sys`.
2. В Windows-загрузке (база boot_b) заменить установленный `elishbat.sys` (rename + grant на папку — правило 6
   CLAUDE.md) или установить драйвер заново; выставить параметр:
   `reg add "HKLM\SYSTEM\CurrentControlSet\Services\elishbat" /v ChgDump /t REG_DWORD /d 1`
   (если политика мешает — через `[scriptblock]::Create((Get-Content -Raw ...))`, см. правило 6).
3. Перезагрузить (одна правка = эта загрузка), кабель USB подключён заранее, kd запущен до загрузки
   (правило 3/5), **дисплей держать включённым** (при DispOff таймер опроса остановлен — см. риски).
4. Ждать ~3 минуты: 12 проходов × 15 с = 180 с (по условию «не более 12 раз»; при желании меньшей серии —
   достаточно 30–60 с, часть проходов уже будет). `ChgDump` сам станет 0 после 12-го.
5. Считать результат: `reg query "HKLM\SYSTEM\CurrentControlSet\Services\elishbat" /s` — смотреть
   `ChgDumpN` (сколько проходов), `ChgDumpT`, `ChgR_*` (снимок последнего прохода). Для динамики —
   считывать значения между проходами (например, раз в 30 с) руками: драйвер перезаписывает `ChgR_*`
   каждый проход, история не хранится.
6. Разобрать по §6.2. Особый интерес: `ChgR_1340` (suspend), `ChgR_1042` (disable), `ChgR_1307/1308` (APSD),
   `ChgR_1370/1108` (ICL задано/факт), `ChgR_1061/1070` (FCC/FV), `ChgR_1651/1653` (watchdog).
7. Откат: вернуть штатный `elishbat.sys` и/или `ChgDump=0` (при ChgDump=0 поведение идентично исходному).
   Отдельно учесть риск P8/KDNET (см. §8) — проба не трогает USB-стек, но первый запуск нового бинаря
   всё равно по правилам под kd.

---

## 8. Риски

| # | Риск | Оценка |
|---|---|---|
| 1 | Транзакция чтения пишет команду в MMIO observer (`O[0]`) — физически write в адресное окно, но не в регистр PMIC | ФАКТ: тот же приём, что в исходном elishbat (B:168 / новый :201); допустимо по `answer-charger.md:75` |
| 2 | Конкуренция с `qcspmi8250.sys` за observer/арбитр не доказана отсутствующей | ГИПОТЕЗА. Риск уже принят для текущих чтений Online/ChgState; проба добавляет 27 чтений в 12 проходах (≤324 транзакций). Объём мал, но исключить гонку нельзя |
| 3 | Остановка опроса при выключенном дисплее (`DispOff`, elishbat.c PollDpc/DispCb) — при погашенном экране проходы прерываются | ФАКТ поведения существующего таймера (задание просило пробу в «существующем таймере опроса»). Для пробы держать дисплей включённым |
| 4 | Если `ChgDump=1` забыть — после ребута пойдут новые 12 проходов | Управляемо: после 12 проходов драйвер пишет `ChgDump=0` в реестр (самоотключение сохраняется и после ребута) |
| 5 | BSOD при новом коде → Guard=1, следующий старт не поднимет устройство (штатная защита elishbat) | Новый код вызывается только при ChgDump=0 → нет (выход сразу), при ChgDump=1 — в PASSIVE_LEVEL work item под FastMutex; те же API (Zw*/Rtl*), что и Guard |
| 6 | Риск KDNET/USB при отключении кабеля (`answer-charger.md:72`, 0x101) | К пробе отношения не имеет (мы USB-стек не трогаем), но при вытаскивании кабеля во время пробы возможен обрыв kd — кабель не перетыкать |
| 7 | Значения `ChgR_*` перезаписываются каждый проход — истории нет | Принято по заданию (имена фиксированы). Для динамики считывать промежуточно |
| 8 | Реестр пишется 27+2 раза за проход с ZwFlushKey (до 12 проходов) | Нагрузка пренебрежима (рабочий поток, PASSIVE_LEVEL); сделано ради сохранности снимка при BSOD |

**Итог:** изменение минимально аддитивно (+94/−1 строк в elishbat.c), при `ChgDump=0` поведение идентично
исходному драйверу (кроме чтения одного DWORD реестра при старте). Записей в PMIC нет ни при каком режиме.

---

## 9. Итоговая сводка

- **Где:** `C:\elish-pc\work\dev\chg-probe\` (`src\elishbat.c`, `src\build.sh`, `diffs\`, `out\`).
- **Что:** параметр `ChgDump` (DWORD, default 0); при =1 — до 12 проходов чтения 27 регистров SMB5 (SID2)
  в существующем таймере 15 с (пауза ≥5 с), результаты `ChgR_*`/`ChgDumpN`/`ChgDumpT` в реестр рядом с `Guard`;
  APID по PPID 0x210/0x211/0x213/0x215/0x216; APID нет → 0xFFFF; ошибка статуса → 0xFFFFxxxx.
- **Как:** тот же механизм SPMI observer и тот же opcode чтения, что в elishbat (elishbat.c:163-212 по оригиналу);
  записей в PMIC/IRQ ack/APSD-AICL rerun/watchdog pet нет (§4).
- **Сборка:** `wsl bash /mnt/c/elish-pc/work/dev/chg-probe/src/build.sh` → `out\elishbat-chgprobe.unsigned.sys`
  (sha1 `394DD246D660C9A16CE7C3F660A670080D5C8550`, 13312 Б), без подписи (подпись — координатор).
- **Тест:** §7 — под kd, кабель заранее, дисплей включён, `ChgDump=1`, 3 минуты, `reg query … /s`, разбор §6.2.
'@
