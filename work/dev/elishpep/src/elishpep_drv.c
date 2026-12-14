/*
 * elishpep_drv.c — WDM driver shell, registry configuration, crash-loop Guard,
 * two-writer safety check, IOCTL interface, and periodic keepalive/thermal timer
 * for elishpep (Xiaomi Pad 5 Pro / elish, Qualcomm SM8250-AC, ARM64).
 */
#include "elishpep.h"

NTKERNELAPI
BOOLEAN
SeTokenIsAdmin(
    _In_ PACCESS_TOKEN Token
    );

DRIVER_INITIALIZE DriverEntry;
static DRIVER_ADD_DEVICE ElishPepAddDevice;
static DRIVER_UNLOAD ElishPepUnload;
static DRIVER_DISPATCH ElishPepPnp;
static DRIVER_DISPATCH ElishPepPower;
static DRIVER_DISPATCH ElishPepSystemControl;
static DRIVER_DISPATCH ElishPepCreateClose;
static DRIVER_DISPATCH ElishPepIoctl;
static DRIVER_REINITIALIZE ElishPepBootReinit;
static KDEFERRED_ROUTINE ElishPepTimerDpc;
static IO_WORKITEM_ROUTINE ElishPepTimerWorkRoutine;

typedef struct _ELISHPEP_DEVEXT {
    PDEVICE_OBJECT Lower;
} ELISHPEP_DEVEXT, *PELISHPEP_DEVEXT;

static PDEVICE_OBJECT g_ControlDevice;
static BOOLEAN        g_SymlinkCreated;
static UNICODE_STRING g_DeviceName;
static UNICODE_STRING g_SymlinkName;

static WCHAR          g_RegistryPathBuf[256];
static UNICODE_STRING g_RegistryPath;
static HANDLE         g_ServiceKey;
static HANDLE         g_ParamsKey;
static HANDLE         g_StatusKey;
static BOOLEAN        g_GuardArmed;

static KTIMER         g_PeriodicTimer;
static KDPC           g_PeriodicDpc;
static PIO_WORKITEM   g_PeriodicWorkItem;
static BOOLEAN        g_TimerStarted;
static volatile LONG  g_Stopping;
static volatile LONG  g_WorkItemBusy;

/* --------------------------------------------------------------------------
 * Registry helpers (PASSIVE_LEVEL)
 * -------------------------------------------------------------------------- */
static
BOOLEAN
ElishPepQueryDwordFromKey(
    _In_opt_ HANDLE Key,
    _In_ PCWSTR ValueName,
    _Out_ PULONG OutValue
    )
{
    UNICODE_STRING Name;
    UCHAR Buffer[sizeof(KEY_VALUE_PARTIAL_INFORMATION) + sizeof(ULONG)];
    ULONG ResultLength = 0;
    NTSTATUS Status;
    PKEY_VALUE_PARTIAL_INFORMATION Info;

    if ((Key == NULL) || (OutValue == NULL)) {
        return FALSE;
    }

    RtlInitUnicodeString(&Name, ValueName);
    Status = ZwQueryValueKey(Key,
                             &Name,
                             KeyValuePartialInformation,
                             Buffer,
                             sizeof(Buffer),
                             &ResultLength);
    if (!NT_SUCCESS(Status)) {
        return FALSE;
    }

    Info = (PKEY_VALUE_PARTIAL_INFORMATION)Buffer;
    if ((Info->Type != REG_DWORD) || (Info->DataLength != sizeof(ULONG))) {
        return FALSE;
    }

    *OutValue = *(PULONG)Info->Data;
    return TRUE;
}

static
ULONG
ElishPepReadDword(
    _In_opt_ HANDLE Key,
    _In_ PCWSTR ValueName,
    _In_ ULONG DefaultValue
    )
{
    ULONG Value = DefaultValue;

    if (ElishPepQueryDwordFromKey(Key, ValueName, &Value)) {
        return Value;
    }

    return DefaultValue;
}

static
VOID
ElishPepWriteDword(
    _In_opt_ HANDLE Key,
    _In_ PCWSTR ValueName,
    _In_ ULONG Value,
    _In_ BOOLEAN Flush
    )
{
    UNICODE_STRING Name;

    if ((Key == NULL) || (KeGetCurrentIrql() != PASSIVE_LEVEL)) {
        return;
    }

    RtlInitUnicodeString(&Name, ValueName);
    (VOID)ZwSetValueKey(Key, &Name, 0, REG_DWORD, &Value, sizeof(Value));
    if (Flush) {
        (VOID)ZwFlushKey(Key);
    }
}

