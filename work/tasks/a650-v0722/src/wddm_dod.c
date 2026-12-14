#include "a650_vidpn.h"

#define ELISH_DOD_TAG 'doLE'
static DXGKDDI_ADD_DEVICE ElishDodAdd;
static DXGKDDI_START_DEVICE ElishDodStart;
static DXGKDDI_STOP_DEVICE ElishDodStop;
static DXGKDDI_STOP_DEVICE_AND_RELEASE_POST_DISPLAY_OWNERSHIP ElishDodReleasePost;
static DXGKDDI_REMOVE_DEVICE ElishDodRemove;
static DXGKDDI_UNLOAD ElishDodUnload;
static DXGKDDI_RESET_DEVICE ElishDodReset;
static DXGKDDI_DISPATCH_IO_REQUEST ElishDodDispatch;
static DXGKDDI_QUERY_CHILD_RELATIONS ElishDodChildren;
static DXGKDDI_QUERY_CHILD_STATUS ElishDodChildStatus;
static DXGKDDI_QUERY_DEVICE_DESCRIPTOR ElishDodDescriptor;
static DXGKDDI_SET_POWER_STATE ElishDodPower;
static DXGKDDI_QUERYADAPTERINFO ElishDodQueryAdapterInfo;
static DXGKDDI_PRESENTDISPLAYONLY ElishDodPresent;

_Use_decl_annotations_
static NTSTATUS ElishDodAdd(CONST PDEVICE_OBJECT pdo, PVOID *context)
{
    *context = NULL;
    ElishDod *adapter = ExAllocatePool2(POOL_FLAG_NON_PAGED, sizeof(*adapter), ELISH_DOD_TAG);
    if (!adapter)
        return STATUS_INSUFFICIENT_RESOURCES;
    adapter->pdo = pdo;
    *context = adapter;
    return STATUS_SUCCESS;
}

_Use_decl_annotations_
static NTSTATUS ElishDodStart(CONST PVOID context, PDXGK_START_INFO start,
                              PDXGKRNL_INTERFACE dxgk, PULONG sources, PULONG children)
{
    ElishDod *adapter = context;
    DXGK_DEVICE_INFO info = {0};
    ElishDisplay display = {0};

    UNREFERENCED_PARAMETER(start);
    *sources = 0;
    *children = 0;
    if (adapter->display.close)
        return STATUS_INVALID_DEVICE_STATE;
    if (!dxgk->DxgkCbGetDeviceInformation)
        return STATUS_NOT_SUPPORTED;

    NTSTATUS status = dxgk->DxgkCbGetDeviceInformation(dxgk->DeviceHandle, &info);
    if (!NT_SUCCESS(status))
        return status;
    if (info.PhysicalDeviceObject != adapter->pdo)
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    status = ElishOpenA650Display(dxgk, adapter->pdo, &display);
    if (NT_SUCCESS(status) && (!display.close || !display.set_power || !display.present))
        status = STATUS_DEVICE_CONFIGURATION_ERROR;
    if (!NT_SUCCESS(status)) {
        if (display.close)
            display.close(display.context);
        return status;
    }

    adapter->display = display;
    adapter->queryVidPn = dxgk->DxgkCbQueryVidPnInterface;
    *sources = 1;
    *children = 1;
    return STATUS_SUCCESS;
}

_Use_decl_annotations_
static NTSTATUS ElishDodStop(CONST PVOID context)
{
    ElishDod *adapter = context;
    ElishDisplay display = adapter->display;
    RtlZeroMemory(&adapter->display, sizeof(adapter->display));
    adapter->queryVidPn = NULL;
    adapter->committed = FALSE;
    InterlockedExchange(&adapter->visible, 0);
    if (display.close)
        display.close(display.context);
    return STATUS_SUCCESS;
}

