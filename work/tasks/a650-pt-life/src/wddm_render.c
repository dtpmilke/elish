#include "a650_render_platform.h"
#include "a650_board.h"
#include "a650_icb_db.h"

#define ELISH_RENDER_TAG 'r6LE'
/* The native DMA provider consumes physical memory objects and ADLs. */
#define ELISH_RENDER_DDI DXGKDDI_INTERFACE_VERSION_WDDM2_9
#define ELISH_APERTURE_PAGES (A650_APERTURE_SIZE / A650_PAGE_BYTES)

static PDRIVER_OBJECT render_driver;

typedef struct ElishPowerIdentity {
    GUID guid;
    UCHAR name[DXGK_POWER_COMPONENT_NAME_SIZE];
    UINT historical_type, historical_id, historical_flags;
    UINT count;
    DXGK_POWER_RUNTIME_STATE states[3];
} ElishPowerIdentity;
#include "a650_power_identity.h"

typedef struct ElishRenderAdapter {
    struct ElishRenderAdapter *next;
    ULONG adapter_id, serial;
    HANDLE device_handle, context_handle;
    PDEVICE_OBJECT pdo;
    ElishRuntimeInterface binding;
    const ElishRuntimeProfile *runtime;
    volatile LONG runtime_ready;
    volatile LONG power_phase;
    UINT fstate[ELISH_POWER_COUNT];
    BOOLEAN completion_unknown; /* serialized by the PowerChanging bit */
    FAST_MUTEX lock;
    A650RenderQueue queue;
    A650Engine engine;
    ElishA650DriverFirmware firmware;
    BOOLEAN stopping;
    volatile LONG irq_enabled;
    volatile LONG dpc_pending;
    volatile LONG retry_pending;
    DXGKCB_SYNCHRONIZE_EXECUTION synchronize_irq;
    DXGKCB_NOTIFY_INTERRUPT notify_irq;
    DXGKCB_QUEUE_DPC queue_dpc;
    DXGKCB_NOTIFY_DPC notify_dpc;
    HANDLE dxgk_device;
} ElishRenderAdapter;

/* Child DDIs receive only a driver handle. Resolve its adapter without
   dereferencing a caller-provided pointer. Lock order: registry, adapter.
   No registry lock is held over backend calls. Both targets are 64-bit. */
C_ASSERT(sizeof(ULONG_PTR) == 8);
static FAST_MUTEX registry_lock;
static ElishRenderAdapter *render_adapters;
static ULONG last_adapter_id;
static DXGKDDI_CREATEDEVICE ElishCreateDevice;
static DXGKDDI_DESTROYDEVICE ElishDestroyDevice;
static DXGKDDI_CREATECONTEXT ElishCreateContext;
static DXGKDDI_DESTROYCONTEXT ElishDestroyContext;

static DXGKDDI_ADD_DEVICE ElishRenderAdd;
static DXGKDDI_START_DEVICE ElishRenderStart;
static DXGKDDI_QUERYADAPTERINFO ElishRenderQuery;
static DXGKDDISETPOWERCOMPONENTFSTATE ElishSetFState;
static DXGKDDI_STOP_DEVICE ElishRenderStop;
static DXGKDDI_REMOVE_DEVICE ElishRenderRemove;
static DXGKDDI_UNLOAD ElishRenderUnload;
static DXGKDDI_BUILDPAGINGBUFFER ElishRenderPaging;
static DXGKDDI_SUBMITCOMMANDVIRTUAL ElishRenderSubmit;
static DXGKDDI_QUERYCURRENTFENCE ElishRenderFence;
static DXGKDDI_INTERRUPT_ROUTINE ElishRenderInterrupt;
static DXGKDDI_DPC_ROUTINE ElishRenderDpc;
static void RetryFence(ElishRenderAdapter *adapter, BOOLEAN in_dpc);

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

static void LockRegistry(void)
{
    KeEnterCriticalRegion();
    ExAcquireFastMutexUnsafe(&registry_lock);
}

static void UnlockRegistry(void)
{
    ExReleaseFastMutexUnsafe(&registry_lock);
    KeLeaveCriticalRegion();
}

