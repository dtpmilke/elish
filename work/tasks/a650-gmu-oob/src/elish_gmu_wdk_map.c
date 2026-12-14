#include "elish_gmu_wdk_map.h"
#include "a650_hfi.h"

static int SlotIndex(const ElishGmuWdkMap *m, ULONG iova, SIZE_T n)
{
    for (ULONG i=0; i<ELISH_GMU_CACHE_SPANS; ++i)
        if (iova==ElishGmuCache[i].va && n==ElishGmuCache[i].bytes) return (int)i;
    if (iova==ELISH_GMU_DUMMY_IOVA && n==ELISH_GMU_PAGE_BYTES) return 3;
    if (iova && iova==m->hfi_iova && n==ELISH_HFI_BYTES) return 4;
    if (iova && iova==m->log_iova && n==ELISH_GMU_LOG_BYTES) return 5;
    return -1;
}
static void DropPages(ElishGmuMapSlot *s)
{
    if (s->cpu) MmUnmapLockedPages(s->cpu,s->mdl);
    if (s->mdl) {
        MmFreePagesFromMdl(s->mdl);
        ExFreePool(s->mdl);
    }
    RtlZeroMemory(s,sizeof(*s));
}
static BOOLEAN ResetHeld(ElishGmuWdkMap *m)
{
    return m && m->domain && m->reset_held && KeGetCurrentIrql()==PASSIVE_LEVEL &&
           m->reset_held(m->owner);
}
static NTSTATUS MapSlot(PVOID context,ULONG iova,SIZE_T length,PVOID *cpu,PVOID *owner,
                        ElishGmuBuffer kind,ULONGLONG *assigned)
{
    ElishGmuWdkMap *m=context;
    if (!cpu || !owner) return STATUS_INVALID_PARAMETER;
    *cpu=NULL;
    *owner=NULL;
    if (!ResetHeld(m)) return STATUS_INVALID_DEVICE_STATE;
    int idx;
    if (assigned) {
        *assigned=0;
        if (m->hfi_iova || m->log_iova) return STATUS_INVALID_PARAMETER;
        if (kind==ElishGmuLog && length==ELISH_GMU_LOG_BYTES) idx=5;
        else if (kind==ElishGmuHfi && length==ELISH_HFI_BYTES) idx=4;
        else return STATUS_INVALID_PARAMETER;
    } else idx=SlotIndex(m,iova,length);
    if (idx<0) return STATUS_INVALID_PARAMETER;
    ElishGmuMapSlot *s=&m->slots[idx];
    if (s->mdl) return STATUS_RESOURCE_IN_USE;
    PHYSICAL_ADDRESS low={0}, high={0}, skip={0};
    high.QuadPart=MAXLONGLONG;
    s->mdl=MmAllocatePagesForMdlEx(low,high,skip,length,MmCached,MM_ALLOCATE_FULLY_REQUIRED);
    if (!s->mdl) return STATUS_INSUFFICIENT_RESOURCES;
    if (MmGetMdlByteCount(s->mdl)!=length || MmGetMdlByteOffset(s->mdl)!=0) {
        DropPages(s);
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    }
    s->cpu=MmMapLockedPagesSpecifyCache(s->mdl,KernelMode,MmCached,NULL,FALSE,
                                       NormalPagePriority | MdlMappingNoExecute);
    if (!s->cpu) {
        DropPages(s);
        return STATUS_INSUFFICIENT_RESOURCES;
    }
    s->bytes=length;
    IOMMU_MAP_PHYSICAL_ADDRESS phys={0};
    phys.MapType=MapPhysicalAddressTypeMdl;
    phys.Mdl.Mdl=s->mdl;
    IOMMU_DMA_LOGICAL_ADDRESS logical=iova, actual=((IOMMU_DMA_LOGICAL_ADDRESS)-1);
    /* KGSL gmu_memory_init uses RW for ICACHE and dummy as well.
       Only a dedicated privileged GMU stream may use this domain. */
    ULONG perms=IOMMU_ACCESS_READ | IOMMU_ACCESS_WRITE;
    IOMMU_DMA_LOGICAL_ADDRESS first=ELISH_GMU_UNCACHED_START, last=ELISH_GMU_UNCACHED_END-1u;
    NTSTATUS st=m->api.MapLogicalRangeEx(m->domain,perms,&phys,assigned ? NULL : &logical,
                                         assigned ? &first : NULL,assigned ? &last : NULL,&actual);
    if (st!=STATUS_SUCCESS) {
        if ((st==STATUS_INVALID_PARAMETER_1 || st==STATUS_INVALID_PARAMETER_3 || st==STATUS_INVALID_PARAMETER_4 || st==STATUS_INVALID_PARAMETER_MIX || st==STATUS_NOT_SUPPORTED) && actual==((IOMMU_DMA_LOGICAL_ADDRESS)-1)) {
            DropPages(s); /* API did not publish a mapped address. */
            return st;
        }
        s->uncertain=TRUE;
        *owner=s;
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    }
    s->address=actual;
    s->mapped=TRUE;
    *owner=s;
    if (assigned) {
        /* Never unmap an ambiguous address that could belong to another MDL. */
        const ElishGmuMapSlot *other=&m->slots[idx==4 ? 5 : 4];
        if (actual<ELISH_GMU_UNCACHED_START || actual>ELISH_GMU_UNCACHED_END-length ||
            actual%ELISH_GMU_PAGE_BYTES || (other->mapped && (other->uncertain ||
            (actual<other->address+other->bytes && other->address<actual+length)))) {
            s->uncertain=TRUE;
            return STATUS_DEVICE_CONFIGURATION_ERROR;
        }
        *assigned=actual;
    } else if (actual!=iova) {
        /* A mismatched explicit address could alias another live slot. */
        s->uncertain=TRUE;
        return STATUS_DEVICE_CONFIGURATION_ERROR; /* never expose a wrong IOVA */
    }
    *cpu=s->cpu;
    return STATUS_SUCCESS;
}
static NTSTATUS MapFixed(PVOID ctx,ULONG iova,SIZE_T length,PVOID *cpu,PVOID *owner)
{
    return MapSlot(ctx,iova,length,cpu,owner,ElishGmuLog,NULL);
}
static NTSTATUS MapInternal(PVOID ctx,ElishGmuBuffer kind,SIZE_T length,ULONGLONG *actual,
                            PVOID *cpu,PVOID *owner)
{
    if (!actual) return STATUS_INVALID_PARAMETER;
    return MapSlot(ctx,0,length,cpu,owner,kind,actual);
}
static NTSTATUS Sync(PVOID context)
{
    ElishGmuWdkMap *m=context;
    if (!ResetHeld(m)) return STATUS_INVALID_DEVICE_STATE;
    KeMemoryBarrier();
    return m->api.FlushDomain(m->domain);
}
static NTSTATUS Release(PVOID context,PVOID ptr)
{
    ElishGmuWdkMap *m=context;
    ElishGmuMapSlot *s=NULL;
    if (!ResetHeld(m)) return STATUS_INVALID_DEVICE_STATE;
    for (ULONG i=0;i<RTL_NUMBER_OF(m->slots);++i)
        if (ptr==&m->slots[i]) s=&m->slots[i];
    if (!s || !s->mdl || s->uncertain) return STATUS_INVALID_DEVICE_STATE;
    if (s->mapped) {
        NTSTATUS st=m->api.UnmapLogicalRange(m->domain,s->address,
                                              s->bytes/ELISH_GMU_PAGE_BYTES);
        if (st!=STATUS_SUCCESS) return st;
        s->mapped=FALSE; /* a failed flush retries flush, not unmap */
    }
    const NTSTATUS st=Sync(m);
    if (st!=STATUS_SUCCESS) return st;
    DropPages(s);
    return STATUS_SUCCESS;
}
NTSTATUS ElishBindGmuWdkMap(ElishGmuWdkMap *m, const DMA_IOMMU_INTERFACE_V2 *api,
    PIOMMU_DMA_DOMAIN domain, PVOID owner, BOOLEAN (*reset_held)(PVOID),
    ULONG sid, ULONG bank, ULONG hfi, ULONG log, ElishA650GmuDomainOps *ops)
{
    if (!m || !api || !domain || !owner || !reset_held || !ops ||
        !api->MapLogicalRangeEx || !api->UnmapLogicalRange || !api->FlushDomain ||
        sid!=ELISH_GMU_KERNEL_SID || bank!=ELISH_GMU_KERNEL_CB ||
        ((hfi || log) && !ElishValidateGmuBootIovas(hfi,log))) return STATUS_INVALID_PARAMETER;
    /* No MMIO here. HoldCm3 runs after clocks and register mapping. */
    if (KeGetCurrentIrql()!=PASSIVE_LEVEL || m->domain || m->retired)
        return STATUS_INVALID_DEVICE_STATE;
    m->domain=domain;
    m->api=*api;
    m->owner=owner;
    m->reset_held=reset_held;
    m->hfi_iova=hfi;
    m->log_iova=log;
    ElishA650GmuDomainOps prepared={m,sid,bank,MapFixed,Sync,Release,hfi ? NULL : MapInternal};
    *ops=prepared;
    return STATUS_SUCCESS;
}

NTSTATUS ElishRetireGmuWdkMap(ElishGmuWdkMap *m)
{
    if (!m || KeGetCurrentIrql()!=PASSIVE_LEVEL || !m->domain)
        return STATUS_INVALID_DEVICE_STATE;
    for (ULONG i=0; i<RTL_NUMBER_OF(m->slots); ++i) {
        const ElishGmuMapSlot *s=&m->slots[i];
        if (s->mdl || s->cpu || s->mapped || s->uncertain)
            return STATUS_DEVICE_BUSY;
    }
    RtlZeroMemory(m,sizeof(*m));
    m->retired=TRUE;
    return STATUS_SUCCESS;
}


