# D4 elishtsens — драйвер температуры TSENS (только чтение)

**Дата:** 2026-11-05. **Агент:** mimo-dev (d4-tsens). **Задача:** блок D4 «elishtsens», слой 3.
**Каталог:** `C:\elish-pc\work\dev\d4-tsens\`. Оригиналы в `data\`, `docs\` не менялись (новый драйвер, копий в
`data\share\src\elishtsens\` нет — писался с нуля по разбору `work\mimo\src-tsens.report.md` и стилю
`data\share\src\elishbat\elishbat.c`, только чтение образцов).

---

## D4b — исправление двух ошибок (2026-11-05, сверка)

**Задача:** исправить гонку use-after-unmap в PollDpc/Stop и логику Guard-счётчика (GoodPolls).
Ничего кроме этих трёх мест не менялось.

### D4b-1. Гонка use-after-unmap (PollDpc → PollWork → Stop → HwFree)

**Суть ошибки (ФАКТ):** старый PollDpc проверял `E->Started` и только потом делал
`InterlockedExchange(&WorkBusy,1)`. DPC, прошедший проверку `Started` до Stop, но выставивший
`WorkBusy=1` после того, как Stop увидел `WorkBusy==0`, ставил work item, который читал
размапленную память (HwFree уже выполнен).

**Исправление:** порядок инвертирован — сначала захват WorkBusy (CAS), потом проверка Started.
В Stop порядок уже был корректен (Started=FALSE → KeCancelTimer → KeFlushQueuedDpcs →
ждать WorkBusy==0 → HwFree) — не менялся.

**Почему это надёжно:**
1. DPC делает `InterlockedCompareExchange(&WorkBusy, 1, 0)` — если уже 1, выходит (work идёт).
2. Если CAS прошёл (WorkBusy=1), DPC проверяет `Started`. Если FALSE — сбрасывает WorkBusy=0
   и выходит, work item не ставится.
3. Если `Started=TRUE` — ставит work item. Stop гарантированно увидит WorkBusy=1 (CAS до
   проверки Started, Started=FALSE записывается до ожидания) и дождётся завершения PollWork.
4. KeFlushQueuedDpcs гарантирует, что DPC, начавшийся до Stop, завершился до момента ожидания
   WorkBusy. Если DPC уже прошёл CAS и увидел Started=FALSE — WorkBusy уже сброшен в 0.
5. PollWork проверяет `Started` в начале (не читает железо при FALSE), всегда сбрасывает
   WorkBusy=0 в конце.

```diff
--- a/elishtsens.c (PollWork + PollDpc, было :169-182)
+++ b/elishtsens.c (PollWork + PollDpc, стало :171-187)
 static VOID PollWork(PDEVICE_OBJECT Dev, PVOID Ctx)
 {
     PEXT E = (PEXT)Ctx;
     UNREFERENCED_PARAMETER(Dev);
-    DoPoll(E);
-    if (E->GoodPolls < 3 && ++E->GoodPolls == 3) GuardSet(0);
+    if (E->Started) {                                        /* остановлен — железо не трогаем */
+        if (DoPoll(E) && E->GoodPolls < 3 && ++E->GoodPolls == 3) GuardSet(0);
+    }
     InterlockedExchange(&E->WorkBusy, 0);
 }
 static VOID PollDpc(PKDPC Dpc, PVOID Ctx, PVOID A1, PVOID A2)
 {
     PEXT E = (PEXT)Ctx;
     UNREFERENCED_PARAMETER(Dpc); UNREFERENCED_PARAMETER(A1); UNREFERENCED_PARAMETER(A2);
-    if (E->Started && !InterlockedExchange(&E->WorkBusy, 1)) IoQueueWorkItem(E->Work, PollWork, DelayedWorkQueue, E);
+    if (InterlockedCompareExchange(&E->WorkBusy, 1, 0) != 0) return;   /* work уже идёт */
+    if (!E->Started) { InterlockedExchange(&E->WorkBusy, 0); return; } /* Stop: не ставим work */
+    IoQueueWorkItem(E->Work, PollWork, DelayedWorkQueue, E);
 }