static ElishRenderAdapter *LockOwner(HANDLE handle, BOOLEAN is_context)
{
    if (!handle)
        return NULL;
    const ULONG id = (ULONG)((ULONG_PTR)handle >> 32);
    LockRegistry();
    ElishRenderAdapter *owner = render_adapters;
    while (owner && owner->adapter_id != id)
        owner = owner->next;
    if (owner) {
        LockAdapter(owner);
        if (handle != (is_context ? owner->context_handle : owner->device_handle)) {
            UnlockAdapter(owner);
            owner = NULL;
        }
    }
    UnlockRegistry();
    return owner;
}

static HANDLE NewChild(ElishRenderAdapter *adapter)
{
    if (adapter->serial == MAXULONG)
        return NULL;
    return (HANDLE)(((ULONG_PTR)adapter->adapter_id << 32) | ++adapter->serial);
}

static BOOLEAN HasMappings(const A650RenderQueue *queue)
{
    for (size_t i = 0; i < RTL_NUMBER_OF(queue->maps); ++i)
        if (queue->maps[i].bytes)
            return TRUE;
    return FALSE;
}

static NTSTATUS RenderStatus(A650RenderResult result)
{
    switch (result) {
    case A650_RENDER_OK: return STATUS_SUCCESS;
    case A650_RENDER_INVALID: return STATUS_INVALID_PARAMETER;
    case A650_RENDER_BUSY: return STATUS_DEVICE_BUSY;
    case A650_RENDER_NO_SPACE: return STATUS_INSUFFICIENT_RESOURCES;
    case A650_RENDER_BACKEND_ERROR: return STATUS_IO_DEVICE_ERROR;
    case A650_RENDER_RPTR_TIMEOUT: return STATUS_IO_TIMEOUT;
    }
    return STATUS_UNSUCCESSFUL;
}

/* GPU0 H0MD component 0 and H1MD components 1..11 in saved SSD3.
   This validates structure, not provenance. Only the port supplies a profile. */
static BOOLEAN ValidRuntimeProfile(PDEVICE_OBJECT pdo, const ElishRuntimeProfile *p)
{
    ULONG needs[ELISH_POWER_COUNT] = {0};
    if (!pdo || !p || p->pdo != pdo || !p->transition || p->providers_known != ELISH_POWER_ALL)
        return FALSE;
    for (UINT i = 0; i < ELISH_POWER_COUNT; ++i) {
        const DXGK_POWER_RUNTIME_COMPONENT *c = &p->component[i];
        const ElishPowerIdentity *id = &power_identity[i];
        /* Historical mapping IDs belong to the combined display driver.
           The render port needs its own node map and completion policy. */
        if (c->StateCount != id->count || p->initial[i] >= c->StateCount ||
            c->Flags.Value || c->ComponentMapping.ComponentType != DXGK_POWER_COMPONENT_OTHER ||
            c->ProviderCount > DXGK_MAX_POWER_COMPONENT_PROVIDERS ||
            memcmp(&c->ComponentGuid, &id->guid, sizeof(GUID)) ||
            memcmp(c->ComponentName, id->name, sizeof(id->name)))
            return FALSE;
        for (UINT j = 0; j < id->count; ++j)
            if (c->States[j].TransitionLatency != id->states[j].TransitionLatency ||
                c->States[j].ResidencyRequirement != id->states[j].ResidencyRequirement ||
                c->States[j].NominalPower != id->states[j].NominalPower)
                return FALSE;
        for (UINT j = 0; j < c->ProviderCount; ++j) {
            ULONG k = c->Providers[j];
            if (k >= ELISH_POWER_COUNT || (needs[i] & (1u << k)))
                return FALSE;
            if (!p->initial[i] && p->initial[k])
                return FALSE;
            needs[i] |= 1u << k;
        }
    }
    ULONG resolved = 0;
    for (UINT pass = 0; pass < ELISH_POWER_COUNT; ++pass) {
        ULONG before = resolved;
        for (UINT i = 0; i < ELISH_POWER_COUNT; ++i)
            if (!(needs[i] & ~resolved))
                resolved |= 1u << i;
        if (before == resolved)
            break;
    }
    return resolved == ELISH_POWER_ALL;
}

