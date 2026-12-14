#include "../src/a650_windows_io.h"

#define MOCK_RING_VA UINT64_C(0x220000000)
#define MOCK_FENCE_VA (MOCK_RING_VA + ELISH_RING_BYTES)

typedef struct MockResourceList {
    CM_RESOURCE_LIST header;
    CM_PARTIAL_RESOURCE_DESCRIPTOR extra[13];
} MockResourceList;

static MockResourceList gpu0_resources;

static UCHAR boot_storage[ELISH_BOOT_DMA_BYTES + PAGE_SIZE];
static DXGK_ADL boot_adl;
static int physical_token, adapter_token;
static unsigned dma_step;
static unsigned dma_create_calls;
static unsigned dma_release_mask;
static unsigned dma_fail_step;
static uint64_t mock_logical = MOCK_RING_VA;
static BOOLEAN bad_adl;
static BOOLEAN bad_dma_cleanup;

static NTSTATUS APIENTRY MockCreatePhysical(DXGKARGCB_CREATE_PHYSICAL_MEMORY_OBJECT *args)
{
    ++dma_create_calls;
    if (dma_step || args->hAdapter != &mock_pdo || args->Size != ELISH_BOOT_DMA_BYTES ||
        args->Type != DXGK_PHYSICAL_MEMORY_TYPE_CONTIGUOUS_MEMORY ||
        args->CacheType != DXGK_MEMORY_CACHING_TYPE_NON_CACHED)
        return STATUS_INVALID_PARAMETER;
    if (dma_fail_step == 1)
        return STATUS_INSUFFICIENT_RESOURCES;
    dma_step = 1;
    args->hPhysicalMemoryObject = &physical_token;
    args->hAdapterMemoryObject = &adapter_token;
    return STATUS_SUCCESS;
}

static VOID APIENTRY MockDestroyPhysical(const DXGKARGCB_DESTROY_PHYSICAL_MEMORY_OBJECT *args)
{
    if (dma_step != 1 || args->hPhysicalMemoryObject != &physical_token ||
        args->hAdapterMemoryObject != &adapter_token)
        bad_dma_cleanup = TRUE;
    dma_step = 0;
    dma_release_mask |= 1u;
}

static NTSTATUS APIENTRY MockMapPhysical(DXGKARGCB_MAP_PHYSICAL_MEMORY *args)
{
    if (dma_step != 1 || args->hPhysicalMemoryObject != &physical_token ||
        args->AccessMode != DXGK_ACCESS_MODE_KERNEL_MODE || args->Offset || args->Size != ELISH_BOOT_DMA_BYTES)
        return STATUS_INVALID_PARAMETER;
    if (dma_fail_step == 2)
        return STATUS_INSUFFICIENT_RESOURCES;
    dma_step = 2;
    args->pMappedAddress = boot_storage;
    args->Offset = PAGE_SIZE;
    args->Size = sizeof(boot_storage);
    memset(boot_storage, 0xCC, sizeof(boot_storage));
    return STATUS_SUCCESS;
}

static VOID APIENTRY MockUnmapPhysical(const DXGKARGCB_UNMAP_PHYSICAL_MEMORY *args)
{
    if (dma_step != 2 || args->hPhysicalMemoryObject != &physical_token ||
        args->pBaseAddress != boot_storage || args->Size != sizeof(boot_storage))
        bad_dma_cleanup = TRUE;
    dma_step = 1;
    dma_release_mask |= 2u;
}

static NTSTATUS APIENTRY MockAllocateAdl(DXGKARGCB_ALLOCATE_ADL *args)
{
    if (dma_step != 2 || args->hAdapterMemoryObject != &adapter_token ||
        args->Offset || args->Size != ELISH_BOOT_DMA_BYTES || !args->Flags.RequireContiguous)
        return STATUS_INVALID_PARAMETER;
    if (dma_fail_step == 3)
        return STATUS_INSUFFICIENT_RESOURCES;
    dma_step = 3;
    boot_adl.Flags.Value = 0;
    boot_adl.Flags.Contiguous = !bad_adl;
    boot_adl.PageCount = ELISH_BOOT_DMA_BYTES / PAGE_SIZE;
    boot_adl.BasePageNumber = mock_logical / PAGE_SIZE;
    args->pAdl = &boot_adl;
    return STATUS_SUCCESS;
}

static VOID APIENTRY MockFreeAdl(const DXGKARGCB_FREE_ADL *args)
{
    if (dma_step != 3 || args->hAdapterMemoryObject != &adapter_token || args->pAdl != &boot_adl)
        bad_dma_cleanup = TRUE;
    dma_step = 2;
    dma_release_mask |= 4u;
}

static void MockConfigureDma(DXGKRNL_INTERFACE *dxgk)
{
    dxgk->Size = sizeof(*dxgk);
    dxgk->Version = DXGKDDI_INTERFACE_VERSION_WDDM2_9;
    dxgk->DeviceHandle = &mock_pdo;
    dxgk->DxgkCbCreatePhysicalMemoryObject = MockCreatePhysical;
    dxgk->DxgkCbDestroyPhysicalMemoryObject = MockDestroyPhysical;
    dxgk->DxgkCbMapPhysicalMemory = MockMapPhysical;
    dxgk->DxgkCbUnmapPhysicalMemory = MockUnmapPhysical;
    dxgk->DxgkCbAllocateAdl = MockAllocateAdl;
    dxgk->DxgkCbFreeAdl = MockFreeAdl;
}

static void MockResources(void)
{
    CM_PARTIAL_RESOURCE_LIST *part = &gpu0_resources.header.List[0].PartialResourceList;
    CM_PARTIAL_RESOURCE_DESCRIPTOR *entry = part->PartialDescriptors;
    gpu0_resources.header.Count = 1;
    part->Count = 5;
    entry[0].Type = CmResourceTypeMemory;
    entry[0].u.Memory.Start.QuadPart = 0x0ae00000;
    entry[0].u.Memory.Length = 0x140000;
    entry[1].Type = CmResourceTypeInterrupt;
    /* A translated vector need not equal the original ACPI GSI 0x14c. */
    entry[1].u.Interrupt.Vector = 0x80;
    entry[1].u.Interrupt.Affinity = 1;
    entry[2].Type = CmResourceTypeMemory;
    entry[2].u.Memory.Start.QuadPart = 0x03d60000;
    entry[2].u.Memory.Length = 0x3f000;
    entry[3].Type = CmResourceTypeMemory;
    entry[3].u.Memory.Start.QuadPart = 0x03d00000;
    entry[3].u.Memory.Length = 0x40000;
    entry[4].Type = CmResourceTypeInterrupt;
    entry[4].u.Interrupt.Vector = 0x81;
    entry[4].u.Interrupt.Affinity = 1;
}

