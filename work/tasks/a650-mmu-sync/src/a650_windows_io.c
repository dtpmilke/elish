#include "a650_windows_io.h"
#include "a650_board.h"
#include "a650_hfi.h"

/* Candidate Windows layout observed in the saved E1g GPU0 request.
   The GMU subwindow at +0xa000 fits inside its parent allocation. */
#define ELISH_GPU_BASE UINT64_C(0x03d00000)
#define ELISH_GPU_BYTES 0x40000u
#define ELISH_GMU_PARENT UINT64_C(0x03d60000)
#define ELISH_GMU_PARENT_BYTES 0x3f000u
#define ELISH_GMU_OFFSET 0xa000u
#define ELISH_GMU_BYTES 0x30000u
#define ELISH_GMU_ITCM_DWORD 0x1b400u
#define ELISH_GMU_DTCM_DWORD 0x1c400u
#define ELISH_GMU_TCM_BYTES 0x4000u
#define ELISH_GMU_CM3_RESET_DWORD 0x1f800u
#define ELISH_GMU_CM3_BOOT_DWORD 0x1f801u
#define ELISH_GMU_CM3_RESULT_DWORD 0x1f81cu
#define ELISH_GMU_CM3_CONFIG_DWORD 0x1f82du
#define ELISH_GMU_LOG_ADDR_DWORD 0x1f900u
#define ELISH_GMU_LOG_WPTR_DWORD 0x1f901u
#define ELISH_GMU_QTBL_INFO_DWORD 0x1f984u
#define ELISH_GMU_QTBL_ADDR_DWORD 0x1f985u
#define ELISH_GMU_HFI_INIT_DWORD 0x1f986u
#define ELISH_GMU_HFI_RING_DWORD 0x1f994u
#define ELISH_GMU_IRQ_CLEAR_DWORD 0x1f991u
#define ELISH_GMU_IRQ_INFO_DWORD 0x1f992u
#define ELISH_GMU_GPU_REQUEST (1u << 30)
#define ELISH_GMU_GPU_ACK (1u << 31)
#define ELISH_GMU_GPU_RELEASE (1u << 31)
#define ELISH_GMU_CM3_FAULT (1u << 23)
#define ELISH_CP_SQE_BASE_LO 0x830u
#define ELISH_CP_SQE_BASE_HI 0x831u

NTSTATUS ElishFindA650Resources(const CM_RESOURCE_LIST *translated, ElishA650Resources *out)
{
    ElishA650Resources found = {0};
    RtlZeroMemory(out, sizeof(*out));
    if (!translated)
        return STATUS_NOT_SUPPORTED;
    if (translated->Count != 1)
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    const CM_PARTIAL_RESOURCE_LIST *resources = &translated->List[0].PartialResourceList;
    for (ULONG i = 0; i < resources->Count; ++i) {
        const CM_PARTIAL_RESOURCE_DESCRIPTOR *entry = &resources->PartialDescriptors[i];
        if (entry->Type == CmResourceTypeInterrupt) {
            if (!(entry->Flags & (CM_RESOURCE_INTERRUPT_MESSAGE | CM_RESOURCE_INTERRUPT_LATCHED)) &&
                entry->u.Interrupt.Vector && entry->u.Interrupt.Affinity)
                ++found.interrupt_count;
            continue;
        }
        if (entry->Type != CmResourceTypeMemory)
            continue;
        const LONGLONG base = entry->u.Memory.Start.QuadPart;
        const ULONG length = entry->u.Memory.Length;
        if (base == ELISH_GPU_BASE) {
            if (found.gpu_length || length != ELISH_GPU_BYTES ||
                (entry->Flags & (CM_RESOURCE_MEMORY_READ_ONLY | CM_RESOURCE_MEMORY_WRITE_ONLY)))
                return STATUS_DEVICE_CONFIGURATION_ERROR;
            found.gpu_base = entry->u.Memory.Start;
            found.gpu_length = length;
        } else if (base == ELISH_GMU_PARENT) {
            if (found.gmu_length || length != ELISH_GMU_PARENT_BYTES ||
                (entry->Flags & (CM_RESOURCE_MEMORY_READ_ONLY | CM_RESOURCE_MEMORY_WRITE_ONLY)))
                return STATUS_DEVICE_CONFIGURATION_ERROR;
            found.gmu_base.QuadPart = base + ELISH_GMU_OFFSET;
            found.gmu_length = ELISH_GMU_BYTES;
        }
    }
    if (!found.gpu_length || !found.gmu_length || !found.interrupt_count)
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    *out = found;
    return STATUS_SUCCESS;
}

/* GPU0 _CRS/RESI in the saved live-SSD3.dsl, including the DISPLAY and VIDEO rows. */
static const struct {
    UCHAR type;
    ULONG base;
    ULONG length;
} ElishGpu0Profile[] = {
    {CmResourceTypeMemory,    0x0ae00000, 0x140000}, /* MDP_REGS */
    {CmResourceTypeMemory,    0x088e0000, 0x0f4000}, /* DP_PHY_REGS */
    {CmResourceTypeInterrupt, 0,          0},        /* VSYNC_INTERRUPT */
    {CmResourceTypeMemory,    ELISH_GPU_BASE, ELISH_GPU_BYTES},
    {CmResourceTypeMemory,    ELISH_GMU_PARENT, ELISH_GMU_PARENT_BYTES},
    {CmResourceTypeInterrupt, 0,          0},        /* GFX_INTERRUPT */
    {CmResourceTypeMemory,    0x0b290000, 0x00ffff}, /* GPU_PDC_SEQ_MEM */
    {CmResourceTypeMemory,    0x0b490000, 0x010000}, /* GPU_PDC_REGS */
    {CmResourceTypeMemory,    0x03d90000, 0x009000}, /* GPU_CC */
    {CmResourceTypeMemory,    0x0c200000, 0x00ffff}, /* GPU_RPMH_CPRF */
    {CmResourceTypeMemory,    0x03de0000, 0x010000}, /* GPU_RSCC */
    {CmResourceTypeMemory,    0x0aa00000, 0x200000}, /* VIDEO_REGS */
    {CmResourceTypeInterrupt, 0,          0},        /* VIDC_INTERRUPT */
    {CmResourceTypeInterrupt, 0,          0},        /* VIDC_WD_INTERRUPT */
};

NTSTATUS ElishFindA650GfxInterruptCandidate(const CM_RESOURCE_LIST *translated, ULONG *descriptor_index)
{
    if (!descriptor_index)
        return STATUS_INVALID_PARAMETER;
    *descriptor_index = MAXULONG;
    if (!translated)
        return STATUS_NOT_SUPPORTED;
    if (translated->Count != 1)
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    const CM_PARTIAL_RESOURCE_LIST *resources = &translated->List[0].PartialResourceList;
    if (resources->Count != RTL_NUMBER_OF(ElishGpu0Profile))
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    for (ULONG i = 0; i < resources->Count; ++i) {
        const CM_PARTIAL_RESOURCE_DESCRIPTOR *entry = &resources->PartialDescriptors[i];
        if (entry->Type != ElishGpu0Profile[i].type)
            return STATUS_DEVICE_CONFIGURATION_ERROR;
        if (entry->Type == CmResourceTypeMemory) {
            if (entry->u.Memory.Start.QuadPart != ElishGpu0Profile[i].base ||
                entry->u.Memory.Length != ElishGpu0Profile[i].length ||
                (entry->Flags & (CM_RESOURCE_MEMORY_READ_ONLY | CM_RESOURCE_MEMORY_WRITE_ONLY)))
                return STATUS_DEVICE_CONFIGURATION_ERROR;
            continue;
        }

        if ((entry->Flags & (CM_RESOURCE_INTERRUPT_MESSAGE | CM_RESOURCE_INTERRUPT_LATCHED)) ||
            !entry->u.Interrupt.Vector || !entry->u.Interrupt.Affinity)
            return STATUS_DEVICE_CONFIGURATION_ERROR;
        for (ULONG earlier = 0; earlier < i; ++earlier) {
            const CM_PARTIAL_RESOURCE_DESCRIPTOR *other = &resources->PartialDescriptors[earlier];
            if (other->Type != CmResourceTypeInterrupt)
                continue;
#if defined(NT_PROCESSOR_GROUPS)
            if (other->u.Interrupt.Group != entry->u.Interrupt.Group)
                continue;
#endif
            if (other->u.Interrupt.Vector == entry->u.Interrupt.Vector)
                return STATUS_DEVICE_CONFIGURATION_ERROR;
        }
    }

    *descriptor_index = 5; /* GFX_INTERRUPT in the saved profile. */
    return STATUS_SUCCESS;
}

