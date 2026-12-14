#include "elish_board_provider.h"
#include <stdio.h>
#define STATUS_IO_TIMEOUT (-23)
#define STATUS_IO_DEVICE_ERROR (-24)
#define ElishPowerRequestCount 3
#define A650_SMMU_START_RETAINED (-7)
#define PAGE_SIZE 4096
#define ELISH_RING_BYTES PAGE_SIZE
#define ELISH_BOOT_DMA_BYTES (2*PAGE_SIZE)
#define A650_APERTURE_BASE (64*PAGE_SIZE)
#define A650_APERTURE_SIZE (4*PAGE_SIZE)

typedef struct {
    ElishConfigService service;
    struct { void *owner; int (*begin)(void *,int,uint64_t *,uint32_t *);
        void (*finish)(void *,uint64_t,int); } votes;
    ElishDdrOwner *ledger;
    const void *gpu_claim;
    ElishRpmhIo io;
    ElishRpmhTx tx;
    uint64_t last;
    void *cx;
    BOOLEAN requested,active;
} ElishBoardSource;
typedef struct { void *physical_object,*adl; } ElishBootDma;
typedef struct Dma {
    void *adapter;
    int (*allocate_boot)(const struct Dma *,ElishBootDma *);
    void (*release_boot)(const struct Dma *,ElishBootDma *);
} ElishA650DmaOps;
typedef struct {
    void *context,*adapter;
    ElishDdrOwner *ddr;
    uint64_t peak_bps;
    int (*bind)(void *,void *,uint64_t,uint64_t,void **);
    int (*unbind)(void *,void *,uint64_t,void *);
} ElishGpuBinding;
typedef struct {
    ElishA650DmaOps ops;
    ElishBootDma dma;
    ElishGpuBinding binding;
    uint64_t pending_vote,boot_receipt,bound_va;
    void *token;
    BOOLEAN ready;
} ElishGpuMemory;
typedef struct {
    int ready,held;
    struct { int count; } domain;
    ElishGpuMemory *gpu;
    ElishBoardSource *source;
    int mmu;
} ElishPoweredDomain;
static BOOLEAN ElishMmuBusReady(const ElishPoweredDomain *);
#include "consumer.inc"
static BOOLEAN ElishMmuBusReady(const ElishPoweredDomain *s) {
    return s->mmu && ConfigStillActive(s->source);
}
static int allocated,bound,mode,tag;
static unsigned mask;
static uint64_t configId,ddrId,ddrPeak;
static int submissions,configWrites;
static int cfgSubmit(void *ctx,uint64_t key,BOOLEAN on) {
    (void)ctx;
    configWrites++; configId=key; mask=on ? (mode==1 ? 1u : 3u) : 0;
    return 0;
}
static int cfgRead(void *ctx,unsigned polls,uint64_t *key,unsigned *value) {
    (void)ctx; (void)polls; *key=configId; *value=mask; return 0;
}
static int submit(void *ctx,uint64_t key,uint64_t peak) {
    (void)ctx;
    submissions++; ddrId=key; ddrPeak=peak;
    return ELISH_RPMH_TIMEOUT;
}
static int receipt(void *ctx,unsigned polls,uint64_t *key,uint64_t *peak) {
    (void)ctx; (void)polls;
    *key=ddrId; *peak=ddrPeak;
    return mode==2 && ddrPeak ? ELISH_RPMH_TIMEOUT : 0;
}
static int alloc(const ElishA650DmaOps *ops,ElishBootDma *d) {
    (void)ops;
    assert(!allocated && ddrPeak && mask==3);
    allocated=1; d->physical_object=d->adl=&tag;
    if(mode==4) mask=1;
    return 0;
}
static void releaseDma(const ElishA650DmaOps *ops,ElishBootDma *d) {
    (void)ops; assert(!bound && allocated && ddrPeak); allocated=0; d->physical_object=NULL;
}
static int bind(void *ctx,void *adl,uint64_t va,uint64_t len,void **token) {
    (void)ctx; (void)va; (void)len;
    assert(adl==&tag && allocated && !bound);
    *token=&tag; bound=1;
    if(mode==5) ddrPeak++;
    return 0;
}
static int unbind(void *ctx,void *adl,uint64_t va,void *token) {
    (void)ctx; (void)adl; (void)va;
    assert(bound && token==&tag); bound=0; return 0;
}
void dmaTests(const ElishBoardResources *r,ElishBoardClient *client) {
    /* This test invokes the platform simulator through its own callbacks.
       The published tables themselves never change. */
    assert(client->ddr.submit==submit);
    ElishDdrOwner *ledger=r->ledger;
    ElishBoardSource source={.ledger=ledger,.service=*r->service,.cx=&tag};
    for(int i=0;i<=5;i++) {
        mode=i;
        ElishDdrBridge bridge={0};
        ElishDdrService service={0};
        ElishDdrOwner local={0};
        assert(!ledger->lock.enter(ledger->lock.context));
        assert(!elish_ddr_open_locked(&bridge,ledger,&service));
        assert(!elish_ddr_service_init(&local,&service,&ledger->lock));
        ledger->lock.leave(ledger->lock.context);
        ElishGpuMemory memory={0};
        ElishPoweredDomain power={1,ElishPowerRequestCount,{0},NULL,&source,i!=3};
        ElishA650DmaOps ops={&tag,alloc,releaseDma};
        ElishGpuBinding gpu={&tag,&tag,&local,800,bind,unbind};
        int before=submissions;
        int rc=SetConfig(&source,TRUE);
        if (i==1) {
            assert(rc==STATUS_IO_TIMEOUT && !ConfigStillActive(&source));
            mask=3; /* late ACK, drained during STOP */
        } else {
            assert(!rc);
            rc=ElishStartGpuMemory(&power,&memory,&ops,&gpu,PAGE_SIZE,2*PAGE_SIZE);
            assert(rc==(i ? A650_SMMU_START_RETAINED : 0));
            assert(allocated==(i==0 || i==4 || i==5) && bound==(i==0 || i==5));
            assert(memory.ready==(i==0));
            assert(submissions==before+1);
            if(i==2) assert(ElishStopGpuMemory(&power)!=0 && submissions==before+1);
            mode=0; mask=3; ddrPeak=800;
            assert(!ElishStopGpuMemory(&power) && submissions==before+2);
        }
        assert(!SetConfig(&source,FALSE));
        assert(!ledger->lock.enter(ledger->lock.context));
        assert(!elish_ddr_close_locked(&bridge));
        ledger->lock.leave(ledger->lock.context);
        assert(!allocated && !bound && !ddrPeak && !mask && configWrites==2*(i+1));
    }
    puts("PASS consumer: 6 DMA paths including partial config, late DDR, MMU offline, lost ACK after allocate/bind");
}
