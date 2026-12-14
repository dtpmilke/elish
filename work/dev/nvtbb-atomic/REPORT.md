# nvtbb-atomic — отчёт

Дата: 2026-11-06. Обновлено: 2026-11-07 — правка утечки `gNvtFw` (раздел 3.9).
Песочница: `C:\elish-pc\work\dev\nvtbb-atomic`.
База: `C:\elish-pc\work\dev\nvtbb-disp` (nvtbb-disp, подписанный `1c779ea8`).
Задача: убрать `fw wdt reset` прошивки NT36523, сделав SPI-окна атомарными, добавив паузу
100–200 мкс после `set_page` и включив idle-poll 60 мс с параметром `NvtIdlePollMs`.

Ничего на планшете не запускалось: ssh/scp/adb/fastboot/kd, `C:\kd\in.txt`, `secrets\`,
подпись (`osslsigncode`), веб и установка пакетов не использовались. Записи — только внутри
этой песочницы; `nvtbb-disp`, `fixes`, `docs`, `data` и `secrets` только читались.

## Короткий вывод

1. В базовой сборке `nvtbb-disp` флаг `NVT_FIX_ATOMIC` **не включён** (`build-nosign.sh:12`),
   поэтому `ATOMIC_BEGIN/END` — пустышки, и поток опроса может быть вытеснен внутри CS-low.
2. Сделаны отдельные атомарные окна на **DISPATCH_LEVEL** ровно вокруг CS-low→CS-high:
   `NvtWriteRaw` и `NvtReadRaw`. `set_page` — отдельное окно; между ним и данными CS высокий
   и стоит пауза 150 мкс (`KeStallExecutionProcessor`), уже вне атомарного окна.
3. Внутри окна нет логов, реестра, ожиданий, аллокаций и pageable-кода. Остались только
   MMIO-записи/чтения TLMM, `KfRaiseIrql`/`KfLowerIrql` и (для диагностики)
   `KeQueryPerformanceCounter`; последний — HAL-чтение счётчика, не ожидание.
4. Включён idle-poll: после 500 мс без касаний опрос раз в 60 мс, при касании снова 8 мс.
   Интервал настраивается параметром `NvtIdlePollMs` (REG_DWORD, 8..1000, по умолчанию 60).
5. `NVT_WDT_FRAMES` возвращён к 11 (как Linux/rel12), а не 2; pinning/real-time priority
   удалены — они не нужны для атомарности и сами по себе опасны.
6. Сборка: 0 ошибок, 27 предупреждений (все — WDK-заголовки и `NVT_RELEASE`-переменные;
   новых от изменённого кода нет). Выход: `out\nvtbb-atomic.unsigned.sys`, 336896 байт,
   **SHA1 638A9D03C87426FAFDBD3DA391A0055142EE196C** (после правки утечки; до неё было
   `C3D5921B...`).
7. Ожидаемый эффект: в быстром SPI кадр 65 байт ≈ 0,65 мс, атомарное окно не даёт растянуть
   его вытеснением. Если на устройстве `spi max` останется ~2,7 мс (медленный SPI), то
   причина — уже не вытеснение, а сама длина транзакции; тогда нужен аппаратный SPI/INT или
   уменьшение кадра, а не только IRQL-окно.
8. По ревью Gemini устранена утечка `gNvtFw` (~192 КБ non-paged pool): буфер освобождается
   на ошибке распаковки, при выходе `PollThread` и в `EvtReleaseHardware` после остановки
   потока, с обнулением указателя. Подробности и доказательства — раздел 3.9.

---

## 1. База и идентификаторы

| Что | Размер | SHA1 |
|---|---:|---|
| `work\dev\signed\nvtbb-disp.sys` — **подписанный** nvtbb-disp (`1c779ea8`) | 335104 | `1C779EA86046169193E2ED43F8908B6657502DF2` |
| `work\dev\nvtbb-disp\out\nvtbb-disp.unsigned.sys` — **unsigned** база | 332800 | `F381BB157F405AFAB6157A3757921C617617BE97` |
| `work\dev\nvtbb-disp\nvtbb.c` — исходник базы | 54067 | `C2E79ABD7CFD46436784742B3F981E07F50964DE` |
| `work\dev\nvtbb-atomic\nvtbb.c` — этот исходник (после правки утечки) | 59433 | `74842957EE4B3214CD3AFD97CE2FDEE29FC944ED` |
| `work\dev\nvtbb-atomic\nvtbb.c.leakfix.orig` — исходник до правки утечки | 58675 | `6EBEA139C9551912E47D243BBBD958A0041944AC` |
| `work\dev\nvtbb-atomic\out\nvtbb-atomic.unsigned.sys` — этот бинарник (после правки утечки) | 336896 | `638A9D03C87426FAFDBD3DA391A0055142EE196C` |
| `work\dev\nvtbb-atomic\build.ps1` | 7197 | `530A90CE5087DDA089BA195EFE9F1E2294BEF796` |
| `work\dev\nvtbb-atomic\nvtbb.inf` | 1113 | `F989AC5962E6693A529499FE86DEA5C2A7A7242C` |
| `work\dev\nvtbb-atomic\fwz.h` (копия, без изменений) | 1857580 | `3B403D824792A17B0690FDCF67F978541D15BF03` |
| `work\dev\nvtbb-atomic\stubs.c` (копия, без изменений) | 724 | `FCC99DAA37B6386CDF07915238D2FC6E04A2E9F5` |

`1c779ea8` — это **подписанный** файл; его хеш и размер не совпадают с unsigned-сборкой
`F381BB15` (332800) именно из-за подписи. Исходник и флаги `nvtbb-disp` взяты как база;
новый бинарник — `638A9D03`, unsigned. Хеш `C3D5921B` — предыдущая сборка до правки утечки
(`nvtbb.c` `6EBEA139`); правка и её diff — в разделе 3.9.

Копии `fwz.h` и `stubs.c` побайтно совпадают с `nvtbb-disp` (хеши выше). `fw.h` не нужен:
`fwz.h` самодостаточен (содержит оба массива и `gNvtFws`).

---

## 2. Что именно ломается: факты и гипотезы

### 2.1. Факты из логов

- `C:\elish-pc\work\runs\sleep-20261106\nvtbb-tail.txt:157` — `13:43:19 d0: poll parked`.
- Там же `:161` — `14:08:12 d0: poll resumed`: **25 минут в парковке**, SPI-транзакций нет.
- Там же `:191-194` — после возобновления, примерно через 14 с опроса:
  `frames: FD/FE (fw reset)` → `fw wdt reset` → `reload 4: ok`.
- `NvtDiag` в этот момент читает `ctl 001 200 200 200 io 1 0 0 3 | trim 20 00 01 23 65 03 |
  reset a3 fw 1a/e5`: шина жива, trim валиден, `reset a3` = `NORMAL_RUN`, версия fw читается.
  Значит, это не «шина умерла» и не зависание драйвера на MMIO; прошивка действительно
  перезапускается и снова работает.
- В парковке (25 мин) сбросов нет; после возобновления опроса — есть. Корреляция с SPI-опросом,
  а не с каким-то 30/60/120-секундным таймером.

### 2.2. Как детектируется `fw wdt reset`

`PollThread` считает `WdtRun`: если первые 6 байт кадра — только `0xFD`/`0xFE`, счётчик растёт;
при `WdtRun >= NVT_WDT_FRAMES` драйвер пишет `NvtDiag("fw wdt reset")` и перезаливает fw.
В базе `NVT_FIX_ATOMIC` порог был бы 2, но базовая сборка его не включает; фактический порог 11
(11 кадров × 8 мс ≈ 88 мс). Это тот же признак, что `nvt_wdt_fw_recovery` в Linux/Xiaomi
(`nt36xxx.c`), только там счёт идёт по `point_data[1..6]`, а здесь по `P[0..5]`.

### 2.3. Гипотеза о причине

**ГИПОТЕЗА (главная):** WDT прошивки срабатывает, если CS удерживается низким (или клок
остановлен) дольше ~1–2 мс. При bit-bang ~190 кГц кадр 65 байт идёт ~2,7 мс; при быстром
~0,8 Мбит/с — ~0,65 мс. Поэтому медленный SPI даёт почти постоянные `FD/FE`, быстрый — редкие,
а любое вытеснение потока внутри быстрого кадра снова переводит CS-low за предел.

**ФАКТ:** базовая сборка `nvtbb-disp` собрана без `NVT_FIX_ATOMIC`:
`work\dev\nvtbb-disp\build-nosign.sh:12` содержит только
`-DNVT_RELEASE -DNVT_FIX_D0 -DNVT_FIX_DISP`. Макросы `ATOMIC_BEGIN/END` в этом случае —
`do { } while (0)`, то есть окна не поднимают IRQL.

**ФАКТ:** в базовом `nvtbb.c` уже есть `ATOMIC_BEGIN/END` вокруг `NvtWriteRaw`/`NvtReadRaw`,
но без флага они не работают. Кроме того, в базе `NvtReadAt`/`NvtWriteAddr` и чтение кадра
оборачивали в **внешнее** атомарное окно всю пару `set_page + data`, а пауза после `set_page`
внутри такого окна была бы 150 мкс на DISPATCH. Поэтому просто включить флаг недостаточно:
нужно перестроить границы окон и вынести паузу наружу.

**ГИПОТЕЗА (протокольная гигиена):** пауза 100–200 мкс после `set_page` нужна чипу, чтобы
принять страницу до следующей команды. В mainline NT36xxx это `usleep_range(100, 200)` после
`regmap_noinc_write`; в Xiaomi-драйвере паузы нет, но `set_page` и данные идут отдельными
`spi_sync`, то есть CS между ними высокий. Наш код теперь делает так же, но с явной паузой.

**ГИПОТЕЗА (мягкая мера):** idle-poll 60 мс снижает число транзакций в простое в 7,5 раза
(125/с → ~16,7/с), что уменьшает вероятность попасть в WDT и снимает 1 мс таймер в простое.
При касании темп возвращается к 8 мс, поэтому отзывчивость не должна страдать сильнее ~60 мс
на первом касании.

---

## 3. Что изменено

### 3.1. Флаги сборки

`build.ps1` собирает с:

```
-DNVT_RELEASE -DNVT_FIX_D0 -DNVT_FIX_DISP -DNVT_FIX_ATOMIC -DNVT_FIX_IDLEPOLL
-DNVT_WDT_FRAMES=11 -DNVT_PAGE_DELAY_US=150 -DNVT_SPI_TIMING=1
```

Это одна сборка со всеми тремя мерами. `NVT_FIX_D0`/`NVT_FIX_DISP` — существующая парковка
по D0/экрану, она не менялась. `NVT_FIX_ATOMIC` теперь означает **только** IRQL-окна и
кусковую заливку, без pinning/priority. `NVT_FIX_IDLEPOLL` включает простой 60 мс.

### 3.2. Атомарное окно SPI

**Что именно в окне.** `NvtWriteRaw` и `NvtReadRaw`:

```
ATOMIC_BEGIN();                 // KeRaiseIrql(DISPATCH_LEVEL, &old)
PinOutRaw(CS, FALSE);           // ассерт CS
... first byte + data ...       // все биты/байты
PinOutRaw(CS, TRUE);            // деассерт CS
[диагностика длительности]
ATOMIC_END();                   // KeLowerIrql(old)
```

То есть окно — **от ассерта CS до деассерта CS включительно**. `NvtSetPage` — отдельная
CS-транзакция (своё окно), пауза после неё — уже вне окна, при CS high. Логическая пара
`set_page + data` намеренно **не** одно окно: между ними CS высокий, и именно это позволяет
сделать паузу 150 мкс, не держа DISPATCH 150 мкс.

**Почему DISPATCH_LEVEL, а не выше.** В `wdm.h` (WDK 10.0.28000) `KfRaiseIrql` объявлен с
`_IRQL_requires_max_(DISPATCH_LEVEL)` и `_IRQL_raises_(DISPATCH_LEVEL)` (`wdm.h:19628-19630`),
а `KeRaiseIrql` — макрос `*(b) = KfRaiseIrql(a)` (`wdm.h:19624`). DISPATCH уже запрещает
вытеснение потока планировщиком и откладывает DPC до снижения IRQL. Более высокий IRQL
(CLOCK_LEVEL/DIRQL) не даёт ничего для атомарности **потока**, но маскирует лишние прерывания
и увеличивает latency; для этой задачи он не нужен и опасен.

**Почему не спинлок.** Нам не нужно взаимное исключение — только запрет вытеснения. Спинлок
сам поднял бы IRQL до DISPATCH и добавил бы contention/оверхед; `KeRaiseIrql` — ровно то, что
нужно.

**Что гарантирует, что внутри нет блокировки.** В окне вызываются только:

- `PinOutRaw` — `WRITE_REGISTER_ULONG`/`READ_REGISTER_ULONG` по TLMM (MMIO, не pageable);
- `BbMosi`, `BbByte`, `BbByteOut`, `BbByteSlow` — только MMIO и ветвления, без вызовов ОС;
- `KfRaiseIrql`/`KfLowerIrql` — HAL, не pageable, без ожиданий;
- `KeQueryPerformanceCounter` — только при `NVT_SPI_TIMING=1`, HAL-чтение счётчика, не ожидание
  (можно выключить `-DNVT_SPI_TIMING=0`).

Внутри **нет** `NvtLog`, `RegMark`, `SleepMs`, `KeWaitForSingleObject`,
`KeWaitForMultipleObjects`, `ExSetTimerResolution`, `ExAllocatePool2`, `Zw*`, `Wdf*`,
`Rtl*` с блокировкой, pageable-кода и аллокаций. `NvtLog`/`RegMark` сами проверили бы
`KeGetCurrentIrql() == PASSIVE_LEVEL`, но мы их туда не зовём. Код драйвера не имеет
PAGE-секции: в map только `.text/.rdata/.data/.bss/.pdata`, без `.pagedata`; все `Bb*`
лежат в `.text`.

**Защита от `gMmioOff` посреди байта.** Раньше `PinOut`/`BbMosi`/`BbByte*` проверяли
`gMmioOff` на каждом бите и могли вернуться, не выставив CS high. Теперь `gMmioOff`
проверяется **один раз на транзакцию** (в `NvtWriteRaw`/`NvtReadRaw`), а CS high в конце
выставляется безусловно. Все писатели `gMmioOff` — PASSIVE-потоки/колбэки (`EvtD0Exit`,
`NvtGateSet`), а окно идёт на DISPATCH, поэтому внутрь окна они не попадут. Это и
доказательство, и защита от оставления шины в CS-low.

**Аборт длинной заливки.** В цикле кусков `NvtDownloadOnce` добавлена проверка `gMmioOff`
в начале каждой итерации: при D0Exit поток не тратит 150 мкс на каждый оставшийся кусок,
а выходит из заливки в пределах текущего куска.

### 3.3. Пауза 100–200 мкс после `set_page`

`NvtSetPageDelay()` — `KeStallExecutionProcessor(150)` (define `NVT_PAGE_DELAY_US=150`).
Вызывается после **каждого** `NvtSetPage`: в `NvtReadAt`, `NvtWriteAddr`, `SetBldCrcBank`,
в цикле заливки, после `NvtSetPage(EVENT_BUF_ADDR)` и
`NvtSetPage(EVENT_BUF_ADDR | EVENT_MAP_RESET_COMPLETE)`, а также в чтении кадра
`PollThread`. Пауза стоит **после** возврата `NvtSetPage`, то есть при CS high и на IRQL
вызывающего (PASSIVE), вне `ATOMIC_BEGIN/END`.

Почему `KeStallExecutionProcessor`, а не `SleepMs(1)`: 1 мс — это в 5–10 раз больше
запрошенного и зависит от планировщика; `KeStallExecutionProcessor(150)` даёт точные 150 мкс
и не требует ожидания объекта. Стоимость: 150 мкс × 125/с ≈ 1,9 % CPU в активном темпе, в
простое 60 мс — ~0,25 %. Это осознанная плата за протокольную паузу.

### 3.4. Idle-poll 60 мс и `NvtIdlePollMs`

- После `NVT_IDLE_AFTER_MS=500` мс без касаний `Timeout` становится
  `-gIdlePollMs * 10000` (60 мс по умолчанию), 1 мс таймер снимается (`NvtTimerResOff`).
- При касании (`n != 0` или валидный кадр `Kind == 0`) `LastActiveMs` обновляется, следующий
  виток снова 8 мс и `NvtTimerResOn`.
- `gIdlePollMs` читается из ключа службы `HKLM\SYSTEM\CurrentControlSet\Services\nvtbb`,
  значение `NvtIdlePollMs` (REG_DWORD), по умолчанию `NVT_IDLE_POLL_MS=60`, clamp 8..1000.
  В INF добавлен `HKR,,NvtIdlePollMs,0x00010001,60` в `[nvtbb.Svc.Reg]`.
- В лог пишется:
  `idlepoll: after 500 ms idle poll every 60 ms (NvtIdlePollMs, active 8 ms)`.
- Компромисс: первое касание после простоя может ждать до 60 мс; детект `FD/FE` при 11 кадрах
  в простое занимает до 660 мс (11 × 60 мс) вместо 88 мс. Это допустимо: в простое нет
  пользовательского ввода, а число транзакций и шанс WDT падают в 7,5 раза.

### 3.5. WDT-порог и отказ от pinning/priority

- `NVT_WDT_FRAMES` теперь по умолчанию **11** (и сборка явно задаёт 11). Старое значение 2
  под `NVT_FIX_ATOMIC` было слишком агрессивным: один рваный/переходный кадр мог вызвать
  ненужную перезаливку ~2 с, то есть дополнительную SPI-активность. 11 совпадает с
  Linux/rel12.
- Удалены `KeSetSystemAffinityThreadEx`, `KeSetPriorityThread(LOW_REALTIME_PRIORITY)` и
  `KeRevertToUserAffinityThreadEx`. Атомарность даёт IRQL-окно; pinning не мешает
  вытеснению более приоритетным потоком/IRQ, а real-time priority может голодать систему.
  В логе теперь `atomic: CS window DISPATCH_LEVEL, page delay 150 us, up chunk 128,
  wdt frames 11, timing 1`.

### 3.6. Диагностика длительности CS-low

`NVT_SPI_TIMING=1`: в `NvtWriteRaw`/`NvtReadRaw` замеряется интервал от ассерта CS до
деассерта (точнее, от `KeQueryPerformanceCounter` сразу после `KeRaiseIrql` до второго
чтения после CS high). В `wdtstat` раз в 60 с добавляется:

```
| spi max <N> us, >2ms <M>
```

`spi max` — максимум за последний 60-секундный интервал (сбрасывается после лога),
`>2ms` — накопительный счётчик транзакций длиннее 2 мс (верхняя оценка WDT-предела).
Это позволяет на устройстве сразу увидеть, помогает ли атомарность: если `spi max`
остаётся ~650 мкс и `>2ms 0`, окно работает; если `spi max` ~2700 мкс, включился медленный
SPI и причина уже в самой длине транзакции. Логирование — раз в 60 с, не на каждую
транзакцию (никакого `ZwFlushKey` в горячем пути).

### 3.7. Список изменённых функций/строк

| Файл/функция | Что |
|---|---|
| `nvtbb.c:52-98` | шапка, `NVT_WDT_FRAMES=11`, `NVT_PAGE_DELAY_US=150`, `NVT_SPI_TIMING=1`, комментарий к `ATOMIC_*` |
| `nvtbb.c:195-218` | `gSpiMaxUs/gSpiOver2ms/gSpiFreq`, `PinOutRaw`, `PinOut` |
| `nvtbb.c:254-323` | `BbMosi`/`BbByte*`: убраны per-bit проверки `gMmioOff`, slow-путь через `PinOutRaw` |
| `nvtbb.c:326-401` | `NvtSpiTimingRecord`, `NvtWriteRaw`, `NvtReadRaw`: окно CS-low→CS-high, тайминг |
| `nvtbb.c:407-438` | `NvtSetPage`, `NvtSetPageDelay`, `NvtWriteAddr`, `NvtReadAt` — пауза вне окна |
| `nvtbb.c:550-562` | `SetBldCrcBank` — пауза после `set_page` |
| `nvtbb.c:583-595` | цикл заливки — `gMmioOff` в начале куска, пауза после `set_page`, без внешнего окна |
| `nvtbb.c:613-625` | `NvtDownloadOnce` — паузы после `set_page` |
| `nvtbb.c:762-766` | `gIdlePollMs` |
| `nvtbb.c:1041-1054` | инициализация `gSpiFreq`, лог `atomic:`; без pinning/priority |
| `nvtbb.c:1073-1087` | чтение/clamp `NvtIdlePollMs` |
| `nvtbb.c:1126-1130` | лог `idlepoll:` с фактическим `gIdlePollMs` |
| `nvtbb.c:1143-1160` | `wdtstat` с `spi max`, таймаут по `gIdlePollMs` |
| `nvtbb.c:1215-1222` | чтение кадра: `set_page` → пауза → `NvtReadRaw`, без внешнего окна |
| `nvtbb.c:1337-1339` | убран `KeRevertToUserAffinityThreadEx` |
| `nvtbb.inf:38-43` | `AddReg`/`[nvtbb.Svc.Reg]` с `NvtIdlePollMs=60` |

### 3.8. KMDF-контекст и IRQL

- Драйвер остаётся KMDF 1.17-фильтром над `mshidkmdf` (`WdfFdoInitSetFilter`), без power
  policy; структура `EvtPrepareHardware`/`EvtReleaseHardware`/`EvtD0Entry`/`EvtD0Exit` не
  менялась; в `EvtReleaseHardware` добавлен только `NvtFreeFw()` после остановки потока
  (раздел 3.9).
- Все SPI-окна выполняются в **своём системном потоке** (`PsCreateSystemThread` →
  `PollThread`), а не в WDF-колбэке. Поток стартует на PASSIVE; `KeRaiseIrql`/`KeLowerIrql`
  сбалансированы на каждом пути (ранний `return` при `gMmioOff` стоит **до** `ATOMIC_BEGIN`).
- WDF-колбэки (`EvtD0Exit`, `EvtD0Entry`, `NvtDispCallback`) только меняют состояние/события
  и не вызывают SPI; поэтому в них нет ни `KeRaiseIrql`, ни `KeStallExecutionProcessor`.
- `KeStallExecutionProcessor(150)` вызывается из потока на PASSIVE, не из WDF-колбэка и не
  на DISPATCH: 150 мкс не добавляются к запрету вытеснения.
- `NvtLog`/`RegMark` — PASSIVE-only и вызываются вне окон; внутри окна их нет.
- `NVT_FIX_DISP`-колбэк по документации PASSIVE; если он когда-нибудь придёт выше APC_LEVEL,
  существующая ветка `KeGetCurrentIrql() > APC_LEVEL` меняет только состояние под `StateLock`
  и не трогает SPI/лог/ожидания.
- Внутри окна нет WDF-API (`Wdf*`), нет `WdfRequestComplete`, нет `WdfIoQueue*`; это важно,
  потому что KMDF-функции не рассчитаны на DISPATCH-уровень.

### 3.9. Правка утечки `gNvtFw` (по ревью Gemini)

Нумерация строк в 3.1–3.8 — от исходника **до** правки утечки; после вставки `NvtFreeFw`
строки ниже 764 сдвинуты. В этом разделе указаны актуальные строки нового `nvtbb.c`, а для
дефекта — строки сохранённого префиксного файла `nvtbb.c.leakfix.orig`.

**ФАКТ (дефект до правки).** `nvtbb.c.leakfix.orig:778` выделяет буфер прошивки
`ExAllocatePool2(POOL_FLAG_NON_PAGED, Size, 'bbtN')`; `Size` для обеих панелей — 196608 байт
(~192 КБ non-paged pool), это видно в `fwz.h:18958-18959`. В префиксном исходнике
`ExFreePool*` не встречается ни разу (0 совпадений), в том числе:
- ошибка распаковки — `nvtbb.c.leakfix.orig:804-807`;
- штатный выход `PollThread` — `nvtbb.c.leakfix.orig:1338-1341`;
- `EvtReleaseHardware` — `nvtbb.c.leakfix.orig:1524-1562`.

При каждом рестарте устройства/службы буфер терялся.

**Правка (минимальная, только освобождение).**
- Добавлена `NvtFreeFw()` — `nvtbb.c:768-777`: при ненулевом `gNvtFw` вызывает
  `ExFreePoolWithTag(gNvtFw, 'bbtN')` (`:772`), обнуляет `gNvtFw` (`:773`) и
  `gNvtFwSize` (`:776`). Тег совпадает с тегом `ExAllocatePool2` (`:791`).
- Ошибка распаковки: `NvtFreeFw()` перед `return FALSE` — `nvtbb.c:819`.
- Выход потока: `NvtFreeFw()` на метке `out:` до `BbRestore()`/`PsTerminateSystemThread` —
  `nvtbb.c:1352-1355`.
- `EvtReleaseHardware`: `NvtFreeFw()` внутри `if (Ctx->Thread != NULL)` после
  `KeWaitForSingleObject`/`ObDereferenceObject` — `nvtbb.c:1563-1572`.

**Повторный старт.** В `NvtUnpackFw` нет условия `if (gNvtFw) return` (в префиксном файле
его тоже не было): выделение безусловное (`nvtbb.c:791`). После `NvtFreeFw()` указатель
равен `NULL`, поэтому следующий `PrepareHardware` → `PollThread` снова выделяет буфер.
Повторный `NvtFreeFw()` безопасен из-за проверки `gNvtFw != NULL`.

**Нет использования после освобождения.** `gNvtFw` читается только в `NvtUnpackFw`
(`:791`, `:792`, `:804`, `:813`) и в `PollThread` при `ParseHeader`/`NvtDownloadOnce`
(`:1104`, `:1110`, `:1216`); все эти обращения — до `out:` (`:1352`). `EvtReleaseHardware`
освобождает буфер только после `KeWaitForSingleObject` за потоком (`:1565`), т.е. после
завершения всех обращений. `NvtFreeFw()` вызывается на PASSIVE (поток — вне атомарных
окон, `EvtReleaseHardware` — PASSIVE), не внутри `ATOMIC_BEGIN/END`.

**Сборка и проверка.** Пересобрано `build.ps1`: 0 ошибок, 27 warnings (столько же, сколько
до правки; новых нет), `out\nvtbb-atomic.unsigned.sys` — 336896 байт,
SHA1 `638A9D03C87426FAFDBD3DA391A0055142EE196C`; `nvtbb.c` — SHA1
`74842957EE4B3214CD3AFD97CE2FDEE29FC944ED`. В импортах бинарника есть
`ExFreePoolWithTag (246)` рядом с `ExAllocatePool2 (196)` (`build.log`, `llvm-readobj
--coff-imports`), т.е. освобождение не вырезано оптимизатором. В дизассемблере тег `bbtN`
загружается 4 раза: allocation по `0x140002208` и три free — `0x140001994`
(`EvtReleaseHardware`), `0x14000224c` и `0x1400022d0` (`PollThread`); после каждого free
идёт `str xzr, [gNvtFw]` (обнуление указателя). Diff только этой правки:
`nvtbb.c.leakfix.diff` (против `nvtbb.c.leakfix.orig`, SHA1 `6EBEA139...`).

Полный diff правки:

```diff
diff --git a/nvtbb.c.leakfix.orig b/nvtbb.c
index 7473989..ce5b180 100644
--- a/nvtbb.c.leakfix.orig
+++ b/nvtbb.c
@@ -762,6 +762,19 @@ SendReport(PDEVICE_CONTEXT Ctx, const TOUCH_REPORT *Rep)
 
 static UCHAR *gNvtFw;
 static ULONG  gNvtFwSize;