static
BOOLEAN
ElishPepQueryServiceDword(
    _In_ PCWSTR KeyPath,
    _In_ PCWSTR ValueName,
    _Out_ PULONG OutValue
    )
{
    UNICODE_STRING Path;
    OBJECT_ATTRIBUTES ObjectAttributes;
    HANDLE Key = NULL;
    NTSTATUS Status;
    BOOLEAN Found = FALSE;

    if (OutValue == NULL) {
        return FALSE;
    }

    RtlInitUnicodeString(&Path, KeyPath);
    InitializeObjectAttributes(&ObjectAttributes,
                               &Path,
                               OBJ_CASE_INSENSITIVE | OBJ_KERNEL_HANDLE,
                               NULL,
                               NULL);
    Status = ZwOpenKey(&Key, KEY_READ, &ObjectAttributes);
    if (!NT_SUCCESS(Status)) {
        return FALSE;
    }

    Found = ElishPepQueryDwordFromKey(Key, ValueName, OutValue);
    ZwClose(Key);
    return Found;
}

static
VOID
ElishPepCloseRegistryKeys(VOID)
{
    if (g_StatusKey != NULL) {
        ZwClose(g_StatusKey);
        g_StatusKey = NULL;
    }
    if (g_ParamsKey != NULL) {
        ZwClose(g_ParamsKey);
        g_ParamsKey = NULL;
    }
    if (g_ServiceKey != NULL) {
        ZwClose(g_ServiceKey);
        g_ServiceKey = NULL;
    }
}

static
VOID
ElishPepOpenRegistryReadOnly(
    _In_opt_ PUNICODE_STRING RegistryPath
    )
{
    OBJECT_ATTRIBUTES ObjectAttributes;
    UNICODE_STRING SubKeyName;
    NTSTATUS Status;
    USHORT CopyBytes;

    if ((RegistryPath == NULL) || (RegistryPath->Buffer == NULL)) {
        return;
    }

    /* Save a NonPaged copy of RegistryPath for ElishPepBootReinit */
    CopyBytes = RegistryPath->Length;
    if (CopyBytes > (sizeof(g_RegistryPathBuf) - sizeof(WCHAR))) {
        CopyBytes = (USHORT)(sizeof(g_RegistryPathBuf) - sizeof(WCHAR));
    }
    RtlZeroMemory(g_RegistryPathBuf, sizeof(g_RegistryPathBuf));
    RtlCopyMemory(g_RegistryPathBuf, RegistryPath->Buffer, CopyBytes);
    g_RegistryPath.Buffer = g_RegistryPathBuf;
    g_RegistryPath.Length = CopyBytes;
    g_RegistryPath.MaximumLength = sizeof(g_RegistryPathBuf);

    InitializeObjectAttributes(&ObjectAttributes,
                               &g_RegistryPath,
                               OBJ_CASE_INSENSITIVE | OBJ_KERNEL_HANDLE,
                               NULL,
                               NULL);
    Status = ZwOpenKey(&g_ServiceKey, KEY_READ, &ObjectAttributes);
    if (!NT_SUCCESS(Status)) {
        g_ServiceKey = NULL;
        return;
    }

    RtlInitUnicodeString(&SubKeyName, L"Parameters");
    InitializeObjectAttributes(&ObjectAttributes,
                               &SubKeyName,
                               OBJ_CASE_INSENSITIVE | OBJ_KERNEL_HANDLE,
                               g_ServiceKey,
                               NULL);
    Status = ZwOpenKey(&g_ParamsKey, KEY_READ, &ObjectAttributes);
    if (!NT_SUCCESS(Status)) {
        g_ParamsKey = NULL;
    }
}

static
VOID
ElishPepOpenRegistryWritable(VOID)
{
    OBJECT_ATTRIBUTES ObjectAttributes;
    UNICODE_STRING SubKeyName;
    NTSTATUS Status;

    if ((g_RegistryPath.Buffer == NULL) || (g_RegistryPath.Length == 0)) {
        return;
    }

    ElishPepCloseRegistryKeys();

    InitializeObjectAttributes(&ObjectAttributes,
                               &g_RegistryPath,
                               OBJ_CASE_INSENSITIVE | OBJ_KERNEL_HANDLE,
                               NULL,
                               NULL);
    Status = ZwOpenKey(&g_ServiceKey,
                       KEY_READ | KEY_WRITE,
                       &ObjectAttributes);
    if (!NT_SUCCESS(Status)) {
        Status = ZwOpenKey(&g_ServiceKey, KEY_READ, &ObjectAttributes);
    }
    if (!NT_SUCCESS(Status)) {
        g_ServiceKey = NULL;
        return;
    }

    RtlInitUnicodeString(&SubKeyName, L"Parameters");
    InitializeObjectAttributes(&ObjectAttributes,
                               &SubKeyName,
                               OBJ_CASE_INSENSITIVE | OBJ_KERNEL_HANDLE,
                               g_ServiceKey,
                               NULL);
    Status = ZwCreateKey(&g_ParamsKey,
                         KEY_READ | KEY_SET_VALUE | KEY_CREATE_SUB_KEY,
                         &ObjectAttributes,
                         0,
                         NULL,
                         REG_OPTION_NON_VOLATILE,
                         NULL);
    if (!NT_SUCCESS(Status)) {
        Status = ZwOpenKey(&g_ParamsKey, KEY_READ | KEY_SET_VALUE, &ObjectAttributes);
    }
    if (!NT_SUCCESS(Status)) {
        Status = ZwOpenKey(&g_ParamsKey, KEY_READ, &ObjectAttributes);
    }
    if (!NT_SUCCESS(Status)) {
        g_ParamsKey = NULL;
        return;
    }

    RtlInitUnicodeString(&SubKeyName, L"Status");
    InitializeObjectAttributes(&ObjectAttributes,
                               &SubKeyName,
                               OBJ_CASE_INSENSITIVE | OBJ_KERNEL_HANDLE,
                               g_ParamsKey,
                               NULL);
    Status = ZwCreateKey(&g_StatusKey,
                         KEY_READ | KEY_SET_VALUE,
                         &ObjectAttributes,
                         0,
                         NULL,
                         REG_OPTION_NON_VOLATILE,
                         NULL);
    if (!NT_SUCCESS(Status)) {
        g_StatusKey = NULL;
    }
}

