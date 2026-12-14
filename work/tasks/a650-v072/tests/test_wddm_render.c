#include <stdio.h>
#include <stdlib.h>
#include "../src/a650_render_platform.h"
#include "../src/a650_driver_firmware.h"
#include "../src/a650_smmu_identity.h"

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #x); return 1; } } while (0)
#define WIDTH 32u
#define HEIGHT 32u
#define MOCK_DRAW_TRIANGLE UINT32_C(0x454c4953)
#define MOCK_COLOR UINT32_C(0xff38d8f8)
#define EXPECTED_IB_HEADER UINT32_C(0x70bf8003)
#define MOCK_IB_LOGICAL_PAGE UINT64_C(0x30004)

typedef struct Vertex { int x, y; } Vertex;
typedef struct MockCommand {
    uint32_t opcode;
    uint32_t vertex_count;
    uint64_t vertices;
    uint64_t target;
} MockCommand;

typedef struct MockEngine {
    A650Map mappings[4];
    uint64_t ib;
    uint64_t pending;
    uint64_t completed;
    uint64_t dummy;
    BOOLEAN reject_kick;
    BOOLEAN reject_map;
    BOOLEAN reject_close;
    unsigned kicks;
    unsigned closes;
} MockEngine;

static MockEngine simple_engine;
static DEVICE_OBJECT mock_pdo, foreign_pdo;
static DEVICE_OBJECT *reported_pdo = &mock_pdo;
static DRIVER_INITIALIZATION_DATA callbacks;
static BOOLEAN open_mock;
static NTSTATUS registration_status;
static unsigned allocs, frees;

#define DbgPrintEx(component, level, ...) ((ULONG)printf(__VA_ARGS__))

__declspec(align(A650_PAGE_BYTES)) static uint32_t color[WIDTH * HEIGHT];
__declspec(align(A650_PAGE_BYTES)) static uint8_t vertex_page[A650_PAGE_BYTES];
__declspec(align(A650_PAGE_BYTES)) static uint8_t command_pages[A650_PAGE_BYTES * 2];

static int MockMap(void *context, const A650Map *map)
{
    MockEngine *gpu = context;
    if (gpu->reject_map)
        return -1;
    for (size_t i = 0; i < ARRAYSIZE(gpu->mappings); ++i) {
        if (!gpu->mappings[i].bytes) {
            gpu->mappings[i] = *map;
            return 0;
        }
    }
    return -1;
}

static int MockUnmap(void *context, const A650Map *map, uint64_t dummy)
{
    MockEngine *gpu = context;
    for (size_t i = 0; i < ARRAYSIZE(gpu->mappings); ++i) {
        if (gpu->mappings[i].va == map->va && gpu->mappings[i].bytes == map->bytes) {
            RtlZeroMemory(&gpu->mappings[i], sizeof(gpu->mappings[i]));
            gpu->dummy = dummy;
            return 0;
        }
    }
    return -1;
}

static void *MockResolve(const MockEngine *gpu, uint64_t va, size_t bytes)
{
    for (size_t i = 0; i < ARRAYSIZE(gpu->mappings); ++i) {
        const A650Map *map = &gpu->mappings[i];
        if (map->bytes >= bytes && va >= map->va && va - map->va <= map->bytes - bytes) {
            if (map->logical)
                return map->logical_base == MOCK_IB_LOGICAL_PAGE * A650_PAGE_BYTES &&
                       map->bytes == A650_PAGE_BYTES ? command_pages + A650_PAGE_BYTES + (size_t)(va - map->va) : NULL;
            const MDL *mdl = map->pages;
            return (uint8_t *)MmGetMdlVirtualAddress(mdl) + (size_t)map->page_offset * A650_PAGE_BYTES + (size_t)(va - map->va);
        }
    }
    return NULL;
}

