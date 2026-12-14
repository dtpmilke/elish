# chg-ctl4: Stop/Start без зависаний + остаточные дефекты chg-ctl3

**База:** `C:\elish-pc\work\dev\chg-ctl3\src\elishbat.c` (1111 строк).
**Результат:** `C:\elish-pc\work\dev\chg-ctl4\src\elishbat.c` (1262 строки).
**Скрипт сборки:** `src\build-chgctl4.sh` (копия `build-chgctl3.sh`, изменены имена выходов,
добавлены `out\build.log` и `out\sha1`).
**Подпись/установка/ssh/adb/fastboot/kd не выполнялись.**

Задача — ответ на `C:\elish-pc\work\deepseek\answer-verify-chg-ctl3.md`, раздел 2 пп.(4)–(7)
и раздел 3. Ниже — что изменено, почему, и что осталось проверить под kd.

---

## 0. Статус сборки: артефактов нет

Собрать в этой сессии **не удалось**: инструмент `pwsh` падает **до запуска процесса** на
выдаче прав workspace. Ни WSL, ни clang/lld-link не стартуют. Дословно:

```
Error: SetNamedSecurityInfoW failed (Win32 5): grantWrite(C:\elish-pc\work\dev\chg-ctl4)
```

Проверено тремя путями: обычный `pwsh`, `pwsh` в фоне и отдельный субагент — та же ошибка,
всегда до выполнения команды. Это не ошибка `build-chgctl4.sh` и не ошибка исходника.
ACL не чинился: в сессии запрещены approval/эскалация, а `icacls`/skill-скрипт сами требуют
запуска через shell.

Поэтому **нет** `out\elishbat-chgctl4.unsigned.sys`, `.map`, `elishbat.obj`, `build.log`, `sha1`.
Исходник и точная команда готовы; координатору нужно выполнить:

```bash
wsl.exe -e bash -lc 'cd /mnt/c/elish-pc/work/dev/chg-ctl4/src && bash build-chgctl4.sh'
```

Ожидаемые артефакты:

```
C:\elish-pc\work\dev\chg-ctl4\out\elishbat-chgctl4.unsigned.sys
C:\elish-pc\work\dev\chg-ctl4\out\elishbat-chgctl4.map
C:\elish-pc\work\dev\chg-ctl4\out\elishbat.obj
C:\elish-pc\work\dev\chg-ctl4\out\build.log
C:\elish-pc\work\dev\chg-ctl4\out\sha1
```

`build-chgctl4.sh` использует те же `W=~/winsdk/microsoft.windows.wdk.arm64.10.0.28000.2526/c`,
`S=~/winsdk/microsoft.windows.sdk.cpp.10.0.28000.2957/c`, `V=10.0.28000.0` и те же флаги, что
успешная сборка chg-ctl2/chg-ctl3. Если в WSL `~/winsdk` не развёрнут — распаковать
`C:\elish-pc\data\share\winsdk\microsoft.windows.wdk.arm64.10.0.28000.2526.nupkg` и
`...sdk.cpp...nupkg` в `~/winsdk`, не меняя флаги.

**Следствие:** всё ниже — статический разбор; числа warnings, размер `.sys` и sha1 появятся
только после сборки. Если компилятор найдёт ошибку — присылать `out\build.log`, а не править
«на глаз».

---

## 1. Зависание `pnputil /restart-device` (п.1): причина и исправление

### 1.1. Цепочка в chg-ctl3

1. `Start()` вызывает `GuardSet(1)` (`ctl3:949`), а `GuardSet` — `ZwFlushKey` (`ctl3:133`).
   В самом коде уже было признание, что flush зависал: `ctl3:170` — «без `ZwFlushKey`: …
   его `HvWriteLogFile` зависал». То есть **Start мог не вернуться ещё до Stop**.
2. `PollWork()` после 3 удачных опросов вызывает `GuardSet(0)` (`ctl3:828`) — тот же
   `ZwFlushKey`; work item мог застрять в `HvWriteLogFile`.
