/* Offline failure-injection probes against unchanged v0.7. No device access.
   Each case begins at an assumed ready engine. No power/firmware emulation. */
#include <stdio.h>
#include <stdlib.h>
#ifdef CHECK_CANDIDATE
#include "src/a650_engine.c"
#else
#include "../a650-v07/src/a650_engine.c"
#endif
#define EXPECT(e) do { if (!(e)) { fprintf(stderr, "Changed result at line %d: %s\n", __LINE__, #e); exit(1); } } while (0)

typedef struct Fixture {
    A650RenderQueue q;
    A650Engine engine;
    uint32_t hw[A650_HW_RING_WORDS], status, fence, mask, rptr, wptr, posts;
} Fixture;

static uint32_t rd(void *ctx, uint32_t reg) {
    Fixture *f = ctx;
    if (reg == A650_RBBM_INT_STATUS) return f->status;
    if (reg == A650_CP_RB_RPTR) return f->rptr;
    abort();
}
static void wr(void *ctx, uint32_t reg, uint32_t val) {
    Fixture *f = ctx;
    if (reg == A650_RBBM_INT_CLEAR) f->status &= ~val;
    else if (reg == A650_RBBM_INT_MASK) f->mask = val;
    else if (reg == A650_CP_RB_WPTR) { f->wptr = val; f->posts++; }
    else abort();
}
static uint32_t gmu(void *ctx, A650GmuRegister reg) {
    (void)ctx;
    EXPECT(reg == A650_GMU_AHB_FENCE_STATUS);
    return 0;
}
static uint32_t fence(void *ctx) { return ((Fixture *)ctx)->fence; }
static int ok(void *ctx) { (void)ctx; return 0; }
static int mapper(void *ctx, const A650Map *m) { (void)m; return ok(ctx); }
static int unmapper(void *ctx, const A650Map *m, uint64_t dummy) {
    (void)dummy; return mapper(ctx,m);
}
static A650RenderResult add(Fixture *f, unsigned i) {
    A650Map m = {.va=A650_APERTURE_BASE + i*4096u, .bytes=4096, .logical=1,
                 .logical_base=0x80000000u+i*4096u};
    return a650_render_map(&f->q,&m);
}
static void init(Fixture *f) {
    memset(f,0,sizeof(*f));
    A650Engine *e=&f->engine;
    e->stage=A650_ENGINE_SQE;
    e->ring_programmed=1;
    e->port=(A650HardwarePort){.context=f,.ring_cpu=f->hw,.ring_va=0x220000000ULL,
        .fence_va=0x220008000ULL,.map=mapper,.unmap=unmapper,.read_reg=rd,
        .write_reg=wr,.read_gmu=gmu,.read_fence=fence,.publish_ring=ok};
    A650RenderBackend ops={e,engine_map,engine_unmap,engine_kick,engine_completed,
                          ok,engine_enable_irq,engine_disable_irq,engine_interrupt};
    EXPECT(a650_render_open(&f->q,&ops)==A650_RENDER_OK);
    ops.enable_irq(e);
    EXPECT(add(f,0)==A650_RENDER_OK);
}
static void first(Fixture *f) {
    init(f);
    EXPECT(a650_render_submit(&f->q,A650_APERTURE_BASE,24,71)==A650_RENDER_OK);
    EXPECT(f->posts==1 && f->hw[1]==0 && f->hw[2]==1 && f->hw[8]==1);
}
static A650IrqResult fire(Fixture *f, uint32_t status) {
    uint32_t id=0;
    f->status |= status;
    A650IrqResult r=engine_interrupt(&f->engine,&id);
    if (r==A650_IRQ_COMPLETE || r==A650_IRQ_FAULT) EXPECT(id==71);
    return r;
}
int main(void) {
    Fixture f;
    uint32_t id=0;
    const uint32_t ts=1u<<20;
    const uint32_t signals[]={1u<<1,1u<<23,1u<<24,1u<<25};
    first(&f);
    printf("IB low=%08x high=%08x IRQ mask=%08x\n",f.hw[1],f.hw[2],f.mask);
    for (size_t i=0;i<4;i++) {
        first(&f);
        EXPECT(!(f.mask & signals[i]) && fire(&f,signals[i])==A650_IRQ_NONE);
        f.fence=1;
        EXPECT(fire(&f,ts)==A650_IRQ_COMPLETE && f.status==signals[i]);
        printf("signal %08x ignored alone; signal + timestamp reports completion; raw left %08x\n",
               signals[i],f.status);
    }
    first(&f); f.fence=1;
    EXPECT(fire(&f,ts | (1u<<9))==A650_IRQ_FAULT);
    puts("control: CP_HW_ERROR + timestamp reports fault");
    first(&f);
    EXPECT(fire(&f,UINT32_MAX)==A650_IRQ_FAULT && !f.mask);
    EXPECT(f.status==(UINT32_MAX ^ A650_IRQ_MASK));
    puts("all-ones status read: interpreted as CP fault; writes INT_CLEAR and masks IRQ");
    first(&f); f.rptr=f.wptr;
    EXPECT(fire(&f,ts)==A650_IRQ_ACK && !f.status);
    f.fence=1;
    for (unsigned i=0;i<1000;i++)
        EXPECT(a650_render_poll(&f.q,&id)==A650_RENDER_OK && id==0);
    EXPECT(a650_render_submit(&f.q,A650_APERTURE_BASE,24,72)==A650_RENDER_BUSY);
    EXPECT(fire(&f,ts)==A650_IRQ_COMPLETE);
    EXPECT(a650_render_poll(&f.q,&id)==A650_RENDER_OK && id==71);
    puts("late writeback after IRQ: 1000 polls stale; submit busy; second IRQ retires");
    first(&f); f.fence=1;
    EXPECT(fire(&f,ts)==A650_IRQ_COMPLETE);
    EXPECT(a650_render_submit(&f.q,A650_APERTURE_BASE,24,72)==A650_RENDER_BACKEND_ERROR && f.posts==1);
    f.rptr=f.wptr;
    EXPECT(a650_render_submit(&f.q,A650_APERTURE_BASE,24,72)==A650_RENDER_OK && f.posts==2);
    puts("RPTR lag: next submit backend error; identical call succeeds after RPTR catches up");
    first(&f);
    f.rptr=f.wptr; f.fence=1;
    EXPECT(fire(&f,ts)==A650_IRQ_COMPLETE);
    EXPECT(a650_render_poll(&f.q,&id)==A650_RENDER_OK && id==71);
    EXPECT(fire(&f,1u<<9)==A650_IRQ_ACK && !f.mask);
    EXPECT(a650_render_poll(&f.q,&id)==A650_RENDER_OK && id==71);
    EXPECT(a650_render_submit(&f.q,A650_APERTURE_BASE,24,72)==A650_RENDER_BACKEND_ERROR);
    puts("idle CP error: ACK only, fence query OK, next submit backend error");
    init(&f);
    for (unsigned i=1;i<16;i++) EXPECT(add(&f,i)==A650_RENDER_OK);
    EXPECT(add(&f,16)==A650_RENDER_NO_SPACE);
    EXPECT(a650_render_submit(&f.q,A650_APERTURE_BASE+4096-16,32,71)==A650_RENDER_INVALID);
    EXPECT(!f.posts);
    puts("16 separate page mappings fill table at 64 KiB; 32-byte IB spanning two adjacent maps rejected");
    return 0;
}