static NTSTATUS UnmapRegisterRange(const ElishA650RegisterOps *ops, PVOID *address)
{
    if (!*address)
        return STATUS_SUCCESS;

    const NTSTATUS status = ops->unmap(ops->adapter, *address);
    if (status == STATUS_SUCCESS)
        *address = NULL;
    return status != STATUS_SUCCESS && NT_SUCCESS(status) ? STATUS_IO_DEVICE_ERROR : status;
}

static NTSTATUS CloseRegisterMaps(const ElishA650RegisterOps *ops, ElishA650RegisterMaps *maps)
{
    const NTSTATUS gmu_status = UnmapRegisterRange(ops, &maps->gmu_parent);
    const NTSTATUS gpu_status = UnmapRegisterRange(ops, &maps->gpu);
    return NT_SUCCESS(gmu_status) ? gpu_status : gmu_status;
}

static NTSTATUS OpenRegisterMaps(const ElishA650RegisterOps *ops, ElishA650RegisterMaps *maps)
{
    if (maps->gpu || maps->gmu_parent)
        return STATUS_INVALID_DEVICE_STATE;

    PVOID address = NULL;
    NTSTATUS status = ops->map(ops->adapter, ops->resources.gpu_base, ops->resources.gpu_length,
                              FALSE, FALSE, MmNonCached, &address);
    if (status != STATUS_SUCCESS)
        return NT_SUCCESS(status) ? STATUS_IO_DEVICE_ERROR : status;
    if (!address)
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    maps->gpu = address;

    /* The callback takes the resource base, so retain the parent mapping
       separately from the GMU register subwindow used by the engine. */
    PHYSICAL_ADDRESS gmu_parent = ops->resources.gmu_base;
    gmu_parent.QuadPart -= ELISH_GMU_OFFSET;
    address = NULL;
    status = ops->map(ops->adapter, gmu_parent, ELISH_GMU_PARENT_BYTES,
                      FALSE, FALSE, MmNonCached, &address);
    if (status == STATUS_SUCCESS && address) {
        maps->gmu_parent = address;
        return STATUS_SUCCESS;
    }

    const NTSTATUS cleanup = CloseRegisterMaps(ops, maps);
    if (!NT_SUCCESS(cleanup))
        return cleanup;
    return NT_SUCCESS(status) ? STATUS_DEVICE_CONFIGURATION_ERROR : status;
}

typedef struct ElishGmuUploadMemory {
    UCHAR *parent;
    UCHAR *icache;
    const A650GmuFirmwarePlan *plan;
    UCHAR *destination[A650_GMU_FW_MAX_BLOCKS];
} ElishGmuUploadMemory;

static void WriteGmuPayload(void *context, const A650GmuFwBlock *block, const uint8_t *data)
{
    const ElishGmuUploadMemory *memory = context;
    if (block->region == A650_GMU_FW_ICACHE) {
        UCHAR *dst = memory->icache ? memory->icache + block->offset :
                     memory->destination[block - memory->plan->payloads];
        RtlCopyMemory(dst, data, block->bytes);
        return;
    }

    const ULONG reg = block->region == A650_GMU_FW_ITCM ? ELISH_GMU_ITCM_DWORD : ELISH_GMU_DTCM_DWORD;
    const ULONG offset = reg * sizeof(ULONG) - (ULONG)(ELISH_GMU_PARENT - ELISH_GPU_BASE);
    volatile ULONG *destination = (volatile ULONG *)(memory->parent + offset + block->offset);
    for (ULONG i = 0; i < block->bytes; i += sizeof(ULONG)) {
        ULONG word;
        RtlCopyMemory(&word, data + i, sizeof(word));
        WRITE_REGISTER_ULONG(destination++, word);
    }
}

static NTSTATUS UploadGmuViews(const ElishA650RegisterOps *ops, const ElishA650RegisterMaps *maps,
                              PVOID icache, SIZE_T icache_bytes, const A650GmuFirmwarePlan *plan,
                              const ElishA650GmuBootMemory *boot)
{
    if (!maps->gmu_parent || (!icache && !boot) ||
        ops->resources.gmu_base.QuadPart != ELISH_GMU_PARENT + ELISH_GMU_OFFSET ||
        ops->resources.gmu_length != ELISH_GMU_BYTES)
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    ElishGmuUploadMemory memory = {maps->gmu_parent, icache, plan, {0}};
    if (boot) {
        if (!plan || plan->payload_count > A650_GMU_FW_MAX_BLOCKS ||
            plan->reservation_count > A650_GMU_FW_MAX_BLOCKS)
            return STATUS_INVALID_IMAGE_FORMAT;
        ULONG found = 0;
        for (size_t k=0; k<plan->reservation_count; ++k) {
            const A650GmuFwBlock *r = &plan->reservations[k];
            if (r->region != A650_GMU_FW_ICACHE) continue;
            ULONG i;
            for (i=0; i<ELISH_GMU_CACHE_SPANS; ++i)
                if (r->offset == ElishGmuCache[i].va - ELISH_GMU_ICACHE_IOVA &&
                    r->bytes == ElishGmuCache[i].bytes) break;
            if (i == ELISH_GMU_CACHE_SPANS || (found & (1u << i)) || !boot->icache[i])
                return STATUS_INVALID_IMAGE_FORMAT;
            found |= 1u << i;
        }
        if (found != (1u << ELISH_GMU_CACHE_SPANS)-1u) return STATUS_INVALID_IMAGE_FORMAT;
        /* Resolve every payload before the first TCM write. Never span a hole. */
        for (size_t k=0; k<plan->payload_count; ++k) {
            const A650GmuFwBlock *p = &plan->payloads[k];
            if (p->region != A650_GMU_FW_ICACHE) continue;
            for (ULONG i=0; i<ELISH_GMU_CACHE_SPANS; ++i) {
                const ULONG base = ElishGmuCache[i].va - ELISH_GMU_ICACHE_IOVA;
                if (p->offset >= base && p->bytes <= ElishGmuCache[i].bytes &&
                    p->offset-base <= ElishGmuCache[i].bytes-p->bytes) {
                    memory.destination[k] = (UCHAR *)boot->icache[i] + (p->offset-base);
                    break;
                }
            }
            if (!memory.destination[k]) return STATUS_INVALID_IMAGE_FORMAT;
        }
    }
    /* The dummy reservation has no payload in the pinned A650 firmware. */
    const A650GmuUploadTarget target = {
        &memory, {ELISH_GMU_TCM_BYTES, ELISH_GMU_TCM_BYTES, icache_bytes, 0}, WriteGmuPayload
    };
    if (a650_gmu_fw_upload(plan, &target))
        return STATUS_INVALID_IMAGE_FORMAT;
    KeMemoryBarrier();
    return STATUS_SUCCESS;
}

