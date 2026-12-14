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
    if (KeGetCurrentIrql()!=PASSIVE_LEVEL || m->domain || m->retired || m->stream.authorize)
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

static NTSTATUS MatchInput(const INPUT_MAPPING_ELEMENT *entries,ULONG capacity,ULONG bytes,ULONG input)
{
    if (!bytes || bytes>capacity || bytes%sizeof(*entries))
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    ULONG matches=0;
    for (ULONG i=0;i<bytes/sizeof(*entries);++i)
        if (entries[i].InputMappingId==input) ++matches;
    return matches==1 ? STATUS_SUCCESS : STATUS_DEVICE_CONFIGURATION_ERROR;
}
static NTSTATUS ValidateInput(const ElishGmuAcpiStream *s,const DMA_IOMMU_INTERFACE_V2 *api)
{
    INPUT_MAPPING_ELEMENT local[32]={0};
    ULONG bytes=0;
    NTSTATUS st=api->QueryInputMappings(s->gpu,local,sizeof(local),&bytes);
    if (st==STATUS_SUCCESS) return MatchInput(local,sizeof(local),bytes,s->input);
    if (st!=STATUS_BUFFER_TOO_SMALL) return st;
    /* One size retry, bounded even if the platform changes its table. */
    if (bytes<=sizeof(local) || bytes>65536u || bytes%sizeof(local[0]))
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    const ULONG capacity=bytes;
    PINPUT_MAPPING_ELEMENT entries=ExAllocatePool2(POOL_FLAG_NON_PAGED,capacity,'Im6E');
    if (!entries) return STATUS_INSUFFICIENT_RESOURCES;
    bytes=0;
    st=api->QueryInputMappings(s->gpu,entries,capacity,&bytes);
    if (st==STATUS_SUCCESS) st=MatchInput(entries,capacity,bytes,s->input);
    ExFreePoolWithTag(entries,'Im6E');
    return st;
}

/* Called only after HoldCm3. Require the board-selected mapping to be
   present exactly once on GPU0. MMU1 is the controller, not the requester. */
static NTSTATUS OpenStream(ElishGmuWdkMap *m)
{
    const ElishGmuAcpiStream *s=&m->stream;
    DMA_IOMMU_INTERFACE_EX iface={0};
    NTSTATUS st=IoGetIommuInterfaceEx(DMA_IOMMU_INTERFACE_EX_VERSION_2,0,&iface);
    if (st!=STATUS_SUCCESS) return st;
    if (iface.Version!=DMA_IOMMU_INTERFACE_EX_VERSION_2 ||
        iface.Size<DMA_IOMMU_INTERFACE_EX_V2_SIZE) return STATUS_NOT_SUPPORTED;
    const DMA_IOMMU_INTERFACE_V2 *api=&iface.V2;
    if (!api->QueryInputMappings || !api->CreateDevice || !api->DeleteDevice ||
        !api->QueryAvailableDomainTypes || !api->CreateDomainEx || !api->DeleteDomain ||
        !api->AttachDeviceEx || !api->DetachDeviceEx || !api->MapLogicalRangeEx ||
        !api->UnmapLogicalRange || !api->FlushDomain) return STATUS_NOT_SUPPORTED;
    st=ValidateInput(s,api);
    if (st!=STATUS_SUCCESS) return st;
    if (!m->reset_held(m->owner) ||
        !s->authorize(m->owner,s->gpu,s->mmu1,s->input,s->type))
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    m->api=*api;
    IOMMU_DEVICE_CREATION_CONFIGURATION cfg={0};
    InitializeListHead(&cfg.NextConfiguration);
    cfg.ConfigType=IommuDeviceCreationConfigTypeAcpi;
    cfg.Acpi.InputMappingBase=s->input;
    cfg.Acpi.MappingsCount=1;
    PIOMMU_DMA_DEVICE device=NULL;
    st=api->CreateDevice(s->gpu,&cfg,&device);
    if (st!=STATUS_SUCCESS) return st;
    if (!device) return STATUS_DEVICE_CONFIGURATION_ERROR;
    m->device=device;
    ULONG types=0;
    api->QueryAvailableDomainTypes(device,&types);
    if (!(types & (1u << (unsigned)s->type))) return STATUS_NOT_SUPPORTED;
    /* The GMU firmware has fixed IOVAs. Use explicit addresses for all
       six views in this private domain without a buddy allocator. */
    IOMMU_DMA_DOMAIN_CREATION_FLAGS flags={0};
    PIOMMU_DMA_DOMAIN domain=NULL;
    st=api->CreateDomainEx(s->type,flags,NULL,NULL,&domain);
    if (st!=STATUS_SUCCESS) return st;
    if (!domain) return STATUS_DEVICE_CONFIGURATION_ERROR;
    m->domain=domain;
    if (!m->reset_held(m->owner)) return STATUS_INVALID_DEVICE_STATE;
    st=api->AttachDeviceEx(domain,device);
    if (st==STATUS_SUCCESS) m->attached=TRUE;
    return st;
}

