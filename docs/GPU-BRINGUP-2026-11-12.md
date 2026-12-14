# GPU qcdx (p1c) — подъём 2026-11-11…12: цепочка стен, обходы, настоящие исправления

Итог за сутки (серии E1c…E1ac, ~45 отладочных загрузок): драйвер **qcdxkm8250 p1c (sha1 52ad1a14…)** под `fastboot boot` UEFI e95616d9 проходит **весь старт WDDM-адаптера**: `StartDevice`=0, `DxgkAddAdapter`=0, дисплейное ядро/VidPN/питание созданы, Windows начинает опрашивать адаптер. Все пройденные стены обойдены **диагностическими правками в памяти (kd)** — это не исправления. Ниже: что за стена, чем обошли, как исправить по-настоящему.

Сырые данные и разборы: `work/tasks/gpu-ring-probe-20261111/` (`RESULT-E1*.md`, `e1*/`, `preset/preset-e1*.kd`, `dxgk/`). Хронология — `work/tasks/NEXT.md`.

## 1. Цепочка стен (по порядку)

| № | Стена | Где | Обход (память, kd) | Настоящее исправление |
|---|---|---|---|---|
| 1 | CP не идёт: `SET_SECURE_MODE 0` + WFI | qcdx hw-init, `bl 0x1def8` @0x2b4588 | E1c: `0x2b4588 aa0103e0` (mov x0,x1), из .text-якоря 0x1de28 | порядок ZAP/secure mode (p1d) |
| 2 | StartDevice `c000000d` | qcdx 0x2ac3c0→0x2abe80: DCVS `Enable=0` → x24=NULL | E1f: `0x2acbe4 52800013 14000004` (игнор статуса) | **DSDT GPU0 REGR DCVS Enable=One** (реестр драйвером НЕ читается — проверено E1ab; читает ACPI) |
| 3 | BSOD 0x124 SError (чтение 0xAAE0000, VIDC без питания) | блок 3 цикла 0x29ba78 (callback 0x2dcb00) | E1k: bp 0x29c604 при w20==3 → `ed [x22+0x630] 0` (SKIP-B3). `DisableVideo=1` в реестре **вреден** (ломает GMU: HFI без ответа) | питание/такты видео-блока (VIDC) в ACPI/PEP |
| 4 | dxgkrnl: 0x15EE, c00000bb (reason 15) | DpiFdoEnumChildDevices: qcdx отдаёт 2 «внутренних» (тип 3 uid0 + тип 1 uid1) | E1y: на возврате QueryChildRelations запись #0: `ed @x2 1; ed @x2+4 5` (тип 3→1, tech→5 HDMI); **источники не править (2)** | описание дисплея qcdx (ChildDescriptor/StartDevice-NumberOfSources) |
| 5 | c01e0326 (VIDPN_MGR, цели<источников) | VIDPN_MGR::VIDPN_MGR @dxgkrnl+0x214944 | снято решением №4 (обе цели) | — |
| 6 | c01e0305 (SetTargetPowerComponentIndex цель 0 нет) | ADAPTER_DISPLAY::InitializePowerManagement | решение №4 (цель 0 существует) | — |
| 7 | BSOD 0x20 (APC −1) | DXGADAPTER::StartRuntimePowerManagement + PoFx: утечка критической области | E1aa: bu на входе: `r x0=0; r $ip=@lr; g` (SKIP-RPM) | разбор PoFx-регистрации qcdx (какой вызов теряет Leave) |
| 8 | BSOD 0x50 на qcdx+0x284038 | GetNodePerfData (dxcore опрашивает): 0x283f90: [ctx+0x42c8]+idx*0x120→[+0xf0]→[+0xd0]→[+idx*0x70+8] | E1ad: `0x283f90 → mov w0,#0; ret` (ещё не проверено) | ПОПРАВКА 13:30: таблица узла построена (PMCL), BSOD из-за индекса P-состояния [запись+0x38]=0xFFFFFFFF; DCVS=One из DSDT (dcvs1-resi14) работает; искать, кто выставляет индекс (PoFx? SKIP-RPM) |

