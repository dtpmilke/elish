#include "a650_render_platform.h"

#define ELISH_RENDER_TAG 'r6LE'
/* The native DMA provider consumes physical memory objects and ADLs. */
#define ELISH_RENDER_DDI DXGKDDI_INTERFACE_VERSION_WDDM2_9
#define ELISH_APERTURE_PAGES (A650_APERTURE_SIZE / A650_PAGE_BYTES)

static PDRIVER_OBJECT render_driver;

typedef struct ElishRenderAdapter {
    PDEVICE_OBJECT pdo;
    FAST_MUTEX lock;
    A650RenderQueue queue;
    A650Engine engine;
    ElishA650DriverFirmware firmware;
    BOOLEAN stopping;
    volatile LONG irq_enabled;
    volatile LONG dpc_pending;
    DXGKCB_SYNCHRONIZE_EXECUTION synchronize_irq;
    DXGKCB_NOTIFY_INTERRUPT notify_irq;
    DXGKCB_QUEUE_DPC queue_dpc;
    DXGKCB_NOTIFY_DPC notify_dpc;
    HANDLE dxgk_device;
} ElishRenderAdapter;

static DXGKDDI_ADD_DEVICE ElishRenderAdd;
static DXGKDDI_START_DEVICE ElishRenderStart;
static DXGKDDI_QUERYADAPTERINFO ElishRenderQuery;
static DXGKDDI_STOP_DEVICE ElishRenderStop;
static DXGKDDI_REMOVE_DEVICE ElishRenderRemove;
static DXGKDDI_UNLOAD ElishRenderUnload;
static DXGKDDI_BUILDPAGINGBUFFER ElishRenderPaging;
static DXGKDDI_SUBMITCOMMANDVIRTUAL ElishRenderSubmit;
static DXGKDDI_QUERYCURRENTFENCE ElishRenderFence;
static DXGKDDI_INTERRUPT_ROUTINE ElishRenderInterrupt;
static DXGKDDI_DPC_ROUTINE ElishRenderDpc;

static void LockAdapter(ElishRenderAdapter *adapter)
{
    KeEnterCriticalRegion();
    ExAcquireFastMutexUnsafe(&adapter->lock);
}

static void UnlockAdapter(ElishRenderAdapter *adapter)
{
    ExReleaseFastMutexUnsafe(&adapter->lock);
    KeLeaveCriticalRegion();
}

static NTSTATUS RenderStatus(A650RenderResult result)
{
    switch (result) {
    case A650_RENDER_OK: return STATUS_SUCCESS;
    case A650_RENDER_INVALID: return STATUS_INVALID_PARAMETER;
    case A650_RENDER_BUSY: return STATUS_DEVICE_BUSY;
    case A650_RENDER_NO_SPACE: return STATUS_INSUFFICIENT_RESOURCES;
    case A650_RENDER_BACKEND_ERROR: return STATUS_IO_DEVICE_ERROR;
    }
    return STATUS_UNSUCCESSFUL;
}

_Use_decl_annotations_
static NTSTATUS ElishRenderAdd(CONST PDEVICE_OBJECT pdo, PVOID *context)
{
    *context = NULL;
    ElishRenderAdapter *adapter = ExAllocatePool2(POOL_FLAG_NON_PAGED, sizeof(*adapter), ELISH_RENDER_TAG);
    if (!adapter)
        return STATUS_INSUFFICIENT_RESOURCES;
    adapter->pdo = pdo;
    ExInitializeFastMutex(&adapter->lock);
    *context = adapter;
    return STATUS_SUCCESS;
}

/* The OS can ask for the protocol version before StartDevice. */
_Use_decl_annotations_
static NTSTATUS APIENTRY ElishRenderQuery(CONST HANDLE context, CONST DXGKARG_QUERYADAPTERINFO *query)
{
    if (!context || !query)
        return STATUS_INVALID_PARAMETER;
    if (query->Type != DXGKQAITYPE_WDDMDEVICECAPS)
        return STATUS_NOT_SUPPORTED;
    if (!query->pInputData || !query->pOutputData ||
        query->InputDataSize < sizeof(DXGK_WDDMDEVICECAPSIN) ||
        query->OutputDataSize < sizeof(DXGK_WDDMDEVICECAPS))
        return STATUS_INVALID_PARAMETER;
    DXGK_WDDMDEVICECAPSIN input;
    RtlCopyMemory(&input, query->pInputData, sizeof(input));
    if (input.DxgkrnlInterfaceVersion < ELISH_RENDER_DDI)
        return STATUS_REVISION_MISMATCH;
    const DXGK_WDDMDEVICECAPS caps = {DXGKDDI_WDDMv2_9};
    RtlCopyMemory(query->pOutputData, &caps, sizeof(caps));
    return STATUS_SUCCESS;
}

