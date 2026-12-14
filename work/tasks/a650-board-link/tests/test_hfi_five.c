#include "a650_hfi_five.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

int main(void)
{
    uint32_t perf[59]={0x3b04,8,2,0,UINT32_MAX,0,
        0x400202,UINT32_MAX,305000,0x800203,UINT32_MAX,400000,
        0x900304,UINT32_MAX,441600,0xc00305,UINT32_MAX,490000,
        0xe00406,UINT32_MAX,525000,0x1000507,UINT32_MAX,587000,
        0x1400608,UINT32_MAX,670000};
    perf[53]=0x400202;
    perf[54]=200000;
    uint32_t saved[59];
    memcpy(saved,perf,sizeof saved);
    A650HfiPlan plan={0};
    plan.profile=A650_HFI_HOST_DDR_FIVE;
    plan.elish_endpoint=ELISH_QNS_CNOC;
    plan.elish_routes_confirmed=plan.elish_wait_mask=1;
    plan.packet[0]=perf;
    plan.words[0]=59;
    A650FivePackets tx;
    for (unsigned n=0;n<=4096;++n) {
        plan.first_sequence=n;
        memset(&tx,0xcc,sizeof tx);
        assert(a650_build_five(&plan,&tx)==(n>=1 && n<=4090));
        if (!n || n>4090) continue;
        const unsigned ids[]={4,3,14,10,30}, lens[]={59,160,2,1,4};
        for (unsigned i=0;i<5;++i) {
            assert(tx.words[i]==lens[i]);
            assert(tx.data[i][0]==(((n+i)<<20)|(lens[i]<<8)|ids[i]));
        }
        assert(tx.perf[1]==6 && tx.perf[2]==2 && tx.perf[20]==525000);
        for (unsigned i=21;i<51;++i) assert(!tx.perf[i]);
        assert(tx.perf[54]==200000 && tx.bw[1]==1 && tx.bw[6]==0x500a4);
        assert(!tx.core[1] && tx.vote[1]==1 && tx.vote[2]==1 && !tx.vote[3]);
    }
    assert(!memcmp(saved,perf,sizeof saved));
    plan.first_sequence=1;
    for (unsigned i=1;i<6;++i) {
        plan.packet[i]=perf;
        assert(!a650_build_five(&plan,&tx));
        plan.packet[i]=NULL;
    }
    for (unsigned i=1;i<=54;++i) {
        if (i>=21 && i<51) continue;
        perf[i]^=1;
        assert(!a650_build_five(&plan,&tx));
        perf[i]^=1;
    }
    plan.elish_routes_confirmed=0;
    assert(!a650_build_five(&plan,&tx));
    plan.elish_routes_confirmed=1;
    plan.elish_endpoint=ELISH_GPUSS_CFG;
    assert(!a650_build_five(&plan,&tx));
    plan.elish_endpoint=ELISH_QNS_CNOC;
    plan.elish_wait_mask=0;
    assert(!a650_build_five(&plan,&tx));
    puts("PASS five HFI wire format, sequence bounds, immutable bin 1 and fail-closed routes");
    return 0;
}
