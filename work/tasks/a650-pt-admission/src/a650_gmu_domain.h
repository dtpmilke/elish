#ifndef ELISH_A650_GMU_DOMAIN_H
#define ELISH_A650_GMU_DOMAIN_H

#include <ntddk.h>

#define ELISH_GMU_PAGE_BYTES 0x1000u
#define ELISH_GMU_LOG_PAGES 4u
#define ELISH_GMU_LOG_BYTES (ELISH_GMU_LOG_PAGES * ELISH_GMU_PAGE_BYTES)
C_ASSERT(ELISH_GMU_LOG_PAGES >= 1 && ELISH_GMU_LOG_PAGES <= 256);
#define ELISH_GMU_ICACHE_IOVA 0x4000u
#define ELISH_GMU_ICACHE_BYTES 0xffc000u
/* The aperture is larger than the firmware's actual reservations. */
#define ELISH_GMU_CACHE_SPANS 3u
#define ELISH_GMU_MAP_COUNT (ELISH_GMU_CACHE_SPANS + 3u)
typedef struct ElishGmuSpan { ULONG va, bytes; } ElishGmuSpan;
extern const ElishGmuSpan ElishGmuCache[ELISH_GMU_CACHE_SPANS];
#define ELISH_GMU_DUMMY_IOVA 0x60000000u
#define ELISH_GMU_UNCACHED_START 0x60001000u
#define ELISH_GMU_UNCACHED_END 0x80000000u
#define ELISH_GMU_KERNEL_SID 5u
#define ELISH_GMU_KERNEL_CB 3u

typedef struct ElishA650GmuBootMemory {
    PVOID icache[ELISH_GMU_CACHE_SPANS];
    PVOID hfi;
    SIZE_T hfi_bytes;
    ULONG hfi_iova;
    ULONG log_iova;
} ElishA650GmuBootMemory;

typedef enum ElishGmuBuffer { ElishGmuLog, ElishGmuHfi } ElishGmuBuffer;
typedef struct ElishA650GmuDomainOps {
    PVOID context;
    /* The transport must report the binding granted by the SMMU owner. */
    ULONG stream_id;
    ULONG context_bank;
    /* Synchronous contract: STATUS_SUCCESS alone confirms completion.
       No callback may retain stack outputs. Any partial work must have a
       releasable owner, even on failure. Each mapping has a distinct,
       coherent, DWORD-aligned CPU range and independent backing pages. */
    NTSTATUS (*map_fixed)(PVOID context, ULONG iova, SIZE_T length, PVOID *cpu, PVOID *owner);
    NTSTATUS (*sync)(PVOID context);
    /* Drain partial work, unmap and synchronize before freeing pages.
       Any nonzero result retains the owner and permits a synchronous retry. */
    NTSTATUS (*unmap_sync)(PVOID context, PVOID owner);
    /* Optional GmuInternal allocator. With this callback both configured VAs
       must be zero. Return the full provider address before narrowing to 32 bits.
       The same owner/retry rules as map_fixed apply to partial reservations. */
    NTSTATUS (*map_internal)(PVOID context, ElishGmuBuffer kind, SIZE_T bytes,
                             ULONGLONG *actual, PVOID *cpu, PVOID *owner);
} ElishA650GmuDomainOps;

typedef struct ElishA650GmuDomainMemory {
    ElishA650GmuDomainOps ops;
    PVOID owner[ELISH_GMU_MAP_COUNT];
    ULONG count;
    ElishA650GmuBootMemory boot;
} ElishA650GmuDomainMemory;

BOOLEAN ElishValidateGmuBootIovas(ULONG hfi_iova, ULONG log_iova);
BOOLEAN ElishValidateGmuRequest(const ElishA650GmuDomainOps *ops, ULONG hfi, ULONG log);
BOOLEAN ElishValidateGmuDomainOps(const ElishA650GmuDomainOps *ops);
/* The provider already owns the powered GMU domain. Reset must be held
   during initial mapping and before release. */
NTSTATUS ElishPrepareGmuDomain(const ElishA650GmuDomainOps *ops, ULONG hfi_iova, ULONG log_iova,
                              ElishA650GmuDomainMemory *memory);
NTSTATUS ElishReleaseGmuDomain(ElishA650GmuDomainMemory *memory);

#endif
