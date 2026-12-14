# elishobs — read-only observer SM8250 (cmd-db / Apps RSC / PDC / AOSS)

Дата: 2026-11-06. Рабочий каталог: `C:\elish-pc\work\dev\elishobs`.
Статус: **написано и собрано, на планшете НЕ запускалось, не подписывалось.**

## 0. Короткий итог

Сделан WDM-драйвер `elishobs.sys` (ARM64, root-enumerated `ROOT\ELISHOBS`) —
наблюдатель только для чтения. При старте устройства он один раз снимает:

1. **cmd-db** (`0x80860000/0x20000`) — магия, версия, 8 slave-заголовков,
   таблица записей `id[8] → addr / slave_id / aux`;
2. **Apps RSC DRV2** (`0x18220000`, `tcs-offset 0xD00`) — версия RSC, DRV-статус,
   CONTROL/STATUS/CMD_ENABLE/AMC-биты всех 9 TCS;
3. **PDC** (`0xB220000`) — сырые ID/version, 5 банков `IRQ_ENABLE`, `IRQ_i_CFG`
   девяти wake-пинов (power/PM8150 PON, USB 14/15/17, hall 51/95, BT 67,
   touch 73, Wi-Fi 91);
4. **AOSS QMP** (`0xC300000`) — заголовок msgram, mailbox offset/size и 64-байтовое
   сообщение (если QMP инициализирован), поиск токена `load_state`.

Результат — в `HKLM\SYSTEM\CurrentControlSet\Services\elishobs\Snap\*`.
Ни одной записи в MMIO, ни IOCTL, ни таймеров. `Guard=1` пишется с `ZwFlushKey`
до первого чтения; при аварии следующая загрузка MMIO не трогает. `OneShot=1`
по умолчанию: один снимок за старт.

Сборка: `clang 21.1.5` + `lld-link 21.1.5`, WDK `10.0.28000.2526`,
`out\elishobs.unsigned.sys`, 31 744 байта, SHA1
`dda82dc364ff233fa0fd92386222a7f9e65bce67`.

---

## 1. Что сделано (файлы)

| Файл | Что |
|---|---|
| `src\elishobs.c` | исходник драйвера (1247 строк), WDM, только чтение |
| `elishobs.inf` | INF: `ROOT\ELISHOBS`, System, demand-start |
| `elishobs_system.cmd` | создание/удаление Enum-узла от SYSTEM (по шаблону elishsleepst) |
| `build-elishobs.ps1` | нативная сборка clang/LLD, `out\*, build.log, sha1` |
| `INSTALL.md` | установка, формат реестра, коды ошибок, первый запуск под kd, откат |
| `out\elishobs.unsigned.sys` | собранный драйвер (не подписан) |
| `out\elishobs.obj`, `out\elishobs.map` | объект/карта |
| `out\pe.txt` | `llvm-readobj`: ARM64/native/imports |
| `build.log` | полный лог сборки |
| `sha1`, `sha1.txt` | SHA1 sys/source/build |

Оригиналы в `C:\elish-pc` (кроме этого каталога) не изменялись. Секреты,
`C:\kd\in.txt`, ssh/scp/adb/fastboot/kd, подпись и веб не использовались.

---

## 2. Allowlist: что и почему читается

Все физические адреса — только из этой таблицы; длина каждого окна мала
(страница/несколько страниц), все доступы — `READ_REGISTER_ULONG/USHORT`.