Дальше — неизвестно (после №8 ожидаются следующие запросы dxcore/WDDM, дисплейные DDI: SetPowerState, QueryChildStatus, SetVidPnSourceAddress, …).

## 2. Что точно установлено (факты)

- Конфигурация драйвера (`DCVS\Enable`, `VIDEO\DisableVideo`) читается через `[ctx+0x198]`/0x26e3d0: реестр `HKLM\SOFTWARE\QCOM\Drivers\DxKMD\<группа>`, затем ACPI REGR. **DCVS — только ACPI** (E1ab). `VIDEO\DisableVideo` реестр читает, но эффект вредный (E1i: GMU HFI таймаут).
- Живой DSDT (реестр `HKLM\HARDWARE\ACPI\DSDT`, 436203 б, sha1 026095100669): `DCVS Enable` = Zero по смещению **0x61b69** (после `"Enable\0"`). Подготовлен `work/tasks/gpu-ring-probe-20261111/dcvs/DSDT-dcvs1.aml`: 0x61b69 0→1 и байт 0x09 (checksum) 168→167, отличий ровно 2. Сборка образа: `data/xe/elish-gpu/next/build_pepoff.sh <имя> <DSDT.aml> [SSDT]` (~10 с, дерево `~/Mu-Silicium`, последняя сборка = u1; SSDT по умолчанию `acpi/v8d-gpu/SSDT_ELSHGPU.aml` — убедиться, что тот же, что у u1). **Не собрано, не загружено.** Гейт после загрузки: DSDT из реестра отличается от live-dsdt-reg.txt ровно 2 байтами.
- Топология дисплея (qcdx): 3 ребёнка — #0 тип 3 (Indirect) INTERNAL uid 0; #1 тип 1 (VideoOutput) INTERNAL uid 1; #2 тип 2 (Other) uid 0x8000. Источников (NumberOfVideoPresentSources из StartDevice) 2. Компонентов питания 12; видеоцели: #0 (цель 0) и #6 (цель 1).
- dxgkrnl (build 26100, символы `C:\sym\dxgkrnl.pdb\D03842A9…`; копия dxgkrnl.sys и дизассемблер: `work/tasks/gpu-ring-probe-20261111/dxgk/bin/`): конструктор VIDPN_MGR требует «целей ≥ источников»; тип 3 допускается только при допустимых tech/HPD и конфликтует с внутренним type-1.
- Эталон счётчика APC: `KernelApcDisable` на пути старта BasicDisplay −3 везде; у qcdx −4 после StartRuntimePowerManagement.

## 3. Рабочий процесс отладочной загрузки (проверено, ~45 раз)

1. Из Windows `shutdown /r /t 0` → Android; `echo x > /c/kd/stop`, дождаться исчезновения kd, `kd-start.ps1`.
2. `esp-preflight-ro.sh` → `esp-stage.sh` (печатает LIVE/FIX) → **пользователь пишет ESP** (`esp-write.sh <FIX> <sha256 live>`): авторежим блокирует запись раздела агентом.
3. `boot-plain-3a.sh`; сразу после начальной остановки `nt!DebugService2` — `.echo probe`, затем **инлайн-цикл** отправки строк пресета (`kd-send.ps1 -Command "$line" -Force … </dev/null`), затем `-Continue`. **`initial-stop.sh` и фоновые скрипты дают rc=1** на всех строках — не использовать; отправлять из обычного вызова.
4. `wait-ssh.sh`, один `gpu-arm.ps1` (SSH с `timeout`), анализ журнала kd с оффсета.
5. Выход из BSOD — `.reboot` с `-AllowDanger` (только по допуску пользователя на каждый случай), затем п.1.