static int MockKick(void *context, const A6xxRing *ring, uint64_t sequence, uint32_t submission_id)
{
    MockEngine *gpu = context;
    UNREFERENCED_PARAMETER(submission_id);
    if (gpu->reject_kick || gpu->pending || ring->used_words != 4)
        return -1;

    uint32_t packet[4];
    for (size_t i = 0; i < ARRAYSIZE(packet); ++i)
        packet[i] = ring->words[(ring->read_pos + i) % ring->capacity];
    const uint64_t address = ((uint64_t)packet[2] << 32) | packet[1];
    if (packet[0] != EXPECTED_IB_HEADER || packet[3] != sizeof(MockCommand) / sizeof(uint32_t) ||
        !MockResolve(gpu, address, sizeof(MockCommand)))
        return -1;

    gpu->ib = address;
    gpu->pending = sequence;
    ++gpu->kicks;
    return 0;
}

static int MockCompleted(void *context, uint64_t *sequence)
{
    const MockEngine *gpu = context;
    *sequence = gpu->completed;
    return 0;
}

static int MockClose(void *context)
{
    MockEngine *gpu = context;
    if (gpu->reject_close)
        return -1;
    RtlZeroMemory(gpu->mappings, sizeof(gpu->mappings));
    gpu->pending = 0;
    gpu->completed = 0;
    ++gpu->closes;
    return 0;
}

static int Edge(Vertex a, Vertex b, Vertex point)
{
    return (b.x - a.x) * (point.y - a.y) - (b.y - a.y) * (point.x - a.x);
}

static int MockExecute(MockEngine *gpu)
{
    const MockCommand *cmd = MockResolve(gpu, gpu->ib, sizeof(*cmd));
    CHECK(gpu->pending && cmd && cmd->opcode == MOCK_DRAW_TRIANGLE && cmd->vertex_count == 3);
    const Vertex *vertices = MockResolve(gpu, cmd->vertices, sizeof(Vertex) * 3);
    uint32_t *target = MockResolve(gpu, cmd->target, sizeof(color));
    CHECK(vertices && target);

    for (int y = 0; y < (int)HEIGHT; ++y) {
        for (int x = 0; x < (int)WIDTH; ++x) {
            const Vertex pixel = {x, y};
            if (Edge(vertices[0], vertices[1], pixel) >= 0 &&
                Edge(vertices[1], vertices[2], pixel) >= 0 &&
                Edge(vertices[2], vertices[0], pixel) >= 0)
                target[(unsigned)y * WIDTH + (unsigned)x] = MOCK_COLOR;
        }
    }
    gpu->completed = gpu->pending;
    gpu->pending = 0;
    return 0;
}

static void *MockAllocate(POOL_FLAGS flags, SIZE_T bytes, ULONG tag)
{
    UNREFERENCED_PARAMETER(flags);
    UNREFERENCED_PARAMETER(tag);
    void *result = calloc(1, bytes);
    if (result)
        ++allocs;
    return result;
}

static void MockFree(void *memory, ULONG tag)
{
    UNREFERENCED_PARAMETER(tag);
    ++frees;
    free(memory);
}

static NTSTATUS MockRegister(PDRIVER_OBJECT driver, PUNICODE_STRING registry,
                             PDRIVER_INITIALIZATION_DATA init)
{
    UNREFERENCED_PARAMETER(driver);
    UNREFERENCED_PARAMETER(registry);
    callbacks = *init;
    return registration_status;
}

static unsigned info_calls;
static NTSTATUS APIENTRY MockDeviceInfo(HANDLE device, PDXGK_DEVICE_INFO info)
{
    ++info_calls;
    if (device != &mock_pdo)
        return STATUS_INVALID_HANDLE;
    info->PhysicalDeviceObject = reported_pdo;
    return STATUS_SUCCESS;
}

static void MockMutex(PFAST_MUTEX mutex)
{
    UNREFERENCED_PARAMETER(mutex);
}

static void MockCriticalRegion(void)
{
}

static const A650HardwarePort *mock_hardware_port;
static NTSTATUS mock_driver_firmware_status = STATUS_SUCCESS;
static NTSTATUS mock_smmu_probe_status = STATUS_SUCCESS;

