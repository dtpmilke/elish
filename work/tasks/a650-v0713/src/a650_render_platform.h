#ifndef ELISH_A650_RENDER_PLATFORM_H
#define ELISH_A650_RENDER_PLATFORM_H

#include <ntddk.h>
#include <dispmprt.h>
#include "a650_engine.h"

#include "a650_driver_firmware.h"

#define ELISH_POWER_COUNT 12u
/* Immutable, nonpaged and valid from AddDevice through RemoveDevice.
   The synchronous transition callback must be safe at DISPATCH_LEVEL,
   save/restore context, and never call Active or take the adapter lock. */
typedef struct ElishRuntimeProfile {
    PDEVICE_OBJECT pdo;
    DXGK_POWER_RUNTIME_COMPONENT component[ELISH_POWER_COUNT];
    UINT initial[ELISH_POWER_COUNT];
    NTSTATUS (*transition)(PDEVICE_OBJECT pdo, UINT index, UINT from, UINT to);
} ElishRuntimeProfile;
const ElishRuntimeProfile *ElishRuntimeForPdo(PDEVICE_OBJECT pdo);
NTSTATUS ElishAcquireA650Port(PDRIVER_OBJECT driver, const DXGK_DEVICE_INFO *info,
                             const DXGKRNL_INTERFACE *dxgk, A650HardwarePort *port,
                             ElishA650DriverFirmware *owner);
NTSTATUS ElishOpenRenderPlatform(PDRIVER_OBJECT driver, const DXGK_DEVICE_INFO *info,
                                const DXGKRNL_INTERFACE *dxgk, A650Engine *engine,
                                A650RenderBackend *backend, ElishA650DriverFirmware *owner);

#endif