| # | Окно | PA / размер | Что читаем | Источник (ФАКТ) |
|---|---|---|---|---|
| 1 | cmd-db | `0x80860000` / `0x20000` | header `0x00..0x8F`, 8×`rsc_hdr` (`0x08+16*i`), записи по `0x90+hdr+24*j` | `data\share\live.dts:39945-39949` (`qcom,cmd-db`, `no-map`); Linux `cmd-db.c:30-74,95,106-120` |
| 2 | Apps RSC DRV2 | `0x18220000` / `0x3000` | `+0x00` ID (он же IRQ_ENABLE), `+0x04` IRQ_STATUS/SOLVER, `+0x0C` PARENT_CFG, `+0x10/0x14/0x18/0x1C` (v2.7) или `+0x20/0x24/0x28/0x2C` (v3.0); TCS `i` по `0xD00 + 0x2A0*i` — CONTROL/STATUS/CMD_ENABLE | `live.dts:5868-5876` (`drv-id 2`, `tcs-offset 0xD00`); Linux `rpmh-rsc.c:47-64,156-192,194-204` |
| 3 | PDC | `0xB220000` / `0x1000` | `+0x00/+0x04` (сырые ID/version, ГИПОТЕЗА), `IRQ_ENABLE_BANK=0x10+4*b` (b=0..4), `IRQ_i_CFG=0x110+4*pin` для 9 пинов | `live.dts:3627-3634`; Linux `qcom-pdc.c:31-32,54-74`; пины — `20261106-154238-wake-sources.answer.md:63-75` |
| 4 | AOSS QMP | `0xC300000` / `0x1000` | QMP header `0x00..0x3C`, mailbox `[MCORE_MBOX_OFFSET, +64]` | `live.dts:7196-7208` (`reg c300000/0x1000`, `msgram`); Linux `qcom_aoss.c:16-44,93-143` |

### 2.1. Почему эти окна считаются безопасными

- **cmd-db**: DRAM reserved-memory, помечена `no-map` в DT. Драйвер **сначала**
  проверяет, что весь диапазон `0x80860000..+0x20000` покрыт
  `MmGetPhysicalMemoryRanges()` (карта ОЗУ Windows). Если нет — окно не
  маппится, пишется `CmdDb_Err=0xE0000011` (`NOTRAM`). Это ровно требование ТЗ
  «если область недоступна (не в карте ОЗУ/зарезервирована) — безопасно вернуть
  ошибку с кодом».
- **Apps RSC DRV2**: другое ядро RSC (`drv-0/1`) не трогается; читаются только
  регистры статуса/конфигурации DRV2 и TCS. Linux-драйвер сам читает эти же
  регистры (`rpmh-rsc.c:206-215`), layout выбирается по version в `+0x00`
  (`rpmh-rsc.c:1070-1079`). При неизвестной major-версии TCS не читаются —
  `Rsc_Err=0xE0000021`.
- **PDC**: только `ID/version` (сырые), `IRQ_ENABLE` и `IRQ_i_CFG`. Ни
  `IRQ_STATUS`, ни `IRQ_CLEAR`, ни записи. Linux `qcom-pdc.c:54-74` читает
  enable-банк тем же `readl_relaxed`, а `IRQ_i_CFG` — обычный RW-регистр
  (`qcom-pdc.c:172-178,225`). Берём 5 банков (0..159) и 9 конфигов, а не весь
  блок 0x30000.
- **AOSS QMP**: страница `0xC300000` уже используется `elishsleepst` для RPM
  stats (`elishsleepst.c:40-54,119-138`); читаем только QMP-заголовок и mailbox
  по offset/size из самого заголовка, с проверкой `offset%4==0`,
  `size>=64`, `offset+64<=0x1000`.

### 2.2. Что НЕ читается (сознательно)

| Адрес | Причина | Доказательство |
|---|---|---|
| `0xB490000`, `0xB290000` | PDC/GMU/XBL-регион; чтение давало WHEA `0x124` | `docs\SETUP-LOG.md:285-286`; `docs\memory\project-elish-mu-silicium.md:151`; `docs\CHECKPOINT.md:271`; `work\deepseek\20261106-154510-crutch-inventory.answer.md:160` |
| `0x18200000`, `0x18210000` | другие RSC DRV (drv-0/1), не наш | `live.dts:5871` (три окна); ТЗ — только DRV2 |
| `0x17C000F0` | PDC GIC-SPI config, для снимка не нужен | `live.dts:3629` |
| qcpep-контекст | это не MMIO; задача kd | ТЗ, п.5 |

`0xB490000` в коде не встречается ни как константа, ни как вычисление.

---

## 3. Форматы и логика разбора

### 3.1. cmd-db

**ФАКТ** (Linux `v6.6\drivers\soc\qcom\cmd-db.c:30-74`):

```
cmd_db_header (0x00):  u32 version; u8 magic[4]; rsc_hdr header[8];
                       u32 checksum; u32 reserved; u8 data[];
rsc_hdr (16 B):        u16 slv_id; u16 header_offset; u16 data_offset;
                       u16 cnt; u16 version; u16 reserved[3];
entry_header (24 B):   u8 id[8]; u32 priority[2]; u32 addr;
                       u16 len; u16 offset;
magic = db 30 03 0c
```

