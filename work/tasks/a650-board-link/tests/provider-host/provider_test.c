#include "elish_board_provider.h"
#include <stdio.h>

int noWork;
PIO_WORKITEM waiting;
static int locked,pins,validateStatus,blocked,timeout,submits,configSubmits;
static uint64_t cfg,issued,demand;
static unsigned bits;
static int client;
static LONG dev,gpu,mmu;
static ElishBoardProvider board;
static int enter(void *x) { assert(x==&client && !locked); if(blocked) return 1; locked=1; return 0; }
static void leave(void *x) { assert(x==&client && locked); locked=0; }
static void pin(void *x) { assert(!locked && x==&client); ++pins; }
static void drop(void *x) { assert(!locked && x==&client && pins==1); --pins; }
static int validate(void *x,PDEVICE_OBJECT d,const IO_STACK_LOCATION *s) {
    assert(x==&client && d==&gpu && !locked && s->MinorFunction==IRP_MN_START_DEVICE);
    return validateStatus;
}
static int readcfg(void *x,unsigned polls,uint64_t *key,unsigned *mask) {
    assert(x==&client && locked && polls); *key=cfg; *mask=bits; return timeout;
}
static int sendcfg(void *x,uint64_t key,BOOLEAN on) {
    assert(x==&client && locked && key>cfg && on==!bits);
    configSubmits++; return 0;
}
static int sendddr(void *x,uint64_t key,uint64_t peak) {
    assert(x==&client && locked && key==issued+1 && (!peak || bits==3)); ++submits;
    return ELISH_RPMH_TIMEOUT; /* submitted, result unknown */
}
static int readddr(void *x,unsigned polls,uint64_t *key,uint64_t *peak) {
    assert(x==&client && locked && polls); *key=issued; *peak=demand; return timeout;
}
static int event(unsigned minor,const ElishBoardClient *c) {
    IO_STACK_LOCATION s={.MajorFunction=IRP_MJ_PNP,.MinorFunction=minor};
    return ElishProviderPnp(&board,&s,c);
}
static int query(ElishBoardInput *r,const GUID *id,unsigned size) {
    IO_STACK_LOCATION s={.MajorFunction=IRP_MJ_PNP,.MinorFunction=IRP_MN_QUERY_INTERFACE,
        .Parameters.QueryInterface={id,1,size,&r->header,NULL}};
    return ElishProviderPnp(&board,&s,NULL);
}
static void finish(void) {
    assert(waiting && pins==1 && gpu==1 && mmu==1 && dev==1);
    PIO_WORKITEM w=waiting; waiting=NULL;
    w->run(w->device,w->arg);
    assert(!pins && !dev && !mmu && !gpu && !locked && !board.references);
    assert(!pthread_mutex_destroy(&board.gate));
}
static void transactions(const ElishBoardResources *r) {
    const ElishConfigService *s=r->service;
    ElishDdrOwner *l=r->ledger;
    ElishDdrBridge bridge={0};
    ElishDdrService d={0};
    assert(!enter(&client));
    assert(!elish_ddr_open_locked(&bridge,l,&d));
    uint64_t key=0,peak=0;
    assert(d.submit(d.context,1,800)==ELISH_RPMH_BUSY);
    l->config_owner=s;
    assert(!s->submit(s->context,1,TRUE));
    cfg=1; bits=1;
    assert(d.submit(d.context,1,800)==ELISH_RPMH_BUSY);
    cfg=0; bits=3;
    assert(d.submit(d.context,1,800)==ELISH_RPMH_BUSY);
    cfg=2; /* A matching mask for another config request is insufficient. */
    assert(d.submit(d.context,1,800)==ELISH_RPMH_BUSY && !submits);
    cfg=1; timeout=1;
    assert(d.submit(d.context,1,800)==ELISH_RPMH_BUSY && !submits);
    timeout=0;
    assert(!d.submit(d.context,1,800) && submits==1);
    assert(d.read_ack(d.context,1,&key,&peak) && l->armed);
    assert(d.submit(d.context,1,800)==ELISH_RPMH_BUSY && submits==1);
    assert(elish_ddr_close_locked(&bridge));
    issued=2; demand=800;
    assert(d.read_ack(d.context,1,&key,&peak) && l->armed && !l->gpu_confirmed);
    issued=1; demand=799;
    assert(d.read_ack(d.context,1,&key,&peak) && l->armed);
    demand=800;
    assert(!d.read_ack(d.context,1,&key,&peak) && key==1 && peak==800);
    assert(!l->armed && l->gpu_confirmed==1 && submits==1);
    assert(s->submit(s->context,2,FALSE)==ELISH_RPMH_BUSY && configSubmits==1);
    timeout=1; assert(d.read_ack(d.context,1,&key,&peak)); timeout=0;
    assert(!d.submit(d.context,2,0) && submits==2);
    assert(d.read_ack(d.context,1,&key,&peak));
    demand=0; /* Stale key cannot acknowledge release even at zero peak. */
    assert(s->submit(s->context,2,FALSE)==ELISH_RPMH_BUSY && configSubmits==1);
    assert(d.read_ack(d.context,1,&key,&peak) && l->armed && l->gpu_confirmed==1);
    issued=2;
    assert(!d.read_ack(d.context,1,&key,&peak) && !peak);
    issued=1;
    assert(s->submit(s->context,2,FALSE)==ELISH_RPMH_BUSY && configSubmits==1);
    issued=2;
    timeout=1;
    assert(s->submit(s->context,2,FALSE)==ELISH_RPMH_BUSY && configSubmits==1);
    timeout=0;
    assert(!s->submit(s->context,2,FALSE) && configSubmits==2);
    cfg=2; bits=0;
    l->config_owner=NULL;
    assert(!elish_ddr_close_locked(&bridge));
    leave(&client);
}
static pthread_barrier_t race;
static void *reader(void *arg) {
    (void)arg;
    pthread_barrier_wait(&race);
    for(int i=0;i<200;i++) {
        ElishBoardInput r={0};
        int rc=query(&r,&ElishBoardInputGuid,sizeof r);
        if(!rc) {
            assert(r.resources==&board.resources);
            r.header.InterfaceReference(r.header.Context);
            r.header.InterfaceDereference(r.header.Context);
            r.header.InterfaceDereference(r.header.Context);
        } else assert(rc==STATUS_DEVICE_NOT_READY);
    }
    return NULL;
}
#include "dma_test.c"
int main(void) {
    TestProfile profile={&gpu,&mmu};
    ElishDdrLock lock={&client,enter,leave};
    ElishPlatformGrant g={.profile=&profile,.lock=lock,.sid=5,.bank=3,
        .reset_owner=&client,.reset_held=&client};
    ElishMmu1Binding b={&mmu,&client,&client,TRUE};
    ElishPtOwner pt={&client,&client,&client,&client,&client,&client,&client};
    ElishBoardClient c={{sizeof(INTERFACE),1,&client,pin,drop},validate,&g,&b,&pt,
        {&client,sendddr,readddr,lock},{&client,sendcfg,readcfg},FALSE,NULL};
    ElishProviderInit(&board,&dev,&gpu);
    ElishBoardInput r={0},other={0};
    GUID direct=1;
    assert(query(&r,&direct,sizeof r)==STATUS_NOT_SUPPORTED);
    assert(query(&r,&ElishBoardInputGuid,sizeof r)==STATUS_DEVICE_NOT_READY);
    b.pdo=&dev; assert(event(IRP_MN_START_DEVICE,&c)); b.pdo=&mmu;
    c.config.context=NULL; assert(event(IRP_MN_START_DEVICE,&c)); c.config.context=&client;
    c.ddr.lock.context=NULL; assert(event(IRP_MN_START_DEVICE,&c)); c.ddr.lock=lock;
    validateStatus=1; assert(event(IRP_MN_START_DEVICE,&c)==STATUS_DEVICE_NOT_READY); validateStatus=0;
    noWork=1; assert(event(IRP_MN_START_DEVICE,&c)==STATUS_INSUFFICIENT_RESOURCES); noWork=0;
    blocked=1; assert(event(IRP_MN_START_DEVICE,&c)==STATUS_DEVICE_BUSY); blocked=0;
    timeout=1; assert(event(IRP_MN_START_DEVICE,&c)==STATUS_DEVICE_BUSY); timeout=0;
    demand=1; assert(event(IRP_MN_START_DEVICE,&c)==STATUS_DEVICE_BUSY); demand=0;
    assert(!pins && !dev && !gpu && !mmu && !board.references);
    assert(!event(IRP_MN_START_DEVICE,&c));
    assert(query(&r,&ElishBoardInputGuid,sizeof r-1)==STATUS_NOT_SUPPORTED);
    assert(!query(&r,&ElishBoardInputGuid,sizeof r) && r.capabilities==1);
    transactions(r.resources);
    assert(!event(IRP_MN_STOP_DEVICE,NULL));
    assert(!enter(&client));
    assert(r.resources->service->submit(r.resources->service->context,3,TRUE)==ELISH_RPMH_BUSY);
    assert(configSubmits==2);
    leave(&client);
    assert(query(&other,&ElishBoardInputGuid,sizeof other)==STATUS_DEVICE_NOT_READY);
    ElishBoardClient swapped=c;
    assert(event(IRP_MN_START_DEVICE,&swapped)==STATUS_DEVICE_BUSY);
    issued=0; assert(event(IRP_MN_START_DEVICE,&c)==STATUS_DEVICE_BUSY); issued=2;
    assert(!event(IRP_MN_START_DEVICE,&c));
    assert(!query(&other,&ElishBoardInputGuid,sizeof other) && other.resources==r.resources);
    other.header.InterfaceDereference(other.header.Context);
    assert(!event(IRP_MN_SURPRISE_REMOVAL,NULL));
    assert(!event(IRP_MN_REMOVE_DEVICE,NULL) && !waiting);
    assert(event(IRP_MN_START_DEVICE,&c)==STATUS_INVALID_DEVICE_STATE);
    r.header.InterfaceDereference(r.header.Context);
    finish();
    puts("PASS provider: PnP rollback, MMU identity, APSS config, DDR bridge timeout/late ACK, STOP and deferred REMOVE");
    cfg=issued=0;
    ElishBoardClient scripted=c;
    scripted.ddr.submit=submit; scripted.ddr.read_ack=receipt;
    scripted.config.submit=cfgSubmit; scripted.config.read_ack=cfgRead;
    ElishProviderInit(&board,&dev,&gpu);
    assert(!event(IRP_MN_START_DEVICE,&scripted));
    assert(!query(&r,&ElishBoardInputGuid,sizeof r));
    dmaTests(r.resources,&scripted);
    r.header.InterfaceDereference(r.header.Context);
    assert(!event(IRP_MN_REMOVE_DEVICE,NULL));
    finish();
    for(int round=0;round<64;round++) {
        pthread_t threads[4];
        ElishProviderInit(&board,&dev,&gpu);
        assert(!event(IRP_MN_START_DEVICE,&c));
        assert(!pthread_barrier_init(&race,NULL,5));
        for(int i=0;i<4;i++) assert(!pthread_create(&threads[i],NULL,reader,NULL));
        pthread_barrier_wait(&race);
        assert(!event(IRP_MN_REMOVE_DEVICE,NULL));
        for(int i=0;i<4;i++) assert(!pthread_join(threads[i],NULL));
        assert(!pthread_barrier_destroy(&race));
        finish();
    }
    puts("PASS query vs REMOVE: 64 rounds x 4 threads x 200 queries");
}
