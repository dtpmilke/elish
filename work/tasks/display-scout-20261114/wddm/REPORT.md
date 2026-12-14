# wddm-scout: DDI дисплея qcdx, 2026-11-14

(Сохранено координатором из отчёта скаута: самому скауту запись отчёта запретил инструмент. Черновик точек: probes-wddm-20261114.kd, символы: dxgkrnl-ddi-symbols.txt, копия лога: E1cj-out.log.)

## Выводы
1. [факт] CommitVidPn у qcdx в логе не наблюдался: все три [CVP] (стр. 2330, 2493, 3233 E1cj-out.log) раньше StartDevice qcdx ([PATCH] 3305, [SA-DDI-RET] 3328); в out-g59..g64 так же. Точка не различает адаптеры ⇒ w0=0 видимо от BasicDisplay. Посылка «CommitVidPn qcdx → SUCCESS» (E1cd/E1cg) логом НЕ подтверждается.
2. [гипотеза, сильная] Модсет qcdx идёт через DdiSetTimingsFromVidPn (WDDM 2.x, «replaces CommitVidPn» [D5]); выбор — DXGADAPTER::DriverSupportSetTimingsFromVidPn ([+0xb10]>=0x2200, [+0x948]>=0x7007, указатель +0x488). Слот у qcdx есть (NEXT.md:243), в E1al qcdx был внутри него. Ни разу не зондировался. Через него же вкл/выкл монитора (PowerOnOffVidPnTarget) и PreserveInherited для пути от прошивки.
3. [факт, док.] При StartDevice/D0 драйвер гасит пиксели (Visible=FALSE, синхронизация сохраняется), ОС ставит TRUE при первом кадре [D2]. Visible у двух [SVIS] после старта не печатался.
4. [гипотеза] «Подсветка есть, картинки нет» = MDP qcdx не переведён на новый primary (SetVidPnSourceAddress не зондировался). Проверка: PhysicAddress из AcquirePostDisplayOwnership [D3] против PrimaryAddress флипа.
5. Лишнее: kd-подмена QCR (стр. 3334) делает child0 из TypeIntegratedDisplay/INTERNAL (3, 0x80000000) VideoOutput/HDMI (1, 5) [D13]; брайтнес-интерфейсы monitor.sys запрашивает только у VOT_INTERNAL [D12]. Искажающий фактор, не доказанная причина.

## Документация
- Handoff: GOP отдаёт кадр, ОС тайминги не трогает [D1]. Драйвер зовёт DxgkCbAcquirePostDisplayOwnership внутри StartDevice (после гибернации — в SetPowerState D0), Width=0 = данных нет [D3][D2]. StopDeviceAndReleasePostDisplayOwnership вызывается только у POST-устройства [D4].
- Питание: DxgkDdiSetPowerState(Uid адаптера|child, D0..D3) [D9]; CommitVidPn с PathPowerTransition/PathPoweredOff [D6]. Компонент MONITOR — обычно подсветка LCD, MONITOR_REFRESH — только PSR-панели [D10]. F-состояния: DxgkDdiSetPowerComponentFState при SupportRuntimePowerManagement [D11].
- Подсветка и пиксельный тракт — независимые DDI [D10][D12]: подсветка остаётся при Visible=FALSE, Active=0, погашенном MDP/DSI.

## PDB
[факт] C:\elish-pc\data\kd\sym\dxgkrnl.pdb\D03842A92B034DC7F163B41E3AA98E9C1\dxgkrnl.pdb (GUID = образ work/tasks/gpu-ring-probe-20261111/dxgk/bin/dxgkrnl.sys; RVA DpiFdoStartAdapter 0x1FC248). Урезан: 15988 публичных символов. Читалось llvm-pdbutil dump --publics. Dpi*Ddi*(x0=таблица DDI, x1=MiniportDeviceContext, …); ADAPTER_DISPLAY::Ddi*(x0=this, x1=DXGKARG*), [this+0x10]=DXGADAPTER.

