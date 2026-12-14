/* Fake Dxgkrnl VidPN objects. The driver-facing interfaces use WDK types. */
static struct {
    SIZE_T pathCount;
    unsigned pathsHeld;
    D3DKMDT_VIDPN_PRESENT_PATH path;
    D3DKMDT_MONITOR_SOURCE_MODE monitor;
} mockVidPn;

#define MOCK_VIDPN ((D3DKMDT_HVIDPN)&mockVidPn)
#define MOCK_TOPOLOGY ((D3DKMDT_HVIDPNTOPOLOGY)&mockVidPn)

static NTSTATUS APIENTRY MockNumPaths(D3DKMDT_HVIDPNTOPOLOGY h, SIZE_T *count)
{
    if (h != MOCK_TOPOLOGY)
        return STATUS_INVALID_HANDLE;
    *count = mockVidPn.pathCount;
    return STATUS_SUCCESS;
}

static NTSTATUS APIENTRY MockAcquirePath(D3DKMDT_HVIDPNTOPOLOGY h, const D3DKMDT_VIDPN_PRESENT_PATH **path)
{
    if (h != MOCK_TOPOLOGY || mockVidPn.pathCount != 1)
        return STATUS_INVALID_PARAMETER;
    ++mockVidPn.pathsHeld;
    *path = &mockVidPn.path;
    return STATUS_SUCCESS;
}

static NTSTATUS APIENTRY MockReleasePath(D3DKMDT_HVIDPNTOPOLOGY h, const D3DKMDT_VIDPN_PRESENT_PATH *path)
{
    if (h != MOCK_TOPOLOGY || path != &mockVidPn.path || !mockVidPn.pathsHeld)
        return STATUS_INVALID_PARAMETER;
    --mockVidPn.pathsHeld;
    return STATUS_SUCCESS;
}

static NTSTATUS APIENTRY MockUpdatePath(D3DKMDT_HVIDPNTOPOLOGY h, const D3DKMDT_VIDPN_PRESENT_PATH *path)
{
    if (h != MOCK_TOPOLOGY || mockVidPn.pathsHeld)
        return STATUS_INVALID_PARAMETER;
    mockVidPn.path = *path;
    return STATUS_SUCCESS;
}

static const DXGK_VIDPNTOPOLOGY_INTERFACE mockTopologyOps = {
    .pfnGetNumPaths = MockNumPaths,
    .pfnAcquireFirstPathInfo = MockAcquirePath,
    .pfnReleasePathInfo = MockReleasePath,
    .pfnUpdatePathSupportInfo = MockUpdatePath
};

static NTSTATUS APIENTRY MockTopology(D3DKMDT_HVIDPN h, D3DKMDT_HVIDPNTOPOLOGY *topology,
                                      const DXGK_VIDPNTOPOLOGY_INTERFACE **ops)
{
    if (h != MOCK_VIDPN)
        return STATUS_INVALID_HANDLE;
    *topology = MOCK_TOPOLOGY;
    *ops = &mockTopologyOps;
    return STATUS_SUCCESS;
}

/* Source and target have isomorphic mode-set interfaces with different WDK types. */
#define MOCK_MODE_SET(Name, Handle, Mode, Ops) \
    static struct { Mode selected, offer; BOOLEAN pinned, newSet; unsigned held, assigns; } Name; \
    static NTSTATUS APIENTRY Name##Pinned(Handle h, const Mode **mode) \
    { \
        if (h != (Handle)&Name) return STATUS_INVALID_HANDLE; \
        *mode = Name.pinned ? &Name.selected : NULL; \
        if (!*mode) return STATUS_GRAPHICS_MODE_NOT_PINNED; \
        ++Name.held; \
        return STATUS_SUCCESS; \
    } \
    static NTSTATUS APIENTRY Name##ReleaseMode(Handle h, const Mode *mode) \
    { \
        if (h != (Handle)&Name || mode != &Name.selected || !Name.held) return STATUS_INVALID_PARAMETER; \
        --Name.held; \
        return STATUS_SUCCESS; \
    } \
    static NTSTATUS APIENTRY Name##CreateMode(Handle h, Mode **mode) \
    { \
        if (h != (Handle)&Name || !Name.newSet) return STATUS_INVALID_HANDLE; \
        RtlZeroMemory(&Name.offer, sizeof(Name.offer)); \
        *mode = &Name.offer; \
        return STATUS_SUCCESS; \
    } \
    static NTSTATUS APIENTRY Name##AddMode(Handle h, Mode *mode) \
    { \
        return h == (Handle)&Name && mode == &Name.offer && Name.newSet ? STATUS_SUCCESS : STATUS_INVALID_PARAMETER; \
    } \
    static const Ops Name##Ops = { \
        .pfnAcquirePinnedModeInfo = Name##Pinned, .pfnReleaseModeInfo = Name##ReleaseMode, \
        .pfnCreateNewModeInfo = Name##CreateMode, .pfnAddMode = Name##AddMode \
    }; \
    static NTSTATUS APIENTRY Name##Acquire(D3DKMDT_HVIDPN h, UINT id, Handle *set, const Ops **ops) \
    { \
        if (h != MOCK_VIDPN || id != 0) return STATUS_INVALID_PARAMETER; \
        *set = (Handle)&Name; \
        *ops = &Name##Ops; \
        return STATUS_SUCCESS; \
    } \
    static NTSTATUS APIENTRY Name##Create(D3DKMDT_HVIDPN h, UINT id, Handle *set, const Ops **ops) \
    { \
        NTSTATUS status = Name##Acquire(h, id, set, ops); \
        if (NT_SUCCESS(status)) Name.newSet = TRUE; \
        return status; \
    } \
    static NTSTATUS APIENTRY Name##Release(D3DKMDT_HVIDPN h, Handle set) \
    { \
        if (h != MOCK_VIDPN || set != (Handle)&Name || Name.held) return STATUS_INVALID_PARAMETER; \
        Name.newSet = FALSE; \
        return STATUS_SUCCESS; \
    } \
    static NTSTATUS APIENTRY Name##Assign(D3DKMDT_HVIDPN h, UINT id, Handle set) \
    { \
        if (h != MOCK_VIDPN || id != 0 || set != (Handle)&Name || !Name.newSet) return STATUS_INVALID_PARAMETER; \
        Name.newSet = FALSE; \
        Name.selected = Name.offer; \
        ++Name.assigns; \
        return STATUS_SUCCESS; \
    }

