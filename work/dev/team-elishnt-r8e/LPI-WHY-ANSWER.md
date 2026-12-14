## 0. Короткий вывод

1. **ФАКТ:** LPI-путь qcpep работает до нотификации `0x24`: `ctx+0x630=3` (`docs/CHECKPOINT.md:285`), состояния приняты. Но `0x25` (`qcpep+0x80750`) не вызывается ни разу — значит, ядро не дошло до `PpmEnterCoordinatedIdle` (`ntoskrnl-26100.4343-ppm.c:1172`), а не «qcpep не подписан/не получает LPI».
2. **ФАКТ:** новые данные закрывают старые версии: `PpmDripsStateIndex=2`, `Mask=0`, `Engaged=1`, `Pdc=1`, `RefCount[2]=0` в окнах сна (`elishnt-3.log:32-33,46-49`). Deep sleep взведён, PDC активен, состояние 2 не удерживается refcount’ом. Барьер — не mask/PDC/refcount и не deep sleep.
3. **ФАКТ:** в текущем DSDT глубокая цепочка только одна: `C4 → D4 → DRIPS`; у `C3` parent — `D2`, а `D2.Flags=0` (`d2-zf0-ur20-lpi-S3.dsl:90744-90765,90872-90933`). При 83% C3 ядро сидит в состоянии, из которого Platform-состояние не выбирается.
4. **ГИПОТЕЗА (сильная):** ядро не выбирает C4 (а значит, и D4/DRIPS), потому что `ExpectedIdleDuration` не дотягивает до BreakEven C4 (3934 мкс), либо `PopFxSystemLatencyHint` ниже 909 мкс; 83% C3 — ровно картина «C3 проходит, C4 нет». Это один механизм, объясняющий нулевой `0x25` при `Mask=0`.
5. **ФАКТ:** текущий `drips.csv` не содержит ни одного события `PlatformIdleTransition`/`PlatformIdleResidency` Kernel-Pep (есть только ID 1,2,3,5) и не содержит имён `PlatformIdle*`/`Coordinated` вообще. Этот трасс доказывает «входа не было», но не называет причину отказа.
6. **Следующий шаг:** не менять DSDT, а снять 6 полей через уже существующий read-only `elishnt` (без kd). Это единственное дешёвое измерение, которое различит «короткий прогноз», «latency QoS», «PlatformIdle=0» и «меню/вето».

---

## 1. Что именно требует ядро, чтобы выбрать и войти в coordinated state

### 1.1. Верхние ворота (`PoIdle`)

**ФАКТ** (`ntoskrnl-26100.4343-ppm.c`):
- `:31` — если `PpmCurrentProfile[...+0xcd] != 0` (`IdleDisabled`), `PoIdle` не доходит до выбора;
- `:46-48` — если `PpmIdleVetoBias != 0` **и** `StrictVetoBias != 0` (`PState+0x10`), управление уходит в `HalProcessorIdle()` (обычный WFI), `PpmIdleSelectStates` не вызывается;
- `:49` — `PpmIdleSelectStates(...)`;
- `:63` — `PpmIdleExecuteTransition(...)`.

### 1.2. Цикл coordinated-состояний

**ФАКТ** (`ppm.c:472-952`):
- `:578` — `local_228 = PpmPlatformStates`; цикл платформенных состояний вообще не исполняется, если `PpmPlatformStates == NULL` (`:658`);
- `:719` — число записей берётся не из `PpmPlatformStates`, а из per-CPU `CoordinatedMenu.Count` (`PState+0x3f8`);
- `:720-722` — состояние пропускается (`0xFFFFFFFE`), если `PpmIdleVetoBias != 0` **или** `entry+1 == 0` (запись меню невалидна);
- `:725-741` — для DRIPS: `PpmDripsStateIndex != -1`, `stateIndex >= PpmDripsStateIndex`, `PpmCheckPreConditionsForDeepSleep() != 0`; иначе прогноз считается «неглубоким»;
- `:744-750` — `PpmEstimateIdleDuration(..., deep, ...)` пишет `Constraints.ExpectedIdleDuration` в `PState+0x2b0`;
- `:756-758` — `PpmIdleCheckCoordinatedStateEligibility(prcb, ..., ExpectedIdleDuration, stateIndex, stateIndex, &vetoReason, selection, 0)`;
- `:766` — `PpmIdleUpdateSelectionStatistics(status, accounting)` — статус каждого отказа/успеха пишется в статистику;
- `:768-801` — состояние считается выбранным только если вернувшийся в `x12` код равен `0`; иначе `:811-812` `PpmIdleRollbackCoordinatedSelection` и следующее состояние.

