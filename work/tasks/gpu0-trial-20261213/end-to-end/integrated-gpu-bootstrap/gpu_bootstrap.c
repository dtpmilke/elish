#include "gpu_bootstrap.h"
#define DDR_POLLS 200u
static int flush_ddr(ElishGpuBootstrap *g) {
    if(!g->ddr->armed)return 0;
    if(g->ddr->pending.id!=ELISH_DDR_GPU)return ELISH_PWR_BUSY;
    return elish_ddr_owner_poll(g->ddr,DDR_POLLS);
}
static int set_gpu(ElishGpuBootstrap *g,uint64_t bps) {
    if(g->ddr->last_token==UINT64_MAX)return ELISH_PWR_INVALID;
    const int r=elish_ddr_owner_set(g->ddr,g->ddr->last_token+1,
                                   ELISH_DDR_GPU,0,bps);
    return r==ELISH_DDR_PENDING?flush_ddr(g):r;
}
static int drop_boot(ElishGpuBootstrap *g) {
    if(!g->own_boot_vote)return 0;
    int r=flush_ddr(g);
    if(r)return r; /* Unknown completion: keep CX / clocks without replay. */
    r=set_gpu(g,0);
    if(!r)g->own_boot_vote=0;
    return r;
}
static int request(void *ctx,uint64_t key,ElishPowerStage stage) {
    ElishGpuBootstrap *g=ctx;
    if(stage==ELISH_PWR_BOOT_BUS) {
        if(g->ddr->armed)return ELISH_PWR_BUSY;
        g->own_boot_vote=1;
        return set_gpu(g,g->peak_bps);
    }
    if(stage>=ELISH_PWR_DMA && (!g->own_boot_vote || g->ddr->armed))return ELISH_PWR_BUSY;
    return g->device.acquire(g->device.ctx,key,stage);
}
static int release(void *ctx,uint64_t key,ElishPowerStage stage) {
    ElishGpuBootstrap *g=ctx;
    if(stage==ELISH_PWR_BOOT_BUS)return drop_boot(g);
    return g->device.release(g->device.ctx,key,stage);
}
static int quiesce(void *ctx,uint64_t key) {
    ElishGpuBootstrap *g=ctx;
    return g->device.quiesce(g->device.ctx,key);
}
int elish_gpu_bootstrap_begin(ElishGpuBootstrap *g,ElishDdrOwner *ddr,const ElishPowerOps *hw,
                             int (*runtime)(void *,uint64_t),uint64_t lease,uint64_t peak) {
    if(!g||!ddr||!hw||!hw->acquire||!hw->release||!hw->quiesce||!runtime||!peak||!lease)
        return ELISH_PWR_INVALID;
    if(g->power.phase!=ELISH_PWR_IDLE||g->power.pending||g->power.lease||g->own_boot_vote||
       ddr->armed||!ddr->enabled||!ddr->count||ddr->count>ELISH_DDR_MAX)return ELISH_PWR_BUSY;
    unsigned found=0;
    for(size_t i=0;i<ddr->count;++i)if(ddr->clients[i].id==ELISH_DDR_GPU) {
        if(ddr->clients[i].average||ddr->clients[i].peak)return ELISH_PWR_BUSY;
        found=1;
    }
    if(!found)return ELISH_PWR_INVALID;
    g->device=*hw;g->ddr=ddr;g->peak_bps=peak;g->runtime_vote_confirmed=runtime;g->transferred=0;
    const ElishPowerOps ops={g,request,quiesce,release};
    return elish_power_begin(&g->power,&ops,lease);
}
int elish_gpu_bootstrap_map(ElishGpuBootstrap *g) {return g?elish_power_map(&g->power):ELISH_PWR_INVALID;}
int elish_gpu_bootstrap_cm3(ElishGpuBootstrap *g) {return g?elish_power_start_cm3(&g->power):ELISH_PWR_INVALID;}
int elish_gpu_bootstrap_after_hfi(ElishGpuBootstrap *g) {
    return g?elish_power_hold_gx_after_hfi(&g->power):ELISH_PWR_INVALID;
}
int elish_gpu_bootstrap_handoff(ElishGpuBootstrap *g) {
    if(!g||g->power.phase!=ELISH_PWR_GPU)return ELISH_PWR_INVALID;
    if(g->transferred)return 0;
    const int r=g->runtime_vote_confirmed(g->device.ctx,g->power.lease);
    if(r)return r;
    const int s=drop_boot(g);
    if(!s)g->transferred=1;
    return s;
}
int elish_gpu_bootstrap_stop(ElishGpuBootstrap *g) {
    return g?elish_power_stop(&g->power):ELISH_PWR_INVALID;
}
