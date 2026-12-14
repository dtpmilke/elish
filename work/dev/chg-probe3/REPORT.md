# chg-probe3 — устранение зависания пробы ChgDump (реестр под замком E->Lock)

Задача: исправить пробу зарядника так, чтобы зависание было невозможно: чтение 27 регистров SPMI
под замком в локальный массив, отпустить замок, запись в реестр БЕЗ ZwFlushKey одним сеансом на
проход (27 значений + N + T), только из PollWork. Всё остальное как в chg-probe2.

Песочница: `C:\elish-pc\work\dev\chg-probe3\`. Исходники скопированы из `chg-probe2\src\` по одному
файлу. **Оригиналы и chg-probe2 не изменялись** (все правки только в песочнице; FACT).

---

## 1. Что изменено (только `src\elishbat.c`, два ханка)

### 1.1 `RegSetVal` — убран ZwFlushKey (строки 103–114)

Было (chg-probe2, строки 112–114):
```c
    ZwSetValueKey(H, &N, 0, Type, Data, Size);
    ZwFlushKey(H);          /* ← блокировался в HvWriteLogFile */
    ZwClose(H);
```
Стало (строка 113):
```c
    ZwSetValueKey(H, &N, 0, Type, Data, Size);
    ZwClose(H);   /* без ZwFlushKey: флаш не нужен, а его HvWriteLogFile зависал */
