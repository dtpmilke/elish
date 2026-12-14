# thermal-ctl3 — ложные ступени elishtsens tc2: причина и исправление

**Дата:** 2026-11-06 13:19 (ПК, `C:\elish-pc`).
**Исполнитель:** deepseek-dev, песочница `C:\elish-pc\work\dev\thermal-ctl3`.
**Задание:** найти и исправить причину ложных ступеней ограничения в `elishtsens` tc2
(`ThermCtl=1`); добавить диагностику в `Readings`; исправить маску big; не менять
поведение при `ThermCtl=0`; собрать `out\elishtsens-tc3.unsigned.sys`.
**Исходник:** `C:\elish-pc\work\dev\thermal-ctl2\src\elishtsens.c`
(sha1 `43693F9B3A6379BF26397AD5D0C942528DFDEC9D`, 32024 байта) скопирован в песочницу
по одному файлу; оригинал не тронут (sha1 до/после совпал, §7).

**Итог (кратко):**

- **Причина найдена:** в `StageUpdate` tc2 у `switch (*St)` нет `case 0`; ступень 0
  попадает в `default` (ветку снижения 3→2) и на холодном CPU сразу становится 2.
  Это не датчики и не масштаб: `StageRaw(48000) == 0`, а ступень меняет сам автомат.
- **Исправлено:** восстановлен `case 0`; `default` больше не перехватывает 0.
- **Маска big:** `0xff00` → `0x7f80` (cpu-1-0..7, ch7..14; без gpuss-0 ch15).
- **Диагностика:** 9 DWORD в `Readings` — `StageT_*`, `StageRaw_*`, `StageSrc_*`
  для Silver/Gold/Prime; пишутся раз в 2 с, без `ZwFlushKey`.
- **Сборка:** `out\elishtsens-tc3.unsigned.sys`, 14848 байт, PE ARM64 (0xAA64),
  sha1 `62789B0001C707D8CC3FBC51378F41BAE5D0E918`; 0 ошибок, 0 предупреждений
  в `elishtsens.c` (15 — только заголовки WDK).
- **Проверка:** host-регрессия на извлечённых из tc2/tc3 функциях — 32/32 PASS:
  старое поведение даёт `[2,1,0,2,1,0,…]` при 48 °C, новое — `[0,0,…]`.
  На планшете не запускалось: задание запрещает ssh/adb/fastboot/kd; план — §5.

---

## 1. Причина: `case 0` в `StageUpdate` попал в `default`

### 1.1. Код tc2 (ФАКТ)

Файл `C:\elish-pc\work\dev\thermal-ctl2\src\elishtsens.c`:

```c
259  static ULONG StageRaw(LONG T, LONG T1, LONG T2)
260  {
261      if (T >= T_MINFREQ) return 3;
262      if (T >= T2) return 2;
263      if (T >= T1) return 1;
264      return 0;
265  }
...
271  static VOID StageUpdate(ULONG *St, ULONG *Pend, LONG T, LONG T1, LONG T2)
272  {
273      ULONG raw = StageRaw(T, T1, T2);
274      if (raw > *St) {
275          if (raw >= 2) {              /* быстрый нагрев: сразу на нужную ступень */
276              *St = raw;
277              *Pend = 0;
278          } else if (*Pend == 1) {     /* второй проход подряд — подтверждено */
279              *St = 1;
280              *Pend = 0;
281          } else {
282              *Pend = 1;               /* первый проход — ждём подтверждения */
283          }
284          return;
285      }
286      *Pend = 0;                       /* вверх не идём — цепочка подтверждения сброшена */
287      switch (*St) {
288      case 1:
289          if (T < T1 - T_HYST) *St = 0;
290          break;
291      case 2:
292          if (T < T2 - T_HYST) *St = 1;
293          break;
294      default:   /* 3: минимальная частота */
295          if (T < T_MINFREQ - T_HYST) *St = 2;
296          break;
297      }
298  }
```

**ФАКТ:** `switch (*St)` обрабатывает только 1, 2 и `default`. В `default` попадают
**и 3, и 0**. Ветка `default` — это снижение «3 → 2», и условие `T < T_MINFREQ - T_HYST`
(то есть `T < 105000`) при 48 °C истинно.

### 1.2. Что происходит на холодном CPU (ФАКТ по коду)

Первый же `DoPoll` после старта: `E->Stage[]` = {0,0,0} (extension обнулён в `AddDevice`),
`ts`/`tb` в диапазоне 41-48 °C (в примере `tb=48000`), `StageRaw(48000) = 0`.

- `raw > *St` → `0 > 0` ложно;
- `*Pend = 0`;
- `switch (0)` → `default`;
- `48000 < 105000` → `*St = 2`.

То есть **ступень 0→2 происходит без пересечения какого-либо порога**. На следующем
проходе (через 2 с) `raw=0`, `St=2` → `case 2`, `48000 < 90000` → `St=1`. Ещё через
2 с → `case 1`, `48000 < 70000` → `St=0`. Ещё через 2 с → снова `default` → `St=2`.
Цикл: **0 → 2 → 1 → 0 → 2 …**, три прохода по 2 с = **6 с**.

| Проход | T, мК | Stage до | StageRaw | Ветка | Stage после | ThermCap |
|---|---|---|---|---|---|---|
| 1 (старт) | 48000 | 0 | 0 | `default` (нет `case 0`) | **2** | 2 |
| 2 (+2 с) | 48000 | 2 | 0 | `case 2`, T < 90000 | 1 | 1 |
| 3 (+4 с) | 48000 | 1 | 0 | `case 1`, T < 70000 | 0 | 0 |
| 4 (+6 с) | 48000 | 0 | 0 | `default` | **2** | 2 |

