# chg-ctl5: исправление G10 / Guard / Stop и отчёт по вердикту chg-ctl4

**База:** `C:\elish-pc\work\dev\chg-ctl4\src\elishbat.c` (1262 строки).
**Результат:** `C:\elish-pc\work\dev\chg-ctl5\src\elishbat.c` (1331 строка).
**Задание:** `C:\elish-pc\work\deepseek\task-dev-chg-ctl5.txt`; вердикт —
`C:\elish-pc\work\deepseek\answer-verify-chg-ctl4.md` (разделы 4 и 6).
**Подпись, установка, ssh/adb/fastboot/kd, secrets, `C:\kd` не использовались.**
Оригиналы `chg-ctl4/`, `data/`, `docs/` не изменялись; запись — только в
`C:\elish-pc\work\dev\chg-ctl5`.

---

## 0. Статус сборки

### 0.1. WSL в этой сессии недоступен

`wsl.exe -l -v` и `wsl.exe --status` возвращают `Wsl/E_ACCESSDENIED` ещё до запуска
дистрибутива. Git Bash падает с `couldn't create signal pipe, Win32 error 5`
(вероятно, ограничение песочницы на named pipes). Поэтому собрать через
`build-chgctl5.sh` в WSL в этой сессии было нельзя. Это не ошибка скрипта и не ошибка
исходника.

Чтобы не оставлять задачу без проверки компиляции, сборка выполнена **нативно на Windows**
тем же набором флагов, что и `build-chgctl5.sh`:

- `clang 21.1.5` (`C:\Program Files\LLVM\bin\clang.exe`);
- `LLD 21.1.5` (`C:\Program Files\LLVM\bin\lld-link.exe`);
- WDK ARM64 10.0.28000.2526 и SDK cpp 10.0.28000.2957 — из
  `C:\elish-pc\data\share\winsdk\*.nupkg`, нужные `Include`/`Lib` распакованы в
  `C:\elish-pc\work\dev\chg-ctl5\.toolchain` (вне `out/`, в отчётный патч не входит);
- команда и флаги — те же, что в `src\build-chgctl5.sh:20-28`.

Скрипт `src\build-chgctl5.ps1` — вспомогательный native-fallback: он распаковывает
нужные части nupkg (если `.toolchain` ещё нет), компилирует, линкует и пишет
`build.log`/`sha1`. Канонический WSL-скрипт остаётся `src\build-chgctl5.sh`; при
необходимости координатор может пересобрать им в WSL (байты могут отличаться из-за
версии clang/времени линковки, исходник и флаги те же).

### 0.2. Результат сборки

| Проверка | Значение |
|---|---|
| `out\elishbat-chgctl5.unsigned.sys` | **26 624** байт |
| `out\elishbat-chgctl5.map` | 17 788 байт |
| `out\elishbat.obj` | 36 885 байт |
| `out\build.log` | 6 743 байта, **15 warnings, 0 errors** |
| warnings | только заголовки WDK (`ntddk.h`, `wdm.h`, `arm64_neon.h`); из `elishbat.c` — 0 |
| PE | `COFF-ARM64`, `Machine=0xAA64`, `Subsystem=NATIVE (0x1)` |
| импорт | `ntoskrnl.exe`, `HAL.dll`, `BATTC.SYS` |
| sha1 `.sys` | `7f8f950e7d8c082346875587b17c94453e2b32e4` |
| sha1 `elishbat.c` | `3e7ea936292d8d2d1029bc2d4cea2c564d41eb73` |

`out\sha1`:

```
7f8f950e7d8c082346875587b17c94453e2b32e4  ../out/elishbat-chgctl5.unsigned.sys
3e7ea936292d8d2d1029bc2d4cea2c564d41eb73  elishbat.c
```

Размер вырос с 24 064 (chg-ctl4) до 26 624 байт: добавлены `KMUTEX`/`HwLock`,
restore-блок до early-return, обработка `ChgCtlErr=4/5` и перенос снятия Guard в PnP.
Это ожидаемо; ошибок линковки нет.

---

## 1. Что исправлено (строго по пунктам задания)

### 1.1. Пункт 1: G10 и state 4

**Было (ФАКТ, `ctl4:816-819`):**

```c
if (E->ChgCtlErr != CHG_ERR_NONE) { SetIclSafe(E); return; }
```

Этот `return` стоит **до** restore `0x1042=1` (`ctl4:858-870`). Сценарий: был
`TEMP_STOP` (`ChgEnOff=1`, `TempState=2`), затем `ChgCtlErr=1/2`; температура
вернулась в норму (`TempSt=0/1`, `PrevTemp=2`). Код делал `SetIclSafe()` и выходил,
не возвращая `0x1042=1`. Заряд оставался выключенным до перезагрузки/`ChgTempCtl=0`.

