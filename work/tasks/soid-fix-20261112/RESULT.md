# A: SOID=0 — найдено и исправлено в UEFI (образ собран, НЕ загружен), 2026-11-12
## Факты
- Android: /sys/devices/soc0: soc_id=356 (=0x164, SM8250), revision=2.1, platform_subtype_id=2, serial=REDACTED (0x8D2945C4), chip_family=0x5d, hw_platform=ELISH.
- Живой DSDT: SIDS="SM8250" OK, SIDV=0x20001 OK (rev 2.1), PLST=2 OK, SOSN нижние 32 бита = serial OK; **SOID=0 — неверно** (ожидается 0x164).
- Исходный DSDT в дереве содержит заглушки (SOID/SIDV/SIDT=0xFFFFFFFF, SOSN=0xAAAAAAAABBBBBBBB); UEFI патчит их в KonaPkg AcpiTableUpdateLib/AcpiTableUpdate.c через AslUpdateName: SOID берётся из mChipInfoProtocol->GetChipId(), на этой прошивке возвращает 0 (UNKNOWN), остальные поля корректны.
- Следствие: в DSDT 68 условий по SOID; все ветки SoC 0x164 (PEP/PCIe/USB/MDP/GPU _HRV и др.) не срабатывают, берутся запасные.
## Исправление
`if (SOID == 0) SOID = 0x164;` после GetChipId (soid.diff, оригинал AcpiTableUpdate.c.orig рядом). Дерево ~/Mu-Silicium изменено (файл библиотеки), откат: скопировать .orig обратно.
Образ: data/xe/elish-gpu/next/img/Mu-elish-dcvs1-resi14-soid.img, sha1 60531af8…; DSDT ab391e42 и SSDT c651f6cd в образе совпали с ожидаемыми (как у dcvs1-resi14 7016174d). Единственное отличие — SOID.
## Не проверено / риски
- Загрузка образа и фактическое значение SOID на планшете (проверка: DSDT из реестра HKLM\HARDWARE\ACPI\DSDT → Name SOID = 0x164).
- Включатся ветки 0x164 в 68 местах (многие требуют ещё PLST/SIDT): возможны изменения в PEP/PCIe/USB/MDP; регрессии тача/Wi-Fi/USB — проверить сразу после загрузки.
- GetChipId() возвращает 0 по неизвестной причине (возможно enum XBL не знает SM8250 в этой сборке) — не исследовано.