Все три домена дают 0x222 одновременно, потому что все три `Stage` стартуют с 0,
получают один и тот же `raw=0` в одном проходе, а `Stage[2]` копируется из `Stage[1]`
(`:398-401`). `ThermCap` — максимум из трёх (`:409-412`), поэтому 2.

### 1.3. Сходится с наблюдением на железе (ФАКТ/ГИПОТЕЗА)

- В примере `13:10:20`: `ThermTmax=48000`, `Cap=2`, `State=0x222`; через 2 с
  `Tmax=41500`, `Cap=1`. Это в точности переход **2→1** из таблицы выше (следующий
  проход после «0→2»). В записи задачи порядок указан как «0→1→2→0», но конкретный
  пример показывает именно 2→1; полный цикл — **0→2→1→0**, 3 прохода = 6 с. При
  выборке раз в 1 с фазы выглядят как 0,0,2,2,1,1,… — «скачки ~5 с» и порядок в
  краткой записи объясняются фазой выборки, а не другим механизмом.
- Все 25 каналов 36-48 °C, `ValidMask=0x1FFFFFF`, `Status=ok` — значит, нет канала
  ≥95 °C, который мог бы честно дать `StageRaw=2`.
- `ThermOverrides=0` — это не конфликт двух писателей (elishepss `Start=4`), а
  собственный автомат драйвера.

### 1.4. Почему `ThermTmax` не виноват (ФАКТ)

`ThermTmax` считается **в том же проходе** из тех же `ts`/`tb`, что и `Stage`:
`ts`/`tb` — максимумы кластеров (`:392-399`), `StageUpdate` вызывается с `ts`/`tb`
(`:398-401`), `ThermTmax = max(ts,tb)` (`:411`). Канал, входящий в маску кластера,
не может поднять `Stage`, не подняв `ThermTmax`: это один и тот же `ts`/`tb`.
Каналы вне масок (aoss, cpuss, gpuss-0 до исправления) в `ThermTmax` не входят — но
в наблюдении **все 25 каналов < 50 °C**, поэтому мусорного канала 100-150 °C,
который мог бы дать `StageRaw=2`, в этом логе нет. `StageRaw(48000)=0` — проверено
отдельно host-тестом (§4). Следовательно, расхождение `Stage` и `Tmax` — не данные,
а **залипшее состояние автомата**: `Stage` — это `E->Stage[]`, которое живёт между
проходами и меняется `StageUpdate`; `Tmax` — мгновенный максимум.

Гипотезы из задания, которые этим отсекаются:

| Гипотеза | Проверка | Вывод |
|---|---|---|
| Другой массив/цикл для Stage | Stage и Tmax — одни `ts`/`tb` в одном `DoPoll` (`:392-412`) | не подтверждается |
| Другой масштаб (0.1 °C vs 0.001 °C) | per-channel DWORD и Tmax — один `CodeToMilli` (`:239-244`); при смене масштаба изменились бы оба | не подтверждается |
| Индекс канала вне диапазона | `ch < NCH`, `kName[2][16]`, маски 16-битные (`:365-400`) | не подтверждается |
| Чтение до завершения измерения | до 3 перечитываний, `VALID` бит 21, `TRDY` (`:362-384`); в наблюдении `Status=ok` | не подтверждается как причина |
| `StageUpdate` с неправильным аргументом | вызовы `(ts, T1_SILVER, T2_SILVER)` и `(tb, T1_BIG, T2_BIG)` (`:398-401`) | не подтверждается |
| Неинициализированное поле | `RtlZeroMemory(E)` в `AddDevice`; `Stage` — 0 | не подтверждается |
| Ошибка маски Silver | `0x1e` = ch1..4 = cpu-0-0..3 — верно | не подтверждается |
| Мусорный канал 100-150 °C | в наблюдении все 25 каналов < 50 °C (в т.ч. вне масок); каналы масок не могут поднять Stage без Tmax | не подтверждается для этого лога |
| Остаток/состояние | **`switch` без `case 0` → `default` → `St=2`** | **ПОДТВЕРЖДЕНО** |

### 1.5. Это регрессия tc1 → tc2 (ФАКТ)

В tc1 (`C:\elish-pc\work\dev\thermal-ctl\src\elishtsens.c:234-252`) `case 0` был явно:

```c
236      switch (*St) {
237      case 0:
238          if (T >= T1) *St = 1;
239          break;
```

В tc2 логику «вверх» вынесли в `StageRaw` + `*Pend` (`:273-285`), а `switch` оставили
только для «вниз» — и **потеряли `case 0`**. Это чистая регрессия при рефакторинге,
а не свойство датчиков.

### 1.6. Маска big — отдельная ошибка (ФАКТ)

`CLS_BIG_MASK` в tc2 `:71` = `0xff00` = ch8..15 = cpu-1-1..cpu-1-7 **+ gpuss-0**;
big-кластер — ch7..14 (cpu-1-0..7), то есть `0x7f80`. `cpu-1-0` (ch7) выпадал,
`gpuss-0` (ch15, GPU) попадал в CPU-потолок. Исправлено. **Но эта ошибка не объясняет
Cap=2 при 48 °C:** она меняет только состав `tb`; при 48 °C на всех big-каналах
`StageRaw` всё равно 0, а ложная ступень берётся из `default` (§1.1-1.2).

