#include "elish_gpu_icb_lease.h"

static int IsVote(uint32_t v)
{
    return !(v&0x90000000u) && (v&0x40000000u) &&
           ((v&0x20000000u)!=0)==((v&0x0fffffffu)!=0);
}
static int Parse(const uint32_t *p,size_t n,unsigned row,ElishIcbVote *v)
{
    if (!p || n!=160 || row==0 || row>10 || (p[0]&0xfffffu)!=0xa003u ||
        p[1]!=11 || p[2]!=2 || p[3]!=3 || p[4]>3 || p[5]!=1) return 0;
    if (p[6]!=0x500a4u || p[7]!=0x50074u || p[24]!=0x50000u ||
        p[25]!=0x50004u || p[26]!=0x5007cu) return 0;
    for (unsigned i=0;i<8;++i) {
        uint32_t w=p[32+8*row+i];
        if (i<3 ? !IsVote(w) : w!=0) return 0;
        if (i<4 && p[8+i]) return 0;
        if (i<5 && p[27+i]) return 0;
    }
    if (p[18]!=0x60000001u || p[19]!=0x60000001u) return 0;
    for (unsigned i=20;i<24;++i) if (p[i]) return 0;
    /* VCD order: MC0 0, SH0 1, SN11 3, CN0 5, ACV 11. */
    const unsigned ids[]={24,25,6,7,26};
    const unsigned values[]={32+8*row,33+8*row,18,19,34+8*row};
    for (unsigned i=0;i<5;++i) v[i]=(ElishIcbVote){p[ids[i]],p[values[i]]};
    if (!(v[0].payload&0x20000000u) || !(v[1].payload&0x20000000u))
        return 0; /* no boot mapping with zero DDR or LLCC bandwidth */
    return 1;
}
static int Retire(ElishIcb *s)
{
    s->phase=ELISH_ICB_RELEASING;
    const int r=s->owner.retire(s->owner.context,s->lease);
    s->retire_error=r;
    if (r) {
        s->phase=ELISH_ICB_RECOVERY;
        return r;
    }
    s->lease=0;
    s->phase=ELISH_ICB_IDLE;
    return 0;
}
int elish_gpu_icb_acquire(ElishIcb *s,const ElishIcbOwner *o,uint64_t lease,
                         const uint32_t *p,size_t n,unsigned row)
{
    if (!s || !o || !lease || !o->authorize || !o->submit || !o->retire)
        return ELISH_ICB_INVALID;
    if (s->phase!=ELISH_ICB_IDLE || s->lease) return ELISH_ICB_BUSY;
    ElishIcbVote votes[5];
    if (!Parse(p,n,row,votes)) return ELISH_ICB_INVALID;
    s->owner=*o;
    s->submit_error=s->retire_error=0;
    s->phase=ELISH_ICB_APPLYING;
    const int a=o->authorize(o->context,lease);
    if (a) {
        s->phase=ELISH_ICB_IDLE;
        return a; /* Authorization performed no hardware operation. */
    }
    s->lease=lease;
    const int r=o->submit(o->context,lease,votes,5);
    if (r) {
        s->submit_error=r;
        Retire(s);
    } else s->phase=ELISH_ICB_ACTIVE;
    return r;
}
int elish_gpu_icb_release(ElishIcb *s)
{
    if (!s) return ELISH_ICB_INVALID;
    if (s->phase==ELISH_ICB_IDLE) return 0;
    if (s->phase!=ELISH_ICB_ACTIVE && s->phase!=ELISH_ICB_RECOVERY)
        return ELISH_ICB_BUSY;
    return Retire(s);
}