static
VOID
ElishPepReadConfig(VOID)
{
    g_ElishPepConfig.RegisterAsPep =
        ElishPepReadDword(g_ParamsKey, L"RegisterAsPep", 1u);
    g_ElishPepConfig.EnableGuard =
        ElishPepReadDword(g_ParamsKey, L"EnableGuard", 1u);
    g_ElishPepConfig.ThermEnable =
        ElishPepReadDword(g_ParamsKey, L"ThermEnable", 1u);
    g_ElishPepConfig.UseDiscreteStates =
        ElishPepReadDword(g_ParamsKey, L"UseDiscreteStates", 1u);
    g_ElishPepConfig.EpssKeepalive =
        ElishPepReadDword(g_ParamsKey, L"EpssKeepalive", 1u);
    g_ElishPepConfig.ForceEpssWrite =
        ElishPepReadDword(g_ParamsKey, L"ForceEpssWrite", 0u);
    g_ElishPepConfig.HandleLpi =
        ElishPepReadDword(g_ParamsKey, L"HandleLpi", 0u);
    g_ElishPepConfig.VerboseDebug =
        ElishPepReadDword(g_ParamsKey, L"VerboseDebug", 1u);
    g_ElishPepConfig.SilverPerfScalePct =
        ElishPepReadDword(g_ParamsKey, L"SilverPerfScalePct", 100u);
    g_ElishPepConfig.MaxLevelSilver =
        ElishPepReadDword(g_ParamsKey, L"MaxLevelSilver", 0xFFFFFFFFu);
    g_ElishPepConfig.MaxLevelGold =
        ElishPepReadDword(g_ParamsKey, L"MaxLevelGold", 0xFFFFFFFFu);
    g_ElishPepConfig.MaxLevelPrime =
        ElishPepReadDword(g_ParamsKey, L"MaxLevelPrime", 0xFFFFFFFFu);

    if (g_ElishPepConfig.SilverPerfScalePct < 10u) {
        g_ElishPepConfig.SilverPerfScalePct = 10u;
    } else if (g_ElishPepConfig.SilverPerfScalePct > 1000u) {
        g_ElishPepConfig.SilverPerfScalePct = 1000u;
    }
}

static
VOID
ElishPepCheckTwoWriterSafety(VOID)
{
    ULONG EpssStart = 4u;
    ULONG TsensStart = 4u;
    ULONG TsensThermCtl = 0u;
    BOOLEAN EpssActive = FALSE;
    BOOLEAN TsensActive = FALSE;

    if (ElishPepQueryServiceDword(
            L"\\Registry\\Machine\\SYSTEM\\CurrentControlSet\\Services\\elishepss",
            L"Start",
            &EpssStart)) {
        if (EpssStart != 4u) {
            EpssActive = TRUE;
        }
    }

    if (ElishPepQueryServiceDword(
            L"\\Registry\\Machine\\SYSTEM\\CurrentControlSet\\Services\\elishtsens",
            L"Start",
            &TsensStart) &&
        (TsensStart != 4u)) {
        if (ElishPepQueryServiceDword(
                L"\\Registry\\Machine\\SYSTEM\\CurrentControlSet\\Services\\elishtsens",
                L"ThermCtl",
                &TsensThermCtl) &&
            (TsensThermCtl == 1u)) {
            TsensActive = TRUE;
        }
    }

    if ((EpssActive || TsensActive) && (g_ElishPepConfig.ForceEpssWrite == 0u)) {
        InterlockedExchange(&g_ElishPepCounters.EpssWriterBlocked, 1);
        DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_WARNING_LEVEL,
                   "elishpep: EPSS writer blocked (elishepssActive=%u elishtsensThermCtl=%u ForceEpssWrite=0)\n",
                   (ULONG)EpssActive, (ULONG)TsensActive);
    }
}