_Use_decl_annotations_
static NTSTATUS ElishRenderStart(CONST PVOID context, PDXGK_START_INFO start,
                                 PDXGKRNL_INTERFACE dxgk, PULONG sources, PULONG children)
{
    ElishRenderAdapter *adapter = context;
    DXGK_DEVICE_INFO info = {0};
    A650RenderBackend backend = {0};
    UNREFERENCED_PARAMETER(start);
    *sources = 0;
    *children = 0;

    if (!dxgk || dxgk->Size < RTL_SIZEOF_THROUGH_FIELD(DXGKRNL_INTERFACE, DxgkCbFreeAdl)) {
        DbgPrintEx(DPFLTR_IHVVIDEO_ID, DPFLTR_ERROR_LEVEL,
                   "ELISH_A650_START phase=interface-size size=%lu\n", dxgk ? dxgk->Size : 0UL);
        return STATUS_NOT_SUPPORTED;
    }
    if (dxgk->Version < ELISH_RENDER_DDI) {
        DbgPrintEx(DPFLTR_IHVVIDEO_ID, DPFLTR_ERROR_LEVEL,
                   "ELISH_A650_START phase=interface-version version=0x%lx\n", dxgk->Version);
        return STATUS_REVISION_MISMATCH;
    }
    if (!dxgk->DeviceHandle || !dxgk->DxgkCbGetDeviceInformation)
        return STATUS_NOT_SUPPORTED;
    NTSTATUS status = dxgk->DxgkCbGetDeviceInformation(dxgk->DeviceHandle, &info);
    if (!NT_SUCCESS(status))
        return status;
    if (info.PhysicalDeviceObject != adapter->pdo)
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    LockAdapter(adapter);
    if (adapter->queue.gpu.profile) {
        status = STATUS_INVALID_DEVICE_STATE;
    } else {
        status = ElishOpenRenderPlatform(render_driver, &info, dxgk, &adapter->engine, &backend,
                                         &adapter->firmware);
        if (NT_SUCCESS(status)) {
            if (backend.interrupt && (!backend.enable_irq || !backend.disable_irq || !dxgk->DxgkCbNotifyInterrupt ||
                !dxgk->DxgkCbQueueDpc || !dxgk->DxgkCbNotifyDpc || !dxgk->DxgkCbSynchronizeExecution))
                status = STATUS_NOT_SUPPORTED;
            else
                status = RenderStatus(a650_render_open(&adapter->queue, &backend));

            if (NT_SUCCESS(status))
                adapter->stopping = FALSE;
            if (NT_SUCCESS(status) && backend.interrupt) {
                adapter->dxgk_device = dxgk->DeviceHandle;
                adapter->synchronize_irq = dxgk->DxgkCbSynchronizeExecution;
                adapter->notify_irq = dxgk->DxgkCbNotifyInterrupt;
                adapter->queue_dpc = dxgk->DxgkCbQueueDpc;
                adapter->notify_dpc = dxgk->DxgkCbNotifyDpc;
                InterlockedExchange(&adapter->irq_enabled, 1);
                backend.enable_irq(backend.context);
            }
            if (!NT_SUCCESS(status) && backend.close)
                (void)backend.close(backend.context);
            if (!NT_SUCCESS(status) && adapter->engine.stage == A650_ENGINE_OFF)
                ElishReleaseDriverFirmware(&adapter->firmware);
        }
    }
    UnlockAdapter(adapter);
    return status;
}

static KSYNCHRONIZE_ROUTINE SynchronizeRenderIrq;

_Use_decl_annotations_
static BOOLEAN SynchronizeRenderIrq(PVOID context)
{
    UNREFERENCED_PARAMETER(context);
    return TRUE;
}

_Use_decl_annotations_
static NTSTATUS ElishRenderStop(CONST PVOID context)
{
    ElishRenderAdapter *adapter = context;
    LockAdapter(adapter);
    NTSTATUS status = STATUS_SUCCESS;
    adapter->stopping = TRUE;
    if (InterlockedExchange(&adapter->irq_enabled, 0))
        adapter->queue.backend.disable_irq(adapter->queue.backend.context);
    if (adapter->synchronize_irq) {
        BOOLEAN done = FALSE;
        status = adapter->synchronize_irq(adapter->dxgk_device, SynchronizeRenderIrq, adapter, 0, &done);
        if (NT_SUCCESS(status) && !done)
            status = STATUS_IO_DEVICE_ERROR;
        if (NT_SUCCESS(status)) {
            KeFlushQueuedDpcs();
            adapter->synchronize_irq = NULL;
        }
    }
    if (NT_SUCCESS(status)) {
        status = RenderStatus(a650_render_close(&adapter->queue));
        if (NT_SUCCESS(status) && a650_engine_close(&adapter->engine))
            status = STATUS_IO_DEVICE_ERROR;
        if (NT_SUCCESS(status))
            ElishReleaseDriverFirmware(&adapter->firmware);
    }
    UnlockAdapter(adapter);
    return status;
}

