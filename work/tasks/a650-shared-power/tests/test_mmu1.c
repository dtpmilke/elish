#include <ntifs.h>
#include <stdio.h>
#include <wchar.h>
#include "../src/a650_windows_io.h"
static DEVICE_OBJECT mmu[2];
static FILE_OBJECT files[2];
static IO_STACK_LOCATION stack;
static IRP request;
static PIO_STATUS_BLOCK completion;
static int mode,opens,pdos,drops,queries,waited,bad;
static WCHAR normal[]=L"0\0X\0",duplicate[]=L"X\0X\0";
static NTSTATUS Enumerate(PDEVICE_OBJECT expected,PWSTR *out)
{
    if (mode==10 && expected==mmu+1) {
        *out=normal+2;
        return STATUS_SUCCESS;
    }
    *out=mode==1 ? duplicate : normal;
    return STATUS_SUCCESS;
}
static VOID Name(PUNICODE_STRING s,PWSTR text)
{
    s->Buffer=text;
    s->Length=(USHORT)(sizeof(WCHAR)*wcslen(text));
    s->MaximumLength=s->Length+2;
}
static NTSTATUS OpenLink(PCUNICODE_STRING name,PFILE_OBJECT *file,PDEVICE_OBJECT *target)
{
    unsigned i=name->Buffer[0]==L'X';
    if (mode==10 && !i) return STATUS_ACCESS_DENIED;
    *file=&files[i];
    *target=&mmu[i];
    ++opens;
    return STATUS_SUCCESS;
}
static NTSTATUS Identity(PDEVICE_OBJECT p,PWCHAR text,PULONG bytes)
{
    WCHAR id[]=L"ACPI\\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002\\1";
    if (p==mmu) id[RTL_NUMBER_OF(id)-2]=L'0';
    *bytes=sizeof(id);
    memcpy(text,id,sizeof(id));
    return STATUS_SUCCESS;
}
static NTSTATUS Hardware(PWCHAR text,PULONG bytes)
{
    static const WCHAR id[]=L"ACPI\\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002\0";
    *bytes=sizeof(id);
    memcpy(text,id,sizeof(id));
    return STATUS_SUCCESS;
}
static void Drop(PVOID p)
{
    if (p==&files[0] || p==&files[1]) --opens;
    else if (p==mmu || p==mmu+1) --pdos;
    else ++bad;
}
static VOID Ref(PVOID p) { (void)p; ++bad; }
static VOID Release(PVOID p)
{
    if (opens!=1 || p!=mmu+1) ++bad;
    ++drops;
}
static NTSTATUS Send(PDEVICE_OBJECT p,PIRP irp)
{
    static const GUID expected={0xfbf4f730,0x5d06,0x4b12,{0xa3,0xe3,0x83,0xbd,0x94,0xed,0x1a,0x45}};
    PINTERFACE h=stack.Parameters.QueryInterface.Interface;
    ++queries;
    if (p!=mmu+1 || irp!=&request || opens!=1 || irp->IoStatus.Status!=STATUS_NOT_SUPPORTED ||
        stack.MinorFunction!=IRP_MN_QUERY_INTERFACE || !h || stack.Parameters.QueryInterface.Size!=0x198 ||
        stack.Parameters.QueryInterface.Version!=1 || stack.Parameters.QueryInterface.InterfaceSpecificData ||
        memcmp(&expected,stack.Parameters.QueryInterface.InterfaceType,sizeof(expected))) ++bad;
    if (mode==3) return STATUS_NOT_SUPPORTED;
    *h=(INTERFACE){0x198,1,p,Ref,Release};
    if (mode==4) --h->Size;
    if (mode==5) ++h->Version;
    if (mode==6) h->InterfaceReference=NULL;
    if (mode==7 || mode==8) {
        completion->Status=mode==7 ? STATUS_SUCCESS : STATUS_IO_DEVICE_ERROR;
        return STATUS_PENDING;
    }
    return STATUS_SUCCESS;
}
#undef KeGetCurrentIrql
#undef ObDereferenceObject
#undef IoCallDriver
#undef IoGetNextIrpStackLocation
#undef ExFreePool
#define KeGetCurrentIrql() (mode==9 ? DISPATCH_LEVEL : PASSIVE_LEVEL)
#define IoGetDeviceInterfaces(g,p,f,l) ((void)(g),Enumerate(p,l))
#define IoGetDeviceObjectPointer(n,m,f,t) OpenLink(n,f,t)
#define IoGetDeviceAttachmentBaseRef(d) (++pdos,(d))
#define IoGetDevicePropertyData(p,k,l,f,n,t,b,y) (*(y)=DEVPROP_TYPE_STRING,Identity(p,t,b))
#define IoGetDeviceProperty(p,k,n,t,b) Hardware(t,b)
#define RtlInitUnicodeString(s,t) Name(s,t)
#define RtlEqualUnicodeString(s,t,f) (!wcscmp((s)->Buffer,(t)->Buffer))
#define ObDereferenceObject(p) Drop(p)
#define ExFreePool(p) ((void)(p))
#define KeInitializeEvent(d,t,s) ((void)(d))
#define IoBuildSynchronousFsdRequest(m,t,b,l,f,d,s) (completion=(s),mode==2 ? NULL : &request)
#define IoGetNextIrpStackLocation(i) (&stack)
#define IoCallDriver(p,i) Send(p,i)
#define KeWaitForSingleObject(a,b,c,d,e) (++waited)
#include "../src/a650_smmu.c"
int main(void)
{
    static const NTSTATUS expected[]={STATUS_SUCCESS,STATUS_DEVICE_CONFIGURATION_ERROR,
        STATUS_INSUFFICIENT_RESOURCES,STATUS_NOT_SUPPORTED,STATUS_DEVICE_CONFIGURATION_ERROR,
        STATUS_DEVICE_CONFIGURATION_ERROR,STATUS_DEVICE_CONFIGURATION_ERROR,STATUS_SUCCESS,
        STATUS_IO_DEVICE_ERROR,STATUS_INVALID_DEVICE_STATE,STATUS_SUCCESS};
    if (ElishProbeMmu1V1(mmu)!=STATUS_DEVICE_CONFIGURATION_ERROR || queries || opens || pdos) return 1;
    for (mode=0;mode<11;++mode) {
        queries=drops=waited=0;
        NTSTATUS status=ElishProbeMmu1V1(mmu+1);
        if (status!=expected[mode] || opens || pdos || bad ||
            queries!=(mode!=1 && mode!=2 && mode!=9) || waited!=(mode==7 || mode==8) ||
            drops!=(mode==0 || mode==10 || (mode>=4 && mode<=7))) {
            printf("FAIL MMU1 %d status=%lx files=%d pdo=%d queries=%d drops=%d bad=%d\n",
                   mode,(ULONG)status,opens,pdos,queries,drops,bad);
            return 1;
        }
    }
    puts("PASS: unavailable MMU0 cannot mask healthy MMU1, class enumeration scoped to expected PDO");
    puts("PASS: MMU1 v1 unique PDO, MMU0 rejection, duplicate, allocation failure, unavailable interface, malformed header, pending success/error, IRQL, balanced references");
    return 0;
}
