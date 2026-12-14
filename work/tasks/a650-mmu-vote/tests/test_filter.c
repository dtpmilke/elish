#include "../src/elish_gpu0.h"
#include <stdio.h>
static DEVICE_OBJECT dev,bus;
static unsigned fail,deleted,freed,queued,busy,logs,waits,refs;
static NTSTATUS CreateTestFilter(PDRIVER_OBJECT driver,PDEVICE_OBJECT *out)
{
    (void)driver;
    if (fail==1) return STATUS_INSUFFICIENT_RESOURCES;
    *out=&dev;
    return STATUS_SUCCESS;
}
static NTSTATUS AttachTestFilter(PDEVICE_OBJECT *out)
{
    if (fail==3) return STATUS_NO_SUCH_DEVICE;
    *out=&bus;
    return STATUS_SUCCESS;
}
static NTSTATUS DrainTestFilter(ElishGpu0 *g)
{
    (void)g;
    if (!busy) return STATUS_SUCCESS;
    --busy;
    return STATUS_DEVICE_BUSY;
}
#undef ObDereferenceObject
#undef IoInitializeRemoveLock
#undef DbgPrintEx
#define IoGetAttachedDeviceReference(p) (++refs,(p))
#define ObDereferenceObject(p) ((void)(p),--refs)
#define IoCreateDevice(d,n,a,b,c,e,o) CreateTestFilter(d,o)
#define IoAllocateWorkItem(d) (fail==2 ? NULL : (PIO_WORKITEM)(d))
#define IoDeleteDevice(d) (++deleted)
#define IoFreeWorkItem(w) (++freed)
#define IoInitializeRemoveLock(a,b,c,d) ((void)0)
#define IoAttachDeviceToDeviceStackSafe(d,p,o) AttachTestFilter(o)
#define IoQueueWorkItem(a,b,c,d) (++queued)
#define ElishGpu0Drain(g) DrainTestFilter(g)
#define KeDelayExecutionThread(a,b,d) ((void)(d),++waits)
#define DbgPrintEx(...) (++logs)
#include "lifetime.inc"
#define EXPECT(x) do { if (!(x)) { printf("FAIL %d\n",__LINE__); return 1; } } while(0)
int main(void)
{
    static Gpu0Filter extension;
    dev.DeviceExtension=&extension;
    for (fail=1;fail<=3;++fail) {
        deleted=freed=0;
        EXPECT(!NT_SUCCESS(AddFilter(NULL,&bus)));
        EXPECT(!refs && deleted==(unsigned)(fail!=1) && freed==(unsigned)(fail==3));
    }
    puts("PASS: device creation, work item and attach failures unwind exactly once");
    for (unsigned scenario=0;scenario<3;++scenario) {
        RtlZeroMemory(&extension,sizeof(extension));
        deleted=freed=queued=logs=waits=fail=0;
        EXPECT(AddFilter(NULL,&bus)==STATUS_SUCCESS && !refs && !deleted && !freed);
        busy=scenario==2 ? 100u : scenario;
        unsigned calls=0;
        do {
            FinishRemoval(&dev,NULL);
            ++calls;
            EXPECT(calls<=9);
        } while (queued==calls);
        EXPECT(freed==1 && waits==queued && !refs);
        if (scenario<2) EXPECT(deleted==1 && !logs && queued==scenario);
        else EXPECT(!deleted && logs==1 && queued==8 && !extension.retry);
    }
    puts("PASS: worker release, BUSY then release, persistent BUSY retains device after 8 retries");
    return 0;
}
