#include "gpu_power_bridge.h"
#include <assert.h>
#include <stdio.h>

typedef struct {
    unsigned taken, bus, submits, retires, quiesced, peer;
    int fail_submit, fail_retire, fail_quiesce;
} Mock;
static int grant(void *v,uint64_t key,ElishPowerStage stage) {
    Mock *m=v;
    assert(key==59 && stage!=ELISH_PWR_BOOT_BUS);
    if(stage>=ELISH_PWR_DMA) assert(m->bus);
    m->taken|=1u<<stage;
    return 0;
}
static int revoke(void *v,uint64_t key,ElishPowerStage stage) {
    Mock *m=v;
    assert(key==59 && stage!=ELISH_PWR_BOOT_BUS && m->peer==19);
    if(stage<=ELISH_PWR_CLOCKS) assert(!m->bus);
    if(stage>=ELISH_PWR_DMA) assert(m->bus && m->quiesced);
    m->taken&=~(1u<<stage);
    return 0;
}
static int stop_dma(void *v,uint64_t key) {
    Mock *m=v;
    assert(key==59 && m->bus && (m->taken&(1u<<ELISH_PWR_DMA)));
    if(m->fail_quiesce) return 3;
    m->quiesced=1;
    return 0;
}
static int auth(void *v,uint64_t key) {
    Mock *m=v;
    assert(key==59 && m->taken==7 && !m->bus);
    return 0;
}
static int submit(void *v,uint64_t key,const ElishIcbVote *votes,size_t count) {
    Mock *m=v;
    const uint32_t want[]={0x50000,0x50004,0x500a4,0x50074,0x5007c};
    assert(key==59 && count==5);
    for(size_t i=0;i<count;++i) assert(votes[i].address==want[i]);
    m->bus=1; ++m->submits;
    return m->fail_submit?4:0;
}
static int retire(void *v,uint64_t key) {
    Mock *m=v;
    assert(key==59 && m->peer==19 && m->taken==7);
    ++m->retires;
    if(m->fail_retire) return 5;
    m->bus=0;
    return 0;
}
int main(void) {
    uint32_t p[160]; FILE *f=fopen("expected-archive.bin","rb");
    assert(f && fread(p,sizeof(p),1,f)==1 && fgetc(f)==EOF);
    fclose(f);
    unsigned row=1;
    for(;row<11;++row)
        if ((p[32+row*8]&0x20000000u) && (p[33+row*8]&0x20000000u)) break;
    assert(row<11);
    Mock m={0}; m.peer=19;
    ElishGpuPower s={0};
    const ElishPowerOps d={&m,grant,stop_dma,revoke};
    const ElishIcbOwner b={&m,auth,submit,retire};
    assert(elish_gpu_power_begin(&s,&d,&b,59,p,160,0)==ELISH_PWR_INVALID && !m.taken);
    p[8]=0x50088;
    assert(elish_gpu_power_begin(&s,&d,&b,59,p,160,row)==ELISH_ICB_INVALID);
    assert(!m.taken && !m.submits && s.power.phase==ELISH_PWR_IDLE);
    p[8]=0;
    assert(!elish_gpu_power_begin(&s,&d,&b,59,p,160,row));
    assert(elish_gpu_power_hfi_ready(&s)==ELISH_PWR_BUSY);
    assert(!elish_gpu_power_map(&s) && !elish_gpu_power_cm3(&s) && !elish_gpu_power_hfi_ready(&s));
    m.fail_quiesce=1;
    assert(elish_gpu_power_stop(&s)==3 && m.retires==0 && m.bus);
    m.fail_quiesce=0; m.fail_retire=1;
    assert(elish_gpu_power_stop(&s)==5 && m.quiesced && m.taken==7 && m.bus);
    assert(elish_gpu_power_begin(&s,&d,&b,59,p,160,row)==ELISH_PWR_BUSY);
    m.fail_retire=0;
    assert(!elish_gpu_power_stop(&s) && !m.bus && !m.taken && m.peer==19);
    m.fail_submit=m.fail_retire=1;
    assert(elish_gpu_power_begin(&s,&d,&b,59,p,160,row)==4);
    assert(m.bus && m.taken==7 && m.submits==2 && s.power.phase==ELISH_PWR_RECOVERY);
    assert(elish_gpu_power_map(&s)==ELISH_PWR_BUSY && elish_gpu_power_cm3(&s)==ELISH_PWR_BUSY);
    m.fail_retire=0;
    assert(!elish_gpu_power_stop(&s) && !m.bus && !m.taken && m.peer==19);
    assert(!elish_gpu_power_stop(&s));
    puts("PASS: reject PCIe; vote before DMA; quiesce before retire; unresolved vote retains rails; shared peer preserved");
    return 0;
}