**ФАКТ:** тело `PpmIdleCheckCoordinatedStateEligibility` в локальном декомпайле отсутствует (есть только вызов `:756`), но его состав подтверждается полями `_PPM_PLATFORM_STATE` и публичными символами PDB:
- `Latency +0x08`, `BreakEvenDuration +0x0C`, `VetoAccounting +0x10`, `Platform +0x39`, `Enabled +0x3A`, `Processors +0x40`, `Synchronization +0x160`, `RefCount +0x180` (`pdb-types.txt:38182-38191`, `:22173-22184`);
- `PpmCheckIdleVeto` (`pdb-publics.txt:4674`), `PpmIdleCheckCoordinatedDependency` (`:5366`), `PpmIdleWaitForDependentTransitions` (`:91406`), `PpmIdleUpdateSelectionStatistics` (`:36100`).

**ГИПОТЕЗА (по порядку проверок, внешний декомпайл 24H2):** eligibility идёт в порядке: тип состояния (`Platform`/`Processors`) → `Synchronization` CAS → `PpmCheckIdleVeto(VetoAccounting)` → `Latency ≤ остаточная латентность` → `BreakEvenDuration ≤ ExpectedIdleDuration` → `PpmIdleCheckCoordinatedDependency` → `PpmIdleWaitForDependentTransitions` → валидность processor state. Порядок — гипотеза; состав полей и символов — факт.

### 1.3. Вход (`PpmIdleExecuteTransition`)

**ФАКТ** (`ppm.c:1161-1174`):
- `:1161-1165` — вызывается `IdlePreExecute` (`_PROCESSOR_POWER_STATE+600`, PDB `pdb-types.txt:30394`), результат — `iVar12`;
- `:1170-1174` — `PpmEnterCoordinatedIdle(...)` вызывается **только если `iVar12 >= 0`**.

То есть даже выбранное состояние может не дойти до `0x25`, если `IdlePreExecute` вернул отрицательный статус. Это второй, менее вероятный, но реальный барьер; его можно отличить только по статистике выбора (`:766`).

**ФАКТ:** `PpmEnterCoordinatedIdle` вызывает PEP-callback, который fxppm зарегистрировал как `PepNotifyLpiPreExecute` (`fxppm-26100.4202.c:23799`); тот делает `PoFxProcessorNotification(..., 0x25, ...)` (`:5847`) → qcpep dispatcher → `qcpep+0x80750`. В qcpep `FUN_140080750` перебирает переданные индексы, находит processor record в `ctx+0x618`/`ctx+0x628` и вызывает `FUN_140026a88` (mode 1); при ошибке ставит `Status=0xC0000001` (`qcpep8250.c:45009-45029`).

### 1.4. Что у нас выполняется, а что нет

| Условие | Статус у нас | Основание |
|---|---|---|
| `IdleDisabled == 0` | **Выполняется** (иначе не было бы C3 83%) | гипотеза по симптому; прямой пробы нет |
| `PpmPlatformStates != NULL`, `StateCount=3` | **Выполняется** | `elishnt-3.log:4,32` |
| `PpmDripsStateIndex=2` | **Выполняется** | `elishnt-3.log:32` |
| `Mask=0`, `Engaged=1`, `Pdc=1` | **Выполняется в окнах сна** | `elishnt-3.log:33,47,49,51` |
| `RefCount[2]=0` | **Выполняется** | `elishnt-3.log:33` (`ref2=0x00000000`) |
| LPI 0x22–0x24 доставлены, `ctx+0x630=3` | **Выполняется** | `CHECKPOINT.md:285` |
| `PpmIdleVetoBias == 0` | **Не подтверждено в текущем прогоне**; старый kd-снимок 17:20 давал 0 | `20261106-175334-drips-index.prompt.txt:5` — старый замер, не истина |
| `CoordinatedMenu` непуст и записи валидны | **Неизвестно** | нужен `PState+0x3f8/+0x400` |
| `ExpectedIdleDuration` ≥ BreakEven C4/D4/DRIPS | **Неизвестно; вероятно НЕТ** | нужен `PState+0x2b0` |
| `PopFxSystemLatencyHint` ≥ 909/3300/6000 мкс | **Неизвестно; вероятно НЕТ** | нужен `nt!PopFxSystemLatencyHint` |
| `Constraints.PlatformIdle != 0` | **Неизвестно; вероятно ДА** (BT off, mask=0) | нужен `PState+0x2cc` |
| `Synchronization`/dependencies свободны | **Неизвестно** | `RefCount=0` — не то же самое, что `Synchronization` |
| Все 8 CPU одновременно в C4 | **Почти наверняка НЕТ** при 83% C3 | `CHECKPOINT.md` + DSDT |

