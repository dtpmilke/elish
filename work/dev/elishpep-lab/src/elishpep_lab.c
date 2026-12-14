/*
 * elishpep_lab.c — WDM-оболочка лабораторного PEP для elish (SM8250).
 *
 * Что делает:
 *   - создаёт control device \Device\ElishPepLab (IOCTL для счётчиков);
 *   - читает Parameters\* из ключа службы;
 *   - при RegisterAsPep=1 вызывает PoFxRegisterPlugin и передаёт в
 *     elishpep_lpi.c три callback'а (DPM/PPM/ACPI);
 *   - при RegisterAsPep=0 работает как безопасная библиотека счётчиков
 *     рядом с qcpep (ничего не регистрирует).
 *
 * Чего НЕ делает: MMIO, RPMh/TCS, PDC, ICB, ACPI/DPM-обслуживание устройств,
 * подпись, установка. Это offline-лаборатория; см. REPORT.md.
 */
#include "elishpep_lpi.h"

#define ELISH_PEP_LAB_POOL_TAG 0x50494C45ul /* 'ELIP' */

#define IOCTL_ELISHPEP_GET_COUNTERS \
    CTL_CODE(FILE_DEVICE_UNKNOWN, 0x800, METHOD_BUFFERED, FILE_READ_DATA)
#define IOCTL_ELISHPEP_GET_STATE \
    CTL_CODE(FILE_DEVICE_UNKNOWN, 0x801, METHOD_BUFFERED, FILE_READ_DATA)
#define IOCTL_ELISHPEP_RESET_COUNTERS \
    CTL_CODE(FILE_DEVICE_UNKNOWN, 0x802, METHOD_BUFFERED, FILE_WRITE_DATA)
#define IOCTL_ELISHPEP_GET_CONFIG \
    CTL_CODE(FILE_DEVICE_UNKNOWN, 0x803, METHOD_BUFFERED, FILE_READ_DATA)

DRIVER_INITIALIZE DriverEntry;
static DRIVER_ADD_DEVICE ElishPepLabAddDevice;
static DRIVER_UNLOAD ElishPepLabUnload;
static DRIVER_DISPATCH ElishPepLabPnp;
static DRIVER_DISPATCH ElishPepLabPower;
static DRIVER_DISPATCH ElishPepLabCreateClose;
static DRIVER_DISPATCH ElishPepLabIoctl;

typedef struct _ELISH_PEP_LAB_DEVEXT {
    PDEVICE_OBJECT Lower;
} ELISH_PEP_LAB_DEVEXT, *PELISH_PEP_LAB_DEVEXT;

static PDEVICE_OBJECT g_ElishPepLabControlDevice;
static BOOLEAN g_ElishPepLabSymlinkCreated;
static BOOLEAN g_ElishPepLabRegistered;
static HANDLE g_ElishPepLabServiceKey;
static HANDLE g_ElishPepLabParamsKey;

static UNICODE_STRING g_ElishPepLabDeviceName;
static UNICODE_STRING g_ElishPepLabSymlinkName;

static
ULONG
ElishPepLabReadDword(
    _In_ HANDLE Key,
    _In_ PCWSTR ValueName,
    _In_ ULONG Default
    )
{
    UNICODE_STRING Name;
    UCHAR Buffer[sizeof(KEY_VALUE_PARTIAL_INFORMATION) + sizeof(ULONG)];
    ULONG ResultLength = 0;
    NTSTATUS Status;
    PKEY_VALUE_PARTIAL_INFORMATION Info;

    if (Key == NULL) {
        return Default;
    }

    RtlInitUnicodeString(&Name, ValueName);
    Status = ZwQueryValueKey(Key, &Name, KeyValuePartialInformation,
                             Buffer, sizeof(Buffer), &ResultLength);
    if (!NT_SUCCESS(Status)) {
        return Default;
    }

    Info = (PKEY_VALUE_PARTIAL_INFORMATION)Buffer;
    if ((Info->Type != REG_DWORD) || (Info->DataLength != sizeof(ULONG))) {
        return Default;
    }

    return *(PULONG)Info->Data;
}

