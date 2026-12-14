#ifndef ELISH_A650_WINDOWS_IO_H
#define ELISH_A650_WINDOWS_IO_H

#include <ntddk.h>
#include <dispmprt.h>
#include "a650_engine.h"
#include "a650_gmu_domain.h"
#include "elish_gmu_wdk_map.h"
#include "ddr_owner.h"

#define ELISH_RING_BYTES (A650_HW_RING_WORDS * sizeof(uint32_t))
#define ELISH_SQE_OFFSET (ELISH_RING_BYTES + PAGE_SIZE)
#define ELISH_BOOT_DMA_BYTES (ELISH_SQE_OFFSET + ELISH_SQE_DMA_BYTES)
#define ELISH_SQE_IMAGE_BYTES 31964u
#define ELISH_SQE_DMA_BYTES (8u * A650_PAGE_BYTES)

typedef struct ElishA650Resources {
    PHYSICAL_ADDRESS gpu_base;
    PHYSICAL_ADDRESS gmu_base;
    ULONG gpu_length;
    ULONG gmu_length;
    ULONG interrupt_count;
} ElishA650Resources;

typedef struct ElishA650CpInterrupt {
    ULONG descriptor_index;
    ULONG vector;
    ULONG level;
    KAFFINITY affinity;
    USHORT group;
} ElishA650CpInterrupt;

typedef NTSTATUS (*ElishQueryAssignedProperty)(PDEVICE_OBJECT, DEVICE_REGISTRY_PROPERTY,
                                                ULONG, PVOID, PULONG);
/* Diagnostic correlation only. The property is not guaranteed to be raw.
   Never connect an interrupt on the strength of this result. */
NTSTATUS ElishProbeAssignedGfx(const DXGK_DEVICE_INFO *info, ElishQueryAssignedProperty query,
                              ElishA650CpInterrupt *out);

typedef struct ElishA650RegisterMaps {
    PVOID gpu;
    PVOID gmu_parent;
} ElishA650RegisterMaps;

/* Serialized by the port. A provider must retain each request until a
   successful release. A failed acquire can still return a cleanup token.
   No asynchronous completion or references to stack outputs are allowed. */
