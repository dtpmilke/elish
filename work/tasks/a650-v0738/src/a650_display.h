#ifndef ELISH_A650_DISPLAY_H
#define ELISH_A650_DISPLAY_H

#include <ntddk.h>
#include <dispmprt.h>

typedef struct ElishDisplay {
    void *context;
    DXGK_DISPLAY_INFORMATION post;
    void (*close)(void *context);
    void (*set_power)(void *context, ULONG device, DEVICE_POWER_STATE state, POWER_ACTION action);
    /* Present is synchronous; the provider serializes access to its scanout. */
    NTSTATUS (*present)(void *context, const DXGKARG_PRESENT_DISPLAYONLY *args);
} ElishDisplay;

/* Any state acquired even on failure must be returned with its close callback. */
NTSTATUS ElishOpenA650Display(const DXGKRNL_INTERFACE *dxgk, PDEVICE_OBJECT pdo, ElishDisplay *display);

#if defined(ELISH_LOG_POST_HANDOFF)
void ElishTracePostHandoff(const char *stage, PDEVICE_OBJECT pdo, HANDLE device, NTSTATUS status,
                           const DXGK_DISPLAY_INFORMATION *mode, SIZE_T bytes);
#else
#define ElishTracePostHandoff(stage, pdo, device, status, mode, bytes) ((void)0)
#endif

#endif
