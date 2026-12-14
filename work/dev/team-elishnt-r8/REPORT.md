# elishnt r7 — read-only наблюдатель ntoskrnl + qcpep8250 (ARM64)

**Статус:** исходник r7 и собранный неподписанный бинарник готовы. Драйвер
**не подписывался, не устанавливался и не запускался на планшете** — это
запрещено условиями задачи и делается координатором. Поэтому все значения
qcpep ниже — это описание того, что драйвер прочитает и напечатает; живого
`Q=`-лога с устройства в этом отчёте нет.

Рабочий каталог: `C:\elish-pc\work\dev\elishnt-r7`.

---

## 0. Короткий итог

1. **ФАКТ:** r6-дерево скопировано в `work\dev\elishnt-r7` целиком
   (`src`, `inf`, `build-elishnt.ps1`, `evidence`, `INSTALL.md`, `tools`).
2. **ФАКТ:** в `src\elishnt.c` добавлен только read-only обозреватель
   qcpep8250: поиск загруженного образа, проверка PE и `SizeOfImage`,
   чтение `ctx+0x630`, цепочки state → mode-таблица → callbacks
   `+0x40/+0x48/+0x50`, sleep-наборов `ctx+0x98`/`ctx+0xA0` и per-CPU
   колец `ctx+0x8F0`. Никаких записей в qcpep/MMIO/ntoskrnl нет.
3. **ФАКТ:** добавлена отдельная строка `Q=...` не чаще одного раза в 5 с
   (при выключенном дисплее — на 30-секундном sleep tick, с буферизацией в
   памяти и сбросом при пробуждении/Stop). Существующие записи журнала и
   параметры реестра не изменены.
4. **ФАКТ:** версия поднята до r7: `# elishnt start ver=r7 ... qcpep=ok|missing`
   (`src\elishnt.c:2705`), `DriverVer = 11/07/2026,7.0.0.0`
   (`elishnt.inf:12`), `7.0.0.0`/`11-07-2026` в `elishnt_system.cmd`.
5. **ФАКТ:** собрано `out\elishnt.unsigned.sys` (ARM64, native, 108032 байта,
   SHA1 `C7DC4AD50326F5D9646129C9426C5F1C0CBC1EC5`). Импорты — только
   `ntoskrnl.exe` и `HAL.dll`, как в r6.
6. **ГИПОТЕЗА (не проверена на устройстве):** на живом qcpep ожидаемое
   `st=3`; для DRIPS `en` должен быть `0x00015db0` (телеметрический путь) или
   другой RVA (реальный hardware-entry), `sl=0` будет означать пустой
   sleep-AMC, а рост `n1`/`total` в `cN=` — что `0x26A88` вызывался.

---

## 1. Артефакты и хэши

| Артефакт | Путь | Примечание |
|---|---|---|
| Исходник r7 | `src\elishnt.c` | 3235 строк, SHA1 `2a7192d3e18847e3f55ba1078592b1dcd1ff604e` |
| Бинарник | `out\elishnt.unsigned.sys` | 108032 байта, SHA1 `c7dc4ad50326f5d9646129c9426c5f1c0cbc1ec5` |
| Скрипт сборки | `build-elishnt.ps1` | без изменений, SHA1 `84761956b2bdcd207e4b16c36a28ba8ce6cbc3fc` |
| Полный diff r6→r7 | `evidence\round7-src.diff` | 623 добавленных / 5 удалённых строк |
| Diff INF | `evidence\round7-inf.diff` | версия и описание |
| Diff cmd | `evidence\round7-cmd.diff` | версия/дата/описание установщика |
| Доказательства qcpep | `evidence\qcpep-offsets.txt` | PE, секции, дизассемблер, строки декомпиляции |
| Проверка сборки | `evidence\build-verify.txt` | хэши, PE, импорты, отсутствие warning'ов |
| Копия r6-отчёта | `evidence\r6-REPORT.md` | исходный REPORT.md r6 |

