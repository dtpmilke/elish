#ifndef ELISH_PLATFORM_OWNER_H
#define ELISH_PLATFORM_OWNER_H
#include "a650_board.h"
#include "a650_runtime_publisher.h"
#include "elish_apss_wdk.h"

/* The platform pins both PDOs, the dedicated HAL GMU domain, GPU mapping
   context, IRQ and all callbacks until ElishDrainPlatform succeeds.
   Neither a qcsmmu object nor an ACPI SID declaration is a HAL domain.
   The caller serializes PnP dispatch, init and drain at PASSIVE_LEVEL. */
typedef struct ElishPlatformGrant {
    const ElishRuntimeProfile *profile;
    ElishApssReservation apss;
    ElishDdrLock lock;
    const ElishDdrClient *clients;
    size_t count;
    const uint32_t *applied;
    const DMA_IOMMU_INTERFACE_V2 *api;
    PIOMMU_DMA_DOMAIN domain;
    PVOID reset_owner;
    BOOLEAN (*reset_held)(PVOID);
    ULONG sid, bank;
    ElishPowerProvider power;
    ElishGpuBinding gpu;
    A650HardwarePort late;
    ULONG hfi, log;
    uint64_t ring_va, fence_va;
    /* Only for a confirmed non-legacy GMU and exclusive GPU_SET + ACK
       ownership. The platform retains a GX domain reference for recovery
       but must not issue GPU_SET, consume its ACK or force the rail. */
    BOOLEAN gx_oob;
    const ElishGmuAcpiStream *stream;
} ElishPlatformGrant;

static __inline BOOLEAN ElishHalGrantValid(const ElishPlatformGrant *g)
{
    if (!g->stream) return g->api && g->domain;
    return !g->api && !g->domain && g->profile && g->stream->gpu==g->profile->pdo &&
        g->stream->mmu1==g->profile->mmu1_pdo && g->stream->authorize &&
        g->sid==ELISH_GMU_KERNEL_SID && g->bank==ELISH_GMU_KERNEL_CB &&
        ElishValidateGmuBootIovas(g->hfi,g->log);
}

/* Alternative to a HAL domain. The lower driver supplies an already bound
   GraphicsGmuPT context for this MMU1 PDO, stable until platform drain.
   pin reserves exclusive use without touching unpowered hardware. Failure
   leaves no lease. unpin must retain it on failure for StopDevice retry.
   All calls synchronous, serialized, at PASSIVE_LEVEL. */
typedef struct ElishGmuProvider {
    PDEVICE_OBJECT mmu1;
    ElishA650GmuDomainOps ops;
    NTSTATUS (*pin)(PVOID, PDEVICE_OBJECT, ULONG, ULONG);
    NTSTATUS (*unpin)(PVOID);
    /* Complete the current six mappings under the supplied MMU1 vote.
       The provider must observe completion on this pinned GMU context
       during this call. A successful no-op must leave completed FALSE.
       Own the full sync operation here, including any CPU cache work. */
    NTSTATUS (*sync_active)(PVOID context, PVOID vote, BOOLEAN *completed);
    /* Retain pages and token on any incomplete invalidation. Retrying
       must finish outstanding work without removing the mapping twice. */
    NTSTATUS (*unmap_active)(PVOID context, PVOID vote, PVOID token, BOOLEAN *completed);
} ElishGmuProvider;

typedef struct ElishPlatformOwner {
    ElishBoardPort port; /* first, native callbacks receive &port */
    ElishRuntimePublisher publisher;
    ElishRuntimeProfile profile;
    ElishGmuWdkMap gmu;
    ElishDdrOwner ddr;
    ElishApssWdk apss;
    BOOLEAN claimed, ready, consumed;
    ElishGmuProvider provider;
    PVOID mappings[ELISH_GMU_MAP_COUNT];
    ULONG mapped;
    ElishDdrBridge shared_gpu;
    PEX_RUNDOWN_REF admission;
    ElishA650CpInterrupt assigned_irq;
} ElishPlatformOwner;

/* Fresh zeroed nonpaged owner. Init and drain are called under the same
   shared ledger lock as all peer updates. Callers must stop redirecting
   peer updates here before drain, preserving their last ACKed values. */
NTSTATUS ElishInitPlatform(ElishPlatformOwner *, const ElishPlatformGrant *);
NTSTATUS ElishInitMappedPlatform(ElishPlatformOwner *, const ElishPlatformGrant *, const ElishGmuProvider *);
/* A dedicated DDR client, no APSS register grant or peer snapshot. */
NTSTATUS ElishInitServicePlatform(ElishPlatformOwner *, const ElishPlatformGrant *,
                                  const ElishGmuProvider *, const ElishDdrService *);
/* Dedicated HAL GMU domain and a DDR client owned by the shared service.
   The lower driver retains the domain until drain. No direct APSS grant. */
NTSTATUS ElishInitHalServicePlatform(ElishPlatformOwner *, const ElishPlatformGrant *,
                                     const ElishDdrService *);
/* Hold the external ledger lock across connect and drain. Provide either
   mapped MMU1 operations or a dedicated HAL domain (provider == NULL).
   The ledger and all grant resources remain live through successful drain.
   Answer GPU0 queries with ElishAnswerRuntime(&owner->publisher,...). */
NTSTATUS ElishConnectPlatformLocked(ElishPlatformOwner *, const ElishPlatformGrant *,
                                    const ElishGmuProvider *, ElishDdrOwner *);
NTSTATUS ElishDrainPlatform(ElishPlatformOwner *);
#endif