- `header_offset`/`data_offset` — от `cmd_db_header->data`, т.е. от абсолютного
  `0x90` (`cmd-db.c:106-120`).
- `addr`: slave_id — старшие биты `(addr >> 16) & 7` (`cmd-db.c:230-242`).
- `rsc_hdr.slv_id` — тип slave: `ARC=3, VRM=4, BCM=5`
  (`include\soc\qcom\cmd-db.h:11-16`); драйвер пишет и `rsc.slv_id`, и
  `(addr>>16)&7`, а расхождения считает в `CmdDb_SlvMismatch`.
- Имя — ровно 8 байт, не C-строка; короткие имена дополнены нулями
  (`cmd-db.c:155` `strncpy(query,id,8)`).

Драйвер:
- проверяет `magic == 0x0C0330DB`, пишет `CmdDb_Version/Magic/Checksum`;
- для каждого `slv_id != 0` проверяет `header_offset`, `cnt*24` и `data_offset`
  **до** чтения; битые заголовки не читаются, счётчик `CmdDb_Bounds`;
- читает до 512 записей (лишние — `CmdDb_Truncated=1`, но `CmdDb_Entries`
  считает все);
- складывает `CmdDb_Table` (BINARY: 16-байтовый заголовок + 28-байтовые записи
  `id[8], addr, len, off, rsc_slv, addr_slv`) и `CmdDb_Text` (REG_SZ);
- отдельно пишет `CmdDb_<имя>_Found/_Addr` для `MC0, SH0, ACV, ALC, MM0..2,
  SH4, cx.lvl, mx.lvl, xo.lvl` — это прямые ответы для PEP.

**Ожидание:** `CmdDb_Magic=0x0C0330DB`, `CmdDb_Entries>0`, `MC0_Found=1`.
**ГИПОТЕЗА:** конкретные `addr` совпадут с DT/`cmd-db`; проверится на живой
системе. **Если `NOTRAM`** — это факт «Windows не отдаёт регион», а не ошибка
разбора; повторять вслепую нельзя.

### 3.2. Apps RSC (DRV2)

**ФАКТ** (`rpmh-rsc.c`):

- `RSC_DRV_ID = 0` (`:40`), version: major `(id>>16)&0xFF`, minor `(id>>8)&0xFF`
  (`:1070-1074`).
- Регистры v2.7: IRQ_ENABLE `0x00`, IRQ_STATUS `0x04`, WAIT `0x10`,
  CONTROL `0x14`, STATUS `0x18`, CMD_ENABLE `0x1C` (`:156-173`).
- Регистры v3.0: WAIT `0x20`, CONTROL `0x24`, STATUS `0x28`, CMD_ENABLE `0x2C`
  (`:175-192`).
- TCS: `tcs_base = base + tcs_offset`; шаг TCS = 672 = `0x2A0`
  (`:157,197`); `tcs_config` — пары `(type,count)`, типы
  `SLEEP=0, WAKE=1, ACTIVE=2, CONTROL=3` (`include\dt-bindings\soc\qcom,rpmh-rsc.h:9-12`).
- DT: `tcs-config = <0x02 0x02 0x00 0x03 0x01 0x03 0x03 0x01>` → ACTIVE 2,
  SLEEP 3, WAKE 3, CONTROL 1 (`live.dts:5876`), всего 9 TCS.
- `TCS_AMC_MODE_ENABLE=BIT(16)`, `TRIGGER=BIT(24)` (`:84-85`).

Драйвер читает `Rsc_Id/Major/Minor`, `Rsc_SolverCfg` (=IRQ_STATUS word),
`Rsc_ParentCfg`, `Rsc_IrqEnable` (=ID word), `Rsc_IrqStatus`, `Rsc_CmdWait`,
`Rsc_Control`, `Rsc_Status`, `Rsc_MaxTcs`, `Rsc_Ncpt`; затем для TCS 0..8 —
`Tcs<i>_Control/Status/CmdEnable/Amc` и `Tcs<i>_Type` (2,2,0,0,0,1,1,1,3).