static void MockGpu0Resources(MockResourceList *mock)
{
    /* These memory ranges are the ordered SSD3 _CRS entries. Vectors are synthetic. */
    static const struct { ULONG base; ULONG length; } windows[] = {
        {0x0ae00000, 0x140000}, {0x088e0000, 0x0f4000}, {0, 0},
        {0x03d00000, 0x040000}, {0x03d60000, 0x03f000}, {0, 0},
        {0x0b290000, 0x00ffff}, {0x0b490000, 0x010000}, {0x03d90000, 0x009000},
        {0x0c200000, 0x00ffff}, {0x03de0000, 0x010000}, {0x0aa00000, 0x200000},
        {0, 0}, {0, 0},
    };
    RtlZeroMemory(mock, sizeof(*mock));
    mock->header.Count = 1;
    CM_PARTIAL_RESOURCE_LIST *part = &mock->header.List[0].PartialResourceList;
    part->Count = RTL_NUMBER_OF(windows);
    for (ULONG i = 0; i < part->Count; ++i) {
        CM_PARTIAL_RESOURCE_DESCRIPTOR *entry = &part->PartialDescriptors[i];
        if (windows[i].length) {
            entry->Type = CmResourceTypeMemory;
            entry->u.Memory.Start.QuadPart = windows[i].base;
            entry->u.Memory.Length = windows[i].length;
        } else {
            entry->Type = CmResourceTypeInterrupt;
            entry->u.Interrupt.Vector = 0x90u + i;
            entry->u.Interrupt.Level = 7;
            entry->u.Interrupt.Affinity = 1;
        }
    }
}

static MockResourceList assigned_rows;
static ULONG assigned_bytes, assigned_calls;
static NTSTATUS assigned_result;

static NTSTATUS MockAssignedProperty(PDEVICE_OBJECT pdo, DEVICE_REGISTRY_PROPERTY property,
                                     ULONG bytes, PVOID buffer, PULONG result)
{
    ++assigned_calls;
    if (pdo != &mock_pdo || property != DevicePropertyAllocatedResources ||
        bytes != sizeof(assigned_rows) || !buffer || !result)
        return STATUS_INVALID_PARAMETER;
    *result = assigned_bytes;
    RtlCopyMemory(buffer, &assigned_rows, bytes);
    return assigned_result;
}

static int TestAssignedGfx(void)
{
    MockResourceList sys;
    MockGpu0Resources(&sys);
    assigned_rows = sys;
    CM_PARTIAL_RESOURCE_DESCRIPTOR *a = assigned_rows.header.List[0].PartialResourceList.PartialDescriptors;
    CM_PARTIAL_RESOURCE_DESCRIPTOR *b = sys.header.List[0].PartialResourceList.PartialDescriptors;
    const ULONG slots[] = {2,5,12,13}, ids[] = {0x73,0x14c,0xce,0xcf};
    for (unsigned i = 0; i < RTL_NUMBER_OF(slots); ++i) {
        a[slots[i]].u.Interrupt.Vector = ids[i];
        a[slots[i]].u.Interrupt.Affinity = 0;
    }
    assigned_bytes = sizeof(assigned_rows);
    assigned_result = STATUS_SUCCESS;
    assigned_calls = 0;
    DXGK_DEVICE_INFO info = {0};
    ElishA650CpInterrupt pair = {0};
    info.TranslatedResourceList = &sys.header;
    CHECK(ElishProbeAssignedGfx(&info, MockAssignedProperty, &pair) == STATUS_INVALID_PARAMETER);
    info.PhysicalDeviceObject = &mock_pdo;
    CHECK(ElishProbeAssignedGfx(&info, NULL, &pair) == STATUS_INVALID_PARAMETER);
    CHECK(ElishProbeAssignedGfx(&info, MockAssignedProperty, NULL) == STATUS_INVALID_PARAMETER);
    CHECK(ElishFindA650CpInterrupt(NULL, NULL, NULL) == STATUS_INVALID_PARAMETER);
    CHECK(!assigned_calls);
    CHECK(ElishProbeAssignedGfx(&info, MockAssignedProperty, &pair) == STATUS_SUCCESS);
    CHECK(pair.vector == 0x95 && pair.descriptor_index == 5 && pair.level == 7 && pair.affinity == 1);
    CHECK(assigned_calls == 1);
    const MockResourceList saved = assigned_rows;
    for (ULONG i = 0; i < 14; ++i) {
        if (a[i].Type == CmResourceTypeMemory)
            ++a[i].u.Memory.Length;
        else
            ++a[i].u.Interrupt.Vector;
        CHECK(ElishProbeAssignedGfx(&info, MockAssignedProperty, &pair) == STATUS_DEVICE_CONFIGURATION_ERROR);
        CHECK(!pair.vector && !pair.affinity && !pair.level && !pair.descriptor_index);
        assigned_rows = saved;
    }
    assigned_rows = sys;
    CHECK(ElishProbeAssignedGfx(&info, MockAssignedProperty, &pair) == STATUS_DEVICE_CONFIGURATION_ERROR);
    assigned_rows = saved;
    for (ULONG i = 0; i < 9; ++i) {
        switch (i) {
        case 0: assigned_bytes--; break;
        case 1: assigned_bytes++; break;
        case 2: assigned_rows.header.Count = 2; break;
        case 3: assigned_rows.header.List[0].PartialResourceList.Count = MAXULONG; break;
        case 4: assigned_rows.header.List[0].BusNumber++; break;
        case 5: a[5].Flags = CM_RESOURCE_INTERRUPT_MESSAGE; break;
        case 6: a[5].ShareDisposition = CmResourceShareShared; break;
        case 7: b[5].u.Interrupt.Level = 0; break;
        case 8: assigned_result = STATUS_PENDING; break;
        }
        CHECK(ElishProbeAssignedGfx(&info, MockAssignedProperty, &pair) == STATUS_DEVICE_CONFIGURATION_ERROR);
        assigned_rows = saved;
        assigned_bytes = sizeof(assigned_rows);
        b[5].u.Interrupt.Level = 7;
    }
    assigned_result = STATUS_BUFFER_TOO_SMALL;
    CHECK(ElishProbeAssignedGfx(&info, MockAssignedProperty, &pair) == STATUS_BUFFER_TOO_SMALL);
    assigned_result = STATUS_SUCCESS;
    CHECK(ElishProbeAssignedGfx(&info, MockAssignedProperty, &pair) == STATUS_SUCCESS && pair.vector == 0x95);
    puts("PASS: GPU0 PDO allocated/translated 14 rows, GSI 0x14c -> synthetic vector 0x95; rejects invalid property");
    return 0;
}