Правила/грабли: **kd поддерживает ≤32 точек останова** (включая динамические `bp` в действиях и одноразовые `bp /1 @lr`) — превышение молча отбрасывает лишние (E1t: потерян SKIP-B3 → BSOD); точки в PAGE qcdx ненадёжны — править из .text-якоря 0x1de28 (`ed` в `.catch { … }`, страница должна быть в памяти); на входе функции `this` в x0 (x19 ещё не задан); `$$><файл` обёртка блокирует; `.for` с `&&` не принимается (MASM) — условие одно; kd `k` после bugcheck иногда висит на загрузке символов qcdx — подождать; чтение глобального маркера отказа dxgkrnl: `dxgkrnl!DpiFdoEnumChildDevices-0x12dda8+0x398` (только после отказа, затирается).

## 4. Текущее состояние устройства

- Android/Windows поочерёдно; ESP содержит последний образ с пресетом (`esp-fixed-1112-0541.img`, E1ac); UEFI e95616d9 грузится только `fastboot boot` (boot_b не тронут).
- Реестр Windows: `QCDX Start=4` (qcdx не грузится при обычной загрузке), `DxKMD\VIDEO` и `DxKMD\DCVS` — пустые (откат сделан). Драйвер p1c в DriverStore не менялся.
- Цель после E1ac — в target_fatal (0x50), нужен `.reboot`.

## 5. План (по порядку)

**A. Дожить адаптер до рабочего состояния (ближайшее)**
1. E1ad: обход 0x283f90 (GetNodePerfData) → следующие стены (ожидаются дисплейные DDI и опросы dxcore).
2. Разобрать построение таблицы узла (писатели [ctx+0x42c8], записи 0xe0, поля +0x74/+0xd0/+0x38) → исправление или корректный фиктивный ответ.
3. Разобрать PoFx-регистрацию (`DpiFdoStartAdapter` → `StartRuntimePowerManagement`): какой вызов теряет `KeLeaveCriticalRegion`; нужны ли данные питания (типы 6/7/9 QAI, 12 компонентов).
4. Дисплей: что qcdx реально отдаёт как child-дескрипторы (#0 тип 3, #2 «other» 0x8000) — как правильно оформить, чтобы не править в памяти; согласовать `NumberOfVideoPresentSources` (2) с целями.

**B. Превратить обходы в исправления (после A)**
1. DSDT `DCVS Enable=One` (файл готов) → собрать UEFI (`build_pepoff.sh`), проверить гейт DSDT, один прогон; убрать правку 0x2acbe4 (уже убрана с E1ab).
2. SET_SECURE_MODE/ZAP (p1d): порядок загрузки микропрограмм/ZAP до secure mode; убрать правку 0x2b4588.
3. Видео-блок: питание/такты VIDC (0xAA00000) в ACPI/PEP или честное отключение видео без вреда для GMU; убрать SKIP-B3.
4. Исправления драйвера — через разработчика-агента в выделенной папке, независимая проверка, подпись (координатор). Правки DDI-ответов (дети/источники/PoFx) — если не лечатся ACPI.

**C. Закрепление**
- Один прогон без отладчика (обычная загрузка, `gpu-arm`): видимый WDDM-адаптер (`dxdiag`/Диспетчер устройств), нет BSOD.
- Сон/DRIPS и 26H2 — после стабильного GPU (решение 2026-11-07, `docs/PLAN-2026-11-08.md`). Сон с этой цепочкой напрямую не связан; PoFx-регистрация qcdx (шаг A.3) относится к runtime-питанию GPU, не к S0ix.

## 6. Риски

- Каждый «успех» цепочки — под правками в памяти и под kd; обычная загрузка без kd и без правок не проверялась ни разу.
- Живой DSDT на 6 байт длиннее локального zf0 — собирать только из живого (с двумя изменёнными байтами) и сверять после загрузки.
- Запись ESP — только пользователем; `.reboot` — только по допуску; не убивать kd у живой отладочной загрузки.
