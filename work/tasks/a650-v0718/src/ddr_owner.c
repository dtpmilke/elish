#include "ddr_owner.h"
#define MAX_DEMAND UINT64_C(1000000000000)
#define MAX_FIELD 0x3fffu
#define APPS_ACV 8u
static int valid(ElishDdrClient v) {
    return v.id && v.average<=MAX_DEMAND && v.peak<=MAX_DEMAND;
}
static uint64_t div_hold(uint64_t x,uint64_t d) {
    return x && x<d ? 1 : x/d;
}
static uint32_t cmd(uint64_t x,uint64_t y) {
    if(x>MAX_FIELD)x=MAX_FIELD;
    if(y>MAX_FIELD)y=MAX_FIELD;
    return 0x40000000u | ((x||y)?0x20000000u:0) | (uint32_t)(x<<14) | (uint32_t)y;
}
static int scaled(uint64_t sum,uint64_t peak,uint32_t other,uint32_t out[3]) {
    /* SM8250 captured nodes: EBI width=4/4 ports; LLCC width=16/4
       ports. AOP: MC0 width=16/2.7M; SH0 width=64/4M. */
    if(!out || other>MAX_FIELD || (other&APPS_ACV))return ELISH_RPMH_INVALID;
    out[0]=cmd(div_hold(sum,2700000),div_hold(peak*4,2700000));
    out[1]=cmd(div_hold(sum,4000000),div_hold(peak*4,4000000));
    out[2]=cmd(0,other|((sum||peak)?APPS_ACV:0));
    return 0;
}
static int validate(const ElishDdrClient *v,size_t n,uint64_t *sum,uint64_t *peak) {
    if(!v || !n || n>ELISH_DDR_MAX)return ELISH_RPMH_INVALID;
    *sum=*peak=0;
    for(size_t i=0;i<n;++i) {
        if(!valid(v[i]))return ELISH_RPMH_INVALID;
        for(size_t j=0;j<i;++j)if(v[j].id==v[i].id)return ELISH_RPMH_INVALID;
        *sum+=v[i].average;
        if(*peak<v[i].peak)*peak=v[i].peak;
    }
    return 0;
}
int elish_ddr_owner_values(const ElishDdrClient *v,size_t n,uint32_t other,uint32_t out[3]) {
    uint64_t sum,peak;
    int r=validate(v,n,&sum,&peak);
    if(r)return r;
    return scaled(sum,peak,other,out);
}
int elish_ddr_owner_init(ElishDdrOwner *s,const ElishRpmhIo *io,const ElishDdrClient *v,size_t n,uint32_t acv) {
    uint64_t sum,peak;
    if(!s || !io || !io->claim || !io->read || !io->write || !io->finish || !io->order ||
       !io->delay_us || acv>MAX_FIELD || validate(v,n,&sum,&peak))return ELISH_RPMH_INVALID;
    if(s->enabled || s->armed || s->transaction.token)return ELISH_RPMH_BUSY;
    unsigned found=0;
    for(size_t i=0;i<n;++i) found|=(v[i].id==ELISH_DDR_GPU);
    if(!found || ((sum||peak)!=0)!=((acv&APPS_ACV)!=0))return ELISH_RPMH_INVALID;
    for(size_t i=0;i<n;++i) s->clients[i]=v[i];
    s->count=n; s->acv_other=acv&~APPS_ACV; s->io=*io;
    s->enabled=1;
    return 0;
}
int elish_ddr_owner_set(ElishDdrOwner *s,uint64_t key,uint32_t id,uint64_t average,uint64_t peak) {
    const ElishDdrClient req={id,average,peak};
    if(!s || !s->enabled || !valid(req) || !key || key<=s->last_token)return ELISH_RPMH_INVALID;
    if(s->armed || s->transaction.token)return ELISH_RPMH_BUSY;
    uint64_t sum=0, high=0;
    size_t change=s->count;
    for(size_t i=0;i<s->count;++i) {
        ElishDdrClient v=s->clients[i];
        if(v.id==id) {v=req;change=i;}
        sum+=v.average;
        if(high<v.peak)high=v.peak;
    }
    if(change==s->count)return ELISH_RPMH_INVALID;
    if(s->clients[change].average==average && s->clients[change].peak==peak) {
        s->last_token=key;
        if(id==ELISH_DDR_GPU)s->gpu_confirmed=key;
        return 0;
    }
    uint32_t v[3];
    if(scaled(sum,high,s->acv_other,v))return ELISH_RPMH_INVALID;
    s->last_token=key;
    s->pending=req;s->changed=change;s->armed=1;
    const int r=elish_rpmh_ddr_start(&s->transaction,&s->io,key,v);
    if(r && !s->transaction.token) s->armed=0;
    return r?r:ELISH_DDR_PENDING;
}
int elish_ddr_owner_poll(ElishDdrOwner *s,unsigned polls) {
    if(!s || !s->enabled || !s->armed)return ELISH_RPMH_INVALID;
    const int r=elish_rpmh_ddr_poll(&s->transaction,polls);
    if(r)return r; /* Keep shadow and transaction on any ambiguous failure. */
    s->clients[s->changed]=s->pending;
    if(s->pending.id==ELISH_DDR_GPU)s->gpu_confirmed=s->last_token;
    s->armed=0;
    return 0;
}
