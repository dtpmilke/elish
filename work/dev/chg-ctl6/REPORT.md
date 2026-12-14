# chg-ctl6: точечные правки chg-ctl5 по вердикту verify-chg-ctl5

**База:** `C:\elish-pc\work\dev\chg-ctl5\src\elishbat.c` (1331 строка, git blob `02f6940…`).
**Результат:** `C:\elish-pc\work\dev\chg-ctl6\src\elishbat.c` (1390 строк, git blob `d00cf1c…`).
**Задание:** `C:\elish-pc\work\deepseek\task-dev-chg-ctl6.txt`;
вердикт — `C:\elish-pc\work\deepseek\20261106-091241-verify-chg-ctl5.answer.md`
(разделы 1, 5, 6).
**Ограничения соблюдены:** запись только в `C:\elish-pc\work\dev\chg-ctl6`;
ssh/scp/adb/fastboot/kd, `C:\kd`, `secrets\`, подпись, веб и установка пакетов
не использовались. Оригиналы `chg-ctl5/`, `data/`, `docs/` не изменялись.

Правки строго по четырём пунктам задания; Guard-логика, `ChgCtlErr=4/5`,
`Stop`-ожидания и остальное не менялись. Ниже — что сделано, чем это
подтверждается и как проверять под kd.

---

## 0. Сборка

### 0.1. Как собиралось

Нативная сборка на Windows тем же набором флагов, что и `build-chgctl5.sh`:

- `clang 21.1.5` и `LLD 21.1.5` — `C:\Program Files\LLVM\bin`;
- WDK ARM64 10.0.28000.2526 и SDK cpp 10.0.28000.2957 — из
  `C:\elish-pc\data\share\winsdk\*.nupkg`; нужные `Include`/`Lib` лежат в
  `C:\elish-pc\work\dev\chg-ctl6\.toolchain` (скопированы из chg-ctl5;
  `build-chgctl6.ps1` умеет распаковать их заново, если каталога нет);
- команда: `powershell -NoProfile -ExecutionPolicy Bypass -File .\src\build-chgctl6.ps1`;
- флаги компиляции/линковки не менялись относительно ctl5 (см.
  `src\build-chgctl6.ps1:82-109` и `src\build-chgctl6.sh:20-28`).

`build-chgctl5.ps1` переименован в `src\build-chgctl6.ps1`, выходы —
`out\elishbat-chgctl6.unsigned.sys` / `.map`; `sha1` пишется туда же.
Канонический WSL-скрипт — `src\build-chgctl6.sh` (выходы и имена обновлены).

### 0.2. Результат сборки

| Проверка | Значение |
|---|---|
| `out\elishbat-chgctl6.unsigned.sys` | **26 624** байта |
| `out\elishbat-chgctl6.map` | 18 192 байта |
| `out\elishbat.obj` | 37 584 байта |
| `out\build.log` | 6 743 байта, **15 warnings, 0 errors** |
| warnings | только заголовки WDK (`ntddk.h`, `wdm.h`, `arm64_neon.h`); из `elishbat.c` — 0 |
| PE | `COFF-ARM64`, `Machine=0xAA64`, `Subsystem=NATIVE (0x1)` |
| импорты | `ntoskrnl.exe`, `HAL.dll`, `BATTC.SYS` |
| sha1 `.sys` | `1208e38fe2afde5be9e6ce53722d89884854e06b` |
| sha1 `elishbat.c` | `7b285cb7b81b2a3f849e4ccb1cf7796ec039e25f` |

`out\sha1`:

```
1208e38fe2afde5be9e6ce53722d89884854e06b  ../out/elishbat-chgctl6.unsigned.sys
7b285cb7b81b2a3f849e4ccb1cf7796ec039e25f  elishbat.c
```

**ФАКТ:** размер `.sys` совпал с ctl5 (26 624), но содержимое другое:
`llvm-size` даёт text 21 412 / data 3 044 (ctl5: 21 240 / 2 856), то есть
+172 text и +188 data; итоговый файл не вырос из-за выравнивания секций.
Рост объясняется проверками `STATUS_ABANDONED`, возвратом/проверкой
`SetIclSafe` и ветками ошибки `BatteryClassUnload`.

---

## 1. Что изменено (по пунктам задания)

Ссылки `ctl5:` — по `chg-ctl5\src\elishbat.c`, `ctl6:` — по текущему
`chg-ctl6\src\elishbat.c`. Полный unified diff — `chg-ctl5-to-chg-ctl6.diff`
(148 строк, 9 456 байт).

### 1.1. Пункт 1: `HwLock` и `STATUS_ABANDONED`

**Было (ФАКТ, `ctl5:241-246`):**

```c
return KeWaitForSingleObject(&E->Lock, Executive, KernelMode, FALSE, &T) == STATUS_SUCCESS;
```

**Стало (ФАКТ, `ctl6:249-259`):**

```c
St = KeWaitForSingleObject(&E->Lock, Executive, KernelMode, FALSE, &T);
/* ... STATUS_ABANDONED означает, что владение уже передано вызывающему ... */
return St == STATUS_SUCCESS || St == STATUS_ABANDONED;
```

Смысл: для `KMUTEX` `STATUS_ABANDONED` — это не отказ, а успешный захват
(владение передано, `HwUnlock` обязателен). Неуспех — только
`STATUS_TIMEOUT` и любые другие статусы. Вызывающие по-прежнему делают
`HwUnlock` при `TRUE` (`ctl6:437/445`, `591/602`, `981/986`).

**Доказательство в собранном коде (ФАКТ):** `HwLock` статическая и
заинлайнена; в трёх местах ожидания компилятор свёл проверку к
`tst w0, #0xffffff7f` — маска снимает ровно бит 7 (`0x80` =
`STATUS_ABANDONED`), то есть принимаются только `0x00000000` и
`0x00000080`:

