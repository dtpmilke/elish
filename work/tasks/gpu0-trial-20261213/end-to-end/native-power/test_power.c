#include "elish_power_seq.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef struct {
    ElishPowerSeq *seq;
    unsigned actual, ordinal, release_calls, quiesce_calls;
    int fail_on, fail_release, block_dma;
} Mock;
static int take(void *ctx,uint64_t lease,ElishPowerStage n) {
    Mock *m=ctx;
    assert(lease==71 && (unsigned)n==m->ordinal++);
    assert(m->actual==(1u<<n)-1);
    assert(elish_power_stop(m->seq)==ELISH_PWR_BUSY);
    m->actual|=1u<<n; /* inject failure after ownership changed */
    return (int)n==m->fail_on ? 91 : 0; /* positive unresolved result fails */
}
static int idle(void *ctx,uint64_t lease) {
    Mock *m=ctx;
    assert(lease==71 && (m->actual&(1u<<ELISH_PWR_CM3)));
    ++m->quiesce_calls;
    return m->block_dma ? 92 : 0;
}
static int drop(void *ctx,uint64_t lease,ElishPowerStage n) {
    Mock *m=ctx;
    assert(lease==71 && m->actual==(1u<<(n+1))-1);
    ++m->release_calls;
    if ((int)n==m->fail_release) return 93;
    m->actual &= ~(1u<<n);
    return 0;
}
static ElishPowerOps init(Mock *m, ElishPowerSeq *seq) {
    *m=(Mock){0}; *seq=(ElishPowerSeq){0}; m->seq=seq;
    m->fail_on=m->fail_release=-1;
    return (ElishPowerOps){m,take,idle,drop};
}
int main(void) {
    Mock m; ElishPowerSeq seq;
    ElishPowerOps ops=init(&m,&seq);
    assert(elish_power_hold_gx_after_hfi(&seq)==ELISH_PWR_BUSY);
    assert(elish_power_prepare(&seq,&ops,0)==ELISH_PWR_INVALID && !m.ordinal);
    ops=init(&m,&seq); assert(!elish_power_begin(&seq,&ops,71) && m.actual==15);
    assert(elish_power_start_cm3(&seq)==ELISH_PWR_BUSY && m.actual==15);
    assert(!elish_power_map(&seq) && m.actual==31);
    assert(elish_power_hold_gx_after_hfi(&seq)==ELISH_PWR_BUSY && m.actual==31);
    assert(!elish_power_start_cm3(&seq) && m.actual==63);
    assert(!elish_power_stop(&seq) && !m.actual);
    for (int n=0;n<ELISH_PWR_COUNT;++n) {
        ops=init(&m,&seq); m.fail_on=n;
        int ret=elish_power_prepare(&seq,&ops,71);
        if(n==ELISH_PWR_GX) {
            assert(!ret && seq.phase==ELISH_PWR_PREPARED);
            ret=elish_power_hold_gx_after_hfi(&seq);
        }
        assert(ret==91 && seq.first_error==91 && !seq.cleanup_error);
        assert(!m.actual && !seq.pending && !seq.lease);
        assert(m.release_calls==(unsigned)n+1);
        assert(m.quiesce_calls==(unsigned)(n>=ELISH_PWR_CM3));
    }
    ops=init(&m,&seq); assert(!elish_power_begin(&seq,&ops,71) && m.actual==15);
    assert(elish_power_start_cm3(&seq)==ELISH_PWR_BUSY && m.actual==15);
    assert(!elish_power_map(&seq) && m.actual==31);
    assert(elish_power_hold_gx_after_hfi(&seq)==ELISH_PWR_BUSY && m.actual==31);
    assert(!elish_power_start_cm3(&seq) && m.actual==63);
    assert(!elish_power_stop(&seq) && !m.actual);
    for (int n=0;n<ELISH_PWR_COUNT;++n) {
        ops=init(&m,&seq);
        assert(!elish_power_prepare(&seq,&ops,71));
        assert(m.actual==63 && elish_power_prepare(&seq,&ops,71)==ELISH_PWR_BUSY);
        assert(!elish_power_hold_gx_after_hfi(&seq));
        assert(elish_power_hold_gx_after_hfi(&seq)==ELISH_PWR_BUSY);
        m.fail_release=n;
        assert(elish_power_stop(&seq)==93 && seq.phase==ELISH_PWR_RECOVERY);
        assert(seq.pending==(unsigned)n+1 && m.actual==(1u<<(n+1))-1);
        assert(elish_power_prepare(&seq,&ops,71)==ELISH_PWR_BUSY);
        m.fail_release=-1;
        assert(!elish_power_stop(&seq) && !m.actual && m.quiesce_calls==1);
        assert(!elish_power_stop(&seq) && m.release_calls==ELISH_PWR_COUNT+1);
    }
    ops=init(&m,&seq); m.fail_on=ELISH_PWR_CM3; m.block_dma=1;
    assert(elish_power_prepare(&seq,&ops,71)==91 && seq.cleanup_error==92);
    assert(m.actual==63 && !m.release_calls && seq.phase==ELISH_PWR_RECOVERY);
    assert(elish_power_stop(&seq)==92 && !m.release_calls);
    m.block_dma=0;
    assert(!elish_power_stop(&seq) && !m.actual && m.quiesce_calls==3);
    puts("PASS: 7 partial acquisitions, 7 release failures/retries, quiescence failure and no duplicate GX vote.");
    return 0;
}