static
VOID
ElishPepWriteStatusTelemetry(VOID)
{
    ELISHPEP_DOMAINS_OUT Snap;
    ULONG StageMask;

    if ((g_StatusKey == NULL) || (KeGetCurrentIrql() != PASSIVE_LEVEL)) {
        return;
    }

    ElishPepCopyDomainsSnapshot(&Snap);

    StageMask = (Snap.Domains[ELISHPEP_DOMAIN_SILVER].ThermalStage & 0xFu) |
                ((Snap.Domains[ELISHPEP_DOMAIN_GOLD].ThermalStage & 0xFu) << 4) |
                ((Snap.Domains[ELISHPEP_DOMAIN_PRIME].ThermalStage & 0xFu) << 8);

    ElishPepWriteDword(g_StatusKey, L"Registered",
                       g_ElishPepCounters.Registered, FALSE);
    ElishPepWriteDword(g_StatusKey, L"CpusRegistered",
                       (ULONG)g_ElishPepCounters.CpusRegistered, FALSE);
    ElishPepWriteDword(g_StatusKey, L"SilverFreqMhz",
                       Snap.Domains[ELISHPEP_DOMAIN_SILVER].CurrentFreqMhz, FALSE);
    ElishPepWriteDword(g_StatusKey, L"GoldFreqMhz",
                       Snap.Domains[ELISHPEP_DOMAIN_GOLD].CurrentFreqMhz, FALSE);
    ElishPepWriteDword(g_StatusKey, L"PrimeFreqMhz",
                       Snap.Domains[ELISHPEP_DOMAIN_PRIME].CurrentFreqMhz, FALSE);
    ElishPepWriteDword(g_StatusKey, L"SilverTempMc",
                       (ULONG)g_ElishPepCounters.LastTmaxSilverMc, FALSE);
    ElishPepWriteDword(g_StatusKey, L"BigTempMc",
                       (ULONG)g_ElishPepCounters.LastTmaxBigMc, FALSE);
    ElishPepWriteDword(g_StatusKey, L"ThermalStageMask",
                       StageMask, FALSE);
    ElishPepWriteDword(g_StatusKey, L"EpssWriterBlocked",
                       (ULONG)g_ElishPepCounters.EpssWriterBlocked, FALSE);

    {
        static BOOLEAN s_SamplesWritten = FALSE;
        static WCHAR   s_SampleBuf[2048];
        if (!s_SamplesWritten) {
            ULONG bytes = ElishPepFormatSampleIds(s_SampleBuf, sizeof(s_SampleBuf));
            if (bytes >= sizeof(WCHAR)) {
                UNICODE_STRING vn;
                RtlInitUnicodeString(&vn, L"SampleIds");
                (VOID)ZwSetValueKey(g_StatusKey, &vn, 0, REG_MULTI_SZ, s_SampleBuf, bytes);
                s_SamplesWritten = TRUE;
            }
        }
    }
}

/* --------------------------------------------------------------------------
 * Periodic 1-second timer -> DPC -> PASSIVE_LEVEL WorkItem
 * -------------------------------------------------------------------------- */
static
VOID
ElishPepTimerDpc(
    _In_ PKDPC Dpc,
    _In_opt_ PVOID DeferredContext,
    _In_opt_ PVOID SystemArgument1,
    _In_opt_ PVOID SystemArgument2
    )
{
    UNREFERENCED_PARAMETER(Dpc);
    UNREFERENCED_PARAMETER(DeferredContext);
    UNREFERENCED_PARAMETER(SystemArgument1);
    UNREFERENCED_PARAMETER(SystemArgument2);

    if ((ReadNoFence(&g_Stopping) != 0) || (g_PeriodicWorkItem == NULL)) {
        return;
    }

    if (InterlockedCompareExchange(&g_WorkItemBusy, 1, 0) == 0) {
        IoQueueWorkItem(g_PeriodicWorkItem,
                        ElishPepTimerWorkRoutine,
                        DelayedWorkQueue,
                        NULL);
    }
}