+
+/* Освободить распакованную прошивку. Всегда обнуляем указатель: NvtUnpackFw выделяет
+   буфер заново без проверки gNvtFw, а EvtReleaseHardware вызывает это как страховку. */
+static VOID
+NvtFreeFw(VOID)
+{
+    if (gNvtFw != NULL) {
+        ExFreePoolWithTag(gNvtFw, 'bbtN');
+        gNvtFw = NULL;
+    }
+
+    gNvtFwSize = 0;
+}
 #ifdef NVT_FIX_IDLEPOLL
 static ULONG  gIdlePollMs = NVT_IDLE_POLL_MS;   /* переопределяется NvtIdlePollMs из ключа службы */
 #endif
@@ -803,6 +816,7 @@ NvtUnpackFw(ULONG Index)
 
     if (Pos != Size || P != End) {
         NvtLog("fw unpack failed at %u\r\n", Pos);
+        NvtFreeFw();
         return FALSE;
     }
 
@@ -1336,6 +1350,7 @@ PollThread(PVOID Context)
     NvtLog("poll stop: reports %u, bad frames %u\r\n", Reports, BadFrames);
 
 out:
+    NvtFreeFw();
     BbRestore();
     PsTerminateSystemThread(STATUS_SUCCESS);
 }
@@ -1550,6 +1565,10 @@ EvtReleaseHardware(WDFDEVICE Device, WDFCMRESLIST Translated)
         KeWaitForSingleObject(Ctx->Thread, Executive, KernelMode, FALSE, NULL);
         ObDereferenceObject(Ctx->Thread);
         Ctx->Thread = NULL;