static NTSTATUS UploadGmuFirmware(const ElishA650RegisterOps *ops, const ElishA650RegisterMaps *maps,
                                  PVOID icache, SIZE_T icache_bytes, const A650GmuFirmwarePlan *plan)
{
    return UploadGmuViews(ops,maps,icache,icache_bytes,plan,NULL);
}

static volatile ULONG *GmuRegister(const ElishA650RegisterMaps *maps, ULONG dword)
{
    const ULONG parent_offset = (ULONG)(ELISH_GMU_PARENT - ELISH_GPU_BASE);
    const ULONG offset = dword * sizeof(ULONG) - parent_offset;
    return (volatile ULONG *)((UCHAR *)maps->gmu_parent + offset);
}

/* A650 non-legacy GPU_SET. The HFI doorbell and OOB requests use the
   same write-one register. Never copy other interrupt bits into it. */
static BOOLEAN OobWindow(const ElishA650RegisterOps *ops,const ElishA650RegisterMaps *maps)
{
    return ops && maps && maps->gmu_parent &&
        ops->resources.gmu_base.QuadPart==ELISH_GMU_PARENT+ELISH_GMU_OFFSET &&
        ops->resources.gmu_length==ELISH_GMU_BYTES;
}

int ElishGmuGpuRequest(const ElishA650RegisterOps *ops,const ElishA650RegisterMaps *maps,
                       volatile LONG *state,void (*delay)(void *,uint32_t),void *context)
{
    if (!state || !delay || !context || !OobWindow(ops,maps) || *state!=ElishOobIdle) return -1;
    volatile ULONG *info=GmuRegister(maps,ELISH_GMU_IRQ_INFO_DWORD);
    if (READ_REGISTER_ULONG(info)&(ELISH_GMU_GPU_ACK|ELISH_GMU_CM3_FAULT)) return -1;
    InterlockedExchange(state,ElishOobRequested);
    WRITE_REGISTER_ULONG(GmuRegister(maps,ELISH_GMU_HFI_RING_DWORD),ELISH_GMU_GPU_REQUEST);
    for (unsigned i=0;i<=100;++i) {
        ULONG value=READ_REGISTER_ULONG(info);
        if (value&ELISH_GMU_CM3_FAULT) return -1;
        if (value&ELISH_GMU_GPU_ACK) {
            WRITE_REGISTER_ULONG(GmuRegister(maps,ELISH_GMU_IRQ_CLEAR_DWORD),ELISH_GMU_GPU_ACK);
            for (unsigned j=0;j<=10;++j) {
                value=READ_REGISTER_ULONG(info);
                if (value&ELISH_GMU_CM3_FAULT) return -1;
                if (!(value&ELISH_GMU_GPU_ACK)) {
                    InterlockedExchange(state,ElishOobHeld);
                    return 0;
                }
                if (j<10) delay(context,1);
            }
            return -1;
        }
        if (i<100) delay(context,100);
    }
    return A650_OOB_TIMEOUT;
}

int ElishGmuGpuRelease(const ElishA650RegisterOps *ops,const ElishA650RegisterMaps *maps,
                       volatile LONG *state)
{
    if (!state || !OobWindow(ops,maps)) return -1;
    if (*state==ElishOobIdle || *state==ElishOobReleased || *state==ElishOobVerify) return 0;
    if (*state!=ElishOobHeld && *state!=ElishOobRequested) return -1;
    /* GPU_CLEAR is a notification. CM3 reset must still succeed before
       freeing any mappings. Also pair an unacknowledged request. */
    WRITE_REGISTER_ULONG(GmuRegister(maps,ELISH_GMU_HFI_RING_DWORD),ELISH_GMU_GPU_RELEASE);
    InterlockedExchange(state,ElishOobReleased);
    return 0;
}

/* CM3 is now held in reset, so no new reply can race a late ACK.
   Keep the parent window and the bus until the W1C is observed. */
int ElishGmuGpuDrain(const ElishA650RegisterOps *ops,const ElishA650RegisterMaps *maps,
                     volatile LONG *state)
{
    if (!state || !OobWindow(ops,maps) ||
        (*state!=ElishOobReleased && *state!=ElishOobVerify) ||
        READ_REGISTER_ULONG(GmuRegister(maps,ELISH_GMU_CM3_RESET_DWORD))!=1) return -1;
    volatile ULONG *info=GmuRegister(maps,ELISH_GMU_IRQ_INFO_DWORD);
    ULONG value=READ_REGISTER_ULONG(info);
    if (value==MAXULONG) return -1;
    if (value&ELISH_GMU_GPU_ACK) {
        if (*state==ElishOobVerify) return -1;
        WRITE_REGISTER_ULONG(GmuRegister(maps,ELISH_GMU_IRQ_CLEAR_DWORD),ELISH_GMU_GPU_ACK);
        InterlockedExchange(state,ElishOobVerify);
        if (READ_REGISTER_ULONG(info)&ELISH_GMU_GPU_ACK) return -1;
    }
    InterlockedExchange(state,ElishOobIdle);
    return 0;
}

static NTSTATUS HoldCm3(const ElishA650RegisterOps *ops, const ElishA650RegisterMaps *maps)
{
    if (!ops || !maps || !maps->gmu_parent ||
        ops->resources.gmu_base.QuadPart != ELISH_GMU_PARENT + ELISH_GMU_OFFSET ||
        ops->resources.gmu_length != ELISH_GMU_BYTES)
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    volatile ULONG *reset = GmuRegister(maps, ELISH_GMU_CM3_RESET_DWORD);
    WRITE_REGISTER_ULONG(reset, 1);
    return READ_REGISTER_ULONG(reset) == 1 ? STATUS_SUCCESS : STATUS_IO_DEVICE_ERROR;
}

static BOOLEAN GpuDmaReady(const ElishPoweredDomain *, const ElishGpuMemory *, uint64_t);

BOOLEAN ElishGmuPowerReady(const ElishPoweredDomain *state)
{
    if (!state) return FALSE;
    const ElishGpuMemory *gpu = state->gpu;
    return state->ready && state->held == ElishPowerRequestCount && state->provider.sample &&
           gpu && gpu->ready && gpu->boot_receipt && gpu->binding.ddr &&
           gpu->binding.ddr->lock.enter && gpu->binding.ddr->lock.leave &&
           gpu->bound_va && gpu->token && !gpu->pending_vote &&
           GpuDmaReady(state, gpu, gpu->boot_receipt);
}