static
VOID
ElishPepLabReadConfig(VOID)
{
    /*
     * Default 0: рядом с qcpep драйвер только считается. Для эксперимента
     * "второй PEP" координатор ставит RegisterAsPep=1 и грузится под kd.
     */
    g_ElishPepLpiConfig.RegisterAsPep =
        ElishPepLabReadDword(g_ElishPepLabParamsKey, L"RegisterAsPep", 0);
    g_ElishPepLpiConfig.OverrideLpiStates =
        ElishPepLabReadDword(g_ElishPepLabParamsKey, L"OverrideLpiStates", 0);
    g_ElishPepLpiConfig.PreExecuteStatus =
        ElishPepLabReadDword(g_ElishPepLabParamsKey, L"PreExecuteStatus", 0);
    g_ElishPepLpiConfig.RegistrySnapshot =
        ElishPepLabReadDword(g_ElishPepLabParamsKey, L"RegistrySnapshot", 1);
    g_ElishPepLpiConfig.VerboseDebug =
        ElishPepLabReadDword(g_ElishPepLabParamsKey, L"VerboseDebug", 1);
}

static
NTSTATUS
ElishPepLabOpenRegistry(
    _In_opt_ PUNICODE_STRING RegistryPath
    )
{
    OBJECT_ATTRIBUTES ObjectAttributes;
    UNICODE_STRING ParametersName;
    NTSTATUS Status;

    if (RegistryPath == NULL) {
        return STATUS_INVALID_PARAMETER;
    }

    InitializeObjectAttributes(&ObjectAttributes, RegistryPath,
                               OBJ_CASE_INSENSITIVE | OBJ_KERNEL_HANDLE,
                               NULL, NULL);
    Status = ZwOpenKey(&g_ElishPepLabServiceKey,
                       KEY_READ | KEY_SET_VALUE, &ObjectAttributes);
    if (!NT_SUCCESS(Status)) {
        Status = ZwOpenKey(&g_ElishPepLabServiceKey, KEY_READ,
                           &ObjectAttributes);
    }
    if (!NT_SUCCESS(Status)) {
        return Status;
    }

    RtlInitUnicodeString(&ParametersName, L"Parameters");
    InitializeObjectAttributes(&ObjectAttributes, &ParametersName,
                               OBJ_CASE_INSENSITIVE | OBJ_KERNEL_HANDLE,
                               g_ElishPepLabServiceKey, NULL);
    Status = ZwOpenKey(&g_ElishPepLabParamsKey,
                       KEY_READ | KEY_SET_VALUE, &ObjectAttributes);
    if (!NT_SUCCESS(Status)) {
        Status = ZwOpenKey(&g_ElishPepLabParamsKey, KEY_READ,
                           &ObjectAttributes);
    }

    return Status;
}

static
VOID
ElishPepLabLogSnapshot(VOID)
{
    ELISH_PEP_LPI_COUNTERS Counters;
    UNICODE_STRING ValueName;

    if ((g_ElishPepLabParamsKey == NULL) ||
        (g_ElishPepLpiConfig.RegistrySnapshot == 0) ||
        (KeGetCurrentIrql() != PASSIVE_LEVEL)) {
        return;
    }

    ElishPepLpiCopyCounters(&Counters);
    RtlInitUnicodeString(&ValueName, L"LpiSnapshot");
    (VOID)ZwSetValueKey(g_ElishPepLabParamsKey, &ValueName, 0, REG_BINARY,
                        &Counters, sizeof(Counters));
}