static int TestGfxInterruptCandidate(void)
{
    MockResourceList mock;
    ULONG candidate = 0;
    CHECK(ElishFindA650GfxInterruptCandidate(NULL, &candidate) == STATUS_NOT_SUPPORTED && candidate == MAXULONG);
    MockGpu0Resources(&mock);
    CM_PARTIAL_RESOURCE_LIST *part = &mock.header.List[0].PartialResourceList;
    CM_PARTIAL_RESOURCE_DESCRIPTOR *entry = part->PartialDescriptors;
    CHECK(ElishFindA650GfxInterruptCandidate(&mock.header, NULL) == STATUS_INVALID_PARAMETER);
    CHECK(ElishFindA650GfxInterruptCandidate(&mock.header, &candidate) == STATUS_SUCCESS && candidate == 5);
    entry[5].u.Interrupt.Vector = 0xb0;
    CHECK(ElishFindA650GfxInterruptCandidate(&mock.header, &candidate) == STATUS_SUCCESS && candidate == 5);
    --part->Count;
    CHECK(ElishFindA650GfxInterruptCandidate(&mock.header, &candidate) == STATUS_DEVICE_CONFIGURATION_ERROR && candidate == MAXULONG);
    ++part->Count;
    ++mock.header.Count;
    CHECK(ElishFindA650GfxInterruptCandidate(&mock.header, &candidate) == STATUS_DEVICE_CONFIGURATION_ERROR);
    --mock.header.Count;

    const CM_PARTIAL_RESOURCE_DESCRIPTOR dp_phy = entry[1];
    entry[1] = entry[0];
    entry[0] = dp_phy;
    CHECK(ElishFindA650GfxInterruptCandidate(&mock.header, &candidate) == STATUS_DEVICE_CONFIGURATION_ERROR);
    MockGpu0Resources(&mock);
    ++entry[6].u.Memory.Length;
    CHECK(ElishFindA650GfxInterruptCandidate(&mock.header, &candidate) == STATUS_DEVICE_CONFIGURATION_ERROR);
    MockGpu0Resources(&mock);
    entry[11].Flags = CM_RESOURCE_MEMORY_READ_ONLY;
    CHECK(ElishFindA650GfxInterruptCandidate(&mock.header, &candidate) == STATUS_DEVICE_CONFIGURATION_ERROR);
    MockGpu0Resources(&mock);
    entry[5].Type = CmResourceTypeNull;
    entry[12].Type = CmResourceTypeNull;
    entry[13].Type = CmResourceTypeNull;
    CHECK(ElishFindA650GfxInterruptCandidate(&mock.header, &candidate) == STATUS_DEVICE_CONFIGURATION_ERROR);
    MockGpu0Resources(&mock);
    entry[5] = entry[2];
    CHECK(ElishFindA650GfxInterruptCandidate(&mock.header, &candidate) == STATUS_DEVICE_CONFIGURATION_ERROR);
    MockGpu0Resources(&mock);
    entry[12].u.Interrupt.Vector = entry[13].u.Interrupt.Vector;
    CHECK(ElishFindA650GfxInterruptCandidate(&mock.header, &candidate) == STATUS_DEVICE_CONFIGURATION_ERROR);
    MockGpu0Resources(&mock);
    entry[5].Flags = CM_RESOURCE_INTERRUPT_MESSAGE;
    CHECK(ElishFindA650GfxInterruptCandidate(&mock.header, &candidate) == STATUS_DEVICE_CONFIGURATION_ERROR);
    entry[5].Flags = CM_RESOURCE_INTERRUPT_LATCHED;
    CHECK(ElishFindA650GfxInterruptCandidate(&mock.header, &candidate) == STATUS_DEVICE_CONFIGURATION_ERROR);
    entry[5].Flags = CM_RESOURCE_INTERRUPT_LEVEL_SENSITIVE;
    entry[5].u.Interrupt.Affinity = 0;
    CHECK(ElishFindA650GfxInterruptCandidate(&mock.header, &candidate) == STATUS_DEVICE_CONFIGURATION_ERROR);

    puts("PASS: full SSD3 translated shape selects only a GFX candidate; reordered, incomplete and duplicate resources rejected");
    return 0;
}

static int TestCpInterrupt(void)
{
    MockResourceList raw;
    ElishA650CpInterrupt cp;
    MockResources();
    raw = gpu0_resources;
    CM_PARTIAL_RESOURCE_LIST *raw_list = &raw.header.List[0].PartialResourceList;
    CM_PARTIAL_RESOURCE_LIST *mapped = &gpu0_resources.header.List[0].PartialResourceList;
    raw_list->PartialDescriptors[1].u.Interrupt.Vector = 0x73;
    raw_list->PartialDescriptors[4].u.Interrupt.Vector = 0x14c;
    mapped->PartialDescriptors[4].u.Interrupt.Level = 9;
    mapped->PartialDescriptors[4].u.Interrupt.Affinity = 2;
    CHECK(ElishFindA650CpInterrupt(NULL, &gpu0_resources.header, &cp) == STATUS_NOT_SUPPORTED);
    CHECK(ElishFindA650CpInterrupt(&raw.header, &gpu0_resources.header, &cp) == STATUS_SUCCESS);
    CHECK(cp.descriptor_index == 4 && cp.vector == 0x81 && cp.level == 9 && cp.affinity == 2);

    --mapped->Count;
    CHECK(ElishFindA650CpInterrupt(&raw.header, &gpu0_resources.header, &cp) == STATUS_DEVICE_CONFIGURATION_ERROR);
    ++mapped->Count;
    mapped->PartialDescriptors[4].Flags = CM_RESOURCE_INTERRUPT_MESSAGE;
    CHECK(ElishFindA650CpInterrupt(&raw.header, &gpu0_resources.header, &cp) == STATUS_DEVICE_CONFIGURATION_ERROR);
    mapped->PartialDescriptors[4].Flags = 0;
    mapped->PartialDescriptors[4].u.Interrupt.Affinity = 0;
    CHECK(ElishFindA650CpInterrupt(&raw.header, &gpu0_resources.header, &cp) == STATUS_DEVICE_CONFIGURATION_ERROR);
    mapped->PartialDescriptors[4].u.Interrupt.Affinity = 2;
    raw_list->PartialDescriptors[1].u.Interrupt.Vector = 0x14c;
    mapped->PartialDescriptors[1].u.Interrupt.Affinity = 2;
    CHECK(ElishFindA650CpInterrupt(&raw.header, &gpu0_resources.header, &cp) == STATUS_DEVICE_CONFIGURATION_ERROR);
    raw_list->PartialDescriptors[1].u.Interrupt.Vector = 0x73;
    raw_list->PartialDescriptors[4].u.Interrupt.Vector = 0xce;
    CHECK(ElishFindA650CpInterrupt(&raw.header, &gpu0_resources.header, &cp) == STATUS_NOT_FOUND);
    CHECK(!cp.vector);
    puts("PASS: CP raw GSI 0x14c resolves only via the paired translated IRQ; missing, duplicate and MSI rejected");
    return 0;
}

static int gpu_register_cookie, gmu_register_cookie;
static unsigned register_maps, register_unmaps;
static BOOLEAN fail_gmu_map, fail_gpu_unmap;
static PVOID first_register_unmap;

static NTSTATUS APIENTRY MockMapRegisters(HANDLE adapter, PHYSICAL_ADDRESS address, ULONG length,
                                          BOOLEAN io_space, BOOLEAN user_mode, MEMORY_CACHING_TYPE cache,
                                          PVOID *result)
{
    ++register_maps;
    if (adapter != &mock_pdo || io_space || user_mode || cache != MmNonCached)
        return STATUS_INVALID_PARAMETER;
    if (address.QuadPart == 0x03d00000 && length == 0x40000) {
        *result = &gpu_register_cookie;
        return STATUS_SUCCESS;
    }
    if (address.QuadPart == 0x03d60000 && length == 0x3f000) {
        if (fail_gmu_map)
            return STATUS_INSUFFICIENT_RESOURCES;
        *result = &gmu_register_cookie;
        return STATUS_SUCCESS;
    }
    return STATUS_INVALID_PARAMETER;
}

static NTSTATUS APIENTRY MockUnmapRegisters(HANDLE adapter, PVOID address)
{
    if (!register_unmaps++)
        first_register_unmap = address;
    if (adapter != &mock_pdo || (address != &gpu_register_cookie && address != &gmu_register_cookie))
        return STATUS_INVALID_PARAMETER;
    return fail_gpu_unmap && address == &gpu_register_cookie ? STATUS_IO_DEVICE_ERROR : STATUS_SUCCESS;
}

