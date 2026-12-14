#include "rpmh_boot.h"
#include <assert.h>
#include <stdio.h>
typedef struct {uint32_t r[2048]; unsigned stores,triggers,claim,done,bad,wrong; } Mock;
enum {IDX=1, BASE=IDX*672, BIT=1u<<IDX};
static int claim(void*p,uint64_t t,unsigned*i) {
    Mock*m=p;assert(t==17); if(!m->claim)return -1; *i=m->wrong?2:IDX;return 0;
}
static int readr(void*p,unsigned k,uint32_t*v) { Mock*m=p;*v=m->r[k/4];return 0; }
static int writer(void*p,unsigned k,uint32_t v) {
    Mock*m=p;
    assert(k==8 || (k>=BASE && k<BASE+0x70));
    ++m->stores;
    if(k==8){assert(v==BIT);m->r[1]&=~v;return 0;}
    if(k==BASE+0x14 && v==0x1010000){++m->triggers;if(m->bad)return 1;}
    m->r[k/4]=v;return 0;
}
static void order(void*p){(void)p;}
static void delay(void*p,unsigned us){(void)p;assert(us==1||us==10);}
static void done(void*p,uint64_t t,unsigned n){Mock*m=p;assert(t==17&&(n==IDX||n==2));++m->done;}
int main(void) {
    Mock m={0};
    ElishRpmhTx s={0};
    const ElishRpmhIo io={&m,claim,readr,writer,order,delay,done};
    uint32_t v[]={0x600006ef,0x600004ae,0x60000008};
    assert(elish_rpmh_ddr_start(&s,&io,17,v)==ELISH_RPMH_BUSY && !m.stores);
    m.claim=1;m.wrong=1;
    assert(elish_rpmh_ddr_start(&s,&io,17,v)==ELISH_RPMH_INVALID && !m.stores && m.done==1);
    m.wrong=0; m.r[1]=BIT;
    assert(elish_rpmh_ddr_start(&s,&io,17,v)==ELISH_RPMH_BUSY && !m.stores && m.done==2);
    m.r[1]=0x20;
    v[2]=0xffffffff;
    assert(elish_rpmh_ddr_start(&s,&io,17,v)==ELISH_RPMH_INVALID && !m.stores);
    v[2]=0x60000008;
    assert(!elish_rpmh_ddr_start(&s,&io,17,v));
    assert(m.r[(BASE+0x34)/4]==0x50000 && m.r[(BASE+0x48)/4]==0x50004 && m.r[(BASE+0x5c)/4]==0x5007c);
    assert(m.r[(BASE+0x38)/4]==v[0] && m.r[(BASE+0x4c)/4]==v[1] && m.r[(BASE+0x60)/4]==v[2]);
    assert(elish_rpmh_ddr_poll(&s,4)==ELISH_RPMH_TIMEOUT && m.triggers==1 && m.done==2);
    assert(elish_rpmh_ddr_start(&s,&io,17,v)==ELISH_RPMH_BUSY && m.triggers==1);
    m.r[1]|=BIT;
    assert(elish_rpmh_ddr_poll(&s,1)==ELISH_RPMH_IO && m.done==2);
    for(unsigned j=0;j<3;++j) m.r[(BASE+0x3c+20*j)/4]=0x10100;
    assert(!elish_rpmh_ddr_poll(&s,1) && m.r[1]==0x20 && m.done==3);
    m.bad=1;
    assert(elish_rpmh_ddr_start(&s,&io,17,v)==ELISH_RPMH_IO && m.triggers==2);
    assert(elish_rpmh_ddr_start(&s,&io,17,v)==ELISH_RPMH_BUSY && m.triggers==2);
    assert(elish_rpmh_ddr_poll(&s,1)==ELISH_RPMH_TIMEOUT && m.done==3);
    puts("PASS: authorization, busy/stale IRQ, exact DDR addresses, late ACK, partial ACK, ambiguous trigger, no replay, peer IRQ preserved");
    return 0;
}

