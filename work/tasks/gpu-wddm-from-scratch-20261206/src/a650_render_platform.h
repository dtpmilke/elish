#ifndef ELISH_A650_RENDER_PLATFORM_H
#define ELISH_A650_RENDER_PLATFORM_H

#include <ntddk.h>
#include <dispmprt.h>
#include "a650_engine.h"

NTSTATUS ElishCheckDriverFirmware(PDRIVER_OBJECT driver);
NTSTATUS ElishAcquireA650Port(PDRIVER_OBJECT driver, const DXGK_DEVICE_INFO *info,
                             const DXGKRNL_INTERFACE *dxgk, A650HardwarePort *port);
NTSTATUS ElishOpenRenderPlatform(PDRIVER_OBJECT driver, const DXGK_DEVICE_INFO *info,
                                const DXGKRNL_INTERFACE *dxgk, A650Engine *engine,
                                A650RenderBackend *backend);

#endif
