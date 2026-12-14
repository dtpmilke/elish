# E1v — зонды хвоста DXGADAPTER::Initialize, 2026-11-12 04:03–04:20

ESP 2c458bdf… → 79d88df8… (esp-fixed-1112-0403, пользователь). Пресет preset-e1v.kd (30 строк, инлайн). gpu-arm 04:16:18. Сырые: e1v/kd-arm.log, e1v/uf-InitPower.txt.

## Факты
- [CDC-RET]=0 → [TIM]=1 → **[PWR-RET] = c01e0305** (DXGADAPTER::InitializePowerManagement) → [MOCK-RET]=0 → [VSY-RET]=0 → [INIT-RET]=c01e0305 (Initialize возвращает код PWR как есть).
- Внутри InitializePowerManagement (uf, 2533 строки): ADAPTER_RENDER::InitializePowerManagement, ADAPTER_DISPLAY::InitializePowerManagement, DdiQueryAdapterInfo (3 места), DpiEnablePowerManagement, SetPowerComponentLatencyCB, UpdateLatencyTolerances.

## Следующее (E1w)
Зонды на RPM/DPM/EPM (возвраты) и DdiQueryAdapterInfo (тип+возврат), preset-e1w.kd.
