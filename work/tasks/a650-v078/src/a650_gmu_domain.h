#ifndef ELISH_A650_GMU_DOMAIN_H
#define ELISH_A650_GMU_DOMAIN_H

#include <ntddk.h>

#define ELISH_GMU_PAGE_BYTES 0x1000u
#define ELISH_GMU_ICACHE_IOVA 0x4000u
#define ELISH_GMU_ICACHE_BYTES 0xffc000u
#define ELISH_GMU_DUMMY_IOVA 0x60000000u
#define ELISH_GMU_UNCACHED_START 0x60001000u
#define ELISH_GMU_UNCACHED_END 0x80000000u
#define ELISH_GMU_KERNEL_SID 5u
#define ELISH_GMU_KERNEL_CB 3u

typedef struct ElishA650GmuBootMemory {
    PVOID icache;
    SIZE_T icache_bytes;
    PVOID hfi;
    SIZE_T hfi_bytes;
    ULONG hfi_iova;
    ULONG log_iova;
} ElishA650GmuBootMemory;

typedef struct ElishA650GmuDomainOps {
    PVOID context;
    /* The transport must report the binding granted by the SMMU owner. */
    ULONG stream_id;
    ULONG context_bank;
    /* A returned owner must be releasable even if setup returns an error.
       On success the CPU alias is usable and coherent for the requested range. */
    NTSTATUS (*map_fixed)(PVOID context, ULONG iova, SIZE_T length, PVOID *cpu, PVOID *owner);
    NTSTATUS (*sync)(PVOID context);
    /* Unmap and synchronize before releasing the mapping's backing pages.
       A failure retains the owner for retry. */
    NTSTATUS (*unmap_sync)(PVOID context, PVOID owner);
} ElishA650GmuDomainOps;

typedef struct ElishA650GmuDomainMemory {
    ElishA650GmuDomainOps ops;
    PVOID owner[4];
    ULONG count;
    ElishA650GmuBootMemory boot;
} ElishA650GmuDomainMemory;

BOOLEAN ElishValidateGmuBootIovas(ULONG hfi_iova, ULONG log_iova);
BOOLEAN ElishValidateGmuDomainOps(const ElishA650GmuDomainOps *ops);
/* The provider already owns the powered GMU domain. Reset must be held
   during initial mapping and before release. */
NTSTATUS ElishPrepareGmuDomain(const ElishA650GmuDomainOps *ops, ULONG hfi_iova, ULONG log_iova,
                              ElishA650GmuDomainMemory *memory);
NTSTATUS ElishReleaseGmuDomain(ElishA650GmuDomainMemory *memory);

#endif