| Место | Адрес `blr KeWaitForSingleObject` | Проверка |
|---|---|---|
| `PollWork` (inlined `ChgDumpPass`) | `0x140002368` | `0x14000236c: tst w0, #0xffffff7f` |
| `PollWork` (inlined `ChgControl`) | `0x140002820` | `0x140002828: tst w0, #0xffffff7f` |
| `Refresh` | `0x140003468` | `0x14000346c: tst w0, #0xffffff7f` |

`b.ne` после `tst` уводит в ветку «мьютекс не взят»; при `w0=0x80` ветка
не берётся. Это машинное подтверждение, что `STATUS_ABANDONED` теперь
считается успехом.

### 1.2. Пункт 2: `SetIclSafe` до `ChgRestore` после ошибки

**Ключевая идея:** `SetIclSafe` теперь возвращает `BOOLEAN` — «0x0A
подтверждён» (`ctl6:669-689`):

```c
static BOOLEAN SetIclSafe(PEXT E)
{
    ULONG Rd;
    if (E->ChgCtlIcl == 0x0A) return TRUE;   /* 0x0A уже подтверждён чтением */
    if (!E->SpWrUsb) return FALSE;           /* окна нет — подтвердить нечем */
    if (SpmiWrite(E->SpWrUsb, REG_ICL_CFG, 0x0A)) return FALSE;
    E->ChgCtlWrites++;
    if (SpmiRead(E, E->ApidUsb, REG_ICL_CFG, &Rd) || (Rd & 0xFF) != 0x0A)
        return FALSE;
    E->ChgCtlIcl = 0x0A;
    return TRUE;
}
```

`TRUE` — либо `ChgCtlIcl` уже равен `0x0A` после ранее подтверждённой
записи/отката, либо запись + read-back только что прошли. `FALSE` — окна
нет, запись не прошла или read-back не совпал. `ChgCtlErr`/`ChgCtlState`
функция по-прежнему **не** сбрасывает.