static
NTSTATUS
ElishPepLabCreateControlDevice(
    _In_ PDRIVER_OBJECT DriverObject
    )
{
    NTSTATUS Status;

    RtlInitUnicodeString(&g_ElishPepLabDeviceName, L"\\Device\\ElishPepLab");
    RtlInitUnicodeString(&g_ElishPepLabSymlinkName,
                         L"\\DosDevices\\ElishPepLab");

    Status = IoCreateDevice(DriverObject, 0, &g_ElishPepLabDeviceName,
                            FILE_DEVICE_UNKNOWN, FILE_DEVICE_SECURE_OPEN,
                            FALSE, &g_ElishPepLabControlDevice);
    if (!NT_SUCCESS(Status)) {
        return Status;
    }

    g_ElishPepLabControlDevice->Flags |= DO_BUFFERED_IO;
    g_ElishPepLabControlDevice->Flags &= ~DO_DEVICE_INITIALIZING;

    IoDeleteSymbolicLink(&g_ElishPepLabSymlinkName);
    Status = IoCreateSymbolicLink(&g_ElishPepLabSymlinkName,
                                  &g_ElishPepLabDeviceName);
    if (!NT_SUCCESS(Status)) {
        IoDeleteDevice(g_ElishPepLabControlDevice);
        g_ElishPepLabControlDevice = NULL;
        return Status;
    }

    g_ElishPepLabSymlinkCreated = TRUE;
    return STATUS_SUCCESS;
}

static
NTSTATUS
ElishPepLabAddDevice(
    _In_ PDRIVER_OBJECT DriverObject,
    _In_ PDEVICE_OBJECT PhysicalDeviceObject
    )
{
    PDEVICE_OBJECT DeviceObject;
    PELISH_PEP_LAB_DEVEXT Extension;
    PDEVICE_OBJECT Lower;
    NTSTATUS Status;

    Status = IoCreateDevice(DriverObject, sizeof(ELISH_PEP_LAB_DEVEXT), NULL,
                            FILE_DEVICE_UNKNOWN, FILE_DEVICE_SECURE_OPEN,
                            FALSE, &DeviceObject);
    if (!NT_SUCCESS(Status)) {
        return Status;
    }

    Extension = (PELISH_PEP_LAB_DEVEXT)DeviceObject->DeviceExtension;
    RtlZeroMemory(Extension, sizeof(*Extension));

    Lower = IoAttachDeviceToDeviceStack(DeviceObject, PhysicalDeviceObject);
    if (Lower == NULL) {
        IoDeleteDevice(DeviceObject);
        return STATUS_NO_SUCH_DEVICE;
    }

    Extension->Lower = Lower;
    DeviceObject->Flags |= DO_BUFFERED_IO | DO_POWER_PAGABLE;
    DeviceObject->Flags &= ~DO_DEVICE_INITIALIZING;
    return STATUS_SUCCESS;
}

static
NTSTATUS
ElishPepLabComplete(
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
ElishPepLabPnp(
    _In_ PDEVICE_OBJECT DeviceObject,
    _In_ PIRP Irp
    )
{
    PELISH_PEP_LAB_DEVEXT Extension =
        (PELISH_PEP_LAB_DEVEXT)DeviceObject->DeviceExtension;
    PIO_STACK_LOCATION Stack = IoGetCurrentIrpStackLocation(Irp);
    NTSTATUS Status;

    switch (Stack->MinorFunction) {
    case IRP_MN_QUERY_REMOVE_DEVICE:
    case IRP_MN_QUERY_STOP_DEVICE:
        if (g_ElishPepLabRegistered) {
            DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_WARNING_LEVEL,
                       "elishpep: refusing remove/stop after PEP registration\n");
            return ElishPepLabComplete(Irp, STATUS_UNSUCCESSFUL, 0);
        }
        break;

    case IRP_MN_REMOVE_DEVICE:
        if (g_ElishPepLabRegistered) {
            DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_ERROR_LEVEL,
                       "elishpep: remove after PEP registration -> bugcheck\n");
            KeBugCheckEx(DRIVER_VIOLATION, 0, 0, 0, 0);
        }
        IoSkipCurrentIrpStackLocation(Irp);
        Status = IoCallDriver(Extension->Lower, Irp);
        IoDetachDevice(Extension->Lower);
        IoDeleteDevice(DeviceObject);
        return Status;

    default:
        break;
    }

    IoSkipCurrentIrpStackLocation(Irp);
    return IoCallDriver(Extension->Lower, Irp);
}

