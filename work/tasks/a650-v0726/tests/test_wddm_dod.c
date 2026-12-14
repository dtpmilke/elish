#include <stdio.h>
#include <stdlib.h>
#include <stdarg.h>
#define ELISH_LOG_POST_HANDOFF 1
#include "../src/a650_display.h"

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #x); return 1; } } while (0)

static KMDDOD_INITIALIZATION_DATA dd;
static DEVICE_OBJECT mockPdo, otherPdo;
static DEVICE_OBJECT *reportedPdo = &mockPdo;
static NTSTATUS initStatus, infoStatus, openStatus, presentStatus;
static unsigned allocs, frees, opens, closes, presents;
static BOOLEAN failAlloc, useMockBackend, omitPresent;
static unsigned powerCalls;
static DEVICE_POWER_STATE mockPowerState;

static void *MockAllocate(POOL_FLAGS flags, SIZE_T size, ULONG tag)
{
    UNREFERENCED_PARAMETER(flags);
    UNREFERENCED_PARAMETER(tag);
    if (failAlloc)
        return NULL;
    void *result = calloc(1, size);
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
                             PKMDDOD_INITIALIZATION_DATA init)
{
    UNREFERENCED_PARAMETER(driver);
    UNREFERENCED_PARAMETER(registry);
    dd = *init;
    return initStatus;
}

static NTSTATUS APIENTRY MockGetInfo(HANDLE device, PDXGK_DEVICE_INFO info)
{
    if (device != &mockPdo)
        return STATUS_INVALID_HANDLE;
    info->PhysicalDeviceObject = reportedPdo;
    return infoStatus;
}

static void MockClose(void *context)
{
    if (context == &mockPdo)
        ++closes;
}

static void MockPower(void *context, ULONG device, DEVICE_POWER_STATE state, POWER_ACTION action)
{
    UNREFERENCED_PARAMETER(device);
    UNREFERENCED_PARAMETER(action);
    if (context == &mockPdo) {
        ++powerCalls;
        mockPowerState = state;
    }
}

static NTSTATUS MockPresent(void *context, const DXGKARG_PRESENT_DISPLAYONLY *args)
{
    if (context != &mockPdo || !args->pSource)
        return STATUS_INVALID_PARAMETER;
    ++presents;
    return presentStatus;
}

static DXGK_DISPLAY_INFORMATION mockPost;
static NTSTATUS postStatus;
static BOOLEAN failMap;
static SIZE_T mappedSize;
static unsigned mapAttempts, unmaps;
static UCHAR *mappedPixels;

static NTSTATUS APIENTRY MockAcquirePost(HANDLE device, PDXGK_DISPLAY_INFORMATION info)
{
    if (device != &mockPdo)
        return STATUS_INVALID_HANDLE;
    *info = mockPost;
    return postStatus;
}

static void *MockMap(PHYSICAL_ADDRESS address, SIZE_T length, ULONG protect)
{
    ++mapAttempts;
    if (failMap || address.QuadPart != mockPost.PhysicAddress.QuadPart || mappedPixels ||
        protect != (PAGE_READWRITE | PAGE_WRITECOMBINE))
        return NULL;
    mappedPixels = malloc(length);
    if (!mappedPixels)
        return NULL;
    mappedSize = length;
    memset(mappedPixels, 0xCD, mappedSize);
    return mappedPixels;
}

static void MockUnmap(void *pixels, SIZE_T size)
{
    if (pixels == mappedPixels && size == mappedSize) {
        ++unmaps;
        free(mappedPixels);
        mappedPixels = NULL;
        mappedSize = 0;
    }
}

static void MockFastMutex(PFAST_MUTEX mutex)
{
    UNREFERENCED_PARAMETER(mutex);
}

static void MockCriticalRegion(void)
{
}

