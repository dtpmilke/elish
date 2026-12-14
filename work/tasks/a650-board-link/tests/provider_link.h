/* Single-threaded WDK model. Exercise both PnP endpoints, substituting
   kernel scheduling, object pins and hardware, never the provider logic. */
#include "../src/elish_board_provider.h"
static ElishBoardProvider lowerBoard;
static DEVICE_OBJECT lowerDevice;
static int objectPins,clientPins,queued;
static uint64_t hwKey,hwPeak;
static PIO_WORKITEM_ROUTINE retireFn;
static PVOID retireCtx;
#undef ObReferenceObject
#undef ObDereferenceObject
#undef KeInitializeSpinLock
#undef KeAcquireSpinLock
#undef KeReleaseSpinLock
#define ObReferenceObject(x) ((void)(x),++objectPins)
#define ObDereferenceObject(x) ((void)(x),--objectPins)
#define KeInitializeSpinLock(g) (*(g)=0)
#define KeAcquireSpinLock(g,i) do { if ((*(g))++) ++bad; *(i)=0; } while(0)
#define KeReleaseSpinLock(g,i) do { if (--(*(g)) || (i)) ++bad; } while(0)
#define IoAllocateWorkItem(d) ((PIO_WORKITEM)(d))
#define IoFreeWorkItem(w) ((void)(w))
#define IoQueueWorkItem(w,f,q,c) do { if (locked || queued++) ++bad; retireFn=(f); retireCtx=(c); } while(0)
#define DbgPrintEx(...) (++bad)
#include "../src/elish_board_provider.c"
#undef ObDereferenceObject
#define ObDereferenceObject(p) Drop(p)

