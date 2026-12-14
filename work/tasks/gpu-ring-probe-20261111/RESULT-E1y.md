# E1y — #0 тип 3→1 + tech 5, источники 2, 2026-11-12 04:49–05:05

ESP 9d426a54… → a4caf3ef… (esp-fixed-1112-0448, пользователь). Пресет preset-e1y.kd (20 строк). gpu-arm 04:54:36. Сырые: e1y/kd-arm.log, e1y/fatal-… (kd out).

## Факты — ПРОРЫВ
- QCR-RET: запись #0 переписана (type 3→1, tech→5); [ENUM-RET]=0; число детей/источников 3/2 (источники не правились).
- Таблица компонентов питания (12): type-1 («видеоцель») — #0 (цель 0) и #6 (цель 1) — обе цели теперь существуют; [STP] 0,0 → 0; [STP] 1,6 → 0; **[DPM-RET]=0, [PWR-RET]=0, [INIT-RET]=0, [CA-RET]=0 — DxgkAddAdapter прошёл впервые.**
- Затем **BSOD 0x20 KERNEL_APC_PENDING_DURING_EXIT**: Arg1=0, Arg2=0xFFFF (KernelApcDisable=-1), SYMBOL dxgkrnl!DpiFdoStartAdapterThread+0x15c (PsTerminateSystemThread). Т.е. при выходе потока старта адаптера лишний KeLeaveCriticalRegion на пути после DxgkAddAdapter.
- Шаги DpiFdoStartAdapter после DxgkAddAdapter: DpiMdmProcessStartAdapter, DpiFdoInitializeMipiDsi, DpiFdoCreateRelatedObjects, DpiAcquire/ReleaseCoreSyncAccessSafe, MonitorInitializeAdapterDone, Miracast, GpuVirtualization, StartRuntimePowerManagement, DpiBrightnessStartDevice, DpiFdoInitializeDP/DisplayDiagnostics, DxgkCommitGdiViewIds…

## Состояние
Цель в target_fatal (0x20) — нужен .reboot (-AllowDanger, нужен допуск пользователя) или ручной сброс. Start=4.

## Следующее (E1z)
Зонды возвратов этих шагов с печатью KernelApcDisable потока (preset-e1z.kd): первый шаг, после которого значение становится -1, — виновник.