```

Stop (порядок не менялся, :250-261) — для справки:
```
Started=FALSE → KeCancelTimer → KeFlushQueuedDpcs → while(WorkBusy) delay → HwFree
```

### D4b-2. Guard-счётчик: только валидные опросы

**Суть ошибки (ФАКТ):** Guard снимался после 3 любых завершений PollWork, даже если ни один
сенсор не имел VALID. Должно — после 3 опросов, где AnyValid (ValidMask ≠ 0).

**Исправление:** DoPoll возвращает `BOOLEAN AnyValid`; GoodPolls увеличивается только при
`DoPoll() == TRUE`. Проверка Started в начале PollWork (D4b-1) одновременно не даёт
PollWork трогать железо после Stop.

```diff
--- a/elishtsens.c (DoPoll, было :143)
+++ b/elishtsens.c (DoPoll, стало :142-144)
-/* Один проход: DWORD на каждый включённый сенсор + ValidMask + Status (всё в Readings). */
-static VOID DoPoll(PEXT E)
+/* Один проход: DWORD на каждый включённый сенсор + ValidMask + Status (всё в Readings).
+   Возвращает AnyValid (хотя бы один сенсор с VALID) — для Guard-счётчика. */
+static BOOLEAN DoPoll(PEXT E)

--- a/elishtsens.c (конец DoPoll, было :166-167)
+++ b/elishtsens.c (конец DoPoll, стало :166-168)
     WriteDword(E->RdKey, L"ValidMask", vm);
     WriteSz(E->RdKey, L"Status", AnyValid ? L"ok" : (AnyReady ? L"no-valid" : L"not-ready"));
+    return AnyValid;
 }