---

## 2. Исправление (diff tc2 → tc3)

Полный unified diff — `changes.diff` (9499 байт, sha1 `99F8072452432E3F5E20D82ADABD02EE652A025F`)
и приложение A. Ключевые изменения:

### 2.1. `StageUpdate`: явный `case 0`, `default` больше не ловит 0

`src\elishtsens.c:280-314`:

```c
static ULONG StageUpdate(ULONG *St, ULONG *Pend, LONG T, LONG T1, LONG T2)
{
    ULONG raw = StageRaw(T, T1, T2);
    if (raw > *St) {
        ...
        return raw;
    }
    *Pend = 0;
    switch (*St) {
    case 0:
        /* ступени нет — снижать нечего; без этого 0 попадал в default (3→2) */
        break;
    case 1:
        if (T < T1 - T_HYST) *St = 0;
        break;
    case 2:
        if (T < T2 - T_HYST) *St = 1;
        break;
    case 3:   /* минимальная частота */
        if (T < T_MINFREQ - T_HYST) *St = 2;
        break;
    default:  /* вне 0..3 — состояние не трогаем */
        break;
    }
    return raw;
}
```

Почему это минимально и безопасно:

- Для 1, 2, 3 поведение **побитно прежнее** (те же условия, тот же гистерезис).
- Для 0 при `raw=0` теперь `break` — ступень остаётся 0 (правильно).
- Для 0 при `raw>0` работает прежний блок «вверх» (он выше `switch`).
- `default` теперь не перехватывает 0; неизвестные значения (вне 0..3) не меняют
  состояние.
- Функция теперь возвращает `raw` — это ровно то значение, по которому принято
  решение; оно используется только для диагностики, на логику не влияет.

### 2.2. Маска big

`src\elishtsens.c:78-79`:

```c
#define CLS_SILVER_MASK   0x1eu     /* cpu-0-0..3, ch1..4 */
#define CLS_BIG_MASK      0x7f80u   /* cpu-1-0..7, ch7..14; gpuss-0 ch15 НЕ входит */
```

Комментарий `:75-77` приведён в соответствие. `ThermTmax` теперь тоже не включает
gpuss-0 (он считается из `ts`/`tb`, а `tb` — только big-кластер). Это соответствует
смыслу «потолок CPU по температуре CPU big-кластера»; GPU-канал в CPU-потолок не входит.

### 2.3. Диагностика в `Readings` (9 DWORD, раз в 2 с, без `ZwFlushKey`)

`src\elishtsens.c:423-436`, после `StageUpdate`, в том же `DoPoll`:

| Ключ | Тип | Смысл |
|---|---|---|
| `StageT_Silver` | DWORD, мК | максимальная температура silver-кластера, из которой считался `Stage[0]`; 0 = нет валидных |
| `StageT_Gold` | DWORD, мК | то же для big-кластера (`Stage[1]`); 0 = нет валидных |
| `StageT_Prime` | DWORD, мК | то же; в tc3 Prime использует тот же big-кластер, поэтому равен Gold |
| `StageRaw_Silver` | DWORD 0..3 | `StageRaw` прохода для Silver; `0xFFFFFFFF` = нет данных |
| `StageRaw_Gold` | DWORD 0..3 | `StageRaw` для Gold; `0xFFFFFFFF` = нет данных |
| `StageRaw_Prime` | DWORD 0..3 | `StageRaw` для Prime; `0xFFFFFFFF` = нет данных |
| `StageSrc_Silver` | DWORD | индекс канала tsens0 (0..15) источника максимума Silver; `0xFFFFFFFF` = нет данных |
| `StageSrc_Gold` | DWORD | индекс канала tsens0 источника максимума big; `0xFFFFFFFF` = нет данных |
| `StageSrc_Prime` | DWORD | то же (Prime = big); `0xFFFFFFFF` = нет данных |

ФАКТ: запись идёт в `DoPoll`, то есть раз в 2 с (при `ThermCtl=1` — каждый 2-й тик
1 с; при `ThermCtl=0` — каждый проход 2 с). `ZwFlushKey` не добавлялся.

**Про Gold/Prime (ФАКТ):** в tc2/tc3 `Stage[2] = Stage[1]` (`:420`), потому что DT
не даёт отдельного thermal-кластера prime: big — один кластер cpu-1-0..7. Поэтому
`StageT_Gold == StageT_Prime`, `StageRaw_Gold == StageRaw_Prime`,
`StageSrc_Gold == StageSrc_Prime` — это ожидаемо, а не дублирование по ошибке.
Если понадобится разделить Gold и Prime, нужна отдельная карта каналов (в текущей
модели её нет).

### 2.4. Что НЕ менялось

- `EpssInit`, `EpssRewrite`, `Start`, `Stop`, `PollWork`, `PollDpc`, таймер, Guard,
  порядок D4b — без изменений.
- Пороги (`T1_SILVER 85`, `T2_SILVER 95`, `T1_BIG 75`, `T2_BIG 95`,
  `T_MINFREQ 110`, `T_HYST 5`), `CapIndex`, семантика `Stage` 0..3 — без изменений.
- `ThermCtl=0`: `EpssInit` не вызывается (`if (E->ThermCtl)`, `:545`), `EpssRewrite`
  выходит по `if (!E->ThermCtl) return;` (`:343`) — в EPSS при 0 не пишем.
  Единственное видимое изменение в режиме 0 — исправление журнальных `ThermCap`/
  `ThermState` (тот же баг `StageUpdate`); чтение TSENS, таймер 2 с, `ValidMask`,
  `Status`, Guard и набор прежних ключей не менялись.
