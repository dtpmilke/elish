# E1ag (2026-11-12 11:29–11:40)
- Диагностика: журнал DdiQueryAdapterInfo (175 вызовов). Последний перед BSOD 0x50 (qcdx+0x283f58): стек dxgkrnl!DXGADAPTER::GetAdapterPerfData -> DdiQueryAdapterInfo (x0=адаптер). Корень тот же: таблица узлов (ACPI PMLC, нет в наших AML) не построена.
- E1ah = E1af + пропуск GetAdapterPerfData (c00000bb).