#undef ExInitializeFastMutex
#define ExInitializeFastMutex MockFastMutex
#define ExAcquireFastMutexUnsafe MockFastMutex
#define ExReleaseFastMutexUnsafe MockFastMutex
#define KeEnterCriticalRegion MockCriticalRegion
#define KeLeaveCriticalRegion MockCriticalRegion
#define MmMapIoSpaceEx MockMap
#define MmUnmapIoSpace MockUnmap
#define ExAllocatePool2 MockAllocate
#define ExFreePoolWithTag MockFree

static unsigned postTraceEvents;

static ULONG MockDbgPrint(ULONG component, ULONG level, const char *format, ...)
{
    if (component != DPFLTR_IHVVIDEO_ID || level != DPFLTR_ERROR_LEVEL)
        return 0;
    char line[512];
    va_list args;
    va_start(args, format);
    int size = vsnprintf(line, sizeof(line), format, args);
    va_end(args);
    if (size <= 0 || size >= sizeof(line))
        return 0;
    fputs(line, stdout);
    if (strstr(line, "ELISH_GPU0_POST callback-missing") && strstr(line, "status=0xC00000BB"))
        postTraceEvents |= 1u;
    if (strstr(line, "ELISH_GPU0_POST acquire") && strstr(line, "status=0xC00000A3"))
        postTraceEvents |= 2u;
    if (strstr(line, "ELISH_GPU0_POST descriptor-rejected") && strstr(line, "status=0xC0000182"))
        postTraceEvents |= 4u;
    if (strstr(line, "ELISH_GPU0_POST map-failed") && strstr(line, "status=0xC000009A"))
        postTraceEvents |= 8u;
    if (strstr(line, "ELISH_GPU0_POST acquire") && strstr(line, "mode=1600x2560") &&
        strstr(line, "phys=0x9C000000") && strstr(line, "target=0xFFFFFFFF"))
        postTraceEvents |= 16u;
    if (strstr(line, "ELISH_GPU0_POST mapped") && strstr(line, "status=0x00000000") &&
        strstr(line, "target=0x00000000") && strstr(line, "bytes=16424960"))
        postTraceEvents |= 32u;
    if (strstr(line, "ELISH_GPU0_POST release") && strstr(line, "status=0x00000000"))
        postTraceEvents |= 64u;
    return (ULONG)size;
}

#define DbgPrintEx MockDbgPrint
#define ElishOpenA650Display ElishNativeOpen
#include "../src/a650_display.c"
#undef ElishOpenA650Display

NTSTATUS ElishOpenA650Display(const DXGKRNL_INTERFACE *dxgk, PDEVICE_OBJECT pdo, ElishDisplay *display)
{
    if (!useMockBackend)
        return ElishNativeOpen(dxgk, pdo, display);
    ++opens;
    display->context = dxgk->DeviceHandle;
    display->close = MockClose;
    display->set_power = MockPower;
    display->present = omitPresent ? NULL : MockPresent;
    return openStatus;
}

/* Compile the same DDI code against WDK types and replace just the host services. */
#define ExAllocatePool2 MockAllocate
#define ExFreePoolWithTag MockFree
#define DxgkInitializeDisplayOnlyDriver MockRegister
#include "../src/wddm_dod.c"
#include "../src/a650_vidpn.c"
#include "mock_vidpn.h"