static unsigned mock_fw_acquires, mock_fw_releases, mock_fw_live;
NTSTATUS ElishAcquireDriverFirmware(PDRIVER_OBJECT driver, ElishA650DriverFirmware *firmware)
{
    UNREFERENCED_PARAMETER(driver);
    ++mock_fw_acquires;
    if (NT_SUCCESS(mock_driver_firmware_status)) {
        ++mock_fw_live;
        firmware->gmu_image = (uint8_t *)&mock_fw_live;
    }
    return mock_driver_firmware_status;
}

void ElishReleaseDriverFirmware(ElishA650DriverFirmware *firmware)
{
    if (firmware->gmu_image) {
        --mock_fw_live;
        ++mock_fw_releases;
        *firmware = (ElishA650DriverFirmware){0};
    }
}

NTSTATUS ElishProbeGpuSmmuInterface(void)
{
    return mock_smmu_probe_status;
}

#define ElishAcquireA650Port RealAcquireA650Port
#include "../src/a650_resource.c"
#undef ElishAcquireA650Port

NTSTATUS ElishAcquireA650Port(PDRIVER_OBJECT driver, const DXGK_DEVICE_INFO *info,
                             const DXGKRNL_INTERFACE *dxgk, A650HardwarePort *port,
                             ElishA650DriverFirmware *owner)
{
    if (!mock_hardware_port)
        return RealAcquireA650Port(driver, info, dxgk, port, owner);
    if (info->PhysicalDeviceObject != &mock_pdo)
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    if (mock_fw_live || !NT_SUCCESS(ElishAcquireDriverFirmware(driver, owner)))
        return STATUS_INVALID_DEVICE_STATE;
    *port = *mock_hardware_port;
    owner->gmu_image = (uint8_t *)port->gmu_image;
    return STATUS_SUCCESS;
}

#define ElishOpenRenderPlatform NativeOpenRenderPlatform
#include "../src/a650_render_platform.c"
#undef ElishOpenRenderPlatform

NTSTATUS ElishOpenRenderPlatform(PDRIVER_OBJECT driver, const DXGK_DEVICE_INFO *info,
                                const DXGKRNL_INTERFACE *dxgk, A650Engine *hw_engine,
                                A650RenderBackend *backend, ElishA650DriverFirmware *owner)
{
    if (!open_mock)
        return NativeOpenRenderPlatform(driver, info, dxgk, hw_engine, backend, owner);
    const A650RenderBackend ops = {&simple_engine, MockMap, MockUnmap, MockKick, MockCompleted, MockClose, NULL, NULL, NULL};
    *backend = ops;
    return STATUS_SUCCESS;
}

#undef ExInitializeFastMutex
#define ExInitializeFastMutex MockMutex
#define ExAcquireFastMutexUnsafe MockMutex
#define ExReleaseFastMutexUnsafe MockMutex
#define KeEnterCriticalRegion MockCriticalRegion
#define KeLeaveCriticalRegion MockCriticalRegion
#define KeFlushQueuedDpcs MockCriticalRegion
#define ExAllocatePool2 MockAllocate
#define ExFreePoolWithTag MockFree
#define DxgkInitialize MockRegister
#include "../src/wddm_render.c"

static NTSTATUS MapPages(PVOID adapter, PMDL mdl, SIZE_T offset, ULONG mdl_offset)
{
    DXGKARG_BUILDPAGINGBUFFER args = {0};
    args.Operation = DXGK_OPERATION_MAP_APERTURE_SEGMENT;
    args.MapApertureSegment.SegmentId = A650_APERTURE_SEGMENT;
    args.MapApertureSegment.OffsetInPages = offset;
    args.MapApertureSegment.NumberOfPages = 1;
    args.MapApertureSegment.MdlOffset = mdl_offset;
    args.MapApertureSegment.pMdl = mdl;
    args.MapApertureSegment.Flags.CacheCoherent = TRUE;
    return callbacks.DxgkDdiBuildPagingBuffer(adapter, &args);
}

static uint8_t gmu_fixture[A650_GMU_FW_MAX_BYTES];
static size_t gmu_fixture_bytes;