typedef enum ElishPowerRequest {
    ElishCxF0, ElishMmu1Active, ElishGxReference, ElishPowerRequestCount
} ElishPowerRequest;
typedef enum ElishPowerSignal { ElishCxgd, ElishGahb } ElishPowerSignal;
typedef struct ElishPowerProvider {
    PVOID context;
    NTSTATUS (*acquire)(PVOID context, ElishPowerRequest request, PVOID *token);
    NTSTATUS (*release)(PVOID context, ElishPowerRequest request, PVOID token);
    /* Synchronous fresh read via the owning platform, under the current
       MMU1 lease. No direct access using addresses from an archived DSDT. */
    NTSTATUS (*sample)(PVOID context, PVOID mmu_token, ElishPowerSignal signal, ULONG *value);
} ElishPowerProvider;
static __inline BOOLEAN ElishSampleMmuBus(const ElishPowerProvider *p,PVOID mmu)
{
    if (!p || !p->sample) return FALSE;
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

/* One coherent GPU-domain mapping covering ring, fence page and SQE.
   The platform must reserve the complete range, readable by CP and
   inaccessible to user mappings. The SQE subrange is never a fence.
   Bind and unbind complete IOTLB synchronization before reporting success.
   Unbind must confirm removal or absence even for a failed bind with
   no token. Identify that attempt by the still-owned ADL and GPU VA.
   Failure retains the identity and any token for retry.
   The provider verifies domain ownership and reserves the GPU VA range. */
typedef struct ElishGpuBinding {
    HANDLE adapter;
    PVOID context;
    NTSTATUS (*bind)(PVOID context, const DXGK_ADL *adl, uint64_t va, SIZE_T bytes, PVOID *token);
    NTSTATUS (*unbind)(PVOID context, const DXGK_ADL *adl, uint64_t va, PVOID token);
    /* Borrow the sole platform owner's GPU client until successful stop.
       All updates serialized by that owner, including other clients. */
    ElishDdrOwner *ddr;
    uint64_t peak_bps;
} ElishGpuBinding;
typedef struct ElishGpuMemory ElishGpuMemory;
typedef struct ElishPoweredDomain {
    ElishA650GmuDomainMemory domain;
    ElishPowerProvider provider;
    PVOID tokens[ElishPowerRequestCount];
    ULONG held;
    BOOLEAN ready;
    ElishGpuMemory *gpu;
} ElishPoweredDomain;

/* Supplied by the runtime component registration owner, never inferred
   from the ACPI component number or the presence of callbacks alone. */
typedef struct ElishCxRegistration {
    HANDLE adapter;
    UINT component_count;
    UINT cx_index;
    BOOLEAN registered;
} ElishCxRegistration;

/* Zero-initialize and keep stable through the last release. The port
   serializes calls at PASSIVE_LEVEL without holding an F-state lock. */
typedef struct ElishCxBridge {
    HANDLE adapter;
    UINT index;
    DXGKCB_SETPOWERCOMPONENTACTIVE active;
    DXGKCB_SETPOWERCOMPONENTIDLE idle;
    ElishPowerProvider platform;
    BOOLEAN transitioning;
    BOOLEAN held;
    BOOLEAN retired;
} ElishCxBridge;

typedef struct ElishA650RegisterOps ElishA650RegisterOps;
struct ElishBoard;
struct ElishBoardConfig;
struct ElishA650RegisterOps {
    int (*board_start)(struct ElishBoard *, A650EngineStage, const struct ElishBoardConfig *,
                       const A650GmuFirmwarePlan *);
    int (*board_stop)(struct ElishBoard *, A650EngineStage);
    NTSTATUS (*retire_gmu)(ElishGmuWdkMap *);
    NTSTATUS (*bind_gmu)(ElishGmuWdkMap *, const DMA_IOMMU_INTERFACE_V2 *, PIOMMU_DMA_DOMAIN,
                         PVOID, BOOLEAN (*)(PVOID), ULONG, ULONG, ULONG, ULONG, ElishA650GmuDomainOps *);
    HANDLE adapter;
    DXGKCB_MAP_MEMORY map;
    DXGKCB_UNMAP_MEMORY unmap;
    ElishA650Resources resources;
    /* A failed open can retain a mapping if Dxgkrnl rejects cleanup. */
    NTSTATUS (*open)(const ElishA650RegisterOps *ops, ElishA650RegisterMaps *maps);
    NTSTATUS (*close)(const ElishA650RegisterOps *ops, ElishA650RegisterMaps *maps);
    uint32_t (*read_gmu)(const ElishA650RegisterOps *ops, const ElishA650RegisterMaps *maps,
                         A650GmuRegister reg);
    /* The caller holds CM3 in reset and supplies the CPU view of coherent GMU
       memory mapped at ICACHE IOVA 0x4000. */
    NTSTATUS (*upload_gmu)(const ElishA650RegisterOps *ops, const ElishA650RegisterMaps *maps,
                           PVOID icache, SIZE_T icache_bytes, const A650GmuFirmwarePlan *plan);
    /* The platform already owns CX/RPMh and the GMU kernel context bank.
       On failure, a nonempty domain must be retained and passed to stop_cm3. */
    NTSTATUS (*boot_cm3)(const ElishA650RegisterOps *ops, const ElishA650RegisterMaps *maps,
                         const ElishA650GmuDomainOps *domain_ops, ULONG hfi_iova, ULONG log_iova,
                         ElishPoweredDomain *state, const A650GmuFirmwarePlan *plan);
    NTSTATUS (*stop_cm3)(const ElishA650RegisterOps *ops, const ElishA650RegisterMaps *maps,
                         ElishA650GmuDomainMemory *domain);
    /* Engine-facing conversion preserves a failed mapping rollback. */
    int (*start_power)(ElishPoweredDomain *state, const ElishPowerProvider *provider);
    int (*stop_power)(ElishPoweredDomain *state);
    NTSTATUS (*bind_cx)(const ElishA650RegisterOps *ops, const DXGKRNL_INTERFACE *dxgk,
                        const ElishCxRegistration *registration, const ElishPowerProvider *platform,
                        ElishCxBridge *bridge, ElishPowerProvider *out);
    /* Retire before unregistering. Use fresh storage for a new registration.
       Drain all callers before freeing the retired object. */
    NTSTATUS (*retire_cx)(ElishCxBridge *bridge);
    int (*start_gmu_stage)(const ElishA650RegisterOps *ops, const ElishA650RegisterMaps *maps,
                           const ElishA650GmuDomainOps *domain_ops, ULONG hfi_iova, ULONG log_iova,
                           ElishPoweredDomain *state, const A650GmuFirmwarePlan *plan);
    NTSTATUS (*start_hfi)(const ElishA650RegisterMaps *maps);
    NTSTATUS (*send_hfi)(const ElishA650RegisterMaps *maps, PVOID hfi,
                         const ULONG *words, ULONG count);
    NTSTATUS (*receive_hfi)(PVOID hfi, ULONG *words, ULONG capacity, ULONG *count);
    /* Stage into a GPU-readable, CPU-coherent mapping while CP is halted.
       CP_ME_INIT and SQE enable are separate from base programming. */
    NTSTATUS (*stage_sqe)(const ElishA650RegisterOps *ops, const ElishA650RegisterMaps *maps,
                          PVOID cpu, SIZE_T cpu_bytes, uint64_t gpu_va, const uint8_t *image,
                          SIZE_T image_bytes);
};

typedef struct ElishBootDma {
    HANDLE physical_object;
    HANDLE adapter_object;
    void *mapped_base;
    SIZE_T mapped_size;
    DXGK_ADL *adl;
    uint32_t *ring_cpu;
    volatile uint32_t *fence_cpu;
    uint64_t ring_logical;
    uint64_t fence_logical;
} ElishBootDma;

typedef struct ElishA650DmaOps ElishA650DmaOps;
struct ElishA650DmaOps {
    HANDLE adapter;
    DXGKCB_CREATEPHYSICALMEMORYOBJECT create;
    DXGKCB_DESTROYPHYSICALMEMORYOBJECT destroy;
    DXGKCB_MAPPHYSICALMEMORY map;
    DXGKCB_UNMAPPHYSICALMEMORY unmap;
    DXGKCB_ALLOCATEADL allocate_adl;
    DXGKCB_FREEADL free_adl;
    NTSTATUS (*allocate_boot)(const ElishA650DmaOps *ops, ElishBootDma *dma);
    void (*release_boot)(const ElishA650DmaOps *ops, ElishBootDma *dma);
};

/* Zeroed, adapter-owned storage must survive failed stops. */
struct ElishGpuMemory {
    ElishA650DmaOps ops;
    ElishBootDma dma;
    ElishGpuBinding binding;
    uint64_t pending_vote;
    uint64_t boot_receipt; /* Original confirmed GPU vote across GMU setup. */
    uint64_t bound_va;
    PVOID token;
    BOOLEAN ready;
};
int ElishStartGpuMemory(ElishPoweredDomain *state, ElishGpuMemory *gpu,
                        const ElishA650DmaOps *ops, const ElishGpuBinding *binding,
                        uint64_t ring_va, uint64_t fence_va);
int ElishStopGpuMemory(ElishPoweredDomain *state);
/* Serialized boot only. May sample the power provider and take the DDR lock. */
BOOLEAN ElishGmuPowerReady(const ElishPoweredDomain *state);
BOOLEAN ElishMmuBusReady(const ElishPoweredDomain *state);
enum { ElishOobIdle, ElishOobRequested, ElishOobHeld, ElishOobReleased, ElishOobVerify };
int ElishGmuGpuRequest(const ElishA650RegisterOps *,const ElishA650RegisterMaps *,
                       volatile LONG *,void (*)(void *,uint32_t),void *);
int ElishGmuGpuRelease(const ElishA650RegisterOps *,const ElishA650RegisterMaps *,volatile LONG *);
int ElishGmuGpuDrain(const ElishA650RegisterOps *,const ElishA650RegisterMaps *,volatile LONG *);
NTSTATUS ElishFindA650Resources(const CM_RESOURCE_LIST *translated, ElishA650Resources *out);
/* SSD3 profile candidate index only. Raw/translated pairing and IRQ ownership need separate evidence. */
NTSTATUS ElishFindA650GfxInterruptCandidate(const CM_RESOURCE_LIST *translated, ULONG *descriptor_index);
NTSTATUS ElishA650GmuOffset(const ElishA650Resources *resources, A650GmuRegister reg, ULONG *offset);
/* Pair only the raw and translated lists from the same assigned PnP resources. */
NTSTATUS ElishGpu0MatchResources(const CM_RESOURCE_LIST *raw, const CM_RESOURCE_LIST *translated,
                                  ElishA650CpInterrupt *out);
NTSTATUS ElishFindA650CpInterrupt(const CM_RESOURCE_LIST *raw, const CM_RESOURCE_LIST *translated,
                                ElishA650CpInterrupt *out);
NTSTATUS ElishGetA650RegisterOps(const DXGKRNL_INTERFACE *dxgk, const CM_RESOURCE_LIST *translated,
                                ElishA650RegisterOps *out);
NTSTATUS ElishGetA650DmaOps(const DXGKRNL_INTERFACE *dxgk, ElishA650DmaOps *out);
/* A short-lived identity probe. It grants no SMMU domain or power reference. */
NTSTATUS ElishProbeGpuSmmuInterface(PDEVICE_OBJECT expected_pdo);
NTSTATUS ElishProbeMmu1V1(PDEVICE_OBJECT expected_pdo);
NTSTATUS ElishValidateSqeFirmware(const uint8_t *image, SIZE_T image_bytes);

#endif