**Стало (ФАКТ, `ctl5:852-867`):**

```c
/* сюда дошли, значит TEMP_STOP сейчас НЕ активен (TempSt 0/1) */
if (PrevTemp == 2 || E->ChgEnOff) {
    if (ChgRestore(E)) {
        E->ChgEnOff = FALSE;
        E->ChgCtlState = (E->ChgCtlErr == CHG_ERR_NONE) ? 0 : 2;
    } else {
        E->ChgEnOff = TRUE;
        E->ChgCtlState = 4;
        if (E->ChgCtlErr != CHG_ERR_NONE) SetIclSafe(E);
        return;
    }
}
```

Ключевое:

1. restore `0x1042=1` теперь выполняется **до** early-return по `ChgCtlErr`
   (`ctl5:869-876`), а не после него.
2. Если `TEMP_STOP` **сейчас** активен (`TempSt==2`), код по-прежнему уходит в ветку
   `ctl5:834-851`: пишет/подтверждает `0x1042=0`, ставит `state=3` (подтверждено) или
   `4` (не подтверждено) и делает `SetIclSafe`. То есть пока стоп активен, `0` сохраняется
   даже при `ChgCtlErr=1/2` — безопасность важнее.
3. Если стоп был активен до ошибки, но температура уже вернулась — это **выход** из
   `TEMP_STOP`; здесь restore `1` разрешён и обязателен. Иначе критический сценарий
   вердикта не исправляется.
4. При ошибке и успешном restore ставится `state=2` (ошибка остаётся видна), а не `0`;
   при неудаче — `state=4`, `ChgEnOff=1`, повтор на следующем проходе.

**State 4 (ФАКТ, `ctl5:805-809`):**

```c
if (E->ChgCtlState == 4 && !E->ChgEnOff && E->TempState != 2 && TempSt != 2)
    E->ChgCtlState = (E->ChgCtlErr == CHG_ERR_NONE) ? 0 : 2;
```

`state 4` теперь означает только «требуемый стоп/restore не применён». Если стоп больше
не нужен и restore не требуется (`ChgEnOff=0`), `4` не залипает. Если restore нужен
(`ChgEnOff=1`), `4` снимается только после подтверждённого restore.

**Ветка `ChgTempCtl=0`** (`ctl5:778-797`) не менялась по смыслу: restore `1` там уже был
до early-return по ошибке; при неудаче — `ChgEnOff=1`, `state=4`, повтор.

### 1.2. Пункт 2: Guard после неудачного Start

**Было (ФАКТ, `ctl4:1042,1067-1068,1072`):** `Start` делал `GuardSet(1)`, затем на
`STATUS_DEVICE_BUSY` (живой `Ref`/`WorkBusy` или таймаут `HwQuiesce`) возвращался, **не**
вызывая `GuardSet(0)`. После перезагрузки `StopFailed` уже нет, `GuardGet()==1` — и
`Start` отказывал (`ctl4:1040`), пока вручную не поправить реестр.

**Стало (ФАКТ, `ctl5:1113-1119` и `ctl5:1123-1128`):**

```c
if ((E->Ref & REF_MASK) || E->WorkBusy) {
    E->StopFailed = TRUE;
    GuardSet(0);
    return STATUS_DEVICE_BUSY;
}
...
if (!HwQuiesce(E, 5000)) {
    E->StopFailed = TRUE;
    GuardSet(0);
    return STATUS_DEVICE_BUSY;
}
```

Ранний выход `Stop` (`ctl5:1183`) больше не является отдельной проблемой: `Stop` вообще
не трогает Guard, а `DispPnp` вызывает `GuardSet(0)` после `Stop` на путях
`IRP_MN_STOP_DEVICE`, `IRP_MN_SURPRISE_REMOVAL` и `IRP_MN_REMOVE_DEVICE`
(`ctl5:1248-1254`, `ctl5:1256-1259`). Поэтому ранний выход тоже покрыт.

**Сознательное исключение:** если `Guard==1` **на входе** в `Start` и `StopFailed==FALSE`
(`ctl5:1082-1087`), драйвер по-прежнему отказывает. Это защита от crash-loop после
реального bugcheck, а не «Guard, оставленный этим Start». Сброс — вручную
(`reg add ... /v Guard /d 0`), как в `docs/RUNBOOK.md`.

### 1.3. Пункт 3: Stop без `Zw*`

**Было (ФАКТ, `ctl4:1144`):** `Stop` вызывал `GuardSet(0)`, а `GuardSet` —
`ZwOpenKey`/`ZwSetValueKey`/`ZwClose` (`ctl4:143-155`). То есть на пути `Stop` были
`Zw*` и потенциально блокирующая запись в реестр.

