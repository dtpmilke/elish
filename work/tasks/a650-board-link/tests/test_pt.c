/* Reuse the fake PnP stack and real board/power code from the vote test. */
#define main VoteSuite
#include "test_mmu1.c"
#undef main
#undef ElishValidateGmuRequest
#include "../src/elish_gmu_pt.h"
static MDL mdls[6];
static ULONG storage[6][0x13000/4];
static int live,attached[6],pending[6],detachCalls,tableOpen,lockedPt;
static int remaining,released;
static int busError,losePower,flushCalls,leaseLost;
static BOOLEAN PtHeld(PVOID ctx,PVOID vote)
{ return ctx==&route && vote==fakeMmu+1 && !leaseLost; }
static NTSTATUS PtSample(PVOID ctx,PVOID vote,ElishPowerSignal sig,ULONG *out)
{
    if (ctx!=&mode || vote!=fakeMmu+1 || !opens || leaseLost) ++bad;
    if (sig==ElishGahb && busError==1) ++bad;
    *out=sig==ElishCxgd ? (busError==1 ? 0u : 0x80000000u) : (busError==2 ? 0u : 1u);
    return STATUS_SUCCESS;
}
static int failAlloc=-1,failBind=-1,failDetach,failResolve,missAck,failClose,invalidLayout;
static BOOLEAN inReset=TRUE;
static PMDL GetPages(SIZE_T n)
{
    if (invalidLayout) ++bad;
    if (live==failAlloc) return NULL;
    if (live>=6 || n>sizeof(storage[0])) {++bad;return NULL;}
    mdls[live].ByteCount=(ULONG)n;
    return &mdls[live++];
}
static void FreePages(PMDL mdl)
{
    if (!live || mdl!=&mdls[live-1] || attached[live-1] || pending[live-1]) ++bad;
    else --live;
}
#undef ExFreePool
#define MmAllocatePagesForMdlEx(l,h,s,n,c,f) ((void)(l),(void)(h),(void)(s),GetPages(n))
#define MmMapLockedPagesSpecifyCache(m,a,b,c,d,e) storage[(m)-mdls]
#define MmUnmapLockedPages(p,m) ((void)(p),(void)(m))
#define MmFreePagesFromMdl(m) FreePages(m)
#define ExFreePool(m) ((void)(m))
#include "../src/elish_gmu_pt.c"
static NTSTATUS AttachPage(PVOID object,PMDL mdl)
{
    if (!inReset || !live || !tableOpen || object!=&attached[live-1] || mdl!=&mdls[live-1]) ++bad;
    attached[live-1]=pending[live-1]=1;
    return live-1==failBind ? STATUS_IO_DEVICE_ERROR : STATUS_SUCCESS;
}
static NTSTATUS DetachPage(PVOID object)
{
    if (!live || !attached[live-1] || object!=&attached[live-1]) ++bad;
    ++detachCalls;
    if (losePower) busError=1;
    attached[live-1]=0;
    pending[live-1]=1;
    return failDetach ? STATUS_IO_DEVICE_ERROR : STATUS_SUCCESS;
}
static int bankObjects[4],queryFault,bankQueries,linked;
static int observationFault,afterFlush,failView=-1,viewChecks,observations;
static ULONGLONG tlbSequence=9,epoch=1;
static NTSTATUS FlushPt(PVOID table)
{
    ++flushCalls;
    if (table!=&tableOpen || !tableOpen || !opens || !inReset) ++bad;
    if (observationFault==14) { leaseLost=1; return STATUS_SUCCESS; }
    if (observationFault==15) return STATUS_IO_DEVICE_ERROR;
    afterFlush=1;
    if (!missAck && observationFault!=1) ++tlbSequence;
    return STATUS_SUCCESS;
}
static BOOLEAN CoherentView(PVOID ctx,const ElishPtRange *r,PMDL mdl,PVOID cpu)
{
    ++viewChecks;
    if (ctx!=&route || !live || r->object!=&attached[live-1] || mdl!=&mdls[live-1] ||
        cpu!=storage[live-1] || mdl->ByteCount!=r->bytes || attached[live-1]) ++bad;
    return failView!=live-1;
}
static NTSTATUS ObservePt(PVOID ctx,PVOID v,PVOID table,ElishPtObservation *s)
{
    ++observations;
    if (ctx!=&route || v!=fakeMmu+1 || table!=&tableOpen || !tableOpen || leaseLost) ++bad;
    *s=(ElishPtObservation){v,table,&bankObjects[3],linked ? &linked : &remaining,
        epoch,tlbSequence,tlbSequence,5,3,TRUE,1};
    if (observationFault==16) s->generation++;
    if (observationFault==17) s->issued=s->completed=tlbSequence-1;
    if (observationFault==18) s->issued=s->completed=~0ull;
    if (observationFault==19) return STATUS_DEVICE_BUSY;
    if (observationFault==20) s->activeAttachments=0;
    if (observationFault==21) s->activeAttachments=2;
    if (!afterFlush) return STATUS_SUCCESS;
    afterFlush=0;
    switch (observationFault) {
    case 2: ++s->issued; break;
    case 3: ++s->completed; break;
    case 4: ++s->generation; break;
    case 5: s->bankContext=&bankObjects[2]; break;
    case 6: s->bank=2; break;
    case 7: s->sid=4; break;
    case 8: s->vote=NULL; break;
    case 9: s->table=&remaining; break;
    case 10: s->attachment=NULL; break;
    case 11: s->powered=FALSE; break;
    case 12: s->issued=s->completed=++tlbSequence; break;
    case 13: return STATUS_IO_DEVICE_ERROR;
    }
    if (!missAck && !observationFault) memset(pending,0,sizeof(pending));
    return STATUS_SUCCESS;
}
static NTSTATUS ResolvePt(PVOID ctx,PVOID object,PMDL mdl,BOOLEAN *bound)
{
    if (ctx!=&route || object!=&attached[live-1] || mdl!=&mdls[live-1]) ++bad;
    if (failResolve) return STATUS_DEVICE_BUSY;
    *bound=(BOOLEAN)attached[live-1];
    return STATUS_SUCCESS;
}
static NTSTATUS PinPt(PVOID ctx,PDEVICE_OBJECT pdo,ULONG sid,ULONG bank)
{
    if (ctx!=&route || pdo!=fakeMmu+1 || sid!=5 || bank!=3 || lockedPt || opens) ++bad;
    lockedPt=1;
    return STATUS_SUCCESS;
}
static NTSTATUS UnpinPt(PVOID ctx)
{
    if (ctx!=&route || !lockedPt || tableOpen || live || opens) ++bad;
    lockedPt=0;
    return STATUS_SUCCESS;
}
static BOOLEAN ResetPt(PVOID ctx) { return ctx==&route && inReset; }
static NTSTATUS QueryBanks(PVOID v,ULONG client,ElishMmuBanks *list)
{
    if (v!=fakeMmu+1 || client!=3 || !lockedPt || !opens || !inReset || tableOpen || list->count) ++bad;
    ++bankQueries;
    list->count=4;
    for (ULONG i=0;i<4;i++) {
        ULONG bank=(i+2)%4;
        list->rows[i].bank=(UCHAR)bank;
        list->rows[i].selector=bank==1 ? 16 : 4;
        list->rows[i].context=&bankObjects[bank];
    }
    switch (queryFault) {
    case 1: return STATUS_UNSUCCESSFUL;
    case 2: list->count=3; break;
    case 3: list->count=~0ull; break;
    case 4: list->rows[1].bank=2; break;
    case 5: list->rows[1].context=NULL; break;
    case 6: list->rows[1].context=&bankObjects[0]; break;
    case 7: list->rows[1].selector=0x104; break;
    case 8: list->rows[2].bank=255; break;
    case 9: leaseLost=1; break;
    case 10: list->rows[3].selector=4; break;
    }
    return STATUS_SUCCESS;
}
static NTSTATUS OpenPt(PVOID ctx,PVOID v,PVOID bank,ElishPtTable *t)
{
    if (queryFault || bank!=&bankObjects[3]) ++bad;
    if (ctx!=&route || v!=fakeMmu+1 || !inReset || !opens || !lockedPt || tableOpen) ++bad;
    tableOpen=1;
    remaining=6;
    released=0;
    t->lease=&lockedPt;
    if (invalidLayout==4) return STATUS_INSUFFICIENT_RESOURCES;
    t->table=&tableOpen;
    t->sid=5;
    t->bank=invalidLayout==1 ? 2 : 3;
    for (ULONG i=0;i<3;i++)
        t->ranges[i]=(ElishPtRange){&attached[i],ElishGmuCache[i].va,ElishGmuCache[i].bytes,TRUE};
    t->ranges[3]=(ElishPtRange){&attached[3],0x60000000,0x1000,TRUE};
    t->ranges[4]=(ElishPtRange){&attached[4],0x60001000,0x4000,TRUE};
    t->ranges[5]=(ElishPtRange){&attached[5],0x60005000,0x4000,TRUE};
    if (invalidLayout==2) t->ranges[5].va=t->ranges[4].va;
    if (invalidLayout==3) t->ranges[4].va+=1ull<<32;
    if (invalidLayout==5) t->ranges[2].object=t->ranges[1].object;
    if (invalidLayout>=6 && invalidLayout<=11) t->ranges[invalidLayout-6].coherent=FALSE;
    t->base=invalidLayout==12 ? 0x1000 : 0;
    t->bytes=invalidLayout==13 ? 0x7ffff000ull : invalidLayout==14 ? 0x180000000ull : 0x80000000ull;
    t->createFlags=invalidLayout==15 ? 8 : 0;
    t->selector=invalidLayout==16 ? 3 : 4;
    t->attachFlags=invalidLayout==17 ? 1 : 0;
    t->bankContext=invalidLayout==18 ? NULL : invalidLayout==20 ? &bankObjects[2] : bank;
    t->attachment=invalidLayout==19 ? NULL : &remaining;
    return STATUS_SUCCESS;
}
static NTSTATUS ClosePt(PVOID ctx,PVOID lease)
{
    if (ctx!=&route || lease!=&lockedPt || !tableOpen || !opens || live>1) ++bad;
    while (remaining) {
        if (failClose && remaining==3) return STATUS_DEVICE_BUSY;
        int bit=1<<(--remaining);
        if (released & bit) ++bad;
        released|=bit;
    }
    tableOpen=0;
    return STATUS_SUCCESS;
}
static int lifeFault,dropCount,resolveCount,holdUnknown;
static BOOLEAN Exclusive(PVOID ctx,PVOID v,PVOID bank)
{
    if (ctx!=&route || v!=fakeMmu+1 || bank!=&bankObjects[3] || !lockedPt) ++bad;
    return lifeFault!=1;
}
static PVOID CreateTable(ULONGLONG base,ULONGLONG bytes,ULONG flags)
{
    if (base || bytes!=0x80000000ull || flags || tableOpen || linked || remaining || !opens) ++bad;
    if (lifeFault==2) return NULL;
    tableOpen=1;
    return &tableOpen;
}
static PVOID LinkBank(PVOID t,PVOID bank,ULONG flags)
{
    if (t!=&tableOpen || !tableOpen || linked || bank!=&bankObjects[3] || flags) ++bad;
    if (lifeFault==3) return NULL;
    linked=1;
    return &linked;
}
static BOOLEAN CheckLink(PVOID ctx,PVOID t,PVOID bank,PVOID link)
{
    if (ctx!=&route || t!=&tableOpen || bank!=&bankObjects[3] || link!=&linked || !linked) ++bad;
    return lifeFault!=4;
}
static NTSTATUS ReserveSlot(PVOID ctx,PVOID t,ULONG i,ElishPtRange *r)
{
    if (ctx!=&route || t!=&tableOpen || !linked || (int)i!=remaining || !r->bytes || r->object) ++bad;
    if (i>=4) r->va=i==4 ? 0x60001000 : 0x60005000;
    r->object=&attached[i];
    r->coherent=TRUE;
    ++remaining;
    return lifeFault==5+(int)i ? STATUS_INSUFFICIENT_RESOURCES : STATUS_SUCCESS;
}
static NTSTATUS DropSlot(PVOID ctx,PVOID t,ULONG i,PVOID obj)
{
    if (ctx!=&route || t!=&tableOpen || !linked || (int)i!=remaining-1 ||
        obj!=&attached[i] || attached[i] || pending[i]) ++bad;
    if (lifeFault==11+(int)i) return STATUS_DEVICE_BUSY;
    --remaining;
    return STATUS_SUCCESS;
}
static NTSTATUS UnlinkBank(PVOID link)
{
    if (link!=&linked || !linked || remaining || !tableOpen) ++bad;
    ++dropCount;
    if (lifeFault==17) return STATUS_DEVICE_BUSY;
    linked=0;
    if (lifeFault==21) leaseLost=1;
    return lifeFault==18 ? STATUS_IO_DEVICE_ERROR : STATUS_SUCCESS;
}
static NTSTATUS DestroyTable(PVOID t)
{
    if (t!=&tableOpen || !tableOpen || linked || remaining || leaseLost) ++bad;
    ++dropCount;
    if (lifeFault==19) return STATUS_DEVICE_BUSY;
    tableOpen=0;
    return lifeFault==20 ? STATUS_IO_DEVICE_ERROR : STATUS_SUCCESS;
}
static NTSTATUS Retained(PVOID ctx,PVOID handle,BOOLEAN link,BOOLEAN *owned)
{
    if (ctx!=&route || handle!=(link ? &linked : &tableOpen)) ++bad;
    ++resolveCount;
    if (holdUnknown) return STATUS_DEVICE_BUSY;
    *owned=(BOOLEAN)(link ? linked : tableOpen);
    return STATUS_SUCCESS;
}
static int LifeTests(ElishA650GmuDomainOps *ops)
{
    ElishA650GmuDomainMemory mem={0};
    for (lifeFault=1;lifeFault<=10;++lifeFault) {
        VCHECK(ElishPrepareGmuDomain(ops,0,0,&mem)!=STATUS_SUCCESS);
        VCHECK(!bad && !mem.count && !live && !remaining && !linked && !tableOpen);
    }
    for (int f=11;f<=21;++f) {
        lifeFault=0;
        VCHECK(!ElishPrepareGmuDomain(ops,0,0,&mem) && live==6 && linked && remaining==6);
        lifeFault=f;
        dropCount=resolveCount=0;
        VCHECK(ElishReleaseGmuDomain(&mem)!=STATUS_SUCCESS && mem.count==1 && live==1 && !bad);
        if (f>=17 && f<=20) {
            int n=dropCount;
            holdUnknown=1;
            VCHECK(ElishReleaseGmuDomain(&mem)!=STATUS_SUCCESS && dropCount==n && resolveCount==1);
            holdUnknown=0;
        }
        leaseLost=lifeFault=0;
        VCHECK(!ElishReleaseGmuDomain(&mem) && !live && !remaining && !linked && !tableOpen && !bad);
        VCHECK(dropCount==((f==17 || f==19) ? 3 : 2));
    }
    puts("PASS v1 create/attach, 10 open failures, 6 reverse slot retries, retained/consumed detach and destroy, lost power after detach");
    return 0;
}
static int parentIds[3],np,rangeFault,dropFault,consumed,unknown,dropOps;
static int parentAttempts;
static const ULONG widths[]={0x1000000,0x5f000000,0x20000000};
static const ULONG starts[]={0,0x1000000,0x60000000};
static const ULONG slotVa[]={0x4000,0x144000,0x157000,0x60000000,0x70000000,0x7fffc000};
static PVOID MakeParent(PVOID t,ULONGLONG n,ULONG flags)
{
    ++parentAttempts;
    if (!linked || t!=&tableOpen || np>=3 || flags || n!=widths[np]) { ++bad; return NULL; }
    if (rangeFault==1+np) return NULL;
    return &parentIds[np++];
}
static ULONGLONG ParentLength(PVOID h)
{
    if (h!=&parentIds[np-1]) ++bad;
    return widths[np-1]+(rangeFault==3+np ? 4096ull : 0ull);
}
static ULONGLONG ParentBase(PVOID h)
{
    if (h!=&parentIds[np-1]) ++bad;
    return starts[np-1]+(rangeFault==6+np ? 0x100000000ull : 0ull);
}
static PVOID MakeFixed(PVOID h,ULONGLONG n,ULONGLONG va,ULONG flags)
{
    int i=remaining;
    if (np!=3 || i>=4 || h!=&parentIds[i<3 ? 0 : 2] || va!=slotVa[i] ||
        n!=(i==3 ? 4096 : ElishGmuCache[i].bytes) || flags!=0x1a1) { ++bad;return NULL; }
    if (rangeFault==10+i) return NULL;
    return &attached[remaining++];
}
static PVOID MakeDynamic(PVOID h,ULONGLONG n,ULONG align,ULONG flags)
{
    if (remaining<4 || remaining>=6 || h!=&parentIds[2] || n!=0x4000 || align!=2 || flags!=0x161)
        { ++bad; return NULL; }
    if (rangeFault==10+remaining) return NULL;
    if (rangeFault==30 && remaining==5) return &attached[4];
    return &attached[remaining++];
}
static ULONGLONG ChildAddress(PVOID h)
{
    int i=remaining-1;
    if (h!=&attached[i]) ++bad;
    if (rangeFault==16+i) return slotVa[i]+(i<4 ? 4096ull : 1ull);
    if (i==5 && rangeFault==28) return slotVa[4];
    if (i==4 && rangeFault==29) return 0x160001000ull;
    return slotVa[i];
}
static BOOLEAN AcceptRange(PVOID ctx,PVOID t,ULONG i,ULONG flags,const ElishPtRange *r)
{
    if (ctx!=&route || t!=&tableOpen || flags!=(i<4 ? 0x1a1u : 0x161u) ||
        r->object!=&attached[i] || r->coherent || !linked) ++bad;
    return rangeFault!=22+(int)i;
}
static NTSTATUS DropRange(PVOID h,BOOLEAN parent)
{
    int *count=parent ? &np : &remaining;
    if (!linked || *count<=0 || (parent && remaining) ||
        h!=(parent ? &parentIds[np-1] : &attached[remaining-1])) { ++bad; return STATUS_INVALID_PARAMETER; }
    ++dropOps;
    if (dropFault==(parent ? 6+np : remaining)) {
        if (consumed) --*count;
        return STATUS_DEVICE_BUSY;
    }
    --*count;
    return STATUS_SUCCESS;
}
static NTSTATUS DropParent(PVOID h) {return DropRange(h,TRUE);}
static NTSTATUS DropChild(PVOID h) {return DropRange(h,FALSE);}
static NTSTATUS RangeRetained(PVOID ctx,PVOID h,BOOLEAN parent,BOOLEAN *owned)
{
    if (ctx!=&route || !h || parent!=(dropFault>6)) ++bad;
    if (unknown) return STATUS_DEVICE_BUSY;
    *owned=(BOOLEAN)!consumed;
    dropFault=0;
    return STATUS_SUCCESS;
}
static int RangeTests(ElishA650GmuDomainOps *ops)
{
    ElishA650GmuDomainMemory mem={0};
    for (rangeFault=1;rangeFault<=30;++rangeFault) {
        VCHECK(ElishPrepareGmuDomain(ops,0,0,&mem)!=STATUS_SUCCESS);
        VCHECK(!bad && !mem.count && !live && !remaining && !np && !linked && !tableOpen && !detachCalls);
    }
    rangeFault=0;
    for (int i=1;i<=9;++i) for (consumed=0;consumed<2;++consumed) {
        VCHECK(!ElishPrepareGmuDomain(ops,0,0,&mem) && live==6 && np==3 && remaining==6);
        VCHECK(mem.boot.log_iova==slotVa[4] && mem.boot.hfi_iova==slotVa[5]);
        dropOps=0; dropFault=i;
        VCHECK(ElishReleaseGmuDomain(&mem)!=STATUS_SUCCESS && live==1 && linked);
        int before=dropOps;
        unknown=1;
        VCHECK(ElishReleaseGmuDomain(&mem)!=STATUS_SUCCESS && dropOps==before && linked);
        unknown=0;
        VCHECK(!ElishReleaseGmuDomain(&mem) && dropOps==10-consumed && !bad && !live &&
            !np && !remaining && !linked && !tableOpen);
    }
    puts("PASS v1 three parents, four fixed and two assigned children, 30 opening faults, 18 retained/consumed release cases");
    return 0;
}
static int CompletionTests(ElishA650GmuDomainOps *ops)
{
    ElishA650GmuDomainMemory mem={0};
    for (observationFault=20;observationFault<=21;++observationFault) {
        VCHECK(ElishPrepareGmuDomain(ops,0,0,&mem)!=STATUS_SUCCESS &&
            !parentAttempts && !mem.count && !linked && !tableOpen && !live && !bad);
    }
    observationFault=0;
    puts("PASS empty/shared attachment rejected before first parent reservation");
    for (failView=0;failView<6;++failView) {
        int before=viewChecks,calls=detachCalls;
        VCHECK(ElishPrepareGmuDomain(ops,0,0,&mem)!=STATUS_SUCCESS && !live && !mem.count);
        VCHECK(viewChecks==before+failView+1 && detachCalls==calls+failView && !tableOpen && !bad);
    }
    failView=-1;
    for (int f=1;f<=21;++f) {
        ++epoch;
        tlbSequence=9;
        VCHECK(!ElishPrepareGmuDomain(ops,0,0,&mem) && live==6 && !bad);
        int calls=detachCalls,flush=flushCalls,seen=observations;
        observationFault=f;
        VCHECK(ElishReleaseGmuDomain(&mem)!=STATUS_SUCCESS && mem.count==6 && live==6 && linked && !bad);
        VCHECK(detachCalls==calls+(f<=15) && flushCalls==flush+(f<=15));
        if (f==14) VCHECK(observations==seen+2 && leaseLost);
        observationFault=leaseLost=0;
        VCHECK(!ElishReleaseGmuDomain(&mem) && !live && !tableOpen && !bad);
        VCHECK(detachCalls==calls+6 && flushCalls==flush+6+(f<=15));
    }
    puts("PASS 6 MDL/view refusals, 21 TLB faults including empty/shared table, no early free or repeated unbind");
    return 0;
}
static const ElishBoardResources *busInput;
static int busRefs,busQueries,busFault;
static VOID BusRef(PVOID ctx)
{
    if (ctx!=&busInput || locked) ++bad;
    ++busRefs;
}
static VOID BusDrop(PVOID ctx)
{
    if (ctx!=&busInput || locked || !busRefs) ++bad;
    --busRefs;
}
static NTSTATUS BusQuery(PDEVICE_OBJECT lower,const GUID *id,USHORT version,USHORT bytes,PINTERFACE out)
{
    if (locked || lower!=fakeMmu || !out) ++bad;
    if (!memcmp(id,&ElishGrantGuid,sizeof(GUID))) {
        if (version!=ELISH_GRANT_VERSION || bytes!=sizeof(ElishGrantInterface)) ++bad;
        if (busFault==7) {
            *out=(INTERFACE){bytes,version,&busInput,BusRef,BusDrop};
            ElishGrantInterface *direct=(ElishGrantInterface *)out;
            direct->grant=busInput->grant;
            direct->ledger=busInput->ledger;
            BusRef(&busInput);
            return STATUS_SUCCESS;
        }
        return busFault==1 ? STATUS_IO_DEVICE_ERROR : STATUS_NOT_SUPPORTED;
    }
    if (memcmp(id,&ElishBoardInputGuid,sizeof(GUID)) || version!=ELISH_BOARD_INPUT_VERSION ||
        bytes!=sizeof(ElishBoardInput)) return STATUS_INVALID_PARAMETER;
    ++busQueries;
    if (busFault==2) return STATUS_NOT_SUPPORTED;
    ElishBoardInput *reply=(ElishBoardInput *)out;
    reply->header=(INTERFACE){bytes,version,&busInput,BusRef,BusDrop};
    reply->resources=busInput;
    if (busFault!=6) reply->capabilities=ELISH_BOARD_NONBLOCKING_REMOVE;
    if (busFault==3) ++reply->header.Version;
    if (busFault==4) --reply->header.Size;
    if (busFault==5) reply->resources=NULL;
    BusRef(&busInput);
    return STATUS_SUCCESS;
}
#include "provider_link.h"
int main(int argc,char **argv)
{
    (void)argv;
    static ElishBoardLink local;
    ElishBoardPnp *device=&local.board;
    ElishPtBoard *ptBoard=&device->storage;
    static ElishRuntimeProfile profile;
    static ElishPlatformGrant grant;
    static ElishDdrOwner ledger;
    ElishConfigService svc={&route,SubmitVote,ReadVote};
    ElishMmu1Binding binding={fakeMmu+1,fakeMmu+1,Vote,TRUE,{
        0x93,0x24,0xe5,0x0e,0x1a,0x59,0x80,0xb2,0x71,0x34,0xda,0x1c,0x60,0xdc,0x4d,0x4b,
        0xd2,0xad,0xd3,0x4f,0xca,0x1f,0x8f,0x2a,0x50,0x73,0xa8,0x62,0xfd,0x86,0x74,0xad}};
    mockPt=(ElishPtV1){AttachPage,DetachPage,FlushPt,QueryBanks,CreateTable,DestroyTable,LinkBank,UnlinkBank,
        {DropChild,ChildAddress,MakeParent,MakeDynamic,MakeFixed,DropParent,ParentBase,ParentLength}};
    ElishPtOwner owner={&route,mockPt,PinPt,UnpinPt,OpenPt,ClosePt,ResolvePt,ObservePt,CoherentView,PtHeld,{0}};
    if (argc>1) {
        owner.open=NULL;
        owner.close=NULL;
        owner.life=(ElishPtLife){Exclusive,CheckLink,ReserveSlot,DropSlot,Retained,AcceptRange,RangeRetained};
        if (argc>2) { owner.life.reserve=NULL; owner.life.unreserve=NULL; }
    }
    route=2;
    profile.pdo=fakeMmu;profile.mmu1_pdo=fakeMmu+1;
    profile.icb_snapshot=(const uint8_t *)&route;profile.icb_snapshot_size=sizeof(route);
    grant.profile=&profile; grant.sid=5; grant.bank=3;
    grant.reset_owner=&route; grant.reset_held=ResetPt;
    grant.power=(ElishPowerProvider){&mode,RailOn,RailOff,PtSample};
    grant.lock=ledger.lock=(ElishDdrLock){&route,EnterVote,LeaveVote};
    ledger.enabled=1;ledger.service.context=&route;
    ledger.service.submit=DdrSubmit;ledger.service.read_ack=DdrAck;
    ElishBoardResources r={&grant,&binding,&owner,&ledger,NULL,NULL,&svc};
    ElishBoardResources other=r;
    IO_STACK_LOCATION event={0};
    event.MajorFunction=IRP_MJ_PNP;
    event.MinorFunction=IRP_MN_START_DEVICE;
    VCHECK(!EnterVote(&route));
    VCHECK(ElishBoardPnpLocked(device,fakeMmu+1,&event,&r)==STATUS_INVALID_PARAMETER);
    ledger.enabled=0;
    VCHECK(ElishBoardPnpLocked(device,fakeMmu,&event,&r)==STATUS_INVALID_PARAMETER);
    VCHECK(!device->resources && !ptBoard->board.power.ready && !device->online);
    ledger.enabled=1;
    LeaveVote(&route);
    ElishBoardSource *source=&ptBoard->board.source;
    ElishGrantInterface grantView={0};
    busInput=&r;
    VCHECK(ElishFetchBoardGrant(&local,fakeMmu,fakeMmu,TRUE,BusQuery,&grantView)==STATUS_NOT_SUPPORTED && !busQueries);
    busFault=7;
    VCHECK(!ElishFetchBoardGrant(&local,fakeMmu,fakeMmu,FALSE,BusQuery,&grantView));
    VCHECK(grantView.grant==r.grant && busRefs==1 && !busQueries && !device->resources);
    VCHECK(local.trace.directQueried && !local.trace.direct && !local.trace.inputQueried);
    grantView.header.InterfaceDereference(grantView.header.Context);
    for (busFault=1;busFault<=6;++busFault) {
        VCHECK(ElishFetchBoardGrant(&local,fakeMmu,fakeMmu,FALSE,BusQuery,&grantView)!=STATUS_SUCCESS);
        VCHECK(!busRefs && !source->refs && !device->online && !locked && !bad && busQueries==busFault-1);
        VCHECK(local.trace.directQueried && local.trace.inputQueried==(busFault!=1) && !local.trace.startCalled);
    }
    busFault=0;
    VCHECK(ElishFetchBoardGrant(&local,fakeMmu+1,fakeMmu,FALSE,BusQuery,&grantView)==STATUS_DEVICE_CONFIGURATION_ERROR);
    VCHECK(!busRefs && !source->ready);
    VCHECK(!ElishFetchBoardGrant(&local,fakeMmu,fakeMmu,FALSE,BusQuery,&grantView));
    VCHECK(busRefs==1 && source->refs==1 && device->online && !locked && !bad);
    VCHECK(!EnterVote(&route));
    IO_STACK_LOCATION query={0};
    query.MajorFunction=IRP_MJ_PNP;
    query.MinorFunction=IRP_MN_QUERY_INTERFACE;
    query.Parameters.QueryInterface.InterfaceType=&ElishGrantGuid;
    query.Parameters.QueryInterface.Size=sizeof(grantView);
    query.Parameters.QueryInterface.Interface=&grantView.header;
    query.Parameters.QueryInterface.Version=4;
    VCHECK(ElishBoardPnpLocked(device,fakeMmu,&query,NULL)==STATUS_NOT_SUPPORTED && source->refs==1);
    query.Parameters.QueryInterface.Version=ELISH_GRANT_VERSION;
    VCHECK(source->refs==1 &&
        grantView.provider==&source->mmu && grantView.ledger==&ledger && grantView.grant==&source->grant);
    event.MinorFunction=IRP_MN_STOP_DEVICE;
    VCHECK(!InterlockedCompareExchange(&source->admission,1,0));
    VCHECK(!ElishBoardPnpLocked(device,fakeMmu,&event,NULL));
    VCHECK(ElishBoardPnpLocked(device,fakeMmu,&query,NULL)==STATUS_NOT_SUPPORTED && source->refs==1);
    event.MinorFunction=IRP_MN_START_DEVICE;
    VCHECK(source->admission==3 && ElishBoardPnpLocked(device,fakeMmu,&event,&r)==STATUS_DEVICE_BUSY);
    VCHECK(InterlockedDecrement(&source->admission)==2);
    PVOID staleToken=&device,staleCpu=&device;
    const ElishPowerProvider *saved=&grantView.grant->power;
    const ElishGmuProvider *savedPt=grantView.provider;
    VCHECK(saved->acquire(saved->context,ElishCxF0,&staleToken)==STATUS_INVALID_DEVICE_STATE && !staleToken);
    VCHECK(savedPt->pin(savedPt->ops.context,fakeMmu+1,5,3)==STATUS_INVALID_DEVICE_STATE && !lockedPt);
    VCHECK(ElishBoardPnpLocked(device,fakeMmu,&event,&other)==STATUS_DEVICE_BUSY);
    LeaveVote(&route);
    ElishGrantInterface fresh={0};
    busInput=&other;
    VCHECK(ElishFetchBoardGrant(&local,fakeMmu,fakeMmu,TRUE,BusQuery,&fresh)==STATUS_DEVICE_CONFIGURATION_ERROR);
    VCHECK(busRefs==1 && !device->online);
    busInput=&r;
    VCHECK(!ElishFetchBoardGrant(&local,fakeMmu,fakeMmu,TRUE,BusQuery,&fresh));
    VCHECK(busRefs==1 && source->refs==2 && fresh.grant==grantView.grant);
    fresh.header.InterfaceDereference(fresh.header.Context);
    VCHECK(source->refs==1 && !bad && !locked);
    ledger.gpu_owner=ptBoard;
    ElishPowerProvider p=grantView.grant->power;
    ElishGmuProvider *gp=&source->mmu;
    ElishA650GmuDomainOps *ops=&gp->ops;
    ElishA650GmuDomainMemory mem={0};
    PVOID cx=NULL,v=NULL,gx=NULL;
    VCHECK(!gp->pin(ops->context,fakeMmu+1,5,3));
    VCHECK(ElishPrepareGmuDomain(ops,0,0,&mem)!=STATUS_SUCCESS && !mem.count);
    VCHECK(!p.acquire(p.context,ElishCxF0,&cx) && !p.acquire(p.context,ElishMmu1Active,&v));
    VCHECK(ElishPrepareGmuDomain(ops,0,0,&mem)!=STATUS_SUCCESS && !mem.count && !bankQueries);
    mode=13;
    VCHECK(p.acquire(p.context,ElishGxReference,&gx)==STATUS_IO_DEVICE_ERROR && gx);
    VCHECK(ElishPrepareGmuDomain(ops,0,0,&mem)!=STATUS_SUCCESS && !mem.count && !bankQueries);
    VCHECK(!p.release(p.context,ElishGxReference,gx));
    mode=0;
    puts("PASS missing and partial GX blocked before CB query");
    VCHECK(!p.acquire(p.context,ElishGxReference,&gx));
    inReset=FALSE;
    VCHECK(ElishPrepareGmuDomain(ops,0,0,&mem)!=STATUS_SUCCESS && !mem.count);
    inReset=TRUE;
    VCHECK(!bankQueries);
    if (argc>3) {
        VCHECK(!CompletionTests(ops));
        VCHECK(!ElishPrepareGmuDomain(ops,0,0,&mem) && live==6);
        int priorDetach=detachCalls,priorFlush=flushCalls;
        VCHECK(ptBoard->board.power.ptHeld && p.release(p.context,ElishGxReference,gx)==STATUS_DEVICE_BUSY);
        VCHECK(!EnterVote(&route));
        event.MinorFunction=IRP_MN_STOP_DEVICE;
        VCHECK(!ElishBoardPnpLocked(device,fakeMmu,&event,NULL));
        event.MinorFunction=IRP_MN_START_DEVICE;
        VCHECK(ElishBoardPnpLocked(device,fakeMmu,&event,&r)==STATUS_DEVICE_BUSY && live==6);
        LeaveVote(&route);
        VCHECK(p.release(p.context,ElishMmu1Active,v)==STATUS_DEVICE_BUSY);
        VCHECK(p.release(p.context,ElishCxF0,cx)==STATUS_DEVICE_BUSY && received==3 && live==6);
        ledger.gpu_owner=&ledger;
        VCHECK(ElishReleaseGmuDomain(&mem)!=STATUS_SUCCESS && mem.count==6 && live==6);
        ledger.gpu_owner=ptBoard;
        ledger.config_owner=&ledger;
        VCHECK(ElishReleaseGmuDomain(&mem)!=STATUS_SUCCESS && mem.count==6 && live==6);
        ledger.config_owner=source;
        VCHECK(detachCalls==priorDetach && flushCalls==priorFlush && !bad && !locked);
        VCHECK(!ElishReleaseGmuDomain(&mem) && !live && !linked && !tableOpen);
        int priorQueries=bankQueries;
        VCHECK(ops->map_fixed(ops->context,0,4096,&staleCpu,&staleToken)==STATUS_INVALID_DEVICE_STATE);
        VCHECK(!staleCpu && !staleToken && bankQueries==priorQueries && !live);
        puts("PASS STOP blocks stale acquire, pin and map, preserves six unmaps and closes in-flight admission");
        puts("PASS grant v5, v4 rejected, changed DDR/config owner retains six MDLs without hardware callbacks");
        puts("PASS live table prevents GX, MMU1 and CX/config off");
        goto finish;
    }
    if (argc>1) {
        VCHECK(argc>2 ? !RangeTests(ops) : !LifeTests(ops));
        goto finish;
    }
    for (queryFault=1;queryFault<=10;queryFault++) {
        VCHECK(ElishPrepareGmuDomain(ops,0,0,&mem)!=STATUS_SUCCESS && !mem.count &&
            bankQueries==queryFault && !live && !tableOpen && !bad && !detachCalls);
        leaseLost=0;
    }
    queryFault=0;
    for (invalidLayout=1;invalidLayout<=20;invalidLayout++)
        VCHECK(ElishPrepareGmuDomain(ops,0,0,&mem)!=STATUS_SUCCESS && !live && !tableOpen && !bad && !detachCalls);
    VCHECK(bankQueries==30);
    puts("PASS: client 3, shuffled CB3, ten query failures before open, wrong attached CB2 rejected and closed");
    puts("PASS: reject noncoherent range in each of six positions before binding");
    puts("PASS: reject wrong base, short/wide extent, create flags, selector, attach flags and absent context/attachment before allocation");
    invalidLayout=0;
    for (failAlloc=0;failAlloc<6;failAlloc++)
        VCHECK(ElishPrepareGmuDomain(ops,0,0,&mem)!=STATUS_SUCCESS && !live && !tableOpen && !bad);
    failAlloc=-1;
    for (failBind=0;failBind<6;failBind++)
        VCHECK(ElishPrepareGmuDomain(ops,0,0,&mem)!=STATUS_SUCCESS && !live && !tableOpen && !bad);
    failBind=-1;
    puts("PASS: powered MMU1, reset gate, five bad/partial tables, six allocation and six partial bind rollbacks");
    missAck=1;
    VCHECK(ElishPrepareGmuDomain(ops,0,0,&mem)!=STATUS_SUCCESS && live==6 && mem.count==6 && !mem.boot.hfi);
    int calls=detachCalls;
    VCHECK(ElishReleaseGmuDomain(&mem)!=STATUS_SUCCESS && detachCalls==calls && live==6);
    missAck=0;
    VCHECK(!ElishReleaseGmuDomain(&mem) && !live && !tableOpen && !bad);
    VCHECK(!ElishPrepareGmuDomain(ops,0,0,&mem) && mem.count==6 && mem.boot.hfi==storage[5]);
    VCHECK(mem.boot.hfi_iova==0x60005000 && mem.boot.log_iova==0x60001000);
    BOOLEAN done=TRUE;
    VCHECK(gp->sync_active(ops->context,cx,&done)!=STATUS_SUCCESS && !done);
    VCHECK(gp->unmap_active(ops->context,v,mem.owner[0],&done)!=STATUS_SUCCESS && !done);
    int before=flushCalls;
    calls=detachCalls;
    leaseLost=1;
    VCHECK(ElishReleaseGmuDomain(&mem)!=STATUS_SUCCESS && live==6 && detachCalls==calls);
    leaseLost=0;
    busError=2;
    VCHECK(ElishReleaseGmuDomain(&mem)!=STATUS_SUCCESS && live==6 && detachCalls==calls);
    busError=0;
    losePower=1;
    VCHECK(ElishReleaseGmuDomain(&mem)!=STATUS_SUCCESS && live==6 && detachCalls==calls+1 && flushCalls==before);
    losePower=busError=0;
    VCHECK(!ElishReleaseGmuDomain(&mem) && !bad && !live && detachCalls==calls+6 && flushCalls==before+6);
    puts("PASS: lease loss and GAHB off block detach, CX loss after unbind retains pages and retries flush only");
    VCHECK(!ElishPrepareGmuDomain(ops,0,0,&mem) && mem.count==6);
    failDetach=1;
    VCHECK(ElishReleaseGmuDomain(&mem)!=STATUS_SUCCESS && live==6);
    calls=detachCalls;
    failDetach=0;failResolve=1;
    VCHECK(ElishReleaseGmuDomain(&mem)!=STATUS_SUCCESS && detachCalls==calls && live==6);
    failResolve=0;failClose=1;
    VCHECK(ElishReleaseGmuDomain(&mem)!=STATUS_SUCCESS && detachCalls==calls+5 && live==1 && tableOpen);
    VCHECK(remaining==3 && released==0x38 && ptBoard->pt.table.lease==&lockedPt);
    VCHECK(p.release(p.context,ElishGxReference,gx)==STATUS_DEVICE_BUSY && ptBoard->board.power.ptHeld);
    failClose=0;
    VCHECK(!ElishReleaseGmuDomain(&mem) && !live && !tableOpen && !bad && detachCalls==calls+5);
    VCHECK(!remaining && released==0x3f && !ptBoard->pt.table.lease);
    puts("PASS: partial close retains final MDL and resumes at the first remaining range");
finish:
    VCHECK(!ptBoard->board.power.ptHeld);
    VCHECK(!p.release(p.context,ElishGxReference,gx) && !p.release(p.context,ElishMmu1Active,v));
    VCHECK(!p.release(p.context,ElishCxF0,cx) && !gp->unpin(ops->context));
    VCHECK(!ledger.config_owner && !source->gpu_claim && source->refs==1);
    ledger.gpu_owner=NULL;
    VCHECK(!EnterVote(&route));
    event.MinorFunction=IRP_MN_SURPRISE_REMOVAL;
    VCHECK(!ElishBoardPnpLocked(device,fakeMmu,&event,NULL));
    event.MinorFunction=IRP_MN_START_DEVICE;
    VCHECK(ElishBoardPnpLocked(device,fakeMmu,&event,&r)==STATUS_INVALID_DEVICE_STATE);
    VCHECK(saved->acquire(saved->context,ElishCxF0,&staleToken)==STATUS_INVALID_DEVICE_STATE && !staleToken);
    VCHECK(savedPt->pin(savedPt->ops.context,fakeMmu+1,5,3)==STATUS_INVALID_DEVICE_STATE && !lockedPt);
    event.MinorFunction=IRP_MN_REMOVE_DEVICE;
    VCHECK(ElishBoardPnpLocked(device,fakeMmu,&event,NULL)==STATUS_DEVICE_BUSY && source->ready);
    grantView.header.InterfaceDereference(grantView.header.Context);
    ptBoard->board.power.ptHeld=TRUE;
    VCHECK(ElishBoardDrainLocked(device)==STATUS_DEVICE_BUSY && source->ready);
    ptBoard->board.power.ptHeld=FALSE;
    LeaveVote(&route);
    VCHECK(busRefs==1 && !ElishUnlinkBoard(&local) && !bad && !opens && !lockedPt && !received);
    VCHECK(!device->resources && !source->ledger && !busRefs && !ElishUnlinkBoard(&local));
    VCHECK(!EnterVote(&route));
    VCHECK(!ElishInitPtBoardLocked(ptBoard,&grant,&binding,&owner,&ledger,NULL,NULL,&svc));
    VCHECK(!ElishRetirePtBoardLocked(ptBoard));
    LeaveVote(&route);
    puts("PASS PnP START rollback, grant, STOP/restart, surprise removal, deferred drain and storage reuse");
    VCHECK(!ElishFetchBoardGrant(&local,fakeMmu,fakeMmu,FALSE,BusQuery,&fresh));
    ElishBlockBoard(&local,TRUE);
    VCHECK(ElishUnlinkBoard(&local)==STATUS_DEVICE_BUSY && busRefs==1);
    fresh.header.InterfaceDereference(fresh.header.Context);
    VCHECK(!ElishUnlinkBoard(&local) && !busRefs && !bad && !locked);
    puts("PASS lower input -> local grant v5 -> MMU1 -> six mappings, owner change refused, final drop outside lock");
    puts("PASS direct v5 takes precedence, raw input without nonblocking REMOVE rejected");
    VCHECK(!LinkedProvider(&grant,&binding,&owner));
    if (argc==1) puts("PASS: six MDLs, assigned log/HFI, missing flush ACK, ambiguous detach, close retry, no double unbind, clean drain");
    return 0;
}