_Use_decl_annotations_
static NTSTATUS ElishRenderRemove(CONST PVOID context)
{
    NTSTATUS status = ElishRenderStop(context);
    if (NT_SUCCESS(status))
        ExFreePoolWithTag(context, ELISH_RENDER_TAG);
    return status;
}

static VOID ElishRenderUnload(VOID)
{
}

static BOOLEAN ApertureRange(UINT segment, SIZE_T offset, SIZE_T pages)
{
    return segment == A650_APERTURE_SEGMENT && pages != 0 &&
           offset < ELISH_APERTURE_PAGES && pages <= ELISH_APERTURE_PAGES - offset;
}

static NTSTATUS UpdateAperture(A650RenderQueue *queue, const DXGKARG_BUILDPAGINGBUFFER *args)
{
    if (args->Operation == DXGK_OPERATION_MAP_APERTURE_SEGMENT) {
        const PMDL mdl = args->MapApertureSegment.pMdl;
        const SIZE_T offset = args->MapApertureSegment.OffsetInPages;
        const SIZE_T pages = args->MapApertureSegment.NumberOfPages;
        if (!mdl || !ApertureRange(args->MapApertureSegment.SegmentId, offset, pages))
            return STATUS_INVALID_PARAMETER;

        const SIZE_T mdl_pages = ADDRESS_AND_SIZE_TO_SPAN_PAGES(MmGetMdlVirtualAddress(mdl), MmGetMdlByteCount(mdl));
        const ULONG mdl_offset = args->MapApertureSegment.MdlOffset;
        if (mdl_offset >= mdl_pages || pages > mdl_pages - mdl_offset)
            return STATUS_INVALID_PARAMETER;

        const A650Map map = {A650_APERTURE_BASE + offset * A650_PAGE_BYTES, pages * A650_PAGE_BYTES,
                             mdl, mdl_offset, (uint8_t)args->MapApertureSegment.Flags.CacheCoherent, 0, 0};
        return RenderStatus(a650_render_map(queue, &map));
    }
    if (args->Operation == DXGK_OPERATION_MAP_APERTURE_SEGMENT2) {
        const DXGK_ADL *adl = &args->MapApertureSegment2.Adl;
        const SIZE_T offset = args->MapApertureSegment2.OffsetInPages;
        const SIZE_T pages = args->MapApertureSegment2.NumberOfPages;
        const ULONG adl_offset = args->MapApertureSegment2.AdlOffset;
        if (!ApertureRange(args->MapApertureSegment2.SegmentId, offset, pages) ||
            adl->Flags.Reserved || args->MapApertureSegment2.Flags.Reserved ||
            adl_offset >= adl->PageCount || pages > adl->PageCount - adl_offset)
            return STATUS_INVALID_PARAMETER;
        if (!adl->Flags.Contiguous)
            return STATUS_NOT_SUPPORTED;

        const uint64_t last_page = UINT64_MAX / A650_PAGE_BYTES;
        const uint64_t last_offset = adl_offset + (uint64_t)pages - 1;
        if (last_offset > last_page || adl->BasePageNumber > last_page - last_offset)
            return STATUS_INVALID_PARAMETER;

        const A650Map map = {A650_APERTURE_BASE + offset * A650_PAGE_BYTES, pages * A650_PAGE_BYTES,
                             NULL, 0, (uint8_t)args->MapApertureSegment2.Flags.CacheCoherent, 1,
                             ((uint64_t)adl->BasePageNumber + adl_offset) * A650_PAGE_BYTES};
        return RenderStatus(a650_render_map(queue, &map));
    }
    if (args->Operation == DXGK_OPERATION_UNMAP_APERTURE_SEGMENT) {
        const SIZE_T offset = args->UnmapApertureSegment.OffsetInPages;
        const SIZE_T pages = args->UnmapApertureSegment.NumberOfPages;
        if (!ApertureRange(args->UnmapApertureSegment.SegmentId, offset, pages) ||
            args->UnmapApertureSegment.DummyPage.QuadPart < 0)
            return STATUS_INVALID_PARAMETER;
        return RenderStatus(a650_render_unmap(queue, A650_APERTURE_BASE + offset * A650_PAGE_BYTES,
                                              pages * A650_PAGE_BYTES,
                                              (uint64_t)args->UnmapApertureSegment.DummyPage.QuadPart));
    }
    return STATUS_NOT_SUPPORTED;
}