**Стало (ФАКТ, `ctl5:1181-1207`):**

- в `Stop` **нет** `GuardSet` и вообще нет прямых `Zw*`;
- `REF_STOP` ставится **до** ожиданий (`ctl5:1187`), чтобы новые входы в железо
  запрещались сразу; work item, ещё не вошедший в `HwEnter`, сам сбросит `WorkBusy`;
- `WaitWorkBusy(5000)` → `HwQuiesce(5000)` → `BatteryClassUnload` → `HwFree`;
- при таймауте — `FALSE`, без `BatteryClassUnload`/`HwFree`/unmap;
- `GuardSet(0)` делает `DispPnp` после возврата `Stop` (`ctl5:1253`, `ctl5:1258`),
  на `PASSIVE_LEVEL`. Это единственный оставшийся `Zw*` на PnP-пути остановки: он вне
  `Stop`, без `ZwFlushKey`; `ZwSetValueKey` теоретически может блокироваться, но
  критическая секция `Stop` от него свободна.

**Безтаймаутные вызовы, которые остались (ФАКТ):**

| Вызов | Где | Почему не убран |
|---|---|---|
| `KeFlushQueuedDpcs()` | `ctl5:1191` | нужен, чтобы DPC не поставил work item после проверки `WorkBusy`; сам DPC короткий (`Started` + `IoQueueWorkItem`) |
| `BatteryClassUnload()` | `ctl5:1203` | внешний вызов battery class; таймаута нет, но порядок «сначала quiesce, потом unload» сохраняет безопасность |
| `MmUnmapIoSpace()` (в `HwFree`) | `ctl5:1066-1075` | внешний вызов; вызывается только после `HwQuiesce`, при таймауте не вызывается |

Снижение риска: `REF_STOP` до ожиданий, ограниченные 5 с + 5 с, отказ от unmap/free при
таймауте, перенос `GuardSet(0)` в PnP. Если `Stop` зависнет внутри одного из этих трёх
вызовов, PnP не дойдёт до `GuardSet(0)` — `Guard` останется в том состоянии, в котором
был (1, если `Stop` случился до трёх удачных опросов; иначе 0). То есть crash-loop
защита для настоящего зависания сохраняется, если `Guard` ещё не был снят. Если `Stop`
вернул `FALSE` по таймауту, `Guard` снимается: это не crash-loop, а занятость.

### 1.4. Пункт 4: тепловой стоп при `ChgCtlErr=4/5`

**Было (ФАКТ, `ctl4:734`):** при `CHG_ERR_NOMAP`/`CHG_ERR_NOOWNER` `ChgControl`
выходил сразу, до `TempCheck`. Температура не оценивалась, `ChgCtlState` оставался
`0`, хотя запись `0x1042=0` невозможна.

**Стало (ФАКТ, `ctl5:764-772`):**

```c
if (E->ChgCtlErr == CHG_ERR_NOMAP || E->ChgCtlErr == CHG_ERR_NOOWNER) {
    if (E->ChgTempCtl) {
        (VOID)TempCheck(E, &LimitIcl);          /* только чтение, без записей */
        E->ChgCtlState = (E->TempState == 2 || E->ChgEnOff) ? 4 : 2;
    } else {
        E->ChgCtlState = E->ChgEnOff ? 4 : 2;
    }
    return;
}
```

- Ничего не пишем: ни `0x1042`, ни `0x1370`, ни `0x1643`.
- Если температура плохая/стоп или restore требуется — `state=4` («не применено»);
  если просто нет RW-окна и ничего не висит — `state=2` («управление недоступно»).
- Pet не пишется: условие `ChgCtlErr==0` в `PollWork` (`ctl5:950`) не выполнено.
  Последняя защита — аппаратный BARK; по комментарию chg-ctl4 (`ctl4:645-648`) при
  `0x1653 bark=3` это ~128 с. **ГИПОТЕЗА/по документу**, отдельно на железе не
  проверялось.
- Риск: если RW-окна нет, а температура уже плохая, драйвер **не может** принудительно
  выключить заряд. Это осознанно: лучше ничего не писать, чем писать в неизвестное окно.
  Отражено в state 4 и в разделе 6.

### 1.5. Пункт 5: длинный busy-poll под fast mutex

**Было (ФАКТ, `ctl4:87,397,551,903,1158`):** `E->Lock` — `FAST_MUTEX`; под ним
выполнялись длинные bit-bang I2C (`Refresh`) и до 27 SPMI-чтений (`ChgDumpPass`), а
также весь `ChgControl`.

**Стало (ФАКТ):**