SHA1-файлы `sha1`, `sha1.txt`, `out\sha1`, `out\sha1.txt` перезаписаны
скриптом сборки и указывают на r7.

---

## 2. Что именно добавлено относительно r6

Diff: `623 insertions(+), 5 deletions(-)`; удалены только 5 старых строк
(заголовок файла, сигнатура `QueryNtBase`, строка поиска `ntoskrnl`, начало
`# elishnt start`) — все они заменены эквивалентными/расширенными версиями.
Полный текст — `evidence\round7-src.diff`.

### 2.1. Новые константы и типы

- `QCPEP_CTX_RVA 0x1C7780` и полный набор смещений — `src\elishnt.c:156-193`.
- `QLINE` (отдельная ring-строка `Q=`) — `src\elishnt.c:396-401`;
  `QREASON_*` — `src\elishnt.c:403-407`.
- Поля qcpep в `EXT` — `src\elishnt.c:470-482`.
- Буфер Q-строк: 512 строк по 1024 байта текста, `src\elishnt.c:192`; выделяется
  опционально в `AllocResources` (`src\elishnt.c:2563-2571`), освобождается
  в `ReleaseResources` (`src\elishnt.c:2587-2590`).

### 2.2. Поиск образа

- `QueryNtBase` превращён в общий `QueryModuleBase(Needle, ...)`
  (`src\elishnt.c:890-944`), `QueryNtBase` остался обёрткой
  (`src\elishnt.c:946-949`). Для ntoskrnl поведение не изменилось.
- `QcpepInit` (`src\elishnt.c:1095-1138`) ищет модуль по подстроке `qcpep`,
  проверяет PE через существующий `ValidateImage`, проверяет, что весь
  диапазон `ctx..ctx+0x908` лежит в не-дискардируемой секции через
  `RvaInImage`, и только затем кэширует базу. При отсутствии — retry не чаще
  одного раза в 60 с (`Q_RETRY_100NS`, `src\elishnt.c:194`); во время
  выключенного дисплея module-list запрос не повторяется
  (`src\elishnt.c:1500-1506`).

### 2.3. Чтение и печать

- `QcpepBuildLine` — `src\elishnt.c:1161-1418`.
- `QAppend` — `src\elishnt.c:1422-1440`.
- `QFlush` — `src\elishnt.c:1444-1486`.
- `QcpepTick` (троттлинг 5 с) — `src\elishnt.c:1491-1512`.

### 2.4. Точки вызова

- Первая строка сразу после стартового блока — `src\elishnt.c:3021`.
- В цикле потока, после обычного сэмпла — `src\elishnt.c:2500`.
- Сброс Q-строк при включении дисплея — `src\elishnt.c:2415`.
- Сброс при Stop — `src\elishnt.c:3079`.
- Сброс Q-состояния при старте — `src\elishnt.c:2848-2856`.
- `QcpepInit` под взведённым Guard, до `Guard=0` — `src\elishnt.c:2999-3004`.

### 2.5. Что НЕ менялось

- `VALUES`, `SAMPLE_REC`, `OBS`, `FormatRecord`, `DiffValues` — без изменений;
  формат существующих записей журнала прежний.
- Параметры реестра (`Guard`, `IntervalMs`, `LogLines`, `SleepFlush`) — без
  изменений; новых параметров нет.
- Логика r6 «нет файлового I/O при выключенном дисплее» сохранена: Q-строки
  идут в отдельное кольцо в памяти, `QFlush` проверяет
  `SleepIoSuppressed()` (`src\elishnt.c:1444-1452`).
- Guard-протокол, version-gate (26100.4343/4349), обработка дисплея/эпохи,
  WDM-обвязка — не менялись.

---

## 3. qcpep8250: смещения и доказательства

### 3.1. Образ