/* The first mapping owns the domain lifetime. Its token survives a
   partial open and each failed cleanup operation until a retry succeeds. */
static NTSTATUS StreamMap(PVOID ctx,ULONG va,SIZE_T bytes,PVOID *cpu,PVOID *token)
{
    ElishGmuWdkMap *m=ctx;
    if (!m || !cpu || !token) return STATUS_INVALID_PARAMETER;
    *cpu=*token=NULL;
    if (KeGetCurrentIrql()!=PASSIVE_LEVEL || m->retired || m->closing ||
        !m->stream.authorize || !m->reset_held(m->owner)) return STATUS_INVALID_DEVICE_STATE;
    if (m->attached) {
        if (!m->slots[0].mapped || va==ElishGmuCache[0].va) return STATUS_INVALID_DEVICE_STATE;
        return MapFixed(m,va,bytes,cpu,token);
    }
    if (m->domain || m->device || va!=ElishGmuCache[0].va || bytes!=ElishGmuCache[0].bytes)
        return STATUS_INVALID_DEVICE_STATE;
    NTSTATUS st=OpenStream(m);
    if (m->device) *token=&m->stream;
    if (st!=STATUS_SUCCESS) return st;
    PVOID first=NULL;
    return MapFixed(m,va,bytes,cpu,&first);
}

static NTSTATUS StreamRelease(PVOID ctx,PVOID token)
{
    ElishGmuWdkMap *m=ctx;
    if (!m || !token || KeGetCurrentIrql()!=PASSIVE_LEVEL || m->retired ||
        !m->device || !m->reset_held(m->owner)) return STATUS_INVALID_DEVICE_STATE;
    if (token!=&m->stream) {
        if (token==&m->slots[0] || m->closing) return STATUS_INVALID_PARAMETER;
        return Release(m,token);
    }
    for (ULONG i=1;i<RTL_NUMBER_OF(m->slots);++i)
        if (m->slots[i].mdl) return STATUS_DEVICE_BUSY;
    m->closing=TRUE;
    NTSTATUS st;
    if (m->slots[0].mdl) {
        st=Release(m,&m->slots[0]);
        if (st!=STATUS_SUCCESS) return st;
    }
    if (m->attached) {
        if (!m->reset_held(m->owner)) return STATUS_INVALID_DEVICE_STATE;
        st=m->api.DetachDeviceEx(m->device);
        if (st!=STATUS_SUCCESS) return st;
        m->attached=FALSE;
    }
    if (m->domain) {
        st=m->api.DeleteDomain(m->domain);
        if (st!=STATUS_SUCCESS) return st;
        m->domain=NULL;
    }
    st=m->api.DeleteDevice(m->device);
    if (st!=STATUS_SUCCESS) return st;
    m->device=NULL;
    m->closing=FALSE;
    return STATUS_SUCCESS;
}

NTSTATUS ElishBindGmuAcpi(ElishGmuWdkMap *m,const ElishGmuAcpiStream *s,
    PVOID owner,BOOLEAN (*reset)(PVOID),ULONG hfi,ULONG log,ElishA650GmuDomainOps *ops)
{
    if (!m || !s || !owner || !reset || !ops || !s->gpu || !s->mmu1 ||
        s->gpu==s->mmu1 || !s->authorize || !ElishValidateGmuBootIovas(hfi,log) ||
        (s->type!=DomainTypeTranslate && s->type!=DomainTypeTranslateS1))
        return STATUS_INVALID_PARAMETER;
    if (KeGetCurrentIrql()!=PASSIVE_LEVEL || m->domain || m->device || m->retired || m->stream.authorize)
        return STATUS_INVALID_DEVICE_STATE;
    m->stream=*s;
    m->owner=owner;
    m->reset_held=reset;
    m->hfi_iova=hfi;
    m->log_iova=log;
    *ops=(ElishA650GmuDomainOps){m,ELISH_GMU_KERNEL_SID,ELISH_GMU_KERNEL_CB,StreamMap,Sync,StreamRelease,NULL};
    return STATUS_SUCCESS;
}

NTSTATUS ElishRetireGmuWdkMap(ElishGmuWdkMap *m)
{
    if (!m || KeGetCurrentIrql()!=PASSIVE_LEVEL || (!m->domain && !m->stream.authorize))
        return STATUS_INVALID_DEVICE_STATE;
    if (m->stream.authorize && (m->device || m->domain || m->attached || m->closing))
        return STATUS_DEVICE_BUSY;
    for (ULONG i=0; i<RTL_NUMBER_OF(m->slots); ++i) {
        const ElishGmuMapSlot *s=&m->slots[i];
        if (s->mdl || s->cpu || s->mapped || s->uncertain)
            return STATUS_DEVICE_BUSY;
    }
    RtlZeroMemory(m,sizeof(*m));
    m->retired=TRUE;
    return STATUS_SUCCESS;
}