static NTSTATUS ProgramCm3(const ElishA650RegisterOps *ops, const ElishA650RegisterMaps *maps,
                           const ElishPoweredDomain *state, const A650GmuFirmwarePlan *plan)
{
    const ElishA650GmuDomainMemory *domain = &state->domain;
    if (domain->count != RTL_NUMBER_OF(domain->owner) || !ElishGmuPowerReady(state))
        return STATUS_INVALID_DEVICE_STATE;
    const ElishA650GmuBootMemory *memory = &domain->boot;
    if (!memory->hfi || ((ULONG_PTR)memory->hfi & (sizeof(ULONG) - 1)) ||
        memory->hfi_bytes < ELISH_HFI_BYTES ||
        !ElishValidateGmuBootIovas(memory->hfi_iova, memory->log_iova))
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    const NTSTATUS status = UploadGmuViews(ops, maps, NULL, ELISH_GMU_ICACHE_BYTES, plan, memory);
    if (!NT_SUCCESS(status))
        return status;

    ElishInitHfiQueues(memory->hfi, memory->hfi_iova);
    WRITE_REGISTER_ULONG(GmuRegister(maps, ELISH_GMU_CM3_RESULT_DWORD), 0);
    WRITE_REGISTER_ULONG(GmuRegister(maps, ELISH_GMU_CM3_BOOT_DWORD), 2);
    WRITE_REGISTER_ULONG(GmuRegister(maps, ELISH_GMU_QTBL_ADDR_DWORD), memory->hfi_iova);
    WRITE_REGISTER_ULONG(GmuRegister(maps, ELISH_GMU_QTBL_INFO_DWORD), 1);
    /* p2j 2bc618..2bc644: aligned VA with page count minus one in bits 7:0. */
    WRITE_REGISTER_ULONG(GmuRegister(maps, ELISH_GMU_LOG_ADDR_DWORD),
                         memory->log_iova | (ELISH_GMU_LOG_PAGES - 1u));
    WRITE_REGISTER_ULONG(GmuRegister(maps, ELISH_GMU_LOG_WPTR_DWORD), 0);
    /* Restore the CM3 config after retention or an NMI snapshot. */
    WRITE_REGISTER_ULONG(GmuRegister(maps, ELISH_GMU_CM3_CONFIG_DWORD), 0x4052);
    KeMemoryBarrier();
    /* Mapping and firmware transfer can both block. Keep CM3 in reset
       unless the original request and the bus are still available. */
    if (!ElishGmuPowerReady(state)) return STATUS_INVALID_DEVICE_STATE;
    WRITE_REGISTER_ULONG(GmuRegister(maps, ELISH_GMU_CM3_RESET_DWORD), 0);
    /* The engine polls FW_INIT_RESULT. Its GMU stop holds reset again
       before the provider tears down the HFI/ICACHE mappings. */
    return STATUS_SUCCESS;
}

static NTSTATUS BootCm3(const ElishA650RegisterOps *ops, const ElishA650RegisterMaps *maps,
                        const ElishA650GmuDomainOps *domain_ops, ULONG hfi_iova, ULONG log_iova,
                        ElishPoweredDomain *state, const A650GmuFirmwarePlan *plan)
{
    if (!state) return STATUS_INVALID_PARAMETER;
    ElishA650GmuDomainMemory *domain = &state->domain;
    if (!ElishValidateGmuRequest(domain_ops,hfi_iova,log_iova))
        return STATUS_INVALID_PARAMETER;
    if (domain->count)
        return STATUS_INVALID_DEVICE_STATE;
    if (!plan || !plan->image)
        return STATUS_INVALID_IMAGE_FORMAT;

    if (!ElishGmuPowerReady(state)) return STATUS_INVALID_DEVICE_STATE;
    NTSTATUS status = HoldCm3(ops, maps);
    if (!NT_SUCCESS(status))
        return status;
    status = ElishPrepareGmuDomain(domain_ops, hfi_iova, log_iova, domain);
    if (!NT_SUCCESS(status))
        return status;
    status = ProgramCm3(ops, maps, state, plan);
    if (NT_SUCCESS(status))
        return status;

    const NTSTATUS cleanup = ElishReleaseGmuDomain(domain);
    return NT_SUCCESS(cleanup) ? status : cleanup;
}

static NTSTATUS AcquireCxOrPlatform(PVOID context, ElishPowerRequest request, PVOID *token)
{
    ElishCxBridge *b = context;
    if (!b || !token || !b->adapter || b->retired || b->transitioning)
        return STATUS_INVALID_DEVICE_STATE;
    *token = NULL;
    if (request == ElishMmu1Active || request == ElishGxReference) {
        if (!b->held)
            return STATUS_INVALID_DEVICE_STATE;
        return b->platform.acquire(b->platform.context, request, token);
    }
    if (request != ElishCxF0 || b->held)
        return STATUS_INVALID_DEVICE_STATE;
    /* Active is synchronous and can cause an F-state callback. It grants
       exactly one reference. It says nothing about GX or the GMU domain. */
    b->transitioning = TRUE;
    b->active(b->adapter, b->index);
    b->held = TRUE;
    b->transitioning = FALSE;
    *token = b;
    return STATUS_SUCCESS;
}

static NTSTATUS ReleaseCxOrPlatform(PVOID context, ElishPowerRequest request, PVOID token)
{
    ElishCxBridge *b = context;
    if (!b || !token || b->transitioning || !b->held)
        return STATUS_INVALID_DEVICE_STATE;
    if (request == ElishMmu1Active || request == ElishGxReference)
        return b->platform.release(b->platform.context, request, token);
    if (request != ElishCxF0 || token != b)
        return STATUS_INVALID_DEVICE_STATE;
    b->transitioning = TRUE;
    b->idle(b->adapter, b->index);
    b->held = FALSE;
    b->transitioning = FALSE;
    return STATUS_SUCCESS;
}

static NTSTATUS SamplePlatform(PVOID context, PVOID mmu, ElishPowerSignal signal, ULONG *value)
{
    ElishCxBridge *b = context;
    if (!b || !b->held || b->retired || b->transitioning || !mmu || !value)
        return STATUS_INVALID_DEVICE_STATE;
    return b->platform.sample(b->platform.context, mmu, signal, value);
}

static NTSTATUS BindCx(const ElishA650RegisterOps *ops, const DXGKRNL_INTERFACE *dxgk,
                       const ElishCxRegistration *registration, const ElishPowerProvider *platform,
                       ElishCxBridge *bridge, ElishPowerProvider *out)
{
    if (!ops || !dxgk || !registration || !platform || !bridge || !out ||
        !platform->acquire || !platform->release || !platform->sample || platform->context == bridge ||
        platform == out || out == &bridge->platform)
        return STATUS_INVALID_PARAMETER;
    if (bridge->retired)
        return STATUS_INVALID_DEVICE_STATE;
    if (bridge->adapter || bridge->held || bridge->transitioning)
        return STATUS_DEVICE_BUSY;
    if (dxgk->Size < FIELD_OFFSET(DXGKRNL_INTERFACE, DxgkCbSetPowerComponentIdle) +
                     sizeof(dxgk->DxgkCbSetPowerComponentIdle) ||
        dxgk->Version < DXGKDDI_INTERFACE_VERSION_WIN8 || !ops->adapter ||
        dxgk->DeviceHandle != ops->adapter || registration->adapter != ops->adapter ||
        !registration->registered || registration->cx_index != 1 ||
        registration->cx_index >= registration->component_count ||
        !dxgk->DxgkCbSetPowerComponentActive || !dxgk->DxgkCbSetPowerComponentIdle)
        return STATUS_NOT_SUPPORTED;
    bridge->adapter = ops->adapter;
    bridge->index = registration->cx_index;
    bridge->active = dxgk->DxgkCbSetPowerComponentActive;
    bridge->idle = dxgk->DxgkCbSetPowerComponentIdle;
    bridge->platform = *platform;
    *out = (ElishPowerProvider){bridge, AcquireCxOrPlatform, ReleaseCxOrPlatform, SamplePlatform};
    return STATUS_SUCCESS;
}