**ФАКТ (PE):** `qcpep8250.sys` — ARM64, PE32+, `ImageBase=0x140000000`,
`SizeOfImage=0x240000` (2359296), `TimeDateStamp=0x67223CEE`.
Секция `.data`: RVA `0x183000`, `VirtualSize=0x52BE8`, то есть
`0x183000..0x1D5BE8`. `ctx` RVA `0x1C7780` и весь диапазон до `0x1C8088`
попадают в `.data`.
Доказательство: `evidence\qcpep-offsets.txt:5-17`; бинарник
`C:\elish-pc\data\share\drv\kona\Drivers\SOC\PowerManagement\qcpep8250.sys`.

**ФАКТ (дизассемблер):** `FUN_14001cd88` (`0x1CD88`) делает
`adrp x8,0x1401C7000; add x0,x8,#0x780` → `0x1401C7780`, то есть
`ctx = qcpep_base + 0x1C7780`.
Доказательство: `evidence\qcpep-offsets.txt:19-21`.

### 3.2. Таблица смещений

| Смещение | Что это | Доказательство |
|---|---|---|
| `ctx+0x630` | ULONG, число coordinated states (ожидается 3) | `qcpep8250.c:44915`; дизасм `0x140080408..0x140080410` |
| `ctx+0x628` | **указатель** на массив указателей state | `qcpep8250.c:44914`; дизасм `str x8,[x9]` на `0x1400803FC` |
| `ctx+0x618` | **указатель** на массив mode-entry по 0xC0 | `qcpep8250.c:45013-45015`; дизасм `ldr x8,[x10]` на `0x140080864` |
| `ctx+0x620` | ULONG, число mode-entry | `qcpep8250.c:15460` |
| `st+0x10` | ULONG `mi` (индекс mode-entry) | `qcpep8250.c:15568`, `:45014` |
| `st+0x14` | ULONG `si` (индекс внутри entry) | `qcpep8250.c:45015` |
| `entry+0x28` | указатель на таблицу mode по 0xA8 | `qcpep8250.c:45014` |
| `mode+0x40` | enter-callback (op=1, pre-execute) | `qcpep8250.c:15600-15629` |
| `mode+0x48` | exit-callback (op=2) | `qcpep8250.c:15633-15662` |
| `mode+0x50` | complete-callback (op=3) | `qcpep8250.c:15666-15695` |
| `ctx+0x98` | ULONG, число sleep-наборов | `qcpep8250.c:18666`; дизасм `0x140030D24` |
| `ctx+0xA0` | **указатель** на массив sleep-записей по 0x158 | `qcpep8250.c:18687-18702`; дизасм `ldr x8,[x10]` на `0x140030D18` |
| `rec+0x38` | указатель на 0x28-байтный AMC-дескриптор | `qcpep8250.c:18689-18703` |
| `ctx+0x8F0` | **указатель** на массив per-CPU записей по 0x38 | `qcpep8250.c:15582-15589`; дизасм `0x140026E28-0x140026E34` (`ctx+0x840+0xB0`) |
| `ctx+0x8F8` | ULONG, число CPU | `qcpep8250.c:15575`, `:15701` |
| `cpu+0x20` | указатель на массив 0x18-байтных записей | `qcpep8250.c:15366` |
| `cpu+0x28` | ULONG, число слотов | `qcpep8250.c:15353-15365` |
| `cpu+0x2C` | ULONG, текущий индекс записи | `qcpep8250.c:15365` |
| `cpu+0x30` | ULONG, суммарное число записей | `qcpep8250.c:15374` |
| `record+0x08` | ULONG `mode` (1=pre-execute) | `qcpep8250.c:15367-15368` |

### 3.3. Важная поправка к формулировке задания

В задании цепочка записана как
`st=[ctx+0x628+i*8]` и `mode=[ctx+0x618+mi*0xC0+0x28]+si*0xA8`.
Декомпиляция и дизассемблер показывают **ещё одно разыменование**:
`ctx+0x628` и `ctx+0x618` — это указатели на массивы, а не inline-массивы.
Фактически:

