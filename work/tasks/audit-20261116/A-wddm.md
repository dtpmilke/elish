# A-wddm — документация WDDM 2.x против фактов qcdx (аудит 2026-11-16)

Источники: learn.microsoft.com (текст — из исходников MicrosoftDocs/windows-driver-docs[-ddi], сверка через Context7); заголовок `work/dev/chg-ctl5/.toolchain/wdk/c/Include/10.0.28000.0/shared/d3dkmddi.h` (H); дизассемблер `work/tasks/gpu-deep-20261113/p1h.disasm.txt` (RVA). Процитированные диапазоны кода побайтно равны p1r 4D24049F (сверено). Только чтение, устройство не трогалось.

## 1. Главный кандидат [г]: служебный контекст — ядерный GDI/Present, а GDI-ускорение у нас объявлено вместе с «когерентности нет»
- [факт, MS] SupportKernelModeCommandBuffer объявляют, только если есть кэш-когерентный апертурный сегмент («GDI Hardware Acceleration», примечание к DXGK_PRESENTATIONCAPS). D3DKMDT_GDISURFACE_STAGING_CPUVISIBLE: «extensively used by the CPU», linear, в кэш-когерентном апертурном сегменте. При этом таблица «WDDM driver and feature caps» числит GDI-ускорение обязательным для полного драйвера.
- [факт, код] PresentationCaps = (x & 0xbcaffff6) | 0x082000f6 (0x2965b4..0x2965d8; литералы 0x2978b8/0x2978bc, по одной ссылке) ⇒ бит 2 SupportKernelModeCommandBuffer = 1 всегда; бит 8 DriverSupportsCddDwmInterop = 0; бит 29 NoCacheCoherentApertureMemory = ([A+0x4230]==0), то есть 1 после p1j (H:1968, 1976, 1992; в PLAN раскладка была «по памяти»).
- [факт, код] Сегмент 1: Flags 0x80405 = Aperture|CpuVisible|DirectFlip|LocalBudgetGroup, без CacheCoherent, Size 0xfff00000 (0x29e768..0x29e7d4) — от [A+0x4230] не зависит, на эталоне так же. Единственное, что внёс p1j: бит 29 = 1 при бите 2 = 1.
- [факт, код] GDI-выделения qcdx строит сам (GetStandardAllocationDriverData 0x263cd0, тип 4): для STAGING_CPUVISIBLE (2) и EXISTINGSYSMEM (5) priv[+8]|=2, priv[+0x8c]|=1 (0x263ec8..0x263ef4); p1j на это не влияет.
- [г] Служебный IB строит ядро: DxgkDdiRenderKm (GdiContext) либо DxgkDdiPresent. За: VA раздаёт dxgkrnl снизу от 0x400000, зон UMD 0x24/0x29 нет; копия 8888 linear, pitch 10240; шейдеры в глобальной зоне 0x80_; E1dc упал сразу после CopyFromScreen (startshot2.ps1:31). Против чистого GDI: в E1da та же копия шла без снимков экрана — Present остаётся кандидатом, и выключение бита 2 его не уберёт. Не подкачка: TransferVirtual (op 8, 0x27bfe0) пишет в описатель 0x400, 0x57 и число страниц ≤0x800 (0x27c1d8..0x27c230) — [г] полосы 1024 пикселя BGRA8, строка = страница.
- [г] Если подтвердится: каждое GDI-действие даёт пару смен корня user→ядро→user; на них стоят симптом 1 (E1da, E1dc) и зависание E1dd (батч 95). Связь с симптомом 4 зависит от флага Cached у staging-выделения: по MS VidMm сам сбрасывает кэш CPU для Cached-выделений в некогерентном сегменте.