**Выход из `TEMP_STOP` / повтор restore (`ctl6:878-902`, бывшие
`ctl5:852-867`):**

```c
if (PrevTemp == 2 || E->ChgEnOff) {
    if (E->ChgCtlErr != CHG_ERR_NONE && !SetIclSafe(E)) {
        E->ChgEnOff = TRUE;
        E->ChgCtlState = 4;
        return;                         /* 0x1042=1 в этом проходе не пишем */
    }
    if (ChgRestore(E)) { ... }
    ...
}
```

Порядок теперь: **сначала** `SetIclSafe(0x0A)` с read-back, **потом**
`ChgRestore()` (`SetChgEnable(1)` + `ChgIsOn`). Если `SetIclSafe` не
подтвердил `0x0A`, `ChgRestore` не вызывается вообще: `ChgEnOff=1`,
`state=4`, повтор на следующем проходе. Это закрывает окно из вердикта
(«заряд уже включён, а безопасные 0x0A ещё не подтверждены»).

Та же проверка добавлена в restore-блок при `ChgTempCtl=0`
(`ctl6:796-816`), потому что это второй экземпляр той же
последовательности «restore после `ChgCtlErr`»; отдельного нового
поведения здесь нет.

**Правило «при активном TEMP_STOP 0x1042=0 остаётся» сохранено (ФАКТ):**
ветка `TempSt == 2` (`ctl6:860-877`) стоит **выше** restore-блока,
по-прежнему пишет/подтверждает `0x1042=0`, при ошибке делает
`SetIclSafe`, ставит `state=3`/`4` и делает `return`. До restore-блока
при активном стопе управление не доходит.

**Ранний возврат по `ChgCtlErr` (`ctl6:904-911`) не менялся:** там
restore не требуется, только `state=2` и `SetIclSafe` (fire-and-forget).

**Доказательство в собранном коде (ФАКТ):**
в `PollWork` (куда заинлайнен `ChgControl`) видны обе пары вызовов:

- `0x140002930: bl SetIclSafe` → `and w8,w0,#0xff; tbz w8,#0` →
  `0x140002940: bl ChgRestore` (ветка `!ChgTempCtl`);
- `0x14000314c: bl SetIclSafe` → `0x14000315c: bl ChgRestore`
  (ветка `ChgTempCtl`);
- провал `SetIclSafe` уходит в `0x14000319c`: `strb #1 -> E+0x21c`
  (`ChgEnOff=1`), `str #4 -> E+0x1fc` (`ChgCtlState=4`) и общий `return`
  без вызова `ChgRestore`.

Адреса символов: `SetIclSafe = 0x140004a40`, `ChgRestore = 0x140004b44`
(см. `.map`).

### 1.3. Пункт 3: проверка `NTSTATUS` у `BatteryClassUnload`

Сигнатура подтверждена по WDK: `NTSTATUS BatteryClassUnload(PVOID ClassData)`
(`.toolchain\sdk\c\Include\10.0.28000.0\shared\batclass.h:561-566`).

**`Stop` (ФАКТ, `ctl6:1254-1262`):**

```c
if (E->Class) {
    St = BatteryClassUnload(E->Class);
    if (!NT_SUCCESS(St)) {
        DbgPrint("elishbat: BatteryClassUnload failed 0x%08X (Stop), keep IO mapped\n", (ULONG)St);
        E->StopFailed = TRUE;
        return FALSE;               /* HwFree/MmUnmapIoSpace не вызываются */
    }
    E->Class = NULL;
}
HwFree(E);
```

**`Start` cleanup (ФАКТ, `ctl6:1164-1176`):**

```c
if (E->Class) {
    St = BatteryClassUnload(E->Class);
    if (!NT_SUCCESS(St)) {
        DbgPrint("... (Start cleanup), keep IO mapped\n", (ULONG)St);
        E->StopFailed = TRUE;
        GuardSet(0);
        return STATUS_DEVICE_BUSY;  /* HwFree не вызывается, Class остаётся */
    }
    E->Class = NULL;
}
HwFree(E);
```