static
VOID
ElishPepTimerWorkRoutine(
    _In_ PDEVICE_OBJECT DeviceObject,
    _In_opt_ PVOID Context
    )
{
    ULONG Tick;

    UNREFERENCED_PARAMETER(DeviceObject);
    UNREFERENCED_PARAMETER(Context);

    if (ReadNoFence(&g_Stopping) == 0) {
        Tick = (ULONG)InterlockedIncrement((volatile LONG *)&g_ElishPepCounters.GoodTicks);

        ElishPepHwKeepaliveTick();

        if ((Tick % 2u) == 0u) {
            if (g_ElishPepConfig.ThermEnable != 0u) {
                ElishPepHwPollTsensAndUpdateCaps();
            }
            ElishPepWriteStatusTelemetry();
        }

        if ((Tick >= 3u) && g_GuardArmed) {
            ElishPepWriteDword(g_ParamsKey, L"Guard", 0u, TRUE);
            g_GuardArmed = FALSE;
            if (g_ElishPepConfig.VerboseDebug != 0u) {
                DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_INFO_LEVEL,
                           "elishpep: crash-loop Guard cleared after %u good ticks\n",
                           Tick);
            }
        }
    }

    InterlockedExchange(&g_WorkItemBusy, 0);
}

static
VOID
ElishPepStartPeriodicTimer(VOID)
{
    LARGE_INTEGER DueTime;

    if (g_ControlDevice == NULL) {
        return;
    }

    g_PeriodicWorkItem = IoAllocateWorkItem(g_ControlDevice);
    if (g_PeriodicWorkItem == NULL) {
        DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_ERROR_LEVEL,
                   "elishpep: IoAllocateWorkItem failed\n");
        return;
    }

    InterlockedExchange(&g_Stopping, 0);
    InterlockedExchange(&g_WorkItemBusy, 0);

    KeInitializeTimer(&g_PeriodicTimer);
    KeInitializeDpc(&g_PeriodicDpc, ElishPepTimerDpc, NULL);

    DueTime.QuadPart = -10000000LL; /* 1 second relative */
    KeSetTimerEx(&g_PeriodicTimer, DueTime, 1000L, &g_PeriodicDpc);
    g_TimerStarted = TRUE;
}

static
VOID
ElishPepStopPeriodicTimer(VOID)
{
    LARGE_INTEGER Delay;
    ULONG Waits = 0u;

    InterlockedExchange(&g_Stopping, 1);

    if (g_TimerStarted) {
        KeCancelTimer(&g_PeriodicTimer);
        KeFlushQueuedDpcs();
        g_TimerStarted = FALSE;
    }

    Delay.QuadPart = -100000LL; /* 10 ms */
    while ((ReadNoFence(&g_WorkItemBusy) != 0) && (Waits < 500u)) {
        KeDelayExecutionThread(KernelMode, FALSE, &Delay);
        Waits++;
    }

    if (g_PeriodicWorkItem != NULL) {
        IoFreeWorkItem(g_PeriodicWorkItem);
        g_PeriodicWorkItem = NULL;
    }
}

/* --------------------------------------------------------------------------
 * Control device and WDM IRP handlers
 * -------------------------------------------------------------------------- */
static
NTSTATUS
ElishPepCreateControlDevice(
    _In_ PDRIVER_OBJECT DriverObject
    )
{
    NTSTATUS Status;

    RtlInitUnicodeString(&g_DeviceName, L"\\Device\\ElishPep");
    RtlInitUnicodeString(&g_SymlinkName, L"\\DosDevices\\ElishPep");

    Status = IoCreateDevice(DriverObject,
                            0,
                            &g_DeviceName,
                            FILE_DEVICE_UNKNOWN,
                            FILE_DEVICE_SECURE_OPEN,
                            FALSE,
                            &g_ControlDevice);
    if (!NT_SUCCESS(Status)) {
        g_ControlDevice = NULL;
        return Status;
    }

    g_ControlDevice->Flags |= DO_BUFFERED_IO;
    g_ControlDevice->Flags &= ~DO_DEVICE_INITIALIZING;

    (VOID)IoDeleteSymbolicLink(&g_SymlinkName);
    Status = IoCreateSymbolicLink(&g_SymlinkName, &g_DeviceName);
    if (!NT_SUCCESS(Status)) {
        IoDeleteDevice(g_ControlDevice);
        g_ControlDevice = NULL;
        return Status;
    }

    g_SymlinkCreated = TRUE;
    return STATUS_SUCCESS;
}

static
NTSTATUS
ElishPepCompleteIrp(
    _In_ PIRP Irp,
    _In_ NTSTATUS Status,
    _In_ ULONG_PTR Information
    )
{
    Irp->IoStatus.Status = Status;
    Irp->IoStatus.Information = Information;
    IoCompleteRequest(Irp, IO_NO_INCREMENT);
    return Status;
}