static NTSTATUS RetireCx(ElishCxBridge *bridge)
{
    if (!bridge || !bridge->adapter)
        return STATUS_INVALID_DEVICE_STATE;
    if (bridge->transitioning || bridge->held)
        return STATUS_DEVICE_BUSY;
    RtlZeroMemory(bridge, sizeof(*bridge));
    bridge->retired = TRUE;
    return STATUS_SUCCESS;
}

static int StopPower(ElishPoweredDomain *state)
{
    if (!state || state->gpu || state->domain.count || state->held > ElishPowerRequestCount)
        return -1;
    state->ready = FALSE;
    while (state->held) {
        ULONG i = state->held - 1;
        if (!state->tokens[i] || !state->provider.release ||
            state->provider.release(state->provider.context, (ElishPowerRequest)i,
                                    state->tokens[i]) != STATUS_SUCCESS)
            return -1;
        state->tokens[i] = NULL;
        state->held = i;
    }
    RtlZeroMemory(&state->provider, sizeof(state->provider));
    return 0;
}

BOOLEAN ElishMmuBusReady(const ElishPoweredDomain *state)
{
    if (!state || !state->provider.sample) return FALSE;
    const ElishPowerProvider *p = &state->provider;
    PVOID mmu = state->tokens[ElishMmu1Active];
    ULONG cx = 0, ahb = 0, after = 0;
    /* E190 MMU1: never sample the branch while CX is known down.
       The provider owns the wait for stable power and clocks. */
    return mmu && p->sample(p->context, mmu, ElishCxgd, &cx) == STATUS_SUCCESS &&
           cx != 0xffffffffu && (cx & 0x80000000u) &&
           p->sample(p->context, mmu, ElishGahb, &ahb) == STATUS_SUCCESS &&
           (ahb & 0x80000001u) == 1u &&
           p->sample(p->context, mmu, ElishCxgd, &after) == STATUS_SUCCESS &&
           after != 0xffffffffu && (after & 0x80000000u);
}

static int StartPower(ElishPoweredDomain *state, const ElishPowerProvider *provider)
{
    if (!state)
        return -1;
    if (state->held || state->gpu || state->domain.count)
        return A650_POWER_START_RETAINED;
    if (!provider || !provider->acquire || !provider->release || !provider->sample)
        return -1;
    state->provider = *provider;
    state->ready = FALSE;
    for (ULONG i = 0; i < ElishPowerRequestCount; ++i) {
        PVOID token = NULL;
        NTSTATUS status = state->provider.acquire(state->provider.context, (ElishPowerRequest)i, &token);
        if (token)
            state->tokens[state->held++] = token;
        if (status != STATUS_SUCCESS || !token) {
            if (state->held)
                return A650_POWER_START_RETAINED;
            RtlZeroMemory(&state->provider, sizeof(state->provider));
            return -1;
        }
        if ((i == ElishMmu1Active || i == ElishGxReference) && !ElishMmuBusReady(state))
            return A650_POWER_START_RETAINED;
    }
    state->ready = TRUE;
    return 0;
}

static int StartGmuStage(const ElishA650RegisterOps *ops, const ElishA650RegisterMaps *maps,
                         const ElishA650GmuDomainOps *domain_ops, ULONG hfi_iova, ULONG log_iova,
                         ElishPoweredDomain *state, const A650GmuFirmwarePlan *plan)
{
    if (!state)
        return -1;
    ElishA650GmuDomainMemory *domain = &state->domain;
    /* The engine may retry only after stopping this same domain. */
    if (domain->count)
        return A650_GMU_START_RETAINED;
    if (!state->ready || state->held != ElishPowerRequestCount || !state->gpu || !state->gpu->ready)
        return -1;
    NTSTATUS status = BootCm3(ops, maps, domain_ops, hfi_iova, log_iova, state, plan);
    if (status == STATUS_SUCCESS)
        return 0;
    return domain->count ? A650_GMU_START_RETAINED : -1;
}

static NTSTATUS StopCm3(const ElishA650RegisterOps *ops, const ElishA650RegisterMaps *maps,
                        ElishA650GmuDomainMemory *domain)
{
    if (!domain)
        return STATUS_INVALID_PARAMETER;
    if (!domain->count)
        return STATUS_SUCCESS;
    const NTSTATUS status = HoldCm3(ops, maps);
    return NT_SUCCESS(status) ? ElishReleaseGmuDomain(domain) : status;
}

static NTSTATUS StartHfi(const ElishA650RegisterMaps *maps)
{
    if (!maps->gmu_parent)
        return STATUS_INVALID_DEVICE_STATE;
    WRITE_REGISTER_ULONG(GmuRegister(maps, ELISH_GMU_HFI_INIT_DWORD), 1);
    return STATUS_SUCCESS;
}

static NTSTATUS SendHfi(const ElishA650RegisterMaps *maps, PVOID hfi, const ULONG *words, ULONG count)
{
    if (!maps->gmu_parent)
        return STATUS_INVALID_DEVICE_STATE;
    const NTSTATUS status = ElishWriteHfiCommand(hfi, words, count);
    if (NT_SUCCESS(status))
        WRITE_REGISTER_ULONG(GmuRegister(maps, ELISH_GMU_HFI_RING_DWORD), 1);
    return status;
}

static NTSTATUS StageSqe(const ElishA650RegisterOps *ops, const ElishA650RegisterMaps *maps,
                         PVOID cpu, SIZE_T cpu_bytes, uint64_t gpu_va, const uint8_t *image,
                         SIZE_T image_bytes)
{
    if (!maps->gpu || ops->resources.gpu_base.QuadPart != ELISH_GPU_BASE ||
        ops->resources.gpu_length != ELISH_GPU_BYTES || !cpu || cpu_bytes < ELISH_SQE_DMA_BYTES ||
        !gpu_va || (gpu_va & (A650_PAGE_BYTES - 1)) || gpu_va > UINT64_MAX - ELISH_SQE_DMA_BYTES)
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    const NTSTATUS status = ElishValidateSqeFirmware(image, image_bytes);
    if (!NT_SUCCESS(status))
        return status;

    const SIZE_T payload_bytes = image_bytes - sizeof(ULONG);
    RtlCopyMemory(cpu, image + sizeof(ULONG), payload_bytes);
    RtlZeroMemory((UCHAR *)cpu + payload_bytes, ELISH_SQE_DMA_BYTES - payload_bytes);
    KeMemoryBarrier();
    volatile ULONG *gpu = maps->gpu;
    WRITE_REGISTER_ULONG(&gpu[ELISH_CP_SQE_BASE_LO], (ULONG)gpu_va);
    WRITE_REGISTER_ULONG(&gpu[ELISH_CP_SQE_BASE_HI], (ULONG)(gpu_va >> 32));
    return STATUS_SUCCESS;
}

static uint32_t ReadGmuStatus(const ElishA650RegisterOps *ops, const ElishA650RegisterMaps *maps,
                              A650GmuRegister reg)
{
    ULONG offset;
    if (!ops || !maps || !maps->gmu_parent ||
        !NT_SUCCESS(ElishA650GmuOffset(&ops->resources, reg, &offset)) ||
        offset > ELISH_GMU_BYTES - sizeof(ULONG))
        return UINT32_MAX;
    return READ_REGISTER_ULONG((volatile ULONG *)((UCHAR *)maps->gmu_parent + ELISH_GMU_OFFSET + offset));
}