_Use_decl_annotations_
static NTSTATUS ElishDodReleasePost(PVOID context, D3DDDI_VIDEO_PRESENT_TARGET_ID target,
                                    PDXGK_DISPLAY_INFORMATION info)
{
    const ElishDod *adapter = context;
    RtlZeroMemory(info, sizeof(*info));
    if (target != ELISH_DOD_TARGET || !adapter->display.post.Width)
        return STATUS_NOT_SUPPORTED;
    *info = adapter->display.post;
    ElishTracePostHandoff("release", adapter->pdo, NULL, STATUS_SUCCESS, info, (SIZE_T)info->Pitch * info->Height);
    return ElishDodStop(context);
}

_Use_decl_annotations_
static NTSTATUS ElishDodRemove(CONST PVOID context)
{
    NTSTATUS status = ElishDodStop(context);
    ExFreePoolWithTag(context, ELISH_DOD_TAG);
    return status;
}

static VOID ElishDodUnload(VOID)
{
}

static VOID ElishDodReset(CONST PVOID context)
{
    UNREFERENCED_PARAMETER(context);
}

_Use_decl_annotations_
static NTSTATUS ElishDodDispatch(CONST PVOID context, ULONG source, PVIDEO_REQUEST_PACKET request)
{
    UNREFERENCED_PARAMETER(context);
    UNREFERENCED_PARAMETER(source);
    UNREFERENCED_PARAMETER(request);
    return STATUS_NOT_SUPPORTED;
}

_Use_decl_annotations_
static NTSTATUS ElishDodChildren(CONST PVOID context, PDXGK_CHILD_DESCRIPTOR children, ULONG size)
{
    const ElishDod *adapter = context;
    if (!adapter->display.close)
        return STATUS_DEVICE_NOT_READY;
    if (size < 2 * sizeof(*children))
        return STATUS_BUFFER_TOO_SMALL;

    RtlZeroMemory(children, 2 * sizeof(*children));
    children[0].ChildDeviceType = TypeVideoOutput;
    children[0].ChildUid = ELISH_DOD_TARGET;
    children[0].AcpiUid = adapter->display.post.AcpiId;
    children[0].ChildCapabilities.HpdAwareness = HpdAwarenessAlwaysConnected;
    children[0].ChildCapabilities.Type.VideoOutput.InterfaceTechnology = D3DKMDT_VOT_INTERNAL;
    children[0].ChildCapabilities.Type.VideoOutput.MonitorOrientationAwareness =
        D3DKMDT_MOA_NONE;
    return STATUS_SUCCESS;
}

_Use_decl_annotations_
static NTSTATUS ElishDodChildStatus(CONST PVOID context, PDXGK_CHILD_STATUS child, BOOLEAN nonDestructive)
{
    const ElishDod *adapter = context;
    UNREFERENCED_PARAMETER(nonDestructive);
    if (!adapter->display.close || child->ChildUid != ELISH_DOD_TARGET)
        return STATUS_NO_SUCH_DEVICE;
    if (child->Type != StatusConnection)
        return STATUS_NOT_SUPPORTED;
    child->HotPlug.Connected = TRUE;
    return STATUS_SUCCESS;
}

_Use_decl_annotations_
static NTSTATUS ElishDodDescriptor(CONST PVOID context, ULONG child, PDXGK_DEVICE_DESCRIPTOR descriptor)
{
    UNREFERENCED_PARAMETER(context);
    UNREFERENCED_PARAMETER(child);
    UNREFERENCED_PARAMETER(descriptor);
    return STATUS_MONITOR_NO_DESCRIPTOR;
}

_Use_decl_annotations_
static NTSTATUS ElishDodPower(CONST PVOID context, ULONG device, DEVICE_POWER_STATE state, POWER_ACTION action)
{
    ElishDod *adapter = context;
    if (adapter->display.set_power && (device == DISPLAY_ADAPTER_HW_ID || device == ELISH_DOD_TARGET)) {
        adapter->display.set_power(adapter->display.context, device, state, action);
        if (state != PowerDeviceD0) {
            adapter->display.post.Width = 0;
            adapter->committed = FALSE;
        }
    }
    return STATUS_SUCCESS;
}