3. `Stop()` ждёт `WorkBusy` **без таймаута**: `while (E->WorkBusy) KeDelay…` (`ctl3:1000`).
   `WorkBusy` снимается только в самом конце `PollWork` (`ctl3:857`), поэтому любой блок
   внутри `PollWork` (flush, busy-poll I2C/SPMI, `BatteryClassStatusNotify`) — это вечное
   ожидание в `Stop`. Отсюда 90 с и «отваливается Wi-Fi/kd».
4. `Stop()` вызывает `BatteryClassUnload` (`ctl3:1001`) и сразу `HwFree` (`ctl3:1002`),
   а `HwFree` делает `MmUnmapIoSpace` (`ctl3:935-941`). При этом `Refresh` из
   `QueryTag/QueryInformation/QueryStatus` (`ctl3:390,410,449`) мог ещё использовать
   `E->Bus`/`E->SpObs`. Это уже не hang, а use-after-unmap/BSOD.
5. `GuardSet(0)` ставился только после 3 опросов. Если restart случился в первые ~45 с,
   `Guard=1` оставался, и следующий `Start` отказывал (`GuardGet`, `ctl3:948`) — «restart
   не проходит» без ручной правки реестра.

### 1.2. Что сделано в chg-ctl4

| Место | Изменение |
|---|---|
| `GuardSet` (`ctl4:143-155`) | `ZwFlushKey` убран полностью. `ZwSetValueKey` + `ZwClose`; значение уходит при обычном flush. Это убирает `HvWriteLogFile` из `Start`, `PollWork` и `Stop`. |
| `EXT.Ref` (`ctl4:97`) | Новый `volatile LONG`: старший бит `REF_STOP`, младшие 31 бит — число входов в `PollWork`/`Refresh`. |
| `HwEnter/HwLeave` (`ctl4:196-205`) | Вход только если `REF_STOP` не выставлен; CAS-инкремент, чтобы не проскочить между проверкой и Stop. `HwLeave` — decrement. |
| `HwQuiesce` (`ctl4:209-218`) | Выставляет `REF_STOP`, ждёт обнуления счётчика не более 5 с (шаг 10 мс). |
| `Refresh` (`ctl4:391-407`) | `HwEnter` на входе, `HwLeave` после `ExReleaseFastMutex`; при `REF_STOP` железо не трогает. |
| `PollWork` (`ctl4:884-942`) | `HwEnter` на весь проход; при неудаче снимает `WorkBusy` и выходит. `WorkBusy=0` ставится **до** `HwLeave`, чтобы Stop не освободил EXT между этими операциями. |
| `Stop` (`ctl4:1124-1146`) | `Started=FALSE`; `KeCancelTimer` + `KeFlushQueuedDpcs`; `WaitWorkBusy(5000)`; `HwQuiesce(5000)`; только после этого `BatteryClassUnload` + `HwFree`. При таймауте — **не размапливает** и возвращает FALSE. |
| `HwFree` (`ctl4:1017-1030`) | После unmap обнуляет `Bus[].Sda/Scl`, чтобы повторный вызов не писал в уже отмапленную память; `HwInited=FALSE`. |
| `Start` (`ctl4:1031-1102`) | Проверяет `Ref & REF_MASK` и `WorkBusy`; если прошлый Stop не освободил ресурсы — под `REF_STOP` добивает `HwQuiesce`, выгружает class и `HwFree`, затем снимает `REF_STOP`. `GuardSet(1)` — без flush. |
| `Stop` + `Guard` | Чистый Stop вызывает `GuardSet(0)` (без flush) — restart в первые 45 с больше не упирается в `Guard=1`. При таймауте Guard остаётся 1, но `StopFailed` позволяет следующему Start в этой загрузке проверить `Ref/WorkBusy` (см. 1.5). |
| `DispPnp` REMOVE (`ctl4:1189-1204`) | `IoFreeWorkItem`/`IoDetachDevice`/`IoDeleteDevice` только если `Stop` вернул TRUE. Иначе remove завершается с утечкой device/work item — это безопаснее UAF. |
| `HwInit` (`ctl4:1012`) | `HwInited=TRUE` после успешного маппинга (в т.ч. при `ChgCtlErr=4/5`). |

### 1.3. Почему Stop не берёт `E->Lock`