NTSTATUS ElishGetA650RegisterOps(const DXGKRNL_INTERFACE *dxgk, const CM_RESOURCE_LIST *translated,
                                ElishA650RegisterOps *out)
{
    RtlZeroMemory(out, sizeof(*out));
    if (!dxgk || dxgk->Size < FIELD_OFFSET(DXGKRNL_INTERFACE, DxgkCbUnmapMemory) + sizeof(dxgk->DxgkCbUnmapMemory) ||
        !dxgk->DeviceHandle || !dxgk->DxgkCbMapMemory || !dxgk->DxgkCbUnmapMemory)
        return STATUS_NOT_SUPPORTED;

    const NTSTATUS status = ElishFindA650Resources(translated, &out->resources);
    if (!NT_SUCCESS(status))
        return status;
    out->adapter = dxgk->DeviceHandle;
    out->board_start = ElishBoardStart;
    out->board_stop = ElishBoardStop;
    out->bind_gmu = ElishBindGmuWdkMap;
    out->retire_gmu = ElishRetireGmuWdkMap;
    out->map = dxgk->DxgkCbMapMemory;
    out->unmap = dxgk->DxgkCbUnmapMemory;
    out->open = OpenRegisterMaps;
    out->close = CloseRegisterMaps;
    out->read_gmu = ReadGmuStatus;
    out->upload_gmu = UploadGmuFirmware;
    out->boot_cm3 = BootCm3;
    out->start_gmu_stage = StartGmuStage;
    out->start_power = StartPower;
    out->bind_cx = BindCx;
    out->retire_cx = RetireCx;
    out->stop_power = StopPower;
    out->stop_cm3 = StopCm3;
    out->start_hfi = StartHfi;
    out->send_hfi = SendHfi;
    out->receive_hfi = ElishReadHfiResponse;
    out->stage_sqe = StageSqe;
    return STATUS_SUCCESS;
}

NTSTATUS ElishA650GmuOffset(const ElishA650Resources *resources, A650GmuRegister reg, ULONG *offset)
{
    ULONG dword;
    switch (reg) {
    case A650_GMU_DTCM_FW_VERSION: dword = ELISH_GMU_DTCM_DWORD + 0xff8; break;
    case A650_GMU_CM3_FW_INIT_RESULT: dword = ELISH_GMU_CM3_RESULT_DWORD; break;
    case A650_GMU_HFI_CTRL_STATUS: dword = 0x1f980; break;
    case A650_GMU_AO_GPU_CX_BUSY_STATUS: dword = 0x23b0c; break;
    case A650_GMU_AHB_FENCE_STATUS: dword = 0x23b13; break;
    case A650_GMU_SPTPRAC_PWR_CLK_STATUS: dword = 0x1f8d0; break;
    default: return STATUS_INVALID_PARAMETER;
    }

    /* KGSL register numbers are DWORD offsets from the GPU base. */
    const ULONG register_bytes = dword * sizeof(ULONG);
    const ULONG gmu_origin = (ULONG)(ELISH_GMU_PARENT + ELISH_GMU_OFFSET - ELISH_GPU_BASE);
    if (resources->gpu_base.QuadPart != ELISH_GPU_BASE ||
        resources->gmu_base.QuadPart != ELISH_GMU_PARENT + ELISH_GMU_OFFSET ||
        register_bytes < gmu_origin ||
        resources->gmu_length < register_bytes - gmu_origin + sizeof(ULONG))
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    *offset = register_bytes - gmu_origin;
    return STATUS_SUCCESS;
}

/* SM8250 A650 GPU SPI 300 is GSI 332 (0x14c) in the saved Elish
   resource request. This is the RAW interrupt, never the Windows vector. */
#define ELISH_CP_RAW_GSI 0x14cu

NTSTATUS ElishFindA650CpInterrupt(const CM_RESOURCE_LIST *raw, const CM_RESOURCE_LIST *translated,
                                ElishA650CpInterrupt *out)
{
    ElishA650CpInterrupt found = {0};
    if (!out)
        return STATUS_INVALID_PARAMETER;
    RtlZeroMemory(out, sizeof(*out));
    if (!raw || !translated)
        return STATUS_NOT_SUPPORTED;
    if (raw->Count != 1 || translated->Count != 1)
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    const CM_PARTIAL_RESOURCE_LIST *source = &raw->List[0].PartialResourceList;
    const CM_PARTIAL_RESOURCE_LIST *target = &translated->List[0].PartialResourceList;
    if (source->Count != target->Count)
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    for (ULONG i = 0; i < source->Count; ++i) {
        const CM_PARTIAL_RESOURCE_DESCRIPTOR *bus_irq = &source->PartialDescriptors[i];
        if (bus_irq->Type != CmResourceTypeInterrupt ||
            (bus_irq->Flags & CM_RESOURCE_INTERRUPT_MESSAGE) ||
            bus_irq->u.Interrupt.Vector != ELISH_CP_RAW_GSI)
            continue;
        const CM_PARTIAL_RESOURCE_DESCRIPTOR *system_irq = &target->PartialDescriptors[i];
        if (found.vector || system_irq->Type != CmResourceTypeInterrupt ||
            ((bus_irq->Flags | system_irq->Flags) & (CM_RESOURCE_INTERRUPT_LATCHED | CM_RESOURCE_INTERRUPT_MESSAGE)) ||
            !system_irq->u.Interrupt.Vector || !system_irq->u.Interrupt.Affinity)
            return STATUS_DEVICE_CONFIGURATION_ERROR;

        found.descriptor_index = i;
        found.vector = system_irq->u.Interrupt.Vector;
        found.level = system_irq->u.Interrupt.Level;
        found.affinity = system_irq->u.Interrupt.Affinity;
#if defined(NT_PROCESSOR_GROUPS)
        found.group = system_irq->u.Interrupt.Group;
#endif
    }
    if (!found.vector)
        return STATUS_NOT_FOUND;
    *out = found;
    return STATUS_SUCCESS;
}

NTSTATUS ElishProbeAssignedGfx(const DXGK_DEVICE_INFO *info, ElishQueryAssignedProperty query,
                              ElishA650CpInterrupt *out)
{
    /* The saved SSD3 contains a single full descriptor with 14 fixed-size
       rows. Never walk the property buffer based on an unchecked count. */
    struct {
        CM_RESOURCE_LIST list;
        CM_PARTIAL_RESOURCE_DESCRIPTOR extra[RTL_NUMBER_OF(ElishGpu0Profile) - 1];
    } assigned = {0};
    if (!out)
        return STATUS_INVALID_PARAMETER;
    RtlZeroMemory(out, sizeof(*out));
    if (!info || !info->PhysicalDeviceObject || !query)
        return STATUS_INVALID_PARAMETER;

    ULONG slot;
    NTSTATUS status = ElishFindA650GfxInterruptCandidate(info->TranslatedResourceList, &slot);
    if (status != STATUS_SUCCESS)
        return status;
    ULONG bytes = 0;
    status = query(info->PhysicalDeviceObject, DevicePropertyAllocatedResources,
                   sizeof(assigned), &assigned, &bytes);
    if (status != STATUS_SUCCESS)
        return NT_SUCCESS(status) ? STATUS_DEVICE_CONFIGURATION_ERROR : status;
    if (bytes != sizeof(assigned) || assigned.list.Count != 1)
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    return ElishGpu0MatchResources(&assigned.list,info->TranslatedResourceList,out);
}