### 1.5. Ранжирование причин

1. **C4 не выбирается из-за короткого прогноза простоя.** C3 имеет BreakEven 1890 мкс, C4 — 3934 мкс (`dsl:90874,90906`). Если `ExpectedIdleDuration` обычно между 1,9 и 3,9 мс, Windows выбирает C3, а не C4. C3 ведёт в `D2`, который выключен (`dsl:90746`), поэтому coordinated-состояние не выбирается. Это объясняет и 83% C3, и нулевой `0x25`, и нулевые AOSS-счётчики одним механизмом. **Вероятность высокая.**
2. **Latency/QoS: `PopFxSystemLatencyHint` ниже порога.** C4 latency 909 мкс (9090 в 100-нс), D4 — 3300 мкс, DRIPS — 6000 мкс (`dsl:90709,90745,90770`). Если hint < 9090, C4 отбрасывается; если < 33000/60000 — D4/DRIPS. BT off не снимает constraint с Wi-Fi/NVMe/USB. **Вероятность средне-высокая.**
3. **`Constraints.PlatformIdle == 0`.** Блокирует `Platform=1` (DRIPS). Сам по себе не объясняет отсутствие D4, но в сочетании с п.1 — объясняет. **Средняя.**
4. **Пустое/невалидное `CoordinatedMenu` или `PpmIdleVetoBias != 0`.** Тогда eligibility вообще не вызывается. Старый kd давал veto=0, но текущий прогон это не перепроверял. **Низко-средняя.**
5. **`Synchronization`/dependency busy.** `RefCount[2]=0` — хороший знак, но `Synchronization` (+0x160) и `PpmIdleWaitForDependentTransitions` отдельны. **Низкая.**
6. **`IdlePreExecute < 0`.** Объясняет отсутствие `0x25` при уже выбранном состоянии; проверяется только статистикой выбора. **Низкая.**
7. **Deep sleep/PDC/mask/refcount.** Исключены новыми данными. **Очень низкая.**
8. **qcpep/PEP.** Исключён: `0x24` доставлен, `ctx+0x630=3`, `0x25` не доходит до qcpep. **Очень низкая.**

---

## 2. Что даёт и чего не даёт текущий ETW-трасс

### 2.1. Провайдеры и события — факты

**ФАКТ** (`drips-sum.txt:12-41`): в трассе ровно два провайдера:
- `Microsoft-Windows-Kernel-Pep` — 228 событий;
- `Microsoft-Windows-Kernel-Processor-Power` — остальные ~416 800.

**ФАКТ** (`drips.csv:4-231`): все 228 Kernel-Pep — это ID **1, 2, 3, 5** (RailRundown, DeviceRundown, ComponentRundown, ComponentFrequencyChange), все — в первые секунды после старта трассы. Событий **6/7** (`PlatformIdleResidency`/`PlatformIdleTransition` по порядку объявления в `pepevents.h:963-1006`) нет вообще. ID 5 несёт имена клоков (`drips.csv:223-231`), то есть нумерация действительно совпадает с порядком объявления — это подтверждает, что 6/7 отсутствуют, а не «не распознаны».

**ФАКТ:** grep по `drips.csv` не находит строк `PlatformIdle`, `Coordinated`, `Idle` вообще: колонка «Event Name» содержит только имя провайдера, имена событий tracerpt не разрешил. Поэтому «разобрать события PlatformIdle* в drips.csv» невозможно — их там нет как именованных событий.

**ФАКТ** (`pepevents.h:665-666,971-1006`): у Kernel-Pep:
- event 6 — `PlatformIdleResidency`, поля `PlatformStateCount`, `PlatformIdleStateResidency[]`;
- event 7 — `PlatformIdleTransition`, поля `OldPlatformState`, `NewPlatformState`.