static
NTSTATUS
ElishPepAddDevice(
    _In_ PDRIVER_OBJECT DriverObject,
    _In_ PDEVICE_OBJECT PhysicalDeviceObject
    )
{
    PDEVICE_OBJECT DeviceObject;
    PELISHPEP_DEVEXT Ext;
    PDEVICE_OBJECT Lower;
    NTSTATUS Status;

    Status = IoCreateDevice(DriverObject,
                            sizeof(ELISHPEP_DEVEXT),
                            NULL,
                            FILE_DEVICE_UNKNOWN,
                            FILE_DEVICE_SECURE_OPEN,
                            FALSE,
                            &DeviceObject);
    if (!NT_SUCCESS(Status)) {
        return Status;
    }

    Ext = (PELISHPEP_DEVEXT)DeviceObject->DeviceExtension;
    RtlZeroMemory(Ext, sizeof(*Ext));

    Lower = IoAttachDeviceToDeviceStack(DeviceObject, PhysicalDeviceObject);
    if (Lower == NULL) {
        IoDeleteDevice(DeviceObject);
        return STATUS_NO_SUCH_DEVICE;
    }

    Ext->Lower = Lower;
    DeviceObject->Flags |= DO_BUFFERED_IO | DO_POWER_PAGABLE;
    DeviceObject->Flags &= ~DO_DEVICE_INITIALIZING;
    return STATUS_SUCCESS;
}

static
NTSTATUS
ElishPepPnp(
    _In_ PDEVICE_OBJECT DeviceObject,
    _In_ PIRP Irp
    )
{
    PELISHPEP_DEVEXT Ext = (PELISHPEP_DEVEXT)DeviceObject->DeviceExtension;
    PIO_STACK_LOCATION Stack = IoGetCurrentIrpStackLocation(Irp);
    NTSTATUS Status;

    if ((DeviceObject == g_ControlDevice) || (Ext == NULL) || (Ext->Lower == NULL)) {
        return ElishPepCompleteIrp(Irp, STATUS_INVALID_DEVICE_REQUEST, 0);
    }

    switch (Stack->MinorFunction) {
    case IRP_MN_QUERY_REMOVE_DEVICE:
    case IRP_MN_QUERY_STOP_DEVICE:
        if (g_ElishPepCounters.Registered != 0u) {
            DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_WARNING_LEVEL,
                       "elishpep: refusing PnP remove/stop after PEP registration\n");
            return ElishPepCompleteIrp(Irp, STATUS_UNSUCCESSFUL, 0);
        }
        break;

    case IRP_MN_REMOVE_DEVICE:
        if (g_ElishPepCounters.Registered != 0u) {
            DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_WARNING_LEVEL,
                       "elishpep: refusing PnP remove after PEP registration\n");
            return ElishPepCompleteIrp(Irp, STATUS_UNSUCCESSFUL, 0);
        }
        IoSkipCurrentIrpStackLocation(Irp);
        Status = IoCallDriver(Ext->Lower, Irp);
        IoDetachDevice(Ext->Lower);
        IoDeleteDevice(DeviceObject);
        return Status;

    default:
        break;
    }

    IoSkipCurrentIrpStackLocation(Irp);
    return IoCallDriver(Ext->Lower, Irp);
}

static
NTSTATUS
ElishPepPower(
    _In_ PDEVICE_OBJECT DeviceObject,
    _In_ PIRP Irp
    )
{
    PELISHPEP_DEVEXT Ext = (PELISHPEP_DEVEXT)DeviceObject->DeviceExtension;

    PoStartNextPowerIrp(Irp);

    if ((DeviceObject == g_ControlDevice) || (Ext == NULL) || (Ext->Lower == NULL)) {
        return ElishPepCompleteIrp(Irp, STATUS_SUCCESS, 0);
    }

    IoSkipCurrentIrpStackLocation(Irp);
    return PoCallDriver(Ext->Lower, Irp);
}

static
NTSTATUS
ElishPepSystemControl(
    _In_ PDEVICE_OBJECT DeviceObject,
    _In_ PIRP Irp
    )
{
    PELISHPEP_DEVEXT Ext = (PELISHPEP_DEVEXT)DeviceObject->DeviceExtension;

    if ((DeviceObject == g_ControlDevice) || (Ext == NULL) || (Ext->Lower == NULL)) {
        return ElishPepCompleteIrp(Irp, STATUS_INVALID_DEVICE_REQUEST, 0);
    }

    IoSkipCurrentIrpStackLocation(Irp);
    return IoCallDriver(Ext->Lower, Irp);
}

static
NTSTATUS
ElishPepCreateClose(
    _In_ PDEVICE_OBJECT DeviceObject,
    _In_ PIRP Irp
    )
{
    PIO_STACK_LOCATION Stack = IoGetCurrentIrpStackLocation(Irp);

    if ((Stack->MajorFunction == IRP_MJ_CREATE) &&
        (DeviceObject == g_ControlDevice) &&
        (Irp->RequestorMode != KernelMode)) {
        SECURITY_SUBJECT_CONTEXT SubjectContext;
        PACCESS_TOKEN Token;
        BOOLEAN IsAdmin;

        SeCaptureSubjectContext(&SubjectContext);
        Token = (SubjectContext.ClientToken != NULL)
                    ? SubjectContext.ClientToken
                    : SubjectContext.PrimaryToken;
        IsAdmin = (Token != NULL) ? SeTokenIsAdmin(Token) : FALSE;
        SeReleaseSubjectContext(&SubjectContext);

        if (!IsAdmin) {
            return ElishPepCompleteIrp(Irp, STATUS_ACCESS_DENIED, 0);
        }
    }

    return ElishPepCompleteIrp(Irp, STATUS_SUCCESS, 0);
}

