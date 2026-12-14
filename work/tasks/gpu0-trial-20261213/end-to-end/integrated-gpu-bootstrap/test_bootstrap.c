#include "gpu_bootstrap.h"
#include <assert.h>
#include <stdio.h>
typedef struct {
    ElishDdrOwner ddr;
    uint32_t r[2048];
    unsigned taken, trigger, ack, quiesced, runtime, releases;
} Plant;
static int claim(void *p,uint64_t key,unsigned*i){(void)p;assert(key);*i=0;return 0;}
static int readr(void*p,unsigned n,uint32_t*v){Plant*m=p;*v=m->r[n/4];return 0;}
static int wr(void*p,unsigned n,uint32_t v){
    Plant*m=p;
    if(n==8){m->r[1]&=~v;return 0;}
    if(n==0x14 && v==0x1010000) {
      ++m->trigger;
      if(m->ack){m->r[1]|=1;for(unsigned j=0;j<3;++j)m->r[(0x3c+20*j)/4]=0x10100;}
    }
    m->r[n/4]=v;return 0;
}
static void order(void*p){(void)p;}
static void delay(void*p,unsigned n){(void)p;(void)n;}
static void done(void*p,uint64_t k,unsigned n){(void)p;assert(k && !n);}
static int take(void*p,uint64_t key,ElishPowerStage n){
    Plant*m=p;assert(key==41&&n!=ELISH_PWR_BOOT_BUS);
    if(n>=ELISH_PWR_DMA)assert(m->ddr.clients[0].peak==1171875000);
    m->taken|=1u<<n;return 0;
}
static int release(void*p,uint64_t key,ElishPowerStage n){
    Plant*m=p;assert(key==41&&n!=ELISH_PWR_BOOT_BUS);
    if(n<=ELISH_PWR_CLOCKS)assert(!m->ddr.clients[0].peak&&!m->ddr.armed);
    if(n>=ELISH_PWR_DMA)assert(m->quiesced);
    m->taken&=~(1u<<n);++m->releases;return 0;
}
static int stop(void*p,uint64_t key){Plant*m=p;assert(key==41);m->quiesced=1;return 0;}
static int runvote(void*p,uint64_t key){Plant*m=p;assert(key==41);return m->runtime?0:69;}
static void init(Plant *m){
    const ElishDdrClient v[]={ {ELISH_DDR_GPU,0,0},{61,2700000,500000000} };
    const ElishRpmhIo io={m,claim,readr,wr,order,delay,done};
    assert(!elish_ddr_owner_init(&m->ddr,&io,v,2,8));
}
int main(void){
    Plant m={0};ElishGpuBootstrap g={0};init(&m);
    const ElishPowerOps o={&m,take,stop,release};
    assert(elish_gpu_bootstrap_begin(&g,&m.ddr,&o,runvote,41,1171875000)==ELISH_RPMH_TIMEOUT);
    assert(m.trigger==1&&m.releases==0&&m.taken==7&&m.ddr.armed);
    assert(elish_gpu_bootstrap_map(&g)==ELISH_PWR_BUSY);
    assert(elish_gpu_bootstrap_stop(&g)==ELISH_RPMH_TIMEOUT&&m.trigger==1&&m.releases==0);
    m.r[1]|=1;for(unsigned j=0;j<3;++j)m.r[(0x3c+20*j)/4]=0x10100;
    m.ack=1;
    assert(!elish_gpu_bootstrap_stop(&g)&&m.trigger==2&&m.ddr.clients[1].peak==500000000&&!m.taken);
    assert(!elish_gpu_bootstrap_begin(&g,&m.ddr,&o,runvote,41,1171875000));
    assert(!elish_gpu_bootstrap_map(&g)&&!elish_gpu_bootstrap_cm3(&g)&&!elish_gpu_bootstrap_after_hfi(&g));
    assert(elish_gpu_bootstrap_handoff(&g)==69&&m.trigger==3&&m.ddr.clients[0].peak==1171875000);
    m.runtime=1;
    assert(!elish_gpu_bootstrap_handoff(&g)&&m.trigger==4&&!m.ddr.clients[0].peak);
    assert(!elish_gpu_bootstrap_stop(&g)&&m.trigger==4&&m.quiesced&&!m.taken);
    puts("PASS: DDR ACK before DMA, late ACK protects power, runtime vote before handoff and peer survives stop");
    return 0;
}