Именно event 7 — бинарный оракул «вход в платформенное состояние был/не был». У нас его нет.

### 2.2. Processor-Power: что в нём есть

**ФАКТ** (`drips-sum.txt:51-74`): присутствуют ID 12, 14, 15, 16, 37, 38, 49, 52, 53, 60, 71, 76, 78, 79, 81, 82, 89, 97, 99, 100, 101, 104, 109, 111, 115, 131, 137, 165, 166, 167, 168, 176, 177, 189, 190, 191, 192, 200, 201, 217. ID 54/55 в этом трассе **отсутствуют**.

По полезной нагрузке это processor-level учёт, а не платформенный выбор:
- 190/99/217 — массивы резидентности/счётчиков C-состояний по CPU (пример: `drips.csv:253,258,263` — 8 значений, затем вторые 8, затем сумма);
- 12/53/111/131/137 — performance/idle accounting;
- 37 (3 шт.), 52 (3), 60 (2), 71 (23), 81 (2), 82 (5), 104 (5), 165 (2), 189 (2) — редкие события; именно они, если где-то есть «reason», являются кандидатами, но **имён и полей в локальном WDK нет**, поэтому номера я не выдумываю.

**ФАКТ:** в локальном WDK (`...\km\pepevents.h`) есть манифест только Kernel-Pep. Манифеста `Microsoft-Windows-Kernel-Processor-Power` в репозитории нет. В PDB есть символы `PpmEventCoordinatedIdleTransition`, `PpmEventTraceCoordinatedIdleStates`, `PpmEventTracePlatformIdleAccounting`, `PpmEventTracePreVetoAccounting` (`pdb-publics.txt:50526,27970,74858,46906`), но **ID событий в PDB не хранятся**.

**Практический вывод:** чтобы получить имена/поля, на планшете нужно один раз выполнить `wevtutil gp Microsoft-Windows-Kernel-Processor-Power` (и то же для Kernel-Power) и снимать трассу в XML (`tracerpt ... -of XML`), а не в CSV. Тогда ID→имя и поля будут видны. Гадать по номерам нельзя.

### 2.3. `powercfg /sleepstudy`, `Processors`, C-state residency

**ФАКТ** (`work\runs\p3-sleep\sleepstudy.xml:3785-3787`): секция `<Processors>` содержит ровно два элемента:
- `CPU C0 Time.Non-attributed Time` — 19%;
- `Non-DRIPS Idle Time` — 57%.

Отдельного `DRIPS Time`/`C4 Time` там нет. То есть sleepstudy даёт бинарную картину «CPU простаивает, но не в DRIPS», а не разбивку C1/C3/C4. `powercfg /energy` в репозитории нет ни одного отчёта, поэтому его поля `Processors` я не подтверждаю; стандартные счётчики `\Processor Information(_Total)\% C1/C2/C3 Time` не имеют C4 и на ARM64 могут отсутствовать.

Единственный локально подтверждённый источник C4-резидентности — KPP-события 190/99/217, но их поля надо расшифровать через манифест/XML. Пока это не сделано, «C4=0» — гипотеза, а не факт.

---

## 3. Следующий эксперимент (один, без kd)

### 3.1. Что делать

Не менять DSDT и не трогать `_LPI` флаги. Дополнить уже существующий read-only `elishnt` (`work\dev\elishnt\src\elishnt.c`) шестью чтениями и снять один цикл сна:

1. `nt!PpmIdleVetoBias` — байт (PDB public `pdb-publics.txt:51326`).
2. `StrictVetoBias` — `PState+0x10` (`ppm.c:48`; PDB `pdb-types.txt:30379`).
3. `Constraints.PlatformIdle` — `PState+0x2CC` (`_PROCESSOR_IDLE_CONSTRAINTS+44`, `pdb-types.txt:31934`; локальный код читает `+0x2cc` в `ppm.c:1085,1114`).
4. `Constraints.ExpectedIdleDuration` — `PState+0x2B0`, 8 байт (`ppm.c:640`; PDB `+16`, `pdb-types.txt:31926`).
5. `nt!PopFxSystemLatencyHint` — `ULONG` (символ; в старом разборе читался как `poi(nt!PopFxSystemLatencyHint)`).
6. `CoordinatedMenu`: `Count` — `PState+0x3F8`, `Entries` — `PState+0x400`; для каждой записи `entry+1` (valid) и `entry+4` (state index) (`ppm.c:719-722`).
7. По каждому из 3 состояний: `PpmPlatformStates + 0x80 + i*0x200`: `Latency +0x08`, `BreakEven +0x0C`, `Platform +0x39`, `Enabled +0x3A`, `RefCount +0x180` (`pdb-types.txt:38182-38191`, `elishnt.c:108-110`).
8. Дополнительно — блок статистики выбора: `*(PpmPlatformStates+0x30) + i*0x400 + 0x58` (`ppm.c:766`; `Accounting` +0x30, `pdb-types.txt:22182`). Читать 0x40 байт и логировать deltas; по ним видно, вызывалась ли eligibility и с каким статусом.