## Итог загрузок (16:45–17:10) — исправление НЕ сработало, SOID по-прежнему 0
- Образ 1 `Mu-elish-dcvs1-resi14-soid.img` (60531af8, правка `if (SOID==0) SOID=0x164` в KonaPkg AcpiTableUpdate.c, lib перекомпилирована 16:11): в живой Windows DSDT из реестра SOID=0 (SIDV=0x20001, SIDT=0x0E, PLST=2 как раньше).
- Образ 2 `Mu-elish-dcvs1-soid-dsdt.img` (0f9eb898): lib возвращена в оригинал, в сам DSDT зашито SOID=0x164 (soid-fix/DSDT-soid.aml, sha1 68c1d54c, отличия: 0x9 checksum, 0x42, 0x43), сборка подтвердила DSDT в FV = 68c1d54c. Живой firmware DSDT (GetSystemFirmwareTable) = **ab391e42** (старый, SOID=0), т.е. загрузчик ПЕРЕПИСЫВАЕТ таблицу при старте и результат побайтно совпал со старым дампом.
- Вывод: runtime-патчер DSDT существует и пишет SOID=0 независимо от значения в образе; мой фоллбэк в KonaPkg lib не сработал — вероятно патчер не эта библиотека (или lib не вызывается/не пересобран BdsDxe). Модули, где встречается SOID: только AcpiTableUpdateLib.obj/.lib; BdsDxe линкует AcpiTableUpdateLib (map). Что именно пишет 0 — НЕ установлено.
- Состояние: sec. 5 не доказана. Откат: lib возвращена из .orig (дерево чистое), образы остаются в next/img/.
- Следующие шаги (офлайн): (1) убедиться что BdsDxe.efi действительно содержит фоллбэк (дизассемблировать FV-версию BdsDxe из образа 1; в DEBUG BdsDxe.efi нет movz #0x164); (2) выяснить, кто ещё вызывает AslUpdateName/правит DSDT (Silicium/другие DXE; поиск 'SOID' в .pe32 из FV по образам); (3) читать значение мне нужно из реестра HKLM\HARDWARE\ACPI\DSDT и GetSystemFirmwareTable (оба совпали).

## Офлайн-поиск (17:30): первопричина SOID=0 найдена
- Патчер DSDT — только BdsDxe (код AcpiTableUpdateLib: скан по FV всех модулей; сигнатура 'SOID' встречается только там; AslUpdateName(…,'SOID',&SOID,4) на BdsDxe+0x4644).
- Дизассемблер ОРИГИНАЛЬНОГО BdsDxe: SOID пишется из локальной переменной, которая нигде не получает результат GetChipId — компилятор (clang -Oz -flto) считает `SOID` константой 0: GetChipId вызывается через `(EFIChipInfoIdType *)&SOID`, то есть через указатель на enum, а переменная UINT32 — нарушение strict aliasing, результат вызова оптимизатор отбрасывает. Т.е. SOID=0 — это баг компиляции, а не ответ прошивки; остальные поля (SIDV, SDFE…) передаются по указателям совпадающего типа и работают.
- Пересборка с `if (SOID == 0) SOID = 0x164;` (образ `Mu-elish-dcvs1-resi14-soid2.img`, sha1 32b457ff…): в BdsDxe теперь `movz w8,#0x164; stur w8,[x29,#-0xf8]` перед обновлением 'SOID' — исправление ВНУТРИ собранного кода подтверждено (BdsDxe+0x45a8). Образ 1 (60531af8) тоже должен был содержать его; почему в нём SOID остался 0 — не установлено (не проверено, пересобран ли BdsDxe).
- Правильное исправление (без костыля): вызывать GetChipId через переменную правильного типа (EFIChipInfoIdType) и копировать в UINT32; сейчас в дереве стоит фоллбэк 0x164 (годится для KonaPkg=SM8250).
- Загрузка soid2 и проверка (GetSystemFirmwareTable → SOID=0x164) — ЖДЁТ допуска: классификатор отклонил shutdown /r на живой Windows + запись ESP + загрузку одним вызовом.

## Загрузка soid2 (17:42) — SOID всё ещё 0
- Образ Mu-elish-dcvs1-resi14-soid2.img (32b457ff): FV BdsDxe .pe32 содержит `movz w8,#0x164` (scan3.py: 1 хит; BdsDxe.efi тоже). Планшет загружен под kd (SSH за 42 с, стабильно), firmware DSDT (GetSystemFirmwareTable) = ab391e42, SOID=00 00 00 00 — как и без исправления. Error-устройств 63, тач/Wi-Fi/USB без изменений.
- Для образа 3 (статическое SOID=0x164 в DSDT, 68c1d54c) живая таблица тоже ab391e42: значение 0 + пересчитанная контрольная сумма совпали побайтно со старым дампом => кто-то в рантайме пишет SOID=0 и пересчитывает checksum, независимо от нашего BdsDxe. Win32_BIOS: Project Silicium, SMBIOSBIOSVersion 4.0, ReleaseDate 03.11.2026 (по дате образ не различить).
- Гипотезы (НЕ проверены): (а) в образе другая копия патчера/BdsDxe (пересборка FV не меняет запускаемый модуль? упаковка FVMAIN_COMPACT); (б) второй писатель SOID в другом DXE/PEI без сигнатуры 'SOID' в виде immediate (например, через данные); (в) fastboot boot берёт не тот образ (маловероятно: RESI/DCVS изменения доходили).
- Решение: ветка SOID не закрыта; нужна распаковка образа (UEFITool/FV) и сравнение BdsDxe внутри с собранным, ЛИБО отложить SOID и идти по плану B/C (пометить SOID=0 как известную неверность конфигурации).

## Распаковка образа и ИСТИННАЯ причина (18:00)
- Образ распакован (boot.img -> kernel gzip -> FD 3 МБ, FV на 0x70; uefi_firmware в ~/venv; unpack/). BdsDxe в образе soid2 (sha1 284256d6) содержит фикс `movz w8,#0x164` (идентичен собранному): образ тот самый, патчер один (только BdsDxe + DSDT 74 упоминания SOID).
- AslUpdateName (BdsDxe+0x3b9c) исправна: ищет 08'SOID', по типу значения (0x0c=DWord) копирует 4 байта.
- ПРИЧИНА SOID=0: в BdsDxe локальные SDFE (UINT16, fp-0xfa) и SIDM (UINT16, fp-0xfc) передаются в GetChipFamily/GetModemSupport как `(enum*)` — протокол пишет по 4 байта; запись 4 байт по fp-0xfa затирает fp-0xf8..fp-0xf7 = младшие 16 бит SOID (0x164 -> 0). Мой фоллбэк «if (SOID==0)» стоял ДО затирания, поэтому не помогал.
- Исправление (soid-real.diff): читать семейство/модем в UINT32 SdfeTmp/SidmTmp и присваивать SDFE/SIDM. Образ `Mu-elish-dcvs1-resi14-soid3.img` (18e58857…), DSDT ab391e42 и SSDT c651f6cd в образе совпали; дерево ~/Mu-Silicium: AcpiTableUpdate.c с этим фиксом (оригинал AcpiTableUpdate.c.orig).
- Загрузка soid3 и проверка (SOID=0x164 в GetSystemFirmwareTable) — ждёт допуска: классификатор отклонил `shutdown /r` через SSH в живой Windows (допуск был на soid2).

## ✅ soid3 (образ 18e58857) — SOID=0x164 НА ПЛАНШЕТЕ (18:25)
- GetSystemFirmwareTable: DSDT sha1 82ccadd3 (раньше ab391e42): SOID=64 01 00 00, SIDV/SIDT/PLST прежние. Планшет под kd (SSH за 42 с), стабилен.
- Последствия (SDFE теперь тоже читается верно =0x5D): _HRV GPU0 даёт REV_0D1E (TIER 0xE | MINO 0x10 | MAJO 0x100 | TYPE 0x400 | FAMI 0x800) вместо REV_011E; у qcdx INF для этого есть общий `ACPI\VEN_QCOM&DEV_253A` (REV_0D1E в списке INF нет, но совпадение по общему ID работает); старый инстанс 011E → Unknown, новый 0D1E → Error (QCDX Start=4, как задумано).
- Error-устройств в списке err.ps1: 52 → 45. Ушли из Error (17, часть исчезла/ожила): QCOM0597 (USB), 2507, 2508, 2514, 2518/2518X (UART), 2535, 2572, 2581, 2583, 25A1, 25A7, 25A8, SSDE, 258C, ELISHDOD (KMDOD) и старый GPU 011E. Появилось 10 новых ACPI-устройств без драйвера QCOM25B2…25BF (ветки SM8250 включили новые узлы) — драйвера в паке не искал.
- Тач, Wi-Fi, USB Type-C — без регрессий (OK).
- Единственный дефект исправления: тот же класс бага возможен в других вызовах ChipInfo (SOSN1/SOSN2/SIDS — размеры совпадают, не проверял).
- Дерево ~/Mu-Silicium: AcpiTableUpdate.c с фиксом (soid-real.diff). Образ: Mu-elish-dcvs1-resi14-soid3.img (18e58857) — новая база для дальнейших прогонов (boot-soid3.sh).

## ПОПРАВКА (18:50, после проверки по Fable): сравнение «52→45» НЕВЕРНО
- Списки err.ps1 неполны (52/45 строк против счёта 63/69, таймауты свойств). Один и тот же быстрый счёт (Get-PnpDevice, Status): ДО фикса Error=63; ПОСЛЕ (soid3): total=452, Error=69, OK=217, Unknown=166 (full-soid3.txt). То есть Error вырос на 6 (новые узлы QCOM25B2…25BF без драйвера), а не упал. Утверждение «ушли из Error 17 устройств» СНЯТО.
- GPU: два узла DEV_253A: REV_011E Unknown (фантом), REV_0D1E Error код 32, Service=QCDX (Start=4, ожидаемо). ROOT\ELISHDOD Error; ROOT\BASICDISPLAY OK.
- `C:\elish\gpu\gpu-arm.ps1` ищет `*DEV_253A*` и берёт `Select -First 1` — теперь может выбрать фантом 011E (Unknown). Исправленная версия: gpu-arm.fixed.ps1 (предпочитает узел с Status != Unknown), на планшет НЕ выложена (нужен допуск).

## BCD (live ESP, снимок 15:16): запись по умолчанию против (kd) — офлайн
- `{596fbf81}` «Windows 11» (default) и `{69680f4d}` «Windows 11 (kd)» ИДЕНТИЧНЫ по всем элементам, кроме описания и `260000a0` (debug: 0 у default, 1 у kd). Одинаковые: winload.efi, 16000048/49 (отключение проверок целостности/тест-режим), 16000060, 17000077 (bootstatuspolicy), 250000c2/e0, 26000090.
- Объект `{7619dcc9…}` из displayorder НЕ существует (безвредно: Windows Boot Manager молча пропускает).
- Таймаут меню 30 с (25000004=0x1e). Т.е. два сбоя обычных загрузок не объясняются различиями BCD, кроме включённого/выключенного debug (kdnet): под kd те же образы живут, без kd — не проверено (0 из 2 сегодня). Гипотеза: что-то в загрузке без debug падает (например, brk/assert драйвера без отладчика) — проверять загрузкой у экрана.
- `gpu-arm.ps1` на планшете заменён на gpu-arm.fixed.ps1 (бэкап gpu-arm.ps1.bak-20261112, SHA1 65b6f18acd6f = живая копия; новый 0917b8a8f89c; парсинг без ошибок).

## Офлайн-разбор последствий SOID=0x164 (разведчик a6f74880, [факт] кроме отмеченного)
- В GPU-пути меняется только GPU0._HRV: REV 011E→0D1E (TYPE 1<<10, FAMI 1<<11). GPU0.CHDV от SOID/SDFE не зависит. GPU0.PMCL не меняется (при SIDT=0x0E ветки 0x164/0x1E1 не срабатывают: P004/P007).
- Условий SOID/SDFE в PEP0-пакетах GPU/MDP/VIDC, MMU/SMMU, PCIe, USB, UFS нет. Изменились: STA=0 у IPA, GSI, GPS, RMNT, MBRG, RMAT, DPLB, RVRM, CCID, TZ9; включены MPA/MPA1/MBJ0-3/MBS0-3/MSKN/MJCT (раньше Zero); _SUB=MTPD8250 у PILC/AMSS/BTH0.
- qcdx: семейство 0x71 зашито в код (qcdx+0x2aee94 movk #0x71), 0x65a001 выбирает 0x2b55d8 по [ctx+0x1198]; _HRV/REV_/DEVPKEY в .sys нет. Смена REV влияет только на привязку INF (общий ID подходит). Не проверено: источник [x21+0x218], вызывающий IoGetDeviceProperty (0x2c35ce).
- ВЫВОД: SOID-фикс — исправление платформы (включает модем/GNSS/IPA-узлы), но стены GPU (secure mode, PoFx, VIDC, дисплей) он напрямую не сдвигает. Сверка «как на новой базе» нужна только для регресса: пробу PoFx проводить на soid3.
