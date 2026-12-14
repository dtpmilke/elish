#include "ddr_owner.h"
#include <assert.h>
#include <stdio.h>
typedef struct {uint32_t r[2048];unsigned triggers,fin;} Mock;
static int take(void*v,uint64_t k,unsigned *i){(void)v;assert(k>0);*i=0;return 0;}
static int rd(void*v,unsigned n,uint32_t *out){Mock*m=v;*out=m->r[n/4];return 0;}
static int wr(void*v,unsigned n,uint32_t d){Mock*m=v;if(n==8){m->r[1]&=~d;return 0;}
    if(n==0x14 && d==0x1010000)++m->triggers; m->r[n/4]=d;return 0;}
static void order(void*v){(void)v;}
static void delay(void*v,unsigned d){(void)v;(void)d;}
static void fin(void*v,uint64_t key,unsigned i){Mock*m=v;assert(key && !i);++m->fin;}
static void ack(Mock*m){
    m->r[1]|=1;
    for(unsigned j=0;j<3;++j)m->r[(0x3c+20*j)/4]=0x10100;
}
int main(void) {
    const uint64_t gpu=1171875000;
    uint32_t v[3];
    ElishDdrClient g[]={ {ELISH_DDR_GPU,0,gpu} };
    assert(!elish_ddr_owner_values(g,1,0,v));
    assert(v[0]==0x600006c8&&v[1]==0x60000493&&v[2]==0x60000008);
    ElishDdrClient z[]={ {ELISH_DDR_GPU,0,0} };
    assert(!elish_ddr_owner_values(z,1,2,v)&&v[2]==0x60000002);
    ElishDdrOwner s={0}; Mock m={0};
    const ElishRpmhIo io={&m,take,rd,wr,order,delay,fin};
    ElishDdrClient peers[]={ {ELISH_DDR_GPU,0,0},{11,2700000,500000000},{12,4000000,100000000},{13,5000000,90000000} };
    assert(elish_ddr_owner_init(&s,&io,peers,4,2)==ELISH_RPMH_INVALID);
    assert(!elish_ddr_owner_init(&s,&io,peers,4,10));
    assert(elish_ddr_owner_set(&s,1,99,0,1)==ELISH_RPMH_INVALID && !m.triggers);
    assert(elish_ddr_owner_set(&s,1,ELISH_DDR_GPU,0,gpu)==ELISH_DDR_PENDING);
    assert(s.clients[0].peak==0 && m.triggers==1);
    assert(elish_ddr_owner_poll(&s,2)==ELISH_RPMH_TIMEOUT);
    assert(elish_ddr_owner_set(&s,2,12,0,1)==ELISH_RPMH_BUSY && m.triggers==1);
    ack(&m);
    assert(!elish_ddr_owner_poll(&s,2)&&s.clients[0].peak==gpu);
    assert(elish_ddr_owner_set(&s,1,ELISH_DDR_GPU,0,0)==ELISH_RPMH_INVALID);
    assert(elish_ddr_owner_set(&s,2,ELISH_DDR_GPU,0,0)==ELISH_DDR_PENDING);
    assert(!elish_ddr_owner_values(peers,4,2,v));
    assert(m.r[0x38/4]==v[0]&&m.r[0x4c/4]==v[1]&&m.r[0x60/4]==v[2]);
    assert(v[0]!=0x40000000&&v[1]!=0x40000000&&v[2]==0x6000000a);
    ack(&m);
    assert(!elish_ddr_owner_poll(&s,2)&&s.clients[0].peak==0&&s.clients[1].peak==500000000&&m.fin==2);
    assert(!elish_ddr_owner_set(&s,3,ELISH_DDR_GPU,0,0)&&m.triggers==2);
    puts("PASS: board DDR scaling, peer and foreign ACV retention, atomic ACK shadow, no overwrite or replay");
    return 0;
}
