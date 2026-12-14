#include "elish_gpu0.h"
#include "elish_gmu_pt.h"

typedef struct Gpu0Filter {
    PDEVICE_OBJECT lower, pdo;
    IO_REMOVE_LOCK lock;
    PIO_WORKITEM retry;
    ULONG retries;
    ElishGpu0 gpu;
    ElishBoardLink link;
} Gpu0Filter;

DRIVER_INITIALIZE DriverEntry;
static DRIVER_ADD_DEVICE AddFilter;
static DRIVER_UNLOAD UnloadFilter;
static DRIVER_DISPATCH DispatchFilter;
static IO_WORKITEM_ROUTINE FinishRemoval;

static NTSTATUS DrainFilter(Gpu0Filter *f)
{
    NTSTATUS status=ElishGpu0Drain(&f->gpu);
    return status==STATUS_SUCCESS ? ElishUnlinkBoard(&f->link) : status;
}

static VOID QueueFinalDrain(PVOID context)
{
    Gpu0Filter *f=context;
    IoQueueWorkItem(f->retry,FinishRemoval,DelayedWorkQueue,NULL);
}

/* Each queued item retains the DO. No access to the detached stack or
   hardware. The board lease pins its own code and ledger until DropGrant. */
_Use_decl_annotations_
static VOID FinishRemoval(PDEVICE_OBJECT device,PVOID context)
{
    Gpu0Filter *f=device->DeviceExtension;
    UNREFERENCED_PARAMETER(context);
    if (DrainFilter(f)==STATUS_SUCCESS) {
        IoFreeWorkItem(f->retry);
        IoDeleteDevice(device);
        return;
    }
    /* A lost DMA lease is not a transient lock. Never poll forever or
       free backing storage whose quiescence could not be established. */
    if (f->retries>=8) {
        DbgPrintEx(DPFLTR_IHVVIDEO_ID,DPFLTR_ERROR_LEVEL,
                   "ELISH_GPU0 unresolved removal, retaining pinned owner\n");
        IoFreeWorkItem(f->retry);
        f->retry=NULL;
        return;
    }
    LARGE_INTEGER delay;
    delay.QuadPart=-(10000LL << f->retries++);
    KeDelayExecutionThread(KernelMode,FALSE,&delay);
    IoQueueWorkItem(f->retry,FinishRemoval,DelayedWorkQueue,NULL);
}

static NTSTATUS QueryLower(PDEVICE_OBJECT lower,const GUID *id,USHORT version,USHORT size,PINTERFACE out)
{
    KEVENT done;
    IO_STATUS_BLOCK iosb={0};
    iosb.Status=STATUS_NOT_SUPPORTED;
    KeInitializeEvent(&done,NotificationEvent,FALSE);
    PIRP irp=IoBuildSynchronousFsdRequest(IRP_MJ_PNP,lower,NULL,0,NULL,&done,&iosb);
    if (!irp) return STATUS_INSUFFICIENT_RESOURCES;
    irp->IoStatus.Status=STATUS_NOT_SUPPORTED;
    irp->IoStatus.Information=0;
    PIO_STACK_LOCATION s=IoGetNextIrpStackLocation(irp);
    s->MinorFunction=IRP_MN_QUERY_INTERFACE;
    s->Parameters.QueryInterface.InterfaceType=id;
    s->Parameters.QueryInterface.Size=size;
    s->Parameters.QueryInterface.Version=version;
    s->Parameters.QueryInterface.Interface=out;
    s->Parameters.QueryInterface.InterfaceSpecificData=NULL;
    NTSTATUS status=IoCallDriver(lower,irp);
    if (status==STATUS_PENDING) {
        KeWaitForSingleObject(&done,Executive,KernelMode,FALSE,NULL);
        status=iosb.Status;
    }
    return status;
}