+
+        /* Поток уже завершён и сам освободил буфер в out:; вызов идемпотентен (NULL-проверка)
+           и страхует ранние выходы, если поток не дошёл до out:. */
+        NvtFreeFw();
     }
 
     if (Ctx->TlmmVa != NULL) {
```

**Не менялось.** Логика распаковки/заливки, гейт D0/дисплея и тайминги не тронуты;
известный риск ложного `disp: off -> park timeout` (экран гаснет в первые ~2 с,
`PollArmed` ещё 0) не исправлялся — по заданию он не критичен.

**ГИПОТЕЗА / ограничение.** На планшете не проверялось (ssh/adb/kd/установка запрещены);
вывод об отсутствии утечки — статический, по исходнику и импортам. Runtime-подтверждение
потребовало бы `Pool Track`/`!poolused` после нескольких рестартов устройства.

---

## 4. Ответы на вопросы задания

### 4.1. На каком IRQL поднимать и что именно должно попасть в окно

**Решение: `KeRaiseIrql(DISPATCH_LEVEL, &old)`; выше — не нужно и вредно.**

- `wdm.h:19628-19630` прямо ограничивает `KfRaiseIrql` уровнем `DISPATCH_LEVEL` и объявляет
  `_IRQL_raises_(DISPATCH_LEVEL)`. `KeRaiseIrql` — макрос над ним (`wdm.h:19624`).
- На DISPATCH планировщик не может вытеснить поток, APC не доставляются, DPC с уровнем
  <= DISPATCH откладываются. Этого достаточно, чтобы CS-low не растянулся планировщиком.
- Более высокий IRQL не улучшает атомарность потока (он уже не вытесняется), но маскирует
  прерывания устройств, увеличивает latency и может привести к пропуску событий/багам.
- В окно входит **вся CS-транзакция**: ассерт CS, первый байт команды/адреса, все данные,
  деассерт CS. `set_page` — отдельная CS-транзакция; пауза после неё — вне окна. Логическая
  пара `set_page + data` не обязана быть одним IRQL-окном: WDT интересует именно CS-low, а
  между транзакциями CS высокий.

**Доказательство отсутствия блокировки внутри.** В окне только MMIO TLMM, `Bb*` (MMIO +
ветвления), `KfRaiseIrql`/`KfLowerIrql`, и опционально `KeQueryPerformanceCounter`.
Нет `NvtLog`/`RegMark`/`SleepMs`/`KeWait*`/`ExSetTimerResolution`/`ExAllocatePool2`/`Zw*`/
`Wdf*`. `NvtLog` и `RegMark` в принципе не пишут выше PASSIVE, но мы их и не вызываем.
Код не pageable (нет PAGE-секции), аллокаций нет. Дизассемблер это подтверждает: в
`NvtWriteRaw` (VA `0x140004EB0`) вызовы идут только к `KfRaiseIrql`,
`KeQueryPerformanceCounter`, `BbByteOut`, `KeQueryPerformanceCounter`, `KfLowerIrql`; в
`NvtReadRaw` (VA `0x140004888`) — к `KfRaiseIrql`, `KeQueryPerformanceCounter`, `BbByteOut`/
`BbByte`, `KeQueryPerformanceCounter`, `KfLowerIrql`. Никаких `NvtLog`/`Zw*`/`KeWait*`.

**Остаточные риски.** SMI/NMI и прерывания выше DISPATCH, отладчик (kd), а также сам
аппаратный сбой/ошибка прошивки не маскируются IRQL. Если WDT срабатывает от SMI или от
внутренней логики чипа, атомарное окно не поможет — это проверяется по `spi max` и по
повторяемости.

### 4.2. Пауза 100–200 мкс после `set_page`

Сделано `KeStallExecutionProcessor(150)` в `NvtSetPageDelay()`, **после** `NvtSetPage` и
**вне** атомарного окна (CS уже высокий, IRQL вызывающего — PASSIVE). Это соответствует
`usleep_range(100, 200)` mainline NT36xxx и не добавляет 150 мкс к запрету вытеснения.
`SleepMs(1)` не используется: 1 мс — слишком грубо и зависит от планировщика; 150 мкс
точнее и дешевле. Пауза добавлена после всех `NvtSetPage`, включая заливку, `SetBldCrcBank`
и чтение кадра.

### 4.3. Idle-poll 60 мс вместо 8 мс и `NvtIdlePollMs`

Включён `NVT_FIX_IDLEPOLL`: после 500 мс без касаний — 60 мс, при касании — снова 8 мс.
Интервал читается из `HKLM\SYSTEM\CurrentControlSet\Services\nvtbb\NvtIdlePollMs`
(REG_DWORD, по умолчанию 60, clamp 8..1000); в INF добавлено значение по умолчанию.
Это снижает число транзакций в простое в 7,5 раза и снимает 1 мс таймер, но не заменяет
атомарность: во время касаний по-прежнему 8 мс, и именно там окно должно не растягиваться.
Плата — до 60 мс задержки первого касания и до 660 мс на детект 11 кадров `FD/FE` в простое.

### 4.4. Когда это поможет, а когда нет

**Поможет**, если сбросы вызваны вытеснением внутри CS-low: `spi max` в быстром SPI должен
быть ~0,65 мс, `>2ms` = 0, `wdt resets` не растёт.

**Не поможет**, если:
- включился медленный SPI (~190 кГц): 65 байт — это ~2,7 мс, и никакое IRQL-окно не сократит
  саму транзакцию; тогда нужен аппаратный SPI/INT или другой протокол чтения;
- WDT срабатывает от SMI/внутренней причины, не связанной с CS-low;
- причина в питании/регуляторе/прошивке.

В этих случаях `spi max`/`>2ms` и `NvtDiag` покажут, что именно осталось. Кардинальное
решение — аппаратный SPI (QUP) или INT GPIO39, но это отдельная задача.

---

## 5. Сборка

Команда (native Windows, без WSL):

```
powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish-pc\work\dev\nvtbb-atomic\build.ps1
```

`build.ps1` — адаптация `thermal-ctl3\build-tc3.ps1`: тот же `clang-cl` + `lld-link`,
тот же WDK/SDK; добавлены KMDF-заголовки/библиотеки, извлечение WDF-объектов и флаги nvtbb. WSL в этой
сессии недоступен (`wsl.exe` → `E_ACCESSDENIED`), поэтому сборка нативная; инструмент и
версии — те же, что в `build-tc3.ps1`.

| Параметр | Значение |
|---|---|
| clang | 21.1.5 (`C:\Program Files\LLVM\bin\clang.exe`) |
| lld-link | 21.1.5 |
| WDK | `...\winsdk\microsoft.windows.wdk.arm64.10.0.28000.2526\c` |
| SDK | `...\winsdk\microsoft.windows.sdk.cpp.10.0.28000.2957\c` |
| KMDF | 1.17 |
| Архитектура | ARM64, `/DRIVER /SUBSYSTEM:NATIVE,10.0 /ENTRY:NvtImageEntry` |
| Ошибки | **0** |
| Предупреждения | **27** (WDK-заголовки, `HID_DESCRIPTOR` и `NVT_RELEASE`-переменные; новых от изменённого кода нет) |
| Выход | `out\nvtbb-atomic.unsigned.sys` |
| Размер | 336896 байт |
| SHA1 | `638A9D03C87426FAFDBD3DA391A0055142EE196C` |
| Подпись | не выполнялась |

Предупреждения: `intrin_type` (arm64_neon.h), forward enum, non-portable include path,
visibility (`wdm.h`/`ntddk.h`), `PayloadData`, `HID_DESCRIPTOR` missing braces,
`Idle/Valid/Tick/BadRun` set-but-not-used из-за `NVT_RELEASE`. Ни одного warning из новых
строк (`NvtSetPageDelay`, `NvtSpiTimingRecord`, `gIdlePollMs`, `NVT_WDT_FRAMES`, `NvtFreeFw`)
нет.

`out\nvtbb-atomic.map` и `build.log` приложены. В `build.log` есть версии инструментов,
полный вывод clang/lld, размер и SHA1.

---

## 6. Статическая проверка

### 6.1. Импорты

`llvm-readobj --coff-imports out\nvtbb-atomic.unsigned.sys` (ключевые):

```
KfRaiseIrql (63)
KfLowerIrql (62)
KeQueryPerformanceCounter (60)
KeStallExecutionProcessor (61)
PoRegisterPowerSettingCallback (1829)
PoUnregisterPowerSettingCallback (1852)
ExSetTimerResolution (358)
WdfVersionBind (6)
```

`KfRaiseIrql`/`KfLowerIrql` — это то, во что разворачивается `KeRaiseIrql`/`KeLowerIrql`;
`KeQueryPerformanceCounter` и `KeStallExecutionProcessor` — HAL-функции. Никаких новых
экзотических импортов нет.

### 6.2. Дизассемблер (этот бинарник, база `0x140000000`)

| Функция | RVA/VA | Что видно |
|---|---|---|
| `NvtReadRaw` | `0x3888` / `0x140004888` | `KfRaiseIrql` → `KeQueryPerformanceCounter` → CS low → `BbByteOut`/`BbByte` → CS high → `KeQueryPerformanceCounter` → `KfLowerIrql` |
| `NvtWriteRaw` | `0x3EB0` / `0x140004EB0` | `KfRaiseIrql` → `KeQueryPerformanceCounter` → CS low → `BbByteOut` → CS high → `KeQueryPerformanceCounter` → `KfLowerIrql` |
| `NvtReadAt` | `0x3638` / `0x140004638` | `NvtWriteRaw` (set_page) → `KeStallExecutionProcessor(0x96=150)` → `NvtReadRaw` |
| `PollThread` | `0x10A0` / `0x1400020A0` | цикл опроса/парковки |

В `NvtReadAt` видно `mov w0, #0x96` и вызов `KeStallExecutionProcessor` **между**
`NvtWriteRaw` и `NvtReadRaw`: пауза действительно вне окна. В `NvtWriteRaw`/`NvtReadRaw`
CS-low и CS-high находятся между `KfRaiseIrql` и `KfLowerIrql`.

### 6.3. Чего внутри окна нет

Проверено по исходнику и дизассемблеру:

- нет `NvtLog`/`RegMark`/`RtlStringCb*`/`Zw*` — логирования и реестра;
- нет `SleepMs`/`KeDelayExecutionThread`/`KeWait*` — ожиданий;
- нет `ExSetTimerResolution`/`ExAllocatePool2`/`Wdf*` — таймера, аллокаций, WDF;
- нет pageable-секции: в map нет `.pagedata`, все `Bb*` в `.text`;
- `KeQueryPerformanceCounter` — единственный не-MMIO/не-IRQL вызов, и он только для
  диагностики; при `-DNVT_SPI_TIMING=0` его в окне нет.

---

## 7. Проверка на планшете (10 пунктов)

Ниже — для координатора; в этой сессии ничего не деплоилось и не подписывалось.

1. **Подписать/установить** `out\nvtbb-atomic.unsigned.sys` как `nvtbb.sys` (osslsigncode,
   тестовая цепочка — по обычной процедуре), загрузиться под kd. Это делает координатор.
2. **Стартовые строки** в `C:\Windows\nvtbb.log`:
   `atomic: CS window DISPATCH_LEVEL, page delay 150 us, up chunk 128, wdt frames 11, timing 1`
   и `idlepoll: after 500 ms idle poll every 60 ms (NvtIdlePollMs, active 8 ms)`.
   Если второй строки нет — `NVT_FIX_IDLEPOLL` не включён/лог не пишется.
3. **10 минут без касаний, экран включён**: раз в 60 с смотреть
   `wdtstat: ... | wdt resets N | spi max X us, >2ms M`.
   Ожидание: `N` не растёт, `X` ~650 мкс (быстрый SPI), `M = 0`. Первый интервал после
   загрузки включает заливку прошивки (куски по 128 байт) — его `spi max` может быть выше;
   смотреть со второго интервала.
4. **Касания/свайпы/мультитач**: отчёты идут, `spi max` остаётся ~0,65 мс, `wdt resets`
   не растёт. Если `spi max` ~2700 мкс — включился медленный SPI, см. п. 8.
5. **10 минут с периодическими касаниями**: `wdt resets` не растёт; если вырос — сравнить
   момент с `spi max`/`>2ms` и `NvtDiag`.
6. **Сон/пробуждение и экран off/on**: `d0: poll parked`/`d0: poll resumed`,
   `disp: off -> parked`/`disp: on -> resumed`; без `park timeout`; в парковке нет
   `frames:`/`reload`.
7. **Параметр `NvtIdlePollMs`**: выставить, например, 200 через
   `reg add HKLM\SYSTEM\CurrentControlSet\Services\nvtbb /v NvtIdlePollMs /t REG_DWORD /d 200 /f`,
   перезагрузить/перезапустить драйвер, увидеть `every 200 ms`; вернуть 60. Проверить
   clamp: 4 → 8, 5000 → 1000.
8. **Медленный SPI**: если в логе `download ... slow spi` или `fast spi: ... falling back`,
   `spi max` будет ~2,7 мс; это остаточный риск. Тогда атомарность не поможет, нужен
   аппаратный SPI/INT; для диагностики — `NvtDiag` (дамп `FW_HISTORY` пока не реализован).
9. **Стресс**: быстрое мигание экраном off/on/off/on, тапы, сон/пробуждение; не должно быть
   BSOD/зависаний. Гонки D0/disp закрыты `StateLock` (не менялись).
10. **Откат**: вернуть предыдущий `nvtbb.sys` (`1c779ea8` или d0fix) и перезагрузиться.
    Никаких необратимых изменений в этой сборке нет; параметр `NvtIdlePollMs` можно удалить.

---

## 8. Риски и ограничения

1. **Медленный SPI.** При ~190 кГц кадр 65 байт ~2,7 мс — это уже за оценкой WDT 1–2 мс;
   IRQL-окно не сокращает саму транзакцию. Если `spi max` ~2,7 мс, нужен аппаратный SPI/INT
   или уменьшение кадра (протокол чтения event buffer).
2. **Оценка WDT-предела 1–2 мс — гипотеза.** Точное значение неизвестно; `spi max`/`>2ms`
   и `fw wdt reset` на устройстве дадут факт.
3. **`NVT_UP_CHUNK=128`.** При быстром SPI это ~1,3 мс — близко к верхней оценке. Если
   `spi max` при заливке >2 мс или сбросы идут во время reload, уменьшить до 64/32 и
   пересобрать (одна строка).
4. **Idle-poll 60 мс** добавляет до 60 мс задержки первого касания и до 660 мс на детект
   11 кадров `FD/FE` в простое. Это осознанный компромисс; при необходимости уменьшить
   `NvtIdlePollMs` (например, 30).
5. **`KeQueryPerformanceCounter` в окне.** HAL-чтение счётчика, не ожидание; при желании
   убрать `-DNVT_SPI_TIMING=0`. Тогда пропадёт `spi max`/`>2ms` в `wdtstat`.
6. **IRQL не спасает от SMI/NMI/прерываний выше DISPATCH и от отладчика.** Под kd тайминги
   не показательны; проверять без kd, как и раньше.
7. **Сборка unsigned.** Подпись/установка/деплой — только координатор; в этой сессии не
   выполнялись.
8. **На планшете не проверялось.** Все выводы о поведении — факты из логов/кода и
   гипотезы; финальное подтверждение — по п. 7.
9. **`NvtIdlePollMs` в INF** действует при установке через INF; при офлайн-правке реестра
   выставлять вручную. Драйвер всё равно clamp-ит 8..1000.

---

## 9. Факты/гипотезы (сводка)

| Утверждение | Статус | Доказательство |
|---|---|---|
| `fw wdt reset` — реальный сброс fw, не ложный детектор | ФАКТ | `NvtDiag` показывает `trim 20 00 01 23 65 03`, `reset a3`, `fw 1a/e5`; `FD/FE` 6 байт; Linux тот же детектор |
| Сбросы коррелируют с опросом, а не с таймером 30–120 с | ФАКТ | 25 мин парковки без сбросов; после resume сброс через ~14 с (`nvtbb-tail.txt:157-194`) |
| Базовая сборка не включает `NVT_FIX_ATOMIC` | ФАКТ | `nvtbb-disp\build-nosign.sh:12` |
| Причина — растянутый CS-low > WDT-предела | ГИПОТЕЗА | медленный SPI 2,7 мс vs быстрый 0,65 мс; сбросы только при опросе; вытеснение на PASSIVE |
| WDT-предел ~1–2 мс | ГИПОТЕЗА | оценка по скорости/логам; точное значение не измерено |
| Пауза 100–200 мкс после `set_page` нужна | ГИПОТЕЗА | mainline `usleep_range(100,200)`; в Xiaomi-драйвере паузы нет, но CS между транзакциями высокий |
| DISPATCH_LEVEL достаточно для атомарности CS-low | ФАКТ (по семантике IRQL) | `wdm.h:19628-19630`; на DISPATCH поток не вытесняется, DPC откладываются |
| Внутри окна нет блокирующих вызовов | ФАКТ | исходник + дизассемблер: только MMIO/`KfRaiseIrql`/`KfLowerIrql`/QPC |
| Idle-poll 60 мс снижает число транзакций в 7,5 раза | ФАКТ (арифметика) | 125/с → 16,7/с |
| Атомарность уберёт сбросы в быстром SPI | ГИПОТЕЗА | проверяется `spi max`/`wdt resets` на устройстве |

---

## 10. Откат

- Вернуть предыдущий `C:\Windows\System32\drivers\nvtbb.sys` (подписанный `1c779ea8` или
  d0fix) и перезагрузиться.
- Удалить `HKLM\SYSTEM\CurrentControlSet\Services\nvtbb\NvtIdlePollMs`, если он мешает.
- Никаких изменений в `fwz.h`, `Panel`, ACPI, PEP и других драйверах нет.

## 11. Что не делалось

- Не запускались ssh/scp/adb/fastboot/kd, не писалось в `C:\kd\in.txt`.
- Не читались/не копировались `secrets\`; подпись `osslsigncode` не выполнялась.
- Не было веб-поиска, установки пакетов и записей вне песочницы.
- Не выполнялась проверка на планшете; бинарник unsigned.

---

## 12. Diff: nvtbb.c (против nvtbb-disp/nvtbb.c)

Полный unified diff также лежит в `nvtbb.c.diff`.

Важно: это diff **первой сборки**, до правки утечки; файл `nvtbb.c.diff` не
перегенерировался. Правка утечки описана в разделе 3.9 и вынесена в
`nvtbb.c.leakfix.diff`; полный набор изменений относительно базы = раздел 12 + 3.9.

```diff
diff --git a/nvtbb-disp/nvtbb.c b/nvtbb-atomic/nvtbb.c
index a6a603a..7473989 100644
--- a/nvtbb-disp/nvtbb.c
+++ b/nvtbb-atomic/nvtbb.c
@@ -50,11 +50,13 @@
 #define MAX_FINGERS              10
 
 /*
-  Экспериментальные варианты против WDT прошивки в простое (см. README в elish-touch-test):
-    -DNVT_FIX_ATOMIC   каждая SPI-транзакция выполняется на DISPATCH_LEVEL (не вытесняется планировщиком),
-                       заливка прошивки кусками NVT_UP_CHUNK, поток опроса привязан к одному ядру и с высоким
-                       приоритетом, перезаливка при >= NVT_WDT_FRAMES подряд кадров FD/FE
-    -DNVT_FIX_IDLEPOLL после NVT_IDLE_AFTER_MS без касаний опрос раз в NVT_IDLE_POLL_MS, при касании снова 8 мс
+  Варианты против WDT прошивки в простое (см. README в elish-touch-test):
+    -DNVT_FIX_ATOMIC   каждое CS-low окно SPI (от ассерта CS до деассерта) выполняется на DISPATCH_LEVEL,
+                       поэтому поток не может быть вытеснен планировщиком внутри транзакции. Заливка прошивки
+                       идёт кусками NVT_UP_CHUNK. Pinning/real-time priority не используются: они не нужны
+                       для атомарности окна и сами по себе опасны.
+    -DNVT_FIX_IDLEPOLL после NVT_IDLE_AFTER_MS без касаний опрос раз в NVT_IDLE_POLL_MS (по умолчанию 60 мс;
+                       значение можно переопределить реестровым параметром NvtIdlePollMs), при касании снова 8 мс
     -DNVT_FIX_D0       EvtDeviceD0Exit паркует поток опроса и снимает ExSetTimerResolution (таймер 1 мс мешает DRIPS),
                        EvtDeviceD0Entry возвращает; независим от ATOMIC/IDLEPOLL
     -DNVT_FIX_DISP     (требует NVT_FIX_D0) PoRegisterPowerSettingCallback на GUID_CONSOLE_DISPLAY_STATE: экран off (0)
@@ -76,15 +78,19 @@
 #define NVT_IDLE_POLL_MS  60
 #endif
 #ifndef NVT_WDT_FRAMES
-#ifdef NVT_FIX_ATOMIC
-#define NVT_WDT_FRAMES   2         /* 2 подряд кадра FD/FE: рваный кадр исключён атомарностью */
-#else
-#define NVT_WDT_FRAMES   11        /* как rel12: WdtRun > 10 */
+#define NVT_WDT_FRAMES   11        /* как rel12/Linux: WdtRun > 10; 2 кадра дают ложные перезаливки */
 #endif
+#ifndef NVT_PAGE_DELAY_US
+#define NVT_PAGE_DELAY_US 150      /* пауза после set_page, мкс; mainline NT36xxx: usleep_range(100,200) */
+#endif
+#ifndef NVT_SPI_TIMING
+#define NVT_SPI_TIMING 1           /* max/over-2ms длительность CS-low в wdtstat; 0 = выключить */
 #endif
 
 #ifdef NVT_FIX_ATOMIC
-/* Вложенный подъём IRQL допустим (new >= current). Внутри нельзя: Sleep/Wait, лог в файл, pageable-код. */
+/* Только маскирование вытеснения: спинлок не нужен, взаимного исключения здесь нет. Внутри окна нельзя:
+   Sleep/Wait, лог в файл/реестр, pageable-код, аллокации. Подъём IRQL выше DISPATCH не даёт ничего
+   для атомарности потока и маскирует лишние прерывания, поэтому ровно DISPATCH_LEVEL. */
 #define ATOMIC_BEGIN()  KIRQL AtomicIrql_; KeRaiseIrql(DISPATCH_LEVEL, &AtomicIrql_)
 #define ATOMIC_END()    KeLowerIrql(AtomicIrql_)
 #else
@@ -190,18 +196,32 @@ static volatile ULONG *gTlmm;   /* VA GPIO8 ctl; шаг 0x1000 байт на п
 static BOOLEAN         gMosi;   /* текущий уровень MOSI */
 static BOOLEAN         gSlow;   /* запасной медленный режим (обратное чтение после каждой записи) */
 static volatile LONG   gMmioOff; /* 1 = D0Exit: MMIO/SPI запрещён — примитивы не трогают железо */
+#if NVT_SPI_TIMING
+static volatile LONG   gSpiMaxUs;    /* max длительность CS-low за интервал wdtstat */
+static volatile LONG   gSpiOver2ms;  /* сколько транзакций были > 2 мс (оценка WDT-предела) */
+static ULONGLONG       gSpiFreq;     /* частота KeQueryPerformanceCounter, заполняется до первого SPI */
+#endif
 
 #define PIN_CTL(n) ((PULONG)(gTlmm + ((n) - 8) * 0x400))
 #define PIN_IO(n)  ((PULONG)(gTlmm + ((n) - 8) * 0x400 + 1))
 
+/* Запись уровня без проверки gMmioOff: только внутри уже открытого атомарного окна, где gMmioOff
+   не может измениться (все его писатели — PASSIVE-потоки/колбэки). Обратное чтение оставлено как
+   в базе: оно даёт задержку на TLMM и не позволяет компилятору выбросить запись. */
 static __forceinline VOID
-PinOut(ULONG Pin, BOOLEAN High)
+PinOutRaw(ULONG Pin, BOOLEAN High)
 {
-    if (gMmioOff) return;
     WRITE_REGISTER_ULONG(PIN_IO(Pin), High ? 2 : 0);
     (VOID)READ_REGISTER_ULONG(PIN_IO(Pin));
 }
 
+static __forceinline VOID
+PinOut(ULONG Pin, BOOLEAN High)
+{
+    if (gMmioOff) return;
+    PinOutRaw(Pin, High);
+}
+
 static VOID
 BbSetup(VOID)
 {
@@ -234,12 +254,15 @@ BbRestore(VOID)
   Быстрый обмен: записи в TLMM (Device-nGnRE) идут по порядку без ожидания, обратное
   чтение не нужно. Mode 0: MISO выставлен с предыдущего спада, читаем его до фронта.
   Медленный SPI (~190 кГц) ронял прошивку по WDT в режиме простоя (кадры FD/FE).
+
+  Все Bb* ниже вызываются только из NvtWriteRaw/NvtReadRaw внутри ATOMIC_BEGIN/END.
+  Поэтому проверка gMmioOff одна на транзакцию, а не на каждый бит: иначе при D0Exit
+  посреди байта можно было бы не выставить CS high и оставить шину в CS-low.
 */
 
 static __forceinline VOID
 BbMosi(BOOLEAN High)
 {
-    if (gMmioOff) return;
     if (High != gMosi) {
         WRITE_REGISTER_ULONG(PIN_IO(PIN_MOSI), High ? 2 : 0);
         gMosi = High;
@@ -253,11 +276,10 @@ BbByteSlow(UCHAR Out)
     UCHAR In = 0;
 
     for (b = 0; b < 8; b++) {
-        if (gMmioOff) return 0;
-        PinOut(PIN_MOSI, (Out & (0x80 >> b)) != 0);
-        PinOut(PIN_CLK, TRUE);
+        PinOutRaw(PIN_MOSI, (Out & (0x80 >> b)) != 0);
+        PinOutRaw(PIN_CLK, TRUE);
         In = (UCHAR)((In << 1) | (READ_REGISTER_ULONG(PIN_IO(PIN_MISO)) & 1));
-        PinOut(PIN_CLK, FALSE);
+        PinOutRaw(PIN_CLK, FALSE);
     }
 
     gMosi = (Out & 1) != 0;
@@ -275,7 +297,6 @@ BbByte(UCHAR Out)
     }
 
     for (b = 0; b < 8; b++) {
-        if (gMmioOff) return 0;
         BbMosi((Out & (0x80 >> b)) != 0);
         In = (UCHAR)((In << 1) | (READ_REGISTER_ULONG(PIN_IO(PIN_MISO)) & 1));
         WRITE_REGISTER_ULONG(PIN_IO(PIN_CLK), 2);
@@ -296,27 +317,61 @@ BbByteOut(UCHAR Out)
     }
 
     for (b = 0; b < 8; b++) {
-        if (gMmioOff) return;
         BbMosi((Out & (0x80 >> b)) != 0);
         WRITE_REGISTER_ULONG(PIN_IO(PIN_CLK), 2);
         WRITE_REGISTER_ULONG(PIN_IO(PIN_CLK), 0);
     }
 }
 
+#if NVT_SPI_TIMING
+/* Вызывается внутри DISPATCH-окна, но после CS high: KeQueryPerformanceCounter не pageable,
+   не ждёт и разрешён на любом IRQL. Логирования/аллокаций здесь нет. */
+static __forceinline VOID
+NvtSpiTimingRecord(LONGLONG Start)
+{
+    LONGLONG Ticks;
+    ULONG    Us;
+
+    if (gSpiFreq == 0) {
+        return;
+    }
+
+    Ticks = KeQueryPerformanceCounter(NULL).QuadPart - Start;
+    Us = (ULONG)(Ticks * 1000000 / (LONGLONG)gSpiFreq);
+    if ((LONG)Us > gSpiMaxUs) {
+        gSpiMaxUs = (LONG)Us;
+    }
+
+    if (Us > 2000) {
+        gSpiOver2ms++;
+    }
+}
+#endif
+
 static VOID
 NvtWriteRaw(UCHAR First, const UCHAR *Data, ULONG Len)
 {
     ULONG i;
+#if NVT_SPI_TIMING
+    LARGE_INTEGER T0;
+#endif
+
     if (gMmioOff) return;
     ATOMIC_BEGIN();
+#if NVT_SPI_TIMING
+    T0 = KeQueryPerformanceCounter(NULL);
+#endif
 
-    PinOut(PIN_CS, FALSE);
+    PinOutRaw(PIN_CS, FALSE);
     BbByteOut(First | 0x80);
     for (i = 0; i < Len; i++) {
         BbByteOut(Data[i]);
     }
 
-    PinOut(PIN_CS, TRUE);
+    PinOutRaw(PIN_CS, TRUE);
+#if NVT_SPI_TIMING
+    NvtSpiTimingRecord(T0.QuadPart);
+#endif
     ATOMIC_END();
 }
 
@@ -324,17 +379,27 @@ static VOID
 NvtReadRaw(UCHAR Addr, UCHAR *Out, ULONG Len)
 {
     ULONG i;
+#if NVT_SPI_TIMING
+    LARGE_INTEGER T0;
+#endif
+
     if (gMmioOff) return;
     ATOMIC_BEGIN();
+#if NVT_SPI_TIMING
+    T0 = KeQueryPerformanceCounter(NULL);
+#endif
 
-    PinOut(PIN_CS, FALSE);
+    PinOutRaw(PIN_CS, FALSE);
     BbByteOut(Addr & 0x7F);
     BbByteOut(0);
     for (i = 0; i < Len; i++) {
         Out[i] = BbByte(0);
     }
 
-    PinOut(PIN_CS, TRUE);
+    PinOutRaw(PIN_CS, TRUE);
+#if NVT_SPI_TIMING
+    NvtSpiTimingRecord(T0.QuadPart);
+#endif
     ATOMIC_END();
 }
 
@@ -346,22 +411,31 @@ NvtSetPage(ULONG Addr)
     NvtWriteRaw(0xFF, B, 2);
 }
 
+/* Пауза после set_page — вне атомарного окна, CS уже высокий. 100-200 мкс, как
+   usleep_range(100, 200) в mainline nt36xxx. На PASSIVE это дешевле и точнее SleepMs(1),
+   а на DISPATCH не добавляет 150 мкс к запрету вытеснения. */
+static __forceinline VOID
+NvtSetPageDelay(VOID)
+{
+#if NVT_PAGE_DELAY_US > 0
+    KeStallExecutionProcessor(NVT_PAGE_DELAY_US);
+#endif
+}
+
 static VOID
 NvtWriteAddr(ULONG Addr, UCHAR Val)
 {
-    ATOMIC_BEGIN();
     NvtSetPage(Addr);
+    NvtSetPageDelay();
     NvtWriteRaw((UCHAR)(Addr & 0x7F), &Val, 1);
-    ATOMIC_END();
 }
 
 static VOID
 NvtReadAt(ULONG Addr, UCHAR *Out, ULONG Len)
 {
-    ATOMIC_BEGIN();
     NvtSetPage(Addr);
+    NvtSetPageDelay();
     NvtReadRaw((UCHAR)(Addr & 0x7F), Out, Len);
-    ATOMIC_END();
 }
 
 static VOID
@@ -479,6 +553,7 @@ SetBldCrcBank(ULONG DesAddr, ULONG SramAddr, ULONG LenAddr, ULONG Size, ULONG GA
     UCHAR B[4];
 
     NvtSetPage(DesAddr);
+    NvtSetPageDelay();
     B[0] = (UCHAR)SramAddr; B[1] = (UCHAR)(SramAddr >> 8); B[2] = (UCHAR)(SramAddr >> 16);
     NvtWriteRaw((UCHAR)(DesAddr & 0x7F), B, 3);
     B[0] = (UCHAR)Size; B[1] = (UCHAR)(Size >> 8); B[2] = (UCHAR)((Size >> 16) & 1);
@@ -508,17 +583,15 @@ NvtDownloadOnce(const UCHAR *Fw)
         Bin  = gMap[List].BinAddr;
         Left = gMap[List].Size + 1;
         while (Left) {
+            if (gMmioOff) return FALSE;   /* D0Exit: не тратим 150 мкс на каждый оставшийся кусок */
 #ifdef NVT_FIX_ATOMIC
             Len = min(Left, NVT_UP_CHUNK);
 #else
             Len = min(Left, NVT_TRANSFER_LEN);
 #endif
-            {
-                ATOMIC_BEGIN();
-                NvtSetPage(Sram);
-                NvtWriteRaw((UCHAR)(Sram & 0x7F), Fw + Bin, Len);
-                ATOMIC_END();
-            }
+            NvtSetPage(Sram);
+            NvtSetPageDelay();
+            NvtWriteRaw((UCHAR)(Sram & 0x7F), Fw + Bin, Len);
             Sram += Len;
             Bin  += Len;
             Left -= Len;
@@ -540,6 +613,7 @@ NvtDownloadOnce(const UCHAR *Fw)
     B[0] |= 0x80;
     NvtWriteRaw((UCHAR)(BLD_CRC_EN_ADDR & 0x7F), B, 1);
     NvtSetPage(EVENT_BUF_ADDR);
+    NvtSetPageDelay();
     B[0] = 0;
     NvtWriteRaw(EVENT_MAP_RESET_COMPLETE, B, 1);
     B[0] = 0xAE;
@@ -548,6 +622,7 @@ NvtDownloadOnce(const UCHAR *Fw)
     SleepMs(5);
 
     NvtSetPage(EVENT_BUF_ADDR | EVENT_MAP_RESET_COMPLETE);
+    NvtSetPageDelay();
     for (i = 0; i <= 50; i++) {
         if (gMmioOff) return FALSE;
         NvtReadRaw(EVENT_MAP_RESET_COMPLETE, B, 5);
@@ -687,6 +762,9 @@ SendReport(PDEVICE_CONTEXT Ctx, const TOUCH_REPORT *Rep)
 
 static UCHAR *gNvtFw;
 static ULONG  gNvtFwSize;
+#ifdef NVT_FIX_IDLEPOLL
+static ULONG  gIdlePollMs = NVT_IDLE_POLL_MS;   /* переопределяется NvtIdlePollMs из ключа службы */
+#endif
 
 /* Прошивка по типу панели (значение Panel в ключе службы): 1 — производитель 0x42 (k81a_fw01),
    2 — 0x08/0x35 (k81a_fw02); как novatek,cfg_N в device tree elish */
@@ -954,10 +1032,6 @@ PollThread(PVOID Context)
     ULONG           BadRun = 0, WdtRun = 0, Dumps = 0, Reloads = 0, Panel, Changes = 0;
     UCHAR           Kind, LastKind = 0xFF;
     UCHAR           Id, St;
-#ifdef NVT_FIX_ATOMIC
-    KAFFINITY       OldAff, NewAff;
-    ULONG           Cpu;
-#endif
 #ifdef NVT_WDT_STATS
     LONGLONG        NowMs, StartMs, NextStatMs;
     ULONG           Polls = 0, SlowPolls = 0, TouchFrames = 0;
@@ -967,15 +1041,16 @@ PollThread(PVOID Context)
 #endif
 
 #ifdef NVT_FIX_ATOMIC
-    /* одно ядро (старшее из активных: CPU0 перегружен прерываниями) и высокий приоритет */
-    NewAff = KeQueryActiveProcessors();
-    for (Cpu = 63; Cpu > 0 && !(NewAff & ((KAFFINITY)1 << Cpu)); Cpu--) {
+#if NVT_SPI_TIMING
+    {
+        LARGE_INTEGER QpcFreq;
+        (VOID)KeQueryPerformanceCounter(&QpcFreq);
+        gSpiFreq = (ULONGLONG)QpcFreq.QuadPart;
     }
-
-    OldAff = KeSetSystemAffinityThreadEx((KAFFINITY)1 << Cpu);
-    KeSetPriorityThread(KeGetCurrentThread(), LOW_REALTIME_PRIORITY);
-    NvtLog("atomic: poll thread pinned to cpu %u, priority %d, up chunk %u, wdt frames %u\r\n", Cpu, LOW_REALTIME_PRIORITY,
-           NVT_UP_CHUNK, NVT_WDT_FRAMES);
+#endif
+    /* Pinning/real-time priority не используем: атомарность даёт только IRQL-окно. */
+    NvtLog("atomic: CS window DISPATCH_LEVEL, page delay %u us, up chunk %u, wdt frames %u, timing %u\r\n",
+           NVT_PAGE_DELAY_US, NVT_UP_CHUNK, NVT_WDT_FRAMES, (ULONG)NVT_SPI_TIMING);
 #endif
 
     RegMark(L"Stage", 5);
@@ -998,6 +1073,19 @@ PollThread(PVOID Context)
         Panel = 1;
     }
 
+#ifdef NVT_FIX_IDLEPOLL
+    /* 8 мс — рабочий темп; в простое 60 мс (NVT_IDLE_POLL_MS). Меньше 8 мс нет смысла,
+       больше 1 с — заметная задержка первого касания. */
+    gIdlePollMs = RegReadDword(L"NvtIdlePollMs", NVT_IDLE_POLL_MS);
+    if (gIdlePollMs < 8) {
+        gIdlePollMs = 8;
+    }
+
+    if (gIdlePollMs > 1000) {
+        gIdlePollMs = 1000;
+    }
+#endif
+
     NvtLog("panel %u: %s\r\n", Panel, gNvtFws[Panel - 1].Name);
     if (!NvtUnpackFw(Panel - 1) || !ParseHeader(gNvtFw, gNvtFwSize)) {
         goto out;
@@ -1038,7 +1126,8 @@ PollThread(PVOID Context)
     NextStatMs = StartMs + 60000;
 #ifdef NVT_FIX_IDLEPOLL
     LastActiveMs = StartMs;
-    NvtLog("idlepoll: after %u ms idle poll every %u ms\r\n", NVT_IDLE_AFTER_MS, NVT_IDLE_POLL_MS);
+    NvtLog("idlepoll: after %u ms idle poll every %u ms (NvtIdlePollMs, active 8 ms)\r\n",
+           NVT_IDLE_AFTER_MS, gIdlePollMs);
 #endif
 #endif
 #ifdef NVT_FIX_DISP
@@ -1054,14 +1143,21 @@ PollThread(PVOID Context)
         NowMs = KeQueryPerformanceCounter(NULL).QuadPart * 1000 / Freq.QuadPart;
         if (NowMs >= NextStatMs) {
             NextStatMs = NowMs + 60000;
+#if NVT_SPI_TIMING
+            NvtLog("wdtstat: up %u s polls %u (idle-rate %u) frames %u touch %u bad %u | wdt resets %u | spi max %u us, >2ms %u\r\n",
+                   (ULONG)((NowMs - StartMs) / 1000), Polls, SlowPolls, Frames, TouchFrames, BadFrames, Reloads,
+                   (ULONG)gSpiMaxUs, (ULONG)gSpiOver2ms);
+            gSpiMaxUs = 0;   /* max — за интервал, счётчик >2ms — накопительный */
+#else
             NvtLog("wdtstat: up %u s polls %u (idle-rate %u) frames %u touch %u bad %u | wdt resets %u\r\n",
                    (ULONG)((NowMs - StartMs) / 1000), Polls, SlowPolls, Frames, TouchFrames, BadFrames, Reloads);
+#endif
         }
 #endif
 #ifdef NVT_FIX_IDLEPOLL
         /* темп следующего ожидания; решение на входе витка, чтобы работало и на «мусорных» кадрах (continue) */
         if (WdtRun == 0 && NowMs - LastActiveMs >= NVT_IDLE_AFTER_MS) {
-            Timeout.QuadPart = -(LONGLONG)NVT_IDLE_POLL_MS * 10000;
+            Timeout.QuadPart = -(LONGLONG)gIdlePollMs * 10000;
             NvtTimerResOff(Ctx);   /* 60 мс квантуется и так: 1 мс в простое держит DRIPS=0 */
             SlowPolls++;
         } else {
@@ -1119,12 +1215,11 @@ PollThread(PVOID Context)
             continue;
         }
 
-        {
-            ATOMIC_BEGIN();     /* SetPage + чтение кадра — одно неделимое окно (~0.6 мс) */
-            NvtSetPage(EVENT_BUF_ADDR);
-            NvtReadRaw(0x00, P, POINT_DATA_LEN);
-            ATOMIC_END();
-        }
+        /* set_page и чтение кадра — два разных CS-окна; между ними CS высокий и пауза 150 мкс.
+           Каждое окно атомарно на DISPATCH_LEVEL, поэтому вытеснение не растягивает CS-low. */
+        NvtSetPage(EVENT_BUF_ADDR);
+        NvtSetPageDelay();
+        NvtReadRaw(0x00, P, POINT_DATA_LEN);
         if (gMmioOff) continue;   /* D0Exit: не разбираем кадр, идём парковаться в NvtWaitTick */
 
         Frames++;
@@ -1242,9 +1337,6 @@ PollThread(PVOID Context)
 
 out:
     BbRestore();
-#ifdef NVT_FIX_ATOMIC
-    KeRevertToUserAffinityThreadEx(OldAff);
-#endif
     PsTerminateSystemThread(STATUS_SUCCESS);
 }
 

```

## 13. Diff: nvtbb.inf (против nvtbb-disp/nvtbb.inf)

```diff
diff --git a/nvtbb-disp/nvtbb.inf b/nvtbb-atomic/nvtbb.inf
index 8c4b977..6b6b10c 100644
--- a/nvtbb-disp/nvtbb.inf
+++ b/nvtbb-atomic/nvtbb.inf
@@ -35,6 +35,12 @@ ServiceType   = 1
 StartType     = 3
 ErrorControl  = 1
 ServiceBinary = %12%\nvtbb.sys
+AddReg        = nvtbb.Svc.Reg
+
+; Простой: после 500 мс без касаний опрос раз в NvtIdlePollMs (по умолчанию 60 мс).
+; Драйвер сам ограничивает значение диапазоном 8..1000 мс.
+[nvtbb.Svc.Reg]
+HKR,,NvtIdlePollMs,0x00010001,60
 
 [Strings]
 Prov = "elish"

```

## 14. Артефакты

| Файл | Назначение |
|---|---|
| `nvtbb.c`, `fwz.h`, `stubs.c`, `nvtbb.inf` | исходники песочницы |
| `build.ps1` | native Windows сборка clang-cl + lld-link |
| `build.log` | полный лог сборки (0 ошибок, 27 warnings) |
| `sha1`, `sha1.txt` | SHA1 sys/исходника/build.ps1 |
| `nvtbb.c.diff`, `nvtbb.inf.diff` | unified diff первой сборки против базы (без правки утечки) |
| `nvtbb.c.leakfix.diff` | unified diff только правки утечки против `nvtbb.c.leakfix.orig` |
| `nvtbb.c.leakfix.orig` | исходник до правки утечки, SHA1 `6EBEA139...` |
| `out\nvtbb-atomic.unsigned.sys` | целевой unsigned-драйвер, 336896 байт, SHA1 638A9D03... |
| `out\nvtbb-atomic.map` | map-файл (RVA/импорты) |
| `out\build.log`, `out\sha1` | копии для удобства |
