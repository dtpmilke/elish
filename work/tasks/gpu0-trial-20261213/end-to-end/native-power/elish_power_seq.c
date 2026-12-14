#include "elish_power_seq.h"

static int drain(ElishPowerSeq *s)
{
    if (s->pending>ELISH_PWR_CM3 && !s->quiesced) {
        int r=s->ops.quiesce(s->ops.ctx,s->lease);
        if (r) {
            s->cleanup_error=r;
            s->phase=ELISH_PWR_RECOVERY;
            return r; /* Retain DMA, clocks and rails until safe. */
        }
        s->quiesced=1;
    }
    while (s->pending) {
        ElishPowerStage stage=(ElishPowerStage)(s->pending-1);
        int r=s->ops.release(s->ops.ctx,s->lease,stage);
        if (r) {
            s->cleanup_error=r;
            s->phase=ELISH_PWR_RECOVERY;
            return r; /* Never release a dependency below a failed release. */
        }
        --s->pending;
    }
    s->lease=0;
    s->cleanup_error=0;
    s->phase=ELISH_PWR_IDLE;
    return 0;
}
static int pull(ElishPowerSeq *s, ElishPowerStage stage)
{
    /* Journal the attempt before handing the lease to the backend. A
     * timeout may have happened after an effect, so include that stage. */
    s->pending=(unsigned)stage+1;
    int r=s->ops.acquire(s->ops.ctx,s->lease,stage);
    if (r) {
        s->first_error=r;
        drain(s);
    }
    return r;
}
int elish_power_begin(ElishPowerSeq *s, const ElishPowerOps *o, uint64_t lease)
{
    if (!s || !o || !lease || !o->acquire || !o->release || !o->quiesce)
        return ELISH_PWR_INVALID;
    if (s->phase!=ELISH_PWR_IDLE || s->pending || s->lease) return ELISH_PWR_BUSY;
    s->ops=*o;
    s->lease=lease;
    s->phase=ELISH_PWR_CHANGING;
    s->first_error=s->cleanup_error=0;
    s->quiesced=0;
    for (unsigned i=ELISH_PWR_OWNER;i<=ELISH_PWR_BOOT_BUS;++i) {
        int r=pull(s,(ElishPowerStage)i);
        if (r) return r;
    }
    s->phase=ELISH_PWR_HOST_READY;
    return 0;
}
static int advance(ElishPowerSeq *s,unsigned from,ElishPowerStage step,unsigned to)
{
    if (!s) return ELISH_PWR_INVALID;
    if (s->phase!=from || s->pending!=(unsigned)step) return ELISH_PWR_BUSY;
    s->phase=ELISH_PWR_CHANGING;
    int r=pull(s,step);
    if (!r) s->phase=to;
    return r;
}
int elish_power_map(ElishPowerSeq *s)
{
    return advance(s,ELISH_PWR_HOST_READY,ELISH_PWR_DMA,ELISH_PWR_MAPPED);
}
int elish_power_start_cm3(ElishPowerSeq *s)
{
    return advance(s,ELISH_PWR_MAPPED,ELISH_PWR_CM3,ELISH_PWR_PREPARED);
}
int elish_power_prepare(ElishPowerSeq *s,const ElishPowerOps *o,uint64_t lease)
{
    int r=elish_power_begin(s,o,lease);
    if (!r) r=elish_power_map(s);
    if (!r) r=elish_power_start_cm3(s);
    return r;
}
int elish_power_hold_gx_after_hfi(ElishPowerSeq *s)
{
    if (!s) return ELISH_PWR_INVALID;
    if (s->phase!=ELISH_PWR_PREPARED || s->pending!=ELISH_PWR_CM3+1)
        return ELISH_PWR_BUSY;
    s->phase=ELISH_PWR_CHANGING;
    int r=pull(s,ELISH_PWR_GX);
    if (!r) s->phase=ELISH_PWR_GPU;
    return r;
}
int elish_power_stop(ElishPowerSeq *s)
{
    if (!s) return ELISH_PWR_INVALID;
    if (s->phase==ELISH_PWR_IDLE) return 0;
    if (s->phase==ELISH_PWR_CHANGING) return ELISH_PWR_BUSY;
    s->phase=ELISH_PWR_CHANGING;
    return drain(s);
}