```
state_array = *(QWORD *)(ctx + 0x628);          // 0x801D0: str x8,[ctx+0x628]
st          = *(QWORD *)(state_array + id*8);   // 0x80750: ldr x8,[x8]
mi          = *(DWORD *)(st + 0x10);
si          = *(DWORD *)(st + 0x14);
mode_array  = *(QWORD *)(ctx + 0x618);          // 0x80750: ldr x8,[ctx+0x618]
entry       = mode_array + mi*0xC0;
table       = *(QWORD *)(entry + 0x28);         // 0x80750: ldr x8,[x10]
mode        = table + si*0xA8;
```

Доказательство: `qcpep8250.c:44914` (запись указателя), `:45013-45015`
(двойное разыменование), дизасм `evidence\qcpep-offsets.txt:34-70`
(`0x140080834 ldr x8,[x11]`, `0x140080864 ldr x8,[x10]`). В коде r7
реализовано именно фактическое двойное разыменование
(`src\elishnt.c:1217-1260`); формулировка задания без второго `*` дала бы
чтение по адресу самого поля `ctx+0x628` и мусор.

Аналогично `ctx+0xA0` — указатель на массив sleep-записей
(`src\elishnt.c:1298-1311`), а не inline-массив.

---

## 4. Что и как читается (по шагам)

Каждый Q-тик, если qcpep найден и `ctx` читается:

1. **База.** `QcpepInit` ищет `qcpep` в `SystemModuleInformation`,
   `ValidateImage` проверяет MZ/PE/ARM64/PE32+, `SizeOfImage`;
   `RvaInImage(..., 0x1C7780, 0x908)` проверяет попадание всего контекста в
   не-дискардируемую секцию. Кэшируются `base`, `size`, `timestamp`.
2. **`ctx+0x630`.** `SafeRead32`; значение >64 считается недостоверным и
   даёт `Q=unavailable reason=ctx-count`. `st=<N>` печатается как есть;
   ожидается 3.
3. **States, i=0..min(N,4)-1.**
   `state_array = [ctx+0x628]`; `st = [state_array + i*8]`; проверяются
   kernel VA, 8-байтное выравнивание, `MmIsAddressValid`; читаются
   `mi=[st+0x10]`, `si=[st+0x14]`; `mi` дополнительно ограничивается
   `[ctx+0x620]`, `si` — счётчиком `[entry+0x20]`, если они читаемы.
   Затем `mode_array=[ctx+0x618]`, `entry=mode_array+mi*0xC0`,
   `table=[entry+0x28]`, `mode=table+si*0xA8`; читаются
   `[mode+0x40]`, `[mode+0x48]`, `[mode+0x50]`.
   Каждый указатель печатается как RVA (`0x00015db0`), если он внутри
   `[base, base+size)`, иначе `raw:0x...`; `0` печатается как `0`.
4. **Sleep-AMC.** `[ctx+0x98]` — число наборов. `sleep_array=[ctx+0xA0]`;
   для первых `min(N,3)` записей `[sleep_array+i*0x158+0x38]` — указатель
   на 0x28-байтный дескриптор; `SafeReadBytes` читает 0x28 байт; печатаются
   `type` (DWORD в +0) и первые 16 байт hex.
5. **Per-CPU кольца.** `stats=[ctx+0x8F0]`, `cpus=[ctx+0x8F8]`
   (ограничение 16). Для каждого CPU: `entry=stats+cpu*0x38`;
   `rec=[entry+0x20]`, `cap=[entry+0x28]`, `head=[entry+0x2c]`,
   `total=[entry+0x30]`. Сканируется `min(cap,256)` слотов по 0x18 байт;
   `mode=[rec+j*0x18+8]`; считается FNV-1a-хеш по `mode`, число `mode==1`
   и суммарный счётчик.

Все чтения — только `SafeRead8/32/64/Bytes`; прямых `*(volatile ...)` в
qcpep-коде нет. Ни одна ошибка подчтения не роняет драйвер: ставится
`na` и инкремент `qbad`, а при нечитаемом контексте/счётчике печатается
`Q=unavailable reason=...`.

---

## 5. Формат строки `Q=` и как её читать

Строка — одна физическая строка журнала (здесь разбита для читаемости):

