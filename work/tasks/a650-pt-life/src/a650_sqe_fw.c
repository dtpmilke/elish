#include "a650_windows_io.h"

NTSTATUS ElishValidateSqeFirmware(const uint8_t *image, SIZE_T image_bytes)
{
    ULONG prefix, descriptor;
    if (!image || image_bytes != ELISH_SQE_IMAGE_BYTES)
        return STATUS_INVALID_IMAGE_FORMAT;
    RtlCopyMemory(&prefix, image, sizeof(prefix));
    RtlCopyMemory(&descriptor, image + sizeof(prefix), sizeof(descriptor));
    /* This layout is for the pinned linux-firmware 20260221 image. */
    if (prefix || descriptor != 0x016dd112u)
        return STATUS_INVALID_IMAGE_FORMAT;
    return STATUS_SUCCESS;
}