`E->Lock` — fast mutex, под ним выполняются длинные busy-poll I2C/SPMI (`Refresh` →
`ReadWord`/`SpmiRead`, `ChgControl` → `SpmiWrite`). Если бы `Stop` делал
`ExAcquireFastMutex`, он снова ждал бы **без таймаута** застрявший busy-poll — то есть
вернул бы исходное зависание. Поэтому синхронизация сделана счётчиком `Ref`:
`Stop` не ждёт мьютекс, а ждёт, пока из него выйдут. Сам порядок «busy-poll под fast mutex»
сохранён как в chgprobe2/chg-ctl3; новых порядка захвата и новых `Zw*` под замком нет.

### 1.4. Таймауты и поведение при них

- `WaitWorkBusy`: 5 с; если work item всё ещё выполняется — `REF_STOP` выставляется,
  `Stop` возвращает FALSE, **ничего не размапливается**.
- `HwQuiesce`: ещё 5 с на battery-callback, которые уже вошли в `Refresh`.
- Итого ожидания `WorkBusy`/`Ref` ограничены ~10 с (вместо бесконечности/90 с). Если 10 с не хватило —
  device/work item остаются жить; `IRP_MN_REMOVE_DEVICE` не освобождает их.
- `Start` при живом work item/callback возвращает `STATUS_DEVICE_BUSY`; PnP может повторить
  позже. Guard при этом снимается (это не crash-loop, а занятость).

**Остаточный риск:** если busy-poll действительно завис навсегда, Stop не сможет освободить
ресурсы; драйвер останется с утечкой, но без unmap-под-работающим-work-item. Это сознательный
выбор: утечка лучше BSOD. Лечение самой зависшей I2C/SPMI-операции — отдельная задача
(аппаратный сброс/таймаут на уровне QUP), в этот патч не входит.

### 1.5. Guard после таймаута Stop

При таймауте `Stop` оставляет `Guard=1` (признак, что работа не остановлена), но ставит
`E->StopFailed=TRUE`. Это поле живёт только в текущей загрузке. Следующий `Start` в той же
загрузке видит `Guard=1` + `StopFailed` и не отказывает сразу: он проверяет `Ref/WorkBusy`,
при необходимости возвращает `STATUS_DEVICE_BUSY`, а после завершения работы делает cleanup
и стартует. После реального bugcheck/перезагрузки новый `EXT` поля не помнит, поэтому
`Guard=1` снова работает как защита от crash-loop. Чистый Stop и успешный Start сбрасывают
`StopFailed`.

---

## 2. Пункт 2: `SetIclSafe` с read-back (`ctl4:633-645`)

Было (`ctl3:580-588`): запись 0x0A без проверки; при «запись принята, но не применилась»
драйвер ставил `ChgCtlIcl=0x0A` и больше не повторял.

Стало:

1. если `SpWrUsb` нет или `ChgCtlIcl` уже 0x0A — выходим;
2. пишем 0x0A; при ошибке записи `ChgCtlIcl` не меняем (повтор на следующем проходе);
3. `ChgCtlWrites++`;
4. читаем 0x1370 назад; `ChgCtlIcl=0x0A` ставится **только** если read-back вернул 0x0A;
5. `ChgCtlErr` и `ChgCtlState` не трогаются — иначе управление «само вылечилось» бы
   после ошибки (требование G10).

Если read-back не подтвердил, `ChgCtlIcl` остаётся прежним, и `SetIclSafe` повторит 0x0A
на следующем проходе. Это может дать повторные записи при «врущем» observer-чтении, но
безопаснее, чем считать 0x0A применённым.

Дополнительно: откат 0x0A внутри `SetIcl` (`ctl4:616-622`) тоже подтверждается read-back;
если подтверждения нет, `ChgCtlIcl` не становится 0x0A, и `SetIclSafe` повторит откат.

---

## 3. Пункт 3: `TempBad` и ошибки 0x3C/0x2A (`ctl4:368-390`)

Было (`ctl3:334`): `TempBad = (!Ok || Temp==0)`, а `Ok` не включал чтения 0x3C (Dc) и
0x2A (Cycles); ошибки этих двух чтений не давали `TEMP_ERR`.

