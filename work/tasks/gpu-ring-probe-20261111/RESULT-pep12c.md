# pep12c (образ e3a1ea06, F1 компонента 1 = как G1MD), preset-e1ao, один gpu-arm — 2026-11-12 ~20:23
- Гейты fw.ps1: SOID=0x164, STNX DM0H. gpu-arm: C:\elish\gpu\gpu-arm.ps1 (не C:\Users\user\), запускать фоном по SSH.
- ФАКТ: assert qcpep 0x14E/0x15 ушёл. Оба [RPM-CtlReq-RET] w0=0, [RPM-RET]=0, PoFxStart/PoRegSet/ActiveCB проходят, DDI-ADD/DDI-START/SA-DDI-RET=0. Нет 0x20.
- Новая стена: BSOD 0x116 VIDEO_TDR_FAILURE (Arg2=qcdx+0x154d0 как в E1an, Arg4=0xd) — стена №10: зависание GPU-движка (исполнение команд/fence/GFX-IRQ). Лог: E1ao-pep12c-arm.log, дамп fatal-20261112-193426-boot1.txt (проверить имя в C:\kd).
- Дальше: снять SKIP-RPM/FIX-IDX (PoFx теперь работает), разбор TDR (fence/прерывание GFX GSIV 0x14C), B: secure mode (p1d).

## Снято с замороженной цели (по совету Fable, 20:30)
- Дамп этого прогона: C:\kd\fatal-20261112-202451-boot1.txt (193426 — старый 0x14E). Стек: dxgmms2!VidSchiCheckHwProgress -> VidSchiReportHwHang -> TdrIsRecoveryRequired -> TdrBugcheckOnTimeout (планировщик отправил DMA-буфер, fence не двинулся). Arg2 qcdx+0x154d0 — «owner tag», не доказывает прежнюю стену.
- !fxdevice \_SB.GPU0: Component 0 (MDP?) F0 ACTIVE (RefCount 1); Component 1 F0/глубочайшее F1 IDLE (RefCount 0) → на момент зависания CX НЕ в F1: гипотеза «виновата наша правка F1» НЕ подтверждена. Компоненты 2..11 — скелеты.
- Реальных [FIXED] в этом прогоне НЕТ (grep совпал с текстом ошибки), т.е. FIX-IDX индекс -1 не трогал → при работающем PoFx обход FIX-IDX, видимо, не нужен (кандидат на снятие).
- Кольцо ошибок qcdx (pep12c/ring.bin): хвост забит повторами ERR=0x4fa args(71,72) callerRVA qcdx+0x28d674 (~50 штук подряд, шаг ~1 мс), перед ними ERR=0x11eb; в конце afb/2fb7/d6d/2858/2882 (+0x1b79c, +0x28... ). id 4fa в logid-map отсутствует — расшифровать по байтам. Область 0x28d674 рядом с CommitVidPn 0x28da40 (дисплей).

## Разбор по байтам (20:45, p1c) — ГЛАВНЫЙ ФАКТ
- [факт] ERR=0xafb (qcdx+0x1b79c, лог внутри ISR-обработчика движка 0x1b070): аргумент3 = [sp+0x30] = RBBM_INT_0_STATUS (ldr [reg+0x804]); значение 0x800000 = бит 23. По a6xx (Linux) бит 23 = HANG_DETECT [сверить по a6xx.xml]. Бит 20 (CACHE_FLUSH_TS → fence) не пришёл.
- Вывод: ISR вызывается, регистры читаются, IRQ-линия и питание живы (H2, H3 отпадают). GPU принял работу и аппаратный детектор сообщил зависание: CP исполняет и встал / не двигается (H1: secure-режим/ZAP, либо H4: GPU-VA IB/fence). 
- Исправление к выводу про F1: !fxdevice — снимок, переходов F-state зонд не ловил. Но ISR/регистры живы → «F1 погасил CX» маловероятно.
- RAM-проверка: ctx=ffffa483ab6f3000 ([ctx+0x4570]=fxdevice подтверждён); ctx+0x290/+0x298 содержат не указатели (случайные 64-бит) — оффсеты разведчика относятся к другой структуре ([x20] в ISR); fence из RAM не снят.
- TDR_RECOVERY_CONTEXT: tag 'RDvT', +0x20 =9, +0x28=0x51b; детально не разобран.
- FIX-IDX инертен (0 [FIXED]); отдельную загрузку на его снятие не тратить.
