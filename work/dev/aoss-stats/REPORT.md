# elishsleepst — счётчики сна SM8250 (AOSS / RPMh stats), только чтение

**Дата:** 2026-11-05. **Агент:** dev-исполнитель (aoss-stats). **Задача:** read-only драйвер
`elishsleepst` для Windows ARM64 (Xiaomi Pad 5 Pro, elish), чтобы без kd видеть, засыпает ли
железо (CX/AOSS collapse) в Modern Standby.

**Каталог:** `C:\elish-pc\work\dev\aoss-stats\`. Всё остальное в `C:\elish-pc` — только чтение;
`data\`, `docs\`, другие каталоги `work\` не менялись. Подпись, ssh/adb/fastboot/kd,
`secrets\`, установка пакетов и веб не использовались.

**Статус:** исходники, INF, helper, `build.sh`, `INSTALL.md` готовы. **Сборка в этой песочнице
не выполнена** (см. §6): PowerShell в сессии не запускается, DSH падает на
`SetNamedSecurityInfoW failed (Win32 5): grantWrite(C:\elish-pc\work\dev\aoss-stats)` ещё до
запуска команды. Это не ошибка драйвера. Точная команда для координатора — в §6; после сборки
нужен прогон по §7.

---

## 1. Что сделано

| Файл | Что |
|---|---|
| `elishsleepst.c` | WDM-драйвер, ARM64: 3 read-only MMIO-окна, опрос раз в 30 с (coalescable timer, допуск 5 с), запись снимка в реестр службы, Guard как в `elishtsens` |
| `elishsleepst.inf` | System class, `ROOT\ELISHSLEEPST`, demand-start (`StartType=3`), `ServiceBinary=%13%\elishsleepst.sys` |
| `elishsleepst_system.cmd` | Создание/удаление `Enum\ROOT\ELISHSLEEPST\0000` от SYSTEM (как `elishtsens_system.cmd`) |
| `build.sh` | clang-cl + lld-link из WSL, WDK/SDK из `C:\elish-pc\data\share\winsdk` (или `~/winsdk`), выход `out/elishsleepst.unsigned.sys` |
| `INSTALL.md` | Установка/снятие, «шаг 0» `OneShot=1`, проверка, коды ошибок, откат |
| `REPORT.md` | Этот отчёт |

**Diff:** базовой версии в каталоге нет (workspace был пуст), все файлы новые; полный
исходник — `elishsleepst.c`, ключевые фрагменты разобраны в §3.1–3.6.

Драйвер **не пишет в MMIO**: только `MmMapIoSpaceEx(..., PAGE_READONLY | PAGE_NOCACHE)` и
чтения через `volatile ULONG *`. Нет IOCTL (по ТЗ не обязателен): интерфейс — значения в
`HKLM\SYSTEM\CurrentControlSet\Services\elishsleepst`. Прерываний, SCM, SMEM, записей в
регистры нет.

---

## 2. Адреса и форматы (доказательства)

### 2.1. DT `C:\elish-pc\data\share\live.dts`

| Узел | Строки | `reg` | Что берём |
|---|---|---|---|
| `qcom,rpm-stats@c3f0004` | 31448–31453 | `<0xc300000 0x1000 0xc3f0004 0x04>`, `qcom,num-records = <0x03>` | база `0xC300000`, offset-регистр `0xC3F0004`, 3 записи |
| `qcom,ddr-stats@c3f0000` | 31455–31459 | `<0xc300000 0x1000 0xc3f001c 0x04>` | только offset `0xC3F001C` пишем в реестр; DDR-блок **не** разбираем |
| `qcom,rpmh-master-stats@b221200` | 31461–31464 | `<0xb221200 0x60>` | master stats APSS |

Это **ФАКТ**: адреса и размеры взяты из DT, а не из `answer-sleep-plan` на слово.

### 2.2. RPM stats (aosd / cxsd / ddr)

`rpm_stats.c:48-59`:

```c
struct msm_rpm_stats_data {
    u32 stat_type;        /* +0  — 4 ASCII-символа, пишет AOP */
    u32 count;            /* +4 */
    u64 last_entered_at;  /* +8  — тики 19.2 МГц */
    u64 last_exited_at;   /* +16 */
    u64 accumulated;      /* +24 — тики 19.2 МГц */
};
```

`sizeof == 32`; в коде по умолчанию `RPM_STATS_NUM_REC = 2` (`rpm_stats.c:21`), но
`qcom,num-records = <0x03>` (`live.dts:31452`) переопределяет его (`rpm_stats.c:291-293`),
поэтому блок — `3 × 32 = 0x60`.
`rpm_stats.c:258-299` (probe): offset читается из `offset->start` (`0xC3F0004`), затем
`phys_addr_base = res->start + offset_addr` (`:288`), т.е. `0xC300000 + offset`. В `:296`
`reg_base = ioremap_nocache(phys_addr_base, phys_size)`.
`rpm_stats.c:134-170` читает ровно `num_records` записей; `:172-188` в отладочном пути читает
**3** записи и печатает `stat_type`/`count`.

Частота: `rpm_stats.c:22` — `MSM_ARCH_TIMER_FREQ 19200000`; перевод в мс — `:67-80`
(`do_div(counter, 19200000)`, затем `*1000`). В драйвере: `ms = ticks / 19200` (точнее, без
потери секундной точности; см. §4).

Имена `aosd`, `cxsd`, `ddr` пишет AOP: `map-sleep.report.md:113` (блок `aosdcxsdddr` в AOP-fw),
`answer-sleep-plan.md:194`. **ФАКТ** — имена в прошивке; **ГИПОТЕЗА** — семантика
(`aosd` = AOSS deep sleep/XO off, `cxsd` = CX collapse, `ddr` = DDR-режим).

### 2.3. RPMh master stats APSS

`rpmh_master_stat.c:25-30`:

```c
#define UNIT_DIST  0x14
#define REG_VALID  0x0
#define REG_DATA_LO 0x4
#define REG_DATA_HI 0x8
#define GET_ADDR(REG, UNIT_NO) (REG + (UNIT_DIST * UNIT_NO))
```

Единицы (`:52-58`): `POWER_DOWN_START=0`, `POWER_UP_END=1`, `POWER_DOWN_END=2`,
`POWER_UP_START=3`. APSS (`:196-205`):

```c
last_entered = profile_unit[POWER_DOWN_END].value;  /* юнит 2 */
last_exited  = profile_unit[POWER_UP_START].value;  /* юнит 3 */
```

Чтение (`:207-235`): для юнитов 2 и 3 сначала `valid` (`+0`), и **если `valid & BIT(0)` не
взведён — APSS не выполнял cx-off sequence** (`:220-226`), значения не обновляются. Затем
`data_lo` (`+4`) и `data_hi` (`+8`) собираются в `u64`.

`of_iomap` — `rpmh_master_stat.c:268`; DT даёт `0xB221200`, размер `0x60`.

**Важно:** в MMIO лежит только **последний** переход APSS (`valid`, `last_entered`,
`last_exited`). `counts`/`accumulated_duration` Linux считает в RAM
(`msm_rpmh_master_stats_update`, `:199-204`), в этом блоке их нет. Поэтому в реестре для APSS
есть `Valid/Entered/Exited/LastMs`, но нет `Count/AccMs` — это не упущение, а свойство блока.

### 2.4. DDR stats (не реализовано)

`ddr_stats.c:23-24` — magic `0xA1157A75`, максимум `0x14` записей; `:34-44` — запись
`{u32 name; u32 count; u64 duration}`; `:227-228` — при `offset == 0` драйвер Linux отдаёт
`-ENODEV`. В ТЗ DDR-блок не требуется (нужны только записи `aosd/cxsd/ddr` из RPM stats),
поэтому драйвер читает `+0x1C` только для диагностики (`Sleep_DdrOff`) и **не** мапит DDR-блок.

### 2.5. Запрет `0xB490000`

`answer-sleep-plan.md:204`: «PDC: только известные регистры `0xb220000`; **не читать
`0xB490000`** — по журналу это даёт WHEA 0x124 (`map-sleep.report.md:151`)». В текущем
`map-sleep.report.md` строки `0xB490000` нет (grep), поэтому первоисточник здесь —
`answer-sleep-plan.md:204`, который ссылается на `map-sleep.report.md:151`. В коде
`elishsleepst.c` константы `0xB490000` нет и этот адрес нигде не вычисляется: используются
только `0xB221200` (master) и `0xC300000 + offset` (RPM stats). **ФАКТ:** запрет зафиксирован;
**ГИПОТЕЗА:** причина — побочный эффект чтения PDC-регистров (WHEA 0x124).

### 2.6. Чего в дереве не оказалось

В `data\share\drv\linux-ref\xiaomi-elish-r-oss\drivers\soc\qcom\` есть `rpm_stats.c`,
`rpmh_master_stat.c`, `ddr_stats.c`, но **нет** `qcom_stats.c` и `soc_sleep_stats.c`
(проверено glob по `C:\elish-pc`). Поэтому формат и адреса сверены по down-stream драйверам,
которые обслуживают эти же DT-узлы; mainline v6.6 `qcom_stats.c` в комплекте отсутствует.

---

## 3. Как устроен драйвер

### 3.1. Окна MMIO

| Окно | PA | Размер | Как мапится |
|---|---|---|---|
| Control | `0xC3F0000` | `0x1000` | страница целиком, `Off=0` |
| RPM stats | `0xC300000 + offset` | `0x60` | страница от `floor(PA)`, `Off=PA&0xFFF`; при смене offset — unmap/remap |
| Master | `0xB221200` | `0x60` | страница `0xB221000`, `Off=0x200`; DT-адрес не меняется |

`MapIo()` всегда передаёт в `MmMapIoSpaceEx` **выровненный вниз** физический адрес и
`PAGE_READONLY | PAGE_NOCACHE`, а к запрошенному адресу добавляет `Off`. Поэтому
невыровненный `0xB221200` не передаётся в API как есть; чтение идёт ровно по DT-адресу.
`UnmapIo()` возвращает тот же `Size`, что был замаплен.

**Никаких записей**: в коде нет `*(volatile ULONG *)p = ...` для MMIO; только чтения.

### 3.2. Проверка правдоподобия

1. `offset` из `0xC3F0004` должен быть `<= 0x100000` и кратен 4. `0` **допустим**: Linux
   `rpm_stats.c` не отвергает его (тогда база — `0xC300000`; `ddr_stats.c`, наоборот, считает
   0 = ENODEV, но DDR мы не читаем). Мусор отсекается проверкой имён записей. Если offset
   больше 1 МБ или не выровнен — `Sleep_Err = 0xE0000002`, `Sleep_Valid = 0`, блок RPM stats
   **не читается**. `Sleep_RpmOff` пишется всегда — по нему видно фактическое значение.
2. Каждая из 3 записей читается дважды; при расхождении — до 3 попыток. Если запись
   нестабильна, имя не ASCII `[A-Za-z0-9_-]`, имя пустое/дубликат или поля — all-ones,
   ставится `Sleep_Err = 0xE0000004`, записи в реестр не пишутся.
3. Master: `valid` юнитов 2 и 3; если оба `BIT(0)` — значения читаются, иначе
   `Sleep_apss_Valid=0` (это не ошибка, а «APSS не выполнял cx-off»).
4. `0xB490000` не упоминается.

Порог `RPM_OFF_MAX = 0x100000` — **ГИПОТЕЗА** (блок рядом с `0xC300000`, control-страница на
`+0xF0000`). Если на железе offset окажется больше, драйвер честно напишет
`Sleep_Err=0xE0000002`; `Sleep_RpmOff` покажет значение, и порог можно поправить одной
константой. Читать «наугад» по мусорному offset драйвер не будет.

### 3.3. Реестр

Ключ — `HKLM\SYSTEM\CurrentControlSet\Services\elishsleepst` (путь из `DriverEntry`,
`RegistryPath`), открывается с `KEY_SET_VALUE | KEY_QUERY_VALUE`.

| Значение | Тип | Смысл |
|---|---|---|
| `Sleep_<имя>_Count` | DWORD | `count` записи (u32) |
| `Sleep_<имя>_AccMs` | QWORD | `accumulated / 19200` — накопленное время, мс |
| `Sleep_<имя>_LastMs` | QWORD | `(last_exited - last_entered) / 19200`, 0 если `exited < entered` |
| `Sleep_<имя>_Entered` | QWORD | сырые тики 19.2 МГц, `last_entered` |
| `Sleep_<имя>_Exited` | QWORD | сырые тики 19.2 МГц, `last_exited` |
| `Sleep_<имя>_Type` | DWORD | `stat_type` как 4CC (например, `aosd` = `0x64736F61`) |
| `Sleep_RpmOff` | DWORD | прочитанный `0xC3F0004` |
| `Sleep_DdrOff` | DWORD | прочитанный `0xC3F001C` (для справки) |
| `Sleep_T` | QWORD | FILETIME (UTC, 100 нс с 1601) момента снимка |
| `Sleep_Err` | DWORD | код ошибки RPM stats (см. §5); 0 — успех |
| `Sleep_Valid` | DWORD | 1 — все 3 записи RPM stats валидны в этом снимке |
| `Sleep_apss_Valid` | DWORD | 1 — APSS выполнил cx-off (valid юнитов 2 и 3) |
| `Sleep_apss_Err` | DWORD | 0 или `0xE0000005` (не замапился master) |
| `Sleep_apss_Entered`, `_Exited` | QWORD | тики 19.2 МГц из юнитов 2/3 |
| `Sleep_apss_LastMs` | QWORD | `(exited - entered) / 19200`, 0 если отрицательно |

`<имя>` — декодированные 4 символа `stat_type` с обрезанными хвостовыми пробелами
(`ddr ` → `ddr`), только `[A-Za-z0-9_-]`; иначе запись не принимается. Ожидаемо:
`aosd`, `cxsd`, `ddr`.

**Без `ZwFlushKey`** для всех `Sleep_*` (требование ТЗ): свежесть — по `Sleep_T`. Запись
выполняется в work item на PASSIVE, вне спинлоков; `InterlockedCompareExchange` только
гейтит одновременный опрос. Единственное место с `ZwFlushKey` — `GuardSet` (см. §3.5).

При `Sleep_Err != 0` старые `Sleep_<имя>_*` **не перезаписываются** (чтобы не выдать мусор
за новый снимок): обновляются только `Sleep_T`, `Sleep_Err`, `Sleep_Valid=0` и, если удалось,
`Sleep_apss_*`. Поэтому читать счётчики нужно только при `Sleep_Valid=1`; `Sleep_T` говорит,
когда была последняя попытка.

### 3.4. Таймер

`KeSetCoalescableTimer(&Timer, -30 с, 30000, 5000, &Dpc)` — первый снимок сразу в `Start`,
дальше раз в 30 с, допуск 5 с. DPC только захватывает `WorkBusy` и ставит work item:
реестр и MMIO-чтения — на PASSIVE. Таймер не зависит от дисплея и не останавливается при
его гашении; power IRPs драйвер форвардит, не останавливая таймер (root-устройство обычно
остаётся в D0 — **ГИПОТЕЗА**, проверяется по `Sleep_T` в MS). `OneShot=1` — один снимок в
`Start` без таймера (шаг 0).

### 3.5. Guard

Как в `elishtsens`/D4b:

- при старте `Guard=1` пишется **до** первого `MmMapIoSpaceEx`; если `Guard` уже 1 —
  `STATUS_DEVICE_CONFIGURATION_ERROR` (Code 10, `0xC0000182`), устройство не стартует;
- снимается после 3 удачных опросов (`DoPoll == TRUE`: все 3 записи RPM stats стабильны и
  правдоподобны), либо после `OneShot`-снимка, либо при чистом `Stop`;
- `GuardSet` — единственный путь с `ZwFlushKey`, чтобы «1» пережила bugcheck. Это осознанно:
  без flush Guard может не успеть на диск, и защита от цикла падений ослабнет; счётчики при
  этом по-прежнему пишутся без flush.

Сброс после аварии: `Guard=0` в ключе службы + `pnputil /restart-device`.

### 3.6. Порядок Stop (D4b)

`Started=FALSE` → `KeCancelTimer` → `KeFlushQueuedDpcs` → ожидание `WorkBusy==0` (шаг 20 мс) →
`UnmapIo(Rpm/Master/Ctl)` → `GuardSet(0)` → `ZwClose(RegKey)`. DPC сначала делает
`InterlockedCompareExchange(WorkBusy,1,0)`, потом проверяет `Started`; `PollWork` проверяет
`Started` перед чтением и всегда сбрасывает `WorkBusy`. Это исключает use-after-unmap из D4b.

---

## 4. Что означает каждая величина

- `count` — сколько раз AOP входил в режим с этим именем с момента загрузки. Рост между
  снимками = режим наступал.
- `accumulated` — суммарное время в режиме в тиках 19.2 МГц. `AccMs` — то же в мс.
- `last_entered` / `last_exited` — метки последнего входа/выхода (тики 19.2 МГц). `LastMs` —
  длительность последнего пребывания.
- `cxsd` — **ГИПОТЕЗА:** CX collapse/shutdown; рост `Count` = CX гасился.
- `aosd` — **ГИПОТЕЗА:** AOSS deep sleep (включает XO shutdown); рост = железо уходило глубже.
- `ddr` — **ГИПОТЕЗА:** DDR-режим/self-refresh.
- `Sleep_apss_Valid` — **ФАКТ по коду:** `valid` юнитов 2/3; 0 = APSS не выполнял cx-off
  sequence (`rpmh_master_stat.c:220-226`). 1 = выполнял; `Sleep_apss_LastMs` — длительность
  последнего power-down.
- `Sleep_Err` — только чтение RPM stats; `Sleep_apss_Err` — отдельно master.

Трактовка (из `answer-sleep-plan.md:210-215`):

| `cxsd` | `aosd` | `DRIPS` | Вывод |
|---|---|---|---|
| 0 | 0 | 0 | аппаратного сна не было; блокер — дисплей/ICB/PEP |
| >0 | 0 | 0/… | CX коллапсил, AOSS/XO — нет; смотреть XO, ARC, load_state |
| >0 | >0 | 0 | железо спало, ОС/PEP не учитывает; смотреть DRIPS-регистрацию/ETW |
| >0 | >0 | >0 | успех; проверять wake и расход |

---

## 5. Коды ошибок

| Код | Где | Значение |
|---|---|---|
| `0x00000000` | `Sleep_Err`, `Sleep_apss_Err` | успех |
| `0xE0000001` | `Sleep_Err` | не замапилась control-страница `0xC3F0000` |
| `0xE0000002` | `Sleep_Err` | offset `0xC3F0004` > `0x100000` / не кратен 4; RPM-блок не читался (0 допустим, база `0xC300000`) |
| `0xE0000003` | `Sleep_Err` | не замапился `0xC300000 + offset` |
| `0xE0000004` | `Sleep_Err` | запись нестабильна / имя не ASCII / дубликат / all-ones |
| `0xE0000005` | `Sleep_apss_Err` | не замапился `0xB221200` (RPM-записи могут быть валидны) |

Это **наши** коды, не NTSTATUS. `Sleep_Err=0` и `Sleep_Valid=1` — снимок RPM stats удачен;
`Sleep_apss_Valid=0` при `Sleep_apss_Err=0` — не ошибка, а отсутствие cx-off.

---

## 6. Сборка

`build.sh` — копия рецепта `d4-tsens` (clang-cl + lld-link, ARM64, WDM, `/GS-`, `/NODEFAULTLIB`,
`ntoskrnl.lib` + `hal.lib`), с автопоиском WDK/SDK:

- `WROOT=$HOME/winsdk`, иначе `/mnt/c/elish-pc/data/share/winsdk`;
- `WDK=$WROOT/microsoft.windows.wdk.arm64.10.0.28000.2526/c`;
- `SDK=$WROOT/microsoft.windows.sdk.cpp.10.0.28000.2957/c`;
- `V=10.0.28000.0`; можно переопределить `WROOT/WDK/SDK/V/OUT`.

В `C:\elish-pc\data\share\winsdk` сейчас лежат только `.nupkg`
(`microsoft.windows.wdk.arm64...nupkg`, `microsoft.windows.sdk.cpp...nupkg`), а `build.sh`
ищет **распакованные** каталоги `.../c/Include/10.0.28000.0/...`. Если их нет, скрипт
завершится с `ERROR: not found: ...` — нужно распаковать пакеты (координатор) или указать
`WDK`/`SDK` на уже распакованные (в d4-tsens это `~/winsdk`).

Точная команда (WSL Ubuntu, как в d4-tsens):

```bash
wsl bash /mnt/c/elish-pc/work/dev/aoss-stats/build.sh
```

Ожидаемый результат: `out/elishsleepst.unsigned.sys` (ARM64, PE machine `0xAA64`), без подписи.
Подпись/каталог — координатор. В `build.sh` нет `osslsigncode` (запрещён).

**Почему не собрано здесь:** любой вызов PowerShell в этой сессии падает до запуска команды:

```
Error: SetNamedSecurityInfoW failed (Win32 5): grantWrite(C:\elish-pc\work\dev\aoss-stats)
```

Это DSH не может выдать себе write-grant на корень workspace (Win32 5 = access denied);
подтверждено и субагентом. `write`/`read` работают, `pwsh` — нет, поэтому `clang`/`lld-link`
запустить невозможно. По ТЗ п.6 в этом случае оставляем готовый `build.sh` и точную команду;
собирает координатор. Хэши файлов не считались по той же причине.

**Что проверить при первой сборке:** предупреждения clang из заголовков WDK (как в d4-tsens);
в `elishsleepst.c` предупреждений быть не должно. Если `KeSetCoalescableTimer` не объявлен —
проверить `NTDDI_VERSION` (в `build.sh` `0x0A000010`) и `#include <ntddk.h>`. Импорты должны
быть только из `ntoskrnl.exe` (`MmMapIoSpaceEx`, `MmUnmapIoSpace`,
`ZwOpenKey/ZwQueryValueKey/ZwSetValueKey/ZwFlushKey/ZwClose`,
`KeQuerySystemTime/KeSetCoalescableTimer/KeCancelTimer/KeFlushQueuedDpcs`, `Io*`, `Ex*`).