/* Called before publication or during serialized PnP start. The profile
   stays referenced until RemoveDevice, including a failed engine start. */
static NTSTATUS BindRuntime(ElishRenderAdapter *adapter)
{
    if (adapter->runtime) return STATUS_SUCCESS;
    NTSTATUS status = ElishQueryRuntime(adapter->pdo, &adapter->binding);
    if (status != STATUS_SUCCESS) return status;
    const ElishRuntimeProfile *p = adapter->binding.profile;
    if (!p || !a650_icb_validate_elish(p->icb_snapshot, p->icb_snapshot_size) ||
        !ValidRuntimeProfile(adapter->pdo, p)) {
        ElishReleaseRuntime(&adapter->binding);
        return STATUS_INVALID_PARAMETER;
    }
    RtlCopyMemory(adapter->fstate, p->initial, sizeof(adapter->fstate));
    adapter->runtime = p;
    InterlockedExchange(&adapter->runtime_ready, 1);
    return STATUS_SUCCESS;
}

_Use_decl_annotations_
static NTSTATUS ElishRenderAdd(CONST PDEVICE_OBJECT pdo, PVOID *context)
{
    *context = NULL;
    ElishRenderAdapter *adapter = ExAllocatePool2(POOL_FLAG_NON_PAGED, sizeof(*adapter), ELISH_RENDER_TAG);
    if (!adapter)
        return STATUS_INSUFFICIENT_RESOURCES;
    adapter->pdo = pdo;
    NTSTATUS query_status = BindRuntime(adapter);
    if (query_status != STATUS_SUCCESS && query_status != STATUS_NOT_SUPPORTED) {
        ExFreePoolWithTag(adapter, ELISH_RENDER_TAG);
        return query_status;
    }
    ExInitializeFastMutex(&adapter->lock);
    LockRegistry();
    if (last_adapter_id == MAXULONG) {
        UnlockRegistry();
        ElishReleaseRuntime(&adapter->binding);
        ExFreePoolWithTag(adapter, ELISH_RENDER_TAG);
        return STATUS_INSUFFICIENT_RESOURCES;
    }
    adapter->adapter_id = ++last_adapter_id;
    adapter->next = render_adapters;
    render_adapters = adapter;
    UnlockRegistry();
    *context = adapter;
    return STATUS_SUCCESS;
}

_Use_decl_annotations_
static NTSTATUS APIENTRY ElishCreateDevice(CONST HANDLE context, DXGKARG_CREATEDEVICE *args)
{
    ElishRenderAdapter *adapter = context;
    if (!args->hDevice)
        return STATUS_INVALID_PARAMETER;
    if (args->Flags.Value || args->Pasid || args->hKmdProcess)
        return STATUS_NOT_SUPPORTED;
    LockAdapter(adapter);
    NTSTATUS status = STATUS_SUCCESS;
    if (adapter->stopping || !adapter->queue.gpu.profile)
        status = STATUS_DEVICE_NOT_READY;
    else if (adapter->device_handle || HasMappings(&adapter->queue))
        status = STATUS_DEVICE_BUSY;
    else {
        adapter->device_handle = NewChild(adapter);
        if (adapter->device_handle)
            args->hDevice = adapter->device_handle;
        else
            status = STATUS_INSUFFICIENT_RESOURCES;
    }
    UnlockAdapter(adapter);
    return status;
}

