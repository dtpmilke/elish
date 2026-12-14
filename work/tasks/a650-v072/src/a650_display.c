#include "a650_display.h"

#define ELISH_FB_TAG 'bfLE'
#define ELISH_PIXEL_BYTES 4u
#define ELISH_MAX_FB_BYTES (64u * 1024u * 1024u)

typedef struct ElishFramebuffer {
    DXGK_DISPLAY_INFORMATION mode;
    UCHAR *pixels;
    SIZE_T size;
    BOOLEAN suspended;
    FAST_MUTEX presentLock;
} ElishFramebuffer;

static void CloseFramebuffer(void *context)
{
    ElishFramebuffer *fb = context;
    MmUnmapIoSpace(fb->pixels, fb->size);
    ExFreePoolWithTag(fb, ELISH_FB_TAG);
}

static void SetFramebufferPower(void *context, ULONG device, DEVICE_POWER_STATE state, POWER_ACTION action)
{
    ElishFramebuffer *fb = context;
    UNREFERENCED_PARAMETER(device);
    UNREFERENCED_PARAMETER(action);

    /* A resume can replace the firmware mode. Keep the mapping quiesced
       until Stop/Start acquires a fresh descriptor. */
    if (state != PowerDeviceD0)
        fb->suspended = TRUE;
}

static BOOLEAN RectFits(const ElishFramebuffer *fb, const RECT *rect)
{
    return rect->left >= 0 && rect->top >= 0 &&
           rect->right > rect->left && rect->bottom > rect->top &&
           (ULONG)rect->right <= fb->mode.Width && (ULONG)rect->bottom <= fb->mode.Height;
}

static SIZE_T PixelOffset(ULONG pitch, LONG x, LONG y)
{
    return (SIZE_T)y * pitch + (SIZE_T)x * ELISH_PIXEL_BYTES;
}

static void CopyMove(ElishFramebuffer *fb, const D3DKMT_MOVE_RECT *move)
{
    const RECT *rect = &move->DestRect;
    const POINT *origin = &move->SourcePoint;
    const LONG height = rect->bottom - rect->top;
    const SIZE_T bytes = (SIZE_T)(rect->right - rect->left) * ELISH_PIXEL_BYTES;
    const ULONG pitch = fb->mode.Pitch;

    for (LONG row = 0; row < height; ++row) {
        const LONG y = rect->top > origin->y ? height - 1 - row : row;
        RtlMoveMemory(fb->pixels + PixelOffset(pitch, rect->left, rect->top + y),
                      fb->pixels + PixelOffset(pitch, origin->x, origin->y + y), bytes);
    }
}

static NTSTATUS PresentFramebuffer(void *context, const DXGKARG_PRESENT_DISPLAYONLY *args)
{
    ElishFramebuffer *fb = context;
    if (fb->suspended)
        return STATUS_DEVICE_NOT_READY;
    if (args->Flags.Rotate)
        return STATUS_NOT_SUPPORTED;
    if ((args->NumMoves && !args->pMoves) ||
        (args->NumDirtyRects && (!args->pDirtyRect || !args->pSource ||
         args->BytesPerPixel != ELISH_PIXEL_BYTES || args->Pitch <= 0 ||
         (ULONG)args->Pitch < fb->mode.Width * ELISH_PIXEL_BYTES)))
        return STATUS_INVALID_PARAMETER;

    for (ULONG i = 0; i < args->NumMoves; ++i) {
        const D3DKMT_MOVE_RECT *move = &args->pMoves[i];
        const RECT *rect = &move->DestRect;
        if (!RectFits(fb, rect) || move->SourcePoint.x < 0 || move->SourcePoint.y < 0 ||
            (ULONG)move->SourcePoint.x > fb->mode.Width - (ULONG)(rect->right - rect->left) ||
            (ULONG)move->SourcePoint.y > fb->mode.Height - (ULONG)(rect->bottom - rect->top))
            return STATUS_INVALID_PARAMETER;
    }
    for (ULONG i = 0; i < args->NumDirtyRects; ++i) {
        if (!RectFits(fb, &args->pDirtyRect[i]))
            return STATUS_INVALID_PARAMETER;
    }

    /* Present runs at PASSIVE_LEVEL. Do not raise IRQL while reading pixels. */
    KeEnterCriticalRegion();
    ExAcquireFastMutexUnsafe(&fb->presentLock);
    for (ULONG i = 0; i < args->NumMoves; ++i)
        CopyMove(fb, &args->pMoves[i]);
    for (ULONG i = 0; i < args->NumDirtyRects; ++i) {
        const RECT *rect = &args->pDirtyRect[i];
        const SIZE_T bytes = (SIZE_T)(rect->right - rect->left) * ELISH_PIXEL_BYTES;
        for (LONG y = rect->top; y < rect->bottom; ++y) {
            RtlCopyMemory(fb->pixels + PixelOffset(fb->mode.Pitch, rect->left, y),
                          (const UCHAR *)args->pSource + PixelOffset((ULONG)args->Pitch, rect->left, y),
                          bytes);
        }
    }
    KeMemoryBarrier();
    ExReleaseFastMutexUnsafe(&fb->presentLock);
    KeLeaveCriticalRegion();
    return STATUS_SUCCESS;
}

