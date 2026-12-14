/* One-shot, demand-start diagnostic. No device object or private operations. */
#ifndef PROBE_TEST
#include "../src/a650_smmu.c"
#endif
#include <wdmguid.h>

typedef struct {
    INTERFACE header;
    UCHAR opaque[0x198 - sizeof(INTERFACE)];
} ProbeV1;
C_ASSERT(sizeof(ProbeV1) == 0x198);

static const GUID v1 = {0xfbf4f730,0x5d06,0x4b12,{0xa3,0xe3,0x83,0xbd,0x94,0xed,0x1a,0x45}};
static volatile LONG removing;

static DRIVER_NOTIFICATION_CALLBACK_ROUTINE TargetChange;
_Use_decl_annotations_
static NTSTATUS TargetChange(PVOID notification, PVOID context)
{
    UNREFERENCED_PARAMETER(context);
    const TARGET_DEVICE_REMOVAL_NOTIFICATION *n = notification;
    if (IsEqualGUID(&n->Event, &GUID_TARGET_DEVICE_QUERY_REMOVE)) {
        InterlockedExchange(&removing, 1);
        return STATUS_UNSUCCESSFUL; /* veto only during the synchronous probe */
    }
    if (IsEqualGUID(&n->Event, &GUID_TARGET_DEVICE_REMOVE_COMPLETE))
        InterlockedExchange(&removing, 1);
    return STATUS_SUCCESS;
}

static NTSTATUS QueryV1(PDEVICE_OBJECT target)
{
    KEVENT done;
    IO_STATUS_BLOCK result = {0};
    result.Status = STATUS_NOT_SUPPORTED;
    ProbeV1 data = {0};
    KeInitializeEvent(&done, NotificationEvent, FALSE);
    PIRP irp = IoBuildSynchronousFsdRequest(IRP_MJ_PNP,target,NULL,0,NULL,&done,&result);
    if (!irp) return STATUS_INSUFFICIENT_RESOURCES;
    irp->IoStatus.Status = STATUS_NOT_SUPPORTED;
    irp->IoStatus.Information = 0;
    PIO_STACK_LOCATION s = IoGetNextIrpStackLocation(irp);
    s->MajorFunction = IRP_MJ_PNP;
    s->MinorFunction = IRP_MN_QUERY_INTERFACE;
    s->Parameters.QueryInterface.InterfaceType = &v1;
    s->Parameters.QueryInterface.Version = 1;
    s->Parameters.QueryInterface.Size = sizeof(data);
    s->Parameters.QueryInterface.Interface = &data.header;
    s->Parameters.QueryInterface.InterfaceSpecificData = NULL;
    NTSTATUS status = IoCallDriver(target,irp);
    if (status == STATUS_PENDING) {
        KeWaitForSingleObject(&done,Executive,KernelMode,FALSE,NULL);
        status = result.Status;
    }
    if (status != STATUS_SUCCESS)
        return NT_SUCCESS(status) ? STATUS_INVALID_DEVICE_STATE : status;
    INTERFACE *h = &data.header;
    if (h->Size != sizeof(data) || h->Version != 1 || !h->Context ||
        !h->InterfaceReference || !h->InterfaceDereference)
        status = STATUS_REVISION_MISMATCH;
    if (h->InterfaceDereference) h->InterfaceDereference(h->Context);
    return status;
}

static NTSTATUS RunProbe(PDRIVER_OBJECT driver)
{
    PWSTR list = NULL;
    NTSTATUS status = IoGetDeviceInterfaces(&gpu_smmu_device_interface,NULL,0,&list);
    if (status != STATUS_SUCCESS) return status;
    if (!list) return STATUS_NO_SUCH_DEVICE;
    PFILE_OBJECT held = NULL;
    PDEVICE_OBJECT target = NULL;
    for (PWSTR p = list; *p;) {
        UNICODE_STRING name;
        RtlInitUnicodeString(&name,p);
        p += name.Length / sizeof(WCHAR) + 1;
        PFILE_OBJECT file;
        PDEVICE_OBJECT device;
        status = IoGetDeviceObjectPointer(&name,FILE_READ_ATTRIBUTES,&file,&device);
        if (status != STATUS_SUCCESS) break;
        status = CheckSmmuHardwareId(device,NULL);
        if (status == STATUS_SUCCESS && !held) {
            held = file;
            target = device;
            continue;
        }
        ObDereferenceObject(file);
        if (status == STATUS_NO_SUCH_DEVICE) { status = STATUS_SUCCESS; continue; }
        if (status == STATUS_SUCCESS) status = STATUS_DEVICE_CONFIGURATION_ERROR;
        break;
    }
    ExFreePool(list);
    if (!held) return status == STATUS_SUCCESS ? STATUS_NO_SUCH_DEVICE : status;
    if (status == STATUS_SUCCESS) {
        PVOID ticket = NULL;
        status = IoRegisterPlugPlayNotification(EventCategoryTargetDeviceChange,0,held,
                                                 driver,TargetChange,NULL,&ticket);
        if (status == STATUS_SUCCESS) {
            status = InterlockedCompareExchange(&removing,0,0) ? STATUS_DELETE_PENDING : QueryV1(target);
            NTSTATUS release = IoUnregisterPlugPlayNotificationEx(ticket);
            if (release != STATUS_SUCCESS) status = release;
            if (InterlockedCompareExchange(&removing,0,0)) status = STATUS_DELETE_PENDING;
        }
    }
    ObDereferenceObject(held);
    return status;
}

#ifndef PROBE_TEST
static DRIVER_UNLOAD Unload;
_Use_decl_annotations_
static VOID Unload(PDRIVER_OBJECT driver) { UNREFERENCED_PARAMETER(driver); }

DRIVER_INITIALIZE DriverEntry;
_Use_decl_annotations_
NTSTATUS DriverEntry(PDRIVER_OBJECT driver,PUNICODE_STRING path)
{
    UNREFERENCED_PARAMETER(path);
    driver->DriverUnload = Unload;
    NTSTATUS status = RunProbe(driver);
    DbgPrintEx(DPFLTR_IHVVIDEO_ID,DPFLTR_ERROR_LEVEL,"ELISH_MMU1_V1 status=0x%08lx\n",(ULONG)status);
    return status != STATUS_SUCCESS && NT_SUCCESS(status) ? STATUS_INVALID_DEVICE_STATE : status;
}
#endif