Стало:

```c
if (!C->Ok || !C->Dc) { DcOk = ReadWord(B, 0x3C, &V); if (DcOk) N.Dc = V; }
CyOk = ReadWord(B, 0x2A, &V); if (CyOk) N.Cycles = V;
N.TempBad = (!Ok || !DcOk || !CyOk || N.Temp == 0);
```

- 0x3C читается только когда он реально нужен (`!C->Ok || !C->Dc`); если не читался —
  ошибкой не считается.
- 0x2A читается каждый проход; его ошибка теперь тоже даёт `TEMP_ERR`.
- `C->TempBad` выставляется сразу; `TempCheck` при любом `TempBad` делает `ChgTempErr++`
  и возвращает `TEMP_ERR` (`ctl4:659-675`), не меняя `TempState`.
- Как и раньше, при `TEMP_ERR` в стопе остаёмся в стопе; иначе только ICL 0x0A и состояние
  не повышается.

---

## 4. Пункт 4: G15, `ChgCtlErr=5` (`ctl4:726-733`)

В начале `ChgControl`:

```c
if (E->ChgCtlErr == CHG_ERR_NOMAP || E->ChgCtlErr == CHG_ERR_NOOWNER) return;
```

- `CHG_ERR_NOMAP=5` — не смаплены `SpCore/SpObs`/`cnfg`/RW-окна. `ChgControl` не начинает
  работу: ни restore, ни ICL, ни `0x1042`.
- `CHG_ERR_NOOWNER=4` добавлен по той же причине: RW-окна при 4 не маппятся
  (`HwInit`, `ctl4:1005-1010`), писать всё равно некуда; без early-return мы бы только
  увеличивали `ChgEnErr` каждый проход.
- Pet: условие `E->ChgCtlErr == CHG_ERR_NONE` (`ctl4:907`) уже не пускает pet при 4/5.
  То есть при отсутствии RW-окна драйвер не пишет вообще ничего, включая 0x1643; заряд
  остаётся на аппаратном BARK (0x1653 bark=3 → 128 с). Это согласуется с G15: без доступа
  к PMIC управление не начинается.
- При 5 аварийный 0x1042=0 в TEMP_STOP тоже не пишется (некуда). Это остаточный риск:
  тепловой стоп в этом состоянии обеспечивает только bark. Отражено в разделе 8.

---

## 5. Пункт 5: state 4 и выход из TEMP_STOP (`ctl4:767-773, 854-870`)

Смысл state 4 — «требуемое действие с 0x1042 не применено». В chg-ctl3 было два дефекта:

1. при выходе из TEMP_STOP state 4 безусловно сбрасывался (`ctl3:704-706`), даже если
   restore ещё не выполнен;
2. неудачный restore при `ChgTempCtl=1` (`ctl3:786-791`) ставил только `ChgEnOff=1`,
   но **не** state 4 — журнал показывал 0/3 вместо 4.

В chg-ctl4:

- при `TempSt==0/1` state 4 сбрасывается **только если restore не требуется**
  (`!ChgEnOff && PrevTemp != 2`); иначе 4 остаётся до результата restore;
- в блоке выхода из стопа (`ctl4:869`) при неудаче `ChgRestore`:
  `ChgEnOff=TRUE; ChgCtlState=4; return;`
- при `ChgTempCtl=0` неудачный restore уже ставил 4 (`ctl4:745-752`) — оставлено;
- успешный restore/ACTIVE по-прежнему выставляет 0/1/2 по обстановке.

Итого: state 4 не «залипает» на нормальном выходе, но и не теряется, если restore не
подтверждён. Это и есть «текущее поведение» для журнала: 4 = restore/стоп не применён;
3 = стоп подтверждён; 2 = ошибка; 1 = активно; 0 = простаивает.

---

## 6. Пункт 6: G10 после `ChgCtlErr` — разрешённые записи

После ошибки (`ChgCtlErr != 0`) в chg-ctl4 разрешены только:

| Запись | Где | Условие |
|---|---|---|
| `0x1042=1` (restore) | `ctl4:739-752` | `ChgTempCtl=0` и (`ChgEnOff` или `TempState==2`); до early-return по ошибке |
| `0x1370=0x0A` | `SetIclSafe` (`ctl4:633-645`) | после ошибки, с read-back; `ChgCtlIcl != 0x0A` |
| `0x1042=0` | `ctl4:774-813` | **только** TEMP_STOP/TEMP_ERR-в-стопе; осознанное исключение |

Обычные записи (тип/ICL по типу, `0x1643`) после ошибки не идут:

- `ChgControl` делает `if (E->ChgCtlErr != CHG_ERR_NONE) { SetIclSafe(E); return; }`
  (`ctl4:818`) — до чтения plugin/APSD и до `SetIcl`;
- pet — только при `ChgCtlErr == CHG_ERR_NONE` (`ctl4:907`).

**Осознанное исключение:** `0x1042=0` в TEMP_STOP/TEMP_ERR пишется даже при
`ChgCtlErr=1/2` (но не 4/5, где окна нет). Иначе ошибка ICL блокировала бы тепловой стоп.
Это расширение G10 в пользу безопасности; в журнале при этом остаётся `ChgCtlErr=1/2`,
а `ChgCtlState` показывает 3/4. Отражено также в разделе 8.

---

## 7. Пункт 7: `ChgTempTestOffset` (`ctl4:123, 661-677, 902-904`)

- Поле `LONG TempTestOffset` в `EXT`; ключ `ChgTempTestOffset` (DWORD, 0.1 °C,
  по умолчанию 0, знаковый).
- Читается в `PollWork` **вне** fast mutex, вместе с `ChgTempCtl`:
  `E->TempTestOffset = (LONG)RegGet(L"ChgTempTestOffset", 0);`
- Применяется **только** в `TempCheck`, после перевода дека-Кельвинов в дека-Цельсии:
  `TCmax += offset; TCmin += offset;`
- `TempCheck` вызывается только при `ChgTempCtl=1`, поэтому при выключенном ограничителе
  ключ ни на что не влияет.
- `Start` сбрасывает поле в 0 до первого `PollWork`.
- Это **тестовый** ключ; в поставляемой конфигурации его быть не должно. Для проверки
  G1/G2/G5/G6 можно ставить большие положительные/отрицательные значения; после теста
  удалить ключ, тестовую сборку не подписывать как рабочую.

---

## 8. Diff chg-ctl3 → chg-ctl4 по пунктам

Ссылки `ctl3:строка` — по `chg-ctl3\src\elishbat.c`; `ctl4:строка` — по текущему
`chg-ctl4\src\elishbat.c`.