---

## 7. План проверки

### 7.1. Под kd — «шаг 0» (обязательно первый запуск)

1. Установить по `INSTALL.md`, **`OneShot=1`**, `Guard=0`. Первый запуск — под kd
   (правило проекта; драйвер read-only, но MMIO этого блока в проекте ещё не читали).
2. После старта устройства:
   ```powershell
   Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst | Format-List Sleep_*
   ```
3. Критерии «не мусор»:
   - `Sleep_Err = 0`, `Sleep_Valid = 1`;
   - `Sleep_RpmOff` кратен 4, ≤ `0x100000`; `0` допустим (тогда база `0xC300000`), но
     проверить, что имена записей — `aosd/cxsd/ddr`, а не мусор;
   - имена — ожидаемо `aosd`, `cxsd`, `ddr` (значения `Sleep_aosd_*` и т.д. существуют); если
     имена другие — это не ошибка драйвера, но повод сверить `stat_type` с AOP;
   - `Count` не `0xFFFFFFFF`; `AccMs`/`LastMs` не огромные (не `2^63`), `Sleep_T` — свежий
     FILETIME;
   - `Sleep_apss_Valid` 0 или 1 (0 — нормально, если APSS ещё не делал cx-off).
4. Если `Sleep_Err = 0xE0000002` — **остановиться**, записать `Sleep_RpmOff`, не подбирать
   адрес наугад: возможно, реальный offset вне `0x100000` или AOP ещё не инициализировал
   блок. Сообщить координатору. `OneShot=1` уже снял Guard, следующая загрузка не
   заблокируется.
