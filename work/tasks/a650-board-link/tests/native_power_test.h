/* Substitute WDM lifetime operations and the register window only.
   Keep the board provider, config state machine, slot transport and DDR. */
static int nativeObjects,nativePins;
static PIO_WORKITEM_ROUTINE queuedRetire;
static PVOID queuedCtx;
#undef ObReferenceObject
#undef ObDereferenceObject
#define ObReferenceObject(x) ((void)(x),++nativeObjects)
#define ObDereferenceObject(x) ((void)(x),--nativeObjects)
#define IoAllocateWorkItem(d) ((PIO_WORKITEM)(d))
#define IoFreeWorkItem(w) ((void)(w))
#define IoQueueWorkItem(w,f,q,c) do {assert(!queuedRetire); queuedRetire=f; queuedCtx=c;} while(0)
#define DbgPrintEx(...) assert(0)
#include "../src/elish_board_provider.c"
#include "../src/elish_native_power.c"
#include "../src/elish_board_source.c"

static DEVICE_OBJECT devices[3];
static NTSTATUS NativeSlot(PVOID c,ULONG slot,uint64_t key,ElishApssGrant *g)
{
    assert(ownerLockHeld && !lock_depth && c==&transport && slot<=1 && key);
    ++pins;
    *g=(ElishApssGrant){registers,sizeof(registers),c,slot,2,0x18220d00u,key};
    return STATUS_SUCCESS;
}
static VOID DropSlot(PVOID c,PVOID cookie)
{
    assert(ownerLockHeld && !lock_depth && cookie==c && c==&transport);
    ++unpins;
}
static VOID OwnerRef(PVOID c) { assert(c==&transport && !ownerLockHeld); ++nativePins; }
static VOID OwnerDrop(PVOID c) { assert(c==&transport && !ownerLockHeld); --nativePins; }
static NTSTATUS ValidateNative(PVOID c,PDEVICE_OBJECT p,const IO_STACK_LOCATION *s)
{
    assert(!ownerLockHeld && c==&transport && p==devices && s->MinorFunction==IRP_MN_START_DEVICE);
    return STATUS_SUCCESS;
}
static BOOLEAN GuardReset(PVOID c) { (void)c; return FALSE; }
static NTSTATUS NoPt(PVOID c,PDEVICE_OBJECT p,ULONG a,ULONG b)
{ (void)c;(void)p;(void)a;(void)b;return STATUS_NOT_SUPPORTED; }
static NTSTATUS NoDrop(PVOID c) { (void)c;return STATUS_NOT_SUPPORTED; }
static NTSTATUS NoResolve(PVOID c,PVOID v,PMDL m,BOOLEAN *b)
{ (void)c;(void)v;(void)m;(void)b;return STATUS_NOT_SUPPORTED; }
static NTSTATUS NoObserve(PVOID c,PVOID v,PVOID t,ElishPtObservation *o)
{ (void)c;(void)v;(void)t;(void)o;return STATUS_NOT_SUPPORTED; }
static BOOLEAN NoView(PVOID c,const ElishPtRange *r,PMDL m,PVOID p)
{ (void)c;(void)r;(void)m;(void)p;return FALSE; }
static BOOLEAN NoPower(PVOID c,PVOID v) { (void)c;(void)v;return FALSE; }