_Use_decl_annotations_
static NTSTATUS APIENTRY ElishCreateContext(CONST HANDLE device, DXGKARG_CREATECONTEXT *args)
{
    if (!args->hContext)
        return STATUS_INVALID_PARAMETER;
    if (args->NodeOrdinal || args->EngineAffinity != 1 || args->PrivateDriverDataSize ||
        !args->Flags.VirtualAddressing || args->Flags.Value != 4u)
        return STATUS_NOT_SUPPORTED;
    ElishRenderAdapter *adapter = LockOwner(device, FALSE);
    if (!adapter)
        return STATUS_INVALID_HANDLE;
    NTSTATUS status = STATUS_SUCCESS;
    if (adapter->stopping || !adapter->queue.gpu.profile)
        status = STATUS_DEVICE_NOT_READY;
    else if (adapter->context_handle || HasMappings(&adapter->queue))
        status = STATUS_DEVICE_BUSY;
    else {
        adapter->context_handle = NewChild(adapter);
        if (adapter->context_handle) {
            RtlZeroMemory(&args->ContextInfo, sizeof(args->ContextInfo));
            args->ContextInfo.DmaBufferSize = A650_PAGE_BYTES;
            args->ContextInfo.DmaBufferSegmentSet = 1u << (A650_APERTURE_SEGMENT - 1);
            args->hContext = adapter->context_handle;
        } else
            status = STATUS_INSUFFICIENT_RESOURCES;
    }
    UnlockAdapter(adapter);
    return status;
}

_Use_decl_annotations_
static NTSTATUS APIENTRY ElishDestroyContext(CONST HANDLE handle)
{
    ElishRenderAdapter *adapter = LockOwner(handle, TRUE);
    if (!adapter)
        return STATUS_INVALID_HANDLE;
    NTSTATUS status = STATUS_SUCCESS;
    if (adapter->stopping)
        status = STATUS_DEVICE_NOT_READY;
    else if (adapter->queue.gpu.ring.used_words) {
        RetryFence(adapter, FALSE);
        uint32_t completed;
        status = RenderStatus(a650_render_poll(&adapter->queue, &completed));
        if (NT_SUCCESS(status) && adapter->queue.gpu.ring.used_words)
            status = STATUS_DEVICE_BUSY;
    }
    if (NT_SUCCESS(status))
        adapter->context_handle = NULL;
    UnlockAdapter(adapter);
    return status;
}

_Use_decl_annotations_
static NTSTATUS APIENTRY ElishDestroyDevice(CONST HANDLE handle)
{
    ElishRenderAdapter *adapter = LockOwner(handle, FALSE);
    if (!adapter)
        return STATUS_INVALID_HANDLE;
    NTSTATUS status = STATUS_DEVICE_BUSY;
    if (!adapter->context_handle && !HasMappings(&adapter->queue)) {
        adapter->device_handle = NULL;
        status = STATUS_SUCCESS;
    }
    UnlockAdapter(adapter);
    return status;
}

static BOOLEAN CanTransition(const ElishRenderAdapter *a, UINT index, UINT target)
{
    for (UINT i = 0; i < ELISH_POWER_COUNT; ++i) {
        const DXGK_POWER_RUNTIME_COMPONENT *c = &a->runtime->component[i];
        if (i != index && a->fstate[i])
            continue;
        for (UINT j = 0; j < c->ProviderCount; ++j) {
            UINT k = c->Providers[j];
            if ((!target && i == index && a->fstate[k]) || (target && k == index))
                return FALSE;
        }
    }
    return TRUE;
}

/* WDK d3dkmddi.h GUID_DXGKDDI_POWER_MANAGEMENT_* notifications.
   These are registration events, never an acknowledgement of DDR or GX. */