5. В kd: `!devnode 0 1` / `!drvobj elishsleepst 7` — устройство стартовало, нет WHEA/0x124;
   в `out.log` нет SError. Регресс остальных драйверов не нужен (новый драйвер ничего не
   перехватывает), но правило «после загрузки» — проверить `Get-Service`.

### 7.2. Без kd — 15 минут Modern Standby

1. `OneShot=0`, `pnputil /restart-device ROOT\ELISHSLEEPST\0000`; дождаться 2–3 снимков
   (`Sleep_T` обновляется раз в 30 с; допуск 5 с).
2. Базовая линия: записать `Sleep_cxsd_Count/AccMs`, `Sleep_aosd_*`, `Sleep_ddr_*`,
   `Sleep_apss_Valid`.
3. Сеть/Defender/обновления off (по плану сна), 15 минут Modern Standby (экран погашен,
   не трогать). Планшет не под kd.
4. Снять те же значения + `powercfg /sleepstudy` / `/systemsleepdiagnostics` (по плану).
5. Критерии:
   - `Sleep_T` растёт каждые ~30 с (±5 с) — таймер жив при погашенном экране;
   - `cxsd_Count` вырос → CX коллапсил; `aosd_Count` вырос → AOSS/XO; `ddr` — по ситуации;
   - `Sleep_apss_Valid` = 1 → APSS выполнял cx-off; `Sleep_apss_LastMs` > 0 (короткий
     переход может дать 0 из-за округления — тогда смотреть сам `Valid`);
   - если `cxsd` не вырос — аппаратного сна не было (или блокер до него); это и есть ответ,
     ради которого строился драйвер.