- `E->Lock` — `KMUTEX` (`ctl5:98`), инициализация `KeInitializeMutex` (`ctl5:1219`);
- `HwLock`/`HwUnlock` (`ctl5:235-247`) — `KeWaitForSingleObject`/`KeReleaseMutex`;
- ожидание ограничено `HW_LOCK_TIMEOUT_MS=2000` (`ctl5:37`, `ctl5:241-246`):
  при таймауте `Refresh` делает `HwLeave` и выходит, `ChgDumpPass`/`PollWork`
  пропускают проход, а не блокируются навсегда;
- заменены все три места: `Refresh` (`ctl5:424/432`), `ChgDumpPass` (`ctl5:578/589`),
  `PollWork`/`ChgControl` (`ctl5:946/951`).

Что это даёт и чего не даёт:

- длинный I2C/SPMI **по-прежнему сериализован** (это нужно для корректности SPMI), но
  ожидание мьютекса теперь пассивное, без busy-wait/APC-spin fast mutex, и ограничено
  2 с;
- при таймауте проход пропускается: battery-callback не встаёт навсегда, следующий
  `PollWork` повторит; это может дать один пропущенный цикл управления/диагностики;
- `Stop` этот мьютекс не берёт, поэтому зависший опрос не блокирует `Stop` (он ждёт
  `Ref`/`WorkBusy` с таймаутами);
- **требование:** все вызывающие `Refresh`/`ChgDumpPass`/`ChgControl` должны быть на
  `PASSIVE_LEVEL`. В текущем коде это `Start` (`ctl5:1137`), `PollWork`
  (`ctl5:936`), battery-callback'и `QueryTag`/`QueryInformation`/`QueryStatus`
  (`ctl5:469/489/528`). Battery miniclass вызывает их на PASSIVE; это надо подтвердить
  под kd (см. план). Если появится вызов с DISPATCH_LEVEL, `KeWaitForSingleObject` на
  `KMUTEX` приведёт к bugcheck — это новая цена решения.
- Безусловное чтение `0x2A` (`ctl4:382`, `ctl5:409`) не менялось: оно нужно для
  `TempBad`; теперь оно под пассивным мьютексом, а не под fast mutex.

### 1.6. Пункт 6: REPORT.md

Этот файл заменяет `chg-ctl4/REPORT.md` для chg-ctl5. Убраны утверждения, противоречащие
коду:

- «Guard снимается в Stop» — теперь снимается в `DispPnp`, а не в `Stop`;
- «ожидания ограничены ~10 с» — ограничены только `WorkBusy`/`Ref`; три внешних вызова
  в `Stop` по-прежнему без таймаута (см. 1.3);
- «restore после ошибки» — теперь действительно выполняется до early-return, а не
  только описан.

Раздел 0 обновлён: артефакты есть, сборка проверена (нативно; WSL недоступен).

---

## 2. Таблица состояний `ChgCtlState`

| Значение | Смысл | Когда выставляется (ФАКТ) |
|---|---|---|
| `0` | IDLE | нет ошибки, нет активного управления/стопа; restore подтверждён или кабель только что отключён (переход `LastPlugin`) (`ctl5:887`, `ctl5:783`, `ctl5:860`) |
| `1` | ACTIVE | `ChgCtlErr==0`, ICL применён/не требуется, стоп не активен (`ctl5:924`) |
| `2` | ERROR | `ChgCtlErr!=0` (1/2/4/5), нет неприменённого стопа/restore; управление остановлено (`ctl5:829`, `ctl5:860`, `ctl5:873`, `ctl5:767/769`) |
| `3` | TEMP_STOP | `0x1042=0` подтверждён чтением (`ChgEnOff=1`); может быть и при `ChgCtlErr!=0` (`ctl5:823`, `ctl5:849`) |
| `4` | NOT_APPLIED | требуется `0x1042=0` или `=1`, но запись/read-back не подтверждены; или `ChgCtlErr=4/5` не даёт записать; повтор на следующем проходе (`ctl5:863`, `ctl5:823`, `ctl5:849`, `ctl5:767/769`) |

### 2.1. Матрица G10 (после ошибки `ChgCtlErr!=0`)

| Условие | `0x1042` | ICL | state | Где |
|---|---|---|---|---|
| `TempSt==2` (TEMP_STOP сейчас) | `0`, повторять/подтверждать | `0x0A` через `SetIclSafe` | `3`/`4` | `ctl5:834-851` |
| `TempSt==TEMP_ERR` + (`TempState==2` или `ChgEnOff`) | `0`, повторять/подтверждать | `0x0A` | `3`/`4` | `ctl5:810-825` |
| `TempSt==TEMP_ERR`, стопа нет | `0x1042` не пишем | `0x0A` | `2` (при ошибке) | `ctl5:826-832` |
| `TempSt 0/1`, был `TEMP_STOP`/`ChgEnOff`, ошибка | restore `1` (разрешён) | `0x0A` | `2` при успехе, `4` при неудаче | `ctl5:852-867` |
| `TempSt 0/1`, стопа нет, ошибка | `0x1042` не пишем | `0x0A` | `2` | `ctl5:869-876` |
| `ChgCtlErr=4/5` | **ничего** | **ничего** | `4` если стоп/restore нужен, иначе `2` | `ctl5:764-772` |

