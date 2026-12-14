# Установка elishobs (ROOT\ELISHOBS, demand-start)

`elishobs.sys` — **только чтение** MMIO: cmd-db, Apps RSC DRV2, PDC и AOSS QMP.
Ни IOCTL, ни таймеров, ни записи в железо. Снимок делается один раз при старте
устройства и кладётся в реестр службы. Первый запуск нового драйвера — **под kd**
(правило проекта). Одна правка на загрузку.

## Что нужно

- Windows 11 ARM64 на elish, testsigning включён (координатор).
- Файлы блока: `elishobs.sys`, `elishobs.inf`, `elishobs_system.cmd`, `INSTALL.md`.
- Администратор. Команды — из каталога с файлами (или полный путь).

## Установка без pnputil (по образцу elishsleepst/elishbat)

1. Скопировать драйвер (старый файл, если есть, сохранить как `.old`):
   ```
   copy /y elishobs.sys %SystemRoot%\System32\drivers\elishobs.sys
   ```
2. Создать службу (demand-start):
   ```
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishobs /v Type /t REG_DWORD /d 1 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishobs /v Start /t REG_DWORD /d 3 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishobs /v ErrorControl /t REG_DWORD /d 1 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishobs /v ImagePath /t REG_EXPAND_SZ /d "\SystemRoot\System32\drivers\elishobs.sys" /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishobs /v DisplayName /t REG_SZ /d "elish platform observer (read-only)" /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishobs /v Guard /t REG_DWORD /d 0 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishobs /v OneShot /t REG_DWORD /d 1 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishobs /v Snap /t REG_DWORD /d 0 /f
   ```
   `OneShot=1` — один снимок при старте, без таймера (так первый запуск безопаснее).
   `Snap=1` — разовый запрос: драйвер сделает снимок при следующем старте и сам
   сбросит `Snap` в 0. При `OneShot=1` снимок делается и без `Snap`.
3. Создать устройство `ROOT\ELISHOBS\0000` (запись в `Enum` — только от SYSTEM):
   ```
   copy /y elishobs_system.cmd %SystemRoot%\Temp\elishobs_system.cmd
   schtasks /create /tn elishobs_setup /ru SYSTEM /sc once /st 00:00 /tr "\"%SystemRoot%\Temp\elishobs_system.cmd\" install" /f
   schtasks /run /tn elishobs_setup
   ```
   Дождаться `%SystemRoot%\Temp\elishobs_system.done` со строкой
   `OK: device ROOT\ELISHOBS\0000`, затем:
   ```
   schtasks /delete /tn elishobs_setup /f
   ```
4. Подписать `.sys`/`.cat` (координатор; разработчику подпись запрещена),
   проверить `bcdedit /set {current} testsigning on` (обычно уже включён).
5. Перезагрузка (появление устройства) или:
   ```
   pnputil /restart-device ROOT\ELISHOBS\0000
   ```
   **Первый запуск — под kd.**

Альтернатива после подписи каталога: `pnputil /add-driver elishobs.inf /install`.
Узел `ROOT\ELISHOBS` всё равно создаётся шагом 3 — это root-enumerated устройство.

## Что драйвер читает (allowlist)

| Окно | PA / размер | Что именно | Источник |
|---|---|---|---|
| cmd-db | `0x80860000` / `0x20000` | header, 8 `rsc_hdr`, до 512 записей по 24 Б | `live.dts:39945`; Linux `cmd-db.c` |
| Apps RSC DRV2 | `0x18220000` / `0x3000` | RSC ID/version, DRV config, IRQ status, 9×TCS CONTROL/STATUS/CMD_ENABLE | `live.dts:5867`; Linux `rpmh-rsc.c` |
| PDC | `0xB220000` / `0x1000` | ID/version (raw), 5 банков `IRQ_ENABLE`, `IRQ_i_CFG` 9 пинов | `live.dts:3626`; Linux `qcom-pdc.c` |
| AOSS QMP | `0xC300000` / `0x1000` | QMP header 0x00–0x3C, mailbox 64 Б по `MCORE_MBOX_OFFSET` | `live.dts:7195`; Linux `qcom_aoss.c` |