static int TestNativeFramebuffer(PDXGKRNL_INTERFACE dxgk, PDXGK_START_INFO start)
{
    const ULONG width = 1600, height = 2560, fbPitch = width * 4 + 16, sourcePitch = width * 4 + 32;
    const UINT32 colors[] = {0xFFFF00FF, 0xFF00FFFF, 0xFF0000FF, 0xFFFFFF00};
    const SIZE_T size = (SIZE_T)sourcePitch * height;
    DXGKARG_PRESENT_DISPLAYONLY present = {0};
    DXGK_DISPLAY_INFORMATION released = {0};
    DXGK_CHILD_DESCRIPTOR children[2] = {0};
    RECT dirty = {0, 0, (LONG)width, (LONG)height};
    D3DKMT_MOVE_RECT move = {{0, 0}, {0, 1, 2, 4}};
    PVOID adapter = NULL;
    ULONG sources = 0, targets = 0;

    useMockBackend = FALSE;
    dxgk->DxgkCbAcquirePostDisplayOwnership = MockAcquirePost;
    dxgk->DxgkCbQueryVidPnInterface = MockQueryVidPn;
    CHECK(dd.DxgkDdiAddDevice(&mockPdo, &adapter) == STATUS_SUCCESS);
    CHECK(dd.DxgkDdiStartDevice(adapter, start, dxgk, &sources, &targets) == STATUS_DEVICE_CONFIGURATION_ERROR);
    CHECK(!sources && !targets && !mapAttempts);
    postStatus = STATUS_DEVICE_NOT_READY;
    CHECK(dd.DxgkDdiStartDevice(adapter, start, dxgk, &sources, &targets) == postStatus);
    postStatus = STATUS_SUCCESS;

    mockPost.Width = width;
    mockPost.Height = height;
    mockPost.Pitch = fbPitch;
    mockPost.ColorFormat = D3DDDIFMT_R5G6B5;
    mockPost.TargetId = D3DDDI_ID_UNINITIALIZED;
    mockPost.AcpiId = 0x42;
    mockPost.PhysicAddress.QuadPart = 0x9C000000;
    CHECK(dd.DxgkDdiStartDevice(adapter, start, dxgk, &sources, &targets) == STATUS_DEVICE_CONFIGURATION_ERROR);
    mockPost.ColorFormat = D3DDDIFMT_X8R8G8B8;
    mockPost.Pitch = width * 4 - 1;
    CHECK(dd.DxgkDdiStartDevice(adapter, start, dxgk, &sources, &targets) == STATUS_DEVICE_CONFIGURATION_ERROR);
    mockPost.Pitch = fbPitch;
    CHECK(!sources && !targets && !mapAttempts);
    failMap = TRUE;
    CHECK(dd.DxgkDdiStartDevice(adapter, start, dxgk, &sources, &targets) == STATUS_INSUFFICIENT_RESOURCES);
    CHECK(!sources && !targets && mapAttempts == 1 && !mappedPixels && allocs == frees + 1);
    failMap = FALSE;

    NTSTATUS status = dd.DxgkDdiStartDevice(adapter, start, dxgk, &sources, &targets);
    CHECK(status == STATUS_SUCCESS && sources == 1 && targets == 1);
    CHECK(mappedPixels && mappedSize == (SIZE_T)fbPitch * height && mapAttempts == 2);
    CHECK(dd.DxgkDdiQueryChildRelations(adapter, children, sizeof(children)) == STATUS_SUCCESS);
    CHECK(children[0].AcpiUid == 0x42 && children[0].ChildUid == 0);
    printf("PASS: native framebuffer StartDevice=0x%08lX sources=%lu targets=%lu\n",
           (ULONG)status, sources, targets);

    UCHAR *pixels = malloc(size);
    CHECK(pixels);
    for (ULONG y = 0; y < height; ++y) {
        UINT32 *row = (UINT32 *)(pixels + (SIZE_T)y * sourcePitch);
        for (ULONG x = 0; x < width; ++x)
            row[x] = colors[(y >= height / 2 ? 2 : 0) + (x >= width / 2 ? 1 : 0)];
    }
    present.pSource = pixels;
    present.Pitch = (LONG)sourcePitch;
    present.BytesPerPixel = 4;
    present.NumDirtyRects = 1;
    present.pDirtyRect = &dirty;
    CHECK(dd.DxgkDdiPresentDisplayOnly(adapter, &present) == STATUS_DEVICE_NOT_READY);
    CHECK(mappedPixels[0] == 0xCD);
    CHECK(TestChooseVidPn(adapter) == 0);
    DXGKARG_SETVIDPNSOURCEVISIBILITY visibility = {0};
    CHECK(dd.DxgkDdiSetVidPnSourceVisibility(adapter, &visibility) == STATUS_SUCCESS);
    CHECK(dd.DxgkDdiPresentDisplayOnly(adapter, &present) == STATUS_SUCCESS && mappedPixels[0] == 0xCD);
    visibility.Visible = TRUE;
    CHECK(dd.DxgkDdiSetVidPnSourceVisibility(adapter, &visibility) == STATUS_SUCCESS);
    status = dd.DxgkDdiPresentDisplayOnly(adapter, &present);
    CHECK(status == STATUS_SUCCESS);
    for (ULONG y = 0; y < height; ++y) {
        const UINT32 *row = (const UINT32 *)(mappedPixels + (SIZE_T)y * fbPitch);
        for (ULONG x = 0; x < width; ++x)
            CHECK(row[x] == colors[(y >= height / 2 ? 2 : 0) + (x >= width / 2 ? 1 : 0)]);
        for (ULONG x = width * 4; x < fbPitch; ++x)
            CHECK(mappedPixels[(SIZE_T)y * fbPitch + x] == 0xCD);
    }
    printf("PASS: native PresentDisplayOnly=0x%08lX verified %lux%lu pixels and unchanged row padding\n",
           (ULONG)status, width, height);

    present.NumMoves = 1;
    present.pMoves = &move;
    ((UINT32 *)(mappedPixels + fbPitch))[0] = 0x11223344;
    dirty.right++;
    CHECK(dd.DxgkDdiPresentDisplayOnly(adapter, &present) == STATUS_INVALID_PARAMETER);
    CHECK(((UINT32 *)(mappedPixels + fbPitch))[0] == 0x11223344);
    dirty.right--;
    present.NumDirtyRects = 0;
    for (ULONG y = 0; y < 4; ++y)
        ((UINT32 *)(mappedPixels + (SIZE_T)y * fbPitch))[0] = y + 100;
    CHECK(dd.DxgkDdiPresentDisplayOnly(adapter, &present) == STATUS_SUCCESS);
    for (ULONG y = 1; y < 4; ++y)
        CHECK(((UINT32 *)(mappedPixels + (SIZE_T)y * fbPitch))[0] == y + 99);

    DXGKARG_COMMITVIDPN off = {0};
    off.hFunctionalVidPn = MOCK_VIDPN;
    off.Flags.PathPoweredOff = 1;
    CHECK(dd.DxgkDdiCommitVidPn(adapter, &off) == STATUS_SUCCESS);
    CHECK(dd.DxgkDdiPresentDisplayOnly(adapter, &present) == STATUS_DEVICE_NOT_READY);
    CHECK(dd.DxgkDdiStopDeviceAndReleasePostDisplayOwnership(adapter, 0, &released) == STATUS_SUCCESS);
    CHECK(released.Width == width && released.Height == height && released.Pitch == fbPitch &&
          released.TargetId == 0 && released.PhysicAddress.QuadPart == mockPost.PhysicAddress.QuadPart);
    CHECK(unmaps == 1 && !mappedPixels);
    CHECK(dd.DxgkDdiStartDevice(adapter, start, dxgk, &sources, &targets) == STATUS_SUCCESS);
    CHECK(dd.DxgkDdiSetPowerState(adapter, DISPLAY_ADAPTER_HW_ID, PowerDeviceD3, PowerActionSleep) == STATUS_SUCCESS);
    CHECK(dd.DxgkDdiPresentDisplayOnly(adapter, &present) == STATUS_DEVICE_NOT_READY);
    CHECK(dd.DxgkDdiStopDeviceAndReleasePostDisplayOwnership(adapter, 0, &released) == STATUS_NOT_SUPPORTED);
    CHECK(!released.Width && unmaps == 1);
    CHECK(dd.DxgkDdiRemoveDevice(adapter) == STATUS_SUCCESS);
    CHECK(unmaps == 2 && !mappedPixels && allocs == frees);
    free(pixels);
    puts("PASS: native invalid modes, overlap, POST release, D3 and mapping teardown");
    CHECK(postTraceEvents == 127u);
    puts("PASS: POST diagnostics record acquisition, failures, framebuffer mapping and release");
    return 0;
}