| П. | chg-ctl3 (было) | chg-ctl4 (стало) | Суть |
|---|---|---|---|
| **1a** | `ctl3:124-135` `GuardSet` с `ZwFlushKey` (`:133`); вызовы из `Start:949`, `PollWork:828` | `ctl4:143-155` без `ZwFlushKey`; вызовы `ctl4:912, 1042, 1144` | Убран `HvWriteLogFile` из Start/PollWork/Stop |
| **1b** | `ctl3:992-1003` `while (WorkBusy)` без таймаута (`:1000`); `HwFree` сразу (`:1002`) | `ctl4:1124-1146` `WaitWorkBusy(5000)` + `HwQuiesce(5000)`; при таймауте без unmap/удаления | Stop ограничен ~10 с; нет unmap под работающим work item |
| **1c** | `ctl3:806-858` `PollWork` без счётчика; `WorkBusy` снимается в конце (`:857`) | `ctl4:884-942` `HwEnter/HwLeave` + `WorkBusy` до `HwLeave` | Защита EXT/IO на всё время прохода |
| **1d** | `ctl3:341-355` `Refresh` без защиты от Stop; `HwFree` может размапить `Bus/SpObs` | `ctl4:391-407` `HwEnter/HwLeave`; `HwFree` только после `HwQuiesce` | Нет use-after-unmap из battery-callback |
| **1e** | `ctl3:943-990` `Start` не проверяет занятость; `Guard=1` до 3 опросов | `ctl4:1031-1102` проверка `Ref/WorkBusy`, cleanup под `REF_STOP`, `StopFailed` | Restart в первые 45 с, после таймаута и после чистой остановки |
| **1f** | `ctl3:1031-1066` REMOVE всегда `IoFreeWorkItem`/`IoDeleteDevice` | `ctl4:1189-1204` только при `Stop()==TRUE`; иначе утечка | Нет free work item/device под работающим item |
| **2** | `ctl3:580-588` `SetIclSafe` без read-back | `ctl4:633-645` read-back, `ChgCtlIcl=0x0A` только после подтверждения; rollback в `SetIcl` тоже подтверждается | Не считать 0x0A применённым «на слово» |
| **3** | `ctl3:334` `TempBad = !Ok \|\| Temp==0`; 0x3C/0x2A не в `Ok` | `ctl4:381-386` `DcOk`/`CyOk` в `TempBad` | Ошибки 0x3C/0x2A → `TEMP_ERR` |
| **4** | `ctl3:814` `ChgControl` работает и при `ChgCtlErr=5` | `ctl4:733` early-return при 5 и 4; pet только при 0 (`ctl4:907`) | G15: нет управления без RW-окон |
| **5** | `ctl3:704-706` сброс 4; `ctl3:786-791` неудачный restore не ставит 4 | `ctl4:767-773` условный сброс; `ctl4:869` state 4 при неудаче | Журнал не теряет «не применено» |
| **6** | `ctl3:708-746` 0x1042=0 после ошибки — формальное нарушение G10 | `ctl4:774-818` то же, но с комментарием и early-return 4/5 | Осознанное исключение сохранено и описано |
| **7** | ключа нет | `ctl4:123, 661-677, 902-904` | Тестовый сдвиг Tmax/Tmin при `ChgTempCtl=1` |
| **Прочее** | `ctl3:931-942` `HwFree` не обнуляет `Bus[]` | `ctl4:1017-1030` обнуляет; `HwInited` | Безопасный повторный HwFree |

Полный unified diff можно получить командой (в этой сессии shell недоступен):

```bash
git diff --no-index -- C:/elish-pc/work/dev/chg-ctl3/src/elishbat.c C:/elish-pc/work/dev/chg-ctl4/src/elishbat.c
```

---

## 9. План проверки под kd

> Перед тестами: подписать/установить драйвер, сделать бэкап ключа
> `HKLM\SYSTEM\CurrentControlSet\Services\elishbat`, записать исходные
> `ChgCtl/ChgTempCtl/ChgIclMax/ChgIclForce`. `ChgCtl` читается только в `Start`,
> поэтому его смена 0↔1 требует перезагрузки. `ChgTempCtl` и `ChgTempTestOffset`
> перечитываются каждый проход — их можно менять на лету (1↔0).

### 9.1. Главный тест: restart без зависания

1. `ChgCtl=1`, `ChgTempCtl=0`, reboot. Дождаться `ChgCtlState=1`, `ChgCtlErr=0`.
2. `pnputil /restart-device ROOT\ELISHBAT\0000` 10–20 раз подряд; замерять время.
   Ожидается: каждый restart ≤ ~10 с (обычно секунды), без 90-с зависания, Wi-Fi/kd живы.
3. Сразу после старта (первые 45 с, `GoodPolls<3`) сделать restart. Ожидается: чистый Stop
   снимает `Guard=0`, следующий Start проходит; в реестре `Guard=0`.
4. Проверить, что после restart нет `ChgCtlErr=5` из-за гонки с unmap; `ChgCtlWrites`
   не падает в 0 без причины.
5. Под kd поставить breakpoint на `elishbat!Stop`, `elishbat!HwQuiesce`,
   `elishbat!HwFree`; убедиться, что `HwFree` не вызывается, пока `Ref & 0x7FFFFFFF != 0`
   или `WorkBusy != 0`.

### 9.2. Инъекция «долгого» work item (таймаут Stop)

1. В тестовой сборке (или kd) задержать `PollWork`/`Refresh` на 15–20 с (например,
   `KeStallExecutionProcessor` в `ReadCell` или breakpoint с ручным продолжением).
