#include <stdio.h>
#include <stdlib.h>
#include "../src/a650_render_platform.h"
#include "../src/a650_driver_firmware.h"
#include "../src/a650_windows_io.h"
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
static MockEngine peer_engine;
static MockEngine *selected_engine = &simple_engine;
static DEVICE_OBJECT mock_pdo, foreign_pdo, mmu1_pdo;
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
static uint8_t *native_test_image;
static uint8_t *native_test_sqe;
static ULONG native_test_bytes;
NTSTATUS ElishAcquireDriverFirmware(PDRIVER_OBJECT driver, ElishA650DriverFirmware *firmware)
{
    UNREFERENCED_PARAMETER(driver);
    ++mock_fw_acquires;
    if (NT_SUCCESS(mock_driver_firmware_status)) {
        ++mock_fw_live;
        firmware->gmu_image = native_test_image ? native_test_image : (uint8_t *)&mock_fw_live;
        firmware->gmu_image_bytes = native_test_bytes;
        firmware->sqe_image = native_test_sqe;
        firmware->sqe_image_bytes = native_test_sqe ? ELISH_SQE_IMAGE_BYTES : 0;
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

NTSTATUS ElishProbeGpuSmmuInterface(PDEVICE_OBJECT expected)
{
    if (expected && expected != &mmu1_pdo) return STATUS_DEVICE_CONFIGURATION_ERROR;
    return mock_smmu_probe_status;
}

static unsigned pep_calls, pep_frees, pep_mode;
static WCHAR pep_links[] = L"one\0two\0";
static int bad_pep_probe;
static NTSTATUS MockPepInterfaces(const GUID *guid, PDEVICE_OBJECT pdo, ULONG flags, PWSTR *links)
{
    if (pdo || flags || !guid || !links ||
        guid->Data1 != (pep_calls % 2 ? 0x99f8bbdbu : 0x55beca03u))
        bad_pep_probe = 1;
    ++pep_calls;
    if (pep_mode == 3)
        return STATUS_INSUFFICIENT_RESOURCES;
    if (pep_mode == 4) {
        *links = NULL;
        return STATUS_SUCCESS;
    }
    *links = pep_links + (pep_mode == 0 ? 7 : pep_mode == 1 ? 4 : 0);
    return STATUS_SUCCESS;
}

static void MockFreePep(PVOID pointer)
{
    if (pointer != pep_links && pointer != pep_links + 4 && pointer != pep_links + 7)
        bad_pep_probe = 1;
    ++pep_frees;
}

static NTSTATUS MockAssignedProperty(PDEVICE_OBJECT, DEVICE_REGISTRY_PROPERTY, ULONG, PVOID, PULONG);
#define IoGetDeviceProperty MockAssignedProperty
#pragma push_macro("ExFreePool")
#undef ExFreePool
#define ExFreePool MockFreePep
#define IoGetDeviceInterfaces MockPepInterfaces
#define ElishAcquireA650Port RealAcquireA650Port
static ElishRuntimeProfile *test_profile;
static IRP qirp;
static IO_STACK_LOCATION qstack;
static PIO_STATUS_BLOCK qresult;
#include "../src/a650_runtime_publisher.c"
static ElishRuntimePublisher publisher;
static ElishRuntimePublisher *linkedPublisher;
#define qrefs publisher.references
static unsigned qobjects, qwaits, qmode;
static PIRP BuildQuery(PIO_STATUS_BLOCK result)
{
    qresult = result;
    RtlZeroMemory(&qstack, sizeof(qstack));
    qstack.MajorFunction = IRP_MJ_PNP;
    return qmode == 1 ? NULL : &qirp;
}
static NTSTATUS DispatchQuery(PDEVICE_OBJECT target, PIRP irp)
{
    if (target != &mock_pdo || irp != &qirp || irp->IoStatus.Status != STATUS_NOT_SUPPORTED ||
        qstack.MinorFunction != IRP_MN_QUERY_INTERFACE ||
        qstack.Parameters.QueryInterface.InterfaceType != &ElishRuntimeGuid ||
        qstack.Parameters.QueryInterface.Size != sizeof(ElishRuntimeInterface) ||
        qstack.Parameters.QueryInterface.Version != ELISH_RUNTIME_VERSION || qstack.Parameters.QueryInterface.InterfaceSpecificData)
        return STATUS_INVALID_DEVICE_STATE;
    if (linkedPublisher) return ElishAnswerRuntime(linkedPublisher, target, &qstack);
    if (!test_profile) return STATUS_NOT_SUPPORTED;
    if (qmode == 2) return STATUS_TIMEOUT;
    if (qmode == 3) { qresult->Status = STATUS_IO_DEVICE_ERROR; return STATUS_PENDING; }
    ElishRuntimeInterface *b = (ElishRuntimeInterface *)qstack.Parameters.QueryInterface.Interface;
    if (!qrefs) publisher.profile = test_profile;
    NTSTATUS answer = ElishAnswerRuntime(&publisher, target, &qstack);
    if (answer != STATUS_SUCCESS) return answer;
    if (qmode == 4) --b->header.Size;
    if (qmode == 5) b->header.Version = 11;
    if (qmode == 6) b->profile = NULL;
    qresult->Status = STATUS_SUCCESS;
    return qmode == 7 ? STATUS_PENDING : STATUS_SUCCESS;
}
#undef IoCallDriver
#undef IoGetNextIrpStackLocation
#undef ObDereferenceObject
#define IoGetAttachedDeviceReference(p) (++qobjects,(p))
#define IoBuildSynchronousFsdRequest(a,b,c,d,e,f,g) BuildQuery(g)
#define KeInitializeEvent(a,b,c) ((void)(a))
#define KeWaitForSingleObject(a,b,c,d,e) (++qwaits)
#define IoGetNextIrpStackLocation(i) (&qstack)
#define IoCallDriver DispatchQuery
#define ObDereferenceObject(p) (--qobjects)
#include "../src/a650_resource.c"
#undef IoGetAttachedDeviceReference
#undef IoBuildSynchronousFsdRequest
#undef KeInitializeEvent
#undef KeWaitForSingleObject
#undef IoGetNextIrpStackLocation
#undef IoCallDriver
#undef ObDereferenceObject
#undef ElishAcquireA650Port
#undef IoGetDeviceInterfaces
#undef IoGetDeviceProperty
#pragma pop_macro("ExFreePool")

NTSTATUS ElishAcquireA650Port(PDRIVER_OBJECT driver, const DXGK_DEVICE_INFO *info, const ElishRuntimeProfile *runtime,
                             const DXGKRNL_INTERFACE *dxgk, A650HardwarePort *port,
                             ElishA650DriverFirmware *owner)
{
    if (!mock_hardware_port)
        return RealAcquireA650Port(driver, info, runtime, dxgk, port, owner);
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

NTSTATUS ElishOpenRenderPlatform(PDRIVER_OBJECT driver, const DXGK_DEVICE_INFO *info, const ElishRuntimeProfile *runtime,
                                const DXGKRNL_INTERFACE *dxgk, A650Engine *hw_engine,
                                A650RenderBackend *backend, ElishA650DriverFirmware *owner)
{
    if (!open_mock)
        return NativeOpenRenderPlatform(driver, info, runtime, dxgk, hw_engine, backend, owner);
    const A650RenderBackend ops = {selected_engine, MockMap, MockUnmap, MockKick, MockCompleted, MockClose, NULL, NULL, NULL, NULL};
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

static NTSTATUS NewTestContext(HANDLE device, HANDLE *out)
{
    DXGKARG_CREATECONTEXT args = {0};
    args.hContext = &mock_pdo;
    args.EngineAffinity = 1;
    args.Flags.VirtualAddressing = 1;
    NTSTATUS status = callbacks.DxgkDdiCreateContext(device, &args);
    if (NT_SUCCESS(status)) {
        if (!args.hContext || args.hContext == device || args.hContext == &mock_pdo ||
            args.ContextInfo.DmaBufferSize != A650_PAGE_BYTES || args.ContextInfo.DmaBufferSegmentSet != 1)
            return STATUS_INVALID_PARAMETER;
        *out = args.hContext;
    }
    return status;
}

static int CreateTestOwner(PVOID adapter, HANDLE *device, HANDLE *child)
{
    DXGKARG_CREATEDEVICE args = {0};
    args.hDevice = &mock_pdo;
    args.Flags.GdiDevice = 1;
    CHECK(callbacks.DxgkDdiCreateDevice(adapter, &args) == STATUS_NOT_SUPPORTED);
    args.Flags.Value = 0;
    CHECK(callbacks.DxgkDdiCreateDevice(adapter, &args) == STATUS_SUCCESS);
    *device = args.hDevice;
    CHECK(*device && *device != adapter && *device != &mock_pdo);
    args.hDevice = &mock_pdo;
    CHECK(callbacks.DxgkDdiCreateDevice(adapter, &args) == STATUS_DEVICE_BUSY);
    CHECK(NewTestContext(adapter, child) == STATUS_INVALID_HANDLE);
    CHECK(NewTestContext(*device, child) == STATUS_SUCCESS);
    CHECK(NewTestContext(*device, child) == STATUS_DEVICE_BUSY);
    CHECK(callbacks.DxgkDdiDestroyContext(*device) == STATUS_INVALID_HANDLE);
    CHECK(callbacks.DxgkDdiDestroyDevice(*child) == STATUS_INVALID_HANDLE);
    CHECK(callbacks.DxgkDdiDestroyDevice(*device) == STATUS_DEVICE_BUSY);
    return 0;
}

#ifdef ELISH_DUAL_HFI
#define MOCK_CMD 1024u
#define MOCK_ACK 2048u
#else
#define MOCK_CMD 44u
#define MOCK_ACK 1068u
#endif
#include "mock_a650_windows_io.h"
#include "mock_wdk_map.h"
#include "mock_a650_hardware.h"

/* Run the same native correlation code against a captured, fixed-size
   resource pair on the PC. No device handles or kernel calls are used. */
static int ReadResourceSnapshot(const char *file, MockResourceList *out)
{
    FILE *stream = NULL;
    if (fopen_s(&stream, file, "rb") != 0 || !stream)
        return 0;
    const size_t bytes = fread(out, 1, sizeof(*out), stream);
    const int ok = bytes == sizeof(*out) && fgetc(stream) == EOF && !ferror(stream);
    fclose(stream);
    return ok;
}

static int InspectResourcePair(const char *raw, const char *translated)
{
    C_ASSERT(sizeof(CM_PARTIAL_RESOURCE_DESCRIPTOR) == 20);
    C_ASSERT(sizeof(MockResourceList) == 300);
    MockResourceList sys = {0};
    DXGK_DEVICE_INFO info = {0};
    ElishA650CpInterrupt pair = {0};
    if (!ReadResourceSnapshot(raw, &assigned_rows) || !ReadResourceSnapshot(translated, &sys))
        return 2;
    info.PhysicalDeviceObject = &mock_pdo;
    info.TranslatedResourceList = &sys.header;
    assigned_result = STATUS_SUCCESS;
    assigned_bytes = sizeof(assigned_rows);
    const NTSTATUS result = ElishProbeAssignedGfx(&info, MockAssignedProperty, &pair);
    printf("status=%08lx slot=%lu vector=%lu level=%lu group=%u affinity=%llx\n",
           (ULONG)result, pair.descriptor_index, pair.vector, pair.level,
           (unsigned)pair.group, (unsigned long long)pair.affinity);
    return result == STATUS_SUCCESS ? 0 : 3;
}

int main(int argc, char **argv)
{
    if (argc == 4 && strcmp(argv[1], "--resource-pair") == 0)
        return InspectResourcePair(argv[2], argv[3]);
    DRIVER_OBJECT driver = {0};
    UNICODE_STRING registry = {0};
    DXGKRNL_INTERFACE dxgk = {0};
    DXGK_START_INFO start = {0};
    PVOID adapter = NULL;
    ULONG sources = 9, children = 9;
    CHECK(argc == 6 && TestGmuFirmware(argv[1]) == 0);
    CHECK(TestCapturedQueueHeaders(argv[5]) == 0);
    CHECK(LoadHfiCapture(argv[3]) == 0);
    CHECK(TestBandwidth(argv[4]) == 0);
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
    CHECK(callbacks.DxgkDdiCreateDevice && callbacks.DxgkDdiCreateContext &&
          callbacks.DxgkDdiDestroyDevice && callbacks.DxgkDdiDestroyContext);
    CHECK(!callbacks.DxgkDdiPresent && !callbacks.DxgkDdiCommitVidPn);
    CHECK(callbacks.DxgkDdiAddDevice(&mock_pdo, &adapter) == STATUS_SUCCESS && adapter);
    DXGKARG_QUERYADAPTERINFO no_profile = {0};
    no_profile.Type = DXGKQAITYPE_NUMPOWERCOMPONENTS;
    CHECK(callbacks.DxgkDdiQueryAdapterInfo(adapter, &no_profile) == STATUS_NOT_SUPPORTED);
    CHECK(callbacks.DxgkDdiSetPowerComponentFState(adapter, 1, 0) == STATUS_INVALID_PARAMETER);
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
    HANDLE device = NULL, child = NULL;
    CHECK(MapPages(adapter, &ib_mdl, 0, 1) == STATUS_DEVICE_NOT_READY);
    CHECK(CreateTestOwner(adapter, &device, &child) == 0);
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
    submit.hContext = child;
    submit.DmaBufferVirtualAddress = A650_APERTURE_BASE + 3 * A650_PAGE_BYTES;
    submit.DmaBufferSize = sizeof(command);
    submit.SubmissionFenceId = 41;
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_INVALID_PARAMETER);
    submit.DmaBufferVirtualAddress = A650_APERTURE_BASE + A650_PAGE_BYTES - 4;
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_INVALID_PARAMETER);
    submit.DmaBufferVirtualAddress = A650_APERTURE_BASE;
    PVOID peer = NULL;
    HANDLE peer_device = NULL, peer_child = NULL;
    selected_engine = &peer_engine;
    CHECK(callbacks.DxgkDdiAddDevice(&mock_pdo, &peer) == STATUS_SUCCESS && peer != adapter);
    CHECK(callbacks.DxgkDdiStartDevice(peer, &start, &dxgk, &sources, &children) == STATUS_SUCCESS);
    selected_engine = &simple_engine;
    CHECK(CreateTestOwner(peer, &peer_device, &peer_child) == 0);
    CHECK(peer_child != child && peer_device != device);
    CHECK(MapPages(peer, &vertex_mdl, 0, 0) == STATUS_SUCCESS);
    CHECK(MockResolve(&peer_engine, A650_APERTURE_BASE, sizeof(command)) == vertex_page);
    CHECK(MockResolve(&simple_engine, A650_APERTURE_BASE, sizeof(command)) == command_pages + A650_PAGE_BYTES);
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(peer, &submit) == STATUS_INVALID_HANDLE);
    submit.hContext = peer_child;
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_INVALID_HANDLE);
    CHECK(!peer_engine.kicks && !simple_engine.kicks);
    submit.hContext = &foreign_pdo;
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_INVALID_HANDLE);
    submit.hContext = adapter;
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_INVALID_HANDLE);
    submit.hContext = device;
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_INVALID_HANDLE);
    CHECK(!simple_engine.kicks);
    submit.hContext = child;
    simple_engine.reject_kick = TRUE;
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_IO_DEVICE_ERROR && !simple_engine.pending);
    simple_engine.reject_kick = FALSE;
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_SUCCESS && simple_engine.pending == 1);
    CHECK(callbacks.DxgkDdiDestroyContext(child) == STATUS_DEVICE_BUSY);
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
    CHECK(callbacks.DxgkDdiDestroyContext(child) == STATUS_SUCCESS);
    CHECK(callbacks.DxgkDdiDestroyContext(child) == STATUS_INVALID_HANDLE);
    HANDLE next = NULL;
    CHECK(NewTestContext(device, &next) == STATUS_DEVICE_BUSY);
    CHECK(callbacks.DxgkDdiDestroyDevice(device) == STATUS_DEVICE_BUSY);
    for (ULONG i = 1; i <= 2; ++i) {
        unmap.UnmapApertureSegment.OffsetInPages = i;
        CHECK(callbacks.DxgkDdiBuildPagingBuffer(adapter, &unmap) == STATUS_SUCCESS);
    }
    CHECK(NewTestContext(device, &next) == STATUS_SUCCESS && next != child);
    CHECK(MapPages(adapter, &ib_mdl, 0, 1) == STATUS_SUCCESS);
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_INVALID_HANDLE);
    CHECK(simple_engine.kicks == 1);
    submit.hContext = next;
    submit.SubmissionFenceId = 42;
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_SUCCESS);
    CHECK(simple_engine.kicks == 2);
    simple_engine.completed = simple_engine.pending;
    simple_engine.pending = 0;
    CHECK(callbacks.DxgkDdiDestroyContext(next) == STATUS_SUCCESS);
    unmap.UnmapApertureSegment.OffsetInPages = 0;
    CHECK(callbacks.DxgkDdiBuildPagingBuffer(adapter, &unmap) == STATUS_SUCCESS);
    CHECK(callbacks.DxgkDdiDestroyDevice(device) == STATUS_SUCCESS);
    CHECK(callbacks.DxgkDdiDestroyDevice(device) == STATUS_INVALID_HANDLE);
    CHECK(NewTestContext(device, &next) == STATUS_INVALID_HANDLE);
    puts("PASS: same VA, foreign and retired handles rejected, IB and map lifetime, fresh context accepted");
    simple_engine.reject_close = TRUE;
    CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_IO_DEVICE_ERROR && frees == 0);
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_DEVICE_NOT_READY);
    simple_engine.reject_close = FALSE;
    CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_SUCCESS);
    CHECK(callbacks.DxgkDdiRemoveDevice(adapter) == STATUS_SUCCESS && allocs == frees + 1 && simple_engine.closes == 1);
    submit.hContext = peer_child;
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(peer, &submit) == STATUS_SUCCESS && peer_engine.kicks == 1);
    peer_engine.completed = peer_engine.pending;
    peer_engine.pending = 0;
    CHECK(callbacks.DxgkDdiDestroyContext(peer_child) == STATUS_SUCCESS);
    CHECK(callbacks.DxgkDdiBuildPagingBuffer(peer, &unmap) == STATUS_SUCCESS);
    CHECK(callbacks.DxgkDdiDestroyDevice(peer_device) == STATUS_SUCCESS);
    CHECK(callbacks.DxgkDdiRemoveDevice(peer) == STATUS_SUCCESS && allocs == frees && !render_adapters);
    puts("PASS: two live adapter queues at same VA, different pages, cross-submit rejected both ways, peer survived removal");
    puts("PASS: unmap passes dummy page and failed quiesce can be retried before freeing the adapter");
    CHECK(TestWindowsIo(argv[2]) == 0);
    CHECK(TestWdkDomain() == 0);
    CHECK(TestHardwareEngine() == 0);
    return TestWrongAddress();
}