6. Повторить снимок после выхода из MS: дельта `Count/AccMs` не должна «скакнуть назад»;
   `Sleep_Err=0` на каждом снимке.

### 7.3. Откат

`INSTALL.md`, раздел «Откат»: disable/remove устройство → `elishsleepst_system.cmd uninstall`
от SYSTEM → удалить службу и `.sys` → при Code 10 `Guard=0` + restart.

---

## 8. ФАКТЫ / ГИПОТЕЗЫ / РИСКИ

**ФАКТЫ**

- Адреса и размеры: `live.dts:31448-31464`; offset-регистры `0xC3F0004`/`0xC3F001C`.
- Формат RPM stats: 3 × 32 байта, поля по `rpm_stats.c:48-59`; частота 19.2 МГц
  (`:22`); чтение 3 записей (`:134-188`).
- Master stats: `0xB221200`, шаг 0x14, valid/data_lo/data_hi; APSS = юниты 2/3
  (`rpmh_master_stat.c:25-30,52-58,196-235`).
- `0xB490000` запрещён (`answer-sleep-plan.md:204`); в коде этот адрес не вычисляется и не
  читается (упомянут только в комментарии-предупреждении).
- Драйвер не пишет в MMIO; только `PAGE_READONLY|PAGE_NOCACHE`.
- `ZwFlushKey` есть только в `GuardSet`; счётчики — без flush (ТЗ).
- Таймер coalescable, 30 с, допуск 5 с; `OneShot` — один снимок.

