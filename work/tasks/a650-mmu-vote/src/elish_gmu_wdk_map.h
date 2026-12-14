#ifndef ELISH_GMU_WDK_MAP_H
#define ELISH_GMU_WDK_MAP_H
#include "a650_gmu_domain.h"

/* The board pins the two PDOs and the exclusive coherent GMU stream
   through drain. The input ID comes from the Windows ACPI mapping,
   never from the SMMU stream ID, bank or ordinal in the query result.
   authorize must confirm that this exact mapping is dedicated to GMU,
   quiesced, unattached and held for this lease through detach. */
typedef struct ElishGmuAcpiStream {
    PDEVICE_OBJECT gpu,mmu1;
    ULONG input;
    IOMMU_DMA_DOMAIN_TYPE type;
    BOOLEAN (*authorize)(PVOID,PDEVICE_OBJECT,PDEVICE_OBJECT,ULONG,IOMMU_DMA_DOMAIN_TYPE);
} ElishGmuAcpiStream;

typedef struct ElishGmuMapSlot {
    PMDL mdl;
    PVOID cpu;
    SIZE_T bytes;
    IOMMU_DMA_LOGICAL_ADDRESS address;
    BOOLEAN mapped, uncertain;
} ElishGmuMapSlot;
typedef struct ElishGmuWdkMap {
    PIOMMU_DMA_DOMAIN domain;
    DMA_IOMMU_INTERFACE_V2 api;
    PVOID owner;
    /* Must verify the same held-reset/secure ownership lease; no wait or
       re-entrant call into this module. */
    BOOLEAN (*reset_held)(PVOID owner);
    ULONG hfi_iova, log_iova;
    ElishGmuMapSlot slots[ELISH_GMU_MAP_COUNT];
    BOOLEAN retired;
    ElishGmuAcpiStream stream;
    PIOMMU_DMA_DEVICE device;
    BOOLEAN attached,closing;
} ElishGmuWdkMap;

NTSTATUS ElishBindGmuAcpi(ElishGmuWdkMap *,const ElishGmuAcpiStream *,
    PVOID,BOOLEAN (*)(PVOID),ULONG,ULONG,ElishA650GmuDomainOps *);

/* Passive, serialized. The caller must already own an exclusive OS-managed,
   coherent translation domain bound only to the privileged GMU stream. Do not
   pass an unverified private Qualcomm domain or detach while slots remain.
   Zero for BOTH addresses opts into a registered logical allocator supporting
   bounded allocations as well as explicit mappings for cache and dummy. */
NTSTATUS ElishBindGmuWdkMap(ElishGmuWdkMap *map, const DMA_IOMMU_INTERFACE_V2 *api,
    PIOMMU_DMA_DOMAIN domain, PVOID lease_owner, BOOLEAN (*reset_held)(PVOID),
    ULONG sid, ULONG bank, ULONG hfi, ULONG log, ElishA650GmuDomainOps *ops);
/* Drain callers before retirement. Each grant needs fresh storage. */
NTSTATUS ElishRetireGmuWdkMap(ElishGmuWdkMap *map);
#endif