static int TestGmuFirmware(const char *path)
{
    FILE *file;
    CHECK(fopen_s(&file, path, "rb") == 0 && file);
    gmu_fixture_bytes = fread(gmu_fixture, 1, sizeof(gmu_fixture), file);
    const int complete = feof(file) && !ferror(file);
    fclose(file);
    CHECK(complete && gmu_fixture_bytes == 41548);

    A650GmuFirmwarePlan plan;
    CHECK(a650_gmu_fw_plan(gmu_fixture, gmu_fixture_bytes, &plan) == 0);
    CHECK(plan.image == gmu_fixture && plan.payload_count == 7 && plan.reservation_count == 9);
    CHECK(plan.payloads[0].region == A650_GMU_FW_ITCM && plan.payloads[0].offset == 0 &&
          plan.payloads[0].image_offset == 0xa0 && plan.payloads[0].bytes == 0xc0);
    CHECK(plan.payloads[6].region == A650_GMU_FW_DTCM && plan.payloads[6].offset == 0x3fdc &&
          plan.payloads[6].bytes == 0x18);
    CHECK(a650_gmu_fw_plan(gmu_fixture, gmu_fixture_bytes - 1, &plan) != 0 &&
          !plan.image && !plan.payload_count && !plan.reservation_count);
    const uint8_t old_size = gmu_fixture[0x94];
    gmu_fixture[0x94] = 0xc1;
    const int malformed = a650_gmu_fw_plan(gmu_fixture, gmu_fixture_bytes, &plan);
    gmu_fixture[0x94] = old_size;
    CHECK(malformed != 0 && !plan.image && !plan.payload_count);
    puts("PASS: verified A650 GMU fixture yields 7 bounded payloads and 9 reservations");
    return 0;
}

#include "mock_a650_windows_io.h"
#include "mock_a650_hardware.h"