**ГИПОТЕЗЫ**

- `RPM_OFF_MAX = 0x100000` покрывает реальный offset; если нет — `Sleep_Err=2`, значение
  видно в `Sleep_RpmOff`.
- AOP пишет именно `aosd/cxsd/ddr` (имена из AOP-fw/`map-sleep.report.md:113`); при других
  именах драйвер честно даст `Sleep_Err=4`.
- Семантика `aosd/cxsd/ddr` (deep sleep / CX collapse / DDR) — из плана, прямых пояснений
  в ядре нет.
- Чтение этих MMIO-окон безопасно (все accesses — read; в отличие от `0xB490000`).
  Первый живой опыт — под kd.
- 64-битные метки RPM stats — тики 19.2 МГц (`rpm_stats.c:22`). Для APSS master Linux
  печатает `last_entered/last_exited` как raw hex, не пересчитывая; `Sleep_apss_LastMs`
  предполагает те же 19.2 МГц — если единицы другие, смотреть сырые `_Entered/_Exited`.
  Двойное чтение записи защищает от порванного снимка, но не от гонки с AOP
  (диагностика, не измерение с точностью до такта).
- Coalescable timer продолжает срабатывать в Modern Standby (с задержкой до допуска);
  если `Sleep_T` встанет — это тоже наблюдение (система/таймер ушли глубже).