**Правило словами:** пока `TEMP_STOP` активен, `0x1042=0` сохраняется и повторяется
даже после ошибки. Как только стоп снят температурой, restore `1` разрешён — это
единственная «обычная» запись после ошибки, кроме `ICL=0x0A` и аварийного `0`.
Остальные записи (тип/ICL по типу, pet) после ошибки не выполняются.

---

## 3. Diff chg-ctl4 → chg-ctl5 по пунктам

Ссылки `ctl4:` — по `chg-ctl4\src\elishbat.c`; `ctl5:` — по текущему
`chg-ctl5\src\elishbat.c`. Полный unified diff — `chg-ctl4-to-chg-ctl5.diff`
(354 строки, 23 193 байта); diff скрипта — `build-chgctl4-to-chgctl5.diff`.

| П. | chg-ctl4 (было) | chg-ctl5 (стало) | Суть |
|---|---|---|---|
| **1a** | `ctl4:816-819` early-return по `ChgCtlErr` до restore; `ctl4:858-870` restore после | `ctl5:852-867` restore до early-return; `ctl5:869-876` early-return | G10: после ошибки заряд возвращается, если `TEMP_STOP` уже не активен |
| **1b** | `ctl4:767-773` state 4 сбрасывался только при `!ChgEnOff && PrevTemp!=2` | `ctl5:805-809` сброс при `!ChgEnOff && TempState!=2 && TempSt!=2` | state 4 не залипает, но и не теряется, если restore нужен |
| **1c** | `ctl4:823-828` при `TEMP_ERR` без стопа состояние не менялось | `ctl5:826-832` при ошибке ставится `state=2` | state отражает ошибку управления |
| **1d** | `ctl4:855-871` restore в конце, после early-return | `ctl5:852-867` restore в начале; `ctl5:912-918` только ограничение ICL | Один restore-блок вместо двух; G10 закрыт |
| **2a** | `ctl4:1067-1068` `STATUS_DEVICE_BUSY` без `GuardSet(0)` | `ctl5:1113-1119` `GuardSet(0)` перед возвратом | Неудачный Start не оставляет Guard=1 |
| **2b** | `ctl4:1072` таймаут `HwQuiesce` без `GuardSet(0)` | `ctl5:1123-1128` `GuardSet(0)` | То же для cleanup-ветки |
| **2c** | `ctl4:1126` ранний выход Stop не снимал Guard | `ctl5:1183` ранний выход; `ctl5:1253/1258` Guard снимает PnP | Ранний выход покрыт |
| **3a** | `ctl4:1144` `GuardSet(0)` в Stop → `Zw*` | `ctl5:1181-1207` в Stop нет `GuardSet`/`Zw*`; `ctl5:1253/1258` Guard в PnP | Нет `Zw*` на пути Stop |
| **3b** | `ctl4:1127-1129` `Started=0`, cancel timer, flush; `REF_STOP` только при таймауте | `ctl5:1184-1191` `Started=0`, `REF_STOP` сразу, cancel, flush | Новые входы запрещены до ожиданий |
| **3c** | `ctl4:1130-1146` ожидания и unload/free | `ctl5:1192-1206` те же 5+5 с, unload/free только после quiesce | Поведение нормального пути сохранено; риск описан |
| **4** | `ctl4:734` early-return при 4/5 без температуры | `ctl5:764-772` `TempCheck` только на чтение, `state=4/2`, без записей/pet | Тепловой риск отражён, но записать 0 нельзя |
| **5a** | `ctl4:87` `FAST_MUTEX` | `ctl5:98` `KMUTEX`; таймаут 2 с (`ctl5:37,241-246`) | Длинный I2C/SPMI не под fast mutex и не блокирует навсегда |
| **5b** | `ctl4:397/405,551/562,903/908` `ExAcquire/ReleaseFastMutex` | `ctl5:424/432,578/589,946/951` `HwLock/HwUnlock`; helper `ctl5:235-247`; init `ctl5:1219` | Пассивное ожидание вместо fast-mutex |
| **6** | `chg-ctl4/REPORT.md` | этот `REPORT.md` | Убраны противоречия, обновлён раздел 0 |
| **Сборка** | `build-chgctl4.sh` | `build-chgctl5.sh` (`:27` выход, `:30` sha1) | Имена `chgctl5`; флаги те же |

