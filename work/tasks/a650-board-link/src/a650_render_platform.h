#ifndef ELISH_A650_RENDER_PLATFORM_H
#define ELISH_A650_RENDER_PLATFORM_H

#include <ntddk.h>
#include <dispmprt.h>
#include "a650_engine.h"

#include "a650_driver_firmware.h"

#define ELISH_POWER_COUNT 12u
#define ELISH_POWER_ALL ((1u << ELISH_POWER_COUNT) - 1u)
/* Immutable, nonpaged and valid from AddDevice through RemoveDevice.
   The synchronous transition callback must be safe at DISPATCH_LEVEL,
   save/restore context, and never call Active or take the adapter lock. */
typedef struct ElishRuntimeProfile {
    PDEVICE_OBJECT pdo;
    /* Immutable, board-supplied CMD DB snapshot; never read from user memory. */
    const uint8_t *icb_snapshot;
    size_t icb_snapshot_size;
    DXGK_POWER_RUNTIME_COMPONENT component[ELISH_POWER_COUNT];
    /* A set bit certifies an explicitly supplied list, including an
       explicitly empty list. Absence of provider evidence is NOT empty. */
    ULONG providers_known;
    UINT initial[ELISH_POWER_COUNT];
    /* Return exact success only after commit. Negative results require
       rollback to 'from'. No deferred work is allowed on this path. */
    NTSTATUS (*transition)(PDEVICE_OBJECT pdo, UINT index, UINT from, UINT to);
    struct ElishBoardPort *native_port;
    /* Referenced by the platform through final interface rundown. */
    PDEVICE_OBJECT mmu1_pdo;
} ElishRuntimeProfile;
/* Own lower-stack interface. Query transfers one reference covering the
   immutable profile and its exclusive native port up to RemoveDevice. */
static const GUID ElishRuntimeGuid =
    {0x01a270b6,0x802d,0x7dc7,{0x8b,0x8a,0x30,0x07,0xd3,0xa0,0x8c,0x56}};
/* v12 includes ARC performance storage and four per-port HFI commands. */
#define ELISH_RUNTIME_VERSION 12u
typedef struct ElishRuntimeInterface {
    INTERFACE header;
    const ElishRuntimeProfile *profile;
} ElishRuntimeInterface;
NTSTATUS ElishQueryRuntime(PDEVICE_OBJECT pdo, ElishRuntimeInterface *binding);
void ElishReleaseRuntime(ElishRuntimeInterface *binding);
NTSTATUS ElishAcquireA650Port(PDRIVER_OBJECT driver, const DXGK_DEVICE_INFO *info, const ElishRuntimeProfile *runtime,
                             const DXGKRNL_INTERFACE *dxgk, A650HardwarePort *port,
                             ElishA650DriverFirmware *owner);
NTSTATUS ElishOpenRenderPlatform(PDRIVER_OBJECT driver, const DXGK_DEVICE_INFO *info, const ElishRuntimeProfile *runtime,
                                const DXGKRNL_INTERFACE *dxgk, A650Engine *engine,
                                A650RenderBackend *backend, ElishA650DriverFirmware *owner);

#endif