MOCK_MODE_SET(mockSource, D3DKMDT_HVIDPNSOURCEMODESET, D3DKMDT_VIDPN_SOURCE_MODE, DXGK_VIDPNSOURCEMODESET_INTERFACE)
MOCK_MODE_SET(mockTarget, D3DKMDT_HVIDPNTARGETMODESET, D3DKMDT_VIDPN_TARGET_MODE, DXGK_VIDPNTARGETMODESET_INTERFACE)

static const DXGK_VIDPN_INTERFACE mockVidPnOps = {
    .Version = DXGK_VIDPN_INTERFACE_VERSION_V1,
    .pfnGetTopology = MockTopology,
    .pfnAcquireSourceModeSet = mockSourceAcquire,
    .pfnReleaseSourceModeSet = mockSourceRelease,
    .pfnCreateNewSourceModeSet = mockSourceCreate,
    .pfnAssignSourceModeSet = mockSourceAssign,
    .pfnAcquireTargetModeSet = mockTargetAcquire,
    .pfnReleaseTargetModeSet = mockTargetRelease,
    .pfnCreateNewTargetModeSet = mockTargetCreate,
    .pfnAssignTargetModeSet = mockTargetAssign
};

static NTSTATUS APIENTRY MockQueryVidPn(D3DKMDT_HVIDPN h, DXGK_VIDPN_INTERFACE_VERSION version,
                                       const DXGK_VIDPN_INTERFACE **ops)
{
    if (h != MOCK_VIDPN || version != DXGK_VIDPN_INTERFACE_VERSION_V1)
        return STATUS_INVALID_PARAMETER;
    *ops = &mockVidPnOps;
    return STATUS_SUCCESS;
}

static NTSTATUS APIENTRY MockCreateMonitor(D3DKMDT_HMONITORSOURCEMODESET h, D3DKMDT_MONITOR_SOURCE_MODE **mode)
{
    if (h != (D3DKMDT_HMONITORSOURCEMODESET)&mockVidPn.monitor)
        return STATUS_INVALID_HANDLE;
    *mode = &mockVidPn.monitor;
    return STATUS_SUCCESS;
}

static NTSTATUS APIENTRY MockAddMonitor(D3DKMDT_HMONITORSOURCEMODESET h, D3DKMDT_MONITOR_SOURCE_MODE *mode)
{
    return h == (D3DKMDT_HMONITORSOURCEMODESET)&mockVidPn.monitor && mode == &mockVidPn.monitor ?
        STATUS_SUCCESS : STATUS_INVALID_PARAMETER;
}

