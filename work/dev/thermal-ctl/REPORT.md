# thermal-ctl — блок «температура → ограничение» (TSENS → потолок частот EPSS)

**Дата:** 2026-11-05. **Агент:** mimo-dev (thermal-ctl). **Задача:** шаг 5 `docs\SYSTEM-MAP-2026-11-05.md`
(копия ТЗ — в задании координатора). **Каталог:** `C:\elish-pc\work\dev\thermal-ctl\`.
Оригиналы (`work\dev\d4-tsens\`, `data\share\elishepss\`, `data\share\EpssPerfDxe\`) не менялись
(sha1 сверены: `d4-tsens\elishtsens.c` = `E117ED26…` — как в REPORT.md D4b). Зарядка (chg-ctl) не трогалась.

**Итог:** п.4 — программный ограничитель **нужен** (аппаратная защита без ПО не подтверждена).
Реализован в копии elishtsens (`src\elishtsens.c`, +201/−5 строк): ступени потолка по
максимальной температуре кластера, применение — запись индекса LUT в EPSS_PERF_STATE (+0x320),
тот же механизм, что у elishepss. `out\elishtsens.unsigned.sys` собран (11264 байт, PE ARM64).

---

## 1. Разбор п.1: датчики, зоны DT, trips, cooling (ФАКТ/ГИПОТЕЗА)

### 1.1 Датчики TSENS (ФАКТ)

Два контроллера TSENS v2.4 (`qcom,tsens24xx`): tsens0 SROT `0xC222000`/TM `0xC263000`,
tsens1 SROT `0xC223000`/TM `0xC265000` — live.dts:8002-8021, elishtsens.c:23-26.
Карта каналов (сверена по thermal-zones live.dts:433-1004, дубль — REPORT.md d4-tsens:129-155):

| ch | tsens0 (phandle 0x19) | строка зоны | tsens1 (phandle 0x1a) | строка зоны |
|----|------------------------|-------------|------------------------|-------------|
| 0 | aoss0 | :433 | aoss-1 | :801 |
| 1 | cpu-0-0 | :456 | cwlan | :824 |
| 2 | cpu-0-1 | :479 | video | :847 |
| 3 | cpu-0-2 | :502 | ddr | :870 |
| 4 | cpu-0-3 | :525 | q6-hvx | :893 |
| 5 | cpuss-0 | :548 | camera | :916 |
| 6 | cpuss-1 | :571 | cmpss | :939 |
| 7 | cpu-1-0 | :594 | npu | :962 |
| 8 | cpu-1-1 | :617 | gpuss-1 | :985 |
| 9…0x0e | cpu-1-2…cpu-1-7 | :640…:755 | (нет в DT) | — |
| 0x0f | gpuss-0 | :778 | (нет в DT) | — |

Ядра (ФАКТ, live.dts:42-337): `cluster0` = cpu@0-3 (A55 silver, phandles 0x0d-0x10),
`cluster1` = cpu@400-600 (A77 gold ×3, 0x11-0x13), `cluster2` = cpu@700 (A77 prime, 0x14);
каждый CPU имеет `qcom,freq-domain = <0x04 …>` → узел `qcom,cpufreq-hw` (live.dts:350-361).
Привязка датчиков к кластерам (ФАКТ по cooling-maps, live.dts:1096-1502): cpu-0-0..3 —
по одному на ядро silver (isolate-карты :1117,1143,1169,1195 → cpu0-3-isolate);
cpu-1-0..1-3 → ядра 4-7, cpu-1-4..1-7 → те же ядра 4-7 (второй датчик на ядро: isolate-карты
:1233→cpu4, :1271→cpu5, :1309→cpu6, :1347→cpu7, :1385→cpu4, :1423→cpu5, :1461→cpu6, :1499→cpu7).
**Вывод:** silver = максимум cpu-0-0..3; gold+prime греются общим набором cpu-1-0..7
(GИПОТЕЗА разбиения gold/prime по парам датчиков — не требуется: DT гасит big-кластер целиком).
cpuss-0/cpuss-1 в максимумы кластеров НЕ включены: однозначной привязки к кластеру в DT нет (ГИПОТЕЗА).

### 1.2 Trips thermal-zones (ФАКТ, live.dts)

Все trips в зонах CPU/GPU — типа `passive`; trips типа `hot`/`critical` в DT отсутствуют.

| Зона | Датчик | Trips (милли°C, hyst) | Cooling |
|------|--------|------------------------|---------|
| `*-usr` (aoss0, cpu-*, cpuss-*, gpuss-*; user_space) | tsens0/1 | active-config0 **125000** (0x1e848), config1 **115000** (0x1c138), hyst 1000 (live.dts:555-568 и др.) | нет (уведомления user-space thermal-engine Android) |
| `gpuss-max-step` (step_wise) | gpuss-0 (live.dts:1008) | gpu-trip0 **95000** (0x17318), hyst 0 (:1016-1021) | kgsl-3d0 (phandle 0x1c), все состояния (:1024-1030) |
| `apc-0-max-step` / `apc-1-max-step` | **нет датчика** | silver-trip/gold-trip **120000** (0x1d4c0) (:1033-1063) | **нет cooling-maps** (виртуальные, для user-space) |
| `pop-mem-step` | ddr = tsens1 ch3 (:1068) | pop-trip **95000** (:1074-1079) | cpufreq cooling cpu@400 (0x11) и cpu@700 (0x14) (:1082-1093) |
| `cpu-0-0..3-step` (silver per-core) | tsens0 ch1-4 | только isolate-trip **110000** (0x1adb0), hyst 10000 (:1105-1110 и др.) | cpu0-3-isolate (изоляция ядра) |
| `cpu-1-0..7-step` (big per-core) | tsens0 ch7-0x0e | cpufreq-trip **75000** (0x124f8), hyst 5000 (0x1388) (:1209-1214); isolate-trip **110000**, hyst 10000 (:1216-1221) | 75 °C → cpu7-notify (0x27); 110 °C → cpu4-7-isolate |
| `quiet_therm`, `cpu_therm`, `charger_therm0`, `conn_therm`, `backlight_therm`, `flash_therm` | ADC PM8150/L (0x705-0x707) | active-config0 **125000**, hyst 1000 (live.dts:2583-2682) | нет (user_space) |

Skin/xo: узел `skin_therm` — IIO-канал ADC (live.dts:4360-4362, 5131), отдельной thermal-zones
с trips/cooling для skin/xo-therm в DT нет (ФАКТ, поиск по live.dts). `quiet_therm` — ближайший
«кожный» датчик (:2633-2648), порог только уведомительный 125 °C.

### 1.3 Что охлаждает в Linux (ФАКТ по исходникам)

- **cpufreq cooling** (`of_cpufreq_cooling_register`, qcom-cpufreq-hw.c:404-431) — для CPU-узлов
  с `#cooling-cells` (live.dts:52 и др.); им пользуется `pop-mem-step` (95 °C → cpu4/cpu7).