static
NTSTATUS
ElishPepLabPower(
    _In_ PDEVICE_OBJECT DeviceObject,
    _In_ PIRP Irp
    )
{
    PELISH_PEP_LAB_DEVEXT Extension =
        (PELISH_PEP_LAB_DEVEXT)DeviceObject->DeviceExtension;

    PoStartNextPowerIrp(Irp);
    IoSkipCurrentIrpStackLocation(Irp);
    return PoCallDriver(Extension->Lower, Irp);
}

static
NTSTATUS
ElishPepLabCreateClose(
    _In_ PDEVICE_OBJECT DeviceObject,
    _In_ PIRP Irp
    )
{
    UNREFERENCED_PARAMETER(DeviceObject);
    return ElishPepLabComplete(Irp, STATUS_SUCCESS, 0);
}

static
NTSTATUS
ElishPepLabIoctl(
    _In_ PDEVICE_OBJECT DeviceObject,
    _In_ PIRP Irp
    )
{
    PIO_STACK_LOCATION Stack = IoGetCurrentIrpStackLocation(Irp);
    ULONG ControlCode = Stack->Parameters.DeviceIoControl.IoControlCode;
    ULONG OutputLength = Stack->Parameters.DeviceIoControl.OutputBufferLength;
    PVOID Buffer = Irp->AssociatedIrp.SystemBuffer;
    NTSTATUS Status = STATUS_INVALID_DEVICE_REQUEST;
    ULONG_PTR Information = 0;

    UNREFERENCED_PARAMETER(DeviceObject);

    switch (ControlCode) {
    case IOCTL_ELISHPEP_GET_COUNTERS:
        if (OutputLength < sizeof(ELISH_PEP_LPI_COUNTERS)) {
            Status = STATUS_BUFFER_TOO_SMALL;
            break;
        }
        ElishPepLpiCopyCounters((PELISH_PEP_LPI_COUNTERS)Buffer);
        Information = sizeof(ELISH_PEP_LPI_COUNTERS);
        Status = STATUS_SUCCESS;
        break;

    case IOCTL_ELISHPEP_GET_STATE:
        if (OutputLength < sizeof(ELISH_PEP_LPI_STATE)) {
            Status = STATUS_BUFFER_TOO_SMALL;
            break;
        }
        ElishPepLpiCopyState((PELISH_PEP_LPI_STATE)Buffer);
        Information = sizeof(ELISH_PEP_LPI_STATE);
        Status = STATUS_SUCCESS;
        break;

    case IOCTL_ELISHPEP_RESET_COUNTERS:
        ElishPepLpiResetCounters();
        Status = STATUS_SUCCESS;
        break;

    case IOCTL_ELISHPEP_GET_CONFIG:
        if (OutputLength < sizeof(ELISH_PEP_LPI_CONFIG)) {
            Status = STATUS_BUFFER_TOO_SMALL;
            break;
        }
        RtlCopyMemory(Buffer, &g_ElishPepLpiConfig,
                      sizeof(ELISH_PEP_LPI_CONFIG));
        Information = sizeof(ELISH_PEP_LPI_CONFIG);
        Status = STATUS_SUCCESS;
        break;

    default:
        break;
    }

    return ElishPepLabComplete(Irp, Status, Information);
}