## 2. Ответы по документации
**(a) GpuMmu.** Корень на процесс, таблицы ведёт VidMm. DxgkDdiSetRootPageTable — уведомление «корень контекста изменён/перемещён», контекст простаивает. Переключение при исполнении — обязанность драйвера: «The driver is responsible for making sure the correct address space is restored ahead of submitting a particular DMA buffer». Изоляцию состояния конвейера WDDM не описывает. Сбой по VA фатален для контекста: DXGK_INTERRUPT_DMA_PAGE_FAULTED → сброс движка → при неудаче TDR адаптера.
- GPUMMUCAPS qcdx [факт: gpu-mmu-geometry-scout-20261113/SCOUT.md:15–23; H:2175–2222]: Flags 0x7 (p1j): ReadOnly, NoExecute, ZeroInPte = 1; ExplicitPageTableInvalidation = 0 (VidMm вправе освобождать таблицы с действительными записями); CacheCoherentMemorySupported = 0; PageTableUpdateRequireAddressSpaceIdle = 0 (ОС меняет PTE и шлёт FlushTlb при работающем GPU); InvalidTlbEntriesNotCached = 0; LargePage, DualPte, AllowNonAligned, SysMem64KB, SysMemLargePage = 0; UpdateMode = CPU_VIRTUAL; 39 бит, 3 уровня, Leaf64K = 0x1000; SourcePageTableVaInTransfer = 0.
- BuildPagingBuffer [факт, 0x27b610..0x27b9a8]: обрабатывает 2, 5, 6, 8, 9, 11, 12, 15. Операции 10, 13 (UpdateContextAllocation), 14 (CopyPageTableEntries), 16 только пишут в кольцо ID 0x8e3/0x8f4/0x8fa/0x905 и возвращают успех (в e1cu/e1cv/e1cw-brk-ring.txt таких ID нет).
- FlushTlb (12) [факт]: 0x27cba0 → метод VCM 0x268a60 → функция интерфейса SMMU [+0x188] с доменом [PT+0x50] объекта [A+0x4150]: сброс всего домена, синхронно с CPU, без корня и диапазона; при отказе ID 0x569 и команда в буфер подкачки.
- PHYSICALADAPTERCAPS [факт, 0x296c7c..0x296c9c]: 8 узлов, PagingNodeIndex = 0 — подкачка на узле рендера.

**(b)** Ядро рождает DMA-буферы тремя путями: подкачка (SystemContext, Flags.Paging, адреса «in the context of the paging process»), DxgkDdiPresent (Flags.Present), DxgkDdiRenderKm (GdiContext, только при бите 2). См. п.1.

**(c) TDR.** DxgkDdiResetEngine возвращается, когда сброс завершён, очередь пуста, узел готов; LastAbortedFenceId вне [завершённый, отправленный] — 0x119. Не может сбросить — возвращает ошибку, ОС делает сброс адаптера (ResetFromTimeout: GPU не читает и не пишет память; RestartFromTimeout). Сброс, задевший пакет подкачки, тоже ведёт к сбросу адаптера. Прогресс — DxgkDdiQueryEngineStatus (Responsive), порог TdrDelay 2 с; VidSchiCheckHwProgress не документирован. [факт, 0x2ad4e4..0x2ad50c, 0x9bd8..0x9c1c] при незапуске GMU: ID 0x79f, статус c0150026, затем KdRefreshDebuggerNotPresent: под kd — brk и после g возврат c0150026; без kd — KeBugCheckEx(0,0,0,0,0), запасной путь ОС недостижим. [г] Доходит ли c0150026 до dxgkrnl — не читал.

**(d)** VA — страницы 4 КиБ. 64 КиБ — только через Use64KBPages сегмента или SysMem64KBPageSupported, тогда Alignment кратен 64 КиБ. Влияние Alignment на VA не документировано (у нас доказано кодом, DXGMMS2-VA-ALIGN.md). PhysicalAdapterIndex — индекс в связке адаптеров, для одного GPU не важен. Size до Alignment не дополняется ⇒ хвост последнего 64-КиБ окна цели не отображён [г: возможный остаток класса CCU].

## 3. Не проверено у qcdx
1. Кто создаёт служебный контекст и каким DDI построен его IB.
2. Во что CreateAllocation (0x262ee0) превращает priv[+8] бит 1 и priv[+0x8c] бит 0: есть ли Cached у GDI-staging.
3. Что делает SMMU-драйвер по [+0x188]: TLBIASID (каким ASID) или TLBIALL, что при GPU-SMMU в F1. Корни идут с ASID 0, TTBR1 — с ASID 1. Счётчик op 12 ($t14 в bu13) не снят.
4. QueryEngineStatus, LastAbortedFenceId; ReadOnly/Zero в 0x27c5c8; ID 0x8e3…0x905/0x569 в кольцах E1da–E1dd.