static
NTSTATUS
ElishPepIoctl(
    _In_ PDEVICE_OBJECT DeviceObject,
    _In_ PIRP Irp
    )
{
    PIO_STACK_LOCATION Stack = IoGetCurrentIrpStackLocation(Irp);
    ULONG Code = Stack->Parameters.DeviceIoControl.IoControlCode;
    ULONG OutLen = Stack->Parameters.DeviceIoControl.OutputBufferLength;
    PVOID Buffer = Irp->AssociatedIrp.SystemBuffer;
    NTSTATUS Status = STATUS_INVALID_DEVICE_REQUEST;
    ULONG_PTR Information = 0;

    UNREFERENCED_PARAMETER(DeviceObject);

    switch (Code) {
    case IOCTL_ELISHPEP_GET_COUNTERS:
        if ((Buffer == NULL) || (OutLen < sizeof(ELISHPEP_COUNTERS))) {
            Status = STATUS_BUFFER_TOO_SMALL;
            break;
        }
        RtlCopyMemory(Buffer, &g_ElishPepCounters, sizeof(ELISHPEP_COUNTERS));
        Information = sizeof(ELISHPEP_COUNTERS);
        Status = STATUS_SUCCESS;
        break;

    case IOCTL_ELISHPEP_GET_DOMAINS:
        if ((Buffer == NULL) || (OutLen < sizeof(ELISHPEP_DOMAINS_OUT))) {
            Status = STATUS_BUFFER_TOO_SMALL;
            break;
        }
        ElishPepCopyDomainsSnapshot((PELISHPEP_DOMAINS_OUT)Buffer);
        Information = sizeof(ELISHPEP_DOMAINS_OUT);
        Status = STATUS_SUCCESS;
        break;

    case IOCTL_ELISHPEP_GET_CONFIG:
        if ((Buffer == NULL) || (OutLen < sizeof(ELISHPEP_CONFIG))) {
            Status = STATUS_BUFFER_TOO_SMALL;
            break;
        }
        RtlCopyMemory(Buffer, &g_ElishPepConfig, sizeof(ELISHPEP_CONFIG));
        Information = sizeof(ELISHPEP_CONFIG);
        Status = STATUS_SUCCESS;
        break;

    case IOCTL_ELISHPEP_RESET_COUNTERS:
        ElishPepResetCounters();
        Information = 0;
        Status = STATUS_SUCCESS;
        break;

    default:
        break;
    }

    return ElishPepCompleteIrp(Irp, Status, Information);
}

static
VOID
ElishPepUnload(
    _In_ PDRIVER_OBJECT DriverObject
    )
{
    UNREFERENCED_PARAMETER(DriverObject);

    /*
     * DriverUnload is cleared (NULL) once PoFxRegisterPluginEx succeeds.
     * Guard defensively in case anything invokes it unexpectedly.
     */
    if (g_ElishPepCounters.Registered != 0u) {
        KeBugCheckEx(DRIVER_VIOLATION, 0, 0, 0, 0);
    }

    ElishPepStopPeriodicTimer();
    ElishPepHwUnmap();

    if (g_SymlinkCreated) {
        (VOID)IoDeleteSymbolicLink(&g_SymlinkName);
        g_SymlinkCreated = FALSE;
    }

    if (g_ControlDevice != NULL) {
        IoDeleteDevice(g_ControlDevice);
        g_ControlDevice = NULL;
    }

    ElishPepCloseRegistryKeys();
}

static
VOID
ElishPepWireDispatch(
    _In_ PDRIVER_OBJECT DriverObject
    )
{
    DriverObject->DriverExtension->AddDevice = ElishPepAddDevice;
    DriverObject->MajorFunction[IRP_MJ_CREATE] = ElishPepCreateClose;
    DriverObject->MajorFunction[IRP_MJ_CLOSE] = ElishPepCreateClose;
    DriverObject->MajorFunction[IRP_MJ_DEVICE_CONTROL] = ElishPepIoctl;
    DriverObject->MajorFunction[IRP_MJ_PNP] = ElishPepPnp;
    DriverObject->MajorFunction[IRP_MJ_POWER] = ElishPepPower;
    DriverObject->MajorFunction[IRP_MJ_SYSTEM_CONTROL] = ElishPepSystemControl;
}

/* --------------------------------------------------------------------------
 * Boot-driver reinitialization callback (runs after NTFS, CmInitSystem2,
 * acpi.sys, and qcpep are initialized)
 * -------------------------------------------------------------------------- */
