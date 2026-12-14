# SCOUT TDR pep12c (офлайн, p1c sha1 52ad1a14, дизассемблер llvm-objdump; RVA = VA-0x140000000)
1. qcdx+0x154d0 = DxgkDdiCollectDbgInfo (слот 0x118 таблицы DDI), НЕ ResetEngine/QueryEngineStatus: Arg2 лишь «указатель в модуле». Реально завис fence после SubmitCommand.
- [факт] Таблица DDI строится в 0x139e0..0x13dc0 (на стеке, база sp+0x50): 0xd0 Submit=0x150e0, 0xd8 Preempt=0x153e0, 0x100 ResetFromTimeout=0x297dd0, 0x108 Restart=заглушка 0x294d80, 0x110 Escape=0x298190, 0x118=0x154d0, 0x120 QueryCurrentFence=0x298480, 0x30 ISR=0x14100, 0x38 DPC=0x14d30. Имена слотов по d3dkmddi.h [гипотеза, но 0xd0/0x100 сходятся]. 0x154d0 вызывает только 0x9720 (bl @0x9794, код 0xe2).
- [факт] Стек: VidSchiScheduleCommandToRun→WaitForSchedulerEvents→CheckHwProgress→ReportHwHang→TdrIsRecoveryRequired→TdrBugcheckOnTimeout.
2. Путь [факт]: 0x150e0 берёт движок [ctx+0x628+n*0x6a8], если [+8]≠0 вызывает cb [+0x28]. HW-таблица (0x2b7210): ctx+0x1218=0x1bbd0 (связь cb→0x1bbd0 [гипотеза]). 0x1bbd0: MEM_WRITE (0x703d8003) в [ctx+0x290]+0x28/0x30, IB (0x1dd60), хвост 0x1d820: EVENT_WRITE, CACHE_FLUSH_TS (0x80000004, бит IRQ) пишет fence в [ctx+0x290]+8; затем 0x1d3e0 и 0x1a910 (WPTR→MMIO+0x201c; при [ctx+0x1080] бит11 опрос 0x2e000+0xc4c).
Сигнал fence только прерыванием (опроса нет): ISR 0x14100 зовёт cb [engine+0x40] (~0x1b070..0x1bba0): читает RBBM_INT_0_STATUS (+0x804), бит20 → fence=[ctx+0x298]+8, ack +0xdc; далее 0x14670 (DMA completed) и DPC 0x14d30.
3. Гипотезы (по убыванию [гипотеза]) и проба. Единая проба без правок: bp .text 0x150e0 (+0x1bbd0, +0x14100 счётчик); после submit читать MMIO +0x2018/+0x201c (RPTR/WPTR), +0x210 (RBBM_STATUS), +0x804 (INT_0), mem [ctx+0x298]+8.
 H1 CP в secure-режиме (SET_SECURE_MODE пропущен; E1d: ME_INIT idle ok, но MEM_WRITE/IB из несекурной памяти не идут): RPTR==WPTR, fence не пишется → p1d.
 H2 IRQ не доходит (GSIV 0x14C не подключён / маска +0xe0): fence в памяти есть, ISR 0x14100 не вызывался.
 H3 питание/GMU (PoFx теперь реально гасит GPU): чтения 0xFFFFFFFF/SError, RBBM_STATUS странный.
 H4 GPU-VA страницы fence/IB (SMMU/TTBR): RPTR идёт, RBBM_INT_0 с ошибками (AHB/ iommu fault), fence нет.
Не проверено: связь cb[+0x28]→0x1bbd0, QueryEngineStatus/ResetEngine (слоты >0x1b0), Arg4=0xd, значение 0x1d0b0 (w0), dxgmms2 ARM64 нет.