**РИСКИ**

1. **Неверный offset** → `Sleep_Err=2`, данных нет; лечится только уточнением offset, не
   подбором. Guard/OneShot не блокируют загрузку.
2. **SError/WHEA при чтении MMIO** — теоретически возможен; минимизация: только известные
   окна, только чтение, первый запуск под kd, `0xB490000` не трогаем.
3. **Master count/accumulated недоступны** из MMIO — не путать с ошибкой; для них нужен
   SMEM/другой блок, это вне объёма.
4. **Реестр без flush** — после жёсткого сброса снимок может быть потерян/устареть;
   `Sleep_T` — единственный маркер свежести.
5. **Guard** — при `OneShot=0` и постоянной ошибке данных останется 1; сброс вручную.
6. **Подпись/установка** не проверены; `.sys` не собран в этой песочнице.

---

## 9. Что не сделано (вне объёма)

- DDR-stats (`ddr_stats.c`): не мапится, только `Sleep_DdrOff` для справки.
- IOCTL: по ТЗ не обязателен; интерфейс — реестр, «по запросу» — `OneShot`/restart.
- SMEM master stats других подсистем (MPSS/ADSP/CDSP/SLPI/GPU/DISPLAY, smem id 605-613) —
  нужен SMEM-base, отдельная задача.
- Подпись `.sys`/`.cat`, установка на планшет, прогон под kd и 15-минутный MS — координатор.
- Сборка: см. §6 (песочница не запускает pwsh). Хэши не считались.

---

## 10. Быстрая сводка

- Драйвер `elishsleepst` (WDM, ARM64, root `ROOT\ELISHSLEEPST`, demand-start), только чтение.
- Читает `0xC3F0004`/`0xC3F001C`, блок `0xC300000+offset` (3×32 байта, `aosd/cxsd/ddr`) и
  APSS master `0xB221200` (юниты 2/3).
- Раз в 30 с (coalescable, допуск 5 с) пишет `Sleep_<имя>_Count/_AccMs/_LastMs/_Entered/
  _Exited/_Type`, `Sleep_apss_*`, `Sleep_T`, `Sleep_Err`, `Sleep_Valid`; без flush.
- Guard как в `elishtsens`; `OneShot=1` — шаг 0; `0xB490000` не трогается.
- Сборка: `wsl bash /mnt/c/elish-pc/work/dev/aoss-stats/build.sh` (координатор; здесь pwsh
  заблокирован ошибкой DSH `grantWrite`).