- Новых импортов нет: только `ntoskrnl.exe` (проверено по map, §4.2).

---

## 3. Сборка

### 3.1. Команда и окружение

```
cd C:\elish-pc\work\dev\thermal-ctl3
.\build-tc3.ps1
```

- **clang:** `C:\Program Files\LLVM\bin\clang.exe`, `clang version 21.1.5`
  (native x64 → ARM64 cross).
- **lld-link:** `C:\Program Files\LLVM\bin\lld-link.exe`, LLD 21.1.5.
- **WDK:** `microsoft.windows.wdk.arm64.10.0.28000.2526` (V=10.0.28000.0).
- **SDK:** `microsoft.windows.sdk.cpp.10.0.28000.2957`.
- Флаги — те же, что в `thermal-ctl2\src\build.sh`: `--driver-mode=cl`,
  `--target=aarch64-pc-windows-msvc`, `/c /kernel /GS- /O2 /Zl /W3 /Gy`,
  `-D_ARM64_ -D_ARM64 -DARM64 -D_WIN64 -D_WIN32_WINNT=0x0A00
  -DNTDDI_VERSION=0x0A000010 -DPOOL_NX_OPTIN=1 -D_KERNEL_MODE`;
  линковка `/DRIVER /SUBSYSTEM:NATIVE,10.0 /TSAWARE:NO /ENTRY:DriverEntry
  /MACHINE:ARM64 /NODEFAULTLIB /RELEASE /OPT:REF` + `ntoskrnl.lib`, `hal.lib`.

**ФАКТ про WSL:** в этой песочнице `wsl` возвращает `Wsl/E_ACCESS_DENIED`
(запуск WSL запрещён), поэтому сборка выполнена **нативно** clang/LLD на Windows;
`src\build.sh` тоже обновлён на имена tc3 и остаётся рабочим рецептом для WSL.
Версии WDK/SDK — те же, что в `thermal-ctl2\build.sh`; использовано уже
распакованное дерево `elishpcie-gpio20\winsdk` (те же nupkg из
`data\share\winsdk`, версии совпадают). Скрипт `build-tc3.ps1` умеет и сам
распаковать nupkg в `.\winsdk`, если готового дерева нет.

### 3.2. Результат

| Файл | Размер | SHA1 |
|---|---:|---|
| `out\elishtsens-tc3.unsigned.sys` | 14848 | `62789B0001C707D8CC3FBC51378F41BAE5D0E918` |
| `out\elishtsens-tc3.map` | 12893 | `30D343A797BB8C4BD9D2F78BF732EF121F0DCBD8` |
| `out\elishtsens.obj` | 30719 | `989689A0A633386BBA2CF9CB51E9A051642E9BD8` |
| `src\elishtsens.c` | 34889 | `C5DDCD1330CFCF9427AE363A6F26C3C08ECDECB8` |
| `src\build.sh` | 1201 | `AF8E4A7BB03B3A1DF0B1972F3121883160113CD3` |
| `build-tc3.ps1` | 5802 | `6FD3D2724F2878F6EBF1FDAF5A679CC563378F00` |
| `build.log` | 6755 | `55C982C6DF1760BE31490BE7A3549CD70B7504ED` |
| `changes.diff` | 9499 | `99F8072452432E3F5E20D82ADABD02EE652A025F` |

- **0 ошибок**, `clang exit: 0`, `lld-link exit: 0`.
- **15 предупреждений — все из заголовков WDK** (`arm64_neon.h` `intrin_type`,
  `wdm.h` forward enum/visibility, `ntddk.h` и т.п.); в `elishtsens.c` — **0**.
  Класс и источник те же, что в tc2/d4-tsens.
- PE: `MZ`/`PE`, machine **0xAA64 (ARM64)**, entry point `DriverEntry`.
- Импорты: только `ntoskrnl.exe` (map: `__imp_*` из `ntoskrnl:ntoskrnl.exe`);
  `hal.lib` подключён как в tc2, новых библиотек нет.
- В бинарнике присутствуют все 9 новых имён (`StageT_Silver` … `StageSrc_Prime`,
  UTF-16), литерала `tc2` нет.
- Подписи нет (запрещена заданием); файл — `.unsigned.sys`.

---

## 4. Проверка

### 4.1. Host-регрессия `StageRaw`/`StageUpdate` (ФАКТ)

Скрипт `tests\run_stage_test.py`:

1. Извлекает **точные** функции `StageRaw`/`StageUpdate` из
   `thermal-ctl2\src\elishtsens.c` (старая версия) и `thermal-ctl3\src\elishtsens.c`
   (новая) по маркерам и балансу скобок — не переписывает логику вручную.
2. Компилирует их в freestanding x64 DLL (`clang -target x86_64-pc-windows-msvc -c -O2`
   + `lld-link /DLL /NOENTRY /NODEFAULTLIB`) и вызывает через `ctypes`.
3. Гоняет сценарии; лог — `tests\stage_test.log`.

Команда:

```
python tests\run_stage_test.py
```

Ключевые результаты (32/32 PASS):