static int TestChooseVidPn(PVOID adapter)
{
    static const DXGK_MONITORSOURCEMODESET_INTERFACE monitorOps = {
        .pfnCreateNewModeInfo = MockCreateMonitor, .pfnAddMode = MockAddMonitor
    };
    DXGKARG_RECOMMENDMONITORMODES monitor = {0};
    DXGKARG_ISSUPPORTEDVIDPN support = {0};
    DXGKARG_ENUMVIDPNCOFUNCMODALITY enumerate = {0};
    DXGKARG_COMMITVIDPN commit = {0};
    DXGKARG_SETVIDPNSOURCEVISIBILITY visibility = {0};
    DXGKARG_UPDATEACTIVEVIDPNPRESENTPATH update = {0};

    monitor.hMonitorSourceModeSet = (D3DKMDT_HMONITORSOURCEMODESET)&mockVidPn.monitor;
    monitor.pMonitorSourceModeSetInterface = &monitorOps;
    CHECK(dd.DxgkDdiRecommendMonitorModes(adapter, &monitor) == STATUS_SUCCESS);
    CHECK(mockVidPn.monitor.VideoSignalInfo.ActiveSize.cx == 1600 &&
          mockVidPn.monitor.VideoSignalInfo.ActiveSize.cy == 2560 &&
          mockVidPn.monitor.VideoSignalInfo.PixelRate == D3DKMDT_FREQUENCY_NOTSPECIFIED);

    mockVidPn.pathCount = 1;
    mockVidPn.path.ContentTransformation.Scaling = D3DKMDT_VPPS_UNPINNED;
    mockVidPn.path.ContentTransformation.Rotation = D3DKMDT_VPPR_UNPINNED;
    mockVidPn.path.GammaRamp.Type = D3DDDI_GAMMARAMP_DEFAULT;
    support.hDesiredVidPn = MOCK_VIDPN;
    CHECK(dd.DxgkDdiIsSupportedVidPn(adapter, &support) == STATUS_SUCCESS && support.IsVidPnSupported);
    mockVidPn.pathCount = 2;
    CHECK(dd.DxgkDdiIsSupportedVidPn(adapter, &support) == STATUS_SUCCESS && !support.IsVidPnSupported);
    mockVidPn.pathCount = 1;

    enumerate.hConstrainingVidPn = MOCK_VIDPN;
    enumerate.EnumPivotType = D3DKMDT_EPT_VIDPNSOURCE;
    CHECK(dd.DxgkDdiEnumVidPnCofuncModality(adapter, &enumerate) == STATUS_SUCCESS);
    CHECK(mockSource.assigns == 0 && mockTarget.assigns == 1);
    enumerate.EnumPivotType = D3DKMDT_EPT_VIDPNTARGET;
    CHECK(dd.DxgkDdiEnumVidPnCofuncModality(adapter, &enumerate) == STATUS_SUCCESS);
    CHECK(mockSource.assigns == 1 && mockTarget.assigns == 1);
    CHECK(mockVidPn.path.ContentTransformation.ScalingSupport.Identity &&
          mockVidPn.path.ContentTransformation.RotationSupport.Identity);
    CHECK(!mockVidPn.path.ContentTransformation.ScalingSupport.Stretched &&
          !mockVidPn.path.ContentTransformation.RotationSupport.Rotate90);
    CHECK(mockSource.selected.Format.Graphics.PrimSurfSize.cx == 1600 &&
          mockSource.selected.Format.Graphics.PrimSurfSize.cy == 2560);
    CHECK(mockTarget.selected.VideoSignalInfo.ActiveSize.cx == 1600 &&
          mockTarget.selected.VideoSignalInfo.ActiveSize.cy == 2560);

    mockVidPn.path.ContentTransformation.Scaling = D3DKMDT_VPPS_IDENTITY;
    mockVidPn.path.ContentTransformation.Rotation = D3DKMDT_VPPR_IDENTITY;
    mockSource.pinned = TRUE;
    commit.hFunctionalVidPn = MOCK_VIDPN;
    CHECK(dd.DxgkDdiCommitVidPn(adapter, &commit) == STATUS_GRAPHICS_INVALID_VIDPN);
    mockTarget.pinned = TRUE;
    commit.AffectedVidPnSourceId = D3DDDI_ID_ALL;
    mockTarget.selected.VideoSignalInfo.ActiveSize.cy = 1080;
    CHECK(dd.DxgkDdiCommitVidPn(adapter, &commit) == STATUS_GRAPHICS_INVALID_VIDEO_PRESENT_TARGET_MODE);
    mockTarget.selected.VideoSignalInfo.ActiveSize.cy = 2560;
    mockVidPn.path.ContentTransformation.Rotation = D3DKMDT_VPPR_ROTATE90;
    CHECK(dd.DxgkDdiCommitVidPn(adapter, &commit) == STATUS_GRAPHICS_INVALID_VIDPN_TOPOLOGY);
    mockVidPn.path.ContentTransformation.Rotation = D3DKMDT_VPPR_IDENTITY;
    CHECK(dd.DxgkDdiCommitVidPn(adapter, &commit) == STATUS_SUCCESS);
    CHECK(!mockVidPn.pathsHeld && !mockSource.held && !mockTarget.held);
    update.VidPnPresentPathInfo = mockVidPn.path;
    CHECK(dd.DxgkDdiUpdateActiveVidPnPresentPath(adapter, &update) == STATUS_SUCCESS);
    CHECK(dd.DxgkDdiSetVidPnSourceVisibility(adapter, &visibility) == STATUS_SUCCESS);
    visibility.Visible = TRUE;
    CHECK(dd.DxgkDdiSetVidPnSourceVisibility(adapter, &visibility) == STATUS_SUCCESS);
    puts("PASS: fixed 1600x2560 monitor/source/target, pivot preservation, pinned CommitVidPn and visibility");
    return 0;
}