```
Почему: именно `ZwFlushKey` → `NtFlushKey` → `CmpFlushHive` → `HvWriteLogFile` завис в
`KeWaitForMultipleObjects` (факт с устройства, kd !stacks 2026-11-05). Диагностические значения
не требуют немедленного сброса на диск — CM сам сбрасывает грязный куст.

### 1.2 `ChgDumpPass`/`ChgDumpPoll` — чтение под замком, запись после отпускания (строки 369–426)

Новая последовательность одного прохода (всё в `ChgDumpPass`, вызывается только из `ChgDumpPoll`,
тот — только из `PollWork`, строка 436):

1. **Чтение SPMI под `E->Lock` (FAST_MUTEX)** — строки 386–398: как раньше, FindApid + SpmiReadSt
   27 регистров, но в локальный массив `ULONG Val[27]`, без единого обращения к реестру.
2. **`ExReleaseFastMutex`** — строка 398.
3. **Запись в реестр БЕЗ замка и без ZwFlushKey** — строки 400–415: `ChgDumpN++`, `KeQuerySystemTime`,
   затем **один сеанс** (один `ZwOpenKey` … один `ZwClose`): 27 × `ChgR_*` + `ChgDumpN` + `ChgDumpT`.
   То есть один раз за проход (27 значений + N + T), не из IOCTL-пути BattC.

`ChgDumpPoll` (строки 417–426) — только ворота: флаг ChgDump, лимит 12 проходов, пауза 5 с,
вызов ChgDumpPass, финальная запись `ChgDump=0` при достижении лимита (RegSetVal, теперь без флаша).

Сохранено как в chg-probe2: ChgDump=0 по умолчанию (`RegGet(L"ChgDump", 0)`, строка 495),
CHG_DUMP_MAX=12, CHG_DUMP_GAP=5, только чтение SPMI (единственный opcode EXT_READL
`(1<<27)|((addr&0xFF)<<4)`, строка 192 — записи в PMIC нет), база pre-pwr. Если SPMI не смаплен —
как и раньше, счётчик N/T тем не менее пишутся (n=0, ChgR_* пропускаются).

**E->Lock — FAST_MUTEX** (`ExInitializeFastMutex(&E->Lock)`, строка 542 AddDevice).

---

## 2. Доказательство п.2: elishbat+0x298c / +0x1d74 / +0x2e50 в chgprobe2 и «нет Zw* под замком»

### 2.1 Идентификация адресов chgprobe2 (ФАКТ)

По `chg-probe2\out\elishbat-chgprobe2.map` (base 0x140000000) и дизассемблировке
`elishbat-chgprobe2.unsigned.sys` (llvm-objdump):

| kd-адрес | RVA | Функция (map) | Инструкция | Что это |
|---|---|---|---|---|
| elishbat+0x298c | 0x28e4+0xA8 | `RegSetVal` (0x28e4) | `0x2988: blr x8`, x8 = `[x8,#0x400]` = `__imp_ZwFlushKey` (map: 0x3400), return addr **0x298c** | **RegSetVal → ZwFlushKey** (поток пробы, возврат из NtFlushKey) |
| elishbat+0x1d74 | 0x1d38+0x3C | `Refresh` (0x1d38) | `0x1d70: blr x8`, x8 = `[x8,#0x310]` = `__imp_ExAcquireFastMutex` (map: 0x3310), return addr **0x1d74** | **захват замка E->Lock** (ExAcquireFastMutex → KeWaitForSingleObject внутри nt) |
| elishbat+0x2e50 | 0x2e28+0x28 | `QueryStatus` (0x2e28) | `0x2e4c: bl 0x140001d38` (Refresh), return addr **0x2e50** | вызов Refresh из QueryStatus (IOCTL-путь BattC) |

Дополнительно (ФАКТ, дизассемблировка chgprobe2): в `PollWork` (ChgDumpPass встроен,
0x14000196c–0x140001d38) вызов `RegSetVal` — `0x1a8c: bl 0x1400028e4` — находится **между**
`ExAcquireFastMutex` (`0x1a00: blr x8`, x0=E+0x90=&E->Lock) и `ExReleaseFastMutex`
(`0x1b6c: blr x8`, `__imp_ExReleaseFastMutex` 0x3328). Т.е. вся цепочка RegSetVal→ZwFlushKey
выполнялась, удерживая E->Lock — это и есть корень зависания: поток пробы держал FAST_MUTEX и
завис в HvWriteLogFile, а QueryStatus→Refresh ждал тот же замок в +0x1d74.

### 2.2 В новой версии в контексте, держащем E->Lock, нет вызовов Zw* (ФАКТ)

Дизассемблировка `chg-probe3\out\elishbat-chgprobe3.unsigned.sys` (map прилагается). Захват/отпуск
замка (все `blr` через IAT: `__imp_ExAcquireFastMutex`=0x3310, `__imp_ExReleaseFastMutex`=0x3328):

| Регион (map) | Acquire | Release | Вызовы между acquire и release |
|---|---|---|---|
| `Refresh` (RVA 0x1e8c) | `0x1ec4: blr x8` (0x3310) | `0x2004: br x1` (tail-call 0x3328) | `bl ReadCell` ×2 (0x22c0), `blr` KeStallExecutionProcessor (0x420) в циклах SPMI — **только MMIO + stall** |
| `PollWork` с встроенным ChgDumpPass-чтением (RVA 0x196c) | `0x1a00: blr x8` (0x3310) | `0x1b00: blr x8` (0x3328) | FindApid (инлайн, чтение SpCore), SpmiReadSt (инлайн: запись opcode в SpObs, чтение статуса/данных), `blr` KeStallExecutionProcessor — **ни одного Zw\*** |

Все вызовы Zw\* в новом бинарнике (все через IAT: ZwOpenKey 0x3408, ZwSetValueKey 0x3410,
ZwFlushKey 0x3400, ZwClose 0x33f8):

| Адрес | Импорт | Где | Под замком? |
|---|---|---|---|
| `0x1b70` | ZwOpenKey | сеанс записи ChgDumpPass (27+N+T), **после** release 0x1b00 | нет |
| `0x1c1c, 0x1c54, 0x1c80` | ZwSetValueKey ×(27+N+T цикл) | там же, после 0x1b00 | нет |
| `0x1c90` | ZwClose | там же | нет |
| `0x1d00` | ZwOpenKey | финальный ChgDump=0 (RegSetVal инлайн в PollWork) | нет |
| `0x1d28` | ZwSetValueKey | там же | нет |
| `0x1d38` | ZwClose | там же | нет |
| `0x2268` | ZwOpenKey | `GuardSet` (crash-guard, не проба) | нет (вызывается из Start и из PollWork вне замка) |
| `0x2290` | ZwSetValueKey | GuardSet | нет |
| **`0x22a0`** | **ZwFlushKey** | **только GuardSet** (единственный оставшийся флаш) | нет |
| `0x22b0` | ZwClose | GuardSet | нет |

**Ни один вызов Zw\* не находится между ExAcquireFastMutex и ExReleaseFastMutex.** Более того,
`ZwFlushKey` вовсе исчез из пути пробы (RegSetVal инлайнился в PollWork — в map символа RegSetVal
больше нет; тело сеанса 0x1b20–0x1c90 не содержит `__imp_ZwFlushKey`). Оставшийся ZwFlushKey в
GuardSet — не проба и не под замком (HYPOTHESIS: при зависании флаша GuardSet затормозится только
work item PollWork, опрос батареи через QueryStatus→Refresh продолжится — E->Lock там удерживается
только на время MMIO-чтений).

Путь IOCTL BattC (`QueryStatus` RVA 0x2eb4, `QueryInformation` 0x2c00, `QueryTag` 0x2bb4) вызывает
только `Refresh`/`Totals` — **записей в реестр оттуда нет** (и не было) — требование «не из
IOCTL-пути BattC, а только из PollWork» выполнено: единственная запись пробы — из
PollWork→ChgDumpPoll→ChgDumpPass (строка 436).

---

## 3. Diff chg-probe2 → chg-probe3

Полный unified diff: **`diffs\elishbat.c.diff`** (2 ханка: RegSetVal -1/+1 строка;
ChgDumpPass/ChgDumpPoll переписаны: −32/+51). Кратко:

```diff
     ZwSetValueKey(H, &N, 0, Type, Data, Size);
-    ZwFlushKey(H);
-    ZwClose(H);
+    ZwClose(H);   /* без ZwFlushKey: флаш не нужен, а его HvWriteLogFile зависал */
```
```diff
-    ULONG i, Apid, V, St;
-    if (!E->SpCore || !E->SpObs) return;
-    ExAcquireFastMutex(&E->Lock);
-    for (...) { ...считать...; ChgName(N, Reg[i]); RegSetVal(N, ...); }
-    ExReleaseFastMutex(&E->Lock);
+    ULONG Val[27]; ... n = 27; if (!E->SpCore || !E->SpObs) n = 0;
+    if (n) { ExAcquireFastMutex(&E->Lock);
+             for (...) { ...считать в Val[i]... }        /* без реестра */
+             ExReleaseFastMutex(&E->Lock); }
+    E->ChgDumpN++; KeQuerySystemTime(&T);
+    ZwOpenKey(...); for (i=0;i<n;i++) ZwSetValueKey(ChgR_*);
+    ZwSetValueKey(ChgDumpN); ZwSetValueKey(ChgDumpT); ZwClose(H);   /* один сеанс */
```
ChgDumpPoll: убраны N++/запись N/T (перенесены в ChgDumpPass); остались ворота + финальный ChgDump=0.

Другие файлы: `src\build-chg.sh` — только переименование выходов chgprobe2→chgprobe3 (копия в
песочнице). `elishbat.c.git-014ce65`, `elishbat.c.git-raw`, `build-base.sh`, `build.sh` — скопированы
без изменений.

---

## 4. SHA1 артефактов и сборка

| Артефакт | SHA1 | Размер |
|---|---|---|
| `out\elishbat-chgprobe3.unsigned.sys` | `02AEDB4135505EBF11386AA2150265A179C1A566` | 12800 |
| `out\elishbat-chgprobe3.map` | `15462CAC44AED71B2F74C3F7CA3415B0073A0A1F` | 7895 |
| `src\elishbat.c` | `D10E3D61DC7D8F424280CC4C603FEF2BDEDF92E4` | 25844 |
| `diffs\elishbat.c.diff` | `10BB9B3282B886C1DA51C26B81A8AB4EBE90E31D` | — |
| (справочно) `chg-probe2\src\elishbat.c` | `8F4808EFAE21A9FE85E0E13895D247A7FA57F0EE` | 24856 |

Сборка: `wsl bash src/build-chg.sh` (clang-cl aarch64 /kernel /O2 /Gy + lld-link, WDK 10.0.28000) —
**успешна, ошибок 0** (`error:` в `out\build.log` — 0 совпадений). 17 warnings — все из заголовков
WDK (intrin_type/visibility/no_init_all/forward-enum/unused-but-set), как и в chgprobe2; своих
предупреждений нет. Лог: **`out\build.log`**.

---

## 5. Как тестировать на устройстве

1. Координатор: подписать `elishbat-chgprobe3.unsigned.sys` (nvtbb-cert2) → `elishbat.sys`.
2. Замена установленного драйвера (rename + grant на папку), перезагрузка **под kd** (одна правка
   на одну загрузку).
3. Включить пробу: DWORD **ChgDump=1** в ключе службы elishbat; перезапустить устройство/драйвер.
4. Проверка зависания устранено: через 5–20 с в том же ключе появляются ChgR_* и `ChgDumpN` растёт;
   **параллельно опрос батареи не встаёт** — `BattCQueryStatus`/`QueryStatus` отвечают, в kd у
   потоков BattC нет ожидания `KeWaitForSingleObject` на E->Lock. Контроль: `!stacks` — поток пробы
   не должен застревать в `NtFlushKey`/`HvWriteLogFile` (флаша больше нет).
5. После 12 проходов (ChgDumpN=12) драйвер сам выставит ChgDump=0.

---

## 6. Риски

- **HYPOTHESIS**: без ZwFlushKey значения ChgR_*/N/T могут не доесть до диска при немедленном
  BSOD/сбое питания (CM сбрасывает куст лениво). Для диагностики это приемлемо; для Guard
  флаш сохранён (это защита от цикла падений — её семантика не менялась).
- **HYPOTHESIS**: если CM-флаш куста сам зависнет (та же причина, что была), то затормозится только
  work item PollWork (запись пробы) — опрос батареи через IOCTL-путь не пострадает, т.к. E->Lock
  там удерживается только на время MMIO-чтений (мкс–мс, с ограничением циклов).
- Регион записи (27 значений) — до ~27 вызовов ZwSetValueKey подряд вне замка; при большой
  нагрузке на CM возможна пауза PollWork до секунд (не деградация батареи).
- Поведение при несмапленном SPMI сохранено (N/T пишутся, ChgR_* пропускаются) — как в chgprobe2.
- Сравнение с запасным поведением I2C/батареи не выполнялось (это не менялось).