Поведение при ошибке ровно как при таймауте `Stop`: ресурсы (class,
маппинги, device extension) **не** освобождаются; `Stop` возвращает
`FALSE`, `Start` — `STATUS_DEVICE_BUSY`. На `IRP_MN_REMOVE_DEVICE` это
уводит в уже существующую ветку «утечка вместо UAF» (`ctl6:1316-1325`:
`Freed = Stop(E); ... if (!Freed) { ... IoCallDriver ... }`), без
`IoFreeWorkItem`/`IoDetachDevice`/`IoDeleteDevice`. В отладочный вывод
пишется статус и место (`DbgPrint`); строки присутствуют в бинарнике
(`llvm-strings`).

**Доказательство в собранном коде (ФАКТ):**
`DispPnp` заинлайнил `Stop`; после `blr BatteryClassUnload`
(`0x140001bf0`) идёт `0x140001bf4: tbnz w0,#0x1f, 0x140001ec0` — ветка
ошибки. В `0x140001ec0` вызывается `DbgPrint` (`0x140006398`), затем
`strb #1 -> E+0x1ce` (`StopFailed`) и `GuardSet(0)`, после чего возврат
`STATUS_DEVICE_BUSY`; вызова `HwFree` (`0x140004f7c`) на этом пути нет.
Отдельная копия `Stop` (`0x140004e10`) имеет такой же код: `0x140004f24`
вызов unload, `0x140004f28 tbnz`, `0x140004f44` — `DbgPrint`, затем
`return FALSE` (`mov w0,wzr`), `HwFree` не вызывается.

### 1.4. Пункт 4: restore до проверки кабеля — оставлено как в ctl5

**Код не менялся.** `ChgRestore` в блоке выхода из `TEMP_STOP`/
`ChgEnOff` (`ctl6:887-902`) по-прежнему стоит **до** чтения
`USBIN_RT`/`APSD` и проверки `Plugin` (`ctl6:913-920`). Это осознанно:
именно перенос restore до early-return закрыл G10 в ctl5 — иначе ошибка
чтения кабеля/`ChgCtlErr` оставляла бы заряд выключенным.

**Безвредно ли (разбор):**

- **ФАКТ:** restore пишет только `0x1042=1`. При отключённом кабеле нет
  VBUS, поэтому тока заряда нет независимо от бита; практического вреда
  нет.
- **ФАКТ:** в целевом сценарии «выход из `TEMP_STOP` после ошибки» новый
  порядок (п. 1.2) гарантирует, что перед restore ICL подтверждён как
  `0x0A`. Даже если кабель на самом деле подключён, а `Plugin` ещё не
  прочитан, предел уже безопасный (500 мА).
- **ФАКТ:** при выходе из `TEMP_STOP` без ошибки ветка стопа
  (`ctl6:870-874`) уже записала/оставила `ChgCtlIcl=0x0A`, поэтому
  restore идёт при `0x0A`.
- **Остаточный случай (ГИПОТЕЗА/риск):** `ChgEnOff=1` может быть
  прочитан из реестра на `Start` (`ctl6:1143`) до первого `SetIcl`;
  тогда `ChgCtlIcl=0` и restore `0x1042=1` может произойти до настройки
  ICL. Если кабель при этом уже подключён, окно между `0x1042=1` и
  `SetIcl` (ниже, `ctl6:955-957`) существует. Оценить его без железа
  нельзя; вероятный ограничитель — дефолт PMIC/загрузчика. Это
  унаследованное от ctl5 поведение, в задании его велено не менять;
  вынесено в раздел 4 как остаточный риск и в план kd (3.4).