**ФАКТ:** `+0x00` — одновременно `RSC_DRV_ID` и `RSC_DRV_IRQ_ENABLE`
(`rpmh-rsc.c:40,161`), а `+0x04` — `DRV_SOLVER_CONFIG` и `RSC_DRV_IRQ_STATUS`
(`:159,162`). Поэтому в реестре `Rsc_Id` и `Rsc_IrqEnable` — одно и то же слово,
`Rsc_SolverCfg` и `Rsc_IrqStatus` — тоже. Это не ошибка, а особенность карты.

**Ожидание:** `Rsc_Major` = 2 или 3, `Rsc_TcsNum=9`, `Rsc_ActiveCnt=2` и т.д.
**ГИПОТЕЗА:** на этой прошивке, скорее всего, v2.7; точный major/minor даст
первый запуск.

### 3.3. PDC

**ФАКТ** (`qcom-pdc.c`):

- `IRQ_ENABLE_BANK = 0x10`, `IRQ_i_CFG = 0x110`, `pdc_reg_read(reg,i) =
  readl(base + reg + i*4)` (`:31-32,54-57`).
- enable-бит пина `pin_out`: `index=pin/32`, `mask=pin%32` (`:59-74`).
- `IRQ_i_CFG` — 3-битный тип: `LEVEL_LOW=0, EDGE_FALLING=2, LEVEL_HIGH=4,
  EDGE_RISING=6, EDGE_DUAL=7` (`:172-178`).

DT: `qcom,pdc-ranges = <0 0x1e0 0x5e  0x5e 0x261 0x1f  0x7d 0x3f 1  0x7e 0x2cc 0x0c>`
(`live.dts:3630`). GSIV = parent_base + (pin-pin_base) + 32.

Пины (ФАКТ из `wake-sources:63-75`):

| Источник | PDC pin | GIC SPI | GSIV |
|---|---:|---:|---:|
| PM8150 PON / SPMI (`DT:4114`) | 1 | 0x1E1 | 0x201 |
| USB DP / DM / SS | 14 / 15 / 17 | 0x1EE / 0x1EF / 0x1F1 | 0x20E / 0x20F / 0x211 |
| Hall GPIO121 | 51 | 0x213 | 0x233 |
| BT GPIO19 | 67 | 0x223 | 0x243 |
| Touch GPIO39 | 73 | 0x229 | 0x249 |
| Wi-Fi GPIO81 | 91 | 0x23B | 0x25B |
| Hall GPIO110 | 95 | 0x262 | 0x282 |

Драйвер читает `Pdc_IdRaw/Pdc_VerRaw` (`+0x00/+0x04`), 5 банков enable
(`0x10..0x20`), и для каждого из 9 пинов — `En`, `Cfg`, `Gsiv`.
`Pdc_Text` — таблица с типом.

**ГИПОТЕЗА:** `+0x00/+0x04` — ID/version PDC. В Linux `qcom-pdc.c` таких
констант нет; поэтому поля названы `Raw`, а в отчёте они не трактуются как
«правильные» до проверки. **ФАКТ:** enable-биты и cfg-регистры — ровно те,
которые использует Linux.

### 3.4. AOSS / AOP QMP

**ФАКТ** (`qcom_aoss.c:16-44`):

```
+0x00 MAGIC (0x4D41494C "mail")   +0x04 VERSION (1)   +0x08 FEATURES
+0x0C/10/14/18 UCore link/ch state, ack
+0x1C/20 UCore mbox size/offset
+0x24/28/2C/30 MCore link/ch state, ack
+0x34/38 MCore mbox size/offset
```

`qmp_open()` проверяет magic/version и берёт `offset/size` из `+0x38/+0x34`
(`qcom_aoss.c:118-143`); сообщение — 64 байта, первый u32 — длина
(`qcom_aoss.c:200-262`; `QMP_MSG_LEN=64`).

Драйвер читает header, пишет `Aoss_Magic/Version/Features` и все state-поля.
Только если magic/version верны и `offset/size` проходят bounds, читает 64 байта
дважды (проверка стабильности), пишет `Aoss_Msg`, `Aoss_MsgLen`,
`Aoss_MsgStable`, `Aoss_Text`, `Aoss_LoadStateSeen`.