static int TestGmuUpload(const ElishA650RegisterOps *ops)
{
    static ULONG parent[0x3f000 / sizeof(ULONG)];
    static uint8_t icache[0x154000];
    static uint8_t expected_parent[sizeof(parent)];
    static uint8_t expected_icache[sizeof(icache)];
    const ElishA650RegisterMaps maps = {NULL, parent};
    A650GmuFirmwarePlan plan;
    CHECK(a650_gmu_fw_plan(gmu_fixture, gmu_fixture_bytes, &plan) == 0);

    CHECK(ops->upload_gmu(ops, &maps, icache, sizeof(icache) - 0x1000, &plan) == STATUS_INVALID_IMAGE_FORMAT);
    CHECK(!memcmp(parent, expected_parent, sizeof(parent)) && !memcmp(icache, expected_icache, sizeof(icache)));
    CHECK(ops->upload_gmu(ops, &maps, icache, sizeof(icache), &plan) == STATUS_SUCCESS);
    for (size_t i = 0; i < plan.payload_count; ++i) {
        const A650GmuFwBlock *block = &plan.payloads[i];
        uint8_t *destination = expected_icache;
        if (block->region == A650_GMU_FW_ITCM)
            destination = expected_parent + 0xd000;
        if (block->region == A650_GMU_FW_DTCM)
            destination = expected_parent + 0x11000;
        memcpy(destination + block->offset, plan.image + block->image_offset, block->bytes);
    }
    CHECK(!memcmp(parent, expected_parent, sizeof(parent)) && !memcmp(icache, expected_icache, sizeof(icache)));
    puts("PASS: A650 upload writes all seven payloads to MMIO/ICACHE fixtures, rejects short ICACHE before any write");
    return 0;
}

static int TestRegisterMaps(void)
{
    DXGKRNL_INTERFACE dxgk = {0};
    ElishA650RegisterOps ops;
    ElishA650RegisterMaps maps = {0};
    MockResources();
    dxgk.Size = sizeof(dxgk);
    dxgk.DeviceHandle = &mock_pdo;
    dxgk.DxgkCbMapMemory = MockMapRegisters;
    CHECK(ElishGetA650RegisterOps(&dxgk, &gpu0_resources.header, &ops) == STATUS_NOT_SUPPORTED && !ops.open);
    dxgk.DxgkCbUnmapMemory = MockUnmapRegisters;
    CHECK(ElishGetA650RegisterOps(&dxgk, &gpu0_resources.header, &ops) == STATUS_SUCCESS && register_maps == 0);
    CHECK(TestGmuUpload(&ops) == 0);
    CHECK(ops.open(&ops, &maps) == STATUS_SUCCESS && register_maps == 2 &&
          maps.gpu == &gpu_register_cookie && maps.gmu_parent == &gmu_register_cookie);
    CHECK(ops.open(&ops, &maps) == STATUS_INVALID_DEVICE_STATE && register_maps == 2);
    CHECK(ops.close(&ops, &maps) == STATUS_SUCCESS && register_unmaps == 2 &&
          first_register_unmap == &gmu_register_cookie && !maps.gpu && !maps.gmu_parent);
    CHECK(ops.close(&ops, &maps) == STATUS_SUCCESS && register_unmaps == 2);
    fail_gmu_map = TRUE;
    CHECK(ops.open(&ops, &maps) == STATUS_INSUFFICIENT_RESOURCES && register_unmaps == 3 &&
          !maps.gpu && !maps.gmu_parent);
    fail_gpu_unmap = TRUE;
    CHECK(ops.open(&ops, &maps) == STATUS_IO_DEVICE_ERROR && register_unmaps == 4 &&
          maps.gpu == &gpu_register_cookie && !maps.gmu_parent);
    fail_gpu_unmap = FALSE;
    CHECK(ops.close(&ops, &maps) == STATUS_SUCCESS && register_unmaps == 5 && !maps.gpu);
    fail_gmu_map = FALSE;
    puts("PASS: uncached GPU/GMU mappings release in reverse order and retain ownership on cleanup failure");
    return 0;
}

static uint8_t gmu_icache[0x8000], gmu_cache1[0x13000], gmu_cache2[0x9000];
static ULONG gmu_hfi[0x4000 / sizeof(ULONG)];
static uint8_t gmu_log[ELISH_GMU_LOG_BYTES];
static uint8_t gmu_dummy[ELISH_GMU_PAGE_BYTES];
static struct {
    const ULONG *cm3_reset;
    ULONG active;
    ULONG fail_map;
    BOOLEAN fail_sync;
    BOOLEAN fail_unmap;
    NTSTATUS sync_result;
    ULONG unmap_at, map_at, overlap_at;
    ULONG bad_view;
    NTSTATUS unmap_result, map_result;
} mock_gmu_domain;

static NTSTATUS MockGmuMap(PVOID context, ULONG iova, SIZE_T length, PVOID *cpu, PVOID *owner)
{
    const ULONG addresses[] = {0x4000, 0x144000, 0x157000, 0x60000000, 0x60001000, 0x60005000};
    const SIZE_T lengths[] = {sizeof(gmu_icache), sizeof(gmu_cache1), sizeof(gmu_cache2), sizeof(gmu_dummy), sizeof(gmu_hfi), sizeof(gmu_log)};
    PVOID buffers[] = {gmu_icache, gmu_cache1, gmu_cache2, gmu_dummy, gmu_hfi, gmu_log};
    const ULONG index = mock_gmu_domain.active;
    if (context != &mock_gmu_domain || *mock_gmu_domain.cm3_reset != 1 || index >= RTL_NUMBER_OF(addresses) ||
        iova != addresses[index] || length != lengths[index])
        return STATUS_INVALID_PARAMETER;
    *cpu = *owner = buffers[index];
    ++mock_gmu_domain.active;
    if (mock_gmu_domain.overlap_at == index + 1)
        *cpu = gmu_icache + sizeof(gmu_icache) - sizeof(ULONG);
    if (index == 5 && mock_gmu_domain.bad_view) {
        switch (mock_gmu_domain.bad_view) {
        case 1: *cpu = NULL; break;
        case 2: *cpu = gmu_log + 1; break;
        case 3: *cpu = (PVOID)(MAXULONG_PTR - 3u); break;
        default: *cpu = gmu_hfi; break;
        }
    }
    if (mock_gmu_domain.map_at == index + 1)
        return mock_gmu_domain.map_result;
    return mock_gmu_domain.fail_map == mock_gmu_domain.active ?
           STATUS_INSUFFICIENT_RESOURCES : STATUS_SUCCESS;
}

static NTSTATUS MockGmuSync(PVOID context)
{
    if (context != &mock_gmu_domain || *mock_gmu_domain.cm3_reset != 1 ||
        mock_gmu_domain.active != 6 || gmu_dummy[0] || gmu_log[0])
        return STATUS_INVALID_DEVICE_STATE;
    return mock_gmu_domain.fail_sync ? STATUS_IO_TIMEOUT : mock_gmu_domain.sync_result;
}

static NTSTATUS MockGmuUnmap(PVOID context, PVOID owner)
{
    PVOID buffers[] = {gmu_icache, gmu_cache1, gmu_cache2, gmu_dummy, gmu_hfi, gmu_log};
    if (context != &mock_gmu_domain || *mock_gmu_domain.cm3_reset != 1 || !mock_gmu_domain.active ||
        owner != buffers[mock_gmu_domain.active - 1])
        return STATUS_INVALID_DEVICE_STATE;
    if (mock_gmu_domain.fail_unmap)
        return STATUS_IO_TIMEOUT;
    if (mock_gmu_domain.unmap_at == mock_gmu_domain.active)
        return mock_gmu_domain.unmap_result;
    --mock_gmu_domain.active;
    return STATUS_SUCCESS;
}

