#include "a650_vidpn.h"

typedef struct ElishVidPn {
    D3DKMDT_HVIDPN handle;
    const DXGK_VIDPN_INTERFACE *ops;
    D3DKMDT_HVIDPNTOPOLOGY topology;
    const DXGK_VIDPNTOPOLOGY_INTERFACE *paths;
    SIZE_T count;
    D3DKMDT_VIDPN_PRESENT_PATH path;
} ElishVidPn;

static BOOLEAN PanelSize(UINT width, UINT height)
{
    return width == ELISH_PANEL_WIDTH && height == ELISH_PANEL_HEIGHT;
}

static BOOLEAN PanelReady(const ElishDod *adapter)
{
    return PanelSize(adapter->display.post.Width, adapter->display.post.Height);
}

static BOOLEAN PathSupported(const D3DKMDT_VIDPN_PRESENT_PATH *path, BOOLEAN pinned)
{
    const D3DKMDT_VIDPN_PRESENT_PATH_TRANSFORMATION *t = &path->ContentTransformation;
    return path->VidPnSourceId == ELISH_DOD_SOURCE && path->VidPnTargetId == ELISH_DOD_TARGET &&
           (t->Scaling == D3DKMDT_VPPS_IDENTITY || t->Scaling == D3DKMDT_VPPS_NOTSPECIFIED || (!pinned && t->Scaling == D3DKMDT_VPPS_UNPINNED)) &&
           (t->Rotation == D3DKMDT_VPPR_IDENTITY || t->Rotation == D3DKMDT_VPPR_NOTSPECIFIED || (!pinned && t->Rotation == D3DKMDT_VPPR_UNPINNED)) &&
           (path->GammaRamp.Type == D3DDDI_GAMMARAMP_DEFAULT ||
            (!pinned && path->GammaRamp.Type == D3DDDI_GAMMARAMP_UNINITIALIZED));
}

static NTSTATUS ReadVidPn(const ElishDod *adapter, D3DKMDT_HVIDPN handle, ElishVidPn *vidpn)
{
    if (!adapter->queryVidPn)
        return STATUS_DEVICE_NOT_READY;

    vidpn->handle = handle;
    NTSTATUS status = adapter->queryVidPn(handle, DXGK_VIDPN_INTERFACE_VERSION_V1, &vidpn->ops);
    if (!NT_SUCCESS(status))
        return status;
    status = vidpn->ops->pfnGetTopology(handle, &vidpn->topology, &vidpn->paths);
    if (!NT_SUCCESS(status))
        return status;
    status = vidpn->paths->pfnGetNumPaths(vidpn->topology, &vidpn->count);
    if (!NT_SUCCESS(status) || vidpn->count != 1)
        return status;

    const D3DKMDT_VIDPN_PRESENT_PATH *path = NULL;
    status = vidpn->paths->pfnAcquireFirstPathInfo(vidpn->topology, &path);
    if (status != STATUS_SUCCESS)
        return NT_SUCCESS(status) ? STATUS_GRAPHICS_INVALID_VIDPN_TOPOLOGY : status;
    vidpn->path = *path;
    return vidpn->paths->pfnReleasePathInfo(vidpn->topology, path);
}

static void PanelSignal(D3DKMDT_VIDEO_SIGNAL_INFO *signal)
{
    RtlZeroMemory(signal, sizeof(*signal));
    signal->VideoStandard = D3DKMDT_VSS_OTHER;
    signal->TotalSize.cx = ELISH_PANEL_WIDTH;
    signal->TotalSize.cy = ELISH_PANEL_HEIGHT;
    signal->ActiveSize = signal->TotalSize;
    signal->VSyncFreq.Numerator = D3DKMDT_FREQUENCY_NOTSPECIFIED;
    signal->VSyncFreq.Denominator = D3DKMDT_FREQUENCY_NOTSPECIFIED;
    signal->HSyncFreq = signal->VSyncFreq;
    signal->PixelRate = D3DKMDT_FREQUENCY_NOTSPECIFIED;
    signal->ScanLineOrdering = D3DDDI_VSSLO_PROGRESSIVE;
}