- **Вывод:** для сценариев, ради которых перенос делался, поведение
  безвредно; полностью безопасным «при любом кабеле» его можно назвать
  только после проверки дефолтного ICL на железе. Более строгий вариант
  на будущее — вызывать `SetIclSafe` перед restore и при
  `ChgCtlIcl==0`/`ChgEnOff` без ошибки, но это уже за рамками задания.

---

## 2. Diff ctl5 → ctl6 по пунктам

Полный diff: `chg-ctl5-to-chg-ctl6.diff` (148 строк). Diff скриптов:
`build-chgctl5-to-chgctl6.ps1.diff`, `build-chgctl5-to-chgctl6.sh.diff`.

| П. | ctl5 | ctl6 | Суть |
|---|---|---|---|
| 1 | `ctl5:241-246` успех только `== STATUS_SUCCESS` | `ctl6:249-259` успех `SUCCESS || ABANDONED` | `STATUS_ABANDONED` = владение передано, нужен `HwUnlock` |
| 2a | `ctl5:660-671` `SetIclSafe` — `VOID` | `ctl6:669-689` `BOOLEAN`, `TRUE` только при подтверждённом `0x0A` | Вызывающий может узнать, подтверждён ли безопасный ICL |
| 2b | `ctl5:778-790` restore до `SetIclSafe` | `ctl6:796-816` `SetIclSafe` до `ChgRestore` (при ошибке) | Нет включения заряда с неизвестным ICL |
| 2c | `ctl5:857-867` restore до `SetIclSafe` | `ctl6:878-902` `SetIclSafe` до `ChgRestore` (при ошибке) | То же для выхода из `TEMP_STOP`/`ChgEnOff` |
| 2d | `ctl5:834-851` `TEMP_STOP` → `0x1042=0` | `ctl6:860-877` без изменений | При активном стопе `0` сохраняется |
| 3a | `ctl5:1129` unload без проверки | `ctl6:1164-1176` проверка; при ошибке `STATUS_DEVICE_BUSY`, без `HwFree` | Утечка вместо UAF в `Start` |
| 3b | `ctl5:1203` unload без проверки | `ctl6:1254-1262` проверка; при ошибке `FALSE`, без `HwFree` | Утечка вместо UAF в `Stop` |
| 4 | `ctl5:857` restore до кабеля | `ctl6:887` + `913-920` без изменений | Оставлено, разобрано в 1.4 |
| — | `build-chgctl5.*` | `build-chgctl6.*`, выход `elishbat-chgctl6.unsigned.sys` | Имена/выходы; флаги те же |

**Не менялось (ФАКТ, проверено diff):** Guard (`GuardGet`/`GuardSet`,
`Start`/`DispPnp`), обработка `ChgCtlErr=4/5` (`ctl6:780-790`), порядок
`REF_STOP`/`WaitWorkBusy`/`HwQuiesce` в `Stop`, `SetIcl`, `TempCheck`,
`WdogPet`, `ChgRestore` (кроме места вызова/порядка), структура `EXT`.
Единственные новые определения — `NTSTATUS St` в `HwLock` и `Stop`,
возврат `BOOLEAN` у `SetIclSafe`, два `DbgPrint` и комментарии.

---

## 3. План проверки под kd

> Ничего из этого в сессии не выполнялось: kd/устройство/подпись запрещены
> заданием. План — для координатора после подписи/установки. Одна правка —
> одна загрузка; перед тестами — бэкап ключа
> `HKLM\SYSTEM\CurrentControlSet\Services\elishbat` и значений `Guard`,
> `ChgCtl`, `ChgTempCtl`, `ChgIclMax`, `ChgIclForce`, `ChgTempTestOffset`,
> `ChgEnOff`.