cmd-db маппится **только если** `0x80860000..+0x20000` целиком входит в
`MmGetPhysicalMemoryRanges()`. Если Windows не описывает эту DRAM как RAM —
драйвер не трогает окно и пишет `CmdDb_Err=0xE0000011` (`NOTRAM`).

**Не читается:** `0xB490000`, `0xB290000` (WHEA 0x124 по журналу),
`0x18200000`, `0x18210000`, `0x17C000F0`; контекст qcpep — не MMIO.

## Формат реестра

Всё — в `HKLM\SYSTEM\CurrentControlSet\Services\elishobs\Snap` (DWORD, если не
указано иное). Дублируется `Obs_Err` в корне службы.

### Метаданные

| Значение | Тип | Смысл |
|---|---|---|
| `Snap_T` | QWORD | FILETIME (UTC) снимка |
| `Snap_Valid` | DWORD | 1 — все 4 раздела прочитаны без ошибок |
| `Snap_Partial` | DWORD | 1 — хотя бы один раздел валиден |
| `Snap_Sections` | DWORD | битовая маска: 1=cmd-db, 2=RSC, 4=PDC, 8=AOSS |
| `Obs_Err` | DWORD | первый код ошибки (0 — успех) |
| `Snap_OneShotCfg` | DWORD | значение `OneShot` на старте |
| `Snap_Requested` | DWORD | был ли `Snap=1` |
| `Snap_Skipped` | DWORD | 1 — снимок не делался (`OneShot=0` и `Snap=0`) |
| `Snap_GuardBlocked` | DWORD | 1 — старт заблокирован Guard |
| `Snap_DriverVer` | DWORD | `0x00010000` |

### cmd-db

| Значение | Тип | Смысл |
|---|---|---|
| `CmdDb_Magic`, `CmdDb_Version` | DWORD | `0x0C0330DB`, версия БД |
| `CmdDb_Checksum`, `CmdDb_Reserved` | DWORD | поля заголовка |
| `CmdDb_InRam` | DWORD | 1 — окно в RAM-карте Windows |
| `CmdDb_Pa`, `CmdDb_Size` | DWORD | `0x80860000`, `0x20000` |
| `CmdDb_Slaves`, `CmdDb_Entries`, `CmdDb_Stored` | DWORD | число slave / всего / сохранено записей |
| `CmdDb_Truncated` | DWORD | 1 — записей > 512, сохранены первые 512 |
| `CmdDb_Bounds`, `CmdDb_SlvMismatch` | DWORD | ошибки границ / несовпадение `rsc.slv_id` и `(addr>>16)&7` |
| `CmdDb_Slv<i>_Id/_Cnt/_Ver/_HdrOff/_DataOff/_Name` | DWORD/SZ | заголовок slave `i` (0..7) |
| `CmdDb_Table` | BINARY | `{u32 magic; u32 version; u32 count; u32 stored;}` + записи `{u8 id[8]; u32 addr; u32 len; u32 off; u32 slv; u32 addr_slv;}` |
| `CmdDb_Text` | SZ | таблица `0xADDR id slv=G/A len=N off=0xNNNN` |
| `CmdDb_MC0_Addr`, `CmdDb_SH0_Addr`, `CmdDb_ACV_Addr`, `CmdDb_ALC_Addr`, `CmdDb_MM0..2_Addr`, `CmdDb_SH4_Addr`, `CmdDb_cx.lvl_Addr`, `CmdDb_mx.lvl_Addr`, `CmdDb_xo.lvl_Addr` | DWORD | прямой ответ «имя → addr» |
| `CmdDb_<имя>_Found` | DWORD | 1 — имя найдено |

### Apps RSC (DRV2)

`Rsc_Id`, `Rsc_Major`, `Rsc_Minor`, `Rsc_SolverCfg`, `Rsc_ParentCfg`,
`Rsc_IrqEnable`, `Rsc_IrqStatus`, `Rsc_CmdWait`, `Rsc_Control`, `Rsc_Status`,
`Rsc_MaxTcs`, `Rsc_Ncpt`, `Rsc_TcsOffset` (`0xD00`), `Rsc_TcsStride` (`0x2A0`),
`Rsc_ActiveCnt`/`SleepCnt`/`WakeCnt`/`ControlCnt` (`2/3/3/1`), `Rsc_TcsNum`.