```
Q=T=<time> qcpep=ok base=<hex16> sz=<hex8> ts=<hex8> ctx=<hex16> st=<N>
  s0=mi=<m>,si=<s>,en=<ptr>,ex=<ptr>,cm=<ptr>
  s1=... s2=... s3=...
  sl=<S> a0=t<T>:<32 hex> a1=... a2=...
  cpus=<C> c0=<total>:<hash8>:<n1>:<scan>:<head> c1=... cN=...
  qbad=<B>
```

При недоступности:

```
Q=unavailable reason=missing T=<time>
Q=unavailable reason=bad-image T=<time>
Q=unavailable reason=ctx-rva T=<time>
Q=unavailable reason=ctx-count T=<time>
```

Стартовые строки (схема, не измерение):

```
# elishnt start ver=r7 build=26100 ubr=4349 ... qcpep=ok
# ntbase=0x... epoch_guid=yes
# qcpep base=0x... size=0x00240000 ts=0x67223cee ctx_rva=0x001c7780 reason=none
```

Расшифровка:

| Поле | Смысл |
|---|---|
| `qcpep=ok` | образ найден, PE и `ctx`-диапазон проверены |
| `base` / `sz` / `ts` | runtime-база, `SizeOfImage`, `TimeDateStamp` загруженного qcpep |
| `ctx` | `base+0x1C7780` |
| `st=N` | `[ctx+0x630]`; ожидается 3 |
| `sN=mi=...,si=...` | индексы state → mode-entry → mode |
| `en=0x00015db0` | enter-callback как RVA внутри qcpep (нулевое смещение = NULL) |
| `en=raw:0x...` | указатель вне образа qcpep — сырое значение |
| `ex` / `cm` | exit / complete callbacks |
| `sl=S` | `[ctx+0x98]`; `0` = sleep-AMC пуст |
| `aN=t<T>:<hex>` | AMC-дескриптор: `type` и первые 16 байт; `type==1` — валидная запись по `0x2F788` |
| `cpus=C` | `[ctx+0x8F8]`, ограничено 16 |
| `cN=total:hash:n1:scan:head` | суммарное число записей, FNV-1a по `mode` в кольце, число `mode==1`, просканировано слотов, текущий индекс |
| `qbad=B` | число неудачных подчтений в этой строке (частичный отказ) |

**Как использовать:**

- `st` должен стать `3` после `0x24 LPI_COORDINATED_STATES`. Если `st=0`,
  qcpep ещё не получил наборы; если `st` не 3 — смотреть, что доставил ACPI.
- Если у DRIPS-состояния `en=0x00015db0` — это известный телеметрический
  путь `0x15DB0` (сверяет AMC, не программирует TCS). Если `en=0` —
  `0x26A88` пропустит вызов, pre-execute формально успешен, но ничего не
  делает. Если `en` — другой RVA/raw, это другой entry, и его нужно
  сопоставлять с декомпиляцией.
- `sl=0` — sleep-AMC пуст; `aN=t1:...` — есть валидные дескрипторы.
- `cN`: `total` монотонно растёт при каждой записи в кольцо; `n1` —
  сколько записей в текущем окне имеют `mode==1` (pre-execute). Рост
  `total`/`n1` между двумя `Q=` строками — прямой признак активности
  `0x26A88` на этом CPU. `hash`/`head` помогают заметить изменение даже
  при переполнении кольца; `scan` — сколько слотов реально просмотрено
  (не более 256).
- `qbad>0` — часть полей не прочиталась; смотреть `na` в соответствующем
  поле. `Q=unavailable` — не прочитался сам контекст/счётчик.

**Частота:** при включённом/неизвестном дисплее — не чаще одного раза в 5 с;
при выключенном — на 30-секундном sleep tick, строка кладётся в
512-строчное кольцо и сбрасывается при включении дисплея или Stop.
Файлового I/O при выключенном дисплее нет. При переполнении Q-кольца в лог
попадёт `# q ring overflow: dropped N oldest Q lines`.

---

## 6. Проверки безопасности