static int Cm3Enter(void *p) { return !p; }
static void Cm3Leave(void *p) { (void)p; }
static NTSTATUS Cm3Sample(PVOID ctx, PVOID mmu, ElishPowerSignal signal, ULONG *value)
{
    if (!ctx || mmu != ctx) return STATUS_INVALID_PARAMETER;
    *value = signal == ElishCxgd ? 0x80000000u : 1u;
    return STATUS_SUCCESS;
}

static int TestCm3Boot(void)
{
    static ULONG parent[0x3f000 / sizeof(ULONG)];
    ULONG *hfi = gmu_hfi;
    DXGKRNL_INTERFACE dxgk = {0};
    ElishA650RegisterOps ops;
    const ElishA650RegisterMaps maps = {NULL, parent};
    const ElishA650GmuDomainOps domain_ops = {&mock_gmu_domain, 5, 3, MockGmuMap, MockGmuSync, MockGmuUnmap, NULL};
    ElishPoweredDomain powered = {0};
    ElishGpuMemory gpu = {0};
    ElishDdrOwner ledger = {0};
    ledger.enabled = 1;
    ledger.gpu_owner = &gpu;
    ledger.lock = (ElishDdrLock){&ledger,Cm3Enter,Cm3Leave};
    ledger.count = ELISH_DDR_MAX;
    ledger.clients[0] = (ElishDdrClient){ELISH_DDR_GPU,0,1171875000};
    ledger.gpu_confirmed = ledger.last_token = 1;
    gpu.binding.ddr = &ledger;
    gpu.binding.peak_bps = 1171875000;
    gpu.token = &gpu;
    gpu.bound_va = 0x100000;
    gpu.ready = powered.ready = TRUE;
    powered.gpu = &gpu;
    powered.held = ElishPowerRequestCount;
    powered.provider.sample = Cm3Sample;
    powered.provider.context = powered.tokens[ElishMmu1Active] = &powered;
    A650GmuFirmwarePlan plan;
    MockResources();
    dxgk.Size = sizeof(dxgk);
    dxgk.DeviceHandle = &mock_pdo;
    dxgk.DxgkCbMapMemory = MockMapRegisters;
    dxgk.DxgkCbUnmapMemory = MockUnmapRegisters;
    CHECK(ElishGetA650RegisterOps(&dxgk, &gpu0_resources.header, &ops) == STATUS_SUCCESS);
    CHECK(a650_gmu_fw_plan(gmu_fixture, gmu_fixture_bytes, &plan) == 0);

    mock_gmu_domain.cm3_reset = &parent[0x1e000 / 4];
    parent[0x2ec30 / 4] = 1u << 23;
    parent[0x2ec4c / 4] = 1;
    parent[0x1e340 / 4] = 0x80;
    CHECK(ops.read_gmu(&ops, &maps, A650_GMU_SPTPRAC_PWR_CLK_STATUS) == 0x80);
    CHECK(ops.read_gmu(&ops, &maps, A650_GMU_AO_GPU_CX_BUSY_STATUS) == (1u << 23));
    CHECK(ops.read_gmu(&ops, &maps, A650_GMU_AHB_FENCE_STATUS) == 1);
    CHECK(ops.read_gmu(&ops, NULL, A650_GMU_AHB_FENCE_STATUS) == UINT32_MAX);
    CHECK(ops.read_gmu(&ops, &maps, (A650GmuRegister)99) == UINT32_MAX);
    parent[0x1e000 / 4] = 4;
    CHECK(ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60005000, &powered, &plan) == STATUS_INVALID_DEVICE_STATE);
    gpu.boot_receipt = 2;
    CHECK(ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60005000, &powered, &plan) == STATUS_INVALID_DEVICE_STATE);
    CHECK(parent[0x1e000 / 4] == 4 && !mock_gmu_domain.active);
    gpu.boot_receipt = 1;
    parent[0x1e070 / 4] = 0x100;
    ElishA650GmuDomainOps wrong_domain = domain_ops;
    wrong_domain.stream_id = 4;
    wrong_domain.context_bank = 2;
    CHECK(ops.boot_cm3(&ops, &maps, &wrong_domain, 0x60001000, 0x60005000, &powered, &plan) == STATUS_INVALID_PARAMETER);
    CHECK(ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60004000, &powered, &plan) == STATUS_INVALID_PARAMETER);
    CHECK(ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60005000, &powered, NULL) == STATUS_INVALID_IMAGE_FORMAT);
    CHECK(parent[0x1e000 / 4] == 4 && parent[0x1e070 / 4] == 0x100);
    mock_gmu_domain.fail_map = 3;
    mock_gmu_domain.fail_unmap = TRUE;
    CHECK(ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60005000, &powered, &plan) == STATUS_IO_TIMEOUT);
    CHECK(powered.domain.count == 3 && mock_gmu_domain.active == 3 && !powered.domain.boot.hfi);
    CHECK(ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60005000, &powered, &plan) == STATUS_INVALID_DEVICE_STATE);
    mock_gmu_domain.fail_unmap = FALSE;
    CHECK(ops.stop_cm3(&ops, &maps, &powered.domain) == STATUS_SUCCESS && !powered.domain.count && !mock_gmu_domain.active);
    mock_gmu_domain.fail_map = 0;
    mock_gmu_domain.fail_sync = TRUE;
    CHECK(ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60005000, &powered, &plan) == STATUS_IO_TIMEOUT);
    CHECK(!powered.domain.count && !mock_gmu_domain.active && !powered.domain.boot.hfi);
    mock_gmu_domain.fail_sync = FALSE;
    mock_gmu_domain.sync_result = STATUS_TIMEOUT;
    NTSTATUS timed = ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60005000, &powered, &plan);
    printf("GMU sync=STATUS_TIMEOUT result=%08lx reset=%lu owners=%lu HFI=%u\n",
           (ULONG)timed, *mock_gmu_domain.cm3_reset, powered.domain.count, (unsigned)(powered.domain.boot.hfi != NULL));
    CHECK(timed == STATUS_IO_TIMEOUT && *mock_gmu_domain.cm3_reset == 1 && !powered.domain.count && !powered.domain.boot.hfi);
    mock_gmu_domain.sync_result = STATUS_SUCCESS;
    CHECK(ElishReleaseGmuDomain(NULL) == STATUS_INVALID_PARAMETER);
    CHECK(ElishPrepareGmuDomain(&domain_ops, 0x60001000, 0x60005000, NULL) == STATUS_INVALID_PARAMETER);
    CHECK(ops.boot_cm3(&ops, NULL, &domain_ops, 0x60001000, 0x60005000, &powered, &plan) == STATUS_DEVICE_CONFIGURATION_ERROR);
    for (ULONG step = 1; step <= 9; ++step) {
        gmu_icache[0] = 0xa5;
        gmu_dummy[0] = 0x5a;
        mock_gmu_domain.overlap_at = step <= 5 ? step + 1 : 0;
        mock_gmu_domain.bad_view = step > 5 ? step - 5 : 0;
        CHECK(ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60005000, &powered, &plan)
              == STATUS_DEVICE_CONFIGURATION_ERROR);
        CHECK(!powered.domain.count && !powered.domain.boot.hfi && !mock_gmu_domain.active && *mock_gmu_domain.cm3_reset == 1);
        CHECK(gmu_icache[0] == 0xa5 && gmu_dummy[0] == 0x5a);
    }
    mock_gmu_domain.bad_view = 0;
    puts("PASS: GMU rejects 7 overlapping, missing, misaligned or overflowing CPU views before zeroing");
    const NTSTATUS injected[] = {STATUS_TIMEOUT, STATUS_PENDING, STATUS_INSUFFICIENT_RESOURCES};
    const NTSTATUS expected[] = {STATUS_IO_TIMEOUT, STATUS_INVALID_DEVICE_STATE, STATUS_INSUFFICIENT_RESOURCES};
    for (ULONG kind = 0; kind < RTL_NUMBER_OF(injected); ++kind) {
        mock_gmu_domain.sync_result = injected[kind];
        CHECK(ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60005000, &powered, &plan) == expected[kind]);
        CHECK(!powered.domain.count && !powered.domain.boot.hfi && !mock_gmu_domain.active && *mock_gmu_domain.cm3_reset == 1);
        mock_gmu_domain.sync_result = STATUS_SUCCESS;
        for (ULONG step = 1; step <= 6; ++step) {
            mock_gmu_domain.map_at = step;
            mock_gmu_domain.map_result = injected[kind];
            gmu_icache[0] = 0x53;
            CHECK(ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60005000, &powered, &plan) == expected[kind]);
            CHECK(!powered.domain.count && !powered.domain.boot.hfi && !mock_gmu_domain.active &&
                  *mock_gmu_domain.cm3_reset == 1 && gmu_icache[0] == 0x53);
            mock_gmu_domain.map_at = 0;
            CHECK(ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60005000, &powered, &plan) == STATUS_SUCCESS);
            CHECK(powered.domain.count == 6 && powered.domain.boot.hfi && !*mock_gmu_domain.cm3_reset);
            mock_gmu_domain.unmap_at = step;
            mock_gmu_domain.unmap_result = injected[kind];
            CHECK(ops.stop_cm3(&ops, &maps, &powered.domain) == expected[kind]);
            CHECK(powered.domain.count == step && mock_gmu_domain.active == step && powered.domain.owner[step-1] &&
                  !powered.domain.boot.icache[0] && !powered.domain.boot.hfi && *mock_gmu_domain.cm3_reset == 1);
            CHECK(ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60005000, &powered, &plan)
                  == STATUS_INVALID_DEVICE_STATE);
            mock_gmu_domain.unmap_at = 0;
            CHECK(ops.stop_cm3(&ops, &maps, &powered.domain) == STATUS_SUCCESS && !powered.domain.count && !mock_gmu_domain.active);
            CHECK(ops.stop_cm3(&ops, &maps, &powered.domain) == STATUS_SUCCESS);
        }
    }
    puts("PASS: GMU 18 map, 3 sync, 18 unmap failures; reverse ownership retained across Stop and restart blocked");
    parent[0x1e070 / 4] = 0x100;
    A650GmuFirmwarePlan invalid_plan = plan;
    invalid_plan.payload_count = A650_GMU_FW_MAX_BLOCKS + 1u;
    CHECK(ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60005000, &powered, &invalid_plan) == STATUS_INVALID_IMAGE_FORMAT);
    CHECK(!powered.domain.count && !mock_gmu_domain.active && parent[0x1e000 / 4] == 1 && parent[0x1e070 / 4] == 0x100);
    invalid_plan = plan;
    CHECK(plan.payload_count == 7 && plan.payloads[4].region == A650_GMU_FW_ICACHE);
    invalid_plan.payloads[4].offset = 0x8000;
    /* Parent aperture starts at GPU+0x60000, ITCM at GPU+0x6d000. */
    parent[0xd000 / 4] = 0x4567;
    CHECK(ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60005000, &powered, &invalid_plan) == STATUS_INVALID_IMAGE_FORMAT);
    CHECK(!powered.domain.count && !mock_gmu_domain.active && parent[0xd000 / 4] == 0x4567);
    invalid_plan.payloads[4].offset = 0x7ffc;
    CHECK(ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60005000, &powered, &invalid_plan) == STATUS_INVALID_IMAGE_FORMAT);
    CHECK(!powered.domain.count && !mock_gmu_domain.active && parent[0xd000 / 4] == 0x4567);
    invalid_plan = plan;
    invalid_plan.reservations[3].bytes -= 0x1000;
    CHECK(ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60005000, &powered, &invalid_plan) == STATUS_INVALID_IMAGE_FORMAT);
    CHECK(!powered.domain.count && !mock_gmu_domain.active && parent[0xd000 / 4] == 0x4567);
    memset(gmu_cache1, 0xcc, sizeof(gmu_cache1));
    C_ASSERT(sizeof(gmu_log) == 0x4000);
    CHECK(ElishValidateGmuBootIovas(0x60005000, 0x60001000));
    CHECK(!ElishValidateGmuBootIovas(0x60004000, 0x60001000));
    CHECK(!ElishValidateGmuBootIovas(0x60001000, 0x60004000));
    CHECK(ElishValidateGmuBootIovas(0x60001000, 0x7fffc000));
    CHECK(!ElishValidateGmuBootIovas(0x60001000, 0x7fffd000));
    CHECK(!ElishValidateGmuBootIovas(0x60001000, 0x60005003));
    gmu_dummy[0] = gmu_log[0] = gmu_log[sizeof(gmu_log)-1] = 0xff;
    CHECK(ops.boot_cm3(&ops, &maps, &domain_ops, 0x60001000, 0x60005000, &powered, &plan) == STATUS_SUCCESS);
    CHECK(powered.domain.boot.hfi == hfi && powered.domain.boot.icache[0] == gmu_icache && mock_gmu_domain.active == 6);
    CHECK(!memcmp(&parent[0xd000 / 4],plan.image+plan.payloads[0].image_offset,0xc0));
    CHECK(!memcmp(gmu_icache,plan.image+plan.payloads[3].image_offset,0x55d0));
    CHECK(!memcmp(gmu_cache2,plan.image+plan.payloads[4].image_offset,0x398));
    CHECK(!gmu_cache1[0] && !gmu_cache1[sizeof(gmu_cache1)-1]);
    puts("PASS: 144 KiB ICACHE, two payloads and zero reserve, gap and altered reservation refused");
    CHECK(parent[0x1e000 / 4] == 0 && parent[0x1e004 / 4] == 2 && !parent[0x1e070 / 4] &&
          parent[0x1e0b4 / 4] == 0x4052 && parent[0x1e400 / 4] == 0x60005003 &&
          !parent[0x1e404 / 4] && parent[0x1e610 / 4] == 1 &&
          parent[0x1e614 / 4] == powered.domain.boot.hfi_iova);
    CHECK(!gmu_log[sizeof(gmu_log)-1] && powered.domain.boot.log_iova == 0x60005000);
    puts("PASS GMU log: 16 KiB, both overlap directions, upper bound, zero tail, encoded VA 60005003");
