#include "a650_gmu_domain.h"
#include "a650_hfi.h"

/* Pinned 0x71 firmware, type 1 reservations in GmuCached. */
const ElishGmuSpan ElishGmuCache[ELISH_GMU_CACHE_SPANS] = {
    {0x4000,0x8000}, {0x144000,0x13000}, {0x157000,0x9000}
};

static BOOLEAN UncachedRange(ULONG iova, ULONG bytes)
{
    return iova >= ELISH_GMU_UNCACHED_START && iova <= ELISH_GMU_UNCACHED_END - bytes &&
           !(iova & (ELISH_GMU_PAGE_BYTES - 1));
}

BOOLEAN ElishValidateGmuBootIovas(ULONG hfi_iova, ULONG log_iova)
{
    return UncachedRange(hfi_iova, ELISH_HFI_BYTES) && UncachedRange(log_iova, ELISH_GMU_LOG_BYTES) &&
           (hfi_iova >= log_iova + ELISH_GMU_LOG_BYTES || log_iova >= hfi_iova + ELISH_HFI_BYTES);
}

BOOLEAN ElishValidateGmuDomainOps(const ElishA650GmuDomainOps *ops)
{
    return ops && ops->stream_id == ELISH_GMU_KERNEL_SID && ops->context_bank == ELISH_GMU_KERNEL_CB &&
           ops->map_fixed && ops->unmap_sync && ops->sync;
}

BOOLEAN ElishValidateGmuRequest(const ElishA650GmuDomainOps *ops, ULONG hfi, ULONG log)
{
    return ElishValidateGmuDomainOps(ops) &&
        (ops->map_internal ? (!hfi && !log) : ElishValidateGmuBootIovas(hfi,log));
}

/* NT_SUCCESS also accepts STATUS_TIMEOUT and STATUS_PENDING. Neither
   establishes that the hardware can see a mapping or has stopped using it. */
static NTSTATUS CompletedOperation(NTSTATUS status)
{
    if (status == STATUS_TIMEOUT)
        return STATUS_IO_TIMEOUT;
    if (status != STATUS_SUCCESS && NT_SUCCESS(status))
        return STATUS_INVALID_DEVICE_STATE;
    return status;
}

static BOOLEAN ValidView(PVOID const *views, const SIZE_T *lengths, ULONG index)
{
    const ULONG_PTR current = (ULONG_PTR)views[index];
    if (!current || (current & (sizeof(ULONG) - 1)) || current > MAXULONG_PTR - lengths[index])
        return FALSE;
    for (ULONG i = 0; i < index; ++i) {
        const ULONG_PTR previous = (ULONG_PTR)views[i];
        if (current < previous + lengths[i] && previous < current + lengths[index])
            return FALSE;
    }
    return TRUE;
}

NTSTATUS ElishReleaseGmuDomain(ElishA650GmuDomainMemory *memory)
{
    if (!memory)
        return STATUS_INVALID_PARAMETER;
    if (memory->count > RTL_NUMBER_OF(memory->owner) || (memory->count && !memory->ops.unmap_sync))
        return STATUS_INVALID_DEVICE_STATE;
    RtlZeroMemory(&memory->boot, sizeof(memory->boot));
    while (memory->count) {
        const ULONG last = memory->count - 1;
        const NTSTATUS status = CompletedOperation(memory->ops.unmap_sync(memory->ops.context, memory->owner[last]));
        if (status != STATUS_SUCCESS)
            return status;
        memory->owner[last] = NULL;
        memory->count = last;
    }
    RtlZeroMemory(&memory->ops, sizeof(memory->ops));
    return STATUS_SUCCESS;
}

NTSTATUS ElishPrepareGmuDomain(const ElishA650GmuDomainOps *ops, ULONG hfi_iova, ULONG log_iova,
                              ElishA650GmuDomainMemory *memory)
{
    if (!memory)
        return STATUS_INVALID_PARAMETER;
    if (memory->count)
        return STATUS_INVALID_DEVICE_STATE;
    if (!ElishValidateGmuRequest(ops, hfi_iova, log_iova))
        return STATUS_INVALID_PARAMETER;

    ULONG addresses[] = {0,0,0,ELISH_GMU_DUMMY_IOVA,hfi_iova,log_iova};
    SIZE_T lengths[] = {0,0,0,ELISH_GMU_PAGE_BYTES,ELISH_HFI_BYTES,ELISH_GMU_LOG_BYTES};
    C_ASSERT(RTL_NUMBER_OF(addresses) == ELISH_GMU_MAP_COUNT);
    const ULONG hfi_slot = ops->map_internal ? 5u : 4u;
    const ULONG log_slot = ops->map_internal ? 4u : 5u;
    lengths[hfi_slot]=ELISH_HFI_BYTES;
    lengths[log_slot]=ELISH_GMU_LOG_BYTES;
    for (ULONG i=0; i<ELISH_GMU_CACHE_SPANS; ++i) {
        addresses[i]=ElishGmuCache[i].va;
        lengths[i]=ElishGmuCache[i].bytes;
    }
    PVOID cpu[RTL_NUMBER_OF(addresses)] = {0};
    memory->ops = *ops;
    NTSTATUS status = STATUS_SUCCESS;
    for (ULONG i = 0; i < RTL_NUMBER_OF(addresses); ++i) {
        PVOID owner = NULL;
        if (ops->map_internal && i>=4) {
            ULONGLONG actual=0;
            status=CompletedOperation(ops->map_internal(ops->context,
                i==log_slot ? ElishGmuLog : ElishGmuHfi, lengths[i], &actual, &cpu[i], &owner));
            if (status==STATUS_SUCCESS) {
                if (actual>MAXULONG || !UncachedRange((ULONG)actual,(ULONG)lengths[i]))
                    status=STATUS_DEVICE_CONFIGURATION_ERROR;
                else addresses[i]=(ULONG)actual;
            }
        } else {
            status = CompletedOperation(ops->map_fixed(ops->context, addresses[i], lengths[i], &cpu[i], &owner));
        }
        if (owner)
            memory->owner[memory->count++] = owner;
        if (!NT_SUCCESS(status))
            break;
        if (!owner || !ValidView(cpu, lengths, i)) {
            status = STATUS_DEVICE_CONFIGURATION_ERROR;
            break;
        }
    }

    if (status==STATUS_SUCCESS && !ElishValidateGmuBootIovas(addresses[hfi_slot],addresses[log_slot]))
        status=STATUS_DEVICE_CONFIGURATION_ERROR;
    if (NT_SUCCESS(status)) {
        /* Validate every view before zeroing even the first byte. */
        for (ULONG i = 0; i < RTL_NUMBER_OF(cpu); ++i)
            RtlZeroMemory(cpu[i], lengths[i]);
        KeMemoryBarrier();
        status = CompletedOperation(ops->sync(ops->context));
    }
    if (!NT_SUCCESS(status)) {
        const NTSTATUS cleanup = ElishReleaseGmuDomain(memory);
        return NT_SUCCESS(cleanup) ? status : cleanup;
    }

    const ElishA650GmuBootMemory boot = {{cpu[0],cpu[1],cpu[2]},cpu[hfi_slot],lengths[hfi_slot],
                                       addresses[hfi_slot],addresses[log_slot]};
    memory->boot = boot;
    return STATUS_SUCCESS;
}
