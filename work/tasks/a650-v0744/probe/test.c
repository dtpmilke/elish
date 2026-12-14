#include <ntifs.h>
#include <initguid.h>
#include <stdio.h>
#include <stdlib.h>
#define PROBE_TEST
#define REQUIRE(x) do { if (!(x)) { printf("FAIL line %d\n",__LINE__); exit(1); } } while(0)
static IRP request;
static IO_STACK_LOCATION slot;
static IO_STATUS_BLOCK *resultPtr;
static int mode, files, regs, releases, calls, waits;
static WCHAR links[] = L"1\0" L"0\0";
static int token;
static void Drop(PVOID p) { REQUIRE(p == &token && files == 1 && regs == 1); ++releases; }
static NTSTATUS Dispatch(PDEVICE_OBJECT t,PIRP i);
static NTSTATUS RegisterMock(PVOID *ticket);
static NTSTATUS OpenMock(PUNICODE_STRING n,PFILE_OBJECT *f,PDEVICE_OBJECT *d)
{
    if (mode == 9 && *n->Buffer == '0') return STATUS_ACCESS_DENIED;
    *f = (PFILE_OBJECT)n->Buffer;
    *d = (PDEVICE_OBJECT)n->Buffer;
    ++files;
    return STATUS_SUCCESS;
}
#undef IoGetNextIrpStackLocation
#undef IoCallDriver
#undef ObDereferenceObject
#undef ExFreePool
#undef RtlInitUnicodeString
#undef KeInitializeEvent
#define KeInitializeEvent(e,t,f) ((void)(e))
#define IoGetNextIrpStackLocation(i) (&slot)
#define IoBuildSynchronousFsdRequest(a,b,c,d,e,f,g) (resultPtr=(g),mode==1 ? NULL : &request)
#define IoCallDriver(t,i) Dispatch(t,i)
#define KeWaitForSingleObject(a,b,c,d,e) (++waits)
#define IoGetDeviceInterfaces(a,b,c,d) (*(d)=links,STATUS_SUCCESS)
#define RtlInitUnicodeString(n,p) ((n)->Buffer=(p),(n)->Length=2)
#define IoGetDeviceObjectPointer(n,a,f,d) OpenMock(n,f,d)
#define CheckSmmuHardwareId(d,p) ((mode==8 || (*(WCHAR *)(d)=='0' && mode!=7)) ? STATUS_NO_SUCH_DEVICE : STATUS_SUCCESS)
#define ObDereferenceObject(f) (--files)
#define ExFreePool(l) ((void)(l))
#define IoRegisterPlugPlayNotification(a,b,c,d,e,f,g) ((void)(d),RegisterMock(g))
#define IoUnregisterPlugPlayNotificationEx(t) (--regs, STATUS_SUCCESS)
#include "probe.c"
static NTSTATUS RegisterMock(PVOID *ticket)
{
    if (mode == 10) return STATUS_ACCESS_DENIED;
    ++regs;
    *ticket = &token;
    if (mode == 11) {
        TARGET_DEVICE_REMOVAL_NOTIFICATION n = {0};
        n.Event = GUID_TARGET_DEVICE_QUERY_REMOVE;
        REQUIRE(TargetChange(&n,NULL)==STATUS_UNSUCCESSFUL);
    }
    return STATUS_SUCCESS;
}
static NTSTATUS Dispatch(PDEVICE_OBJECT t,PIRP i)
{
    REQUIRE(*(WCHAR*)t=='1' && i->IoStatus.Status==STATUS_NOT_SUPPORTED && files==1 && regs==1);
    REQUIRE(slot.MajorFunction==IRP_MJ_PNP && slot.MinorFunction==IRP_MN_QUERY_INTERFACE);
    REQUIRE(slot.Parameters.QueryInterface.Version==1 && slot.Parameters.QueryInterface.Size==0x198 &&
        slot.Parameters.QueryInterface.InterfaceType==&v1 && !slot.Parameters.QueryInterface.InterfaceSpecificData);
    ++calls;
    if (mode==2) return STATUS_NOT_SUPPORTED;
    INTERFACE *h=slot.Parameters.QueryInterface.Interface;
    h->Context=&token;
    h->InterfaceReference=Drop;
    h->InterfaceDereference=mode==6 ? NULL : Drop;
    h->Size=mode==4 ? 32 : 0x198;
    h->Version=mode==5 ? 2 : 1;
    if (mode==3 || mode==12) {
        resultPtr->Status=mode==3 ? STATUS_SUCCESS : STATUS_IO_DEVICE_ERROR;
        return STATUS_PENDING;
    }
    if (mode==13) {
        TARGET_DEVICE_REMOVAL_NOTIFICATION n={0};
        n.Event=GUID_TARGET_DEVICE_REMOVE_COMPLETE;
        REQUIRE(TargetChange(&n,NULL)==STATUS_SUCCESS);
    }
    return STATUS_SUCCESS;
}
int main(void)
{
    const NTSTATUS expected[]={STATUS_SUCCESS,STATUS_INSUFFICIENT_RESOURCES,STATUS_NOT_SUPPORTED,
        STATUS_SUCCESS,STATUS_REVISION_MISMATCH,STATUS_REVISION_MISMATCH,STATUS_REVISION_MISMATCH,
        STATUS_DEVICE_CONFIGURATION_ERROR,STATUS_NO_SUCH_DEVICE,STATUS_ACCESS_DENIED,
        STATUS_ACCESS_DENIED,STATUS_DELETE_PENDING,STATUS_IO_DEVICE_ERROR,STATUS_DELETE_PENDING};
    for (mode=0;mode<(int)RTL_NUMBER_OF(expected);++mode) {
        removing=0;
        calls=releases=waits=0;
        REQUIRE(RunProbe(NULL)==expected[mode]);
        REQUIRE(!files && !regs);
        REQUIRE(calls==((mode==0 || (mode>=2 && mode<=6) || mode>=12) ? 1 : 0));
        REQUIRE(releases==(mode==0 || mode==3 || mode==4 || mode==5 || mode==13));
        REQUIRE(waits==(mode==3 || mode==12));
    }
    puts("PASS 14 MMU1 cases: selection, PnP removal, pending, v1 header, reference lifetime");
    return 0;
}