#ifdef ELISH_DUAL_HFI
    CHECK(!hfi[0] && hfi[1]==30 && hfi[2]==6 && hfi[3]==12 && hfi[4]==2 && hfi[5]==2);
    CHECK(hfi[7]==0x60002000 && hfi[19]==0x60003000 && !hfi[30]);
    CHECK(hfi[8]==0xa00 && hfi[20]==0xa01 && hfi[14]==1 && hfi[26]==1);
#else
    CHECK(hfi[0] == 0x20 && hfi[1] == 42 && hfi[2] == 6 && hfi[3] == 12 && hfi[4] == 3 && hfi[5] == 3);
    CHECK(hfi[7] == 0x600010b0 && hfi[19] == 0x600020b0 && hfi[31] == 0x600030b0);
    CHECK(hfi[8] == 0x100 && hfi[20] == 0x101 && hfi[32] == 0x102 && hfi[9] == 1024);
#endif
    CHECK(ops.start_hfi(&maps) == STATUS_SUCCESS && parent[0x1e618 / 4] == 1);
    hfi[16] = 4;
    hfi[17] = 1020;
    const ULONG command[] = {0x0010050a, 1, 2, 3, 4};
    CHECK(ops.send_hfi(&maps, hfi, command, 5) == STATUS_BUFFER_TOO_SMALL && !parent[0x1e650 / 4]);
    hfi[16] = 8;
    CHECK(ops.send_hfi(&maps, hfi, command, 5) == STATUS_SUCCESS && parent[0x1e650 / 4] == 1);
    CHECK(hfi[17] == 4 && hfi[MOCK_CMD+1020] == command[0] && hfi[MOCK_CMD] == 4 && hfi[MOCK_CMD+1] == 0xfafafafa);

    hfi[28] = 1020;
    hfi[29] = 0;
    hfi[MOCK_ACK+1020] = 0x0005057e;
    hfi[MOCK_ACK+1021] = command[0];
    hfi[MOCK_ACK+1022] = 0;
    hfi[MOCK_ACK+1023] = 3;
    hfi[MOCK_ACK] = 4;
    ULONG reply[5], count;
    CHECK(ops.receive_hfi(hfi, reply, 5, &count) == STATUS_DATA_ERROR && hfi[28] == 1020 && !count);
    hfi[29] = 4;
    CHECK(ops.receive_hfi(hfi, reply, 4, &count) == STATUS_BUFFER_TOO_SMALL && hfi[28] == 1020 && !count);
    CHECK(ops.receive_hfi(hfi, reply, 5, &count) == STATUS_SUCCESS &&
          count == 5 && hfi[28] == 4 && reply[1] == command[0] && reply[4] == 4);
    CHECK(ops.receive_hfi(hfi, reply, 5, &count) == STATUS_SUCCESS && !count);
    const ElishA650RegisterMaps unavailable_maps = {0};
    CHECK(ops.stop_cm3(&ops, &unavailable_maps, &powered.domain) == STATUS_DEVICE_CONFIGURATION_ERROR && powered.domain.count == 6);
    CHECK(ops.stop_cm3(&ops, &maps, &powered.domain) == STATUS_SUCCESS && parent[0x1e000 / 4] == 1);
    CHECK(!powered.domain.count && !mock_gmu_domain.active);
    CHECK(!powered.domain.boot.icache[0] && !powered.domain.boot.hfi);
    puts("PASS: GMU domain publishes six synchronized regions, unwinds in reverse and retries retained mappings");
    puts("PASS: GMU rejects the wrong stream/context bank and retains DMA mappings until reset is confirmed");
    puts("PASS: CM3 boot validates GMU IOVA, holds reset on upload failure and programs HFI/log before release");
    puts("PASS: HFI table geometry, bounded command padding and wrapped ACK, no doorbell on full queue");
    return 0;
}

