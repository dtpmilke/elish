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
    c.grant=g; c.binding=binding; c.pt=pt;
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
    VCHECK(!ElishFetchBoardGrant(&link,fakeMmu,&lowerDevice,FALSE,LowerQuery,&view));
    VCHECK(link.trace.startCalled && !link.trace.start && link.trace.grantQueried && !link.trace.grant);
    VCHECK(view.ledger==&lowerBoard.ledger && view.provider->mmu1==fakeMmu+1);
    ElishDdrBridge bridge={0};
    ElishDdrService d={0};
    VCHECK(!EnterVote(&route) && !elish_ddr_open_locked(&bridge,view.ledger,&d));
    VCHECK(d.submit(d.context,1,800)==ELISH_RPMH_BUSY && !hwKey);
    LeaveVote(&route);
    ElishPowerProvider p=view.grant->power;
    PVOID cx=NULL,mmu=NULL;
    VCHECK(!p.acquire(p.context,ElishCxF0,&cx) && received==3);
    VCHECK(!p.acquire(p.context,ElishMmu1Active,&mmu) && mmu);
    uint64_t key=0,peak=0;
    VCHECK(!EnterVote(&route) && !d.submit(d.context,1,800));
    VCHECK(!d.read_ack(d.context,1,&key,&peak) && key==1 && peak==800);
    VCHECK(!d.submit(d.context,2,0) && !d.read_ack(d.context,1,&key,&peak) && key==2 && !peak);
    LeaveVote(&route);
    VCHECK(!p.release(p.context,ElishMmu1Active,mmu) && !p.release(p.context,ElishCxF0,cx));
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
    VCHECK(!ElishFetchBoardGrant(&link,fakeMmu,&lowerDevice,TRUE,LowerQuery,&view));
    e.MinorFunction=IRP_MN_REMOVE_DEVICE;
    VCHECK(!ElishProviderPnp(&lowerBoard,&e,NULL) && !queued);
    view.header.InterfaceDereference(view.header.Context);
    VCHECK(!ElishUnlinkBoard(&link) && queued==1 && retireFn && !lowerBoard.references);
    retireFn(&lowerDevice,retireCtx);
    VCHECK(!objectPins && !clientPins && !locked && !bad);
    puts("PASS linked provider -> GPU0 grant -> CX/MMU1 -> DDR ACK -> zero -> STOP/restart/REMOVE");
    return 0;
}