```

### Итоговый sha1 после D4b

| Файл | SHA1 | Размер |
|------|------|--------|
| `elishtsens.c` | `E117ED26F4D032470BC4C9489059313EC8A3445F` | 14941 |
| **`out/elishtsens.unsigned.sys`** | **`8F7F9B4FA2E2746049C2EE6739B454302217F68B`** | 8704 |

Сборка: `wsl bash /mnt/c/elish-pc/work/dev/d4-tsens/build.sh` — clang-cl + lld-link.
**Результат: успех.** 17 предупреждений — все из заголовков WDK (тот же класс, что и до правки),
в elishtsens.c предупреждений нет. Ошибок нет.

---

## 1. Что сделано

WDM-драйвер `elishtsens.sys` (ROOT\ELISHTSENS, demand-start): мапит 4 окна TSENS (только чтение),
опрашивает Sn_STATUS раз в 2 с, пишет милли°C в `HKLM\SYSTEM\CurrentControlSet\Services\elishtsens\Readings`.
**Ни одной записи в регистры TSENS, прерываний нет, SCM нет.**

| # | Что | Где (elishtsens.c) | Детали | Источник факта |
|---|-----|--------------------|--------|----------------|
| 1 | Маппинг 4 окон, PAGE_READONLY\|PAGE_NOCACHE | :116-120, :196-197 | SROT0 0xC222000, TM0 0xC263000, SROT1 0xC223000, TM1 0xC265000, по 0x1000 (DT-размер SROT 0x4 не покрывает CTRL на +0x4 — src-tsens.report.md:80) | live.dts:8002-8021 (reg-пары srot/tm) |
| 2 | Старт: SROT+0x4 (TSENS_EN бит0, маска сенсоров биты 3..18), TM+0xe4 TRDY бит3 | :203-207 | TSENS_EN=0 → `Status=not-initialized`, TM не читается, таймер не стартует (:223-230) | tsens2xxx.c:58 (`TSENS_EN BIT(0)`), :61-62 (`TSENS_CTRL_SENSOR_EN_MASK (n>>3)&0xffff`), :64-65 (`TRDY +0xe4`, `FIRST_ROUND_COMPLETE BIT(3)`), :90-96 (проверка TSENS_EN, иначе -ENODEV) |

Трактовка (решение, ГИПОТЕЗА о смысле ТЗ): «TSENS_EN=0 → not-initialized» действует на контроллер —
тот, у кого бит 0, пропускается целиком (его TM не читается). `Status=not-initialized` пишется,
когда выключены **оба**; если выключен один — опрашивается второй, его сенсоры в ValidMask есть,
чужих бит в маске нет.
| 3 | Опрос раз в 2 с (KTIMER/DPC → work item PASSIVE) | :242, :169-175, :177-183 | `POLL_SEC 2`; первый опрос сразу в Start (:233), как Refresh в elishbat | ТЗ; elishbat.c:331-353 (схема таймера) |
| 4 | Чтение канала: TM+0xa0+4n, бит21 VALID, [11:0] со знаком (0x800), до 3 перечитываний | :143-166, :126-131 | `милли°C = code*100`; VALID нет после 3 чтений → DWORD всё равно пишется (последний код), бит ValidMask = 0 | tsens.h `TSENS_TM_SN_STATUS(n) (n)+0xa0`; tsens2xxx.c:55-56 (`SN_STATUS_VALID_BIT BIT(21)`, `LAST_TEMP_MASK 0xfff`), :59-60 (`CODE_SIGN_BIT 0x800`, `SCALE_DECI_MILLIDEG 100`), :73-86 (`msm_tsens_convert_temp`), :296-333 (3 чтения в `tsens2xxx_get_temp`) |
| 5 | TRDY перед чтением сенсоров (порядок Xiaomi) | :150-151 | TRDY бит3 = 0 → сенсоры контроллера в этом проходе не читаются (валидность 0) | tsens2xxx.c:296-302 (TRDY перед Sn_STATUS) |
| 6 | Реестр Readings: DWORD на включённый сенсор + ValidMask + Status | :161, :165-166, :225-226 | имена — thermal-zones live.dts без `-usr` (:41-48); ValidMask: бит 0-15 tsens0 ch0-15, 16-31 tsens1 ch0-15; Status: `ok`/`no-valid`/`not-ready`/`not-initialized` | live.dts:433-1004 (thermal-sensors = <phandle ch>) |
| 7 | Guard от цикла падений | :73-95, :194, :174 | Guard=1 до чтения железа, =0 после 3 удачных опросов; при Guard=1 на старте — отказ стартовать (Code 10, сброс Guard=0) | elishbat.c:60-85, :341, :414-415 |
| 8 | OneShot=1 — «шаг 0» | :221, :234-238 | один DoPoll в Start, таймер не запускается, Guard сразу 0 | ТЗ |
| 9 | INF + установка root-устройства demand-start | `elishtsens.inf`, `elishtsens_system.cmd`, `INSTALL.md` | System class, StartType=3; запись Enum от SYSTEM через schtasks (как elishbat) | elishbat_system.cmd, install.cmd релиза 1.1 (`data\xe\elish-release\elish-drivers-1.1`) |

### Карта каналов (ФАКТ, сверена по live.dts самостоятельно)

`thermal-sensors = <phandle ch>`; tsens0 = 0x19, tsens1 = 0x1a (live.dts:8011, :8022):

| ch | tsens0 (TM0 0xC263000) | строка зоны | tsens1 (TM1 0xC265000) | строка зоны |
|----|------------------------|-------------|------------------------|-------------|
| 0x00 | aoss0 | :433 | aoss-1 | :801 |
| 0x01 | cpu-0-0 | :456 | cwlan | :824 |
| 0x02 | cpu-0-1 | :479 | video | :847 |
| 0x03 | cpu-0-2 | :502 | ddr | :870 |
| 0x04 | cpu-0-3 | :525 | q6-hvx | :893 |
| 0x05 | cpuss-0 | :548 | camera | :916 |
| 0x06 | cpuss-1 | :571 | cmpss | :939 |
| 0x07 | cpu-1-0 | :594 | npu | :962 |
| 0x08 | cpu-1-1 | :617 | gpuss-1 | :985 |
| 0x09 | cpu-1-2 | :640 | (нет в DT → ts1-ch09) | — |
| 0x0a | cpu-1-3 | :663 | (ts1-ch0a) | — |
| 0x0b | cpu-1-4 | :686 | (ts1-ch0b) | — |
| 0x0c | cpu-1-5 | :709 | (ts1-ch0c) | — |
| 0x0d | cpu-1-6 | :732 | (ts1-ch0d) | — |
| 0x0e | cpu-1-7 | :755 | (ts1-ch0e) | — |
| 0x0f | gpuss-0 | :778 | (ts1-ch0f) | — |

Совпадает с картой src-tsens.report.md:37-48 и ТЗ (gpuss-0 = tm0 ch 0x0f, gpuss-1 = tm1 ch 0x08,
ddr = tm1 ch 0x03). Значения `<0x19 0x0N>` / `<0x1a 0x0N>` вычитаны из каждой зоны (выборочно
проверены повторно: aoss0 :437 `<0x19 0x00>`, gpuss-0 :781 `<0x19 0x0f>`, gpuss-1 :989 `<0x1a 0x08>`,
ddr :873 `<0x1a 0x03>`).

---

## 2. Полный diff

Файл: **`changes.diff`** (584 строки, unified diff): новый `elishtsens.c` (diff /dev/null), `build.sh`
против `data\share\src\elishbat\build.sh` (убрана подпись osslsigncode и battc.lib, OUT=./out),
новые `elishtsens.inf`, `elishtsens_system.cmd`, `INSTALL.md`. Исходник целиком — `elishtsens.c` (363 строки).

Ключевые фрагменты (полный diff — в changes.diff):

```diff
+ #define TSENS0_SROT   0xC222000ull
+ #define TM0_BASE      0xC263000ull
+ #define TSENS1_SROT   0xC223000ull
+ #define TM1_BASE      0xC265000ull
+ #define REG_CTRL      0x4    /* SROT: бит0 TSENS_EN, биты 3..18 маска сенсоров */
+ #define REG_TRDY      0xe4   /* TM: бит3 «first round complete» (Xiaomi) */
+ #define REG_SN        0xa0   /* TM+0xa0+4n: Sn_STATUS */
```

```diff
+ static LONG CodeToMilli(ULONG Code)   /* 12 бит со знаком (0x800), деци°C → милли°C */
+ {
+     LONG C = (LONG)(Code & SN_CODE_MASK);
+     if (C & SN_SIGN_BIT) C |= ~(LONG)SN_CODE_MASK;
+     return C * 100;
+ }
```

```diff
+     for (n = 0; n < 3; n++) {                          /* до 3 перечитываний */
+         code = Rd32(T->Tm, REG_SN + 4 * ch);
+         if (code & SN_VALID_BIT) { Valid = TRUE; break; }
+     }
+     WriteDword(E->RdKey, kName[t][ch], (ULONG)CodeToMilli(code));
```

```diff
+     if (!E->Tc[0].Online && !E->Tc[1].Online) {
+         /* TSENS_EN=0: без чтения TM, без таймера — честно «not-initialized» (SCM-reinit не делаем) */
+         WriteDword(E->RdKey, L"ValidMask", 0);
+         WriteSz(E->RdKey, L"Status", L"not-initialized");
```

---

## 3. SHA1 выходных файлов

*(Значения ниже — для исходной сборки до D4b. Актуальные sha1 после исправлений — в разделе «D4b» выше.)*

| Файл | SHA1 (до D4b) | Размер |
|------|------|--------|
| `elishtsens.c` | `27737CD8EA2B111A1F7AEC6FB4EDC43B28E5B384` | 14522 |
| `build.sh` | `C90D60E765828124B7EE53E277E46D26075DF172` | 1189 |
| `elishtsens.inf` | `DC56B6D9EEF22D9B82D14D4302149FF2C094AE0A` | 1073 |
| `elishtsens_system.cmd` | `4BA3F3E9884C0184881CBF52C67B611EC6C56373` | 2446 |
| `INSTALL.md` | `DFF5A739031E17874E1A88EBD21007F9152B2E49` | 4510 |
| **`out/elishtsens.unsigned.sys`** | **`ACEAF048874454F9FC448DC0F46D89BC13C55BEA`** | 8704 |
| `out/elishtsens.map` | `E80F2E2481C4879DF2939882614939BAEA80E82E` | 10150 |
| `changes.diff` | `FCB2AD14438B1AEF9718A3B2FE5BF4A4C3201098` | — |
| `verify_out.py` | `6A96280B3F5F5FD96F347FDB258AA530F16DC3BD` | — |

### Сборка (WSL Ubuntu-24.04)

`wsl bash /mnt/c/elish-pc/work/dev/d4-tsens/build.sh` — clang-cl + lld-link, пути WDK как в
elishbat build.sh (`~/winsdk/microsoft.windows.wdk.arm64.10.0.28000.2526`, SDK `…sdk.cpp…2957`,
`V=10.0.28000.0`). **Результат: успех**, `out/elishtsens.unsigned.sys` 8704 байт, PE machine 0xAA64
(ARM64, проверено verify_out.py). **Подписи нет** (запрещена; подпись — координатор).

**Предупреждения компилятора: 17, все из заголовков WDK** (arm64_neon.h `intrin_type`, wdm.h
`visibility`/`enum-forward`, ntddk.h `no_init_all` и т.п. — тот же класс, что и при сборке elishbat).
**В elishtsens.c предупреждений нет. Ошибок нет.** Линковка чистая: импорты только `ntoskrnl.exe`
(map: MmMapIoSpaceEx, MmUnmapIoSpace, ZwOpenKey/ZwCreateKey/ZwSetValueKey/ZwFlushKey/ZwClose,
RtlQueryRegistryValues/RtlCopyUnicodeString/RtlInitUnicodeString/RtlZeroMemory, ExAllocatePool2/
ExFreePoolWithTag, Io*, Ke*, Po*); entry point DriverEntry. hal.lib подключён как у elishbat
(не используется, безвреден).

---

## 4. Как проверить на планшете

Установка: `INSTALL.md` (копия .sys → `System32\drivers`, служба Start=3, Enum ROOT\ELISHTSENS\0000
через `elishtsens_system.cmd` от SYSTEM, перезагрузка). **Первый запуск — под kd** (правило 3);
это read-only-драйвер, риск низкий, но MMIO-чтение TSENS из нового кода — первое в проекте.

Проверка (PowerShell на планшете):

```powershell
Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens\Readings | Format-List
```

Ожидаемые значения (ФАКТ — формат; ГИПОТЕЗА — диапазоны):
- `Status = ok` — ФАКТ (значение пишется каждые 2 с).
- `ValidMask` ≠ 0; бит 15 = gpuss-0, бит 24 = gpuss-1, бит 19 = ddr, биты 1-6/7-14 = CPU — ФАКТ (раскладка).
- `cpu-0-0`…`cpu-1-7`, `cpuss-0`, `cpuss-1`, `gpuss-0`, `gpuss-1`, `ddr`, `video`, `aoss0`, `aoss-1` —
  DWORD милли°C: **25000…60000 (25–60 °C) на CPU/GPU в покое** — ГИПОТЕЗА (норма из ТЗ;
  код уже в дециградусах без калибровки, src-tsens.report.md:27-31, так что реальная погрешность
  не оценена; 200000 = 200 °C — мусор, остановиться).
- `OneShot=1` → значения появляются один раз, таймер стоит (шаг 0); `OneShot=0`/нет → обновление раз в 2 с.
- В kd при старте: `!devnode` без ошибок, `Get-Service elishbat,elishusb,...` — регресс не нужен
  (драйвер новый, ничего не перехватывает), но правило регресса после загрузки выполняем.
- `Status = not-initialized` → TSENS_EN=0 (бит0 SROT+0x4). ГИПОТЕЗА (src-tsens.report.md:60):
  на нашей загрузке (fastboot boot UEFI, без Android) бит может быть 0 — тогда драйвер честно
  пишет not-initialized и TM не трогает; лечится не драйвером (нужен TZ-reinit через SCM —
  из Windows не делать, см. риски).
- `Status = not-ready` → TRDY бит3 = 0 у всех Online (первый обход TSENS не завершён); `no-valid` →
  TRDY есть, но VALID ни на одном сенсоре за 3 чтения.

Откат: `INSTALL.md` (disable/remove устройство → `elishtsens_system.cmd uninstall` от SYSTEM →
удалить службу и .sys). Guard-сбой (Code 10 / 0xC0000182) → `Guard=0` + `pnputil /restart-device`
(как elishbat, NOTES.md:90).

---

## 5. Риски

1. **ГИПОТЕЗА: чтение MMIO TSENS из Windows безопасно** — так заключает src-tsens.report.md:56
   (все доступы readl, RMW-гонок нет), но первый живой опыт чтения TSENS именно с нашего UEFI-образа
   отсутствует (был SError от IPCC из kd — :62). Минимизация: только 4 известных окна, только чтение,
   TM читается лишь при TSENS_EN=1 и TRDY бит3=1. Первый запуск — под kd.
2. **ГИПОТЕЗА: qcpep может трогать TSENS в PEP-путях** (src-tsens.report.md:54, NSTC упоминает
   TSENS-ID). Наши чтения конкурентны только на чтение — безопасно (ibid.), но значения могут
   дёргаться, если qcpep что-то пишет (у нас — нет).
3. **ГИПОТЕЗА: TSENS_EN взведён TZ на старте** (src-tsens.report.md:60). Если 0 — драйвер откажется
   читать (not-initialized), температур не будет до решения на уровне прошивки/TZ.
4. Формат кода без ПО-калибровки подтверждён двумя независимыми источниками (Xiaomi + mainline),
   но погрешность против реальной температуры на elish не измерена (ожидание 25–60 °C — норма ТЗ).
5. `StartOverride`: драйвер demand-start (Start=3) — понижение загрузочных драйверов (правило 7)
   его не касается, но после загрузки старых образов правило регресса выполняем.

---

## 6. Что не сделано (по ТЗ — вне объёма)

- **Не писал** в регистры TSENS (INT_EN/MASK/пороги/CTRL), не вызывал SCM TSENS_INIT_ID, не
  привязывался к TZ-устройствам (QCOM255C…) вместо qcpep — запрещено планом (FOUNDATION-PLAN:62).
- Нет IOCTL-интерфейса (ТЗ: только реестр) — утилита может читать Readings напрямую.
- Нет SSDT `_TMP`/`_PSV` (фаза B, слой 3 позже) и thermal-интерфейса qcpep (вариант C отчёта — не брали).
- Подпись .sys и каталог .cat — координатор (нам запрещена).
- Опрос останавливается не «на дисплей off» (elishbat так умеет): для2 с опроса не критично, по ТЗ не требуется.
- Утилита-конвертер милли°C → °C не писалась (PowerShell: `[int]$v/1000`, DWORD со знаком).
