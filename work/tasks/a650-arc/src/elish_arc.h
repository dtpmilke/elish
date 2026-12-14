#pragma once
#include "a650_icb_db.h"
#include "a650_engine.h"

/* Windows six-message ordering with blocking votes on each side of START.
   In the fixed host DDR mode, the GMU has only the off row (index zero).
   Do not pass archived scaling indices or the 0xff sentinel through. */
static inline int ElishHostVotesValid(const A650HfiPlan *plan)
{
    /* Word 1 counts GX triples, word 2 counts CX pairs. Both profiles
       require an off row and an operating point for each rail. */
    if (!plan || !plan->packet[1] || plan->words[1]!=59 ||
        plan->packet[1][1]<2 || plan->packet[1][1]>16 ||
        plan->packet[1][2]<2 || plan->packet[1][2]>4) return 0;
    for (unsigned i=3;i<=5;i+=2) {
        const uint32_t *vote=plan->packet[i];
        if (!vote || plan->words[i]!=4 || vote[1]!=1 || !vote[2] ||
            vote[2]>=plan->packet[1][1] || vote[3]!=0) return 0;
    }
    return 1;
}

static inline int ElishBin1Commands(A650HfiPlan *plan,uint32_t perf[59],
                                    uint32_t control[4][4])
{
    if (plan->first_sequence>0xfffu || plan->profile!=A650_HFI_HOST_DDR_BIN1) return 0;
    for (unsigned i=0;i<6;++i) if (plan->packet[i] || plan->words[i]) return 0;
    const uint32_t ids[4]={14,30,10,30};
    perf[0]=(((plan->first_sequence+1u)&0xfffu)<<20)|0x3b04u;
    plan->packet[1]=perf;
    plan->words[1]=59;
    for (unsigned i=0;i<4;++i) {
        uint32_t seq=(plan->first_sequence+i+2u)&0xfffu;
        uint32_t vote=i&1u;
        uint32_t count=vote ? 4u : 2u;
        control[i][0]=(seq<<20)|(count<<8)|ids[i];
        control[i][1]=vote;
        control[i][2]=vote; /* GX index 1 = 305 MHz */
        control[i][3]=0;
        plan->packet[i+2]=control[i];
        plan->words[i+2]=count;
    }
    return 1;
}

/* SM8250, elish speed bin 1 only. Values are RPMh corners, not microvolts.
   Check the level tables against the pinned CMD DB before using any index.
   The second ARC section holds minimums (.mol), not level arrays. */
static inline int ElishArcTables(const uint8_t *db,size_t size,const uint8_t *tables[3])
{
    static const uint8_t ids[3][8]={"gfx.lvl","cx.lvl","mx.lvl"};
    static const uint32_t addresses[]={0x30050,0x30000,0x30010};
    static const uint16_t levels[3][16]={
        {0,48,64,128,144,192,224,256,320,384,416},
        {0,16,64,128,192,256,320,384,416},
        {0,16,128,192,224,256,320,384,416}};
    if (!a650_icb_validate_elish(db,size)) return 0;
    const uint8_t *h=db+8;
    if (a650_db_le(h,2)!=3 || a650_db_le(h+2,2)!=0 || a650_db_le(h+4,2)!=528 ||
        a650_db_le(h+6,2)!=22 || a650_db_le(h+8,2)!=4096 ||
        size<A650_DB_HEADER+848u) return 0;
    unsigned found=0;
    for (unsigned i=0;i<22;++i) {
        const uint8_t *entry=db+A650_DB_HEADER+i*A650_DB_ENTRY;
        static const uint8_t alternate[8]={'g','m','x','c','.','l','v','l'};
        if (a650_db_equal(entry,alternate)) return 0;
        for (unsigned k=0;k<3;++k) {
            int match=a650_db_equal(entry,ids[k]);
            if (match!=(a650_db_le(entry+16,4)==addresses[k])) return 0;
            if (!match) continue;
            uint32_t offset=a650_db_le(entry+22,2);
            if ((found&(1u<<k)) || a650_db_le(entry+20,2)!=32 || offset>320-32) return 0;
            const uint8_t *row=db+A650_DB_HEADER+528+offset;
            for (unsigned n=0;n<16;++n)
                if (a650_db_le(row+2*n,2)!=levels[k][n]) return 0;
            tables[k]=row;
            found|=1u<<k;
        }
    }
    return found==7;
}

static inline uint32_t ElishArcVote(const uint8_t *primary,const uint8_t *mx,unsigned level)
{
    /* Caller validated both arrays and all requests fit in the tables. */
    unsigned p=0,m=0;
    while (p<16 && a650_db_le(primary+2*p,2)<level) ++p;
    if (p==16) return UINT32_MAX;
    uint32_t selected=a650_db_le(primary+2*p,2);
    while (m<16 && a650_db_le(mx+2*m,2)<selected) ++m;
    if (m==16) return UINT32_MAX;
    return (selected<<16)|(m<<8)|p;
}

static inline int ElishBuildBin1Perf(uint32_t *out,size_t words,uint32_t sequence,
                                     const uint8_t *db,size_t size)
{
    static const uint32_t khz[]={0,305000,400000,441600,490000,525000,587000,670000};
    static const uint16_t corners[]={0,64,128,144,192,224,256,320};
    const uint8_t *arc[3]={0};
    if (!out || words!=59 || sequence>0xfff || !ElishArcTables(db,size,arc)) return 0;
    uint32_t packet[59]={0};
    packet[0]=(sequence<<20)|0x3b04u;
    packet[1]=8;
    packet[2]=2;
    for (unsigned i=0;i<8;++i) {
        uint32_t vote=ElishArcVote(arc[0],arc[2],corners[i]);
        if (vote==UINT32_MAX) return 0;
        packet[3+i*3]=vote;
        packet[4+i*3]=UINT32_MAX;
        packet[5+i*3]=khz[i];
    }
    /* GMU off plus the SM8250 200 MHz MIN_SVS point. */
    packet[53]=ElishArcVote(arc[1],arc[2],48);
    if (packet[53]==UINT32_MAX) return 0;
    packet[54]=200000;
    for (unsigned i=0;i<59;++i) out[i]=packet[i];
    return 1;
}