static uint8_t sqe_fixture[ELISH_SQE_IMAGE_BYTES];
static int TestSqeStage(const char *path)
{
    static uint8_t image[ELISH_SQE_IMAGE_BYTES + 1];
    static uint8_t dma[ELISH_SQE_DMA_BYTES + 1];
    static ULONG gpu[0x40000 / sizeof(ULONG)];
    FILE *file;
    CHECK(fopen_s(&file, path, "rb") == 0 && file);
    const SIZE_T bytes = fread(image, 1, sizeof(image), file);
    const int complete = feof(file) && !ferror(file);
    fclose(file);
    CHECK(complete && bytes == ELISH_SQE_IMAGE_BYTES);
    memcpy(sqe_fixture, image, bytes);

    DXGKRNL_INTERFACE dxgk = {0};
    ElishA650RegisterOps ops;
    const ElishA650RegisterMaps maps = {gpu, NULL};
    const uint64_t address = UINT64_C(0x8000001000);
    MockResources();
    dxgk.Size = sizeof(dxgk);
    dxgk.DeviceHandle = &mock_pdo;
    dxgk.DxgkCbMapMemory = MockMapRegisters;
    dxgk.DxgkCbUnmapMemory = MockUnmapRegisters;
    CHECK(ElishGetA650RegisterOps(&dxgk, &gpu0_resources.header, &ops) == STATUS_SUCCESS);
    gpu[0x808] = 3;
    memset(dma, 0xab, sizeof(dma));
    CHECK(ops.stage_sqe(&ops, &maps, dma, sizeof(dma), address + 1, image, bytes) ==
          STATUS_DEVICE_CONFIGURATION_ERROR);
    CHECK(ops.stage_sqe(&ops, &maps, dma, sizeof(dma), address, image, bytes - 1) ==
          STATUS_INVALID_IMAGE_FORMAT);
    CHECK(dma[0] == 0xab && !gpu[0x830] && !gpu[0x831]);
    CHECK(ops.stage_sqe(&ops, &maps, dma, sizeof(dma), address, image, bytes) == STATUS_SUCCESS);
    CHECK(gpu[0x830] == 0x1000 && gpu[0x831] == 0x80 && gpu[0x808] == 3);
    CHECK(!memcmp(dma, image + sizeof(ULONG), bytes - sizeof(ULONG)));
    for (size_t i = bytes - sizeof(ULONG); i < ELISH_SQE_DMA_BYTES; ++i)
        CHECK(!dma[i]);
    CHECK(dma[ELISH_SQE_DMA_BYTES] == 0xab);
    puts("PASS: SQE payload strips the container word, clears mapped padding and programs both base registers with CP halted");
    return 0;
}