**ГИПОТЕЗА:** Windows может не поднимать QMP (нет AOP-драйвера) — тогда
`Aoss_Magic` может быть 0/мусор, и `Aoss_Valid=0`. Это тоже полезный факт:
канал AOP не инициализирован, и `load_state` из Windows сейчас не отправить.

---

## 4. Безопасность

### 4.1. Только чтение

- В коде нет `WRITE_REGISTER_*`, `WRITE_PORT_*`, `MmMapIoSpace` с записью,
  нет store в `M->Va`.
- Все MMIO-доступы — `READ_REGISTER_ULONG` / `READ_REGISTER_USHORT`
  (`src\elishobs.c:189-211`).
- Проверка по исходнику: `grep` на `WRITE_REGISTER` даёт только комментарий
  (`src\elishobs.c:14`).
- В импортах PE нет ни одной write-функции; только `MmMapIoSpaceEx`,
  `MmUnmapIoSpace`, `MmGetPhysicalMemoryRanges` и реестровые `Zw*`
  (`out\pe.txt`).

### 4.2. Guard

- `Guard=1` пишется **до** первого MMIO-чтения и **flushes** через
  `ZwFlushKey` (`src\elishobs.c:408-419,1048-1060`). Если запись/флаш не
  удалась — MMIO не трогается, `Obs_Err=0xE0000005`.
- При старте, если `Guard=1`, драйвер не читает ничего, пишет
  `Obs_Err=0xE0000001` и возвращает `STATUS_DEVICE_CONFIGURATION_ERROR`
  (`0xC0000182`, Code 10) — как в `elishsleepst.c:501-506`.
- `OneShot=1` (по умолчанию) — после единственной попытки Guard снимается,
  даже если данные невалидны (как `elishsleepst.c:521-527`).
- При `OneShot=0` и ошибке Guard остаётся 1; следующий старт блокируется.
  Таймеров в v1 нет, поэтому это только защита от повторного запуска.
- `Stop` снимает Guard при чистой остановке (`src\elishobs.c:1089-1103`).

### 4.3. Почему нельзя «поймать» STATUS_ACCESS_VIOLATION

Для MMIO на ARM64 нет безопасного try/except: неверное физическое окно даёт
SError/WHEA/bugcheck, а не NTSTATUS. Поэтому в драйвере нет «пробных» чтений:
каждый адрес — из allowlist, длины малы, а cmd-db дополнительно проверяется по
RAM-карте. Если окно всё же окажется не тем — Guard не даст повторить чтение
на следующей загрузке.

### 4.4. Ограничения первой версии

- Нет IOCTL: «по запросу» — `Snap=1` + рестарт устройства.
- Нет таймера/DPC/work item: только один синхронный снимок в `Start`.
- Нет записи в MMIO, нет попыток «починить» PDC/RSC.
- qcpep-контекст не читается.

---

## 5. Формат реестра (кратко)

Ключ: `HKLM\SYSTEM\CurrentControlSet\Services\elishobs\Snap`.
`Obs_Err` дублируется в корне службы.

- Мета: `Snap_T` (QWORD FILETIME), `Snap_Valid`, `Snap_Partial`,
  `Snap_Sections` (1=cmd-db, 2=RSC, 4=PDC, 8=AOSS), `Obs_Err`,
  `Snap_OneShotCfg`, `Snap_Requested`, `Snap_Skipped`, `Snap_GuardBlocked`.
- cmd-db: `CmdDb_Magic/Version/Checksum/Reserved/InRam/Pa/Size/Slaves/Entries/
  Stored/Truncated/Bounds/SlvMismatch`, `CmdDb_Slv<i>_*`, `CmdDb_Table` (BINARY),
  `CmdDb_Text` (SZ), `CmdDb_<имя>_Found/_Addr`.
- RSC: `Rsc_*`, `Tcs<i>_Type/Control/Status/CmdEnable/Amc`.
- PDC: `Pdc_IdRaw/VerRaw/EnableBank0..4/PinMax/Banks`, `Pdc_Pin<N>_En/Cfg/Gsiv`,
  `Pdc_Text`.
- AOSS: `Aoss_Magic/Version/Features/UCore*/MCore*/Msg/MsgLen/MsgStable/Text/
  LoadStateSeen`.

Полная таблица — `INSTALL.md`, раздел «Формат реестра».