enum { PowerUnregistered, PowerPrepared, PowerRunning, PowerStopped, PowerChanging=4 };
static const GUID PreparePower={0xcba549d4,0xcf3a,0x445c,{0x94,0x68,0x23,0x83,0xfd,0x52,0x31,0x16}};
static const GUID StartedPower={0x6c929c1d,0x7d76,0x4538,{0x93,0xad,0x44,0x9d,0xc9,0xfd,0xc2,0x39}};
static const GUID StoppedPower={0x0a9d9621,0xbc21,0x4dd4,{0xa0,0xfc,0xd9,0x76,0xe4,0x28,0xf7,0x38}};
static DXGKDDIPOWERRUNTIMECONTROLREQUEST ElishRuntimeControl;
_Use_decl_annotations_
static NTSTATUS APIENTRY ElishRuntimeControl(CONST HANDLE context,LPCGUID code,
    PVOID input,SIZE_T bytes,PVOID output,SIZE_T capacity,PSIZE_T written)
{
    ElishRenderAdapter *a=context;
    if (written) *written=0;
    if (!a || !code) return STATUS_INVALID_PARAMETER;
    LONG next;
    if (!memcmp(code,&PreparePower,sizeof(GUID))) next=PowerPrepared;
    else if (!memcmp(code,&StartedPower,sizeof(GUID))) next=PowerRunning;
    else if (!memcmp(code,&StoppedPower,sizeof(GUID))) next=PowerStopped;
    else return STATUS_NOT_SUPPORTED;
    if (input || output || bytes || capacity) return STATUS_INVALID_PARAMETER;
    if (!InterlockedCompareExchange(&a->runtime_ready,0,0)) return STATUS_DEVICE_NOT_READY;
    LONG old=InterlockedCompareExchange(&a->power_phase,0,0);
    for (;;) {
        if (old & PowerChanging) {
            /* A provider can reenter at DISPATCH_LEVEL. Close admission
               without waiting on it or reporting completion too early. */
            if (next!=PowerStopped) return STATUS_DEVICE_BUSY;
            LONG observed=InterlockedCompareExchange(&a->power_phase,PowerChanging|PowerStopped,old);
            if (observed==old) return STATUS_DEVICE_BUSY;
            old=observed;
            continue;
        }
        if (old==next) return STATUS_SUCCESS;
        if ((next==PowerRunning && old!=PowerPrepared) ||
            (next==PowerPrepared && old==PowerRunning)) return STATUS_INVALID_DEVICE_STATE;
        LONG seen=InterlockedCompareExchange(&a->power_phase,next,old);
        if (seen==old) return STATUS_SUCCESS;
        old=seen;
    }
}

/* Active may wait for this DDI while Start holds the passive adapter lock. */
_Use_decl_annotations_
static NTSTATUS APIENTRY ElishSetFState(CONST HANDLE context, UINT index, UINT target)
{
    ElishRenderAdapter *a = context;
    if (!a || !InterlockedCompareExchange(&a->runtime_ready, 0, 0) || index >= ELISH_POWER_COUNT ||
        target >= a->runtime->component[index].StateCount)
        return STATUS_INVALID_PARAMETER;
    LONG phase=InterlockedCompareExchange(&a->power_phase,0,0);
    if (phase & PowerChanging) return STATUS_INVALID_PARAMETER;
    if (phase==PowerStopped) return STATUS_INVALID_DEVICE_STATE;
    if (InterlockedCompareExchange(&a->power_phase,phase|PowerChanging,phase)!=phase)
        return STATUS_DEVICE_BUSY;
    UINT from = a->fstate[index];
    NTSTATUS status = STATUS_INVALID_PARAMETER;
    /* Flags.Value is zero. Do not call DxgkCbCompleteFStateTransition.
       A pending or ambiguous result violates the synchronous contract.
       Neither retry nor report stale state as success: another component
       may depend on the unknown state. Only a new adapter can recover. */
    if (a->completion_unknown)
        status = STATUS_INVALID_DEVICE_STATE;
    else if (from == target)
        status = STATUS_SUCCESS;
    else if ((!from || !target) && CanTransition(a, index, target)) {
        NTSTATUS result=STATUS_INVALID_DEVICE_STATE;
        if (ElishEnterPort(a->runtime->native_port)) {
            result = a->runtime->transition(a->pdo, index, from, target);
            ElishLeavePort(a->runtime->native_port);
        }
        if (result == STATUS_SUCCESS) {
            a->fstate[index] = target;
            status = STATUS_SUCCESS;
        } else if (NT_SUCCESS(result) || result == STATUS_IO_TIMEOUT) {
            a->completion_unknown = TRUE;
            status = STATUS_INVALID_DEVICE_STATE;
        }
    }
    InterlockedAnd(&a->power_phase,~(LONG)PowerChanging);
    return status;
}