| Проверка | Результат |
|---|---|
| tc2, 48 °C, big 75/95, 9 проходов | `[2, 1, 0, 2, 1, 0, 2, 1, 0]` — **ровно наблюдаемый цикл** |
| tc2, 48 °C, silver 85/95, 9 проходов | `[2, 1, 0, 2, 1, 0, 2, 1, 0]` |
| tc2 `StageRaw(48000)` | 0 — ложная ступень не из температуры |
| tc3, 48 °C, big 75/95, 20 проходов | `[0]*20` |
| tc3, 48 °C, silver 85/95, 20 проходов | `[0]*20` |
| tc3 big: 76000 два прохода | 0→(pend)→1; `StageRaw=1` |
| tc3 big: 96000 / 111000 | сразу 2 / 3 |
| tc3 big: 103000 / 88000 / 68000 | 3→2 / 2→1 / 1→0 (гистерезис −5 °C) |
| tc3 silver: 86000 два прохода, 96000, 111000, 103000, 88000, 68000 | 1, 2, 3, 2, 1, 0 |
| Границы `StageRaw` (big/silver) | 74999→0, 75000→1, 94999→1, 95000→2, 109999→2, 110000→3; silver 84999→0, 85000→1 |

Вывод: **старый код на ровной температуре 48 °C сам выдаёт ровно тот цикл
2→1→0→2**, а новый на том же входе остаётся 0. Это доказывает причину и исправление
на уровне логики; сборка драйвера использует тот же исходник, что и тест.

### 4.2. Проверка артефакта

- `Get-FileHash` / `sha1` — см. §3.2.
- PE machine `0xAA64`, entry `DriverEntry`, импорты только `ntoskrnl.exe` — проверено
  разбором PE/map.
- Все 9 диагностических имён найдены в `.sys` как UTF-16LE.
- `build.log` = `out\build.log` (sha1 совпал).

### 4.3. Ограничение: живой проверки не было

Задание прямо запрещает `ssh/scp/adb/fastboot/kd`, `C:\kd\in.txt` и `secrets\`,
поэтому на планшете драйвер **не запускался**. Всё выше — статический анализ,
host-тест логики и сборка. Живой план — §5; его надо выполнить координатору
(подпись, установка, kd) после перепроверки.

---

## 5. План проверки на планшете

### 5.1. Установка

1. Подписать `out\elishtsens-tc3.unsigned.sys` (координатор, `osslsigncode`) и
   установить как `System32\drivers\elishtsens.sys` (как d4-tsens/tc2).
2. `ThermCtl=1`, `elishepss\Start=4`, перезагрузка (Start=4 отключает elishepss
   только со следующей загрузки). Первый запуск — под kd (правило 3).
3. Откат: вернуть прежний `elishtsens.sys` (tc2 или d4b), перезагрузиться.

### 5.2. `ThermCtl=1`, холодный CPU, покой (главная проверка)

Ожидаемые значения в `HKLM\SYSTEM\CurrentControlSet\Services\elishtsens\Readings`
(ГИПОТЕЗА по коду/расчёту; ФАКТ — формат и диапазоны из наблюдения):

| Ключ | Ожидание в покое |
|---|---|
| `ThermCap` | **0** (не 1/2, не цикл) |
| `ThermState` | **0** (не 0x111/0x222) |
| `StageRaw_Silver` | **0** |
| `StageRaw_Gold` | **0** |
| `StageRaw_Prime` | **0** |
| `StageT_Silver` | 36000..48000 (макс. cpu-0-0..3) |
| `StageT_Gold` / `StageT_Prime` | 36000..48000 (макс. cpu-1-0..7), равны |
| `StageSrc_Silver` | 1..4 (cpu-0-0..3) |
| `StageSrc_Gold` / `StageSrc_Prime` | 7..14 (cpu-1-0..7), равны; **не 15** (gpuss-0) |
| `ThermTmax` | = max(`StageT_*`), 36000..48000; не зависит от gpuss-0 |
| `ThermOverrides` | 0 |
| `ValidMask` / `Status` | `0x1FFFFFF` / `ok` (как раньше) |

Критерий: за 5-10 минут **нет** переходов `Cap` 0→2→1→0; `Cap=0`, `State=0`.
`StageRaw_*` остаются 0, пока `StageT_*` < 75/85 °C. Если `StageSrc_Gold=15` или
`StageSrc_Silver` вне 1..4 — ошибка маски/карты, разбирать отдельно.

### 5.3. Нагрев (ступени и гистерезис)

| Условие (по `StageT_Gold`, big) | Ожидание |
|---|---|
| 75-85 °C, два прохода подряд (≤4 с) | `StageRaw_Gold=1`, `ThermState` Gold/Prime=1, `ThermCap=1`; EPSS = `Base - Base/3` |
| ≥95 °C | сразу `StageRaw_Gold=2`, `ThermCap=2`; EPSS = `Base/2` |
| ≥110 °C | сразу `StageRaw_Gold=3`, `ThermCap=3`; EPSS = 0 |
| охлаждение <90 °C | 2→1 (один шаг за проход) |
| охлаждение <70 °C (big; silver <80 °C) | 1→0 |
| охлаждение <105 °C | 3→2 |

Silver — пороги 85/95 °C (наши, не DT); проверять по `StageT_Silver`/`StageRaw_Silver`.
`StageSrc_*` при нагреве должен указывать на реально горячий канал (например,
`cpu-1-3` = ch10), а `ThermTmax` — совпадать с max(`StageT_*`).

### 5.4. `ThermCtl=0` (регрессия)

1. `ThermCtl=0` (или ключ отсутствует), `elishepss` работает как есть; перезагрузка.
2. Проверить: `Readings` обновляются (`Status=ok`), старые ключи на месте, новые
   `Stage*` пишутся; `ThermCap=0`, `ThermState=0` в покое (исправленный журнал).
3. В kd: **нет** записей `elishtsens` в `0x18591000/0x18592000/0x18593000 +0x320`
   (EPSS не мапится, `EpssRewrite` выходит по `!ThermCtl`); владелец — elishepss.
4. Таймер 2 с, `DoPoll` каждый проход, Guard/`OneShot` — как в tc2.

### 5.5. Два писателя

При `ThermCtl=1` выставить `elishepss\Start=2/3` → в ближайший тик `EpssRewrite`
не пишет, `ThermState=0xFFFFFFFF`; вернуть `Start=4` → записи возобновляются.
`ThermOverrides` не должен непрерывно расти.

### 5.6. Откат

Вернуть прежний `elishtsens.sys` (tc2 `F6CC8AEE…` или d4b), перезагрузиться;
при Guard-сбое — `Guard=0` + `pnputil /restart-device` (как в d4-tsens INSTALL.md).

---

## 6. Безопасность и границы изменений

- **EPSS:** новые записи в EPSS не добавлены; логика владельца (`Start=4`,
  `EpssBlocked`, `ThermOverrides`) не менялась. При `ThermCtl=0` EPSS не мапится
  и не пишется.
- **Реестр:** +9 DWORD в `Readings` раз в 2 с, без `ZwFlushKey`; прежние ключи
  и их формат не менялись.
- **TSENS:** чтение не менялось (те же окна, `TRDY`, 3 перечитывания, `VALID`,
  фильтр −20..150 °C). Новые поля только фиксируют, что уже было прочитано.
- **Состояние:** исправлен только переход 0→2; шаги 1/2/3 и гистерезис прежние.
- **Маска:** big теперь без gpuss-0; `ThermTmax` стал строго CPU-big. Если GPU
  должен участвовать в CPU-потолке — это отдельное решение (не в этом задании).

---

## 7. Файлы, sha1 и неприкосновенность оригиналов

### 7.1. Песочница `thermal-ctl3`

```
thermal-ctl3\
  src\elishtsens.c              — правленый исходник tc3 (C5DDCD13…, 34889)
  src\build.sh                  — рецепт WSL, имена tc3 (AF8E4A7B…, 1201)
  build-tc3.ps1                 — нативная сборка clang/LLD (6FD3D272…, 5802)
  out\elishtsens-tc3.unsigned.sys — 14848, 62789B00…
  out\elishtsens-tc3.map        — 12893, 30D343A7…
  out\elishtsens.obj            — 30719, 989689A0…
  build.log / out\build.log     — 6755, 55C982C6… (15 warnings WDK, 0 errors)
  changes.diff                  — 9499, 99F80724… (полный diff tc2→tc3)
  REPORT.md                     — этот файл
  REPORT-tc2.md                 — копия отчёта tc2 для контекста (388777C6…)
  tests\run_stage_test.py       — host-регрессия (984C6184…, 7972)
  tests\stage_test.log          — лог 32/32 PASS (698EF4F3…, 4464)
  tests\stage_sim.c/.dll/.obj/.lib — сгенерированные тестом артефакты
  sha1 / sha1.txt               — хеши sys/source/build.sh