Адреса/смещения ниже — **для этой сборки** (image base `0x140000000`,
`out\elishbat-chgctl6.map`); при пересборке их надо взять заново.
Полезные символы: `PollWork=0x140002264`, `Refresh=0x1400033d8`,
`SetIclSafe=0x140004a40`, `ChgRestore=0x140004b44`,
`Stop=0x140004e10`, `HwFree=0x140004f7c`.
Смещения полей `EXT` (из дизассемблера этой сборки):
`SpWrUsb=0x90`, `Lock=0xb8`, `ChgCtl=0x1e0`, `ChgCtlIcl=0x1ec`,
`ChgCtlErr=0x1f0`, `ChgCtlState=0x1fc`, `TempState=0x204`,
`ChgEnOff=0x21c`, `StopFailed=0x1ce`, `Class=0x18`.

### 3.1. `STATUS_ABANDONED` в `HwLock`

`HwLock` заинлайнена, отдельного символа нет. Точки после возврата
`KeWaitForSingleObject` (перед `tst`):

- `0x14000236c` (`PollWork`, `ChgDumpPass`), `PollWork+0x108`;
- `0x140002828` (`PollWork`, `ChgControl`), `PollWork+0x5c4`;
- `0x14000346c` (`Refresh`), `Refresh+0x94`.

Штатно `w0=0`. Синтетическая проверка логики (не реальный abandoned):

1. `bp 0x14000346c`; дождаться срабатывания.
2. `r w0=0x80` (имитация `STATUS_ABANDONED`), затем `p` (выполнить
   `tst`) и ещё `p` (`b.ne`). Ожидается: ветка не взята, выполнение идёт
   в тело `Refresh`; позже вызывается `KeReleaseMutex`.
3. Повторить с `r w0=0x102` (`STATUS_TIMEOUT`): ожидается ветка
   «мьютекс не взят», `HwUnlock` не вызывается, `Refresh` делает
   `HwLeave` и выходит (`ctl6:437`).
4. После теста — `dt nt!_KMUTEX (E+0xb8)`: `OwnerThread` не должен
   остаться навсегда; следующий `PollWork` должен снова брать мьютекс.
5. Для реального abandoned (если удастся создать нить, держащую мьютекс
   и завершающуюся без release) — тот же breakpoint, ожидается `w0=0x80`
   и корректный `HwUnlock`; это редкий сценарий, синтетики достаточно
   для проверки ветвления.

### 3.2. Порядок `SetIclSafe` → `ChgRestore`

1. `ChgCtl=1`, `ChgTempCtl=1`, `ChgTempTestOffset=0`, reboot; дождаться
   `ChgCtlState=1`, `ChgCtlErr=0`.
2. Поднять `ChgTempTestOffset`, чтобы получить `TEMP_STOP` (например,
   `470 - (Tmax_факт - 2731) + 5`). Ожидается `0x1042=0`, `ChgEnOff=1`,
   `ChgCtlState=3`, ICL `0x0A`.
3. Найти `E`: `bp elishbat!PollWork`, при срабатывании `x1` — это `EXT*`
   (второй аргумент). Запомнить `E`.
4. Инъекция ошибки: `eb E+0x1f0 2` (`ChgCtlErr=2`), при необходимости
   `eb E+0x1ec 1e 00 00 00` (`ChgCtlIcl=0x1E`, чтобы `SetIclSafe` точно
   писал). Убрать offset (температура в норме).
5. `bp elishbat!SetIclSafe` и `bp elishbat!ChgRestore`. Ожидается: в
   одном проходе `SetIclSafe` срабатывает **раньше** `ChgRestore`;
   `ChgRestore` — только если `SetIclSafe` вернул `TRUE`.
6. Ожидаемые значения после успеха: `0x1042=1` (read-back),
   `ChgEnOff=0`, `ChgCtlState=2` (ошибка видна), ICL `0x0A`; заряд пошёл.
7. Проверка отказа `SetIclSafe`: сохранить `dq E+0x90` (`SpWrUsb`),
   записать `eq E+0x90 0`; следующий проход должен дать `ChgCtlState=4`,
   `ChgEnOff=1`, **без** вызова `ChgRestore`; `0x1042` остаётся `0`.
   Вернуть указатель — на следующем проходе restore должен пройти.
