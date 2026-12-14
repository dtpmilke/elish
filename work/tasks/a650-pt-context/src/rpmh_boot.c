#include "rpmh_boot.h"
enum { IRQ_STATUS=4,IRQ_CLEAR=8,WAIT=0x10,CTL=0x14,CMD_EN=0x1c,MSG=0x30,
       ADDR=0x34,DATA=0x38,STAT=0x3c,TCS_STRIDE=672,CMD_STRIDE=20,
       AMC_ENABLE=0x10000,AMC_TRIGGER=0x1000000,COMPLETE=0x10100 };
static const uint32_t resource[3]={0x50000,0x50004,0x5007c};
static const uint32_t config_route[2]={0x500a4,0x50074};
static int rd(ElishRpmhTx *s,unsigned offset,uint32_t *v) {
    return s->io.read(s->io.context,offset,v) || *v==UINT32_MAX;
}
static int wr(ElishRpmhTx *s,unsigned offset,uint32_t v) {
    return s->io.write(s->io.context,offset,v);
}
static int verify_store(ElishRpmhTx *s,unsigned offset,uint32_t v) {
    uint32_t got=0;
    s->io.order(s->io.context);
    for(unsigned i=0;i<50;++i) {
        if(rd(s,offset,&got)) return 1;
        if(got==v) return 0;
        s->io.delay_us(s->io.context,1);
    }
    return 1;
}
static int sync(ElishRpmhTx *s,unsigned offset,uint32_t v) {
    return wr(s,offset,v) || verify_store(s,offset,v);
}
static void finish(ElishRpmhTx *s) {
    s->io.finish(s->io.context,s->token,s->index);
    s->token=0;
    s->state=ELISH_RPMH_IDLE;
}
static int valid(uint32_t v) {
    return !(v&0x90000000u) && (v&0x40000000u) &&
           ((v&0x20000000u)!=0)==((v&0x0fffffffu)!=0);
}
static int start_route(ElishRpmhTx *s,const ElishRpmhIo *io,uint64_t token,const uint32_t *v,
                       const uint32_t *addresses,unsigned n) {
    if(!s || !io || !token || !v || !io->claim || !io->write || !io->read ||
       !io->delay_us || !io->order || !io->finish) return ELISH_RPMH_INVALID;
    if(s->token || s->state!=ELISH_RPMH_IDLE) return ELISH_RPMH_BUSY;
    uint32_t value[3]={0};
    if(n!=2 && n!=3)return ELISH_RPMH_INVALID;
    for(unsigned j=0;j<n;++j) {
        value[j]=v[j];
        if(!valid(value[j]))return ELISH_RPMH_INVALID;
    }
    const uint32_t mask=(1u<<n)-1;
    s->incomplete_mask=0;
    s->io=*io;
    unsigned index=2;
    if(io->claim(io->context,token,&index)) return ELISH_RPMH_BUSY;
    s->commands=n;
    s->token=token; s->index=index; s->state=ELISH_RPMH_HELD;
    if(index>=2) { finish(s); return ELISH_RPMH_INVALID; }
    const unsigned off=index*TCS_STRIDE;
    const uint32_t bit=1u<<index;
    uint32_t ctl=0, irq=0, enable=0, wait=0;
    if(rd(s,IRQ_STATUS,&irq)||rd(s,off+CTL,&ctl)||rd(s,off+CMD_EN,&enable)||
       rd(s,off+WAIT,&wait)) { finish(s); return ELISH_RPMH_IO; }
    if((irq&bit) || ctl || enable || wait) {finish(s);return ELISH_RPMH_BUSY;}
    /* After the first attempted store only an owning recovery is allowed.
       Do not clear and reuse an in-flight or ambiguously armed TCS. */
    s->state=n==2 ? ELISH_RPMH_CFG_PRETRIGGER : ELISH_RPMH_DIRTY;
    for(unsigned j=0;j<n;++j) {
        const unsigned k=off+j*CMD_STRIDE;
        if(wr(s,k+MSG,0x10108u)||wr(s,k+ADDR,addresses[j])||wr(s,k+DATA,value[j]))
            return ELISH_RPMH_IO;
    }
    if(sync(s,off+WAIT,mask)||sync(s,off+CMD_EN,mask)||sync(s,off+CTL,AMC_ENABLE))
        return ELISH_RPMH_IO;
    s->state=ELISH_RPMH_PENDING;
    if(wr(s,off+CTL,AMC_ENABLE|AMC_TRIGGER))return ELISH_RPMH_IO;
    s->io.order(s->io.context);
    return 0; /* Submission only. Poll completion before boot. */
}
/* Exclusive owner, before ANY trigger attempt. Never acknowledge an IRQ here. */
int elish_rpmh_cfg_cancel_unsubmitted(ElishRpmhTx *s) {
    if(!s || !s->token || s->commands!=2 || s->index>=2 ||
       s->state!=ELISH_RPMH_CFG_PRETRIGGER)return ELISH_RPMH_INVALID;
    const unsigned off=s->index*TCS_STRIDE,bit=1u<<s->index;
    uint32_t ctl=0,irq=0,wait=0,en=0;
    s->io.order(s->io.context);
    if(rd(s,IRQ_STATUS,&irq)||(irq&bit)||rd(s,off+CTL,&ctl)||(ctl && ctl!=AMC_ENABLE)||
       rd(s,off+WAIT,&wait)||(wait&~3u)||rd(s,off+CMD_EN,&en)||(en&~3u)||
       sync(s,off+CTL,0)||sync(s,off+CMD_EN,0)||sync(s,off+WAIT,0)||
       rd(s,IRQ_STATUS,&irq)||(irq&bit))return ELISH_RPMH_IO;
    finish(s);
    return ELISH_RPMH_OK;
}
int elish_rpmh_ddr_start(ElishRpmhTx *s,const ElishRpmhIo *io,uint64_t token,const uint32_t v[3]) {
    return start_route(s,io,token,v,resource,3);
}
int elish_rpmh_cfg_start(ElishRpmhTx *s,const ElishRpmhIo *io,uint64_t token,const uint32_t v[2]) {
    return start_route(s,io,token,v,config_route,2);
}
/* Only entered after the owned IRQ and all selected command completions.
   Keep the reservation across read errors. Never replay a successful
   store, especially W1C. A failed write still needs owner recovery. */