static
VOID
ElishPepLabUnload(
    _In_ PDRIVER_OBJECT DriverObject
    )
{
    UNREFERENCED_PARAMETER(DriverObject);

    if (g_ElishPepLabRegistered) {
        /*
         * PoFx не поддерживает unregister. Выгрузка после успешной
         * регистрации оставила бы висячие callback'и; как в WDK-примере
         * Platform Extension, это фатальная ошибка.
         */
        DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_ERROR_LEVEL,
                   "elishpep: unload after registration -> bugcheck\n");
        KeBugCheckEx(DRIVER_VIOLATION, 0, 0, 0, 0);
    }

    if (g_ElishPepLabSymlinkCreated) {
        IoDeleteSymbolicLink(&g_ElishPepLabSymlinkName);
        g_ElishPepLabSymlinkCreated = FALSE;
    }
    if (g_ElishPepLabControlDevice != NULL) {
        IoDeleteDevice(g_ElishPepLabControlDevice);
        g_ElishPepLabControlDevice = NULL;
    }
    if (g_ElishPepLabParamsKey != NULL) {
        ZwClose(g_ElishPepLabParamsKey);
        g_ElishPepLabParamsKey = NULL;
    }
    if (g_ElishPepLabServiceKey != NULL) {
        ZwClose(g_ElishPepLabServiceKey);
        g_ElishPepLabServiceKey = NULL;
    }
}

NTSTATUS
DriverEntry(
    _In_ PDRIVER_OBJECT DriverObject,
    _In_ PUNICODE_STRING RegistryPath
    )
{
    NTSTATUS Status;
    ULONG Index;

    ElishPepLpiInitialize();
    ElishPepLpiSetLogCallback(ElishPepLabLogSnapshot);

    (VOID)ElishPepLabOpenRegistry(RegistryPath);
    ElishPepLabReadConfig();

    Status = ElishPepLabCreateControlDevice(DriverObject);
    if (!NT_SUCCESS(Status)) {
        DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_ERROR_LEVEL,
                   "elishpep: control device failed 0x%08x\n", (ULONG)Status);
        if (g_ElishPepLabParamsKey != NULL) {
            ZwClose(g_ElishPepLabParamsKey);
            g_ElishPepLabParamsKey = NULL;
        }
        if (g_ElishPepLabServiceKey != NULL) {
            ZwClose(g_ElishPepLabServiceKey);
            g_ElishPepLabServiceKey = NULL;
        }
        return Status;
    }

    DriverObject->DriverExtension->AddDevice = ElishPepLabAddDevice;
    DriverObject->DriverUnload = ElishPepLabUnload;
    DriverObject->MajorFunction[IRP_MJ_CREATE] = ElishPepLabCreateClose;
    DriverObject->MajorFunction[IRP_MJ_CLOSE] = ElishPepLabCreateClose;
    DriverObject->MajorFunction[IRP_MJ_CLEANUP] = ElishPepLabCreateClose;
    DriverObject->MajorFunction[IRP_MJ_DEVICE_CONTROL] = ElishPepLabIoctl;
    DriverObject->MajorFunction[IRP_MJ_PNP] = ElishPepLabPnp;
    DriverObject->MajorFunction[IRP_MJ_POWER] = ElishPepLabPower;
    for (Index = 0; Index <= IRP_MJ_MAXIMUM_FUNCTION; Index++) {
        if (DriverObject->MajorFunction[Index] == NULL) {
            DriverObject->MajorFunction[Index] = ElishPepLabCreateClose;
        }
    }

    if (g_ElishPepLpiConfig.RegisterAsPep != 0) {
        Status = ElishPepLpiRegister();
        g_ElishPepLabRegistered = NT_SUCCESS(Status);
        if (!NT_SUCCESS(Status)) {
            /*
             * Не валим загрузку: диагностический драйвер должен остаться,
             * чтобы IOCTL показал RegisterStatus. Второй PEP для PPM/LPI
             * всё равно не является поддерживаемым сценарием.
             */
            DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_ERROR_LEVEL,
                       "elishpep: registration failed 0x%08x (continuing)\n",
                       (ULONG)Status);
        }
    } else {
        DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_INFO_LEVEL,
                   "elishpep: RegisterAsPep=0, library-only mode\n");
    }

    return STATUS_SUCCESS;
}
