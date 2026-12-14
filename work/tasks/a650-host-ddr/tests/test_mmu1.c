#include <ntifs.h>
#include <stdio.h>
#include <wchar.h>
#include "../src/a650_windows_io.h"
#include "../src/elish_mmu1_power.h"
#include "../src/elish_mmu1_board.h"

static DEVICE_OBJECT fakeMmu[2];
static FILE_OBJECT files[2];
static IO_STACK_LOCATION fakeStack;
static IRP mockRequest;
static PIO_STATUS_BLOCK completion;
static int mode,opens,pdos,drops,queries,waited,bad;
static WCHAR normal[]=L"0\0X\0",duplicate[]=L"X\0X\0";
static NTSTATUS Enumerate(PDEVICE_OBJECT expected,PWSTR *out)
{
    if (mode==10 && expected==fakeMmu+1) {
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
    *target=&fakeMmu[i];
    ++opens;
    return STATUS_SUCCESS;
}
static NTSTATUS Identity(PDEVICE_OBJECT p,PWCHAR text,PULONG bytes)
{
    WCHAR id[]=L"ACPI\\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002\\1";
    if (p==fakeMmu) id[RTL_NUMBER_OF(id)-2]=L'0';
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
    else if (p==fakeMmu || p==fakeMmu+1) --pdos;
    else ++bad;
}
static VOID Ref(PVOID p) { (void)p; ++bad; }
static int voteOns,off,failOn,failOff;
static ElishPtV1 mockPt;
static NTSTATUS Vote(PVOID context,BOOLEAN active)
{
    if (context!=fakeMmu+1 || opens!=1 || pdos) ++bad;
    if (active) {++voteOns; return failOn ? STATUS_IO_DEVICE_ERROR : STATUS_SUCCESS;}
    ++off;
    return failOff ? STATUS_IO_DEVICE_ERROR : STATUS_SUCCESS;
}
static VOID Release(PVOID p)
{
    if (opens!=1 || p!=fakeMmu+1) ++bad;
    ++drops;
}
static NTSTATUS Send(PDEVICE_OBJECT p,PIRP irp)
{
    static const GUID expected={0xfbf4f730,0x5d06,0x4b12,{0xa3,0xe3,0x83,0xbd,0x94,0xed,0x1a,0x45}};
    PINTERFACE h=fakeStack.Parameters.QueryInterface.Interface;
    ++queries;
    if (p!=fakeMmu+1 || irp!=&mockRequest || opens!=1 || irp->IoStatus.Status!=STATUS_NOT_SUPPORTED ||
        fakeStack.MinorFunction!=IRP_MN_QUERY_INTERFACE || !h || fakeStack.Parameters.QueryInterface.Size!=0x198 ||
        fakeStack.Parameters.QueryInterface.Version!=1 || fakeStack.Parameters.QueryInterface.InterfaceSpecificData ||
        memcmp(&expected,fakeStack.Parameters.QueryInterface.InterfaceType,sizeof(expected))) ++bad;
    if (mode==3) return STATUS_NOT_SUPPORTED;
    *h=(INTERFACE){0x198,1,p,Ref,Release};
    ElishMmu1Header *api=(ElishMmu1Header *)h;
    api->signature=mode==11 ? 0 : 0x49554d4du;
    api->vote=mode==12 ? NULL : Vote;
    api->bind=mockPt.bind;
    api->banks=mockPt.banks;
    api->create=mockPt.create;
    api->destroy=mockPt.destroy;
    api->attach=mockPt.attach;
    api->detach=mockPt.detach;
    api->dropChild=mockPt.ranges.dropChild;
    api->address=mockPt.ranges.address;
    api->parent=mockPt.ranges.parent;
    api->dynamicChild=mockPt.ranges.dynamicChild;
    api->fixedChild=mockPt.ranges.fixedChild;
    api->dropParent=mockPt.ranges.dropParent;
    api->base=mockPt.ranges.base;
    api->length=mockPt.ranges.length;
    api->unbind=mockPt.unbind;
    api->flush=mockPt.flush;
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
#define IoBuildSynchronousFsdRequest(m,t,b,l,f,d,s) (completion=(s),mode==2 ? NULL : &mockRequest)
#define IoGetNextIrpStackLocation(i) (&fakeStack)
#define IoCallDriver(p,i) Send(p,i)
#define KeWaitForSingleObject(a,b,c,d,e) (++waited)
#include "../src/a650_smmu.c"
#include "../src/elish_mmu1_board.c"
#include "mock_mmu1_transport.h"
static NTSTATUS RailOn(PVOID c,ElishPowerRequest r,PVOID *token)
{
    if (c!=&mode || r==ElishMmu1Active) ++bad;
    *token=r==ElishCxF0 ? &mode : &voteOns;
    return mode==13 ? STATUS_IO_DEVICE_ERROR : STATUS_SUCCESS;
}
static NTSTATUS RailOff(PVOID c,ElishPowerRequest r,PVOID token)
{
    if (c!=&mode || r==ElishMmu1Active || token!=(r==ElishCxF0 ? &mode : &voteOns)) ++bad;
    return STATUS_SUCCESS;
}
static NTSTATUS RailSample(PVOID c,PVOID token,ElishPowerSignal sig,ULONG *out)
{
    if (c!=&mode || token!=fakeMmu+1 || sig!=ElishCxgd || opens!=1) ++bad;
    *out=0x80000000u;
    return STATUS_SUCCESS;
}
#define VCHECK(x) do {if (!(x)) {printf("FAIL vote line %d\n",__LINE__);return 1;}}while(0)
static int TestVote(void)
{
    ElishMmu1Power s={0};
    ElishPowerProvider raw={&mode,RailOn,RailOff,RailSample},p={0};
    ElishMmu1Binding b={fakeMmu+1,fakeMmu+1,Vote,TRUE,{
        0x93,0x24,0xe5,0x0e,0x1a,0x59,0x80,0xb2,0x71,0x34,0xda,0x1c,0x60,0xdc,0x4d,0x4b,
        0xd2,0xad,0xd3,0x4f,0xca,0x1f,0x8f,0x2a,0x50,0x73,0xa8,0x62,0xfd,0x86,0x74,0xad}};
    mode=drops=0;
    ++b.image_sha256[31];
    VCHECK(ElishInitMmu1Power(&s,&b,&raw,&p)==STATUS_DEVICE_CONFIGURATION_ERROR);
    --b.image_sha256[31];
    b.sclck_enabled=FALSE;
    VCHECK(ElishInitMmu1Power(&s,&b,&raw,&p)==STATUS_INVALID_PARAMETER);
    b.sclck_enabled=TRUE;
    VCHECK(!ElishInitMmu1Power(&s,&b,&raw,&p));
    PVOID cx=NULL,v=NULL,gx=NULL,extra=NULL;
    ULONG value=0;
    VCHECK(p.acquire(&s,ElishMmu1Active,&v)!=STATUS_SUCCESS && !v);
    VCHECK(!p.acquire(&s,ElishCxF0,&cx) && cx);
    for (mode=11;mode<=12;++mode)
        VCHECK(p.acquire(&s,ElishMmu1Active,&v)==STATUS_DEVICE_CONFIGURATION_ERROR && !v && !opens && !voteOns);
    mode=0;
    failOn=1;
    VCHECK(p.acquire(&s,ElishMmu1Active,&v)==STATUS_IO_DEVICE_ERROR && !v && !opens && drops==3 && !off);
    failOn=0;
    mode=7;
    VCHECK(!p.acquire(&s,ElishMmu1Active,&v) && v==fakeMmu+1 && opens==1 && drops==3 && voteOns==2);
    VCHECK(p.acquire(&s,ElishMmu1Active,&extra)!=STATUS_SUCCESS && !extra && voteOns==2);
    VCHECK(!p.sample(&s,v,ElishCxgd,&value) && value==0x80000000u);
    VCHECK(!p.acquire(&s,ElishGxReference,&gx) && gx);
    VCHECK(p.release(&s,ElishMmu1Active,v)!=STATUS_SUCCESS && !off);
    VCHECK(!p.release(&s,ElishGxReference,gx));
    VCHECK(p.release(&s,ElishMmu1Active,cx)!=STATUS_SUCCESS && !off);
    failOff=1;
    VCHECK(p.release(&s,ElishMmu1Active,v)==STATUS_IO_DEVICE_ERROR && opens==1 && drops==3);
    VCHECK(ElishRetireMmu1Power(&s)==STATUS_DEVICE_BUSY && p.release(&s,ElishCxF0,cx)!=STATUS_SUCCESS);
    failOff=0;
    VCHECK(!p.release(&s,ElishMmu1Active,v) && off==2 && !opens && drops==4);
    VCHECK(p.release(&s,ElishMmu1Active,v)!=STATUS_SUCCESS && off==2);
    VCHECK(!p.release(&s,ElishCxF0,cx));
    mode=13;
    VCHECK(p.acquire(&s,ElishCxF0,&cx)==STATUS_IO_DEVICE_ERROR && cx);
    VCHECK(p.acquire(&s,ElishMmu1Active,&v)==STATUS_INVALID_DEVICE_STATE && !v && voteOns==2);
    VCHECK(!p.release(&s,ElishCxF0,cx));
    VCHECK(!ElishRetireMmu1Power(&s) && !bad && !pdos);
    puts("PASS: MMU1 verified vote, CX/GX order, partial CX, no double vote, failed off retains lease until retry");
    static ElishMmu1Board board;
    static ElishRuntimeProfile profile;
    static ElishPlatformGrant grant;
    static ElishGmuProvider provider;
    static ElishDdrOwner ledger;
    static ElishApssWdk shared;
    static ElishConfigVotes votes;
    static ElishConfigService service;
    mode=0;
    profile.mmu1_pdo=fakeMmu+1;
    profile.pdo=fakeMmu;
    profile.icb_snapshot=(const uint8_t *)&route;
    profile.icb_snapshot_size=sizeof(route);
    grant.sid=5;
    grant.bank=3;
    grant.lock=ledger.lock=(ElishDdrLock){&route,EnterVote,LeaveVote};
    ledger.enabled=1;
    ledger.service.context=&route;
    ledger.service.submit=DdrSubmit;
    ledger.service.read_ack=DdrAck;
    service=(ElishConfigService){&route,SubmitVote,ReadVote};
    shared.initialized=1;
    shared.reservation.owner=&route;
    votes=(ElishConfigVotes){&route,BeginVote,FinishVote};
    provider.pin=FakePin;
    provider.unpin=FakeUnpin;
    provider.sync_active=FakeSync;
    provider.unmap_active=FakeUnmap;
    provider.ops.stream_id=5;
    grant.profile=&profile;
    grant.power=raw;
    provider.mmu1=fakeMmu;
    VCHECK(ElishInitMmu1BoardLocked(&board,&grant,&b,&provider,&ledger,NULL,NULL,&service)==STATUS_INVALID_PARAMETER);
    provider.mmu1=fakeMmu+1;
    VCHECK(ElishInitMmu1BoardLocked(&board,&grant,&b,&provider,&ledger,NULL,NULL,&service)==STATUS_DEVICE_BUSY);
    VCHECK(!board.power.ready && !board.source.ready);
    for (route=1;route<=2;++route) {
        memset(&board,0,sizeof(board));
        ledger.io.context=&shared;
        ledger.service.submit=route==1?NULL:DdrSubmit;
        VCHECK(!ElishInitMmu1BoardLocked(&board,&grant,&b,&provider,&ledger,
            route==1?&shared:NULL,route==1?&votes:NULL,route==2?&service:NULL));
        p=board.source.grant.power;
        VCHECK(p.context==&board.source && board.source.platform.context==&board.power && grant.power.context==&mode);
        board.source.refs=1;
        ledger.gpu_owner=&board;
        VCHECK(!p.acquire(p.context,ElishCxF0,&cx));
        VCHECK(board.source.active && !locked && !board.source.tx.token);
        VCHECK(board.source.gpu_claim==&board && ledger.config_owner==&board.source);
        ledger.gpu_owner=&ledger;
        VCHECK(p.acquire(p.context,ElishMmu1Active,&v)==STATUS_INVALID_DEVICE_STATE && !opens);
        VCHECK(p.release(p.context,ElishCxF0,cx)==STATUS_DEVICE_BUSY && board.source.active && !locked);
        ledger.gpu_owner=&board;
        ledger.config_owner=&ledger;
        VCHECK(p.acquire(p.context,ElishMmu1Active,&v)==STATUS_INVALID_DEVICE_STATE && !opens);
        ledger.config_owner=&board.source;
        ledger.enabled=0;
        VCHECK(p.acquire(p.context,ElishMmu1Active,&v)==STATUS_INVALID_DEVICE_STATE && !opens);
        ledger.enabled=1;
        /* Model an outstanding config transaction. It must block MMU1. */
        board.source.tx.token=sequence;
        VCHECK(p.acquire(p.context,ElishMmu1Active,&v)==STATUS_INVALID_DEVICE_STATE && !opens);
        board.source.tx.token=0;
        VCHECK(!p.acquire(p.context,ElishMmu1Active,&v) && opens==1);
        uint64_t configKey=sequence;
        VCHECK(p.release(p.context,ElishCxF0,cx)==STATUS_DEVICE_BUSY && board.source.active &&
            ledger.config_owner==&board.source && sequence==configKey && opens==1);
        VCHECK(!p.sample(p.context,v,ElishCxgd,&value));
        VCHECK(!p.acquire(p.context,ElishGxReference,&gx));
        VCHECK(ElishRetireMmu1BoardLocked(&board)==STATUS_DEVICE_BUSY && board.source.ready);
        VCHECK(!p.release(p.context,ElishGxReference,gx));
        failOff=1;
        VCHECK(p.release(p.context,ElishMmu1Active,v)==STATUS_IO_DEVICE_ERROR && opens==1);
        VCHECK(board.source.active && board.power.active);
        VCHECK(p.release(p.context,ElishCxF0,cx)==STATUS_DEVICE_BUSY &&
            board.source.active && ledger.config_owner==&board.source && sequence==configKey);
        failOff=0;
        VCHECK(!p.release(p.context,ElishMmu1Active,v) && !opens);
        VCHECK(!p.release(p.context,ElishCxF0,cx));
        VCHECK(!board.source.active && !locked && !received && !board.source.tx.token);
        VCHECK(!ledger.config_owner && !board.source.gpu_claim);
        ledger.gpu_owner=NULL;
        VCHECK(ElishRetireMmu1BoardLocked(&board)==STATUS_DEVICE_BUSY);
        board.source.refs=0;
        VCHECK(!ElishRetireMmu1BoardLocked(&board) && !board.power.ready && !bad);
    }
    puts("PASS: real board callbacks, APSS/service mocks, early CX off blocked before and after failed MMU1 off, drain and retire");
    return 0;
}
int main(void)
{
    static const NTSTATUS expected[]={STATUS_SUCCESS,STATUS_DEVICE_CONFIGURATION_ERROR,
        STATUS_INSUFFICIENT_RESOURCES,STATUS_NOT_SUPPORTED,STATUS_DEVICE_CONFIGURATION_ERROR,
        STATUS_DEVICE_CONFIGURATION_ERROR,STATUS_DEVICE_CONFIGURATION_ERROR,STATUS_SUCCESS,
        STATUS_IO_DEVICE_ERROR,STATUS_INVALID_DEVICE_STATE,STATUS_SUCCESS};
    if (ElishProbeMmu1V1(fakeMmu)!=STATUS_DEVICE_CONFIGURATION_ERROR || queries || opens || pdos) return 1;
    for (mode=0;mode<11;++mode) {
        queries=drops=waited=0;
        NTSTATUS status=ElishProbeMmu1V1(fakeMmu+1);
        if (status!=expected[mode] || opens || pdos || bad ||
            queries!=(mode!=1 && mode!=2 && mode!=9) || waited!=(mode==7 || mode==8) ||
            drops!=(mode==0 || mode==10 || (mode>=4 && mode<=7))) {
            printf("FAIL MMU1 %d status=%lx files=%d pdo=%d queries=%d drops=%d bad=%d\n",
                   mode,(ULONG)status,opens,pdos,queries,drops,bad);
            return 1;
        }
    }
    puts("PASS: unavailable MMU0 cannot mask healthy MMU1, class enumeration scoped to expected PDO");
    for (mode=11;mode<=12;++mode) {
        queries=drops=0;
        if (ElishProbeMmu1V1(fakeMmu+1)!=STATUS_DEVICE_CONFIGURATION_ERROR ||
            queries!=1 || drops!=1 || opens || pdos || voteOns || off || bad) return 1;
    }
    puts("PASS: MMU1 v1 preflight rejects bad signature and missing vote without invoking power");
    if (TestVote()) return 1;
    puts("PASS: MMU1 v1 unique PDO, MMU0 rejection, duplicate, allocation failure, unavailable interface, malformed header, pending success/error, IRQL, balanced references");
    return 0;
}
