#include "elish_gpu_icb_lease.h"
#include <assert.h>
#include <stdio.h>

typedef struct {unsigned calls, active, peer, retires; int fail_submit,fail_retire; } Bus;
static int auth(void *p,uint64_t lease) { (void)p;return lease==19?0:31; }
static int submit(void *p,uint64_t lease,const ElishIcbVote *v,size_t n) {
    Bus *b=p;
    assert(lease==19 && n==5 && !b->active);
    const uint32_t expected[]={0x50000,0x50004,0x500a4,0x50074,0x5007c};
    for(size_t i=0;i<n;++i) assert(v[i].address==expected[i]);
    ++b->calls;
    b->active=1;
    return b->fail_submit?32:0;
}
static int retire(void *p,uint64_t lease) {
    Bus *b=p;
    assert(lease==19 && b->peer==7);
    ++b->retires;
    if(b->fail_retire)return 33;
    b->active=0;
    return 0;
}
int main(void) {
    uint32_t p[160]; FILE *f=fopen("expected-archive.bin","rb");
    assert(f && fread(p,sizeof(p),1,f)==1 && fgetc(f)==EOF);
    fclose(f);
    Bus b={0}; b.peer=7;
    const ElishIcbOwner own={&b,auth,submit,retire};
    ElishIcb s={0};
    unsigned row=1;
    for(;row<11;++row)
        if ((p[32+row*8]&0x20000000u) && (p[33+row*8]&0x20000000u)) break;
    assert(row<11);
    assert(elish_gpu_icb_acquire(&s,&own,19,p,160,0)==ELISH_ICB_INVALID);
    p[8]=0x50088; /* reject the PCIe vote before reaching the owner */
    assert(elish_gpu_icb_acquire(&s,&own,19,p,160,row)==ELISH_ICB_INVALID);
    p[8]=0;
    assert(elish_gpu_icb_acquire(&s,&own,20,p,160,row)==31 && !b.calls);
    assert(!elish_gpu_icb_acquire(&s,&own,19,p,160,row) && b.active && b.peer==7);
    assert(elish_gpu_icb_acquire(&s,&own,19,p,160,row)==ELISH_ICB_BUSY);
    assert(!elish_gpu_icb_release(&s) && !b.active && b.peer==7);
    b.fail_submit=b.fail_retire=1;
    assert(elish_gpu_icb_acquire(&s,&own,19,p,160,row)==32);
    assert(s.phase==ELISH_ICB_RECOVERY && s.lease==19 && s.retire_error==33);
    assert(elish_gpu_icb_acquire(&s,&own,19,p,160,row)==ELISH_ICB_BUSY);
    b.fail_retire=0;
    assert(!elish_gpu_icb_release(&s) && !b.active && b.peer==7);
    assert(!elish_gpu_icb_release(&s) && b.calls==2 && b.retires==3);
    puts("PASS: real reduced packet, scope rejects PCIe, peer bandwidth retained, partial recovery");
    return 0;
}