static void TestDb(uint8_t *db)
{
    static const char names[5][8]={"SN11","CN0","MC0","SH0","ACV"};
    static const uint32_t addr[]={0x500a4,0x50074,0x50000,0x50004,0x5007c};
    static const uint32_t units[]={530000,20000,2700000,4000000,1};
    static const uint8_t width[]={16,4,16,64,0},vcd[]={3,5,0,1,11};
    db[0]=1; db[4]=0xdb; db[5]=0x30; db[6]=3; db[7]=12;
    db[8]=5; db[12]=120; db[14]=5;
    for (unsigned i=0;i<5;++i) {
        uint8_t *e=db+144+24*i,*a=db+264+8*i;
        memcpy(e,names[i],8); memcpy(e+16,&addr[i],4);
        e[20]=8; e[22]=(uint8_t)(8*i);
        memcpy(a,&units[i],4); a[4]=width[i]; a[6]=vcd[i];
    }
}
static void NativeTest(unsigned slot)
{
    static ElishNativePower n;
    static ElishBoardProvider p;
    static ElishRuntimeProfile profile;
    static ElishPlatformGrant grant;
    static ElishBoardSource source;
    ElishPtOwner pt={.context=&transport,.pin=NoPt,.unpin=NoDrop,.observe=NoObserve,
                     .resolve=NoResolve,.coherentView=NoView,.power_held=NoPower};
    ElishMmu1Binding binding={.pdo=devices+1,.sclck_enabled=TRUE};
    ElishDdrClient clients[ELISH_DDR_MAX]={0};
    for (unsigned i=0;i<ELISH_DDR_MAX;++i) clients[i].id=i+1;
    clients[1].peak=2700000;
    uint32_t ack[3],peers[]={0x60004007,0x60000020},floorY[]={51,25};
    uint32_t changed[]={0x60008009,0x40000000},active[]={0x60008033,0x60000019};
    assert(!elish_ddr_owner_values(clients,ELISH_DDR_MAX,0,ack));
    uint8_t db[304]={0};
    TestDb(db);
    profile.icb_snapshot=db; profile.icb_snapshot_size=sizeof(db);
    profile.pdo=devices; profile.mmu1_pdo=devices+1;
    grant.profile=&profile; grant.sid=5; grant.bank=3;
    grant.reset_owner=&transport; grant.reset_held=GuardReset;
    grant.apss=(ElishApssReservation){&transport,slot,NativeSlot,DropSlot};
    grant.lock=(ElishDdrLock){&transport,EnterOwner,LeaveOwner};
    grant.clients=clients; grant.count=ELISH_DDR_MAX; grant.applied=ack;
    ElishBoardClient client={.lifetime={sizeof(INTERFACE),1,&transport,OwnerRef,OwnerDrop},
        .validate=ValidateNative,.grant=&grant,.binding=&binding,.pt=&pt,.resolve_mmu1=TRUE};
    memset((PVOID)registers,0,sizeof(registers));
    ElishProviderInit(&p,devices+2,devices);
    assert(!EnterOwner(&transport));
    assert(ElishNativeOpenLocked(&n,&client,peers,changed,floorY)==STATUS_DEVICE_CONFIGURATION_ERROR);
    ++ack[0];
    assert(ElishNativeOpenLocked(&n,&client,peers,peers,floorY)==STATUS_DEVICE_CONFIGURATION_ERROR);
    --ack[0];
    assert(!ElishNativeOpenLocked(&n,&client,peers,peers,floorY));
    LeaveOwner(&transport);
    IO_STACK_LOCATION s={0};
    s.MajorFunction=IRP_MJ_PNP;
    s.MinorFunction=IRP_MN_START_DEVICE;
    assert(!ElishNativePnp(&p,&s,&n) && nativePins==1 && nativeObjects==3);
    ElishBoardInput input={0};
    s.MinorFunction=IRP_MN_QUERY_INTERFACE;
    s.Parameters.QueryInterface.InterfaceType=&ElishBoardInputGuid;
    s.Parameters.QueryInterface.Size=sizeof(input);
    s.Parameters.QueryInterface.Version=ELISH_BOARD_INPUT_VERSION;
    s.Parameters.QueryInterface.Interface=&input.header;
    assert(!ElishNativePnp(&p,&s,&n) && input.resources->ledger==&n.ledger);
    assert(input.resources->apss==&n.transport && input.resources->votes==&n.votes && !input.resources->service);
    memset(&source,0,sizeof(source));
    source.ledger=input.resources->ledger; source.votes=*input.resources->votes;
    assert(!EnterOwner(&transport));
    assert(ElishNativeCloseLocked(&n)==STATUS_DEVICE_BUSY);
    assert(!ElishInitConfigApss(input.resources->apss,&source.io));
    ElishDdrBridge bridge={0};
    ElishDdrService d={0};
    assert(!elish_ddr_open_locked(&bridge,&n.ledger,&d));
    assert(d.submit(d.context,1,800)==ELISH_RPMH_BUSY);
    LeaveOwner(&transport);
    unsigned base=slot*672/4, ours=1u<<slot, sent=triggers;
    assert(SetConfig(&source,TRUE)==STATUS_IO_TIMEOUT && n.pending && triggers==sent+1);
    assert(registers[base+14]==0x60004033 && registers[base+19]==0x60000020);
    registers[1]=ours; registers[base+15]=0x10100; registers[base+20]=0x100;
    assert(SetConfig(&source,TRUE)!=STATUS_SUCCESS && n.pending && !n.active && triggers==sent+1);
    registers[base+20]=0x10100;
    assert(!SetConfig(&source,TRUE) && n.active && n.committed==1 && triggers==sent+1);
    assert(!EnterOwner(&transport));
    assert(ElishNativePeersLocked(&n,changed,changed)==STATUS_DEVICE_CONFIGURATION_ERROR);
    assert(d.submit(d.context,1,1171875000)==ELISH_RPMH_BUSY);
    LeaveOwner(&transport);
    assert(SetConfig(&source,FALSE)==STATUS_DEVICE_BUSY && n.active && triggers==sent+1);
    assert(!EnterOwner(&transport));
    assert(!ElishNativePeersLocked(&n,changed,active));
    assert(!d.submit(d.context,1,1171875000));
    registers[1]=ours; registers[base+25]=0x10100;
    uint64_t k=0,peak=0;
    assert(!d.read_ack(d.context,1,&k,&peak) && k==1 && peak==1171875000);
    LeaveOwner(&transport);
    assert(SetConfig(&source,FALSE)==STATUS_DEVICE_BUSY && n.active);
    s.MinorFunction=IRP_MN_STOP_DEVICE;
    assert(!ElishNativePnp(&p,&s,&n));
    assert(DetachNative(&n.input)==STATUS_INVALID_DEVICE_STATE && n.input.state==2 && nativePins==1);
    assert(!EnterOwner(&transport));
    assert(d.submit(d.context,2,800)==ELISH_RPMH_BUSY);
    assert(!d.submit(d.context,2,0));
    registers[1]=ours;
    assert(!d.read_ack(d.context,1,&k,&peak) && k==2 && !peak);
    assert(registers[base+14]==ack[0] && registers[base+19]==ack[1] && registers[base+24]==ack[2]);
    LeaveOwner(&transport);
    assert(SetConfig(&source,FALSE)==STATUS_IO_TIMEOUT && n.pending && n.active);
    assert(registers[base+14]==changed[0] && registers[base+19]==changed[1]);
    registers[1]=ours;
    assert(!SetConfig(&source,FALSE) && !n.active && triggers==sent+4);
    assert(SetConfig(&source,TRUE)==STATUS_DEVICE_BUSY && !n.pending);
    assert(!EnterOwner(&transport));
    assert(!elish_ddr_close_locked(&bridge) && !ElishDropConfigApss(&n.transport));
    LeaveOwner(&transport);
    s.MinorFunction=IRP_MN_START_DEVICE;
    assert(!ElishNativePnp(&p,&s,&n));
    s.MinorFunction=IRP_MN_REMOVE_DEVICE;
    assert(!ElishNativePnp(&p,&s,&n) && !queuedRetire);
    input.header.InterfaceDereference(input.header.Context);
    assert(queuedRetire && !ownerLockHeld);
    PIO_WORKITEM_ROUTINE busy=queuedRetire;
    queuedRetire=NULL;
    assert(!EnterOwner(&transport));
    busy(devices+2,queuedCtx);
    LeaveOwner(&transport);
    assert(queuedRetire && p.cleanupRetries==1 && n.input.state==2 && nativePins==1);
    queuedRetire(devices+2,queuedCtx);
    queuedRetire=NULL;
    assert(!nativeObjects && !nativePins && pins==unpins+2);
    assert(!EnterOwner(&transport));
    assert(!ElishNativeCloseLocked(&n));
    LeaveOwner(&transport);
}