8. Отдельно: при активном `TEMP_STOP` (`TempSt==2`) повторить п. 4 —
   `0x1042=0` должно сохраняться, `state=3`, restore не вызывается.

### 3.3. Ошибка `BatteryClassUnload`

Штатно BATTC возвращает success; чтобы проверить ветку, нужен сбой
(тестовая сборка/инъекция). Вариант под kd — только контроль потока:

1. `bp 0x140001bf4` (после `blr BatteryClassUnload` в `DispPnp`/inlined
   `Stop`) или `bp 0x140004f28` (отдельный `Stop`).
2. На срабатывании `r w0=0xC0000001` (имитация ошибки), `p` —
   `tbnz` должен уйти в `0x140001ec0` / `0x140004f44`.
3. Ожидается: `DbgPrint` с `BatteryClassUnload failed 0x%08X`, запись
   `StopFailed=1` (`E+0x1ce`), возврат `FALSE`/`STATUS_DEVICE_BUSY`;
   `bp elishbat!HwFree` **не** срабатывает, `MmUnmapIoSpace` не
   вызывается.
4. На `IRP_MN_REMOVE_DEVICE` при таком `FALSE` проверяется ветка
   `ctl6:1316-1325`: device/work item/Lower не освобождаются (утечка),
   система жива. После теста — reboot.
5. **Оговорка:** в реальности class к этому моменту уже выгружен; это
   проверка только ветвления/отсутствия unmap. Для честного сбоя лучше
   временная тестовая сборка, где `St` подменяется до `HwFree`, но в
   release-исходник это не вносилось.

### 3.4. Restore до проверки кабеля

1. `ChgCtl=1`, `ChgTempCtl=1`; получить `TEMP_STOP`, затем выдернуть
   кабель и убрать offset.
2. Ожидается: `ChgRestore` пишет `0x1042=1` при отсутствии кабеля
   (это ожидаемое поведение ctl5/ctl6), ICL `0x0A`, тока заряда нет.
3. Повторить с кабелем, но с `ChgCtlErr=2` (п. 3.2): перед restore ICL
   должен быть подтверждён `0x0A`; заряд не должен стартовать с
   неизвестным пределом.
4. Отдельно проверить холодный старт с `ChgEnOff=1` в реестре и уже
   подключённым кабелем: зафиксировать фактический ICL/ток в окне до
   `SetIcl` (это остаточный риск 1.4). Если окно опасно — отдельная
   правка: `SetIclSafe` перед restore и при `ChgCtlErr==NONE`.

### 3.5. Регрессия

1. `ChgCtl=0` — read-only baseline: записей SPMI нет, `SpWr*`/`cnfg`
   не мапятся, батарея работает, Stop/Start не виснет.
2. `ChgCtl=1`, `ChgTempCtl=0` — обычный заряд, ICL по типу, pet,
   `ChgCtlState=1`, `ChgCtlErr=0`.
3. `ChgCtlErr=2` + `ChgTempCtl=0`: restore только после `SetIclSafe`;
   `state=2`, ошибка не сбрасывается.
4. Выход из `TEMP_STOP` без ошибки: restore `1`, `state=0/1`.
5. `ChgTempTestOffset` при `ChgTempCtl=0` не влияет.
6. Guard: неудачный `Start`/ранний Stop по-прежнему снимает Guard
   (`ctl6:1148-1162`), логика не менялась.

---

## 4. Риски и оговорки

1. **Аппаратной проверки не было.** Всё выше — статический разбор,
   сборка и дизассемблер; поведение PMIC/батареи не подтверждено.
2. **`STATUS_ABANDONED` — редкий путь.** Доказано ветвление (маска
   `0xffffff7f`), но реальный abandoned в драйвере маловероятен; под kd
   проверяется синтетикой (3.1).