static int TestWindowsIo(const char *sqe_path)
{
    ElishA650Resources resources;
    ElishA650DmaOps ops;
    ElishBootDma dma = {0};
    DXGKRNL_INTERFACE dxgk = {0};
    DXGK_DEVICE_INFO info = {0};
    A650HardwarePort port = {0};
    ElishA650DriverFirmware fw_owner = {0};

    CHECK(TestCpInterrupt() == 0);
    CHECK(TestAssignedGfx() == 0);
    CHECK(TestGfxInterruptCandidate() == 0);
    CHECK(TestRegisterMaps() == 0);
    CHECK(TestCm3Boot() == 0);
    CHECK(TestSqeStage(sqe_path) == 0);
    MockResources();
    info.PhysicalDeviceObject = &mock_pdo;
    info.TranslatedResourceList = &gpu0_resources.header;
    CHECK(ElishFindA650Resources(info.TranslatedResourceList, &resources) == STATUS_SUCCESS);
    CHECK(resources.gpu_base.QuadPart == 0x03d00000 && resources.gpu_length == 0x40000 &&
          resources.gmu_base.QuadPart == 0x03d6a000 && resources.gmu_length == 0x30000 &&
          resources.interrupt_count == 2);
    ULONG gmu_offset = 0;
    CHECK(ElishA650GmuOffset(&resources, A650_GMU_DTCM_FW_VERSION, &gmu_offset) == STATUS_SUCCESS && gmu_offset == 0xafe0);
    CHECK(ElishA650GmuOffset(&resources, A650_GMU_CM3_FW_INIT_RESULT, &gmu_offset) == STATUS_SUCCESS && gmu_offset == 0x14070);
    CHECK(ElishA650GmuOffset(&resources, A650_GMU_HFI_CTRL_STATUS, &gmu_offset) == STATUS_SUCCESS && gmu_offset == 0x14600);
    CHECK(ElishA650GmuOffset(&resources, (A650GmuRegister)6, &gmu_offset) == STATUS_INVALID_PARAMETER);
    resources.gmu_length = 0x14344;
    CHECK(ElishA650GmuOffset(&resources, A650_GMU_SPTPRAC_PWR_CLK_STATUS, &gmu_offset) == STATUS_SUCCESS &&
          gmu_offset == 0x14340);
    --resources.gmu_length;
    CHECK(ElishA650GmuOffset(&resources, A650_GMU_SPTPRAC_PWR_CLK_STATUS, &gmu_offset) == STATUS_DEVICE_CONFIGURATION_ERROR);
    resources.gmu_length = 0x24c4f;
    CHECK(ElishA650GmuOffset(&resources, A650_GMU_AHB_FENCE_STATUS, &gmu_offset) == STATUS_DEVICE_CONFIGURATION_ERROR);
    resources.gmu_length = 0x14603;
    CHECK(ElishA650GmuOffset(&resources, A650_GMU_HFI_CTRL_STATUS, &gmu_offset) == STATUS_DEVICE_CONFIGURATION_ERROR);
    CM_PARTIAL_RESOURCE_DESCRIPTOR *entry = gpu0_resources.header.List[0].PartialResourceList.PartialDescriptors;
    entry[2].u.Memory.Start.QuadPart = 0x02c60000;
    CHECK(ElishFindA650Resources(info.TranslatedResourceList, &resources) == STATUS_DEVICE_CONFIGURATION_ERROR);
    entry[2].u.Memory.Start.QuadPart = 0x03d60000;
    entry[2].u.Memory.Length = 0x10000;
    CHECK(ElishFindA650Resources(info.TranslatedResourceList, &resources) == STATUS_DEVICE_CONFIGURATION_ERROR);
    entry[2].u.Memory.Length = 0x3f000;
    entry[4] = entry[3];
    CHECK(ElishFindA650Resources(info.TranslatedResourceList, &resources) == STATUS_DEVICE_CONFIGURATION_ERROR);
    MockResources();
    entry[1].Flags = CM_RESOURCE_INTERRUPT_MESSAGE;
    entry[4].Flags = CM_RESOURCE_INTERRUPT_LATCHED;
    CHECK(ElishFindA650Resources(info.TranslatedResourceList, &resources) == STATUS_DEVICE_CONFIGURATION_ERROR);
    entry[1].Flags = 0;
    entry[4].Flags = 0;

    CHECK(ElishGetA650DmaOps(&dxgk, &ops) == STATUS_NOT_SUPPORTED && !ops.allocate_boot);
    MockConfigureDma(&dxgk);
    dxgk.Version = DXGKDDI_INTERFACE_VERSION_WDDM2_0;
    CHECK(ElishGetA650DmaOps(&dxgk, &ops) == STATUS_NOT_SUPPORTED && !ops.allocate_boot);
    MockConfigureDma(&dxgk);
    dxgk.Size = FIELD_OFFSET(DXGKRNL_INTERFACE, DxgkCbFreeAdl);
    CHECK(ElishGetA650DmaOps(&dxgk, &ops) == STATUS_NOT_SUPPORTED && !ops.allocate_boot);
    MockConfigureDma(&dxgk);
    CHECK(ElishGetA650DmaOps(&dxgk, &ops) == STATUS_SUCCESS);
    dxgk.DxgkCbMapMemory = MockMapRegisters;
    dxgk.DxgkCbUnmapMemory = MockUnmapRegisters;
    const unsigned maps_before_preflight = register_maps;
    CHECK(RealAcquireA650Port(NULL, &info, NULL, &dxgk, &port, &fw_owner) == STATUS_DEVICE_CONFIGURATION_ERROR && !dma_step && !port.start);
    MockGpu0Resources(&gpu0_resources);
    mock_driver_firmware_status = STATUS_INVALID_IMAGE_FORMAT;
    CHECK(RealAcquireA650Port(NULL, &info, NULL, &dxgk, &port, &fw_owner) == STATUS_INVALID_IMAGE_FORMAT && !dma_step && !port.start);
    mock_driver_firmware_status = STATUS_SUCCESS;
    CHECK(!pep_calls);
    mock_smmu_probe_status = STATUS_NO_SUCH_DEVICE;
    CHECK(RealAcquireA650Port(NULL, &info, NULL, &dxgk, &port, &fw_owner) == STATUS_NO_SUCH_DEVICE && !dma_step && !port.start);
    mock_smmu_probe_status = STATUS_SUCCESS;
    pep_mode = 3;
    CHECK(RealAcquireA650Port(NULL, &info, NULL, &dxgk, &port, &fw_owner) == STATUS_NOT_SUPPORTED && !dma_step && !port.start);
    CHECK(pep_calls == 4 && pep_frees == 2 && !bad_pep_probe);
    for (pep_mode = 0; pep_mode <= 4; ++pep_mode) {
        for (ULONG i = 0; i < RTL_NUMBER_OF(pep_candidates); ++i) {
            ULONG count = MAXULONG;
            NTSTATUS expected = pep_mode == 3 ? STATUS_INSUFFICIENT_RESOURCES :
                                pep_mode == 4 ? STATUS_NO_SUCH_DEVICE : STATUS_SUCCESS;
            CHECK(CountPepLinks(&pep_candidates[i], &count) == expected);
            CHECK(count == (pep_mode < 3 ? pep_mode : 0));
        }
    }
    pep_mode = 1;
    CHECK(pep_calls == 14 && pep_frees == 8 && !bad_pep_probe);
    puts("PASS: both PEP classes, 0/1/2 links, null and error, lists freed, SMMU result preserved");
    CHECK(mock_fw_acquires == 3 && mock_fw_releases == 2 && !mock_fw_live);
    CHECK(register_maps == maps_before_preflight);
    puts("PASS: translated GPU/GMU windows checked, old/short/duplicate ranges rejected, native hardware still gated");

    for (unsigned step = 1; step <= 3; ++step) {
        dma_fail_step = step;
        dma_release_mask = 0;
        CHECK(ops.allocate_boot(&ops, &dma) == STATUS_INSUFFICIENT_RESOURCES);
        CHECK(!dma_step && !dma.physical_object && !bad_dma_cleanup &&
              dma_release_mask == ((1u << (step - 1)) - 1u));
    }
    dma_fail_step = 0;
    bad_adl = TRUE;
    dma_release_mask = 0;
    CHECK(ops.allocate_boot(&ops, &dma) == STATUS_DEVICE_CONFIGURATION_ERROR);
    CHECK(!dma_step && dma_release_mask == 7 && !dma.physical_object && !bad_dma_cleanup);
    bad_adl = FALSE;

    CHECK(ops.allocate_boot(&ops, &dma) == STATUS_SUCCESS);
    CHECK(dma.ring_cpu == (uint32_t *)(boot_storage + PAGE_SIZE) &&
          dma.fence_cpu == (uint32_t *)(boot_storage + PAGE_SIZE + ELISH_RING_BYTES) &&
          dma.ring_logical == MOCK_RING_VA && dma.fence_logical == MOCK_FENCE_VA);
    CHECK(boot_storage[PAGE_SIZE - 1] == 0xCC && dma.ring_cpu[0] == 0 && *dma.fence_cpu == 0);
    CHECK(ops.allocate_boot(&ops, &dma) == STATUS_INVALID_DEVICE_STATE);
    dma_release_mask = 0;
    ops.release_boot(&ops, &dma);
    CHECK(!dma_step && dma_release_mask == 7 && !dma.physical_object && !bad_dma_cleanup);
    puts("PASS: Dxgkrnl DMA allocation -> CPU mapping + ADL addresses; failure rollback and release");
    return 0;
}