Для каждого TCS `i` (0..8): `Tcs<i>_Type` (0=SLEEP, 1=WAKE, 2=ACTIVE,
3=CONTROL), `Tcs<i>_Control`, `Tcs<i>_Status`, `Tcs<i>_CmdEnable`,
`Tcs<i>_Amc` (бит 0 — `ENABLE` (BIT16), бит 1 — `TRIGGER` (BIT24)).

Смещения DRV/TCS выбираются по `Rsc_Major`: 2 → v2.7 (`0x14/0x18/0x1C`),
3 → v3.0 (`0x24/0x28/0x2C`). При другой major TCS не читаются
(`Rsc_Err=0xE0000021`).

### PDC

`Pdc_IdRaw`, `Pdc_VerRaw` — **сырые** слова `+0x00/+0x04` (в Linux
`qcom-pdc.c` констант ID/version нет; трактовка — гипотеза, см. REPORT).
`Pdc_EnableBank0..4` — банки `IRQ_ENABLE_BANK (0x10 + 4*i)`, покрывают пины 0..159.
`Pdc_PinMax=137`, `Pdc_Banks=5`.

Для пинов `1,14,15,17,51,67,73,91,95`:
`Pdc_Pin<N>_En` (бит enable), `Pdc_Pin<N>_Cfg` (`IRQ_i_CFG & 7`),
`Pdc_Pin<N>_Gsiv`. `Pdc_Text` — человекочитаемая таблица с типом
(`LEVEL_LOW/EDGE_FALLING/LEVEL_HIGH/EDGE_RISING/EDGE_DUAL`).

### AOSS / AOP QMP

`Aoss_Magic` (`0x4D41494C`), `Aoss_Version` (1), `Aoss_Features`,
`Aoss_UCore*`/`Aoss_MCore*` (link/channel state, ack, mbox size/offset).
Если magic/version/bounds в порядке: `Aoss_Msg` (BINARY 64 Б),
`Aoss_MsgLen`, `Aoss_MsgStable`, `Aoss_Text` (ASCII), `Aoss_LoadStateSeen`
(1 — в 64 Б встретился токен `load_state`).

## Коды ошибок (`Obs_Err` и `<Раздел>_Err`)

| Код | Значение |
|---|---|
| `0x00000000` | успех |
| `0xE0000001` | `Guard=1` при старте: MMIO не читался, драйвер вернул Code 10 |
| `0xE0000003` | не создался подключ `Snap` (пишется в корень службы) |
| `0xE0000004` | не выделилась память под снимок |
| `0xE0000005` | не удалось записать/сбросить `Guard` (MMIO не трогали) |
| `0xE0000010` | cmd-db: не замапилось окно |
| `0xE0000011` | cmd-db: окно не в RAM-карте Windows — **безопасный отказ** |
| `0xE0000012` | cmd-db: неверная магия |
| `0xE0000013` | cmd-db: выход за границы / битые заголовки |
| `0xE0000014` | cmd-db: 0 записей |
| `0xE0000020` | RSC: не замапилось окно |
| `0xE0000021` | RSC: неизвестная major-версия (TCS не читались) |
| `0xE0000022` | RSC: `max_tcs` меньше ожидаемого |
| `0xE0000030` | PDC: не замапилось окно |
| `0xE0000031` | PDC: все слова `0xFFFFFFFF` (похоже на bus error/нет блока) |
| `0xE0000040` | AOSS: не замапилось окно |
| `0xE0000041` | AOSS: неверная магия QMP |
| `0xE0000042` | AOSS: версия QMP не 1 |
| `0xE0000043` | AOSS: mbox offset/size вне 0x1000 |

## Проверка снимка

```powershell
$p = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishobs\Snap
$p | Format-List Snap_*, Obs_Err, CmdDb_*, Rsc_*, Pdc_*, Aoss_*
[DateTime]::FromFileTimeUtc([int64]$p.Snap_T)
```

