# E1aa — пропуск StartRuntimePowerManagement, 2026-11-12 05:12–05:35

ESP ce3066e1… → 303190d5… (esp-fixed-1112-0512, пользователь), .reboot из kd по «go». Пресет preset-e1aa.kd (30 строк, инлайн). gpu-arm 05:19:31. Сырые: e1aa/kd-arm.log, e1aa/manual-stack.txt.

## Факты
- [SKIP-RPM] сработал: **KernelApcDisable −3 на всём пути, BSOD 0x20 исчез** — поток старта адаптера завершился.
- Следом **BSOD 0x50 PAGE_FAULT_IN_NONPAGED_AREA** (Arg1=ffffd1f9d181fb08, Arg3=qcdx+0x284038): стек — dxcore!DXCoreAdapterFactory::GetPhysicalAdapterInfo → NtGdiDdDDIQueryAdapterInfo → dxgkrnl!DxgkQueryAdapterInfoImpl → DXGADAPTER::GetNodePerfData → DdiQueryAdapterInfo → qcdx+0x297570 → qcdx+0x284038. Т.е. АДАПТЕР СТАРТОВАЛ, и пользовательский dxcore сразу его опросил (PnP-уведомление).
- qcdx 0x283f90 (получение perf-данных узла): entry=[ctx+0x42c8]+[блок+0xbf0]*0x120; x15=[entry+0xf0]; ищет запись с [+0x74]==1; x10=[запись+0xd0] (таблица perf), w9=[запись+0x38]; читает [x10+w9*0x70+8] → мусорный указатель.
## Гипотеза
Таблица perf/DCVS не построена: DCVS Enable=0 (DSDT) и обход статуса 0x2abe80 (E1f) пропустили построение. Нужен настоящий DCVS: реестр DxKMD\DCVS\Enable=1 (читается раньше ACPI, RESULT-dcvs.md) и убрать обход 0x2acbe4.

## Состояние
Цель в target_fatal (0x50) — нужен .reboot. Start=4.

## Следующее (E1ab)
preset-e1ab.kd = E1aa без правки 0x2acbe4; в Windows записать DxKMD\DCVS\Enable=1 (e1ab/e1ab-reg.ps1 -Write; откат -Remove) перед gpu-arm.