static NTSTATUS CheckPinnedSource(const ElishVidPn *vidpn, BOOLEAN *pinned)
{
    D3DKMDT_HVIDPNSOURCEMODESET set;
    const DXGK_VIDPNSOURCEMODESET_INTERFACE *ops;
    const D3DKMDT_VIDPN_SOURCE_MODE *mode = NULL;
    NTSTATUS status = vidpn->ops->pfnAcquireSourceModeSet(vidpn->handle, ELISH_DOD_SOURCE, &set, &ops);
    if (!NT_SUCCESS(status))
        return status;
    status = ops->pfnAcquirePinnedModeInfo(set, &mode);
    if (NT_SUCCESS(status) && mode) {
        const D3DKMDT_GRAPHICS_RENDERING_FORMAT *f = &mode->Format.Graphics;
        *pinned = TRUE;
        if (mode->Type != D3DKMDT_RMT_GRAPHICS ||
            !PanelSize(f->PrimSurfSize.cx, f->PrimSurfSize.cy) ||
            !PanelSize(f->VisibleRegionSize.cx, f->VisibleRegionSize.cy) ||
            f->Stride < ELISH_PANEL_WIDTH * 4 ||
            f->PixelFormat != D3DDDIFMT_A8R8G8B8 || f->PixelValueAccessMode != D3DKMDT_PVAM_DIRECT)
            status = STATUS_GRAPHICS_INVALID_VIDEO_PRESENT_SOURCE_MODE;
        NTSTATUS release = ops->pfnReleaseModeInfo(set, mode);
        if (NT_SUCCESS(status))
            status = release;
    }
    NTSTATUS release = vidpn->ops->pfnReleaseSourceModeSet(vidpn->handle, set);
    return NT_SUCCESS(status) ? release : status;
}

static NTSTATUS CheckPinnedTarget(const ElishVidPn *vidpn, BOOLEAN *pinned)
{
    D3DKMDT_HVIDPNTARGETMODESET set;
    const DXGK_VIDPNTARGETMODESET_INTERFACE *ops;
    const D3DKMDT_VIDPN_TARGET_MODE *mode = NULL;
    NTSTATUS status = vidpn->ops->pfnAcquireTargetModeSet(vidpn->handle, ELISH_DOD_TARGET, &set, &ops);
    if (!NT_SUCCESS(status))
        return status;
    status = ops->pfnAcquirePinnedModeInfo(set, &mode);
    if (NT_SUCCESS(status) && mode) {
        const D3DKMDT_VIDEO_SIGNAL_INFO *signal = &mode->VideoSignalInfo;
        *pinned = TRUE;
        if (!PanelSize(signal->ActiveSize.cx, signal->ActiveSize.cy) ||
            !PanelSize(signal->TotalSize.cx, signal->TotalSize.cy) ||
            signal->PixelRate != D3DKMDT_FREQUENCY_NOTSPECIFIED ||
            signal->ScanLineOrdering != D3DDDI_VSSLO_PROGRESSIVE)
            status = STATUS_GRAPHICS_INVALID_VIDEO_PRESENT_TARGET_MODE;
        NTSTATUS release = ops->pfnReleaseModeInfo(set, mode);
        if (NT_SUCCESS(status))
            status = release;
    }
    NTSTATUS release = vidpn->ops->pfnReleaseTargetModeSet(vidpn->handle, set);
    return NT_SUCCESS(status) ? release : status;
}

static NTSTATUS OfferSource(const ElishVidPn *vidpn)
{
    D3DKMDT_HVIDPNSOURCEMODESET set;
    const DXGK_VIDPNSOURCEMODESET_INTERFACE *ops;
    D3DKMDT_VIDPN_SOURCE_MODE *mode;
    NTSTATUS status = vidpn->ops->pfnCreateNewSourceModeSet(vidpn->handle, ELISH_DOD_SOURCE, &set, &ops);
    if (!NT_SUCCESS(status))
        return status;
    status = ops->pfnCreateNewModeInfo(set, &mode);
    if (NT_SUCCESS(status)) {
        mode->Type = D3DKMDT_RMT_GRAPHICS;
        D3DKMDT_GRAPHICS_RENDERING_FORMAT *f = &mode->Format.Graphics;
        RtlZeroMemory(f, sizeof(*f));
        f->PrimSurfSize.cx = ELISH_PANEL_WIDTH;
        f->PrimSurfSize.cy = ELISH_PANEL_HEIGHT;
        f->VisibleRegionSize = f->PrimSurfSize;
        f->Stride = ELISH_PANEL_WIDTH * 4;
        f->PixelFormat = D3DDDIFMT_A8R8G8B8;
        f->ColorBasis = D3DKMDT_CB_SCRGB;
        f->PixelValueAccessMode = D3DKMDT_PVAM_DIRECT;
        status = ops->pfnAddMode(set, mode);
        if (!NT_SUCCESS(status))
            (void)ops->pfnReleaseModeInfo(set, mode);
    }
    if (NT_SUCCESS(status))
        status = vidpn->ops->pfnAssignSourceModeSet(vidpn->handle, ELISH_DOD_SOURCE, set);
    if (!NT_SUCCESS(status))
        (void)vidpn->ops->pfnReleaseSourceModeSet(vidpn->handle, set);
    return status;
}