NTSTATUS ElishGpu0MatchResources(const CM_RESOURCE_LIST *raw, const CM_RESOURCE_LIST *translated,
                                  ElishA650CpInterrupt *out)
{
    if (!raw || !out || raw->Count!=1) return STATUS_DEVICE_CONFIGURATION_ERROR;
    ULONG slot;
    NTSTATUS status=ElishFindA650GfxInterruptCandidate(translated,&slot);
    if (status!=STATUS_SUCCESS) return status;
    static const ULONG gsi[] = {0, 0, 0x73, 0, 0, ELISH_CP_RAW_GSI, 0,
                                0, 0, 0, 0, 0, 0xce, 0xcf};
    C_ASSERT(RTL_NUMBER_OF(gsi) == RTL_NUMBER_OF(ElishGpu0Profile));
    const CM_FULL_RESOURCE_DESCRIPTOR *bus = &raw->List[0];
    const CM_FULL_RESOURCE_DESCRIPTOR *sys = &translated->List[0];
    if (bus->BusNumber != sys->BusNumber || bus->InterfaceType != sys->InterfaceType ||
        bus->PartialResourceList.Count != RTL_NUMBER_OF(gsi))
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    for (ULONG i = 0; i < RTL_NUMBER_OF(gsi); ++i) {
        const CM_PARTIAL_RESOURCE_DESCRIPTOR *a = &bus->PartialResourceList.PartialDescriptors[i];
        const CM_PARTIAL_RESOURCE_DESCRIPTOR *b = &sys->PartialResourceList.PartialDescriptors[i];
        if (a->Type != b->Type || a->ShareDisposition != b->ShareDisposition)
            return STATUS_DEVICE_CONFIGURATION_ERROR;
        if (gsi[i]) {
            if (a->Type != CmResourceTypeInterrupt || a->u.Interrupt.Vector != gsi[i] ||
                (a->Flags & (CM_RESOURCE_INTERRUPT_MESSAGE | CM_RESOURCE_INTERRUPT_LATCHED)) ||
                !b->u.Interrupt.Level)
                return STATUS_DEVICE_CONFIGURATION_ERROR;
        } else if (a->Type != CmResourceTypeMemory ||
                   a->u.Memory.Start.QuadPart != b->u.Memory.Start.QuadPart ||
                   a->u.Memory.Length != b->u.Memory.Length ||
                   (a->Flags & (CM_RESOURCE_MEMORY_READ_ONLY | CM_RESOURCE_MEMORY_WRITE_ONLY))) {
            return STATUS_DEVICE_CONFIGURATION_ERROR;
        }
    }
    ElishA650CpInterrupt correlated;
    status = ElishFindA650CpInterrupt(raw, translated, &correlated);
    if (status != STATUS_SUCCESS || correlated.descriptor_index != slot)
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    *out = correlated;
    return STATUS_SUCCESS;
}

static void ReleaseBootDma(const ElishA650DmaOps *ops, ElishBootDma *dma)
{
    if (dma->adl) {
        const DXGKARGCB_FREE_ADL free_adl = {dma->adapter_object, dma->adl};
        ops->free_adl(&free_adl);
    }
    if (dma->mapped_base) {
        const DXGKARGCB_UNMAP_PHYSICAL_MEMORY unmap = {dma->physical_object, dma->mapped_base, dma->mapped_size};
        ops->unmap(&unmap);
    }
    if (dma->physical_object) {
        const DXGKARGCB_DESTROY_PHYSICAL_MEMORY_OBJECT destroy = {dma->physical_object, dma->adapter_object};
        ops->destroy(&destroy);
    }
    RtlZeroMemory(dma, sizeof(*dma));
}

static int PollGpuVote(ElishGpuMemory *gpu)
{
    ElishDdrOwner *ddr = gpu->binding.ddr;
    if (!gpu->pending_vote)
        return 0;
    if (ddr->gpu_confirmed != gpu->pending_vote &&
        (!ddr->armed || ddr->pending.id != ELISH_DDR_GPU ||
         ddr->transaction.token != gpu->pending_vote || elish_ddr_owner_poll_locked(ddr, 200)))
        return -1;
    if (ddr->gpu_confirmed != gpu->pending_vote)
        return -1;
    gpu->pending_vote = 0;
    return 0;
}

static int SetGpuVote(ElishGpuMemory *gpu, uint64_t peak)
{
    ElishDdrOwner *ddr = gpu->binding.ddr;
    if (ddr->armed || ddr->transaction.token || ddr->last_token == UINT64_MAX)
        return -1;
    uint64_t key = ddr->last_token + 1;
    int result = elish_ddr_gpu_locked(ddr, gpu, key, peak);
    if (ddr->armed)
        gpu->pending_vote = key;
    return result == ELISH_DDR_PENDING ? PollGpuVote(gpu) : result;
}

static int RetireGpuVoteLocked(ElishGpuMemory *gpu, ElishDdrOwner *ddr)
{
    if (ddr->gpu_owner != gpu || PollGpuVote(gpu))
        return -1;
    if (!ddr->enabled || ddr->armed || ddr->count > ELISH_DDR_MAX)
        return -1;
    size_t i = 0;
    while (i < ddr->count && ddr->clients[i].id != ELISH_DDR_GPU)
        ++i;
    if (i == ddr->count || ddr->clients[i].average ||
        (ddr->clients[i].peak && (ddr->clients[i].peak != gpu->binding.peak_bps || SetGpuVote(gpu, 0))))
        return -1;
    return 0;
}

int ElishStopGpuMemory(ElishPoweredDomain *state)
{
    if (!state || state->domain.count)
        return -1;
    ElishGpuMemory *gpu = state->gpu;
    if (!gpu)
        return 0;
    gpu->ready = FALSE;
    if (gpu->bound_va) {
        if (gpu->binding.unbind(gpu->binding.context, gpu->dma.adl, gpu->bound_va,
                                gpu->token) != STATUS_SUCCESS)
            return -1;
        gpu->bound_va = 0;
        gpu->token = NULL;
    }
    if (gpu->dma.physical_object)
        gpu->ops.release_boot(&gpu->ops, &gpu->dma);
    ElishDdrOwner *ddr = gpu->binding.ddr;
    if (ddr->lock.enter(ddr->lock.context))
        return -1;
    int result = RetireGpuVoteLocked(gpu, ddr);
    if (!result)
        result = elish_ddr_release_gpu_locked(ddr, gpu);
    ddr->lock.leave(ddr->lock.context);
    if (result)
        return -1;
    RtlZeroMemory(gpu, sizeof(*gpu));
    state->gpu = NULL;
    return 0;
}

/* Allocation and binding may block. Sample the provider outside the ledger
   lock, then recheck the original receipt. Never hold that lock over bind. */
static BOOLEAN GpuDmaReady(const ElishPoweredDomain *state, const ElishGpuMemory *gpu,
                           uint64_t receipt)
{
    ElishDdrOwner *ddr = gpu->binding.ddr;
    if (!ElishMmuBusReady(state) || ddr->lock.enter(ddr->lock.context)) return FALSE;
    int result = elish_ddr_confirm_locked(ddr, gpu, receipt, gpu->binding.peak_bps);
    ddr->lock.leave(ddr->lock.context);
    return result == 0;
}

