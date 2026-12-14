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
static NTSTATUS TestGetIommu(ULONG,ULONGLONG,PDMA_IOMMU_INTERFACE_EX);
#define IoGetIommuInterfaceEx TestGetIommu
#include "../src/elish_gmu_wdk_map.c"
#undef IoGetIommuInterfaceEx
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
static unsigned bounded_calls, reject_bounded;
static NTSTATUS MapMdl(PIOMMU_DMA_DOMAIN domain, ULONG access, PIOMMU_MAP_PHYSICAL_ADDRESS phys,
                       PIOMMU_DMA_LOGICAL_ADDRESS va, PIOMMU_DMA_LOGICAL_ADDRESS low,
                       PIOMMU_DMA_LOGICAL_ADDRESS high, PIOMMU_DMA_LOGICAL_ADDRESS out)
{
    if (domain != (PIOMMU_DMA_DOMAIN)&wdk_map || live_iovas >= 6 ||
        access != (IOMMU_ACCESS_READ | IOMMU_ACCESS_WRITE) ||
        phys->MapType != MapPhysicalAddressTypeMdl || phys->Mdl.Mdl != &fake_mdls[live_iovas])
        return STATUS_INVALID_PARAMETER_3;
    if (!va) {
        if (!low || !high || *low!=0x60001000 || *high!=0x7fffffff || live_iovas<4)
            return STATUS_INVALID_PARAMETER_3;
        ++bounded_calls;
        if (reject_bounded==live_iovas) return STATUS_INVALID_PARAMETER_MIX;
    } else if (low || high || *va!=mdl_va[live_iovas]) return STATUS_INVALID_PARAMETER_3;
    if (reject_explicit)
        return STATUS_NOT_SUPPORTED;
    *out = wrong_va ? mdl_va[0] : mdl_va[live_iovas];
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
#include "mock_hal_stream.h"
static unsigned assigned_error;
static NTSTATUS SimAssigned(PVOID ctx, ElishGmuBuffer kind, SIZE_T bytes,
                            ULONGLONG *actual, PVOID *cpu, PVOID *token)
{
    if (ctx!=&wdk_map || !((live_iovas==4 && kind==ElishGmuLog) ||
                           (live_iovas==5 && kind==ElishGmuHfi)))
        return STATUS_INVALID_DEVICE_STATE;
    *actual=mdl_va[live_iovas];
    NTSTATUS status=wdk_ops.map_fixed(ctx,(ULONG)*actual,bytes,cpu,token);
    if (status==STATUS_SUCCESS && kind==ElishGmuHfi) {
        switch (assigned_error) {
        case 1: *actual+=0x100000000ull; break;
        case 2: *actual-=0x1000; break;
        case 3: ++*actual; break;
        case 4: *actual=0x7ffff000; break;
        case 5: return STATUS_PENDING;
        case 6: return STATUS_TIMEOUT;
        }
    }
    return status;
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
    ElishA650GmuDomainOps assigned=wdk_ops;
    assigned.map_internal=SimAssigned;
    CHECK(!ElishValidateGmuRequest(&assigned,mdl_va[4],0));
    CHECK(!ElishValidateGmuRequest(&assigned,0,mdl_va[5]));
    for (assigned_error=1; assigned_error<=6; ++assigned_error) {
        NTSTATUS expected=assigned_error==6 ? STATUS_IO_TIMEOUT :
            assigned_error==5 ? STATUS_INVALID_DEVICE_STATE : STATUS_DEVICE_CONFIGURATION_ERROR;
        CHECK(ElishPrepareGmuDomain(&assigned,0,0,&mem)==expected);
        CHECK(!mem.count && !mem.boot.hfi && !live_mdls && !live_iovas && !bad_mdl);
    }
    assigned_error=0;
    puts("PASS: assigned IOVA high bits, overlap, alignment, end, pending and timeout release all MDLs");
    static ElishGmuWdkMap bounded;
    CHECK(ElishBindGmuWdkMap(&bounded,&api,(PIOMMU_DMA_DOMAIN)&wdk_map,&wdk_map,
          LeaseReset,5,3,0,0,&assigned)==STATUS_SUCCESS && assigned.map_internal);
    mdl_buffers[4]=gmu_log;
    mdl_buffers[5]=gmu_hfi;
    for (reject_bounded=4;reject_bounded<=5;++reject_bounded) {
        CHECK(ElishPrepareGmuDomain(&assigned,0,0,&mem)==STATUS_INVALID_PARAMETER_MIX);
        CHECK(!live_iovas && !live_mdls && !mem.count && !bad_mdl);
    }
    reject_bounded=0;
    CHECK(ElishPrepareGmuDomain(&assigned,0,0,&mem)==STATUS_SUCCESS && bounded_calls==5);
    CHECK(mem.boot.hfi==gmu_hfi && mem.boot.hfi_iova==mdl_va[5] && mem.boot.log_iova==mdl_va[4]);
    CHECK(ElishReleaseGmuDomain(&mem)==STATUS_SUCCESS && !live_iovas && !live_mdls && !bad_mdl);
    CHECK(ElishRetireGmuWdkMap(&bounded)==STATUS_SUCCESS);
    mdl_buffers[4]=gmu_hfi;
    mdl_buffers[5]=gmu_log;
    puts("PASS: HAL bounded log/HFI allocation, both refusal points, synchronized release");
    CHECK(!TestHalStream());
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