static int cleanup_after_ack(ElishRpmhTx *s) {
    const unsigned off=s->index*TCS_STRIDE;
    const uint32_t bit=1u<<s->index;
    static const unsigned offsets[]={CTL,CTL,CMD_EN,WAIT};
    static const uint32_t values[]={AMC_ENABLE,0,0,0};
    while(s->state!=ELISH_RPMH_VERIFY_IRQ) {
        unsigned step=0;
        if(s->state!=ELISH_RPMH_PENDING) {
            unsigned prev=s->state-ELISH_RPMH_VERIFY_TRIGGER_OFF;
            if(prev>=4 || verify_store(s,off+offsets[prev],values[prev]))return ELISH_RPMH_IO;
            step=prev+1;
        }
        s->state=ELISH_RPMH_DIRTY;
        if(step==4) {
            if(wr(s,IRQ_CLEAR,bit))return ELISH_RPMH_IO;
            s->state=ELISH_RPMH_VERIFY_IRQ;
        } else {
            if(wr(s,off+offsets[step],values[step]))return ELISH_RPMH_IO;
            s->state=ELISH_RPMH_VERIFY_TRIGGER_OFF+step;
        }
    }
    uint32_t irq=0;
    s->io.order(s->io.context);
    if(rd(s,IRQ_STATUS,&irq)||(irq&bit))return ELISH_RPMH_IO;
    finish(s);
    return ELISH_RPMH_OK;
}
static int poll_route(ElishRpmhTx *s,unsigned polls,unsigned n) {
    if(!s || !polls || polls>1000) return ELISH_RPMH_INVALID;
    if(!s->token || s->index>=2) return ELISH_RPMH_BUSY;
    if(s->commands!=n)return ELISH_RPMH_INVALID;
    s->incomplete_mask=0;
    if(s->state>=ELISH_RPMH_VERIFY_TRIGGER_OFF && s->state<=ELISH_RPMH_VERIFY_IRQ)
        return cleanup_after_ack(s);
    if(s->state!=ELISH_RPMH_PENDING)return ELISH_RPMH_BUSY;
    const unsigned off=s->index*TCS_STRIDE;
    const uint32_t bit=1u<<s->index;
    for(unsigned i=0;i<polls;++i) {
        uint32_t irq=0;
        if(rd(s,IRQ_STATUS,&irq))return ELISH_RPMH_IO;
        if(irq&bit) {
            unsigned missing=0;
            for(unsigned j=0;j<n;++j) {
                uint32_t v=0;
                if(rd(s,off+STAT+j*CMD_STRIDE,&v))return ELISH_RPMH_IO;
                /* The offline profile has no interpretation for extra status
                   bits, even when both completion bits are also present. */
                if(v & ~(uint32_t)COMPLETE)return ELISH_RPMH_IO;
                if(v!=COMPLETE)missing |= 1u<<j;
            }
            if(!missing)return cleanup_after_ack(s);
            /* A visible IRQ can precede the last command status. Spend
               only the remaining samples, always rechecking ownership
               and all selected words. Never carry bits across samples. */
            if(i+1==polls) {
                s->incomplete_mask=missing;
                return ELISH_RPMH_IO;
            }
        }
        s->io.delay_us(s->io.context,10);
    }
    return ELISH_RPMH_TIMEOUT;
}
int elish_rpmh_ddr_poll(ElishRpmhTx *s,unsigned polls) {return poll_route(s,polls,3);}
int elish_rpmh_cfg_poll(ElishRpmhTx *s,unsigned polls) {return poll_route(s,polls,2);}