int main(int argc, char **argv)
{
    DRIVER_OBJECT driver = {0};
    UNICODE_STRING registry = {0};
    DXGKRNL_INTERFACE dxgk = {0};
    DXGK_START_INFO start = {0};
    PVOID adapter = NULL;
    ULONG sources = 9, children = 9;
    CHECK(argc == 4 && TestGmuFirmware(argv[1]) == 0);
    CHECK(LoadHfiCapture(argv[3]) == 0);
    WCHAR instance[] = L"acpi\\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002\\1";
    CHECK(ElishIsGpuSmmuInstance(instance, sizeof(instance)));
    CHECK(!ElishIsGpuSmmuInstance(instance, sizeof(instance) - sizeof(WCHAR)));
    instance[RTL_NUMBER_OF(instance) - 2] = L'0';
    CHECK(!ElishIsGpuSmmuInstance(instance, sizeof(instance)));
    puts("PASS: MMU1 GPU identity accepted, truncated and MMU0 instance rejected");

    registration_status = STATUS_REVISION_MISMATCH;
    CHECK(DriverEntry(&driver, &registry) == STATUS_REVISION_MISMATCH);
    registration_status = STATUS_SUCCESS;
    CHECK(DriverEntry(&driver, &registry) == STATUS_SUCCESS);
    CHECK(callbacks.Version == DXGKDDI_INTERFACE_VERSION_WDDM2_9);
    CHECK(callbacks.DxgkDdiBuildPagingBuffer && callbacks.DxgkDdiSubmitCommandVirtual && callbacks.DxgkDdiQueryCurrentFence);
    CHECK(!callbacks.DxgkDdiPresent && !callbacks.DxgkDdiCommitVidPn);
    CHECK(callbacks.DxgkDdiAddDevice(&mock_pdo, &adapter) == STATUS_SUCCESS && adapter);
    DXGK_WDDMDEVICECAPSIN input = {DXGKDDI_INTERFACE_VERSION_WDDM2_0};
    DXGK_WDDMDEVICECAPS output = {0};
    DXGKARG_QUERYADAPTERINFO query = {0};
    query.Type = DXGKQAITYPE_WDDMDEVICECAPS;
    query.pInputData = &input;
    query.InputDataSize = sizeof(input);
    query.pOutputData = &output;
    query.OutputDataSize = sizeof(output);
    CHECK(callbacks.DxgkDdiQueryAdapterInfo);
    CHECK(callbacks.DxgkDdiQueryAdapterInfo(adapter, &query) == STATUS_REVISION_MISMATCH);
    input.DxgkrnlInterfaceVersion = DXGKDDI_INTERFACE_VERSION_WDDM2_9;
    --query.InputDataSize;
    CHECK(callbacks.DxgkDdiQueryAdapterInfo(adapter, &query) == STATUS_INVALID_PARAMETER);
    ++query.InputDataSize;
    --query.OutputDataSize;
    CHECK(callbacks.DxgkDdiQueryAdapterInfo(adapter, &query) == STATUS_INVALID_PARAMETER);
    ++query.OutputDataSize;
    query.Type = DXGKQAITYPE_DRIVERCAPS;
    CHECK(callbacks.DxgkDdiQueryAdapterInfo(adapter, &query) == STATUS_NOT_SUPPORTED);
    CHECK(output.WDDMVersion == 0);
    query.Type = DXGKQAITYPE_WDDMDEVICECAPS;
    CHECK(callbacks.DxgkDdiQueryAdapterInfo(adapter, &query) == STATUS_SUCCESS);
    CHECK(output.WDDMVersion == DXGKDDI_WDDMv2_9);
    puts("PASS: WDDMDEVICECAPS before StartDevice; no unimplemented driver caps");

    dxgk.DeviceHandle = &mock_pdo;
    dxgk.DxgkCbGetDeviceInformation = MockDeviceInfo;
    dxgk.Version = callbacks.Version;
    dxgk.Size = FIELD_OFFSET(DXGKRNL_INTERFACE, DxgkCbFreeAdl);
    CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_NOT_SUPPORTED);
    dxgk.Size = sizeof(dxgk);
    dxgk.Version = DXGKDDI_INTERFACE_VERSION_WDDM2_0;
    CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_REVISION_MISMATCH);
    CHECK(!info_calls && !sources && !children);
    dxgk.Version = callbacks.Version;
    puts("PASS: WDDM 2.9 minimum and short table rejected before callbacks");
    reported_pdo = &foreign_pdo;
    CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_DEVICE_CONFIGURATION_ERROR);
    reported_pdo = &mock_pdo;
    CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_NOT_SUPPORTED);
    CHECK(sources == 0 && children == 0 && simple_engine.kicks == 0);
    open_mock = TRUE;
    CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_SUCCESS);
    CHECK(sources == 0 && children == 0);
    puts("PASS: mock WDDM render table and StartDevice=0x00000000 with zero outputs, native provider gated");

    MDL ib_mdl, vertex_mdl, target_mdl;
    MmInitializeMdl(&ib_mdl, command_pages, sizeof(command_pages));
    MmInitializeMdl(&vertex_mdl, vertex_page, sizeof(vertex_page));
    MmInitializeMdl(&target_mdl, color, sizeof(color));
    CHECK(MapPages(adapter, &ib_mdl, 0, 2) == STATUS_INVALID_PARAMETER);
    CHECK(MapPages(adapter, &ib_mdl, (SIZE_T)-1, 0) == STATUS_INVALID_PARAMETER);
    simple_engine.reject_map = TRUE;
    CHECK(MapPages(adapter, &ib_mdl, 0, 1) == STATUS_IO_DEVICE_ERROR);
    simple_engine.reject_map = FALSE;
    CHECK(MapPages(adapter, &ib_mdl, 0, 1) == STATUS_SUCCESS);
    CHECK(MapPages(adapter, &vertex_mdl, 0, 0) == STATUS_INVALID_PARAMETER);
    CHECK(MapPages(adapter, &vertex_mdl, 1, 0) == STATUS_SUCCESS);
    CHECK(MapPages(adapter, &target_mdl, 2, 0) == STATUS_SUCCESS);

    const MockCommand command = {MOCK_DRAW_TRIANGLE, 3,
        A650_APERTURE_BASE + A650_PAGE_BYTES, A650_APERTURE_BASE + 2 * A650_PAGE_BYTES};
    const Vertex vertices[] = {{4, 4}, {24, 4}, {4, 24}};
    memcpy(command_pages + A650_PAGE_BYTES, &command, sizeof(command));
    memcpy(vertex_page, vertices, sizeof(vertices));

    DXGKARG_SUBMITCOMMANDVIRTUAL submit = {0};
    DXGKARG_QUERYCURRENTFENCE fence = {0};
    DXGKARG_BUILDPAGINGBUFFER unmap = {0};
    submit.hContext = adapter;
    submit.DmaBufferVirtualAddress = A650_APERTURE_BASE + 3 * A650_PAGE_BYTES;
    submit.DmaBufferSize = sizeof(command);
    submit.SubmissionFenceId = 41;
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_INVALID_PARAMETER);
    submit.DmaBufferVirtualAddress = A650_APERTURE_BASE + A650_PAGE_BYTES - 4;
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_INVALID_PARAMETER);
    submit.DmaBufferVirtualAddress = A650_APERTURE_BASE;
    simple_engine.reject_kick = TRUE;
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_IO_DEVICE_ERROR && !simple_engine.pending);
    simple_engine.reject_kick = FALSE;
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_SUCCESS && simple_engine.pending == 1);
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_DEVICE_BUSY);

    unmap.Operation = DXGK_OPERATION_UNMAP_APERTURE_SEGMENT;
    unmap.UnmapApertureSegment.SegmentId = A650_APERTURE_SEGMENT;
    unmap.UnmapApertureSegment.NumberOfPages = 1;
    unmap.UnmapApertureSegment.DummyPage.QuadPart = 0x200000;
    CHECK(callbacks.DxgkDdiBuildPagingBuffer(adapter, &unmap) == STATUS_DEVICE_BUSY);
    CHECK(callbacks.DxgkDdiQueryCurrentFence(adapter, &fence) == STATUS_SUCCESS && fence.CurrentFence == 0);
    simple_engine.completed = simple_engine.pending + 1;
    CHECK(callbacks.DxgkDdiQueryCurrentFence(adapter, &fence) == STATUS_IO_DEVICE_ERROR && fence.CurrentFence == 0);
    puts("PASS: MDL remap, overlap/range checks, exact type-7 IB and protected in-flight mapping");

    CHECK(MockExecute(&simple_engine) == 0);
    CHECK(callbacks.DxgkDdiQueryCurrentFence(adapter, &fence) == STATUS_SUCCESS && fence.CurrentFence == 41);
    unsigned pixels = 0;
    for (unsigned y = 0; y < HEIGHT; ++y) {
        for (unsigned x = 0; x < WIDTH; ++x) {
            const BOOLEAN inside = x >= 4 && y >= 4 && x + y <= 28;
            CHECK(color[y * WIDTH + x] == (inside ? MOCK_COLOR : 0));
            pixels += inside ? 1u : 0u;
        }
    }
    CHECK(pixels == 231);
    printf("PASS: mock triangle %ux%u, %u drawn pixels, submission fence %u\n", WIDTH, HEIGHT, pixels, fence.CurrentFence);

    CHECK(callbacks.DxgkDdiBuildPagingBuffer(adapter, &unmap) == STATUS_SUCCESS && simple_engine.dummy == 0x200000);
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_INVALID_PARAMETER);
    simple_engine.reject_close = TRUE;
    CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_IO_DEVICE_ERROR && frees == 0);
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_DEVICE_NOT_READY);
    simple_engine.reject_close = FALSE;
    CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_SUCCESS);
    CHECK(callbacks.DxgkDdiRemoveDevice(adapter) == STATUS_SUCCESS && allocs == frees && simple_engine.closes == 1);
    puts("PASS: unmap passes dummy page and failed quiesce can be retried before freeing the adapter");
    CHECK(TestWindowsIo(argv[2]) == 0);
    return TestHardwareEngine();
}