int main(void)
{
    DRIVER_OBJECT driver = {0};
    UNICODE_STRING registry = {0};
    DXGKRNL_INTERFACE dxgk = {0};
    DXGK_START_INFO start = {0};
    DXGK_CHILD_DESCRIPTOR children[2];
    DXGK_CHILD_STATUS child = {0};
    DXGK_DRIVERCAPS caps;
    DXGKARG_QUERYADAPTERINFO query = {0};
    DXGKARG_PRESENT_DISPLAYONLY present = {0};
    ULONG sources = 9, targets = 9;
    UINT32 pixel = 0xff00ff;
    PVOID adapter = &mockPdo;

    initStatus = STATUS_REVISION_MISMATCH;
    CHECK(DriverEntry(&driver, &registry) == STATUS_REVISION_MISMATCH);
    initStatus = STATUS_SUCCESS;
    CHECK(DriverEntry(&driver, &registry) == STATUS_SUCCESS);
    CHECK(dd.Version == DXGKDDI_INTERFACE_VERSION_WIN8);
    CHECK(dd.DxgkDdiAddDevice && dd.DxgkDdiStartDevice && dd.DxgkDdiStopDevice &&
          dd.DxgkDdiRemoveDevice && dd.DxgkDdiPresentDisplayOnly && dd.DxgkDdiQueryAdapterInfo);
    CHECK(!dd.DxgkDdiInterruptRoutine && !dd.DxgkDdiDpcRoutine);
    puts("PASS: DriverEntry fills the mocked KMDOD table and propagates registration failure");

    failAlloc = TRUE;
    CHECK(dd.DxgkDdiAddDevice(&mockPdo, &adapter) == STATUS_INSUFFICIENT_RESOURCES && !adapter);
    failAlloc = FALSE;
    CHECK(dd.DxgkDdiAddDevice(&mockPdo, &adapter) == STATUS_SUCCESS && adapter);
    CHECK(dd.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &targets) == STATUS_NOT_SUPPORTED);
    CHECK(sources == 0 && targets == 0 && opens == 0);

    dxgk.DeviceHandle = &mockPdo;
    dxgk.DxgkCbGetDeviceInformation = MockGetInfo;
    infoStatus = STATUS_DEVICE_NOT_READY;
    CHECK(dd.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &targets) == infoStatus);
    infoStatus = STATUS_SUCCESS;
    reportedPdo = &otherPdo;
    CHECK(dd.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &targets) == STATUS_DEVICE_CONFIGURATION_ERROR);
    reportedPdo = &mockPdo;
    CHECK(dd.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &targets) == STATUS_NOT_SUPPORTED);
    CHECK(sources == 0 && targets == 0 && opens == 0 && closes == 0);

    useMockBackend = TRUE;
    openStatus = STATUS_IO_DEVICE_ERROR;
    CHECK(dd.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &targets) == openStatus);
    CHECK(sources == 0 && targets == 0 && opens == 1 && closes == 1);
    omitPresent = TRUE;
    openStatus = STATUS_SUCCESS;
    CHECK(dd.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &targets) == STATUS_DEVICE_CONFIGURATION_ERROR);
    CHECK(sources == 0 && targets == 0 && opens == 2 && closes == 2);
    omitPresent = FALSE;
    puts("PASS: failed StartDevice leaves zero outputs and rolls back partial acquisition");

    CHECK(dd.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &targets) == STATUS_SUCCESS);
    CHECK(sources == 1 && targets == 1 && opens == 3 && closes == 2);
    CHECK(dd.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &targets) == STATUS_INVALID_DEVICE_STATE);
    CHECK(opens == 3 && closes == 2);
    CHECK(dd.DxgkDdiQueryChildRelations(adapter, children, sizeof(children[0])) == STATUS_BUFFER_TOO_SMALL);
    CHECK(dd.DxgkDdiQueryChildRelations(adapter, children, sizeof(children)) == STATUS_SUCCESS);
    CHECK(children[0].ChildDeviceType == TypeVideoOutput && children[1].ChildDeviceType == TypeUninitialized);
    child.ChildUid = children[0].ChildUid;
    child.Type = StatusConnection;
    CHECK(dd.DxgkDdiQueryChildStatus(adapter, &child, TRUE) == STATUS_SUCCESS && child.HotPlug.Connected);
    child.ChildUid++;
    CHECK(dd.DxgkDdiQueryChildStatus(adapter, &child, TRUE) == STATUS_NO_SUCH_DEVICE);

    query.Type = DXGKQAITYPE_DRIVERCAPS;
    query.pOutputData = &caps;
    query.OutputDataSize = sizeof(caps) - 1;
    CHECK(dd.DxgkDdiQueryAdapterInfo(adapter, &query) == STATUS_BUFFER_TOO_SMALL);
    query.OutputDataSize = sizeof(caps);
    CHECK(dd.DxgkDdiQueryAdapterInfo(adapter, &query) == STATUS_SUCCESS);
    CHECK(caps.WDDMVersion == DXGKDDI_WDDMv1_2 && !caps.SupportNonVGA);

    CHECK(dd.DxgkDdiSetPowerState(adapter, DISPLAY_ADAPTER_HW_ID, PowerDeviceD3, PowerActionSleep) == STATUS_SUCCESS);
    CHECK(powerCalls == 1 && mockPowerState == PowerDeviceD3);
    CHECK(dd.DxgkDdiSetPowerState(adapter, children[0].ChildUid, PowerDeviceD0, PowerActionNone) == STATUS_SUCCESS);
    CHECK(powerCalls == 2 && mockPowerState == PowerDeviceD0);
    CHECK(dd.DxgkDdiSetPowerState(adapter, 1, PowerDeviceD3, PowerActionNone) == STATUS_SUCCESS && powerCalls == 2);

    present.pSource = &pixel;
    present.VidPnSourceId = 1;
    CHECK(dd.DxgkDdiPresentDisplayOnly(adapter, &present) == STATUS_GRAPHICS_INVALID_VIDEO_PRESENT_SOURCE);
    present.VidPnSourceId = 0;
    CHECK(dd.DxgkDdiPresentDisplayOnly(adapter, &present) == STATUS_DEVICE_NOT_READY && presents == 0);
    puts("PASS: mock source/child, display caps, D0/D3 and present gating prior to commit");

    CHECK(dd.DxgkDdiStopDevice(adapter) == STATUS_SUCCESS);
    CHECK(dd.DxgkDdiStopDevice(adapter) == STATUS_SUCCESS && closes == 3);
    CHECK(dd.DxgkDdiPresentDisplayOnly(adapter, &present) == STATUS_DEVICE_NOT_READY && presents == 0);
    CHECK(dd.DxgkDdiQueryChildRelations(adapter, children, sizeof(children)) == STATUS_DEVICE_NOT_READY);
    CHECK(dd.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &targets) == STATUS_SUCCESS);
    CHECK(dd.DxgkDdiRemoveDevice(adapter) == STATUS_SUCCESS);
    CHECK(opens == 4 && closes == 4 && allocs == 1 && frees == 1);
    puts("PASS: stop is idempotent, restart works, remove releases one allocation and the display exactly once");
    return TestNativeFramebuffer(&dxgk, &start);
}