```

### 7.2. Оригиналы не тронуты (sha1 до = после)

| Файл | SHA1 |
|---|---|
| `thermal-ctl2\src\elishtsens.c` | `43693F9B3A6379BF26397AD5D0C942528DFDEC9D` |
| `thermal-ctl2\src\build.sh` | `B5A29B312BEA665C13207004347EE1F6158D5BB8` |
| `thermal-ctl2\REPORT.md` | `388777C6C8D8F685D43C2A6ECAC7AEA4994B7EA4` |
| `thermal-ctl\src\elishtsens.c` | `032E2117ADFCEE13A4251C7525606001597BA0D6` |
| `thermal-ctl\src\build.sh` | `C90D60E765828124B7EE53E277E46D26075DF172` |
| `data\share\elishepss\elishepss.c` | `32002E6860EDFA17CB461CAA27EA7EF8EF837F88` |

Запись была только в `C:\elish-pc\work\dev\thermal-ctl3`; `thermal-ctl2`,
`thermal-ctl`, `data\`, `docs\`, `C:\kd`, `secrets\` не менялись.

---

## 8. Риски и открытые вопросы

1. **Живой проверки нет** (запрещено задание). Главный риск — не в логике, а в
   установке/подписи/поведении на конкретной загрузке; первый запуск — под kd.
2. **Шум датчика >95 °C** может по-прежнему дать скачок ступени (в tc2/tc3
   подтверждение двумя проходами есть только для ступени 1; для ≥T2 — сразу).
   Новые `StageSrc_*`/`StageT_*` покажут, какой канал это вызвал; при необходимости
   можно добавить медианный фильтр — в это задание не входило.
3. **Gold/Prime — один big-кластер.** Диагностика для них одинакова; если нужны
   раздельные пороги/максимумы, нужна отдельная карта каналов (в DT её нет).
4. **Пороги Silver 85/95 — наши**, не DT (наследие tc2); на железе не калиброваны.
   Это не менялось.
5. **`ThermTmax` без gpuss-0.** Это следствие правильной big-маски; если нужен
   общий «hotspot» включая GPU, это отдельный ключ/решение.
6. **`ThermCtl=0`:** журнальные `Cap/State` теперь корректны (0 в покое), а не
   показывают ложный цикл. Это единственное изменение в режиме 0; EPSS не трогается.

---

## Приложение A. Полный diff tc2 → tc3

```diff
--- a/src/elishtsens.c
+++ b/src/elishtsens.c
@@ -33,8 +33,15 @@
  * ThermTmax (макс. температура кластеров, милли°C), ThermCap (глобальная ступень 0..3),
  * ThermState (Silver | Gold<<4 | Prime<<8; 0xFFFFFFFF = elishepss активен), ThermOverrides.
  * Таймер KTIMER+DPC→work не гасится при погашенном экране (как и раньше): тик 1 с —
  * удержание EPSS; чтение TSENS и журнал — каждый 2-й тик (раз в 2 с, как d4-tsens).
