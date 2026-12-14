#ifndef ELISH_A650_DRIVER_FIRMWARE_H
#define ELISH_A650_DRIVER_FIRMWARE_H

#include <ntddk.h>
#include <stdint.h>

/* Single owner. Zero-initialize before first use, serialize acquire/release,
   and finish using all borrowed image pointers before release. */
typedef struct ElishA650DriverFirmware {
    uint8_t *gmu_image;
    uint8_t *sqe_image;
    ULONG gmu_image_bytes;
    ULONG sqe_image_bytes;
} ElishA650DriverFirmware;

NTSTATUS ElishAcquireDriverFirmware(PDRIVER_OBJECT driver, ElishA650DriverFirmware *firmware);
void ElishReleaseDriverFirmware(ElishA650DriverFirmware *firmware);
NTSTATUS ElishCheckDriverFirmware(PDRIVER_OBJECT driver);

#endif