static NTSTATUS OfferTarget(const ElishVidPn *vidpn)
{
    D3DKMDT_HVIDPNTARGETMODESET set;
    const DXGK_VIDPNTARGETMODESET_INTERFACE *ops;
    D3DKMDT_VIDPN_TARGET_MODE *mode;
    NTSTATUS status = vidpn->ops->pfnCreateNewTargetModeSet(vidpn->handle, ELISH_DOD_TARGET, &set, &ops);
    if (!NT_SUCCESS(status))
        return status;
    status = ops->pfnCreateNewModeInfo(set, &mode);
    if (NT_SUCCESS(status)) {
        PanelSignal(&mode->VideoSignalInfo);
        mode->Preference = D3DKMDT_MP_PREFERRED;
        status = ops->pfnAddMode(set, mode);
        if (!NT_SUCCESS(status))
            (void)ops->pfnReleaseModeInfo(set, mode);
    }
    if (NT_SUCCESS(status))
        status = vidpn->ops->pfnAssignTargetModeSet(vidpn->handle, ELISH_DOD_TARGET, set);
    if (!NT_SUCCESS(status))
        (void)vidpn->ops->pfnReleaseTargetModeSet(vidpn->handle, set);
    return status;
}

_Use_decl_annotations_
NTSTATUS APIENTRY ElishDodIsSupportedVidPn(CONST HANDLE context, DXGKARG_ISSUPPORTEDVIDPN *args)
{
    const ElishDod *adapter = context;
    ElishVidPn vidpn = {0};
    args->IsVidPnSupported = args->hDesiredVidPn == 0;
    if (args->IsVidPnSupported)
        return STATUS_SUCCESS;
    NTSTATUS status = ReadVidPn(adapter, args->hDesiredVidPn, &vidpn);
    if (NT_SUCCESS(status))
        args->IsVidPnSupported = vidpn.count == 0 ||
            (vidpn.count == 1 && PanelReady(adapter) && PathSupported(&vidpn.path, FALSE));
    return status;
}

_Use_decl_annotations_
NTSTATUS APIENTRY ElishDodRecommend(CONST HANDLE context, const DXGKARG_RECOMMENDFUNCTIONALVIDPN *args)
{
    UNREFERENCED_PARAMETER(context);
    UNREFERENCED_PARAMETER(args);
    return STATUS_GRAPHICS_NO_RECOMMENDED_FUNCTIONAL_VIDPN;
}

_Use_decl_annotations_
NTSTATUS APIENTRY ElishDodEnumModes(CONST HANDLE context, const DXGKARG_ENUMVIDPNCOFUNCMODALITY *args)
{
    const ElishDod *adapter = context;
    ElishVidPn vidpn = {0};
    BOOLEAN sourcePinned = FALSE, targetPinned = FALSE;
    NTSTATUS status = ReadVidPn(adapter, args->hConstrainingVidPn, &vidpn);
    if (!NT_SUCCESS(status) || vidpn.count == 0)
        return status;
    if (vidpn.count != 1 || !PanelReady(adapter) || !PathSupported(&vidpn.path, FALSE))
        return STATUS_GRAPHICS_INVALID_VIDPN_TOPOLOGY;

    status = CheckPinnedSource(&vidpn, &sourcePinned);
    if (!NT_SUCCESS(status))
        return status;
    status = CheckPinnedTarget(&vidpn, &targetPinned);
    if (!NT_SUCCESS(status))
        return status;
    if (!sourcePinned && !(args->EnumPivotType == D3DKMDT_EPT_VIDPNSOURCE &&
                          args->EnumPivot.VidPnSourceId == ELISH_DOD_SOURCE)) {
        status = OfferSource(&vidpn);
        if (!NT_SUCCESS(status))
            return status;
    }
    if (!targetPinned && !(args->EnumPivotType == D3DKMDT_EPT_VIDPNTARGET &&
                          args->EnumPivot.VidPnTargetId == ELISH_DOD_TARGET)) {
        status = OfferTarget(&vidpn);
        if (!NT_SUCCESS(status))
            return status;
    }

    D3DKMDT_VIDPN_PRESENT_PATH_TRANSFORMATION *t = &vidpn.path.ContentTransformation;
    const BOOLEAN pathPivot = args->EnumPivot.VidPnSourceId == ELISH_DOD_SOURCE &&
                              args->EnumPivot.VidPnTargetId == ELISH_DOD_TARGET;
    BOOLEAN changed = FALSE;
    if (!(pathPivot && args->EnumPivotType == D3DKMDT_EPT_SCALING) && t->Scaling == D3DKMDT_VPPS_UNPINNED) {
        RtlZeroMemory(&t->ScalingSupport, sizeof(t->ScalingSupport));
        t->ScalingSupport.Identity = 1;
        changed = TRUE;
    }
    if (!(pathPivot && args->EnumPivotType == D3DKMDT_EPT_ROTATION) && t->Rotation == D3DKMDT_VPPR_UNPINNED) {
        RtlZeroMemory(&t->RotationSupport, sizeof(t->RotationSupport));
        t->RotationSupport.Identity = 1;
        changed = TRUE;
    }
    return changed ? vidpn.paths->pfnUpdatePathSupportInfo(vidpn.topology, &vidpn.path) : STATUS_SUCCESS;
}