---

## 6. Сборка

### 6.1. Команда и окружение

```
powershell -NoProfile -ExecutionPolicy Bypass -File .\build-elishobs.ps1
clang 21.1.5 (C:\Program Files\LLVM\bin\clang.exe)
lld-link 21.1.5
WDK  microsoft.windows.wdk.arm64.10.0.28000.2526
SDK  microsoft.windows.sdk.cpp.10.0.28000.2957
```

Флаги — как в `work\dev\thermal-ctl3\build-tc3.ps1`:
`--target=aarch64-pc-windows-msvc /c /kernel /GS- /O2 /Zl /W3 /Gy`,
`/DRIVER /SUBSYSTEM:NATIVE,10.0 /MACHINE:ARM64 /NODEFAULTLIB /RELEASE /OPT:REF`.

### 6.2. Артефакты

| Артефакт | Размер | SHA1 |
|---|---:|---|
| `out\elishobs.unsigned.sys` | 31 744 | `dda82dc364ff233fa0fd92386222a7f9e65bce67` |
| `src\elishobs.c` | — | `8168e6bb00c0580ebc2da18af0ecda8bcc5e08b9` |
| `build-elishobs.ps1` | — | `60808da7f3cb9d540ae21d42e4564d7b774d095e` |

`build.log`: `clang exit: 0`, `lld-link exit: 0`; предупреждения — только из
заголовков WDK (`__declspec(intrin_type)`, forward enum, и т.п.), в
`elishobs.c` предупреждений нет.

### 6.3. PE

`out\pe.txt` (`llvm-readobj --file-headers --coff-imports`):

- `Format: COFF-ARM64`, `Machine: IMAGE_FILE_MACHINE_ARM64 (0xAA64)`;
- `Subsystem: IMAGE_SUBSYSTEM_NATIVE (0x1)`;
- `AddressOfEntryPoint: 0x1000` (`DriverEntry`), `SizeOfImage: 0xC000`;
- импорты — только `ntoskrnl.exe`: `ExAllocatePool2`, `ExFreePoolWithTag`,
  `IoAttachDeviceToDeviceStack`, `IoCreateDevice`, `IoDeleteDevice`,
  `IoDetachDevice`, `IoForwardIrpSynchronously`, `IofCallDriver`,
  `IofCompleteRequest`, `MmGetPhysicalMemoryRanges`, `MmMapIoSpaceEx`,
  `MmUnmapIoSpace`, `PoCallDriver`, `PoStartNextPowerIrp`, `RtlCompareMemory`,
  `RtlCopyUnicodeString`, `RtlInitUnicodeString`, `ZwClose`, `ZwCreateKey`,
  `ZwFlushKey`, `ZwOpenKey`, `ZwQueryValueKey`, `ZwSetValueKey`.

Нет `WRITE_REGISTER_*`, нет `hal.dll`-импортов, нет CRT.

### 6.4. Компиляционные проверки

В коде стоят `C_ASSERT`:
`sizeof(CMDDB_TBL_HDR)==16`, `sizeof(CMDDB_REC)==28`,
`RSC_TCS_OFF + 9*RSC_TCS_STRIDE + 0x30 <= SZ_RSC`,
`PDC_IRQ_CFG + 137*4 + 4 <= SZ_PDC` (`src\elishobs.c:160-163`).
Это гарантирует, что разбор не выйдет за `0x3000`/`0x1000` при заданных
константах.

---

## 7. Риски и что с ними делать

| Риск | Оценка | Митигация |
|---|---|---|
| SError/WHEA при чтении окна, которое реально не backed | средний | allowlist, первый запуск под kd, Guard, один снимок; `0xB490000` не трогаем |
| cmd-db не в RAM-карте Windows | высокий (вероятно) | `MmGetPhysicalMemoryRanges` → `NOTRAM`, окно не мапится |
| RSC/PDC/AOP в power-collapse, чтение «висит» | средний | один снимок, Guard; под kd видно, где остановилось |
| PDC read имеет побочный эффект | низкий | только ID/version/enable/cfg; Linux читает те же регистры |
| Guard не запишется | низкий | `GuardSet` проверяет статус, при ошибке MMIO не трогается |
| `Snap=1` не сбросится | низкий | сброс без flush; при следующем старте снимок повторится |
| Неверная трактовка PDC ID/version | низкий | поля названы `Raw`; выводы — только после сверки |
| `CmdDb_Table` > 512 записей | низкий | `Truncated=1`, первые 512 сохранены |