int ElishStartGpuMemory(ElishPoweredDomain *state, ElishGpuMemory *gpu,
                        const ElishA650DmaOps *ops, const ElishGpuBinding *binding,
                        uint64_t ring_va, uint64_t fence_va)
{
    if (!state || !state->ready || state->held != ElishPowerRequestCount || state->domain.count ||
        !gpu || !ops || !ops->adapter || !ops->allocate_boot || !ops->release_boot ||
        !binding || binding->adapter != ops->adapter || !binding->bind || !binding->unbind)
        return -1;
    if (state->gpu)
        return A650_SMMU_START_RETAINED;
    if (gpu->bound_va || gpu->pending_vote || gpu->boot_receipt || gpu->ready || gpu->binding.ddr ||
        gpu->token || gpu->dma.physical_object || !ring_va || ring_va % PAGE_SIZE ||
        ring_va > UINT64_MAX - ELISH_BOOT_DMA_BYTES || fence_va != ring_va + ELISH_RING_BYTES ||
        (ring_va < A650_APERTURE_BASE + A650_APERTURE_SIZE &&
         ring_va + ELISH_BOOT_DMA_BYTES > A650_APERTURE_BASE))
        return -1;
    ElishDdrOwner *ddr = binding->ddr;
    if (!ddr || !binding->peak_bps || !ddr->lock.enter || !ddr->lock.leave ||
        ddr->lock.enter(ddr->lock.context))
        return -1;
    int result = -1;
    uint64_t receipt = 0;
    if (!elish_ddr_claim_gpu_locked(ddr, gpu)) {
        gpu->ops = *ops;
        gpu->binding = *binding;
        state->gpu = gpu;
        result = SetGpuVote(gpu, binding->peak_bps) ? A650_SMMU_START_RETAINED : 0;
        if (!result) receipt = ddr->gpu_confirmed;
    }
    ddr->lock.leave(ddr->lock.context);
    if (result) return result;
    /* A DDR vote can wait for a remote response. Revalidate the bus and
       the original receipt after that wait, before consuming DMA memory. */
    if (!GpuDmaReady(state, gpu, receipt)) return A650_SMMU_START_RETAINED;
    if (ops->allocate_boot(ops, &gpu->dma) != STATUS_SUCCESS)
        return A650_SMMU_START_RETAINED;
    if (!GpuDmaReady(state, gpu, receipt)) return A650_SMMU_START_RETAINED;
    gpu->bound_va = ring_va;
    NTSTATUS status = binding->bind(binding->context, gpu->dma.adl, ring_va,
                                     ELISH_BOOT_DMA_BYTES, &gpu->token);
    /* Binding may block. F0 alone cannot attest to the retained DDR vote.
       Recheck before opening the register windows or starting CM3. */
    if (status != STATUS_SUCCESS || !gpu->token || !GpuDmaReady(state, gpu, receipt))
        return A650_SMMU_START_RETAINED;
    gpu->boot_receipt = receipt;
    gpu->ready = TRUE;
    return 0;
}

static NTSTATUS AllocateBootDma(const ElishA650DmaOps *ops, ElishBootDma *dma)
{
    DXGKARGCB_CREATE_PHYSICAL_MEMORY_OBJECT create = {0};
    DXGKARGCB_MAP_PHYSICAL_MEMORY map = {0};
    DXGKARGCB_ALLOCATE_ADL adl = {0};
    if (dma->physical_object)
        return STATUS_INVALID_DEVICE_STATE;

    create.hAdapter = ops->adapter;
    create.Size = ELISH_BOOT_DMA_BYTES;
    create.Type = DXGK_PHYSICAL_MEMORY_TYPE_CONTIGUOUS_MEMORY;
    create.CacheType = DXGK_MEMORY_CACHING_TYPE_NON_CACHED;
    create.ContiguousMemory.HighestAcceptableAddress.QuadPart = MAXLONGLONG;
    NTSTATUS status = ops->create(&create);
    if (status != STATUS_SUCCESS)
        return NT_SUCCESS(status) ? STATUS_IO_DEVICE_ERROR : status;
    dma->physical_object = create.hPhysicalMemoryObject;
    dma->adapter_object = create.hAdapterMemoryObject;
    if (!dma->physical_object || !dma->adapter_object)
        goto invalid_result;

    map.hPhysicalMemoryObject = dma->physical_object;
    map.AccessMode = DXGK_ACCESS_MODE_KERNEL_MODE;
    map.Size = ELISH_BOOT_DMA_BYTES;
    status = ops->map(&map);
    if (status != STATUS_SUCCESS)
        goto failed;
    dma->mapped_base = map.pMappedAddress;
    dma->mapped_size = map.Size;
    if (!dma->mapped_base || map.Offset > map.Size || ELISH_BOOT_DMA_BYTES > map.Size - map.Offset ||
        ((ULONG_PTR)map.pMappedAddress + map.Offset) % sizeof(uint32_t))
        goto invalid_result;

    adl.hAdapterMemoryObject = dma->adapter_object;
    adl.Size = ELISH_BOOT_DMA_BYTES;
    adl.Flags.RequireContiguous = TRUE;
    status = ops->allocate_adl(&adl);
    if (status != STATUS_SUCCESS)
        goto failed;
    dma->adl = adl.pAdl;
    if (!dma->adl || !dma->adl->Flags.Contiguous || dma->adl->PageCount != ELISH_BOOT_DMA_BYTES / PAGE_SIZE ||
        !dma->adl->BasePageNumber || dma->adl->BasePageNumber > (UINT64_MAX - ELISH_BOOT_DMA_BYTES) / PAGE_SIZE)
        goto invalid_result;

    UCHAR *cpu = (UCHAR *)dma->mapped_base + map.Offset;
    RtlZeroMemory(cpu, ELISH_BOOT_DMA_BYTES);
    dma->ring_cpu = (uint32_t *)cpu;
    dma->fence_cpu = (volatile uint32_t *)(cpu + ELISH_RING_BYTES);
    dma->ring_logical = (uint64_t)dma->adl->BasePageNumber * PAGE_SIZE;
    dma->fence_logical = dma->ring_logical + ELISH_RING_BYTES;
    return STATUS_SUCCESS;

invalid_result:
    status = STATUS_DEVICE_CONFIGURATION_ERROR;
failed:
    ReleaseBootDma(ops, dma);
    return NT_SUCCESS(status) ? STATUS_IO_DEVICE_ERROR : status;
}

NTSTATUS ElishGetA650DmaOps(const DXGKRNL_INTERFACE *dxgk, ElishA650DmaOps *out)
{
    RtlZeroMemory(out, sizeof(*out));
    if (!dxgk || dxgk->Size < RTL_SIZEOF_THROUGH_FIELD(DXGKRNL_INTERFACE, DxgkCbFreeAdl) ||
        dxgk->Version < DXGKDDI_INTERFACE_VERSION_WDDM2_9 ||
        !dxgk->DeviceHandle || !dxgk->DxgkCbCreatePhysicalMemoryObject ||
        !dxgk->DxgkCbDestroyPhysicalMemoryObject || !dxgk->DxgkCbMapPhysicalMemory ||
        !dxgk->DxgkCbUnmapPhysicalMemory || !dxgk->DxgkCbAllocateAdl || !dxgk->DxgkCbFreeAdl)
        return STATUS_NOT_SUPPORTED;

    *out = (ElishA650DmaOps){dxgk->DeviceHandle, dxgk->DxgkCbCreatePhysicalMemoryObject,
        dxgk->DxgkCbDestroyPhysicalMemoryObject, dxgk->DxgkCbMapPhysicalMemory,
        dxgk->DxgkCbUnmapPhysicalMemory, dxgk->DxgkCbAllocateAdl, dxgk->DxgkCbFreeAdl,
        AllocateBootDma, ReleaseBootDma};
    return STATUS_SUCCESS;
}