## 4. Проверки
1. **Опознать служебный контекст** — только классификация, о воспроизведении симптома 1 по этой загрузке не судить. Нестоповые точки, каждая с лимитом срабатываний и bd. dxgkrnl!ADAPTER_RENDER_DdiCreateProcess: Flags dwo(x1+0x10) (бит 0 System, бит 1 Gdi), имя poi(x1+0x30). …DdiCreateContext: Flags dwo(x1+0x10) (бит 0 System, бит 1 Gdi). …DdiSubmitCommandVirtual, печать только при qwo(x1+8) < 4 ГиБ: Flags dwo(x1+0x34) (бит 0 Paging, бит 1 Present). Смещения по H:1589–1598, 5305–5317, 5344–5357; регистр аргумента как в bu13 (не сверял).
2. Офлайн, без устройства: п.3.2 — решает связь с симптомом 4; и достижим ли построитель RECTLIST-копии из DxgkDdiRenderKm.
3. **Одна переменная, только если п.1 показал GdiContext:** p1r + литерал 0x2978bc 0x082000f6 → 0x082000f2. Ожидание: смен корня на служебный в кольце нет, startshot2 не даёт FSYNR1=1; смотреть симптомы 3 и 4. Риск: по MS функция обязательна, путь CDD без ускорения и без CddDwmInterop на этом драйвере не ходил — нужен откат.
4. Офлайн разобрать [+0x188] в qcsmmu; затем A/B готовой ручкой FlushTLBOnEverySubmit=1 по симптомам 3/4.
5. TDR-диагностика, HKLM\System\CurrentControlSet\Control\GraphicsDrivers: TdrDebugMode=1 или TdrLevel=0 — ОС не зовёт ResetEngine, зависший CP доступен для съёма; TdrDelay>2 отделяет «медленный GMU» от зависания. С ForceActive=1 на p1r: зависят ли 497/c88 от F0↔F1.

## Ссылки
- https://learn.microsoft.com/windows-hardware/drivers/display/gdi-hardware-acceleration , https://learn.microsoft.com/windows-hardware/drivers/display/wddm-driver-and-feature-caps
- https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/ns-d3dkmddi-_dxgk_presentationcaps
- https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmdt/ne-d3dkmdt-_d3dkmdt_gdisurfacetype
- https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/nc-d3dkmddi-dxgkddi_renderkm , https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/nc-d3dkmddi-dxgkddi_present
- https://learn.microsoft.com/windows-hardware/drivers/display/gpummu-model , https://learn.microsoft.com/windows-hardware/drivers/display/gpu-virtual-memory-in-wddm-2-0
- https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/ns-d3dkmddi-_dxgk_gpummucaps
- https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/nc-d3dkmddi-dxgkddi_setrootpagetable
- https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/nc-d3dkmddi-dxgkddi_submitcommandvirtual , https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/ns-d3dkmddi-_dxgk_submitcommandflags
- https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/ns-d3dkmddi-_dxgk_createcontextflags , https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/ns-d3dkmddi-_dxgk_createprocessflags , https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/nc-d3dkmddi-dxgkddi_createprocess
- https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/ne-d3dkmddi-_dxgk_buildpagingbuffer_operation
- https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/ns-d3dkmddi-_dxgk_buildpagingbuffer_updatepagetable , …_flushtlb , …_transfervirtual , …_updatecontextallocation , …_notifyresidency , …_copypagetableentries
- https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/ne-d3dkmddi-_dxgk_interrupt_type (DMA_PAGE_FAULTED)
- https://learn.microsoft.com/windows-hardware/drivers/display/tdr-changes-in-windows-8 , https://learn.microsoft.com/windows-hardware/drivers/display/timeout-detection-and-recovery , https://learn.microsoft.com/windows-hardware/drivers/display/tdr-registry-keys , https://learn.microsoft.com/windows-hardware/drivers/display/thread-synchronization-and-tdr
- https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/nc-d3dkmddi-dxgkddi_resetengine , …dxgkddi_resetfromtimeout , …dxgkddi_restartfromtimeout , https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/ns-d3dkmddi-_dxgk_enginestatus
- https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/ns-d3dkmddi-_dxgk_allocationinfo , https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/ns-d3dkmddi-_dxgk_allocationinfoflags , https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dkmddi/ns-d3dkmddi-_dxgk_segmentflags , https://learn.microsoft.com/windows-hardware/drivers/ddi/d3dukmdt/ns-d3dukmdt-_dxgk_pte