_Use_decl_annotations_
static NTSTATUS APIENTRY ElishRenderPaging(CONST HANDLE context, DXGKARG_BUILDPAGINGBUFFER *args)
{
    ElishRenderAdapter *adapter = context;
    LockAdapter(adapter);
    NTSTATUS status = adapter->queue.gpu.profile && !adapter->stopping ?
        UpdateAperture(&adapter->queue, args) : STATUS_DEVICE_NOT_READY;
    UnlockAdapter(adapter);
    return status;
}

_Use_decl_annotations_
static NTSTATUS APIENTRY ElishRenderSubmit(CONST HANDLE context, const DXGKARG_SUBMITCOMMANDVIRTUAL *args)
{
    ElishRenderAdapter *adapter = context;
    if (args->NodeOrdinal || args->EngineOrdinal || args->Flags.Value || !args->hContext)
        return STATUS_NOT_SUPPORTED;
    LockAdapter(adapter);
    NTSTATUS status = adapter->queue.gpu.profile && !adapter->stopping ?
        RenderStatus(a650_render_submit(&adapter->queue, args->DmaBufferVirtualAddress,
                                       args->DmaBufferSize, args->SubmissionFenceId)) : STATUS_DEVICE_NOT_READY;
    UnlockAdapter(adapter);
    return status;
}

_Use_decl_annotations_
static NTSTATUS APIENTRY ElishRenderFence(CONST HANDLE context, DXGKARG_QUERYCURRENTFENCE *args)
{
    ElishRenderAdapter *adapter = context;
    if (args->NodeOrdinal || args->EngineOrdinal)
        return STATUS_INVALID_PARAMETER;
    LockAdapter(adapter);
    NTSTATUS status = adapter->queue.gpu.profile && !adapter->stopping ?
        RenderStatus(a650_render_poll(&adapter->queue, &args->CurrentFence)) : STATUS_DEVICE_NOT_READY;
    UnlockAdapter(adapter);
    return status;
}

_Use_decl_annotations_
static BOOLEAN ElishRenderInterrupt(CONST PVOID context, ULONG message)
{
    ElishRenderAdapter *adapter = context;
    if (message || !InterlockedCompareExchange(&adapter->irq_enabled, 0, 0))
        return FALSE;

    uint32_t submission_id = 0;
    const A650RenderBackend *backend = &adapter->queue.backend;
    const A650IrqResult result = backend->interrupt(backend->context, &submission_id);
    if (result == A650_IRQ_COMPLETE || result == A650_IRQ_FAULT) {
        DXGKARGCB_NOTIFY_INTERRUPT_DATA data = {0};
        if (result == A650_IRQ_COMPLETE) {
            data.InterruptType = DXGK_INTERRUPT_DMA_COMPLETED;
            data.DmaCompleted.SubmissionFenceId = submission_id;
        } else {
            data.InterruptType = DXGK_INTERRUPT_DMA_FAULTED;
            data.DmaFaulted.FaultedFenceId = submission_id;
            data.DmaFaulted.Status = STATUS_IO_DEVICE_ERROR;
        }
        adapter->notify_irq(adapter->dxgk_device, &data);
        InterlockedOr(&adapter->dpc_pending, result == A650_IRQ_FAULT ? 3 : 1);
        (void)adapter->queue_dpc(adapter->dxgk_device);
    }
    return result != A650_IRQ_NONE;
}

static VOID ElishRenderDpc(CONST PVOID context)
{
    ElishRenderAdapter *adapter = context;
    const LONG pending = InterlockedExchange(&adapter->dpc_pending, 0);
    if (pending & 2)
        DbgPrintEx(DPFLTR_IHVVIDEO_ID, DPFLTR_ERROR_LEVEL, "ELISH_A650_IRQ CP/fence fault\n");
    if (pending)
        adapter->notify_dpc(adapter->dxgk_device);
}

NTSTATUS DriverEntry(_In_ PDRIVER_OBJECT driver, _In_ PUNICODE_STRING registry)
{
    render_driver = driver;
    DRIVER_INITIALIZATION_DATA init = {0};
    init.Version = ELISH_RENDER_DDI;
    init.DxgkDdiAddDevice = ElishRenderAdd;
    init.DxgkDdiStartDevice = ElishRenderStart;
    init.DxgkDdiQueryAdapterInfo = ElishRenderQuery;
    init.DxgkDdiStopDevice = ElishRenderStop;
    init.DxgkDdiRemoveDevice = ElishRenderRemove;
    init.DxgkDdiUnload = ElishRenderUnload;
    init.DxgkDdiBuildPagingBuffer = ElishRenderPaging;
    init.DxgkDdiSubmitCommandVirtual = ElishRenderSubmit;
    init.DxgkDdiQueryCurrentFence = ElishRenderFence;
    init.DxgkDdiInterruptRoutine = ElishRenderInterrupt;
    init.DxgkDdiDpcRoutine = ElishRenderDpc;
    return DxgkInitialize(driver, registry, &init);
}
