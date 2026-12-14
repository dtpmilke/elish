#pragma once
#include "a650_engine.h"
#include "elish_bw.h"

/* Local to the synchronous send/ACK loop. No borrowed packet is rewritten.
   Wire format reference: lgs3137/windows_oem_xiaomi_elish f3f69b6,
   Sources/elish-rgpu/gmu_hfi.c (performance, bandwidth, steps 5..7). */
typedef struct A650FivePackets {
    uint32_t perf[59], bw[160], core[2], start[1], vote[4];
    const uint32_t *data[5];
    size_t words[5];
} A650FivePackets;

static inline int a650_build_five(const A650HfiPlan *plan,A650FivePackets *out)
{
    if (!plan || !out || plan->profile!=A650_HFI_HOST_DDR_FIVE ||
        plan->elish_routes_confirmed!=1 || !plan->first_sequence ||
        plan->first_sequence>4090 || !plan->packet[0] || plan->words[0]!=59) return 0;
    for (unsigned i=1;i<6;++i) if (plan->packet[i] || plan->words[i]) return 0;

    /* Only the common off..525 MHz subset of our verified bin 1 table.
       Reject different corners, frequencies or ACD before sending anything. */
    static const uint32_t khz[]={0,305000,400000,441600,490000,525000};
    static const uint32_t votes[]={0,0x400202,0x800203,0x900304,0xc00305,0xe00406};
    const uint32_t *src=plan->packet[0];
    if ((src[0]&0xfffffu)!=0x3b04u || src[1]!=8 || src[2]!=2 ||
        src[51] || src[52] || src[53]!=0x400202u || src[54]!=200000u) return 0;
    for (unsigned i=0;i<6;++i)
        if (src[3+i*3]!=votes[i] || src[4+i*3]!=UINT32_MAX || src[5+i*3]!=khz[i]) return 0;

    /* Avoid the ambiguous sequence rollover between the two implementations. */
    uint32_t seq=plan->first_sequence;
    if (!ElishBuildHostDdrBandwidth(out->bw,160,seq+1,plan->elish_endpoint,
                                    plan->elish_wait_mask)) return 0;
    out->perf[0]=(seq<<20)|0x3b04u;
    out->perf[1]=6;
    out->perf[2]=2;
    for (unsigned i=3;i<59;++i)
        out->perf[i]=(i<21 || (i>=51 && i<55)) ? src[i] : 0;
    out->core[0]=((seq+2)<<20)|0x20eu;
    out->core[1]=0;
    out->start[0]=((seq+3)<<20)|0x10au;
    out->vote[0]=((seq+4)<<20)|0x41eu;
    out->vote[1]=1;
    out->vote[2]=1;
    out->vote[3]=0;
    out->data[0]=out->perf;  out->words[0]=59;
    out->data[1]=out->bw;    out->words[1]=160;
    out->data[2]=out->core;  out->words[2]=2;
    out->data[3]=out->start; out->words[3]=1;
    out->data[4]=out->vote;  out->words[4]=4;
    return 1;
}