/* The OS can ask for the protocol version before StartDevice. */
_Use_decl_annotations_
static NTSTATUS APIENTRY ElishRenderQuery(CONST HANDLE context, CONST DXGKARG_QUERYADAPTERINFO *query)
{
    if (!context || !query)
        return STATUS_INVALID_PARAMETER;
    if (query->Type==DXGKQAITYPE_DRIVERCAPS) {
        ElishRenderAdapter *a=context;
        if (!InterlockedCompareExchange(&a->runtime_ready,0,0) || !a->runtime->native_port)
            return STATUS_NOT_SUPPORTED;
        DXGK_DRIVERCAPS *caps=query->pOutputData;
        if (!caps || query->OutputDataSize<sizeof(*caps)) return STATUS_BUFFER_TOO_SMALL;
        RtlZeroMemory(caps,sizeof(*caps));
        caps->WDDMVersion=DXGKDDI_WDDMv2_9;
        caps->SupportNonVGA=TRUE;
        caps->HighestAcceptableAddress.QuadPart=-1;
        caps->GpuEngineTopology.NbAsymetricProcessingNodes=1;
        caps->SupportRuntimePowerManagement=TRUE;
        return STATUS_SUCCESS;
    }
    if (query->Type == DXGKQAITYPE_NUMPOWERCOMPONENTS || query->Type == DXGKQAITYPE_POWERCOMPONENTINFO) {
        ElishRenderAdapter *a = context;
        if (!InterlockedCompareExchange(&a->runtime_ready, 0, 0))
            return STATUS_NOT_SUPPORTED;
        if (!query->pOutputData)
            return STATUS_INVALID_PARAMETER;
        if (query->Type == DXGKQAITYPE_NUMPOWERCOMPONENTS) {
            const UINT count = ELISH_POWER_COUNT;
            if (query->OutputDataSize < sizeof(count))
                return STATUS_INVALID_PARAMETER;
            RtlCopyMemory(query->pOutputData, &count, sizeof(count));
            return STATUS_SUCCESS;
        }
        UINT i;
        if (!query->pInputData || query->InputDataSize < sizeof(i) ||
            query->OutputDataSize < sizeof(DXGK_POWER_RUNTIME_COMPONENT))
            return STATUS_INVALID_PARAMETER;
        RtlCopyMemory(&i, query->pInputData, sizeof(i));
        if (i >= ELISH_POWER_COUNT)
            return STATUS_INVALID_PARAMETER;
        RtlCopyMemory(query->pOutputData, &a->runtime->component[i], sizeof(DXGK_POWER_RUNTIME_COMPONENT));
        /* Only GRAPHICS maps to the sole node of this render adapter. */
        if (i==1) {
            DXGK_POWER_RUNTIME_COMPONENT *out=query->pOutputData;
            out->ComponentMapping.ComponentType=DXGK_POWER_COMPONENT_ENGINE;
            out->ComponentMapping.EngineDesc.NodeIndex=0;
        }
        return STATUS_SUCCESS;
    }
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

    /* A lower driver can first obtain its resources at START_DEVICE.
       Never send the synchronous query under the adapter lock. */
    status = BindRuntime(adapter);
    if (status != STATUS_SUCCESS && status != STATUS_NOT_SUPPORTED)
        return status;

    LockAdapter(adapter);
    if (adapter->queue.gpu.profile) {
        status = STATUS_INVALID_DEVICE_STATE;
    } else {
        status = ElishOpenRenderPlatform(render_driver, &info, adapter->runtime, dxgk, &adapter->engine, &backend,
                                         &adapter->firmware);
        if (NT_SUCCESS(status)) {
            if (backend.interrupt && (!backend.enable_irq || !backend.disable_irq || !backend.retry_interrupt || !dxgk->DxgkCbNotifyInterrupt ||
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
                if (backend.enable_irq(backend.context)) {
                    /* The queue is already visible to the ISR. Drain through
                       StopDevice, retaining ownership if shutdown fails. */
                    adapter->stopping = TRUE;
                    if (InterlockedExchange(&adapter->irq_enabled, 0))
                        backend.disable_irq(backend.context);
                    UnlockAdapter(adapter);
                    (void)ElishRenderStop(context);
                    return STATUS_IO_DEVICE_ERROR;
                }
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
        if (NT_SUCCESS(status) && (status != STATUS_SUCCESS || !done))
            status = STATUS_IO_DEVICE_ERROR;
        if (NT_SUCCESS(status)) {
            KeFlushQueuedDpcs();
            InterlockedExchange(&adapter->retry_pending, 0);
            InterlockedExchange(&adapter->dpc_pending, 0);
            adapter->synchronize_irq = NULL;
        }
    }
    if (NT_SUCCESS(status)) {
        status = RenderStatus(a650_render_close(&adapter->queue));
        if (NT_SUCCESS(status) && a650_engine_close(&adapter->engine))
            status = STATUS_IO_DEVICE_ERROR;
        if (NT_SUCCESS(status)) {
            adapter->context_handle = NULL;
            adapter->device_handle = NULL;
            ElishReleaseDriverFirmware(&adapter->firmware);
        }
    }
    UnlockAdapter(adapter);
    return status;
}

_Use_decl_annotations_
static NTSTATUS ElishRenderRemove(CONST PVOID context)
{
    NTSTATUS status = ElishRenderStop(context);
    if (NT_SUCCESS(status)) {
        LockRegistry();
        ElishRenderAdapter **link = &render_adapters;
        while (*link && *link != context)
            link = &(*link)->next;
        if (!*link) {
            UnlockRegistry();
            return STATUS_INVALID_HANDLE;
        }
        *link = (*link)->next;
        UnlockRegistry();
        ElishReleaseRuntime(&((ElishRenderAdapter *)context)->binding);
        ExFreePoolWithTag(context, ELISH_RENDER_TAG);
    }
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
    NTSTATUS status = STATUS_DEVICE_NOT_READY;
    if (adapter->queue.gpu.profile && !adapter->stopping &&
        (adapter->context_handle || args->Operation == DXGK_OPERATION_UNMAP_APERTURE_SEGMENT)) {
        RetryFence(adapter, FALSE);
        status = UpdateAperture(&adapter->queue, args);
    }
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
    NTSTATUS status = STATUS_DEVICE_NOT_READY;
    if (adapter->queue.gpu.profile && !adapter->stopping) {
        if (args->hContext == adapter->context_handle)
            RetryFence(adapter, FALSE);
        status = args->hContext == adapter->context_handle ?
            RenderStatus(a650_render_submit(&adapter->queue, args->DmaBufferVirtualAddress,
                                            args->DmaBufferSize, args->SubmissionFenceId)) : STATUS_INVALID_HANDLE;
    }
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
    NTSTATUS status = STATUS_DEVICE_NOT_READY;
    if (adapter->queue.gpu.profile && !adapter->stopping) {
        RetryFence(adapter, FALSE);
        status = RenderStatus(a650_render_poll(&adapter->queue, &args->CurrentFence));
    }
    UnlockAdapter(adapter);
    return status;
}

/* Both callers run under the interrupt lock. A stale read schedules only
   one DPC. A still-stale DPC leaves the next check to a normal DDI or ISR. */
static void ReportInterrupt(ElishRenderAdapter *adapter, A650IrqResult result,
                            uint32_t submission_id, BOOLEAN in_dpc)
{
    if (result == A650_IRQ_DEFERRED) {
        if (!InterlockedExchange(&adapter->retry_pending, 1))
            (void)adapter->queue_dpc(adapter->dxgk_device);
        return;
    }
    if (result == A650_IRQ_COMPLETE || result == A650_IRQ_FAULT) {
        InterlockedExchange(&adapter->retry_pending, 0);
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
        if (!in_dpc)
            (void)adapter->queue_dpc(adapter->dxgk_device);
    }
}

typedef struct ElishFenceCheck {
    ElishRenderAdapter *adapter;
    BOOLEAN in_dpc;
} ElishFenceCheck;

static KSYNCHRONIZE_ROUTINE RetryAtInterrupt;

_Use_decl_annotations_
static BOOLEAN RetryAtInterrupt(PVOID context)
{
    const ElishFenceCheck *check = context;
    if (!check || !check->adapter)
        return FALSE;
    ElishRenderAdapter *adapter = check->adapter;
    if (InterlockedCompareExchange(&adapter->irq_enabled, 0, 0) &&
        InterlockedCompareExchange(&adapter->retry_pending, 0, 0)) {
        const A650RenderBackend *backend = &adapter->queue.backend;
        uint32_t id = 0;
        A650IrqResult result = backend->retry_interrupt(backend->context, &id);
        if (result == A650_IRQ_NONE || result == A650_IRQ_ACK)
            InterlockedExchange(&adapter->retry_pending, 0);
        ReportInterrupt(adapter, result, id, check->in_dpc);
    }
    return TRUE;
}

static void RetryFence(ElishRenderAdapter *adapter, BOOLEAN in_dpc)
{
    if (!InterlockedCompareExchange(&adapter->retry_pending, 0, 0) ||
        !InterlockedCompareExchange(&adapter->irq_enabled, 0, 0))
        return;
    BOOLEAN done = FALSE;
    /* A failed synchronization cannot authorize retirement. Stop drains
       queued DPCs before detaching this callback and closing the backend. */
    ElishFenceCheck check = {adapter, in_dpc};
    NTSTATUS status = adapter->synchronize_irq(adapter->dxgk_device, RetryAtInterrupt, &check, 0, &done);
    if (!NT_SUCCESS(status) || !done)
        return;
}

_Use_decl_annotations_
static BOOLEAN ElishRenderInterrupt(CONST PVOID context, ULONG message)
{
    ElishRenderAdapter *adapter = context;
    if (message || !InterlockedCompareExchange(&adapter->irq_enabled, 0, 0))
        return FALSE;
    uint32_t submission_id = 0;
    const A650RenderBackend *backend = &adapter->queue.backend;
    A650IrqResult result = backend->interrupt(backend->context, &submission_id);
    ReportInterrupt(adapter, result, submission_id, FALSE);
    return result != A650_IRQ_NONE;
}

static VOID ElishRenderDpc(CONST PVOID context)
{
    ElishRenderAdapter *adapter = context;
    RetryFence(adapter, TRUE);
    const LONG pending = InterlockedExchange(&adapter->dpc_pending, 0);
    if (pending & 2)
        DbgPrintEx(DPFLTR_IHVVIDEO_ID, DPFLTR_ERROR_LEVEL, "ELISH_A650_IRQ CP/fence fault\n");
    if (pending)
        adapter->notify_dpc(adapter->dxgk_device);
}

NTSTATUS DriverEntry(_In_ PDRIVER_OBJECT driver, _In_ PUNICODE_STRING registry)
{
    render_driver = driver;
    ExInitializeFastMutex(&registry_lock);
    DRIVER_INITIALIZATION_DATA init = {0};
    init.Version = ELISH_RENDER_DDI;
    init.DxgkDdiAddDevice = ElishRenderAdd;
    init.DxgkDdiStartDevice = ElishRenderStart;
    init.DxgkDdiQueryAdapterInfo = ElishRenderQuery;
    init.DxgkDdiSetPowerComponentFState = ElishSetFState;
    init.DxgkDdiPowerRuntimeControlRequest = ElishRuntimeControl;
    init.DxgkDdiStopDevice = ElishRenderStop;
    init.DxgkDdiRemoveDevice = ElishRenderRemove;
    init.DxgkDdiUnload = ElishRenderUnload;
    init.DxgkDdiCreateDevice = ElishCreateDevice;
    init.DxgkDdiDestroyDevice = ElishDestroyDevice;
    init.DxgkDdiCreateContext = ElishCreateContext;
    init.DxgkDdiDestroyContext = ElishDestroyContext;
    init.DxgkDdiBuildPagingBuffer = ElishRenderPaging;
    init.DxgkDdiSubmitCommandVirtual = ElishRenderSubmit;
    init.DxgkDdiQueryCurrentFence = ElishRenderFence;
    init.DxgkDdiInterruptRoutine = ElishRenderInterrupt;
    init.DxgkDdiDpcRoutine = ElishRenderDpc;
    return DxgkInitialize(driver, registry, &init);
}