static VOID HoldClient(PVOID c) { if (c!=&route || locked || clientPins++) ++bad; }
static VOID FreeClient(PVOID c) { if (c!=&route || locked || --clientPins) ++bad; }
static NTSTATUS ValidateClient(PVOID c,PDEVICE_OBJECT d,const IO_STACK_LOCATION *s)
{
    return c==&route && d==fakeMmu && !locked && s->MinorFunction==IRP_MN_START_DEVICE ?
        STATUS_SUCCESS : STATUS_INVALID_PARAMETER;
}
static int HwSubmit(void *c,uint64_t key,uint64_t peak)
{
    if (c!=&route || !locked || key!=hwKey+1 || received!=3) ++bad;
    hwKey=key; hwPeak=peak;
    return 0;
}
static int HwAck(void *c,unsigned polls,uint64_t *key,uint64_t *peak)
{
    if (c!=&route || !locked || !polls) ++bad;
    *key=hwKey; *peak=hwPeak;
    return 0;
}
static NTSTATUS LowerQuery(PDEVICE_OBJECT d,const GUID *id,USHORT v,USHORT n,PINTERFACE out)
{
    IO_STACK_LOCATION q={0};
    if (d!=&lowerDevice || locked) ++bad;
    q.MajorFunction=IRP_MJ_PNP;
    q.MinorFunction=IRP_MN_QUERY_INTERFACE;
    q.Parameters.QueryInterface.InterfaceType=id;
    q.Parameters.QueryInterface.Version=v;
    q.Parameters.QueryInterface.Size=n;
    q.Parameters.QueryInterface.Interface=out;
    return ElishProviderPnp(&lowerBoard,&q,NULL);
}
static int LinkedProvider(ElishPlatformGrant *g,ElishMmu1Binding *binding,ElishPtOwner *pt)
{
    static ElishBoardLink link;
    ElishBoardClient c={0};
    c.lifetime.Context=&route;
    c.lifetime.InterfaceReference=HoldClient;
    c.lifetime.InterfaceDereference=FreeClient;
    c.validate=ValidateClient;
    ElishMmu1Binding identity=*binding;
    ElishPtOwner unbound=*pt;
    identity.mmu_context=NULL;
    identity.vote=NULL;
    RtlZeroMemory(&unbound.expected,sizeof(unbound.expected));
    int originalQueries=queries;
    ++identity.image_sha256[31];
    VCHECK(ElishResolveMmu1V1(&identity,&unbound.expected)==STATUS_DEVICE_CONFIGURATION_ERROR &&
           queries==originalQueries && !identity.vote && !unbound.expected.bind);
    --identity.image_sha256[31];
    c.grant=g; c.binding=&identity; c.pt=&unbound;
    c.resolve_mmu1=TRUE;
    c.config=(ElishConfigService){&route,SubmitVote,ReadVote};
    c.ddr=(ElishDdrService){&route,HwSubmit,HwAck,g->lock};
    IO_STACK_LOCATION e={0};
    e.MajorFunction=IRP_MJ_PNP;
    e.MinorFunction=IRP_MN_START_DEVICE;
    ElishGrantInterface view={0};
    ElishProviderInit(&lowerBoard,&lowerDevice,fakeMmu);
    VCHECK(ElishFetchBoardGrant(&link,fakeMmu,&lowerDevice,FALSE,LowerQuery,&view)==STATUS_DEVICE_NOT_READY);
    VCHECK(link.trace.directQueried && link.trace.direct==STATUS_NOT_SUPPORTED &&
           link.trace.inputQueried && link.trace.input==STATUS_DEVICE_NOT_READY && !link.trace.startCalled);
    hwPeak=1;
    VCHECK(ElishProviderPnp(&lowerBoard,&e,&c)==STATUS_DEVICE_BUSY && !clientPins && !objectPins);
    hwPeak=0;
    VCHECK(!ElishProviderPnp(&lowerBoard,&e,&c) && clientPins==1 && objectPins==3);
    int before=voteOns;
    mode=1;
    VCHECK(ElishFetchBoardGrant(&link,fakeMmu,&lowerDevice,FALSE,LowerQuery,&view)==STATUS_DEVICE_CONFIGURATION_ERROR);
    VCHECK(link.trace.mmuQueried && !link.trace.startCalled && !opens && lowerBoard.references==1);
    mode=0;
    mockPt.flush=NULL;
    VCHECK(ElishFetchBoardGrant(&link,fakeMmu,&lowerDevice,FALSE,LowerQuery,&view)==STATUS_DEVICE_CONFIGURATION_ERROR);
    VCHECK(!opens && !link.board.resources && lowerBoard.references==1);
    mockPt.flush=FlushPt;
    VCHECK(!ElishFetchBoardGrant(&link,fakeMmu,&lowerDevice,FALSE,LowerQuery,&view));
    VCHECK(link.trace.mmuQueried && !link.trace.mmu && !opens && voteOns==before &&
           link.identity.vote==Vote && link.ptOwner.expected.flush==FlushPt && !identity.vote);
    VCHECK(link.trace.startCalled && !link.trace.start && link.trace.grantQueried && !link.trace.grant);
    VCHECK(view.ledger==&lowerBoard.ledger && view.provider->mmu1==fakeMmu+1);
    ElishDdrBridge bridge={0};
    ElishDdrService d={0};
    VCHECK(!EnterVote(&route) && !elish_ddr_open_locked(&bridge,view.ledger,&d));
    VCHECK(d.submit(d.context,1,800)==ELISH_RPMH_BUSY && !hwKey);
    LeaveVote(&route);
    ElishPowerProvider p=view.grant->power;
    PVOID cx=NULL,mmu=NULL,gx=NULL;
    const ElishGmuProvider *gp=view.provider;
    VCHECK(!gp->pin(gp->ops.context,fakeMmu+1,5,3));
    VCHECK(!p.acquire(p.context,ElishCxF0,&cx) && received==3);
    mode=12;
    VCHECK(p.acquire(p.context,ElishMmu1Active,&mmu)==STATUS_DEVICE_CONFIGURATION_ERROR && !opens && !mmu);
    mode=0;
    mockPt.flush=DetachPage;
    VCHECK(p.acquire(p.context,ElishMmu1Active,&mmu)==STATUS_DEVICE_CONFIGURATION_ERROR &&
           !opens && !mmu && voteOns==before);
    mockPt.flush=FlushPt;
    VCHECK(!p.acquire(p.context,ElishMmu1Active,&mmu) && mmu && voteOns==before+1);
    VCHECK(!p.acquire(p.context,ElishGxReference,&gx));
    uint64_t key=0,peak=0;
    VCHECK(!EnterVote(&route) && !d.submit(d.context,1,800));
    VCHECK(!d.read_ack(d.context,1,&key,&peak) && key==1 && peak==800);
    LeaveVote(&route);
    ElishA650GmuDomainMemory memory={0};
    VCHECK(!ElishPrepareGmuDomain(&gp->ops,0,0,&memory) && live==6 && !bad);
    VCHECK(p.release(p.context,ElishGxReference,gx)==STATUS_DEVICE_BUSY && opens==1);
    VCHECK(!ElishReleaseGmuDomain(&memory) && !live && !tableOpen && !bad);
    VCHECK(!EnterVote(&route));
    VCHECK(!d.submit(d.context,2,0) && !d.read_ack(d.context,1,&key,&peak) && key==2 && !peak);
    LeaveVote(&route);
    VCHECK(!p.release(p.context,ElishGxReference,gx));
    VCHECK(!p.release(p.context,ElishMmu1Active,mmu));
    --hwKey;
    VCHECK(p.release(p.context,ElishCxF0,cx)==STATUS_DEVICE_BUSY && received==3);
    ++hwKey;
    VCHECK(!p.release(p.context,ElishCxF0,cx));
    VCHECK(!gp->unpin(gp->ops.context));
    VCHECK(!EnterVote(&route) && !elish_ddr_close_locked(&bridge));
    LeaveVote(&route);
    view.header.InterfaceDereference(view.header.Context);
    ElishBlockBoard(&link,FALSE);
    e.MinorFunction=IRP_MN_STOP_DEVICE;
    VCHECK(!ElishProviderPnp(&lowerBoard,&e,NULL) && !hwPeak && !received && !opens);
    VCHECK(ElishFetchBoardGrant(&link,fakeMmu,&lowerDevice,TRUE,LowerQuery,&view)==STATUS_DEVICE_NOT_READY);
    VCHECK(!link.trace.directQueried && link.trace.inputQueried && !link.trace.startCalled && !link.trace.grantQueried);
    e.MinorFunction=IRP_MN_START_DEVICE;
    VCHECK(!ElishProviderPnp(&lowerBoard,&e,&c));
    mockPt.flush=DetachPage;
    VCHECK(ElishFetchBoardGrant(&link,fakeMmu,&lowerDevice,TRUE,LowerQuery,&view)==STATUS_DEVICE_CONFIGURATION_ERROR);
    VCHECK(!opens && !link.board.online && link.ptOwner.expected.flush==FlushPt);
    mockPt.flush=FlushPt;
    VCHECK(!ElishFetchBoardGrant(&link,fakeMmu,&lowerDevice,TRUE,LowerQuery,&view));
    e.MinorFunction=IRP_MN_REMOVE_DEVICE;
    VCHECK(!ElishProviderPnp(&lowerBoard,&e,NULL) && !queued);
    view.header.InterfaceDereference(view.header.Context);
    VCHECK(!ElishUnlinkBoard(&link) && queued==1 && retireFn && !lowerBoard.references);
    retireFn(&lowerDevice,retireCtx);
    VCHECK(!objectPins && !clientPins && !locked && !bad);
    puts("PASS resolved MMU1 v1, API drift blocked before vote, six maps drained, stale zero retains CX");
    puts("PASS linked provider -> GPU0 grant -> CX/MMU1 -> DDR ACK -> zero -> STOP/restart/REMOVE");
    return 0;
}
