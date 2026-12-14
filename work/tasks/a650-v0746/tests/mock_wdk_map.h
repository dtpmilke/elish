#include "../src/elish_gmu_wdk_map.h"

static MDL fake_mdls[6];
static const SIZE_T mdl_sizes[] = {sizeof(gmu_icache), sizeof(gmu_cache1), sizeof(gmu_cache2), sizeof(gmu_dummy), sizeof(gmu_hfi), sizeof(gmu_log)};
static const ULONG mdl_va[] = {0x4000, 0x144000, 0x157000, 0x60000000, 0x60001000, 0x60005000};
static PVOID mdl_buffers[] = {gmu_icache, gmu_cache1, gmu_cache2, gmu_dummy, gmu_hfi, gmu_log};
static unsigned live_mdls, live_iovas, unmaps;
static BOOLEAN bad_mdl, reject_explicit, wrong_va, stall_flush;
static ElishGmuWdkMap wdk_map;
static ElishA650GmuDomainOps wdk_ops;
static BOOLEAN use_wdk;

static PMDL FakePages(SIZE_T bytes)
{
    if (live_mdls >= 6 || bytes != mdl_sizes[live_mdls])
        return NULL;
    PMDL mdl = &fake_mdls[live_mdls++];
    mdl->ByteCount = (ULONG)bytes;
    return mdl;
}
static void FakeFree(PMDL mdl)
{
    if (!live_mdls || mdl != &fake_mdls[live_mdls - 1] || live_iovas >= live_mdls || stall_flush)
        bad_mdl = TRUE;
    else
        --live_mdls;
}

#pragma push_macro("ExFreePool")
#pragma push_macro("KeGetCurrentIrql")
#undef ExFreePool
#undef KeGetCurrentIrql
#define KeGetCurrentIrql() PASSIVE_LEVEL
#define MmAllocatePagesForMdlEx(lo,hi,sk,n,c,f) ((void)(lo),(void)(hi),(void)(sk),FakePages(n))
#define MmMapLockedPagesSpecifyCache(m,a,b,c,d,e) mdl_buffers[(m)-fake_mdls]
#define MmUnmapLockedPages(p,m) ((void)(p))
#define MmFreePagesFromMdl(m) FakeFree(m)
#define ExFreePool(m) ((void)(m))
#include "../src/elish_gmu_wdk_map.c"
#undef MmAllocatePagesForMdlEx
#undef MmMapLockedPagesSpecifyCache
#undef MmUnmapLockedPages
#undef MmFreePagesFromMdl
#pragma pop_macro("KeGetCurrentIrql")
#pragma pop_macro("ExFreePool")

