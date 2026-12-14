/* Synthetic input 0x91 deliberately differs from SID 5 and bank 3. */
static unsigned halError,halStage,halWrong,halDetaches,halCreates;
static BOOLEAN AllowTestStream(PVOID owner,PDEVICE_OBJECT gpu,PDEVICE_OBJECT mmu,
                               ULONG input,IOMMU_DMA_DOMAIN_TYPE type)
{
    if (!LeaseReset(owner) || gpu!=&mock_pdo || mmu!=&mmu1_pdo ||
        input!=0x91 || type!=DomainTypeTranslate) ++halWrong;
    return halError!=4;
}
static const ElishGmuAcpiStream testStream={&mock_pdo,&mmu1_pdo,0x91,DomainTypeTranslate,AllowTestStream};
static NTSTATUS HalMappings(PDEVICE_OBJECT gpu,PINPUT_MAPPING_ELEMENT list,ULONG bytes,PULONG used)
{
    if (gpu!=&mock_pdo || bytes<2*sizeof(*list) || halStage) ++halWrong;
    if (halError>=15) {
        *used=halError==17 ? 0xfffffffcu : 33u*(ULONG)sizeof(*list);
        if (bytes<*used || halError==16) return STATUS_BUFFER_TOO_SMALL;
        for (unsigned i=0;i<33;++i) list[i].InputMappingId=i;
        list[32].InputMappingId=0x91;
        return STATUS_SUCCESS;
    }
    list[0].InputMappingId=halError==3 ? 0x91 : 5;
    list[1].InputMappingId=halError==2 ? 3 : 0x91;
    *used=halError==13 ? 3u : (ULONG)(2*sizeof(*list));
    return halError==14 ? STATUS_BUFFER_TOO_SMALL : STATUS_SUCCESS;
}
static NTSTATUS HalCreateToken(PDEVICE_OBJECT gpu,PIOMMU_DEVICE_CREATION_CONFIGURATION cfg,
                               PIOMMU_DMA_DEVICE *out)
{
    if (gpu!=&mock_pdo || !cfg || cfg->ConfigType!=IommuDeviceCreationConfigTypeAcpi ||
        cfg->Acpi.InputMappingBase!=0x91 || cfg->Acpi.MappingsCount!=1 || halStage ||
        cfg->NextConfiguration.Flink!=&cfg->NextConfiguration) ++halWrong;
    ++halCreates;
    if (halError==5) return STATUS_NOT_FOUND;
    *out=(PIOMMU_DMA_DEVICE)&mock_pdo;
    halStage=1;
    return STATUS_SUCCESS;
}
static VOID HalTypes(PIOMMU_DMA_DEVICE d,PULONG types)
{
    if (d!=(PIOMMU_DMA_DEVICE)&mock_pdo || halStage!=1) ++halWrong;
    *types=1u<<(halError==6 ? DomainTypePassThrough : DomainTypeTranslate);
}
static NTSTATUS HalCreateTranslation(IOMMU_DMA_DOMAIN_TYPE type,IOMMU_DMA_DOMAIN_CREATION_FLAGS flags,
    PIOMMU_DMA_LOGICAL_ALLOCATOR_CONFIG allocator,PIOMMU_DMA_RESERVED_REGION regions,PIOMMU_DMA_DOMAIN *out)
{
    if (halStage!=1 || type!=DomainTypeTranslate || flags.AsUlonglong || allocator || regions) ++halWrong;
    if (halError==7) return STATUS_INSUFFICIENT_RESOURCES;
    *out=(PIOMMU_DMA_DOMAIN)&wdk_map;
    halStage=2;
    return STATUS_SUCCESS;
}
static NTSTATUS HalAttachStream(PIOMMU_DMA_DOMAIN domain,PIOMMU_DMA_DEVICE d)
{
    if (domain!=(PIOMMU_DMA_DOMAIN)&wdk_map || d!=(PIOMMU_DMA_DEVICE)&mock_pdo ||
        halStage!=2 || !LeaseReset(&wdk_map) || live_mdls) ++halWrong;
    if (halError==8) return STATUS_ACCESS_DENIED;
    halStage=3;
    return STATUS_SUCCESS;
}
static NTSTATUS HalDetachStream(PIOMMU_DMA_DEVICE d)
{
    if (d!=(PIOMMU_DMA_DEVICE)&mock_pdo || halStage!=3 || live_mdls || live_iovas ||
        !LeaseReset(&wdk_map)) ++halWrong;
    if (halError==10) return STATUS_DEVICE_BUSY;
    ++halDetaches;
    halStage=2;
    return STATUS_SUCCESS;
}
static NTSTATUS HalDeleteTranslation(PIOMMU_DMA_DOMAIN domain)
{
    if (domain!=(PIOMMU_DMA_DOMAIN)&wdk_map || halStage!=2) ++halWrong;
    if (halError==11) return STATUS_DEVICE_BUSY;
    halStage=1;
    return STATUS_SUCCESS;
}
static NTSTATUS HalDeleteToken(PIOMMU_DMA_DEVICE d)
{
    if (d!=(PIOMMU_DMA_DEVICE)&mock_pdo || halStage!=1) ++halWrong;
    if (halError==12) return STATUS_DEVICE_BUSY;
    halStage=0;
    return STATUS_SUCCESS;
}
static NTSTATUS TestGetIommu(ULONG version,ULONGLONG flags,PDMA_IOMMU_INTERFACE_EX out)
{
    if (version!=2 || flags || halStage || !LeaseReset(&wdk_map)) ++halWrong;
    if (halError==1) return STATUS_NOT_SUPPORTED;
    out->Size=DMA_IOMMU_INTERFACE_EX_V2_SIZE;
    out->Version=2;
    out->V2=wdk_map.api;
    out->V2.QueryInputMappings=HalMappings;
    out->V2.CreateDevice=HalCreateToken;
    out->V2.QueryAvailableDomainTypes=HalTypes;
    out->V2.CreateDomainEx=HalCreateTranslation;
    out->V2.AttachDeviceEx=HalAttachStream;
    out->V2.DetachDeviceEx=HalDetachStream;
    out->V2.DeleteDomain=HalDeleteTranslation;
    out->V2.DeleteDevice=HalDeleteToken;
    return STATUS_SUCCESS;
}
static int TestHalStream(void)
{
    ElishGmuWdkMap managed={0};
    ElishA650GmuDomainOps ops={0};
    ElishA650GmuDomainMemory mem={0};
    ElishGmuAcpiStream bad=testStream;
    bad.type=DomainTypePassThrough;
    CHECK(ElishBindGmuAcpi(&managed,&bad,&wdk_map,LeaseReset,mdl_va[4],mdl_va[5],&ops)==STATUS_INVALID_PARAMETER);
    CHECK(!ElishBindGmuAcpi(&managed,&testStream,&wdk_map,LeaseReset,mdl_va[4],mdl_va[5],&ops));
    for (unsigned f=1;f<=14;++f) {
        const unsigned before=halCreates,detached=halDetaches;
        halError=f;
        reject_explicit=(f==9);
        NTSTATUS rc=ElishPrepareGmuDomain(&ops,mdl_va[4],mdl_va[5],&mem);
        reject_explicit=FALSE;
        if (f>=10 && f<=12) {
            CHECK(!rc && mem.count==6 && halStage==3);
            CHECK(ElishReleaseGmuDomain(&mem)==STATUS_DEVICE_BUSY && mem.count==1);
            CHECK(ElishRetireGmuWdkMap(&managed)==STATUS_DEVICE_BUSY);
            CHECK(!live_mdls && !live_iovas && managed.closing);
            halError=0;
            CHECK(!ElishReleaseGmuDomain(&mem));
        } else CHECK(rc!=STATUS_SUCCESS);
        if (f<=4 || f>=13) CHECK(halCreates==before);
        CHECK(!halWrong && !halStage && !managed.domain && !managed.device && !managed.closing &&
              !mem.count && !live_mdls && !live_iovas && !bad_mdl);
        CHECK(halDetaches==detached+(f>=9 && f<=12));
    }
    const unsigned priorAlloc=allocs,priorFree=frees;
    halError=15;
    CHECK(!ElishPrepareGmuDomain(&ops,mdl_va[4],mdl_va[5],&mem) && mem.count==6);
    CHECK(!ElishReleaseGmuDomain(&mem));
    for (halError=16;halError<=17;++halError) {
        CHECK(ElishPrepareGmuDomain(&ops,mdl_va[4],mdl_va[5],&mem)!=STATUS_SUCCESS);
        CHECK(!mem.count && !halStage && !managed.device && !managed.domain);
    }
    CHECK(allocs==priorAlloc+2 && frees==priorFree+2 && !halWrong);
    puts("PASS: input 33 discovered, repeated size change and excessive allocation rejected, balanced pool");
    halError=0;
    CHECK(!ElishRetireGmuWdkMap(&managed));
    puts("PASS: HAL v2 ACPI GMU, 14 failures, no guessed SID, no foreign detach, ordered cleanup retries");
    return 0;
}