### 3.1. Ключевой фрагмент G10

```diff
-    if (E->ChgCtlErr != CHG_ERR_NONE) { SetIclSafe(E); return; }
+    if (PrevTemp == 2 || E->ChgEnOff) {
+        if (ChgRestore(E)) {
+            E->ChgEnOff = FALSE;
+            E->ChgCtlState = (E->ChgCtlErr == CHG_ERR_NONE) ? 0 : 2;
+        } else {
+            E->ChgEnOff = TRUE;
+            E->ChgCtlState = 4;
+            if (E->ChgCtlErr != CHG_ERR_NONE) SetIclSafe(E);
+            return;
+        }
+    }
+    if (E->ChgCtlErr != CHG_ERR_NONE) {
+        E->ChgCtlState = 2;
+        SetIclSafe(E);
+        return;
+    }
```

### 3.2. Ключевой фрагмент Stop

```diff
-    GuardSet(0);
+    /* GuardSet(0) сюда НЕ входит: его делает DispPnp после возврата Stop */
```

и в `DispPnp`:

```diff
     case IRP_MN_STOP_DEVICE:
         Stop(E);
+        GuardSet(0);
         Irp->IoStatus.Status = STATUS_SUCCESS;
         break;
     case IRP_MN_REMOVE_DEVICE:
-        if (!Stop(E)) {
+        Freed = Stop(E);
+        GuardSet(0);
+        if (!Freed) {
```

---

## 4. Полный diff

Файлы:

- `chg-ctl4-to-chg-ctl5.diff` — `elishbat.c`, 354 строки;
- `build-chgctl4-to-chgctl5.diff` — `build-chgctl4.sh` → `build-chgctl5.sh`.

Команда для повторной генерации:

```powershell
git -c core.autocrlf=false -C C:\elish-pc\work\dev diff --no-index --no-color -- `
  chg-ctl4/src/elishbat.c chg-ctl5/src/elishbat.c