| # | Проверка | Где |
|---|---|---|
| 1 | qcpep ищется только через `SystemModuleInformation`; PE проверяется `ValidateImage` (MZ/PE/ARM64/PE32+, `SizeOfImage` 1 MiB..256 MiB) | `src\elishnt.c:890-944`, `:1095-1138` |
| 2 | Весь `ctx`-диапазон `0x1C7780..0x1C8088` обязан лежать в не-дискардируемой секции | `src\elishnt.c:1122-1125` |
| 3 | Каждый указатель: non-NULL, canonical kernel VA (`>=0xFFFF800000000000`), 8-байтное выравнивание для структур, `MmIsAddressValid` | `src\elishnt.c:1217-1228`, `:1240-1260`, `:1298-1311`, `:1338-1355` |
| 4 | Каждое чтение — `SafeRead8/32/64/Bytes`, внутри `__try/__except`, с проверкой первого и последнего байта | `src\elishnt.c:653-708`; вызовы в `:1217-1410` |
| 5 | Нет записи в qcpep/ntoskrnl/MMIO: в qcpep-коде нет `WRITE_REGISTER*`, `MmMapIoSpace`, `__out`, `__st` | `evidence\build-verify.txt:29-30` (grep: none) |
| 6 | Нет блокировок и изменения IRQL в qcpep-пути | статический grep: `KeAcquireSpinLock`/`KfRaiseIrql` в новых строках отсутствуют |
| 7 | Нет файлового I/O при выключенном дисплее: Q-строки в отдельном ring, `QFlush` уважает `SleepIoSuppressed()` | `src\elishnt.c:1422-1488`; `:2415`, `:2500`, `:3079` |
| 8 | Ошибка qcpep не валит драйвер: `Q=unavailable`, `na`, `qbad` | `src\elishnt.c:1166-1182`, `:1405-1414` |
| 9 | Жёсткие границы: states ≤4, sleeps ≤3, CPUs ≤16, scan ≤256; `mi`/`si` ограничены, если читаемы счётчики | `src\elishnt.c:182-185`, `:1230-1258` |
| 10 | Guard взводится до первых чтений; qcpep-инициализация тоже под Guard | `src\elishnt.c:2999-3004` |
| 11 | Параметры реестра не изменены, новых нет | diff: `OpenParams` не менялся |
| 12 | Импорты только `ntoskrnl.exe`/`HAL.dll`; новых API нет | `evidence\build-verify.txt:18-20` |
| 13 | Сборка ARM64 native, PE32+, `IMAGE_FILE_MACHINE_ARM64` | `evidence\build-verify.txt:11-16` |

Ограничения, заложенные сознательно:

- `mi`/`si` проверяются по счётчикам `ctx+0x620` и `entry+0x20` только если
  те читаемы; иначе действует жёсткий предел 64. Это защищает от чтения
  далёкой памяти при повреждённом контексте.
- `scan` per-CPU кольца ограничен 256 слотами, даже если `cap` больше.
  Это компромисс между полнотой и стоимостью чтения в sleep tick.
- Q-строка при выключенном дисплее генерируется раз в 30 с (sleep tick), а
  не раз в 5 с: иначе пришлось бы будить CPU каждые 5 с и мешать тому сну,
  который измеряется. 5-секундный троттлинг при бодрствовании соблюдён.

---

## 7. Сборка