static NTSTATUS FetchGrant(PDEVICE_OBJECT device,ElishGrantInterface *lease)
{
    Gpu0Filter *f=device->DeviceExtension;
    ElishBoardLink *l=&f->link;
    NTSTATUS rc=ElishFetchBoardGrant(l,f->pdo,f->lower,f->gpu.owner.ready,QueryLower,lease);
    DbgPrintEx(DPFLTR_IHVVIDEO_ID,DPFLTR_ERROR_LEVEL,
        "ELISH_GPU0 fetch direct=%u/%08lx input=%u/%08lx mmu=%u/%08lx board=%u/%08lx grant=%u/%08lx rc=%08lx\n",
        (unsigned)l->trace.directQueried,(ULONG)l->trace.direct,
        (unsigned)l->trace.inputQueried,(ULONG)l->trace.input,
        (unsigned)l->trace.mmuQueried,(ULONG)l->trace.mmu,
        (unsigned)l->trace.startCalled,(ULONG)l->trace.start,
        (unsigned)l->trace.grantQueried,(ULONG)l->trace.grant,(ULONG)rc);
    return rc;
}

static NTSTATUS CompleteLocal(PIRP irp,NTSTATUS status)
{
    irp->IoStatus.Status=status;
    irp->IoStatus.Information=0;
    IoCompleteRequest(irp,IO_NO_INCREMENT);
    return status;
}

_Use_decl_annotations_
static NTSTATUS DispatchFilter(PDEVICE_OBJECT device,PIRP irp)
{
    Gpu0Filter *f=device->DeviceExtension;
    NTSTATUS status=IoAcquireRemoveLock(&f->lock,irp);
    if (!NT_SUCCESS(status)) return CompleteLocal(irp,status);
    PIO_STACK_LOCATION s=IoGetCurrentIrpStackLocation(irp);
    PDEVICE_OBJECT lower=f->lower;
    if (s->MajorFunction==IRP_MJ_PNP) {
        switch (s->MinorFunction) {
        case IRP_MN_START_DEVICE:
            DbgPrintEx(DPFLTR_IHVVIDEO_ID,DPFLTR_ERROR_LEVEL,"ELISH_GPU0 START begin\n");
            if (!IoForwardIrpSynchronously(lower,irp)) status=STATUS_INSUFFICIENT_RESOURCES;
            else {
                status=irp->IoStatus.Status;
                if (status==STATUS_SUCCESS) {
                    status=ElishGpu0Start(&f->gpu,f->pdo,device,s->Parameters.StartDevice.AllocatedResources,
                                          s->Parameters.StartDevice.AllocatedResourcesTranslated,FetchGrant);
                    DbgPrintEx(DPFLTR_IHVVIDEO_ID,DPFLTR_ERROR_LEVEL,
                               "ELISH_GPU0 optional client=%08lx online=%ld vector=%lu\n",
                               (ULONG)status,f->gpu.online,f->gpu.owner.assigned_irq.vector);
                    status=ElishGpu0OptionalStartStatus(&f->gpu,irp->IoStatus.Status,status);
                    if (!f->gpu.online && f->link.board.resources) {
                        ElishBlockBoard(&f->link,FALSE);
                        if (!f->gpu.lease.grant && ElishUnlinkBoard(&f->link)!=STATUS_SUCCESS)
                            status=STATUS_DEVICE_BUSY;
                    }
                }
            }
            DbgPrintEx(DPFLTR_IHVVIDEO_ID,DPFLTR_ERROR_LEVEL,
                       "ELISH_GPU0 START final=%08lx online=%ld\n",(ULONG)status,f->gpu.online);
            IoReleaseRemoveLock(&f->lock,irp);
            return CompleteLocal(irp,status);
        case IRP_MN_QUERY_INTERFACE:
            status=ElishGpu0Query(&f->gpu,s);
            if (status!=STATUS_NOT_SUPPORTED) {
                IoReleaseRemoveLock(&f->lock,irp);
                return CompleteLocal(irp,status);
            }
            break;
        case IRP_MN_SURPRISE_REMOVAL:
            ElishBlockBoard(&f->link,TRUE);
            ElishClosePort(&f->gpu.owner.port);
            ElishGpu0Offline(&f->gpu);
            while (InterlockedCompareExchange(&f->gpu.owner.port.io_users,0,0)!=(LONG)0x80000000u) {
                LARGE_INTEGER pause;
                pause.QuadPart=-10000;
                KeDelayExecutionThread(KernelMode,FALSE,&pause);
            }
            break;
        case IRP_MN_STOP_DEVICE:
            ElishBlockBoard(&f->link,FALSE);
            ElishGpu0Offline(&f->gpu);
            break;
        case IRP_MN_REMOVE_DEVICE:
            ElishBlockBoard(&f->link,TRUE);
            ElishGpu0Offline(&f->gpu);
            IoReleaseRemoveLockAndWait(&f->lock,irp);
            /* The upper owner releases its runtime before forwarding REMOVE.
               Never free a live callback target on a broken rundown contract. */
            {
                NTSTATUS drain=DrainFilter(f);
                IoSkipCurrentIrpStackLocation(irp);
                status=IoCallDriver(lower,irp);
                IoDetachDevice(lower);
                if (drain==STATUS_SUCCESS) {
                    IoFreeWorkItem(f->retry);
                    IoDeleteDevice(device);
                } else if (!ElishArmLastRelease(&f->gpu.owner.publisher,QueueFinalDrain,f)) {
                    QueueFinalDrain(f);
                }
                return status;
            }
        }
    }
    IoSkipCurrentIrpStackLocation(irp);
    status=IoCallDriver(lower,irp);
    IoReleaseRemoveLock(&f->lock,irp);
    return status;
}