static
VOID
ElishPepBootReinit(
    _In_ PDRIVER_OBJECT DriverObject,
    _In_opt_ PVOID Context,
    _In_ ULONG Count
    )
{
    UNREFERENCED_PARAMETER(DriverObject);
    UNREFERENCED_PARAMETER(Context);
    UNREFERENCED_PARAMETER(Count);

    if (g_ElishPepCounters.GuardTripped != 0) {
        return;
    }

    ElishPepOpenRegistryWritable();

    if (g_ElishPepConfig.EnableGuard != 0u) {
        ElishPepWriteDword(g_ParamsKey, L"Guard", 1u, TRUE);
        g_GuardArmed = TRUE;
    }

    if (g_ElishPepConfig.ThermEnable != 0u) {
        (VOID)ElishPepHwProbeTsens();
    }

    ElishPepStartPeriodicTimer();
}

/* --------------------------------------------------------------------------
 * DriverEntry (BOOT_START / Start=0 safe — strictly read-only registry,
 * no ZwCreateKey, no ZwFlushKey, no TSENS probe, no timer startup)
 * -------------------------------------------------------------------------- */
NTSTATUS
DriverEntry(
    _In_ PDRIVER_OBJECT DriverObject,
    _In_ PUNICODE_STRING RegistryPath
    )
{
    NTSTATUS Status;
    ULONG GuardValue = 0u;

    RtlZeroMemory(&g_ElishPepCounters, sizeof(g_ElishPepCounters));
    g_ElishPepCounters.Signature = ELISHPEP_SIGNATURE;
    g_ElishPepCounters.Version   = ELISHPEP_VERSION;
    g_ElishPepCounters.Size      = sizeof(ELISHPEP_COUNTERS);

    ElishPepOpenRegistryReadOnly(RegistryPath);
    ElishPepReadConfig();

    /*
     * Crash-loop Guard (read-only check at BOOT_START): if Guard==1 from a
     * previous unsuccessful boot, skip MMIO and PoFx registration, expose
     * the control device for diagnostics, and return STATUS_SUCCESS cleanly.
     */
    if (g_ElishPepConfig.EnableGuard != 0u) {
        GuardValue = ElishPepReadDword(g_ParamsKey, L"Guard", 0u);
        if (GuardValue == 1u) {
            InterlockedExchange(&g_ElishPepCounters.GuardTripped, 1);
            DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_ERROR_LEVEL,
                       "elishpep: crash-loop Guard tripped (Guard=1) — skipping MMIO and PEP registration\n");

            ElishPepHwInitDefaults();
            ElishPepPpmInit();
            ElishPepWireDispatch(DriverObject);
            DriverObject->DriverUnload = ElishPepUnload;

            Status = ElishPepCreateControlDevice(DriverObject);
            if (!NT_SUCCESS(Status)) {
                DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_ERROR_LEVEL,
                           "elishpep: control device failed in Guard mode 0x%08x\n",
                           (ULONG)Status);
            }
            return STATUS_SUCCESS;
        }
    }

    ElishPepCheckTwoWriterSafety();

    ElishPepHwInitDefaults();
    ElishPepPpmInit();

    Status = ElishPepHwMapAndProbe();
    if (!NT_SUCCESS(Status)) {
        DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_WARNING_LEVEL,
                   "elishpep: ElishPepHwMapAndProbe returned 0x%08x (continuing with fallback)\n",
                   (ULONG)Status);
    }

    if (g_ElishPepConfig.RegisterAsPep != 0u) {
        Status = ElishPepPpmRegister();
        if (!NT_SUCCESS(Status)) {
            DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_ERROR_LEVEL,
                       "elishpep: PEP registration failed 0x%08x (diagnostics remain active)\n",
                       (ULONG)Status);
        }
    } else if (g_ElishPepConfig.VerboseDebug != 0u) {
        DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_INFO_LEVEL,
                   "elishpep: RegisterAsPep=0 — running in diagnostic-only mode\n");
    }

    ElishPepWireDispatch(DriverObject);

    Status = ElishPepCreateControlDevice(DriverObject);
    if (!NT_SUCCESS(Status)) {
        DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_ERROR_LEVEL,
                   "elishpep: ElishPepCreateControlDevice failed 0x%08x\n",
                   (ULONG)Status);
    }

    /*
     * PoFx plugins cannot be safely unloaded after registration.
     * Only expose DriverUnload when NOT registered as a PEP.
     */
    if (g_ElishPepCounters.Registered != 0u) {
        DriverObject->DriverUnload = NULL;
    } else {
        DriverObject->DriverUnload = ElishPepUnload;
    }

    IoRegisterBootDriverReinitialization(DriverObject, ElishPepBootReinit, NULL);

    return STATUS_SUCCESS;
}