Формат строки: `vb=… svb=… pidle=… exp=… hint=… menu=… ent=… lat0/1/2=… be0/1/2=… ref0/1/2=…`.

### 3.2. Как читать результат

| Наблюдение | Вывод |
|---|---|
| `vb=1` | `PpmIdleVetoBias` — барьер выше eligibility; искать источник вето, не DSDT |
| `menu=0` или `ent=0` | меню не собрано/записи невалидны; проблема в `PpmInstallPlatformIdleStates`, не в C4 |
| `pidle=0` | PoFx-констрейнт устройства; искать через `!fxdevice`/Kernel-Pep DeviceRundown |
| `exp` стабильно < `0x99AC` (3934 мкс C4) | короткий прогноз: C3 побеждает, C4 не выбирается; искать периодический таймер, а не менять `_LPI` |
| `exp` > `0x17318`, но `0x25` нет | не прогноз; смотреть `pidle`, `hint`, `Synchronization`, статистику статусов |
| `hint` < `0x2382` (9090 = 909 мкс) | latency-QoS режет C4; искать устройство с latency-констрейнтом |
| `hint` < `0xEA60` (60000 = 6000 мкс) | режется DRIPS (и, вероятно, D4 при < `0x80E8`) |
| все поля в норме, статистика показывает `status=0`, но `0x25` нет | барьер — `IdlePreExecute` (`ppm.c:1161-1172`), а не eligibility |

### 3.3. Ожидаемое изменение и риск

**Ожидаемое изменение:** ни одного изменения поведения; только новые поля в `elishnt.log`. Если гипотеза №1 верна, мы увидим `exp` в диапазоне ~`0x49D4..0x99AC` и `menu=3`, `pidle=1`, `ref2=0` — и это прямо укажет на C4/прогноз, а не на qcpep.

**Риск:** низкий. Драйвер уже read-only, с `Guard`, `MmIsAddressValid` и `__try/__except` (`elishnt.c:57-83,535-595`); новые чтения — те же поля структур, без записи. Единственный риск — ошибка RVA/смещения; поэтому все новые адреса должны быть проверены по PDB и `RvaInImage` до первого чтения, как уже сделано для текущих (`elishnt.c:809-834`). Деплой/подпись — как обычно, координатор.

**Если драйвер трогать нельзя:** нулевой по риску, но менее информативный вариант — один цикл `wpr -start Power` (или logman с Kernel-Power + Kernel-Pep + KPP) и разбор XML. Он даст `PlatformIdleTransition` (был/не был) и C-резидентность, но **не назовёт причину отказа**; для причины всё равно нужны поля из §3.1.

---

## 4. Что не делать

- **Не патчить `qcpep+0x2F788`** — это верификатор AMC, а не вето (`20261106-173735...:83-92`; `REPORT.md` §6).
- **Не ставить `EnableProcessorManagement=1`** — уже давало `0x7E` на `qcpep+0xF3B18` (`REPORT.md:374-390`).
- **Не менять `_LPI` флаги «наугад»** до измерения: `C3=0` без C4-прогноза может оставить CPU в C1/C0 и увеличить расход.
- **Не считать `Mask=0`/`Engaged=1` доказательством входа в DRIPS** — это только разрешение; вход подтверждается `0x25`/AOSS, которых нет.
- **Не доверять старому kd-снимку `PpmIdleVetoBias=0`** — он снят в другом прогоне (17:20), текущий не перепроверен.

---

**Примечание по режиму:** все выводы — только чтение файлов; ничего не записывалось, ssh/adb/fastboot/kd не запускались. Один раз для получения размеров файлов был выполнен read-only `Get-ChildItem` (это отклонение от «оболочку не запускай»); никаких изменений он не делал.