---

## 8. План первого запуска (под kd)

1. Координатор: подписать `elishobs.sys`/`.cat`, проверить testsigning; бэкап
   `win` уже есть по правилам проекта.
2. Установить по `INSTALL.md`; выставить `Guard=0`, `OneShot=1`, `Snap=0`.
3. Загрузиться **под kd** (kd запущен до загрузки Windows).
4. В kd:
   ```
   bu nt!MmMapIoSpaceEx
   g
   ```
   Ожидание: не более 4 вызовов (cmd-db, RSC, PDC, AOSS). После каждого —
   `kv`/`r`; при остановке понять, какое окно. Затем `!drvobj elishobs 7`,
   `!devnode 0 1` — устройство запущено, Code 10 нет.
5. Снять снимок по SSH/PowerShell:
   ```
   $p=Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishobs\Snap
   $p | Format-List Snap_*, Obs_Err, CmdDb_*, Rsc_*, Pdc_*, Aoss_*
   ```
   Сохранить в `work\runs\...` (координатор).
6. Если bugcheck: `!whea`, `!analyze -v`, `!errrec`; **не** читать
   `0xB490000`/`0xB290000`. После разбора — `Guard=0` вручную.
7. Сверить: `CmdDb_MC0_Addr` и др. с DT/Linux; `Rsc_Major` с ожиданием v2.7;
   `Pdc_Pin1_En` — главный ответ по wake; `Aoss_Magic` — поднят ли QMP.
8. Только после успешного снимка — обсуждать `OneShot=0`/`Snap=1` и следующие
   фазы PEP.

**Аварийный выход:** long-press PON 10–15 с (аппаратный reset); kd/SSH не
гарантия при зависшем SoC.

---

## 9. Что это даёт проекту PEP (ответы)

| Вопрос PEP | Что даст снимок |
|---|---|
| Таблица `cmd-db` совпадает с DT? | `CmdDb_Table`, `CmdDb_<имя>_Addr`, `CmdDb_SlvMismatch` |
| Какие BCM/уровни нужны для ICB? | `MC0, SH0, ACV, ALC, MM0..2, SH4`, `cx.lvl/mx.lvl/xo.lvl` |
| Версия RSC и layout TCS? | `Rsc_Major/Minor`, `Rsc_TcsStride=0x2A0`, `Tcs<i>_*` |
| TCS сейчас idle/armed? | `Tcs<i>_Amc`, `Tcs<i>_CmdEnable`, `Rsc_IrqStatus` |
| PDC1 (power/PMIC) взведён? | `Pdc_Pin1_En`, `Pdc_Pin1_Cfg` |
| USB/hall/touch/Wi-Fi/BT wake взведены? | `Pdc_Pin14/15/17/51/67/73/91/95_*` |
| Кто программирует PDC — XBL/UEFI или Windows? | baseline enable/cfg до правок PEP |
| AOP QMP поднят? | `Aoss_Magic/Version`, `Aoss_MCoreMboxOff/Size` |
| Есть ли `load_state` в msgram? | `Aoss_LoadStateSeen`, `Aoss_Text` |
| Можно ли вообще читать cmd-db из Windows? | `CmdDb_InRam`, `CmdDb_Err=NOTRAM` |

Это ровно шаг S0 из `20261106-163133-design-clean-pep.answer.md:229,272,365,
376-382`: «снимки стабильны, совпадают с DT», без записи и без риска.

---

## 10. Гипотезы и что ещё не доказано

1. **PDC ID/version** (`+0x00/+0x04`) — ГИПОТЕЗА; в Linux-драйвере этих
   констант нет. Поля названы `Raw`; трактовать только после чтения.
2. **Конкретные адреса cmd-db** — ГИПОТЕЗА до запуска; код только читает и
   сверяет имена.
3. **RSC major/minor** — ГИПОТЕЗА (ожидание v2.7); при v3.0 код
   автоматически переключит offsets.
4. **AOSS QMP инициализирован Windows** — ГИПОТЕЗА; если magic=0, это факт
   «не инициализирован».
