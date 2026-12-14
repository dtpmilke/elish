typedef struct Gpu0Filter {
    PDEVICE_OBJECT lower, pdo;
    IO_REMOVE_LOCK lock;
    PIO_WORKITEM retry;
    ULONG retries;
    ElishGpu0 gpu;
} Gpu0Filter;
static VOID FinishRemoval(PDEVICE_OBJECT device,PVOID context)
{
    Gpu0Filter *f=device->DeviceExtension;
    UNREFERENCED_PARAMETER(context);
    if (ElishGpu0Drain(&f->gpu)==STATUS_SUCCESS) {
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