Ожидание (ФАКТ — формат, ГИПОТЕЗА — значения):

- `Snap_Sections = 0xF`, `Snap_Valid = 1` — все четыре окна прочитаны.
- `CmdDb_Magic = 0x0C0330DB`; `CmdDb_Entries` > 0; `CmdDb_MC0_Found=1` и т.п.
- `Rsc_Major` = 2 или 3; `Rsc_TcsNum = 9`; `Tcs0_Type=2`, `Tcs2_Type=0`,
  `Tcs5_Type=1`, `Tcs8_Type=3`.
- `Pdc_Pin1_En` — 1, если PDC1 взведён XBL/UEFI; это и есть ответ на главный
  вопрос wake-sources. `Pdc_Pin1_Cfg` — полярность/триггер.
- `Aoss_Magic = 0x4D41494C`, `Aoss_Version = 1`; `Aoss_MCoreMboxOff/Size` —
  реальные параметры QMP. Если Windows не подняла QMP, magic может быть 0 —
  это тоже факт (AOP-канал не инициализирован).

Если `CmdDb_Err = 0xE0000011` — область не в RAM-карте Windows; это
**безопасный** результат, не повторять вслепую. Для чтения понадобится другой
метод (например, ACPI-окно или драйвер, которому firmware отдала регион).

## Первый запуск под kd

1. Убедиться, что `Guard=0`, `OneShot=1`, `Snap=0`.
2. Загрузиться под kd (по RUNBOOK; kd — **до** загрузки Windows).
3. В kd:
   ```
   bu nt!MmMapIoSpaceEx
   g
   ```
   Должно быть не более 4 вызовов (cmd-db, RSC, PDC, AOSS); после каждого
   проверять `kv`/`r` и отсутствие WHEA. Альтернатива без символов elishobs:
   `!drvobj elishobs 7`, `!devobj \Driver\elishobs`.
4. После старта: `!drvobj elishobs 7`, `!devnode 0 1` — устройство запущено,
   Code 10 нет.
5. Снять снимок через SSH/PowerShell (команды выше). **Не** читать
   `0xB490000`/`0xB290000` в kd.
6. Если был bugcheck — следующая загрузка увидит `Guard=1` и не тронет MMIO.
   Разбор: `!whea`, `!analyze -v`; сброс Guard — ниже.

## Откат / снятие

1. Остановить/удалить устройство:
   ```
   pnputil /disable-device ROOT\ELISHOBS\0000
   ```
   (или `pnputil /remove-device ROOT\ELISHOBS\0000`).
2. Удалить Enum и class-ключ: запустить `elishobs_system.cmd uninstall` через
   schtasks (как шаг 3, аргумент `uninstall`), дождаться `.done`.
3. Удалить службу и файл:
   ```
   reg delete HKLM\SYSTEM\CurrentControlSet\Services\elishobs /f
   del %SystemRoot%\System32\drivers\elishobs.sys
   ```
   (вернуть `.old`, если был).
4. Если драйвер уронил систему и стартует с Code 10 / `0xC0000182` (`Guard=1`):
   ```
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishobs /v Guard /t REG_DWORD /d 0 /f
   pnputil /restart-device ROOT\ELISHOBS\0000
   ```

## Важно

- Драйвер **ничего не пишет в MMIO**: только `MmMapIoSpaceEx(PAGE_READONLY|PAGE_NOCACHE)`
  и `READ_REGISTER_*`. Нет `WRITE_REGISTER_*`, нет IOCTL, нет таймеров.
- `Guard` — единственное значение с `ZwFlushKey`; снимок пишется без flush
  (требование ТЗ). После жёсткого сброса значения могут отсутствовать/устареть.
- `0xB490000`/`0xB290000` не трогаются (WHEA 0x124 по журналу).
- PDC читается только в объёме ID/version + enable-банки + cfg девяти пинов;
  `IRQ_STATUS`/`CLEAR` и запись не используются.
- qcpep-контекст не читается — это задача kd, не observer.