5. **Windows RAM-карта покрывает cmd-db** — ГИПОТЕЗА; проверяется
   `MmGetPhysicalMemoryRanges` до маппинга.
6. **Побочные эффекты чтения PDC** — ГИПОТЕЗА об отсутствии; снижена объёмом
   (только ID/enable/cfg девяти пинов), первый запуск под kd.
7. **`0xB490000`** — не читается; причина WHEA 0x124 в журнале, но точный
   механизм (XPU/AOP) не доказан.

---

## 11. Соответствие ограничениям ТЗ

- **Не запускать на планшете** — не запускалось.
- **Не подписывать** — не подписывалось; `out\*.unsigned.sys`.
- **Не трогать оригиналы** — все записи только в
  `C:\elish-pc\work\dev\elishobs`.
- **ssh/scp/adb/fastboot/kd, `C:\kd\in.txt`, secrets, веб** — не использовались.
- **Только чтение MMIO** — подтверждено исходником и импортами PE.
- **Guard/OneShot** — реализованы; Guard с flush, снимок без flush.
- **Ошибки в `Obs_Err`** — есть в `Snap` и в корне службы.
- **Сборка clang/LLD** — есть `out\elishobs.unsigned.sys`, `build.log`, `sha1`.

---

## 12. Источники (локальные)

- `C:\elish-pc\data\share\live.dts`: `3627-3634` (PDC), `4109-4114` (SPMI→PDC1),
  `5868-5877` (apps_rsc), `7196-7208` (AOP QMP), `39945-39949` (cmd-db).
- `C:\elish-pc\data\share\drv\linux-ref\v6.6\drivers\soc\qcom\cmd-db.c`:
  `30-74` (структуры), `95` (magic), `106-120` (offsets), `230-242` (slave_id).
- `...\v6.6\drivers\soc\qcom\rpmh-rsc.c`: `40` (RSC_DRV_ID), `47-64` (enum),
  `84-85` (AMC bits), `156-192` (offset tables), `194-204` (TCS addressing),
  `961-1029` (tcs-config), `1070-1079` (version switch).
- `...\xiaomi-elish-r-oss\drivers\irqchip\qcom-pdc.c`: `31-32` (banks/cfg),
  `54-74` (enable), `172-178` (cfg enum), `225` (set_type).
- `...\v6.6\drivers\soc\qcom\qcom_aoss.c`: `16-44` (QMP map), `93-143`
  (magic/open), `200-262` (send/mailbox).
- `C:\elish-pc\work\dev\aoss-stats\elishsleepst.c`: `19-20` (не читать
  `0xB490000`), `40-54` (адреса), `119-138` (MapIo), `501-527` (Guard/OneShot).
- `C:\elish-pc\work\dev\aoss-stats\INSTALL.md`: `127-136` (безопасность).
- `C:\elish-pc\work\deepseek\20261106-163133-design-clean-pep.answer.md`:
  `117-124` (RSC/cmd-db), `184-196` (PDC), `229,272,365` (S0 observer),
  `376-382` (первые шаги).
- `C:\elish-pc\work\deepseek\20261106-154238-wake-sources.answer.md`:
  `63-75` (PDC pins/GSIV), `78-80` (что заведено), `89-94` (qcpep/PDC).
- `C:\elish-pc\docs\SETUP-LOG.md`: `285-286` (WHEA 0x124).
- `C:\elish-pc\docs\memory\project-elish-mu-silicium.md`: `151`
  (не читать 0xB490000).
- `C:\elish-pc\docs\CHECKPOINT.md`: `271` (то же).
- `C:\elish-pc\work\deepseek\20261106-154510-crutch-inventory.answer.md`:
  `160` (PDC/GMU-регион).

---

## 13. Diff / новые файлы

```
A  src/elishobs.c              (1247 строк)
A  elishobs.inf
A  elishobs_system.cmd
A  build-elishobs.ps1
A  INSTALL.md
A  REPORT.md
A  out/elishobs.unsigned.sys   (31 744 B)
A  out/elishobs.obj
A  out/elishobs.map
A  out/pe.txt
A  build.log
A  sha1 / sha1.txt
```

Старые файлы не перезаписывались; в `C:\elish-pc` вне рабочего каталога
изменений нет.