static BOOLEAN LeaseReset(PVOID owner)
{
    return owner == &wdk_map && mock_gmu_domain.cm3_reset && *mock_gmu_domain.cm3_reset == 1;
}
static NTSTATUS MapMdl(PIOMMU_DMA_DOMAIN domain, ULONG access, PIOMMU_MAP_PHYSICAL_ADDRESS phys,
                       PIOMMU_DMA_LOGICAL_ADDRESS va, PIOMMU_DMA_LOGICAL_ADDRESS low,
                       PIOMMU_DMA_LOGICAL_ADDRESS high, PIOMMU_DMA_LOGICAL_ADDRESS out)
{
    if (domain != (PIOMMU_DMA_DOMAIN)&wdk_map || low || high || !va || live_iovas >= 6 ||
        access != (IOMMU_ACCESS_READ | IOMMU_ACCESS_WRITE) || *va != mdl_va[live_iovas] ||
        phys->MapType != MapPhysicalAddressTypeMdl || phys->Mdl.Mdl != &fake_mdls[live_iovas])
        return STATUS_INVALID_PARAMETER_3;
    if (reject_explicit)
        return STATUS_NOT_SUPPORTED;
    *out = wrong_va ? mdl_va[0] : *va;
    ++live_iovas;
    return STATUS_SUCCESS;
}
static NTSTATUS UnmapMdl(PIOMMU_DMA_DOMAIN domain, ULONGLONG va, ULONGLONG pages)
{
    if (domain != (PIOMMU_DMA_DOMAIN)&wdk_map || !live_iovas ||
        va != mdl_va[live_iovas - 1] || pages != mdl_sizes[live_iovas - 1] / PAGE_SIZE)
        return STATUS_INVALID_PARAMETER;
    --live_iovas;
    ++unmaps;
    return STATUS_SUCCESS;
}
static NTSTATUS FlushMdl(PIOMMU_DMA_DOMAIN domain)
{
    if (domain != (PIOMMU_DMA_DOMAIN)&wdk_map)
        return STATUS_INVALID_PARAMETER;
    return stall_flush ? STATUS_TIMEOUT : STATUS_SUCCESS;
}
static int TestWdkDomain(void)
{
    static ULONG reset = 0;
    mock_gmu_domain.cm3_reset = &reset;
    DMA_IOMMU_INTERFACE_V2 api = {0};
    api.MapLogicalRangeEx = MapMdl;
    api.UnmapLogicalRange = UnmapMdl;
    api.FlushDomain = FlushMdl;
    ElishA650GmuDomainMemory mem = {0};
    CHECK(ElishBindGmuWdkMap(&wdk_map, &api, (PIOMMU_DMA_DOMAIN)&wdk_map, &wdk_map,
          LeaseReset, 5, 3, mdl_va[4], mdl_va[5], &wdk_ops) == STATUS_SUCCESS);
    CHECK(ElishPrepareGmuDomain(&wdk_ops, mdl_va[4], mdl_va[5], &mem) == STATUS_INVALID_DEVICE_STATE);
    CHECK(!live_mdls && !live_iovas && !mem.count);
    reset = 1;
    reject_explicit = TRUE;
    CHECK(ElishPrepareGmuDomain(&wdk_ops, mdl_va[4], mdl_va[5], &mem) == STATUS_NOT_SUPPORTED);
    CHECK(!live_mdls && !live_iovas && !mem.count);
    reject_explicit = FALSE;
    CHECK(ElishPrepareGmuDomain(&wdk_ops, mdl_va[4], mdl_va[5], &mem) == STATUS_SUCCESS);
    reset = 0;
    CHECK(ElishReleaseGmuDomain(&mem) == STATUS_INVALID_DEVICE_STATE && !unmaps);
    reset = 1;
    stall_flush = TRUE;
    CHECK(ElishReleaseGmuDomain(&mem) == STATUS_IO_TIMEOUT && live_mdls == 6 && unmaps == 1);
    CHECK(ElishRetireGmuWdkMap(&wdk_map) == STATUS_DEVICE_BUSY);
    stall_flush = FALSE;
    CHECK(ElishReleaseGmuDomain(&mem) == STATUS_SUCCESS && unmaps == 6 && !live_mdls && !bad_mdl);
    static ElishGmuWdkMap previous;
    ElishA650GmuDomainOps stale;
    CHECK(ElishBindGmuWdkMap(&previous, &api, (PIOMMU_DMA_DOMAIN)&previous, &wdk_map,
          LeaseReset, 5, 3, mdl_va[4], mdl_va[5], &stale) == STATUS_SUCCESS);
    CHECK(ElishRetireGmuWdkMap(&previous) == STATUS_SUCCESS);
    CHECK(!previous.owner && !previous.domain && stale.sync(stale.context) == STATUS_INVALID_DEVICE_STATE);
    CHECK(ElishBindGmuWdkMap(&previous, &api, (PIOMMU_DMA_DOMAIN)&wdk_map, &wdk_map,
          LeaseReset, 5, 3, mdl_va[4], mdl_va[5], &stale) == STATUS_INVALID_DEVICE_STATE);
    puts("PASS: GMU bind before reset, map only in reset, no retirement with live MDLs or reuse of stale ops");
    puts("PASS: WDK mapper, explicit VA rejection, reset loss, flush retry without repeated unmap");
    return 0;
}
static int TestWrongAddress(void)
{
    static ULONG reset = 1;
    mock_gmu_domain.cm3_reset = &reset;
    ElishA650GmuDomainMemory mem = {0};
    wrong_va = TRUE;
    unsigned before = unmaps;
    CHECK(ElishPrepareGmuDomain(&wdk_ops, mdl_va[4], mdl_va[5], &mem) == STATUS_INVALID_DEVICE_STATE);
    CHECK(mem.count == 2 && live_mdls == 2 && wdk_map.slots[1].uncertain && unmaps == before);
    puts("PASS: conflicting GMU address quarantined without unmapping a neighbouring slot");
    return 0;
}