#if defined(ELISH_LOG_POST_HANDOFF)
void ElishTracePostHandoff(const char *stage, PDEVICE_OBJECT pdo, HANDLE device, NTSTATUS status,
                           const DXGK_DISPLAY_INFORMATION *mode, SIZE_T bytes)
{
    DbgPrintEx(DPFLTR_IHVVIDEO_ID, DPFLTR_ERROR_LEVEL,
               "ELISH_GPU0_POST %s pdo=%p device=%p status=0x%08lX mode=%lux%lu pitch=%lu format=%lu phys=0x%I64X target=0x%08lX acpi=0x%08lX bytes=%Iu\n",
               stage, (PVOID)pdo, (PVOID)device, (ULONG)status, mode->Width, mode->Height, mode->Pitch,
               (ULONG)mode->ColorFormat, (ULONGLONG)mode->PhysicAddress.QuadPart,
               mode->TargetId, mode->AcpiId, bytes);
}
#endif

NTSTATUS ElishOpenA650Display(const DXGKRNL_INTERFACE *dxgk, PDEVICE_OBJECT pdo, ElishDisplay *display)
{
    DXGK_DISPLAY_INFORMATION mode = {0};
    UNREFERENCED_PARAMETER(pdo);
    if (!dxgk->DxgkCbAcquirePostDisplayOwnership) {
        ElishTracePostHandoff("callback-missing", pdo, dxgk->DeviceHandle, STATUS_NOT_SUPPORTED, &mode, 0);
        return STATUS_NOT_SUPPORTED;
    }
    NTSTATUS status = dxgk->DxgkCbAcquirePostDisplayOwnership(dxgk->DeviceHandle, &mode);
    ElishTracePostHandoff("acquire", pdo, dxgk->DeviceHandle, status, &mode, 0);
    if (!NT_SUCCESS(status))
        return status;
    if (!mode.Width || !mode.Height || !mode.Pitch || mode.PhysicAddress.QuadPart <= 0 ||
        mode.Width > mode.Pitch / ELISH_PIXEL_BYTES ||
        mode.Height > ELISH_MAX_FB_BYTES / mode.Pitch ||
        (mode.ColorFormat != D3DDDIFMT_X8R8G8B8 && mode.ColorFormat != D3DDDIFMT_A8R8G8B8) ||
        (mode.TargetId != 0 && mode.TargetId != D3DDDI_ID_UNINITIALIZED)) {
        ElishTracePostHandoff("descriptor-rejected", pdo, dxgk->DeviceHandle, STATUS_DEVICE_CONFIGURATION_ERROR, &mode, 0);
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    }

    SIZE_T size = (SIZE_T)mode.Pitch * mode.Height;
    if ((ULONGLONG)mode.PhysicAddress.QuadPart > (ULONGLONG)MAXLONGLONG - size) {
        ElishTracePostHandoff("descriptor-rejected", pdo, dxgk->DeviceHandle, STATUS_DEVICE_CONFIGURATION_ERROR, &mode, size);
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    }

    ElishFramebuffer *fb = ExAllocatePool2(POOL_FLAG_NON_PAGED, sizeof(*fb), ELISH_FB_TAG);
    if (!fb) {
        ElishTracePostHandoff("allocation-failed", pdo, dxgk->DeviceHandle, STATUS_INSUFFICIENT_RESOURCES, &mode, size);
        return STATUS_INSUFFICIENT_RESOURCES;
    }
    fb->pixels = MmMapIoSpaceEx(mode.PhysicAddress, size, PAGE_READWRITE | PAGE_WRITECOMBINE);
    if (!fb->pixels) {
        ElishTracePostHandoff("map-failed", pdo, dxgk->DeviceHandle, STATUS_INSUFFICIENT_RESOURCES, &mode, size);
        ExFreePoolWithTag(fb, ELISH_FB_TAG);
        return STATUS_INSUFFICIENT_RESOURCES;
    }

    ExInitializeFastMutex(&fb->presentLock);
    mode.TargetId = 0;
    fb->mode = mode;
    fb->size = size;
    display->context = fb;
    display->post = mode;
    display->close = CloseFramebuffer;
    display->set_power = SetFramebufferPower;
    display->present = PresentFramebuffer;
    ElishTracePostHandoff("mapped", pdo, dxgk->DeviceHandle, STATUS_SUCCESS, &mode, size);
    return STATUS_SUCCESS;
}
