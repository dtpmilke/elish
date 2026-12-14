# E1al (2026-11-12 13:31–13:50) — UEFI dcvs1-resi14 (7016174d), preset-e1al.kd (правка индекса P-состояния -1→0 у ВСЕХ записей узла на входе GetNodePerfData/GetAdapterPerfData)
- ПРОРЫВ: BSOD 0x50 в perf-данных ушёл (FIX-IDX 178 раз, FIXED 166). Адаптер живёт, dxcore опрашивает его без падений.
- Через ~3 мин система упёрлась в deadlock-детектор ("Possible deadlock", nt!ExpWaitForFastResource). Владелец глобальной блокировки win32k (EnterCrit, 28 shared + 73 exclusive ждущих, RawInputThread и др.) — поток dwm.exe (ffff95841780d080): NtUserSetDisplayConfig -> win32kbase!DrvSetDisplayConfig -> dxgkrnl!DxgkApplyPathsModality -> CCD_TOPOLOGY::ApplyTopology -> DmmSetTimingsOnAdapter -> VIDPN_MGR::SetTimingsFromVidPn -> ADAPTER_DISPLAY::DdiSetTimingsFromVidPn+0x12c -> **qcdxkm8250+0x28f510 -> KeWaitForSingleObject (SynchronizationEvent ffff9584181b8040)**, висит 3 минуты.
- Вывод: qcdx в DDI SetTimingsFromVidPn ждёт событие, которое никто не сигналит (вероятно, прерывание/готовность MDP: VSYNC GSIV 0x73 / MDP-регистры, питание/такты дисплея). Это стена №9 — ДИСПЛЕЙНЫЙ ПУТЬ (MDP). Планшет в Windows, зависший дисплей, kd в break.
- Следующее: офлайн разобрать qcdx 0x28f510 (что ждёт, кто сигналит: DPC/ISR VSYNC?), проверить, доходит ли VSYNC-прерывание (GSIV 0x73) до qcdx; затем одна правка/зонд на загрузку.

## Разбор ожидания (разведчик a2f3e3f7 + проверка на цели)
- Ожидание qcdx+0x28f50c — НЕ MDP/VSYNC, а программный лок драйвера: SynchronizationEvent ctx+0x4040 (ctx=ffff9584181b4000, совпало с $t1 из QCR; объект ffff9584181b8040), init KeInitializeEvent(sync, signaled) в 0x29a814; Wait в 0x28da40 и 0x28f450, Set в 0x26df78/0x28e7b8/0x290c44 (условно по флагам). Timeout=NULL.
- Кто держит — не установлено (поток dwm единственный в стеке qcdx; !stacks завис и заблокировал kd). Гипотеза: лок взят и не отпущен ранее (утечка) либо рекурсия.
- E1am: preset-e1am.kd — лог KEVENT и принудительный SignalState=1 на входе DdiSetTimingsFromVidPn.