_Use_decl_annotations_
static NTSTATUS APIENTRY ElishDodQueryAdapterInfo(CONST HANDLE adapter, const DXGKARG_QUERYADAPTERINFO *query)
{
    UNREFERENCED_PARAMETER(adapter);
    if (query->Type != DXGKQAITYPE_DRIVERCAPS)
        return STATUS_NOT_SUPPORTED;
    if (!query->pOutputData || query->OutputDataSize < sizeof(DXGK_DRIVERCAPS))
        return STATUS_BUFFER_TOO_SMALL;

    DXGK_DRIVERCAPS *caps = query->pOutputData;
    RtlZeroMemory(caps, sizeof(*caps));
    caps->WDDMVersion = DXGKDDI_WDDMv1_2;
    caps->HighestAcceptableAddress.QuadPart = -1;
    /* SupportNonVGA stays clear until POST handoff and system display exist. */
    return STATUS_SUCCESS;
}

_Use_decl_annotations_
static NTSTATUS APIENTRY ElishDodPresent(CONST HANDLE context, const DXGKARG_PRESENT_DISPLAYONLY *args)
{
    ElishDod *adapter = context;
    if (!adapter->display.present)
        return STATUS_DEVICE_NOT_READY;
    if (args->VidPnSourceId != ELISH_DOD_SOURCE)
        return STATUS_GRAPHICS_INVALID_VIDEO_PRESENT_SOURCE;
    if (!adapter->committed)
        return STATUS_DEVICE_NOT_READY;
    if (!InterlockedCompareExchange(&adapter->visible, 0, 0))
        return STATUS_SUCCESS;
    return adapter->display.present(adapter->display.context, args);
}

NTSTATUS DriverEntry(_In_ PDRIVER_OBJECT driver, _In_ PUNICODE_STRING registry)
{
    KMDDOD_INITIALIZATION_DATA init = {0};
    init.Version = DXGKDDI_INTERFACE_VERSION_WIN8;
    init.DxgkDdiAddDevice = ElishDodAdd;
    init.DxgkDdiStartDevice = ElishDodStart;
    init.DxgkDdiStopDevice = ElishDodStop;
    init.DxgkDdiStopDeviceAndReleasePostDisplayOwnership = ElishDodReleasePost;
    init.DxgkDdiRemoveDevice = ElishDodRemove;
    init.DxgkDdiUnload = ElishDodUnload;
    init.DxgkDdiResetDevice = ElishDodReset;
    init.DxgkDdiDispatchIoRequest = ElishDodDispatch;
    init.DxgkDdiQueryChildRelations = ElishDodChildren;
    init.DxgkDdiQueryChildStatus = ElishDodChildStatus;
    init.DxgkDdiQueryDeviceDescriptor = ElishDodDescriptor;
    init.DxgkDdiSetPowerState = ElishDodPower;
    init.DxgkDdiQueryAdapterInfo = ElishDodQueryAdapterInfo;
    init.DxgkDdiIsSupportedVidPn = ElishDodIsSupportedVidPn;
    init.DxgkDdiRecommendFunctionalVidPn = ElishDodRecommend;
    init.DxgkDdiEnumVidPnCofuncModality = ElishDodEnumModes;
    init.DxgkDdiCommitVidPn = ElishDodCommit;
    init.DxgkDdiUpdateActiveVidPnPresentPath = ElishDodUpdatePath;
    init.DxgkDdiRecommendMonitorModes = ElishDodMonitorModes;
    init.DxgkDdiSetVidPnSourceVisibility = ElishDodVisibility;
    init.DxgkDdiPresentDisplayOnly = ElishDodPresent;
    return DxgkInitializeDisplayOnlyDriver(driver, registry, &init);
}