3. **`SetIclSafe` возвращает `TRUE` при уже подтверждённом `0x0A`.**
   Это опирается на инвариант «`ChgCtlIcl=0x0A` ставится только после
   read-back» (`SetIcl`/`SetIclSafe`). Если внешний агент изменит ICL в
   обход драйвера, проверка этого не увидит — **ГИПОТЕЗА**, что внешних
   писателей нет; драйвер единственный, кто пишет `0x1370`.
   Отдельный редкий случай: `SetIcl` записал новый ICL, read-back не
   совпал, а откат на `0x0A` не записался — тогда `ChgCtlIcl` может
   остаться `0x0A` от прошлой удачной записи, и `SetIclSafe` поверит
   кэшу. Это **ГИПОТЕЗА/остаточный риск**; для его закрытия нужен
   безусловный read-back `0x1370` при `ChgCtlErr!=NONE` (в этот патч не
   вносилось, чтобы не расширять задание).
4. **`BatteryClassUnload` с ошибкой.** Выбрана утечка: `HwFree` не
   вызывается, `E->Class` остаётся. На следующем `Start` будет повторная
   попытка unload; если BATTC уже частично выгрузил class, повторный
   вызов — **ГИПОТЕЗА/риск**. Альтернатива (unmap) даёт UAF, поэтому
   выбрано более безопасное поведение; проверять под kd (3.3).
5. **Restore до кабеля (п. 4).** Остаточное окно при холодном старте с
   `ChgEnOff=1` и `ChgCtlIcl=0`; для целевых сценариев ICL подтверждён
   `0x0A`. Нужна проверка дефолтного ICL/тока (3.4).
6. **`ChgCtlErr==NONE` при выходе из `TEMP_STOP`.** `SetIclSafe` не
   вызывается; предполагается, что ветка стопа уже оставила `0x0A`.
   Если `SetIcl` в стопе не удался, он выставляет `ChgCtlErr=2`, и
   срабатывает проверяемая ветка. Это инвариант кода, не проверен на
   железе.
7. **`DbgPrint` в release.** Строки есть в бинарнике; вывод виден только
   при подключённом отладчике/`DebugView` уровня ядра. Это не меняет
   поведение, но добавляет ветку с вызовом.
8. **Сборка нативная, не WSL.** Байты могут отличаться от WSL-сборки
   (другая версия clang/время). Исходник и флаги те же; `sha1` относится
   к нативной сборке.
9. **`.toolchain`** — копия распакованных WDK/SDK внутри каталога
   задачи (1098 файлов, ~76 МБ); в diff не входит. При удалении
   `build-chgctl6.ps1` распакует заново.

---

## 5. Файлы

| Путь | Что |
|---|---|
| `src\elishbat.c` | исходник chg-ctl6, 1390 строк |
| `src\build-chgctl6.ps1` | native Windows сборка (clang/lld + WDK/SDK из nupkg) |
| `src\build-chgctl6.sh` | канонический WSL-скрипт, выход `out\elishbat-chgctl6.unsigned.sys` |
| `out\elishbat-chgctl6.unsigned.sys` | ARM64 WDM driver, 26 624 байта, sha1 `1208e38f…` |
| `out\elishbat-chgctl6.map` | map-файл (символы для kd) |
| `out\elishbat.obj` | объект |
| `out\build.log` | 15 warnings (WDK), 0 errors, `BUILD OK` |
| `out\sha1` | sha1 `.sys` и исходника |
| `out\elishbat-chgctl6.disasm.txt` | дизассемблер `.sys` (доказательства ветвлений) |
| `chg-ctl5-to-chg-ctl6.diff` | unified diff исходника, 148 строк |
| `build-chgctl5-to-chgctl6.ps1.diff` | diff скрипта сборки |
| `build-chgctl5-to-chgctl6.sh.diff` | diff shell-скрипта |
| `REPORT.md` | этот отчёт |

Оригиналы `chg-ctl5/`, `data/`, `docs/`, `secrets/`, `C:\kd` не изменялись.