+ *
+ * thermal-ctl3 (исправление ложных ступеней): в StageUpdate отсутствовал case 0, поэтому
+ * ступень 0 попадала в default (ветку 3→2) и на холодном CPU сразу становилась 2 —
+ * отсюда Cap=2/State=0x222 при 36-48 °C и цикл 0→2→1→0 каждые 3 прохода (6 с). Case 0
+ * восстановлен. Big-маска исправлена на 0x7f80 (cpu-1-0..7, без gpuss-0). В Readings
+ * добавлена диагностика StageT_/StageRaw_/StageSrc_ (Silver/Gold/Prime): температура,
+ * из которой считался Stage, StageRaw и канал-источник максимума.
  */
 #include <ntddk.h>
 
 #define TAG_POOL      'stse'
@@ -64,12 +71,13 @@
 /* защита от двух писателей (thermal-ctl2): elishepss должен быть отключён службой */
 #define ELISHEPSS_START_DISABLED  4u      /* SERVICE_DISABLED: только тогда +0x320 наш */
 #define THERMSTATE_EPSS_ACTIVE    0xFFFFFFFFu   /* ThermState: «elishepss активен» */
 
-/* кластерные маски каналов tsens0 (live.dts): silver cpu-0-0..3 = ch1..4,
-   big (gold+prime) cpu-1-0..7 = ch7..14 (elishtsens, карта каналов; live.dts:1100,1203) */
+/* кластерные маски каналов tsens0 (live.dts): silver cpu-0-0..3 = ch1..4 (0x1e),
+   big (gold+prime) cpu-1-0..7 = ch7..14 (0x7f80). gpuss-0 (ch15) в big НЕ входит:
+   это GPU-канал, а не CPU big-кластер (thermal-ctl3; было 0xff00 — ch8..15). */
 #define CLS_SILVER_MASK   0x1eu
-#define CLS_BIG_MASK      0xff00u
+#define CLS_BIG_MASK      0x7f80u
 
 /* пороги ступеней (милли°C) и гистерезис; в DT trips critical/hot НЕТ (все passive),
    115 °C = passive-trip 0x1c138; пороги silver 85/95 — НАШИ (не DT) */
 #define T1_SILVER   85000L    /* НАШ порог (не DT): cpufreq-trip для silver в DT нет */