/* On success the attached stack owns device and its preallocated retry
   item until IRP_MN_REMOVE_DEVICE. The analyzer only sees this function.
   Both allocation failures and failed attach unwind here. */
#pragma warning(push)
#pragma warning(disable:6014)
_Use_decl_annotations_
static NTSTATUS AddFilter(PDRIVER_OBJECT driver,PDEVICE_OBJECT pdo)
{
    PDEVICE_OBJECT device=NULL;
    PDEVICE_OBJECT top=IoGetAttachedDeviceReference(pdo);
    NTSTATUS status=IoCreateDevice(driver,sizeof(Gpu0Filter),NULL,top->DeviceType,
                                    top->Characteristics&FILE_DEVICE_SECURE_OPEN,FALSE,&device);
    ObDereferenceObject(top);
    if (!NT_SUCCESS(status)) return status;
    Gpu0Filter *f=device->DeviceExtension;
    f->pdo=pdo;
    f->retry=IoAllocateWorkItem(device);
    if (!f->retry) {
        IoDeleteDevice(device);
        return STATUS_INSUFFICIENT_RESOURCES;
    }
    IoInitializeRemoveLock(&f->lock,'0GpE',0,0);
    status=IoAttachDeviceToDeviceStackSafe(device,pdo,&f->lower);
    if (!NT_SUCCESS(status)) {
        IoFreeWorkItem(f->retry);
        IoDeleteDevice(device);
        return status;
    }
    device->Flags|=f->lower->Flags&(DO_BUFFERED_IO|DO_DIRECT_IO|DO_POWER_PAGABLE);
    device->Flags&=~DO_DEVICE_INITIALIZING;
    return STATUS_SUCCESS;
}
#pragma warning(pop)

_Use_decl_annotations_
static VOID UnloadFilter(PDRIVER_OBJECT driver)
{
    UNREFERENCED_PARAMETER(driver);
}

_Use_decl_annotations_
NTSTATUS DriverEntry(PDRIVER_OBJECT driver,PUNICODE_STRING path)
{
    UNREFERENCED_PARAMETER(path);
    for (ULONG i=0;i<=IRP_MJ_MAXIMUM_FUNCTION;++i) driver->MajorFunction[i]=DispatchFilter;
    driver->DriverExtension->AddDevice=AddFilter;
    driver->DriverUnload=UnloadFilter;
    return STATUS_SUCCESS;
}