_Use_decl_annotations_
NTSTATUS APIENTRY ElishDodCommit(CONST HANDLE context, const DXGKARG_COMMITVIDPN *args)
{
    ElishDod *adapter = context;
    ElishVidPn vidpn = {0};
    BOOLEAN sourcePinned = FALSE, targetPinned = FALSE;
    if (args->AffectedVidPnSourceId != ELISH_DOD_SOURCE && args->AffectedVidPnSourceId != D3DDDI_ID_ALL)
        return STATUS_GRAPHICS_INVALID_VIDEO_PRESENT_SOURCE;
    if (!args->hFunctionalVidPn || args->Flags.PathPoweredOff) {
        adapter->committed = FALSE;
        return STATUS_SUCCESS;
    }

    NTSTATUS status = ReadVidPn(adapter, args->hFunctionalVidPn, &vidpn);
    if (!NT_SUCCESS(status))
        return status;
    if (vidpn.count == 0) {
        adapter->committed = FALSE;
        return STATUS_SUCCESS;
    }
    if (vidpn.count != 1 || !PanelReady(adapter) || !PathSupported(&vidpn.path, TRUE))
        return STATUS_GRAPHICS_INVALID_VIDPN_TOPOLOGY;
    status = CheckPinnedSource(&vidpn, &sourcePinned);
    if (!NT_SUCCESS(status))
        return status;
    status = CheckPinnedTarget(&vidpn, &targetPinned);
    if (!NT_SUCCESS(status))
        return status;
    if (!sourcePinned || !targetPinned)
        return STATUS_GRAPHICS_INVALID_VIDPN;
    adapter->committed = TRUE;
    return STATUS_SUCCESS;
}

_Use_decl_annotations_
NTSTATUS APIENTRY ElishDodUpdatePath(CONST HANDLE context, const DXGKARG_UPDATEACTIVEVIDPNPRESENTPATH *args)
{
    const ElishDod *adapter = context;
    if (!adapter->committed)
        return STATUS_DEVICE_NOT_READY;
    return PathSupported(&args->VidPnPresentPathInfo, TRUE) ?
        STATUS_SUCCESS : STATUS_GRAPHICS_INVALID_VIDPN_TOPOLOGY;
}

_Use_decl_annotations_
NTSTATUS APIENTRY ElishDodMonitorModes(CONST HANDLE context, const DXGKARG_RECOMMENDMONITORMODES *args)
{
    const ElishDod *adapter = context;
    if (args->VideoPresentTargetId != ELISH_DOD_TARGET)
        return STATUS_GRAPHICS_INVALID_VIDEO_PRESENT_TARGET;
    if (!PanelReady(adapter))
        return STATUS_DEVICE_NOT_READY;
    const DXGK_MONITORSOURCEMODESET_INTERFACE *ops = args->pMonitorSourceModeSetInterface;
    D3DKMDT_MONITOR_SOURCE_MODE *mode;
    NTSTATUS status = ops->pfnCreateNewModeInfo(args->hMonitorSourceModeSet, &mode);
    if (!NT_SUCCESS(status))
        return status;
    PanelSignal(&mode->VideoSignalInfo);
    mode->Preference = D3DKMDT_MP_PREFERRED;
    mode->Origin = D3DKMDT_MCO_DRIVER;
    mode->ColorBasis = D3DKMDT_CB_SRGB;
    mode->ColorCoeffDynamicRanges.FirstChannel = 8;
    mode->ColorCoeffDynamicRanges.SecondChannel = 8;
    mode->ColorCoeffDynamicRanges.ThirdChannel = 8;
    mode->ColorCoeffDynamicRanges.FourthChannel = 8;
    status = ops->pfnAddMode(args->hMonitorSourceModeSet, mode);
    if (!NT_SUCCESS(status))
        (void)ops->pfnReleaseModeInfo(args->hMonitorSourceModeSet, mode);
    return status == STATUS_GRAPHICS_MODE_ALREADY_IN_MODESET ? STATUS_SUCCESS : status;
}

_Use_decl_annotations_
NTSTATUS APIENTRY ElishDodVisibility(CONST HANDLE context, const DXGKARG_SETVIDPNSOURCEVISIBILITY *args)
{
    ElishDod *adapter = context;
    if (args->VidPnSourceId != ELISH_DOD_SOURCE)
        return STATUS_GRAPHICS_INVALID_VIDEO_PRESENT_SOURCE;
    InterlockedExchange(&adapter->visible, args->Visible != FALSE);
    return STATUS_SUCCESS;
}