Команда (из `C:\elish-pc\work\dev\elishnt-r7`):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build-elishnt.ps1
```

Скрипт r6 не менялся: clang-cl + lld-link, WDK 10.0.28000.2526 из
`C:\elish-pc\work\dev\elishpcie-gpio20\winsdk`, `/kernel`, ARM64,
`/NODEFAULTLIB`, `ntoskrnl.lib` + `hal.lib`. Сборка прошла локально без
ошибок; предупреждения — только из заголовков WDK (`arm64_neon.h`, `wdm.h`),
в `elishnt.c` предупреждений нет (`evidence\build-verify.txt:22-23`).

Результат:

```
out\elishnt.unsigned.sys   108032 bytes
SHA1 SYS     c7dc4ad50326f5d9646129c9426c5f1c0cbc1ec5
SHA1 source  2a7192d3e18847e3f55ba1078592b1dcd1ff604e
SHA1 build   84761956b2bdcd207e4b16c36a28ba8ce6cbc3fc
```

Подпись, каталог, установка и запуск на устройстве — **не выполнялись**
(запрещено условиями). Это следующий шаг координатора.

---

## 8. Что проверено, а что нет

**Проверено (ФАКТ):**

- исходник компилируется под ARM64 без warning'ов в `elishnt.c`;
- PE-заголовки, `Machine=ARM64`, `Subsystem=NATIVE`, импорты — только
  `ntoskrnl.exe`/`HAL.dll`;
- смещения qcpep подтверждены декомпиляцией и дизассемблером
  (`evidence\qcpep-offsets.txt`);
- `ctx`-диапазон укладывается в `.data` загруженного образа;
- статический grep не находит write/MMIO-примитивов в новом коде;
- существующий формат записей и параметры реестра не изменены (diff).

**Не проверено (ГИПОТЕЗА/ожидание):**

- живые значения `st`, `en/ex/cm`, `sl`, `cN` на планшете;
- что `[mode+0x40]` для DRIPS действительно `0x15DB0`, а не другой RVA;
- что `ctx+0x630` на живом драйвере равно 3 (по документации — да, но
  в этом каталоге live-замера нет);
- поведение при гонке с выгрузкой/переинициализацией qcpep: чтения
  защищены `MmIsAddressValid`+SEH, но значения могут быть несогласованными;
- что Q-строки не переполнят 512-строчное кольцо за очень долгий сон
  (при 30 с на строку это ~4.2 ч; при переполнении будет явное
  `# q ring overflow`).

---

## 9. Карта изменений (для ревью)

| Строки `src\elishnt.c` | Что |
|---|---|
| 1-108 | заголовок r7, описание Q-наблюдателя, safety-блок |
| 156-194 | константы qcpep, лимиты, QLINE, cadence |
| 396-407 | `QLINE`, `QREASON_*` |
| 470-482 | поля qcpep в `EXT` |
| 890-949 | `QueryModuleBase` + обёртка `QueryNtBase` |
| 1067-1512 | весь read-only qcpep-обозреватель: init, format, append, flush, tick |
| 2415 | `QFlush(TRUE)` при включении дисплея |
| 2500 | `QcpepTick(FALSE)` в цикле |
| 2563-2571, 2587-2590 | выделение/освобождение Q-кольца |
| 2705-2738 | `ver=r7`, `qcpep=ok/missing`, `# qcpep base=...` |
| 2848-2856 | сброс qcpep-состояния при старте |
| 2999-3004 | `QcpepInit` под Guard |
| 3021 | первая Q-строка |
| 3079 | финальный `QFlush` в Stop |

Полный diff: `evidence\round7-src.diff`. Diff INF: `evidence\round7-inf.diff`.
Diff установщика: `evidence\round7-cmd.diff`.

---

## 10. Файлы поставки

```
src\elishnt.c                 r7-исходник
out\elishnt.unsigned.sys      собранный, неподписанный ARM64
out\elishnt.map, .obj, pe.txt артефакты сборки
elishnt.inf                   DriverVer 11/07/2026,7.0.0.0
elishnt_system.cmd            установщик, 7.0.0.0 / 11-07-2026
build-elishnt.ps1             сборка (не менялась)
evidence\round7-src.diff      diff r6→r7
evidence\round7-inf.diff      diff INF
evidence\round7-cmd.diff      diff cmd
evidence\qcpep-offsets.txt    PE/секции/дизасм/декомпиляция
evidence\build-verify.txt     проверка сборки
evidence\imports.txt          импорты
evidence\pe-headers.txt       PE-заголовки
evidence\r6-REPORT.md         исходный отчёт r6
```

**Подпись, установка, запись на устройство и любые действия с `C:\kd` — не
выполнялись.**