2. Сделать restart. Ожидается: Stop возвращает FALSE примерно через 5–10 с, **не**
   размапливает IO, не удаляет device; система не падает.
3. Отпустить work item; повторить restart. Ожидается: `Start` видит `Ref/WorkBusy`,
   при необходимости возвращает `STATUS_DEVICE_BUSY`, затем повторный restart проходит.
4. Проверить, что при таймауте `Guard` остаётся 1, а `StopFailed` позволяет следующему
   `Start` в этой же загрузке проверить `Ref/WorkBusy` и не отказывать по Guard; после
   реальной перезагрузки Guard=1 снова блокирует старт (защита от crash-loop).

### 9.3. `SetIclSafe` read-back

1. Инъекция verify-ошибки в `SetIcl` (или чтения 0x1370), чтобы `ChgCtlErr=2`.
2. Убедиться, что `SetIclSafe` пишет 0x0A, читает назад и ставит `ChgCtlIcl=0x0A`
   **только** при подтверждении; `ChgCtlErr` остаётся 2.
3. Сделать read-back «врущим» (возвращать не 0x0A) — `ChgCtlIcl` не должен становиться
   0x0A; на следующем проходе должна быть повторная запись 0x0A (растёт `ChgCtlWrites`).

### 9.4. `TempBad` 0x3C/0x2A

1. Инъекция отказа `ReadWord(0x3C)` или `ReadWord(0x2A)` (под kd / тестовый ключ).
2. Ожидается: `TempBad=1`, `ChgTempErr++`, `TEMP_ERR`; в стопе — остаёмся в стопе
   (0x1042=0), иначе ICL 0x0A и состояние не повышается.
3. Убрать инъекцию — следующий удачный проход снова даёт нормальную температуру.

### 9.5. G15 и G10

1. Инъекция NULL для `SpCore/SpObs` или `MmMapIoSpaceEx` для RW-окна (тестовая сборка).
   Ожидается: `ChgCtlErr=5`, `ChgControl` ничего не пишет, pet не пишется, `ChgTempErr`
   не растёт от управления.
2. Повторить с `ChgCtlErr=4` (нет owner): то же, без `ChgEnErr++` каждый проход.
3. `ChgCtlErr=2`, `ChgTempCtl=0`: ожидается restore 0x1042=1 и ICL 0x0A; после успеха
   `ChgCtlErr` не сбрасывается (остаётся 2), состояние 2/0 по логике.
4. `ChgCtlErr=2`, `ChgTempCtl=1`, ввести TEMP_STOP (offset): ожидается 0x1042=0
   (исключение), `ChgCtlState=3`, ICL 0x0A; обычных записей нет.
5. Pet при `ChgCtlErr=1/2` не пишется; при `ChgCtlErr=4/5` — тоже.

### 9.6. State 4 / выход из TEMP_STOP

1. `ChgTempTestOffset` высокий → TEMP_STOP, `ChgCtlState=3`, `ChgEnOff=1`.
2. Убрать offset → успешный restore: `ChgEnOff=0`, `ChgCtlState=1` (или 0), `TempState=0`.
3. Снова стоп, затем `ChgTempCtl=0` — restore 1; при инъекции отказа restore ожидается
   `ChgCtlState=4`, `ChgEnOff=1`, повтор на следующем проходе.
4. Проверить, что state 4 не сбрасывается до результата restore (журнал не показывает
   0/3, если restore не удался).

### 9.7. `ChgTempTestOffset`

1. `ChgTempCtl=1`, `ChgCtl=1`, offset=0: зафиксировать `ChgCtlState=1`, `ChgCtlIcl`.
2. Offset = `470 - (Tmax_факт - 2731) + 5` (например, при 22 °C ~255): на следующем
   проходе ожидается TEMP_STOP, 0x1042=0, ICL 0x0A, state 3.
3. Offset=0: выход из стопа, restore 1, ICL восстанавливается.
4. Отрицательный offset (например, -300) при `ChgTempCtl=1`: проверить холодный стоп
   (`TCmin < 20`) и восстановление.
5. `ChgTempCtl=0`: offset не должен влиять на поведение (TempCheck не вызывается).

