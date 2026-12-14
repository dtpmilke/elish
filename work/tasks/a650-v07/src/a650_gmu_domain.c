#include "a650_gmu_domain.h"
#include "a650_hfi.h"

static BOOLEAN UncachedRange(ULONG iova, ULONG bytes)
{
    return iova >= ELISH_GMU_UNCACHED_START && iova <= ELISH_GMU_UNCACHED_END - bytes &&
           !(iova & (ELISH_GMU_PAGE_BYTES - 1));
}

BOOLEAN ElishValidateGmuBootIovas(ULONG hfi_iova, ULONG log_iova)
{
    return UncachedRange(hfi_iova, ELISH_HFI_BYTES) && UncachedRange(log_iova, ELISH_GMU_PAGE_BYTES) &&
           (hfi_iova >= log_iova + ELISH_GMU_PAGE_BYTES || log_iova >= hfi_iova + ELISH_HFI_BYTES);
}

BOOLEAN ElishValidateGmuDomainOps(const ElishA650GmuDomainOps *ops)
{
    return ops && ops->stream_id == ELISH_GMU_KERNEL_SID && ops->context_bank == ELISH_GMU_KERNEL_CB &&
           ops->map_fixed && ops->unmap_sync && ops->sync;
}

NTSTATUS ElishReleaseGmuDomain(ElishA650GmuDomainMemory *memory)
{
    RtlZeroMemory(&memory->boot, sizeof(memory->boot));
    while (memory->count) {
        const ULONG last = memory->count - 1;
        const NTSTATUS status = memory->ops.unmap_sync(memory->ops.context, memory->owner[last]);
        if (!NT_SUCCESS(status))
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
    if (memory->count)
        return STATUS_INVALID_DEVICE_STATE;
    if (!ElishValidateGmuDomainOps(ops) ||
        !ElishValidateGmuBootIovas(hfi_iova, log_iova))
        return STATUS_INVALID_PARAMETER;

    const ULONG addresses[] = {ELISH_GMU_ICACHE_IOVA, ELISH_GMU_DUMMY_IOVA, hfi_iova, log_iova};
    const SIZE_T lengths[] = {ELISH_GMU_ICACHE_BYTES, ELISH_GMU_PAGE_BYTES,
                              ELISH_HFI_BYTES, ELISH_GMU_PAGE_BYTES};
    PVOID cpu[RTL_NUMBER_OF(addresses)] = {0};
    memory->ops = *ops;
    NTSTATUS status = STATUS_SUCCESS;
    for (ULONG i = 0; i < RTL_NUMBER_OF(addresses); ++i) {
        PVOID owner = NULL;
        status = ops->map_fixed(ops->context, addresses[i], lengths[i], &cpu[i], &owner);
        if (owner)
            memory->owner[memory->count++] = owner;
        if (!NT_SUCCESS(status))
            break;
        if (!owner || !cpu[i]) {
            status = STATUS_DEVICE_CONFIGURATION_ERROR;
            break;
        }
        RtlZeroMemory(cpu[i], lengths[i]);
    }

    if (NT_SUCCESS(status)) {
        KeMemoryBarrier();
        status = ops->sync(ops->context);
    }
    if (!NT_SUCCESS(status)) {
        const NTSTATUS cleanup = ElishReleaseGmuDomain(memory);
        return NT_SUCCESS(cleanup) ? status : cleanup;
    }

    const ElishA650GmuBootMemory boot = {cpu[0], lengths[0], cpu[2], lengths[2], hfi_iova, log_iova};
    memory->boot = boot;
    return STATUS_SUCCESS;
}
