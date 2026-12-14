#include "gpu_power_bridge.h"
static int take(void *p,uint64_t key,ElishPowerStage stage)
{
    ElishGpuPower *s=p;
    if(stage==ELISH_PWR_BOOT_BUS)
        return elish_gpu_icb_acquire(&s->bus,&s->interconnect,key,s->packet,160,s->row);
    if (stage>=ELISH_PWR_DMA && (s->bus.phase!=ELISH_ICB_ACTIVE || s->bus.lease!=key))
        return ELISH_PWR_INVALID;
    return s->device.acquire(s->device.ctx,key,stage);
}
static int drop(void *p,uint64_t key,ElishPowerStage stage)
{
    ElishGpuPower *s=p;
    if(stage==ELISH_PWR_BOOT_BUS) {
        if(s->bus.lease && s->bus.lease!=key) return ELISH_PWR_INVALID;
        return elish_gpu_icb_release(&s->bus);
    }
    return s->device.release(s->device.ctx,key,stage);
}
static int quiesce(void *p,uint64_t key)
{
    ElishGpuPower *s=p;
    return s->device.quiesce(s->device.ctx,key);
}
int elish_gpu_power_begin(ElishGpuPower *s,const ElishPowerOps *d,
                          const ElishIcbOwner *b,uint64_t key,const uint32_t *p,size_t n,unsigned row)
{
    if(!s || !d || !b || !key || !p || n!=160 || row<1 || row>10 ||
       !d->acquire || !d->release || !d->quiesce || !b->authorize || !b->submit || !b->retire)
        return ELISH_PWR_INVALID;
    if(s->power.phase!=ELISH_PWR_IDLE || s->power.pending || s->power.lease ||
       s->bus.phase!=ELISH_ICB_IDLE || s->bus.lease) return ELISH_PWR_BUSY;
    s->device=*d;
    s->interconnect=*b;
    for(size_t i=0;i<n;++i) s->packet[i]=p[i];
    s->row=row;
    const ElishPowerOps own={s,take,quiesce,drop};
    return elish_power_begin(&s->power,&own,key);
}
int elish_gpu_power_map(ElishGpuPower *s) { return s?elish_power_map(&s->power):ELISH_PWR_INVALID; }
int elish_gpu_power_cm3(ElishGpuPower *s) { return s?elish_power_start_cm3(&s->power):ELISH_PWR_INVALID; }
int elish_gpu_power_hfi_ready(ElishGpuPower *s) { return s?elish_power_hold_gx_after_hfi(&s->power):ELISH_PWR_INVALID; }
int elish_gpu_power_stop(ElishGpuPower *s) { return s?elish_power_stop(&s->power):ELISH_PWR_INVALID; }