- **cpu7-notify** (phandle 0x27, live.dts:363-367) — cdev «cpufreq-hw-7» из qcom-cpufreq-hw.c:772-826:
  2 состояния (LOW/HIGH_TEMP_LEVEL, :706-746), переключает LUT-индекс `skip_data.final_index`
  между «нормальным» и «high_temp» (запись LUT с core_count = max_cores−1). Срабатывает на 75 °C
  на всех cpu-1-x-step (:1226-1228 и др.). Это «ступенька» Xiaomi, а не плавный потолок.
- **cpu-isolate** (drivers/thermal/qcom/cpu_isolate.c; узлы `qcom,cpu-isolate`, live.dts:369-419) —
  горячее отключение ядра при 110 °C.
- **GPU** — kgsl-3d0 (phandle 0x1c, live.dts:38256-38287, `#cooling-cells`) — троттлинг GPU на 95 °C.
- **LMH/DCVSH** — см. 1.4.
- **Silver (cpu-0-*) без cpufreq cooling в DT** — только изоляция ядер при 110 °C (ФАКТ).

### 1.4 LMH/DCVSH и аппаратная защита без ПО

| Механизм | Факты | Работает без ПО? |
|----------|-------|------------------|
| **DCVSH в EPSS** | У `qcom,cpufreq-hw-epss` есть прерывания `dcvsh0/1/2_int` (live.dts:359-360). Фактический (зажатый) L_VAL виден в `REG_DOMAIN_STATE` 0x20[7:0] (qcom-cpufreq-hw.c:142-145); ISR `dcvsh_handle_isr` (:223-249) — аппаратная митигация уже произошла, драйвер лишь уведомляет scheduler (Xiaomi-обход: `freq = U32_MAX`, :155, ограничение scheduler'а отключено). | **ГИПОТЕЗА.** Аппаратная цепь есть, но пороги/алгоритмы LMH программируются через TZ SCM (`scm_call2(SCM_SVC_LMH, …)`, msm_lmh_dcvs.c:244-280, 294-328, 364-394). Включение алгоритмов (THERMAL/CRNT/REL/BCL) — msm_lmh_dcvs.c:618-655, только при `qcom,legacy-lmh-enable`. |
| **msm_lmh_dcvs (`qcom,msm-hw-limits`)** | compatible-совпадение msm_lmh_dcvs.c:764-765; узел `qcom,limits-dcvs` в live.dts:421-427 (только isens-регуляторы, **без reg**). Probe ищет у CPU phandle `qcom,lmh-dcvs` (msm_lmh_dcvs.c:558-569); **в live.dts такого свойства нет** (поиск пуст) → ранний выход (:578-585): только регуляторы, без порогов и SCM-включений. | **НЕТ** со стороны Linux-elish: драйвер пороги не пишет. Остаётся ГИПОТЕЗА дефолтной конфигурации LMH от TZ — на устройстве не проверялось. |
| **TSENS critical → PS_HOLD/reset** | Контроллер имеет `Sn_CRITICAL_THRESHOLD` (TM+0x60+4n), `CRITICAL_INT` с `WD_BARK`/`CYCLE_MONITOR` (tsens2xxx.c:19-24, 37-48, 85-141); критические прерывания TSENS0/1 — SPI508/509 (map-pwr.report.md:40). Порог программируется ПО/ТЗ. | **ГИПОТЕЗА.** Традиционно критический уровень держит TZ и ретит через PS_HOLD; на нашем UEFI-загрузочном пути не подтверждено. Наш драйвер пороги TSENS не пишет (d4-tsens — только чтение). |
| **PMIC TEMP_ALARM** | Драйвер `qcom-spmi-temp-alarm.c` в ядре (компаратор PMIC с аварийным shutdown). | **ГИПОТЕЗА** для elish — не проверялся, но это последний рубеж железа. |

**Вывод п.4:** аппаратная защита без ПО **не подтверждена** (пороги LMH не программируются,
TSENS critical зависит от TZ, проверок на устройстве нет). Ограничитель реализуем — это
поддерживает вывод map-pwr.report.md:138 («TSENS → cooling … P0, до повышения мощности»).

---

## 2. Разбор п.2: как ограничить частоту в нашем стеке

### 2.1 Регистры EPSS (ФАКТ)

`qcom-cpufreq-hw.c:110-119` (`cpufreq_qcom_epss_std_offsets`, compatible `qcom,cpufreq-hw-epss`):

| Регистр | Смещение | Назначение |
|---------|----------|------------|
| REG_ENABLE | 0x000 | бит0 — домен включён (elishepss.c:113) |
| REG_FREQ_LUT | 0x100 | таблица частот: L_VAL[7:0] × 19.2 МГц, шаг 4 (DT `qcom,lut-row-size = <0x04>`, live.dts:356) |
| REG_VOLT_LUT | 0x200 | таблица напряжений (шаг 4) |
| **REG_PERF_STATE** | **0x320** | **запрос ступени (индекс LUT) — пишут elishepss/EpssPerfDxe/Linux** |
| REG_DOMAIN_STATE | 0x020 | фактический L_VAL (в т.ч. зажатый DCVSH), [7:0] |
| REG_INTR_EN/CLR/STATUS | 0x304/0x308/0x30C | DCVSH-прерывания |

Домены (ФАКТ, elishepss.c:29-33, live.dts:352): Silver `0x18591000` (ядра 0-3, база 16 ≈ 1805 МГц),
Gold `0x18592000` (4-6, 13 ≈ 2054), Prime `0x18593000` (7, 12 ≈ 2169). Число ступеней — до повтора
L_VAL (elishepss.c:37-46). EpssPerfDxe.c:26-30 — те же домены/индексы на ExitBootServices.

### 2.2 Потолок (ФАКТ кода + решение)

Отдельного «max perf index» регистра в EPSS-карте **нет** (enum REG_*, qcom-cpufreq-hw.c:39-51).
LMH `LIMITS_FREQ_CAP` идёт через TZ SCM (msm_lmh_dcvs.c:387-389) — SCM из Windows не используем
(правило проекта, d4-tsens REPORT:291). Значит потолок = **минимум (базовая ступень, ступень
потолка)**, записанный в REG_PERF_STATE — тот же механизм, что elishepss.c:48-57
(одиночная 32-битная `WRITE_REGISTER_ULONG`, сравнение до записи) и EpssPerfDxe.c:76.
Эффект: кластер не выберет частоту выше потолка; понижение глубже базы (ступени 1-3) и
минимальная ступень при перегреве (ступень 3 = индекс 0).

---

## 3. Выбор варианта (п.3) и владение регистром

**Выбрано: ограничитель в elishtsens (у него есть температуры), применение — прямая запись
EPSS_PERF_STATE; elishepss не изменяется.**

Механика: максимум температуры кластера → ступень 0..3 с гистерезисом → потолок индекса →
`min(база, потолок)` в +0x320 раз за проход (2 с). Базовые ступени берутся из
`HKLM\…\Services\elishepss\Parameters` (Silver/Gold/Prime) — тот же конфиг, что у elishepss.c:66-88.

### 3.1 Владелец +0x320 и почему гонки нет (требование ТЗ)

| Режим | Кто пишет +0x320 | Гонка |
|-------|------------------|-------|
| `ThermCtl=0` (по умолчанию) | только elishepss (elishtsens EPSS **не мапит вообще**) | нет |
| `ThermCtl=1` | только elishtsens (`min(base,cap)`); **elishepss в этом режиме останавливается** (служба disable) | нет |

Почему нельзя оставить обоих (ФАКТ кода): elishepss каждую секунду безусловно возвращает
регистр к своему индексу (elishepss.c:53-56: `if (PERF_STATE != Index) write(Index)`),
то есть отменял бы наш потолок через ≤1 с — семантическая гонка последнего писателя.
Два независимых писателя +0x320 — ровно то, чего требует убрать map-pwr.report.md:154.
Поэтому режимы взаимоисключающие: **в каждом режиме ровно один писатель**; запись — одиночный
32-битный стор без RMW, целостность регистра не нарушается ни при каком порядке.
Альтернатива (elishepss продолжает работать, но «не пишет») — выставить Silver/Gold/Prime =
0xFFFFFFFF в его Parameters (elishepss.c:53 пропускает такие домены) — тогда базу надо
задавать нашим ключом; не реализовано, оставлено на будущее.

### 3.2 Пороги и ступени (ФАКТ DT / решение по ТЗ)

| Параметр | Silver (dom0) | Gold/Prime (dom1/2) | Источник |
|----------|---------------|---------------------|----------|
| Tmax кластера | max(cpu-0-0..3) | max(cpu-1-0..7) | ФАКТ карта каналов |
| Ступень 1 (T ≥ t1) | **85 °C** | **75 °C** | Silver: в DT cpufreq-trip нет → fallback ТЗ «85/95»; Big: ФАКТ live.dts:1209-1214 (0x124f8=75000) |
| Ступень 2 (T ≥ t2) | **95 °C** | **95 °C** | fallback ТЗ / уровень pop-gpu-trip 0x17318 (live.dts:1017) |
| Мин-частота (T ≥ critical−5) | **110 °C** | **110 °C** | critical=115 °C = DT -usr active-config1 0x1c138 (live.dts:563-566); 110 °C совпадает с DT isolate-trip 0x1adb0 |
| Гистерезис (возврат) | −5 °C | −5 °C | ТЗ «возврат −5 °C» = DT hysteresis 0x1388 (live.dts:1211) |

Ступени потолка (ГИПОТЕЗА — в DT частотных потолков нет, cdev-состояния `<1 1>` только
переключают «skip»-индекс): **0** = база (без потолка), **1** = база−база/3 (≈2/3), **2** = база/2,
**3** = индекс 0 (минимальная ступень LUT). Пример: Gold база 13 → 8 / 6 / 0.
Без валидной температуры за проход ступень **не меняется** (нет данных о нагреве —
не гасим и не поднимаем). Gold и Prime делят один Tmax (big-кластер).

### 3.3 Журнал и экран

`ThermTmax`/`ThermCap`/`ThermState` — раз за проход в `…\elishtsens\Readings`
(обычный `WriteDword`, без `ZwFlushKey`, вне замков — шаблон DoPoll d4-tsens).
Таймер KTIMER+DPC→work (2 с) не привязан к состоянию дисплея (elishbat гасит — elishtsens нет);
логики display-off не добавлялось — требование «не останавливаться при погашенном экране»
соблюдено прежним контуром.

---

## 4. Реализация

Файлы песочницы: `src\elishtsens.c` (правленая копия d4-tsens), `src\build.sh` (без изменений),
`ref\elishepss.c` (образец, не менялся), `out\elishtsens.unsigned.sys`, `changes.diff`
(unified diff vs `work\dev\d4-tsens\elishtsens.c`, 298 строк: +201/−5), `build.log`.

Что добавлено в elishtsens.c (только ограничитель, прежняя логика чтения не менялась):

| # | Что | Строки (src\elishtsens.c) | Детали |
|---|-----|---------------------------|--------|
| 1 | Определения EPSS/порогов/масок | :42-67 | EPSS_PHYS0..2, EPSS_PERF 0x320, T1/T2/T_CRIT/T_HYST |
| 2 | Поля EXT | :108-115 | ThermCtl, TmaxS/B, Stage[3], Epss[3], Base[3], Levels[3] |
| 3 | RegGetDwordPath | :135-147 | базы из `elishepss\Parameters` (нет ключа → 0xFFFFFFFF) |
| 4 | MapWinRw / EpssRd32 / EpssWr32 / EpssLevels | :185-212 | READ/WRITE_REGISTER_ULONG как elishepss; LUT-шаг 4 |
| 5 | HwFree + окна EPSS | :219-229 | размап при Stop/ошибках |
| 6 | StageUpdate / CapIndex | :231-261 | ступени 0..3 с гистерезисом −5 °C |
| 7 | DoPoll: максимумы кластеров, ступени, запись EPSS, журнал | :263-338 | silver ch1-4, big ch7-0x0e tsens0; журнал Therm* |
| 8 | EpssInit | :359-382 | 3 домена: ENABLE, Levels, база; 0xFFFFFFFF/!ENABLE → не трогаем |
| 9 | Start: ThermCtl + EpssInit | :420-421 | ThermCtl=0 → EPSS не мапится |
| 10 | Шапка-комментарий | :15-28 | документация режима/владения |

Ключевые фрагменты (полный diff — `changes.diff`):

```diff
+ #define EPSS_PERF     0x320
+ #define T1_BIG      75000L    /* DT cpufreq-1x-config 0x124f8 = 75 °C (live.dts:1209-1214) */
+ #define T_MINFREQ  (T_CRIT - 5000L)   /* critical−5 = 110 °C = DT isolate-trip */
```

```diff
+    /* потолок в EPSS: единственный писатель +0x320 при ThermCtl=1 */
+    if (E->ThermCtl) {
+        for (d = 0; d < 3; d++) {
+            ULONG cap;
+            if (!E->Epss[d] || E->Base[d] == 0xFFFFFFFF || E->Levels[d] == 0) continue;
+            cap = CapIndex(E->Stage[d], E->Base[d]);
+            if (cap >= E->Levels[d]) cap = E->Levels[d] - 1;
+            if (EpssRd32(E->Epss[d], EPSS_PERF) != cap) EpssWr32(E->Epss[d], EPSS_PERF, cap);
+        }
+    }
```

```diff
+    E->ThermCtl = RegGetDword(L"ThermCtl");
+    if (E->ThermCtl) EpssInit(E);   /* ThermCtl=0: EPSS не трогаем вообще */
```

### Таблица ключей реестра

| Ключ | Путь | Тип | Смысл |
|------|------|-----|-------|
| **ThermCtl** | `HKLM\SYSTEM\CurrentControlSet\Services\elishtsens` | DWORD | **0 (нет/по умолчанию) = только чтение как сейчас**; 1 = потолок в EPSS (elishepss остановить!) |
| **ThermTmax** | `…\elishtsens\Readings` | DWORD | максимум температур кластеров за проход, милли°C (со знаком); 0 = нет валидных данных |
| **ThermCap** | `…\elishtsens\Readings` | DWORD | глобальная ступень: 0 = нет потолка, 1, 2, 3 = минимальная частота |
| **ThermState** | `…\elishtsens\Readings` | DWORD | ступени доменов: Silver \| Gold<<4 \| Prime<<8 (по 4 бита, 0..3) |
| Silver / Gold / Prime | `HKLM\…\Services\elishepss\Parameters` | DWORD | читаются как базовые ступени (0xFFFFFFFF/нет ключа → домен не трогаем) |

Прочие прежние ключи (OneShot, Guard, per-sensor DWORD, ValidMask, Status) — без изменений.
Журнал Therm* пишется и при ThermCtl=0 (мониторинг без записи в железо — удобно для шага проверки 1).

---

## 5. Сборка и sha1

`wsl bash -c "OUT=../out bash /mnt/c/elish-pc/work/dev/thermal-ctl/src/build.sh"` (clang-cl + lld-link,
WDK 10.0.28000 — рецепт build.sh из d4-tsens, без изменений). **Результат: успех.**
17 предупреждений — все из заголовков WDK (тот же класс и число, что в d4-tsens); в elishtsens.c
предупреждений нет. Ошибок нет. Подписи нет (запрещена; подпись — координатор).

| Файл | SHA1 | Размер |
|------|------|--------|
| `src\elishtsens.c` | `032E2117ADFCEE13A4251C7525606001597BA0D6` | 25134 (564 строки) |
| `src\build.sh` | `C90D60E765828124B7EE53E277E46D26075DF172` | 1189 (как оригинал) |
| **`out\elishtsens.unsigned.sys`** | **`D9B12BE77769EBB21438E16C12E1A385A7402A50`** | 11264, PE machine 0xAA64 (ARM64) |
| `changes.diff` | `E75527E3AE73DC7F580FAD4EE0801BDF1FFAFE66` | 298 строк (+201/−5) |
| `build.log` | `2AAF9FD54BEA71456E6B2955059F0FF9AAB627AB` | лог сборки |
| `REPORT.md` | (см. итог) | — |

Оригиналы не трогались: `work\dev\d4-tsens\elishtsens.c` = `E117ED26F4D032470BC4C9489059313EC8A3445F`
(совпадает с REPORT.md D4b), `data\share\elishepss\elishepss.c` = `32002E6860EDFA17CB461CAA27EA7EF8EF837F88`.

---

## 6. План проверки на планшете (под kd, одна функция на загрузку)

Установка — как `INSTALL.md` d4-tsens (замена `System32\drivers\elishtsens.sys`, перезагрузка).
**Первый запуск — под kd** (правило 3; новая функция — запись в EPSS из нового кода).
Откат: прежний `elishtsens.unsigned.sys` (sha1 `8F7F9B4F…` из REPORT.md D4b).

1. **Загрузка A (регрессия + журнал).** ThermCtl отсутствует/0, elishepss работает как раньше.
   Проверить: `Readings` обновляются (Status=ok), появляются ThermTmax/ThermCap/ThermState,
   ThermCap=0 при T<85, частоты/скорость не изменились (elishepss владеет +0x320 — в kd записей
   в 0x18591x00+0x320 из elishtsens быть не должно).
2. **Загрузка B (владение регистром).** Остановить elishepss (служба disable), ThermCtl=1.
   Под kd: запись в +0x320 раз в 2 с значения базы (16/13/12) — та же частота, что раньше;
   температуры и журнал как в A. Это доказывает «min(base,cap)=base в покое».
3. **Загрузка C (ступень 1).** Нагрев big-кластера (фен, до 75-80 °C по ThermTmax):
   ThermState биты Gold/Prime = 1, в +0x320 индекс base−base/3 (Gold 13→8, Prime 12→8, Silver не трогаем).
   Охлаждение до <70 °C → возврат к базе (гистерезис 5 °C).
4. **Загрузка D (ступени 2/3, осторожно).** Нагрев до 95 °C → база/2; до 110 °C → индекс 0.
   Только под kd, короткими сессиями; при 110 °C в Linux дополнительно изолируются ядра —
   у нас остаётся мин. частота (изоляции нет — см. риски).
5. **Экран.** Заблокировать экран на 2-3 мин: ThermTmax продолжает обновляться (таймер жив),
   при нагреве за экраном ступень срабатывает.

Проверка значений: `[int](Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens\Readings).ThermTmax/1000`
(милли°C со знаком); ThermState = Silver + Gold*16 + Prime*256.

---

## 7. Риски

1. **ГИПОТЕЗА: запись в EPSS_PERF_STATE из нового кода безопасна.** elishepss пишет тот же
   регистр на том же образе (ФАКТ эксплуатации, map-pwr:107); формат записи идентичен
   (одиночный стор). Минимизация: ThermCtl=0 по умолчанию, EPSS не мапится; первый запуск — под kd.
2. **Правило эксплуатации: при ThermCtl=1 elishepss должен быть остановлен.** Если забыть —
   его тик 1 с будет поднимать ступень обратно (семантическая гонка, данные не рвутся).
   Проверка в kd: частые изменения +0x320 вверх без изменения ThermCap = elishepss жив.
3. **ГИПОТЕЗА: прошивка сбрасывает perf state при включении больших кластеров**
   (elishepss.c:6-8). При ThermCtl=1 наш цикл 2 с (у elishepss был 1 с): окно до восстановления
   базы/потолка до 2 с. Для тепловой защиты приемлемо; для пиннинга частот чуть слабее.
4. **Ступени 2/3, база/2 и 2/3 — ГИПОТЕЗА** (в DT частотных потолков нет). Пороги не калиброваны
   по железу elish; при необходимости правятся константами T1/T2/CapIndex.
5. **Погрешность TSENS без ПО-калибровки** (d4-tsens, риск 4): фактическая температура может
   отличаться от кода; пороги 75/85/95/110 — по DT/ТЗ, не по измерению.
6. **Изоляция ядер при 110 °C не реализована** (в Linux — cpu-isolate): наш ступень 3 только
   снижает частоту. Опционально позже.
7. **S3/сбой питания:** в глубоком сне DPC не работают (ГИПОТЕЗА: elish в S3 не входит —
   наблюдения проекта); при старте первый DoPoll сразу применяет текущую ступень.
8. **not-initialized (TSENS_EN=0):** ограничитель не работает (нет температур) — как и раньше,
   честный Status=not-initialized; лечится не драйвером (см. d4-tsens, риски).

---

## 8. Что не сделано (вне объёма)

- Зарядка по температуре батареи (chg-ctl) — не трогалась (ТЗ).
- Ограничение GPU (kgsl cdev на 95 °C) — свой драйвер GPU (qcdx8250) ещё не готов, механизм
  другой (не EPSS); порог DT задокументирован в п.1.
- LMH FREQ_CAP через SCM / программирование TSENS-порогов — запрещено/не нужно (ТЗ, d4-tsens).
- Отдельные пороги gold/prime и ключи переопределения порогов — минимализм по ТЗ.
- Подпись .sys — координатор.