### 9.8. Read-only baseline

`ChgCtl=0`: нет `ChgCtl*` журнала, нет записей SPMI, нет `cnfg`/`SpWr*`; поведение батареи
как в probe3/chg-ctl3. Отдельно проверить, что новый `PollWork` не пишет `ChgTempTestOffset`
и не трогает `Ref` при `ChgCtl=0` (кроме `Refresh`).

---

## 10. Риски и оговорки

1. **Сборка не проверена** (раздел 0). Первый запуск `build-chgctl4.sh` обязателен; при
   ошибке присылать `out\build.log`.
2. **`GuardSet` без flush.** Guard может не попасть на диск до жёсткого сброса, если хайв
   не успел сброситься. Это компромисс: `ZwFlushKey`/`HvWriteLogFile` — доказанная причина
   зависания. Для crash-loop защиты в пределах загрузки значение читается из кэша.
3. **Таймаут Stop = утечка.** Если work item/callback не закончился за ~10 с, device/work
   item не освобождаются; `IRP_MN_REMOVE_DEVICE` завершается без `IoDeleteDevice`. Это
   сознательно: утечка лучше unmap под работающим кодом/BSOD. При повторном remove
   устройство может остаться в системе.
4. **`ChgCtlErr=4/5` и тепло.** При отсутствии RW-окон драйвер не может записать 0x1042=0;
   тепловой стоп обеспечивает только аппаратный BARK (128 с). Это следствие G15; если
   нужен аварийный стоп без RW-окна, нужен другой канал (например, GPIO/EC), в этот патч
   не входит.
5. **`SetIclSafe` read-back.** При «врущем» observer-чтении 0x0A может писаться повторно
   каждый проход. Это безопаснее, чем считать 0x0A применённым; но `ChgCtlWrites` будет
   расти. Если это мешает, нужен отдельный счётчик/ограничитель повторов.
6. **`TempBad` стал чувствительнее:** ошибка 0x3C/0x2A теперь даёт `TEMP_ERR` и ICL 0x0A.
   При плохом I2C заряд будет чаще на 500 мА; это осознанный безопасный уклон.
7. **`BatteryClassUnload` и callbacks.** `Ref` защищает только входы в `Refresh`/`PollWork`;
   если battery-class вызовет код драйвера после `BatteryClassUnload`, это его штатная
   синхронизация. Мы добавили `HwQuiesce` перед unload, но не заменяем собой class-driver.
8. **`Start` после таймаута** делает `BatteryClassUnload`/`HwFree` под `REF_STOP` и затем
   заново `HwInit`/`BatteryClassInitializeDevice` (если class уже NULL). Если `HwFree`
   не успел (таймаут `HwQuiesce`), `Start` вернёт `STATUS_DEVICE_BUSY`; повторять позже.
9. **`IRP_MN_REMOVE_DEVICE` при таймауте** форвардит IRP lower-драйверу, но не удаляет
   своё device; нижний стек может быть удалён. Утечка device с висящим `Lower` — цена
   отказа от UAF. На нормальном пути (Stop успешен) поведение прежнее.
10. **Полный diff** не приложен файлом (нет shell); команда — раздел 8.
11. **`BatteryClassUnload`, `KeFlushQueuedDpcs`, `MmUnmapIoSpace` не имеют таймаута.**
    Основная причина 90 с (`ZwFlushKey`/`HvWriteLogFile` и бесконечный `WorkBusy`) убрана,
    но если зависнет сам battery-class или `MmUnmapIoSpace`, Stop всё ещё может ждать.
    Это внешние вызовы; городить вокруг них таймер/поток в этот патч не входит.

---

## 11. Файлы

| Путь | Что |
|---|---|
| `src\elishbat.c` | исходник chg-ctl4 (1262 строки) |
| `src\build-chgctl4.sh` | сборка (WSL clang + WDK), выход `out\elishbat-chgctl4.unsigned.sys`, `build.log`, `sha1` |
| `REPORT.md` | этот отчёт |

Оригиналы `chg-ctl3/`, `chg-ctl2/`, `chg-probe2/`, `data/` не изменялись.
