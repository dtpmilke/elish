# E1z — KernelApcDisable по шагам старта адаптера, 2026-11-12 04:58–05:20

ESP f5cb5b5d… → ee14e09b… (esp-fixed-1112-0459, пользователь), .reboot из kd по «go» пользователя. Пресет preset-e1z.kd (30 строк, инлайн). gpu-arm 05:06:10. Сырые: e1z/kd-arm.log, e1z/boot-part.log, e1z/uf-StartRPM.txt.

## Факты
- Эталон (обычный старт BasicDisplay на загрузке): KernelApcDisable = −3 на всём пути после DxgkAddAdapter.
- qcdx: −3 до вызова **DXGADAPTER::StartRuntimePowerManagement**; после него **−4** и до конца потока (остальные пары Acquire/ReleaseCoreSyncAccess симметричны). Утечка одной критической области → при выходе DpiFdoStartAdapterThread значение −1 → BSOD 0x20 (Arg2=0xFFFF).
- uf StartRuntimePowerManagement (124 строки, e1z/uf-StartRPM.txt): работает, только если [this+0xD00] (PoFx-handle) ≠ 0 (у BasicDisplay пропускается): DdiPowerRuntimeSetDeviceHandle, DdiPowerRuntimeControlRequest, SetPowerComponentActiveCBInternal, nt!PoFxStartDevicePowerManagement, DdiPowerRuntimeControlRequest, nt!PoRegisterPowerSettingCallback. Какой именно вызов теряет Leave — не разделено.
- Остальные шаги старта адаптера дошли до конца (MonitorInitializeAdapterDone=0, Brightness=0 …); DpiFdoInitializeMipiDsi и DpiFdoInitializeDP — c00000bb (как у BasicDisplay: нефатально).

## Состояние
Цель в target_fatal (0x20) — нужен .reboot (допуск пользователя).

## Следующее (E1aa)
Пропуск StartRuntimePowerManagement (`r $ip=@lr`, x0=0): GPU без runtime PM — проверка, что адаптер завершит старт без BSOD (preset-e1aa.kd). Настоящее исправление (какой вызов теряет Leave и почему) — позже.