```

---

## 5. План проверки под kd

> Ничего из этого в текущей сессии не выполнялось: устройство, подпись, kd и `C:\kd`
> запрещены заданием. План — для координатора, после подписи/установки и с запущенным kd
> (см. `docs/RUNBOOK.md`). Одна правка — одна загрузка; перед тестами — бэкап ключа
> `HKLM\SYSTEM\CurrentControlSet\Services\elishbat` и исходных `ChgCtl/ChgTempCtl/
> ChgIclMax/ChgIclForce/ChgTempTestOffset`.

### 5.1. G10: restore после `TEMP_STOP` + ошибка (главный тест)

1. `ChgCtl=1`, `ChgTempCtl=1`, `ChgTempTestOffset=0`, reboot. Дождаться
   `ChgCtlState=1`, `ChgCtlErr=0`.
2. Поднять `ChgTempTestOffset` так, чтобы получить `TEMP_STOP` (например,
   `470 - (Tmax_факт - 2731) + 5`). Ожидается: `0x1042=0`, `ChgEnOff=1`,
   `ChgCtlState=3`, ICL `0x0A`.
3. В тестовой сборке/под kd выставить `ChgCtlErr=2` (инъекция ошибки `SetIcl`/read-back;
   в release-сборке — временно, только на тестовой загрузке).
4. Убрать offset (температура в норме). Ожидается: restore `0x1042=1`, `ChgEnOff=0`,
   ICL `0x0A`, `ChgCtlState=2` (ошибка видна), заряд пошёл. **Не** `0/3/4` и не
   «выключен до перезагрузки».
5. Повторить, но оставить температуру высокой (`TempSt==2`). Ожидается: `0x1042=0`
   сохраняется, `ChgCtlState=3`, `ChgCtlErr` остаётся 2, заряд выключен.
6. Инъекция отказа `ChgRestore` (read-back не подтверждает 1): ожидается `state=4`,
   `ChgEnOff=1`, повтор на следующем проходе; после снятия инъекции — restore и `state=2`.

### 5.2. Guard: неудачный Start/restart

1. `ChgCtl=1`, `ChgTempCtl=0`, reboot, дождаться `ChgCtlState=1`.
2. Сделать restart в первые 45 с (`GoodPolls<3`): ожидается `Guard=0` после Stop,
   следующий Start проходит.
3. Инъекция долгого `PollWork` (задержка 15–20 с в `Refresh`/`ReadCell`, breakpoint с
   ручным продолжением). Сделать restart: ожидается `STATUS_DEVICE_BUSY`, `Guard=0`
   (снят в Start), `StopFailed=1`; после отпускания work item повторный restart
   проходит.
4. Проверить реестр: после неудачного Start `Guard` не остаётся `1`; после реального
   bugcheck/перезагрузки `Guard=1` по-прежнему блокирует (это ожидаемо).
5. Ранний Stop до `GoodPolls=3`: `Guard=0`, Start проходит.

### 5.3. Stop: таймаут и отсутствие `Zw*`

1. Под kd поставить breakpoint на `elishbat!Stop`, `elishbat!KeFlushQueuedDpcs`
   (или на `BatteryClassUnload`/`HwFree`), проверить порядок: `REF_STOP` → cancel timer
   → flush → `WaitWorkBusy` → `HwQuiesce` → unload → unmap.
2. Инъекция задержки в `PollWork` 15–20 с; restart. Ожидается: `Stop` возвращает FALSE
   примерно через 5–10 с, **не** размапливает IO, не удаляет device; система жива.
3. Проверить, что в `Stop` нет прямых `Zw*`: breakpoint на `ZwOpenKey`/`ZwSetValueKey`
   не должен иметь `elishbat!Stop` в стеке; вызовы из `DispPnp`/`PollWork`/`GuardSet`
   нормальны.
4. Проверить, что `GuardSet(0)` вызывается из `DispPnp` на PASSIVE (kd: `!irql` = 0).
5. Если `Stop` зависнет в `KeFlushQueuedDpcs`/`BatteryClassUnload`/`MmUnmapIoSpace`,
   ожидается зависание PnP; `Guard` не сбрасывается (1, если `Stop` был до трёх удачных
   опросов; иначе 0) — это сохранённая crash-loop защита, а не регрессия.

### 5.4. `ChgCtlErr=4/5` + тепло

1. Тестовая сборка: сделать `SpCore`/`SpObs` NULL или `FindApidOwned` без owner
   (`ChgCtlErr=5/4`), `ChgCtl=1`, `ChgTempCtl=1`.
2. Поднять offset до `TEMP_STOP`. Ожидается: **никаких** записей SPMI, `ChgCtlState=4`,
   `ChgCtlErr=4/5`, pet не пишется; `ChgTempErr` растёт только при сбое чтения I2C, а не
   от самого факта нагрева.
3. Проверить, что аппаратный BARK снимает заряд (по документу ~128 с; **ГИПОТЕЗА**).
4. Убрать offset: `TempState` выходит из стопа, `ChgCtlState=2` (управление недоступно),
   записей нет.
5. Вернуть маппинг: управление восстановится только после следующего `Start`
   (`ChgCtlErr` сбрасывается в `Start`, `ctl5:1133`, а не в `ChgControl`).

### 5.5. KMUTEX / IRQL

1. Под kd поставить breakpoint на `elishbat!HwLock` (если не инлайнится); проверить
   `!irql` = 0 для всех вызывающих: `Start`, `PollWork`, `QueryTag`,
   `QueryInformation`, `QueryStatus`.
2. Нагрузить батарею запросами (`powercfg /batteryreport`, `Get-CimInstance
   Win32_Battery` в цикле) и одновременно сделать restart: не должно быть
   `IRQL_NOT_LESS_OR_EQUAL`, `DRIVER_POWER_STATE_FAILURE`, deadlock.
3. Проверить, что `Refresh`/`ChgDumpPass` по-прежнему сериализованы (два потока не
   входят в I2C одновременно) и что `Stop` не ждёт мьютекс.
4. Инъекция задержки >2 с в `Refresh`/`ChgDumpPass` (под kd или тестовый `KeStall`):
   ожидается пропуск прохода по `HW_LOCK_TIMEOUT_MS`, battery-запросы не виснут,
   следующий `PollWork` повторяет; в идеале — счётчик пропусков (в этой сборке его нет,
   проверять по времени/логу).
5. Если появится вызов `Refresh` с DISPATCH_LEVEL — это дефект: `KMUTEX` требует
   PASSIVE; тогда нужно либо вернуть fast mutex для этого пути, либо вынести вызов.

### 5.6. Регрессия

1. `ChgCtl=0`: read-only baseline; нет записей SPMI, нет `SpWr*`/`cnfg`; батарея
   работает; Stop/Start не зависает.
2. `ChgCtl=1`, `ChgTempCtl=0`: обычный заряд, ICL по типу, pet, `ChgCtlState=1`,
   `ChgCtlErr=0`.
3. `ChgCtlErr=2`, `ChgTempCtl=0`: restore `0x1042=1` + `SetIclSafe`; `state=2`;
   `ChgCtlErr` не сбрасывается.
4. `ChgTempCtl=1`, выход из `TEMP_STOP` без ошибки: restore 1, `state=0/1`,
   `ChgEnOff=0`.
5. `ChgTempTestOffset` при `ChgTempCtl=0` не влияет; при `ChgTempCtl=1` — влияет только
   в `TempCheck`.

---

## 6. Риски и оговорки

1. **Аппаратной проверки не было.** Всё выше — статический разбор + успешная сборка.
   Поведение на реальном PMIC/батарее не подтверждено.
2. **KMUTEX требует PASSIVE.** Если battery miniclass или будущий вызывающий
   `Refresh`/`ChgDumpPass`/`ChgControl` окажется на DISPATCH_LEVEL, `KeWaitForSingleObject`
   на `KMUTEX` даст bugcheck. Текущие пути — PASSIVE; это надо подтвердить под kd
   (5.5).
3. **Длинный I2C/SPMI всё ещё под мьютексом.** Мы убрали fast mutex и ограничили
   ожидание 2 с, но не сделали I/O асинхронным. Если конкретная I2C/SPMI-операция
   зависнет, `Refresh`/`ChgControl` могут держать `KMUTEX` долго; другие проходы
   пропускаются по таймауту, `Stop` его не ждёт (ждёт `Ref` с таймаутом). Лечение самой
   зависшей операции — отдельная задача.
4. **`KeFlushQueuedDpcs`/`BatteryClassUnload`/`MmUnmapIoSpace` без таймаута.**
   `Stop` всё ещё может не вернуться, если зависнет один из них. Это внешние вызовы;
   порядок и нормальный путь не менялись, `REF_STOP` и таймауты `WorkBusy`/`Ref`
   снижают риск. Если `Stop` зависнет, `Guard` не сбрасывается; при `Guard=1` (ранний
   Stop) crash-loop защита сохраняется.
5. **Снятие Guard при `Stop()==FALSE`.** Если `Stop` вернул FALSE по таймауту, PnP
   снимет Guard. Это сделано, чтобы неудачный restart не блокировал следующую загрузку;
   в этой же загрузке `Start` всё равно проверяет `StopFailed`/`Ref`/`WorkBusy`. Если
   таймаут был признаком реальной нестабильности, следующая загрузка попробует снова;
   это осознанный компромисс.
6. **`ChgCtlErr=4/5` + тепло.** Записать `0x1042=0` некуда; драйвер ничего не пишет,
   `state=4`, pet не кормится. Остаётся аппаратный BARK (~128 с по документу) —
   **ГИПОТЕЗА**, не проверено. Если нужен гарантированный тепловой стоп без RW-окна,
   нужен другой канал (GPIO/EC), в этот патч не входит.
7. **`state=2` при 4/5.** Ранее при 4/5 state оставался 0; теперь 2 (или 4, если
   стоп/restore нужен). Потребители журнала должны это учитывать.
8. **`SetIclSafe` read-back.** При «врущем» observer-чтении `0x0A` может писаться
   повторно; `ChgCtlWrites` растёт. Это безопаснее, чем считать `0x0A` применённым;
   не менялось.
9. **`0x2A` читается безусловно** (как в chg-ctl4) и теперь под пассивным мьютексом;
   это часть `TempBad`, отдельно не оптимизировалось.
10. **`SpCore`/`SpObs` маппятся `PAGE_READWRITE` даже при `ChgCtl=0`.** Это оговорка
    вердикта (п.5), в задание chg-ctl5 не входила; не менялось.
11. **Сборка нативная, не WSL.** Байты могут отличаться от WSL-сборки (другая версия
    clang/время). Исходник и флаги те же; `build-chgctl5.sh` готов для WSL. `sha1`
    относится к нативной сборке.
12. **`.toolchain`** — распакованные WDK/SDK внутри каталога задачи; в `out/` и в diff
    не входит. Если каталог удалить, `build-chgctl5.ps1` распакует его заново.

---

## 7. Файлы

| Путь | Что |
|---|---|
| `src\elishbat.c` | исходник chg-ctl5 (1331 строка) |
| `src\build-chgctl5.sh` | канонический WSL-скрипт, выход `out\elishbat-chgctl5.unsigned.sys`, `build.log`, `sha1` |
| `src\build-chgctl5.ps1` | native Windows fallback (clang/lld + WDK/SDK из nupkg), использован в этой сессии |
| `out\elishbat-chgctl5.unsigned.sys` | ARM64 WDM driver, 26 624 байт, sha1 `7f8f950e…` |
| `out\elishbat-chgctl5.map` | map-файл |
| `out\elishbat.obj` | объект |
| `out\build.log` | 15 warnings (WDK), 0 errors, `BUILD OK` |
| `out\sha1` | sha1 `.sys` и исходника |
| `chg-ctl4-to-chg-ctl5.diff` | unified diff исходника, 354 строки |
| `build-chgctl4-to-chgctl5.diff` | diff скрипта сборки |
| `REPORT.md` | этот отчёт |

Оригиналы `chg-ctl4/`, `data/`, `docs/`, `secrets/`, `C:\kd` не изменялись.