@@ -266,10 +274,11 @@
 /* Ступень потолка по температуре с гистерезисом (возврат −T_HYST).
    0 = нет потолка, 1 = 2/3 базы, 2 = база/2, 3 = минимальная ступень LUT.
    Вверх: ≥ T2 сразу — прыжок на нужную ступень (не по одной); T1..T2 — подтверждение
    двумя проходами подряд (*Pend=1 на первом, применяем на втором). Вниз — по одной
-   ступени, только ниже порога−T_HYST (как в thermal-ctl). */
-static VOID StageUpdate(ULONG *St, ULONG *Pend, LONG T, LONG T1, LONG T2)
+   ступени, только ниже порога−T_HYST (как в thermal-ctl). Возвращает StageRaw этого
+   прохода — ровно то значение, по которому принималось решение (для диагностики). */
+static ULONG StageUpdate(ULONG *St, ULONG *Pend, LONG T, LONG T1, LONG T2)
 {
     ULONG raw = StageRaw(T, T1, T2);
     if (raw > *St) {
         if (raw >= 2) {              /* быстрый нагрев: сразу на нужную ступень */
@@ -280,22 +289,30 @@
             *Pend = 0;
         } else {
             *Pend = 1;               /* первый проход — ждём подтверждения */
         }
-        return;
+        return raw;
     }
     *Pend = 0;                       /* вверх не идём — цепочка подтверждения сброшена */
     switch (*St) {
+    case 0:
+        /* thermal-ctl3: ступени нет — снижать нечего. Без этого case 0 попадал
+           в default (ветку 3→2) и на холодном CPU ставил *St=2: ложный Cap=2
+           при 36-48 °C, далее 2→1→0 и повтор — цикл ~6 с. */
+        break;
     case 1:
         if (T < T1 - T_HYST) *St = 0;
         break;
     case 2:
         if (T < T2 - T_HYST) *St = 1;
         break;
-    default:   /* 3: минимальная частота */
+    case 3:   /* минимальная частота */
         if (T < T_MINFREQ - T_HYST) *St = 2;
         break;
-    }
+    default:  /* вне 0..3 — состояние не трогаем */
+        break;
+    }
+    return raw;
 }
 static ULONG CapIndex(ULONG Stage, ULONG Base)
 {
     switch (Stage) {
@@ -355,8 +372,10 @@
     BOOLEAN AnyValid = FALSE, AnyReady = FALSE;
     LONG ts = -273000, tb = -273000, gmax;
     ULONG gstate;
     BOOLEAN vs = FALSE, vb = FALSE;
+    LONG cs = -1, cb = -1;                        /* канал-источник максимума (tsens0) */
+    ULONG rawS = 0xFFFFFFFFu, rawB = 0xFFFFFFFFu; /* StageRaw прохода; 0xFFFFFFFF = нет данных */
     for (t = 0; t < 2; t++) {
         TCTRL *T = &E->Tc[t];
         if (!T->Online) continue;
         T->Ready = (Rd32(T->Tm, REG_TRDY) & TRDY_BIT) != 0;   /* Xiaomi: TRDY перед чтением */
@@ -379,13 +398,13 @@
                    сырые DWORD каналов и ValidMask — как есть (диагностика) */
                 if (milli < T_MIN_VALID || milli > T_MAX_VALID) continue;
                 /* максимумы кластеров tsens0: silver cpu-0-0..3, big cpu-1-0..7 */
                 if (t == 0 && (CLS_SILVER_MASK & (1u << ch))) {
-                    if (!vs || milli > ts) ts = milli;
+                    if (!vs || milli > ts) { ts = milli; cs = (LONG)ch; }
                     vs = TRUE;
                 }
                 if (t == 0 && (CLS_BIG_MASK & (1u << ch))) {
-                    if (!vb || milli > tb) tb = milli;
+                    if (!vb || milli > tb) { tb = milli; cb = (LONG)ch; }
                     vb = TRUE;
                 }
             }
         }
@@ -394,13 +413,28 @@
     WriteSz(E->RdKey, L"Status", AnyValid ? L"ok" : (AnyReady ? L"no-valid" : L"not-ready"));
     E->TmaxS = ts; E->TmaxB = tb; E->TvalidS = vs; E->TvalidB = vb;
 
     /* ступени: без валидной температуры состояние не меняем (нет данных о нагреве) */
-    if (vs) StageUpdate(&E->Stage[0], &E->UpPend[0], ts, T1_SILVER, T2_SILVER);
+    if (vs) rawS = StageUpdate(&E->Stage[0], &E->UpPend[0], ts, T1_SILVER, T2_SILVER);
     if (vb) {
-        StageUpdate(&E->Stage[1], &E->UpPend[1], tb, T1_BIG, T2_BIG);
+        rawB = StageUpdate(&E->Stage[1], &E->UpPend[1], tb, T1_BIG, T2_BIG);
         E->Stage[2] = E->Stage[1];   /* gold и prime греются одним кластером (DT cpu-1-*) */
     }
+
+    /* диагностика thermal-ctl3: что именно пошло в Stage и от какого канала.
+       Пишем раз в проход (2 с), как остальной журнал, без ZwFlushKey.
+       StageT — милли°C (0 = нет валидных данных), StageRaw — 0..3
+       (0xFFFFFFFF = нет данных), StageSrc — индекс канала tsens0 0..15
+       (0xFFFFFFFF = нет данных). Gold/Prime идут от одного big-кластера. */
+    WriteDword(E->RdKey, L"StageT_Silver",   vs ? (ULONG)ts : 0);
+    WriteDword(E->RdKey, L"StageT_Gold",     vb ? (ULONG)tb : 0);
+    WriteDword(E->RdKey, L"StageT_Prime",    vb ? (ULONG)tb : 0);
+    WriteDword(E->RdKey, L"StageRaw_Silver", rawS);
+    WriteDword(E->RdKey, L"StageRaw_Gold",   rawB);
+    WriteDword(E->RdKey, L"StageRaw_Prime",  rawB);
+    WriteDword(E->RdKey, L"StageSrc_Silver", vs ? (ULONG)cs : 0xFFFFFFFFu);
+    WriteDword(E->RdKey, L"StageSrc_Gold",   vb ? (ULONG)cb : 0xFFFFFFFFu);
+    WriteDword(E->RdKey, L"StageSrc_Prime",  vb ? (ULONG)cb : 0xFFFFFFFFu);
 
     /* журнал раз за проход, без ZwFlushKey; EPSS пишет EpssRewrite (каждый тик) */
     gmax = -273000;
     if (vs && ts > gmax) gmax = ts;
--- a/src/build.sh
+++ b/src/build.sh
@@ -14,7 +14,7 @@
   -DPOOL_NX_OPTIN=1 -D_KERNEL_MODE \
   /I$W/Include/$V/km/crt /I$W/Include/$V/km /I$W/Include/$V/shared /I$S/Include/$V/shared \
   /Fo$OUT/ elishtsens.c
 lld-link /DRIVER /SUBSYSTEM:NATIVE,10.0 /TSAWARE:NO /ENTRY:DriverEntry /MACHINE:ARM64 /NODEFAULTLIB /RELEASE /OPT:REF \
-  /MAP:$OUT/elishtsens-tc2.map /OUT:$OUT/elishtsens-tc2.unsigned.sys $OUT/elishtsens.obj \
+  /MAP:$OUT/elishtsens-tc3.map /OUT:$OUT/elishtsens-tc3.unsigned.sys $OUT/elishtsens.obj \
   $W/Lib/$V/km/ARM64/ntoskrnl.lib $W/Lib/$V/km/ARM64/hal.lib
-ls -la $OUT/elishtsens-tc2.unsigned.sys
+ls -la $OUT/elishtsens-tc3.unsigned.sys
```
