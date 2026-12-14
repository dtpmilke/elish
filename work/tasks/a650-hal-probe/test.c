#include <ntifs.h>
#include <stdio.h>
#include <wchar.h>
#define PROBE_TEST 1
static DEVICE_OBJECT fakePdos[5];
static FILE_OBJECT fakeFiles[5];
static unsigned mode,opens,drops,lists,queried,halCalls,bad;
static NTSTATUS EnumLinks(const GUID *,PWSTR *);
static NTSTATUS OpenTest(PCUNICODE_STRING,PFILE_OBJECT *,PDEVICE_OBJECT *);
static NTSTATUS Prop(PDEVICE_OBJECT,PWCHAR,PULONG,DEVPROPTYPE *);
static NTSTATUS GetApi(ULONG,ULONGLONG,PDMA_IOMMU_INTERFACE_EX);
static void TestName(PUNICODE_STRING s,PWSTR link)
{
    s->Buffer=link;
    s->Length=(USHORT)(wcslen(link)*sizeof(WCHAR));
    s->MaximumLength=s->Length+2;
}
static BOOLEAN Equal(PCUNICODE_STRING a,PCUNICODE_STRING b)
{
    return a->Length==b->Length && !memcmp(a->Buffer,b->Buffer,a->Length);
}
#undef ObDereferenceObject
#undef ExFreePool
#define ObDereferenceObject(x) ((void)(x),++drops)
#define ExFreePool(x) ((void)(x),++lists)
#define RtlEqualUnicodeString(x,y,z) Equal(x,y)
#define RtlInitUnicodeString(x,y) TestName(x,y)
#define IoGetDeviceInterfaces(g,p,f,l) EnumLinks(g,l)
#define IoGetDeviceObjectPointer(n,m,f,t) OpenTest(n,f,t)
#define IoGetDeviceAttachmentBaseRef(t) (t)
#define IoGetDevicePropertyData(p,k,l,f,n,t,b,y) Prop(p,t,b,y)
#define IoGetIommuInterfaceEx GetApi
#include "probe.c"
static NTSTATUS EnumLinks(const GUID *g,PWSTR *out)
{
    static WCHAR gpu[]=L"0\0X\0",mmu[]=L"Y\0M\0",pep[]=L"P\0",none[]=L"\0";
    static WCHAR twice[]={L'0',0,L'0',0,0};
    *out=g==&classes[0] ? (mode==1 ? twice : mode==2 ? none : gpu) : (g==&classes[1] ? mmu : pep);
    return STATUS_SUCCESS;
}
static NTSTATUS OpenTest(PCUNICODE_STRING name,PFILE_OBJECT *f,PDEVICE_OBJECT *d)
{
    WCHAR c=name->Buffer[0];
    if (mode==3 && c==L'X') return STATUS_ACCESS_DENIED;
    unsigned i=c==L'0'?0:c==L'M'?1:c==L'P'?2:c==L'X'?3:4;
    *f=&fakeFiles[i]; *d=&fakePdos[i]; ++opens;
    return STATUS_SUCCESS;
}
static NTSTATUS Prop(PDEVICE_OBJECT d,PWCHAR text,PULONG bytes,DEVPROPTYPE *type)
{
    unsigned i=(unsigned)(d-fakePdos);
    const UNICODE_STRING *v=&ids[i<3?i:i==3?0:1];
    *bytes=v->Length+2;
    *type=DEVPROP_TYPE_STRING;
    memcpy(text,v->Buffer,*bytes);
    if (i>=3 || (mode==4 && i==0)) text[v->Length/2-1]=L'9';
    if (mode==5 && i==0) *bytes-=2;
    return STATUS_SUCCESS;
}
static NTSTATUS QueryTest(PDEVICE_OBJECT d,PINPUT_MAPPING_ELEMENT inputs,ULONG size,PULONG bytes)
{
    if (d!=fakePdos || size!=256*sizeof(*inputs) || opens*2!=drops+2) ++bad;
    ++queried;
    *bytes=mode==8 ? 3u : mode==9 ? size+4 : mode==10 ? 0u : 8u;
    inputs[0].InputMappingId=9;
    inputs[1].InputMappingId=31;
    return mode==11 ? STATUS_BUFFER_TOO_SMALL : STATUS_SUCCESS;
}
static NTSTATUS GetApi(ULONG v,ULONGLONG flags,PDMA_IOMMU_INTERFACE_EX a)
{
    ++halCalls;
    if (v!=2 || flags) ++bad;
    a->Version=v;
    a->Size=DMA_IOMMU_INTERFACE_EX_V2_SIZE;
    if (mode!=7) a->V2.QueryInputMappings=QueryTest;
    return mode==6 ? STATUS_NOT_SUPPORTED : STATUS_SUCCESS;
}
#define CHECK(c) do {if (!(c)) {printf("FAIL case %u line %d\n",mode,__LINE__);return 1;}} while(0)
int main(void)
{
    for (mode=0;mode<12;++mode) {
        Report r;
        queried=opens=drops=lists=halCalls=0;
        Collect(&r);
        CHECK(lists==3 && drops==2*opens && !bad && !r.found[1] && !r.found[2]);
        if (mode>=1 && mode<=5) CHECK(r.found[0] && !halCalls && !queried && !r.count);
        else if (mode==6 || mode==7) CHECK(r.hal==STATUS_NOT_SUPPORTED && !queried && !r.count);
        else {
            CHECK(!r.found[0] && !r.hal && queried==1);
            if (!mode) CHECK(!r.query && r.count==2 && r.inputs[1].InputMappingId==31);
            else if (mode==10) CHECK(!r.query && !r.count);
            else CHECK(r.query && !r.count);
        }
    }
    puts("PASS: 12 cases, unique GPU0 and MMU1, duplicate/absent/unreadable, HAL unavailable, invalid lengths, empty list, references");
    return 0;
}