## Таблица 1. Ожидаемая vs наблюдаемая последовательность (qcdx)
| # | Ожидается | Наблюдалось | Вывод |
|---|---|---|---|
| 1 | StartDevice; внутри AcquirePostDisplayOwnership | StartDevice OK (3305, 3328); Acquire не зондировался | нет данных |
| 2 | QueryChildRelations | 3 ребёнка: IntegratedDisplay/INTERNAL uid0, VideoOutput/INTERNAL uid1, Other (ACPI 0x24321, uid 0x8000); подмена 3334; ENUM-RET: детей 3, источников 2 | лишнее: подмена |
| 3 | Старт runtime-PM | RPM…RPM-RET, все w0=0 | ок |
| 4 | Visible=FALSE до 1-го кадра, потом TRUE | SVIS×2 после старта, Visible не печатался | неизвестно |
| 5 | Модсет DdiSetTimingsFromVidPn или CommitVidPn | CommitVidPn для qcdx: 0; SetTimings не зондировался | нет точки |
| 6 | Монитор: SetPowerComponentActive/IdleCBInternal, DdiSetPowerComponentFState | ActiveCB 1× после старта, 7× при кнопке; Idle/FState не зондировались | нет точек |
| 7 | Первый кадр: SetVidPnSourceAddress | не зондировался | нет точки |
| 8 | UpdateActiveVidPnPresentPath — только поворот | 0 | ожидаемо |
| 9 | Выкл/вкл: SetTimings Active=0/1 или CommitVidPn PathPowerTransition | Выкл: PCB 0x40000 → DCS(x3=0x10) → PCB 0x20/0x20000 → SVIS; Вкл: ActiveCB×7 → SVIS → PCB 0x40000 → open без skip → PCB 0x20000 → PLL/GLBL → DCS. [гипотеза] 0x40000/0x20000 — скобки перехода, не «вкл/выкл» | уточнить kc |
| 10 | Яркость — только у VOT_INTERNAL | не зондировалось; child0 подменён на HDMI | нет точки |
| 11 | — | DbgkWerCaptureLiveKernelDump c0000099, затем Possible deadlock | точки 11–12 |

## Таблица 2. Точки наблюдения (dxgkrnl!, черновик probes-wddm-20261114.kd)
1. ADAPTER_DISPLAY::DdiSetTimingsFromVidPn; DXGADAPTER::DriverSupportSetTimingsFromVidPn — x0, [x0+0x10], dq @x1 L5, poi(@x1+0x20), w0 на возврате (лимит 8/6).
2. ADAPTER_DISPLAY::DdiSetVidPnSourceVisibility — dd @x1 L2 (SourceId, Visible=byte +4), [x0+0x10], lr, w0.
3. ADAPTER_DISPLAY::DdiSetVidPnSourceAddress; …WithMultiPlaneOverlay3 — SourceId, PrimaryAddress (dq @x1+8), Flags; 12 суммарно, затем bd.
4. DpAcquirePostDisplayOwnership(2) — x0, x1, lr; на возврате w0, DisplayInfo L8.
5. DpiDxgkDdiStopDeviceAndReleasePostDisplayOwnership — x1, w2, DisplayInfo, lr.
6. DpiDxgkDdiSetPowerState — x1, w2=Uid, w3=Dx (1=D0, 4=D3), w4, w0 (16).
7. DXGADAPTER::DdiSetPowerComponentFState — w1=компонент, w2=F, lr, w0 (24).
8. DXGADAPTER::SetPowerComponentActiveCBInternal / IdleCBInternal — w1, w2, lr.
9. DMMVIDEOPRESENTTARGET::SetPowerState — x0, x1, w2, dd @x0+0x190, db @x0+0x194, lr (16).
10. DpiBrightnessIfSet, DpiBrightness3Set — x0, w1, lr.
11. DISPLAYSTATECHECKER::CreateBlackScreenLiveDump, LogAllDisplayDiagInfo — x0, lr, kc.
12. ADAPTER_DISPLAY::DdiGetDisplayStateNonIntrusive — x0, x1, lr, w0 (6).
Плюс [PCB]: шторм 0x10/0x20/0x40000000 не печатать; 0x80000/0x40000/0x20000/0x20 — с kc 6.
Правила: самоотключение bd после N; на пути флипа без dt/.writemem; адаптер различать по x0/[x0+0x10]; лимит 32 точки.

## Источники (learn.microsoft.com/en-us/windows-hardware/drivers/)
D1 display/seamless-state-transitions-in-wddm-1-2-and-later; D2 display/plug-and-play--pnp--start-and-stop-cases; D3 ddi/dispmprt/nc-dispmprt-dxgkcb_acquire_post_display_ownership; D4 ddi/dispmprt/nc-dispmprt-dxgkddi_stop_device_and_release_post_display_ownership; D5 ddi/d3dkmddi/nc-d3dkmddi-dxgkddi_settimingsfromvidpn (+ _dxgk_set_timing_path_info, _dxgkarg_settimingsfromvidpn); D6 ddi/d3dkmddi/nc-d3dkmddi-dxgkddi_commitvidpn; D7 …-dxgkddi_setvidpnsourcevisibility; D8 …-dxgkddi_setvidpnsourceaddress; D9 ddi/dispmprt/nc-dispmprt-dxgkddi_set_power_state; D10 ddi/d3dkmddi/ne-d3dkmddi-_dxgk_power_component_type; D11 …-dxgkddisetpowercomponentfstate, …-dxgkcb_setpowercomponentactive; D12 display/supporting-brightness-controls-on-integrated-display-panels; D13 ddi/dispmprt/ne-dispmprt-_dxgk_child_device_type.

Не проверено: адрес кадра UEFI 0x9C000000 (гипотеза из старого аудита); смещения полей DXGKARG_* (проверить сырым дампом); синтаксис bu<ID>/bd из команды точки.
