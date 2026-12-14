/* Exercise the lower-stack code against RAM and the same WDDM mocks. */
#include "../src/elish_platform_owner.h"
#include "../src/elish_board_source.h"
#include "../src/elish_arc.h"
static ElishBoardSource sourceGpu;
static ElishBoardSource serviceBoard;
static ElishBoardSource *answerSource=&sourceGpu;
static unsigned remoteMask,remoteFault,remoteSends;
static uint64_t remoteKey,servicePeak;
static int SubmitConfigRequest(PVOID ctx,uint64_t key,BOOLEAN enable)
{
    if (ctx!=&hw || !ledger_locked || key!=remoteKey+1 || votes.active!=1 ||
        live_iovas || dma_step || (remoteMask!=0)==(enable!=0)) hw.bad_order=TRUE;
    if (remoteFault==4) return ELISH_RPMH_BUSY;
    remoteKey=key;
    remoteMask=enable ? 3u : 0u;
    ++remoteSends;
    return remoteFault==1 ? ELISH_RPMH_IO : 0;
}
static int ReadConfigRequest(PVOID ctx,unsigned polls,uint64_t *key,unsigned *mask)
{
    if (ctx!=&hw || !ledger_locked || !polls) hw.bad_order=TRUE;
    *key=(remoteFault==2 || (remoteFault==5 && !remoteMask)) ? remoteKey-1 : remoteKey;
    *mask=(remoteFault==3 || (remoteFault==6 && servicePeak)) ? 1u : remoteMask;
    return remoteFault==1 && remoteMask ? ELISH_RPMH_TIMEOUT : 0;
}
static uint64_t configKey;
static unsigned configSerial,configTriggers,configCommits,configCancels,configFault;
static BOOLEAN configPinned,configOn,answerFromBoard;
static uint32_t lastDdr[3],priorConfig[2];
static NTSTATUS BeginVotes(PVOID owner,BOOLEAN on,uint64_t *key,uint32_t words[2])
{
    if (!ledger_locked || owner!=&hw || votes.active!=1 || configKey || dma_step || live_iovas)
        return STATUS_INVALID_DEVICE_STATE;
    *key=configKey=0x10000u+(++configSerial);
    if (configFault==5 || configFault==6) *key=configKey=UINT64_MAX;
    configOn=on;
    /* Deliberately change the peers between boost and release. */
    words[0]=on ? 0x60000033 : 0x60000007;
    words[1]=on ? 0x60000019 : 0x60000005;
    if (configFault==1) words[0]=0x40000000;
    return STATUS_SUCCESS;
}
static VOID FinishVotes(PVOID owner,uint64_t key,BOOLEAN committed)
{
    if (!ledger_locked || owner!=&hw || key!=configKey || configPinned) hw.bad_order=TRUE;
    if (committed) ++configCommits; else ++configCancels;
    configKey=0;
}
static ULONG PlatformRead(volatile ULONG *p)
{
    uint32_t v = 0;
    unsigned offset = (unsigned)((ULONG_PTR)p - (ULONG_PTR)rpmh_regs);
    unsigned expectedFailure = failClearRead;
    if (configPinned && configFault==4 && offset==0x10 && rpmh_regs[4]) return MAXULONG;
    if (ReadSlot(&hw, offset, &v)) {
        if (expectedFailure && !failClearRead && offset == 4) return MAXULONG;
        hw.bad_order = TRUE;
    }
    return v;
}
static void PlatformWrite(volatile ULONG *p, ULONG v)
{
    if (configPinned) {
        unsigned off=(unsigned)((ULONG_PTR)p-(ULONG_PTR)rpmh_regs);
        if (!ledger_locked || !configKey || votes.active!=1 || dma_step || live_iovas) hw.bad_order=TRUE;
        if (off==8) rpmh_regs[1]&=~v;
        else *p=v;
        if (off==0x14 && v==0x1010000) {
            ++configTriggers;
            if (rpmh_regs[0x34/4]!=0x500a4 || rpmh_regs[0x48/4]!=0x50074 ||
                rpmh_regs[0x10/4]!=3 || rpmh_regs[0x1c/4]!=3 ||
                rpmh_regs[0x38/4]!=(configOn ? 0x60000033u : 0x60000007u) ||
                rpmh_regs[0x4c/4]!=(configOn ? 0x60000019u : 0x60000005u)) hw.bad_order=TRUE;
            priorConfig[0]=rpmh_regs[0x38/4];
            priorConfig[1]=rpmh_regs[0x4c/4];
            if (configFault!=3) rpmh_regs[1]|=1;
            rpmh_regs[0x3c/4]=0x10100;
            rpmh_regs[0x50/4]=configFault==2 ? 0x100 : 0x10100;
        }
        return;
    }
    if (p==(volatile ULONG *)&rpmh_regs[0x14/4] && v==0x1010000)
        for (unsigned j=0;j<3;++j) lastDdr[j]=rpmh_regs[(0x38+j*20)/4];
    if (WriteSlot(&hw, (unsigned)((ULONG_PTR)p - (ULONG_PTR)rpmh_regs), v))
        hw.bad_order = TRUE;
}
#undef READ_REGISTER_ULONG
#undef WRITE_REGISTER_ULONG
#undef KeInitializeSpinLock
#undef KeAcquireSpinLock
#undef KeReleaseSpinLock
#undef KeMemoryBarrier
#undef KeStallExecutionProcessor
#define READ_REGISTER_ULONG PlatformRead
#define WRITE_REGISTER_ULONG PlatformWrite
#define KeInitializeSpinLock(p) (*(p)=0)
#define KeAcquireSpinLock(p,i) (*(i)=0, *(p)=1)
#define KeReleaseSpinLock(p,i) (*(p)=(i))
#define KeMemoryBarrier() ((void)0)
#define KeStallExecutionProcessor(us) ((void)(us))
#pragma push_macro("KeGetCurrentIrql")
#undef KeGetCurrentIrql
static KIRQL providerIrql;
#define KeGetCurrentIrql() providerIrql
#include "../src/elish_apss_wdk.c"
#define ExAcquireRundownProtection(p) ((p)->Count ? FALSE : TRUE)
#define ExReleaseRundownProtection(p) ((void)(p))
#define ExInitializeRundownProtection(p) ((p)->Count=0)
#define ExReInitializeRundownProtection(p) ((p)->Count=0)
#define ExWaitForRundownProtectionRelease(p) ((p)->Count=1)
#define ExRundownCompleted(p) ((void)(p))
#include "../src/elish_platform_owner.c"
#include "../src/elish_board_source.c"
#include "../src/elish_gpu0.c"
#undef ExAcquireRundownProtection
#undef ExReleaseRundownProtection
#undef ExInitializeRundownProtection
#undef ExReInitializeRundownProtection
#undef ExWaitForRundownProtectionRelease
#undef ExRundownCompleted
#pragma pop_macro("KeGetCurrentIrql")
#undef READ_REGISTER_ULONG
#undef WRITE_REGISTER_ULONG
#undef KeInitializeSpinLock
#undef KeAcquireSpinLock
#undef KeReleaseSpinLock
#undef KeMemoryBarrier
#undef KeStallExecutionProcessor

static unsigned owner_pins, owner_unpins;
static NTSTATUS PlatformPin(PVOID owner, ULONG slot, uint64_t token, ElishApssGrant *out)
{
    BOOLEAN cfg=configKey && token==configKey;
    if (cfg && configFault==6) return STATUS_DEVICE_BUSY;
    if (!ledger_locked || owner != &hw || slot || !token || votes.active != (cfg ? 1u : 3u) ||
        configPinned || dma_step)
        return STATUS_INVALID_DEVICE_STATE;
    *out = (ElishApssGrant){(volatile ULONG *)rpmh_regs, sizeof(rpmh_regs), owner, slot,
                            2, 0x18220d00u, token};
    if (cfg) configPinned=TRUE;
    else ++owner_pins;
    return STATUS_SUCCESS;
}
static VOID PlatformUnpin(PVOID owner, PVOID cookie)
{
    if (!ledger_locked || owner != &hw || cookie != owner) hw.bad_order = TRUE;
    if (configPinned) configPinned=FALSE;
    else ++owner_unpins;
}
/* RAM-only firmware/secure provider. No physical ACK or authentication. */
static unsigned sim_fail, sim_stops, sim_packets, sim_ack, sim_first = 0xff8;
static unsigned sim_five, reject_five;
static uint32_t sim_tx[6][160];

static int HostDdrMatches(const uint32_t *p,uint32_t seq)
{
    const uint32_t expected[160]={
        (seq<<20)|0xa003u,1,1,3,1,1,0x500a4,0,0,0,0,0,
        0x40000000,0,0,0,0,0,0x60000001,0,0,0,0,0,
        0x50000,0x50004,0x5007c,0,0,0,0,0,0x40000000,0x40000000,0x40000000};
    return !memcmp(p,expected,sizeof(expected));
}
static int Bin1Matches(const uint32_t *p,uint32_t seq)
{
    const uint32_t ref[59]={
        (seq<<20)|0x3b04u,8,2,
        0,UINT32_MAX,0,0x00400202,UINT32_MAX,305000,0x00800203,UINT32_MAX,400000,
        0x00900304,UINT32_MAX,441600,0x00c00305,UINT32_MAX,490000,
        0x00e00406,UINT32_MAX,525000,0x01000507,UINT32_MAX,587000,
        0x01400608,UINT32_MAX,670000,
        0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
        0,0,0x00400202,200000,0,0,0,0};
    return !memcmp(ref,p,sizeof(ref));
}
static int TestBandwidth(const char *path)
{
    FILE *f = NULL;
    CHECK(!fopen_s(&f,path,"rb") && f);
    CHECK(fread(board_page,1,sizeof board_page,f) == sizeof board_page);
    CHECK(fread(expected_bw,1,sizeof expected_bw,f) == sizeof expected_bw);
    CHECK(fgetc(f)==EOF && !fclose(f));
    CHECK(ElishBandwidthDb(board_page,sizeof board_page));
    unsigned changed = 0;
    for (unsigned j=0; j<8; ++j) {
        const uint8_t *h = board_page+8+16*j;
        if (a650_db_le(h,2)!=5) continue;
        for (unsigned i=0; i<a650_db_le(h+6,2); ++i) {
            const uint8_t *e=board_page+144+a650_db_le(h+2,2)+24*i;
            unsigned addr=a650_db_le(e+16,4);
            if (addr!=0x500a4 && addr!=0x50074 && addr!=0x50000 && addr!=0x50004 && addr!=0x5007c) continue;
            unsigned pos=144+a650_db_le(h+4,2)+a650_db_le(e+22,2);
            for (unsigned k=0; k<8; ++k) {
                board_page[pos+k]^=1;
                CHECK(!ElishBandwidthDb(board_page,sizeof board_page));
                board_page[pos+k]^=1;
                ++changed;
            }
            CHECK(!ElishBandwidthDb(board_page,pos+7));
        }
    }
    CHECK(changed==40);
    uint32_t out[160];
    CHECK(ElishBuildBin1Perf(out,59,4095,board_page,sizeof(board_page)) && Bin1Matches(out,4095));
    CHECK(!ElishBuildBin1Perf(out,58,0,board_page,sizeof(board_page)));
    CHECK(!ElishBuildBin1Perf(out,59,4096,board_page,sizeof(board_page)));
    CHECK(!ElishBuildBin1Perf(out,59,0,board_page,991));
    const unsigned offsets[]={160,0,32};
    for (unsigned rail=0;rail<3;++rail) for (unsigned i=0;i<32;++i) {
        unsigned pos=144+528+offsets[rail]+i;
        board_page[pos]^=1;
        CHECK(!ElishBuildBin1Perf(out,59,0,board_page,sizeof(board_page)));
        board_page[pos]^=1;
    }
    CHECK(Bin1Matches(out,4095));
    A650HfiPlan bin={0};
    uint32_t ctrl[4][4]={0};
    bin.profile=A650_HFI_HOST_DDR_BIN1;
    bin.first_sequence=4095;
    for (unsigned i=0;i<6;++i) {
        bin.packet[i]=packets[i];
        CHECK(!ElishBin1Commands(&bin,out,ctrl));
        bin.packet[i]=NULL;
        bin.words[i]=sizes[i];
        CHECK(!ElishBin1Commands(&bin,out,ctrl));
        bin.words[i]=0;
    }
    CHECK(ElishBin1Commands(&bin,out,ctrl) && Bin1Matches(out,0) && ElishHostVotesValid(&bin));
    const uint32_t counts[]={0,1,2,3,4,5,UINT32_MAX};
    for (unsigned i=0;i<sizeof(counts)/sizeof(counts[0]);++i) {
        out[2]=counts[i];
        CHECK(ElishHostVotesValid(&bin)==(counts[i]>=2 && counts[i]<=4));
    }
    out[2]=2;
    CHECK(!ElishHostVotesValid(NULL) && ElishHostVotesValid(&bin));
    puts("PASS: HOST_DDR CX count 2..4 accepted, 0, 1, 5 and UINT32_MAX rejected before send");
    CHECK(ctrl[0][0]==0x10020e && ctrl[1][0]==0x20041e && ctrl[2][0]==0x30020a && ctrl[3][0]==0x40041e);
    for (unsigned i=1;i<4;i+=2) {
        ctrl[i][3]=1;
        CHECK(!ElishHostVotesValid(&bin));
        ctrl[i][3]=0xff;
        CHECK(!ElishHostVotesValid(&bin));
        ctrl[i][3]=0;
        ctrl[i][2]=8;
        CHECK(!ElishHostVotesValid(&bin));
        ctrl[i][2]=1;
    }
    puts("PASS: 12 mixed slots, wrapped sequence, stale DDR 1/255 and out-of-range GX votes rejected");
    puts("PASS: bin1 ARC 59 words, 96 changed level bytes, sequence, length, truncated DB, no partial publication");
    memset(out,0xff,sizeof(out));
    CHECK(ElishBuildHostDdrBandwidth(out,160,0xfff,ELISH_QNS_CNOC,1) && HostDdrMatches(out,0xfff));
    CHECK(!ElishBuildHostDdrBandwidth(out,159,0,ELISH_QNS_CNOC,1));
    CHECK(!ElishBuildHostDdrBandwidth(out,160,4096,ELISH_QNS_CNOC,1));
    CHECK(!ElishBuildHostDdrBandwidth(out,160,0,ELISH_GPUSS_CFG,1));
    CHECK(!ElishBuildHostDdrBandwidth(out,160,0,ELISH_QNS_CNOC,0));
    CHECK(HostDdrMatches(out,0xfff));
    puts("PASS: native A650 host DDR A003 all 160 words, bad size, sequence, endpoint and mask rejected");
    for (unsigned mask=0; mask<4; ++mask) {
        CHECK(ElishBuildBandwidth(out,packets[0],160,0x12c,ELISH_GPUSS_CFG,mask));
        CHECK(!memcmp(out,expected_bw[mask],sizeof out));
        if (mask<2) {
            CHECK(ElishBuildBandwidth(out,packets[0],160,0x12c,ELISH_QNS_CNOC,mask));
            CHECK(out[2]==1 && out[4]==mask && out[6]==0x500a4 && out[12]==0x40000000 && out[18]==0x60000001);
            for (unsigned j=1;j<6;++j) CHECK(!out[6+j] && !out[12+j] && !out[18+j]);
            CHECK(!memcmp(out+24,packets[0]+24,136*sizeof(*out)));
        }
    }
    CHECK(!ElishBuildBandwidth(out,packets[0],160,0x12c,0,0));
    CHECK(!ElishBuildBandwidth(out,packets[0],160,0x12c,ELISH_QNS_CNOC,2));
    CHECK(!ElishBuildBandwidth(out,packets[0],160,0x12c,ELISH_GPUSS_CFG,4));
    for (unsigned i=0;i<160;++i) {
        packets[0][i]^=1;
        CHECK(!ElishBuildBandwidth(out,packets[0],160,0x12c,ELISH_GPUSS_CFG,1));
        packets[0][i]^=1;
    }
    puts("PASS: elish CMD DB, 40 AUX faults, 160 A003 mutations, two endpoints, six wait masks");
    return 0;
}
static MockEngine linkedEngine;
static int SimMapIb(void *context, const A650Map *map)
{
    ElishBoardPort *port = context;
    if (&port->board != owner_board || !port->board.gpu.ready ||
        live_iovas != 6 || !active_ledger->gpu_confirmed) return -1;
    return MockMap(&linkedEngine,map);
}
static int SimUnmapIb(void *context, const A650Map *map, uint64_t dummy)
{
    ElishBoardPort *port = context;
    if (&port->board != owner_board || !port->board.gpu.ready || dummy != 0x200000) return -1;
    return MockUnmap(&linkedEngine,map,dummy);
}
static int SimHalt(void *context)
{
    ElishBoardPort *p = context;
    if (sim_fail == 5) stage_parent[(0xa000 + 0x14340)/4] = 0x80;
    return p->late_stage != A650_ENGINE_ZAP_AUTHENTICATED || sim_fail == 2;
}
static NTSTATUS APIENTRY SimDeviceInfo(HANDLE device, PDXGK_DEVICE_INFO info)
{
    static MockResourceList list;
    MockGpu0Resources(&list);
    info->TranslatedResourceList = &list.header;
    return MockDeviceInfo(device, info);
}
static int SimGx(void *context)
{
    ElishBoardPort *p = context;
    return votes.active != 3 || p->late_stage < A650_ENGINE_ZAP_AUTHENTICATED;
}
static int SimPrepare(void *context, A650HfiPlan *plan)
{
    (void)context;
    sim_ack = 0;
    sim_first = (sim_first+6) & 0xfffu;
    plan->profile = A650_HFI_FWT4B;
    plan->first_sequence = sim_first;
    plan->elish_routes_confirmed = sim_fail != 6;
    plan->elish_wait_mask = 1;
    plan->elish_endpoint = sim_fail == 4 ? ELISH_QNS_CNOC : ELISH_GPUSS_CFG;
    if (sim_five) {
        plan->profile=A650_HFI_HOST_DDR_FIVE;
        plan->elish_endpoint=ELISH_QNS_CNOC;
        plan->first_sequence=sim_first=1;
        return 0;
    }
    if (sim_fail==4 || sim_fail==11) {
        plan->profile=A650_HFI_HOST_DDR_BIN1;
        plan->elish_endpoint=ELISH_QNS_CNOC;
        if (sim_fail==11) {
            plan->packet[1]=packets[1];
            plan->words[1]=59;
        }
        return 0;
    }
    for (unsigned i=0;i<6;++i) {
        memcpy(sim_tx[i],packets[i],sizes[i]*sizeof(uint32_t));
        sim_tx[i][0] = (((sim_first+i)&0xfffu)<<20) | (packets[i][0]&0xfffffu);
        plan->packet[i] = sim_tx[i];
        plan->words[i] = sizes[i];
    }
    if (sim_fail == 7) sim_tx[4][1] = 1;
    if (sim_fail == 8) sim_tx[0][6] ^= 4;
    if (sim_fail == 9) plan->elish_endpoint = 0;
    if (sim_fail == 10) plan->elish_wait_mask = 4;
    if (sim_fail==3) {
        plan->profile=A650_HFI_HOST_DDR;
        plan->elish_endpoint=ELISH_QNS_CNOC;
        plan->packet[0]=NULL;
        plan->words[0]=0;
        sim_tx[3][3]=sim_tx[5][3]=0;
    }
    return 0;
}
static unsigned oobPolls,oobFault;
static void SimOobDelay(void *context,uint32_t us)
{
    (void)context;
    if (stage_parent[0x1e650/4]!=0x40000000u) hw.bad_order=TRUE;
    if (us==100) {
        ++oobPolls;
        if (oobFault==1) return;
        if (oobFault==2) stage_parent[0x1e648/4]=0xffffffffu;
        else if (oobPolls==3) stage_parent[0x1e648/4]|=0x80000000u;
    } else if (us==1 && stage_parent[0x1e644/4]==0x80000000u) {
        if (oobFault!=3) stage_parent[0x1e648/4]&=0x7fffffffu;
    } else hw.bad_order=TRUE;
}
static int TestOob(void)
{
    ElishA650RegisterMaps maps={0};
    maps.gmu_parent=stage_parent;
    volatile LONG state=ElishOobIdle;
    for (oobFault=0;oobFault<6;++oobFault) {
        oobPolls=0;
        stage_parent[0x1e650/4]=0;
        stage_parent[0x1e644/4]=0;
        stage_parent[0x1e648/4]=oobFault==4 ? 0x80000001u : oobFault==5 ? 0x800000u : 1u;
        int rc=ElishGmuGpuRequest(&stage_ops,&maps,&state,SimOobDelay,&maps);
        CHECK((rc!=0)==(oobFault!=0));
        if (oobFault>=4) {
            CHECK(!state && !oobPolls && !stage_parent[0x1e650/4] && !stage_parent[0x1e644/4]);
            continue;
        }
        CHECK(state==(oobFault ? ElishOobRequested : ElishOobHeld));
        CHECK(ElishGmuGpuRequest(&stage_ops,&maps,&state,SimOobDelay,&maps)!=0);
        if (!oobFault) CHECK(oobPolls==3 && stage_parent[0x1e648/4]==1 && stage_parent[0x1e644/4]==0x80000000u);
        if (oobFault==1) CHECK(oobPolls==100 && !stage_parent[0x1e644/4]);
        if (oobFault==1) stage_parent[0x1e648/4]=0x80000001u;
        CHECK(!ElishGmuGpuRelease(&stage_ops,&maps,&state) && state==ElishOobReleased &&
              stage_parent[0x1e650/4]==0x80000000u);
        stage_parent[0x1e650/4]=0;
        CHECK(!ElishGmuGpuRelease(&stage_ops,&maps,&state) && !stage_parent[0x1e650/4]);
        stage_parent[0x1e000/4]=0;
        CHECK(ElishGmuGpuDrain(&stage_ops,&maps,&state)!=0 && state==ElishOobReleased);
        stage_parent[0x1e000/4]=1;
        if (oobFault==2) {
            CHECK(ElishGmuGpuDrain(&stage_ops,&maps,&state)!=0 && !stage_parent[0x1e644/4]);
            stage_parent[0x1e648/4]=1;
        }
        if (oobFault==1 || oobFault==3) {
            CHECK(ElishGmuGpuDrain(&stage_ops,&maps,&state)!=0 && state==ElishOobVerify);
            CHECK(stage_parent[0x1e644/4]==0x80000000u);
            stage_parent[0x1e644/4]=0;
            CHECK(ElishGmuGpuDrain(&stage_ops,&maps,&state)!=0 && !stage_parent[0x1e644/4]);
            stage_parent[0x1e648/4]&=0x7fffffffu;
        }
        CHECK(!ElishGmuGpuDrain(&stage_ops,&maps,&state) && !state && stage_parent[0x1e648/4]==1);
    }
    oobPolls=oobFault=0;
    stage_parent[0x1e648/4]=1;
    stage_parent[0x1e000/4]=0;
    CHECK(!ElishGmuGpuRequest(&stage_ops,&maps,&state,SimOobDelay,&maps) && state==ElishOobHeld);
    CHECK(!ElishGmuGpuRelease(&stage_ops,&maps,&state));
    stage_parent[0x1e000/4]=1;
    CHECK(!ElishGmuGpuDrain(&stage_ops,&maps,&state) && !state);
    oobPolls=0;
    puts("PASS: late GPU ACK only cleared under CM3 reset, no repeated W1C, restart succeeds");
    RtlZeroMemory(stage_parent,sizeof(stage_parent));
    puts("PASS: A650 OOB delayed ACK preserves MSGQ, timeout, unmapped read, stuck ACK, stale ACK, CM3 fault, paired release");
    return 0;
}
static void SimDelay(void *context, uint32_t us)
{
    ElishBoardPort *p = context;
    (void)us;
    if (!p->late_stage) {
        stage_parent[0x1e070/4] = stage_parent[0x14fe0/4] <= 0x20010004u ? 0xbabefaceu : 0x100u;
    } else if (p->late_stage == A650_ENGINE_HFI) {
        if (p->gx_oob && p->oob_state==ElishOobRequested) {
            if (sim_ack!=(sim_five?5u:6u) || !servicePeak || remoteMask!=3 || live_iovas!=6) hw.bad_order=TRUE;
            SimOobDelay(p,us);
            return;
        }
        stage_parent[0x1e600/4] = 1;
        if (gmu_hfi[17] != gmu_hfi[16] && sim_ack < (sim_five?5u:6u)) {
            const ULONG *cmd = &gmu_hfi[MOCK_CMD+gmu_hfi[16]];
            const unsigned ids[]={3,4,14,30,10,30};
            const unsigned fiveIds[]={4,3,14,10,30},fiveSizes[]={59,160,2,1,4};
            unsigned length=sim_five?fiveSizes[sim_ack]:sizes[sim_ack];
            unsigned expected=(((sim_first+sim_ack)&0xfffu)<<20)|(length<<8)|
                              (sim_five?fiveIds[sim_ack]:ids[sim_ack]);
            if (cmd[0]!=expected || stage_parent[0x1e650/4]!=1 ||
                gmu_hfi[17]-gmu_hfi[16] != ((length+3u)&~3u)) hw.bad_order=TRUE;
            if (sim_five) {
                if (!servicePeak || remoteMask!=3 || live_iovas!=6 ||
                    (!sim_ack && (cmd[1]!=6 || cmd[2]!=2 || cmd[20]!=525000 || cmd[21] || cmd[54]!=200000)) ||
                    (sim_ack==1 && !HostDdrMatches((const uint32_t *)cmd,2)) ||
                    (sim_ack==2 && cmd[1]) || (sim_ack==3 && cmd[1]!=0xfafafafau) ||
                    (sim_ack==4 && (cmd[1]!=1 || cmd[2]!=1 || cmd[3]))) hw.bad_order=TRUE;
            } else if (!sim_ack) {
                if (sim_fail==4 || sim_fail==3) {
                    if (!HostDdrMatches((const uint32_t *)cmd,sim_first) || !active_ledger->gpu_owner)
                        hw.bad_order=TRUE;
                } else if (cmd[2]!=2u || cmd[6]!=0x500a4 || cmd[7]!=0x50074u ||
                           memcmp(cmd+24,packets[0]+24,136*sizeof(*cmd))) hw.bad_order=TRUE;
            } else if (sim_fail==4 && sim_ack==1) {
                if (!Bin1Matches((const uint32_t *)cmd,(sim_first+1)&0xfffu)) hw.bad_order=TRUE;
            } else if (sim_fail==4) {
                if (sim_ack==3 || sim_ack==5) {
                    if (cmd[1]!=1 || cmd[2]!=1 || cmd[3]!=0) hw.bad_order=TRUE;
                } else if (cmd[1]) hw.bad_order=TRUE;
            } else if (memcmp(cmd,sim_tx[sim_ack],sizes[sim_ack]*sizeof(*cmd))) hw.bad_order=TRUE;
            gmu_hfi[16] = gmu_hfi[17];
            ULONG *ack=&gmu_hfi[MOCK_ACK+gmu_hfi[29]];
            ack[0]=0x10300u | (cmd[0]&0xffu);
            ack[1]=cmd[0];
            ack[2]=(sim_five && reject_five==sim_ack+1u) ? 1u : 0u;
            gmu_hfi[29]+=4;
            ++sim_ack;
        }
    } else if (p->late_stage == A650_ENGINE_SQE) {
        ++sim_packets;
        stage_gpu[A650_CP_RB_RPTR] = stage_gpu[A650_CP_RB_WPTR];
    }
}
static int SimStart(void *context, A650EngineStage stage, const A6xxProfile *profile,
                    const A650GmuFirmwarePlan *plan)
{
    ElishBoardPort *p = context;
    (void)profile; (void)plan;
    if (gmu_hfi[28] != (sim_five?20u:24u) || sim_ack!=(sim_five?5u:6u) ||
        !p->attempted || live_iovas != 6) hw.bad_order = TRUE;
    if (p->gx_oob && p->oob_state!=ElishOobHeld) hw.bad_order=TRUE;
    if (stage == A650_ENGINE_ZAP_AUTHENTICATED && sim_fail == 1) return -1;
    if (stage == A650_ENGINE_SQE) {
        if (!p->sqe_prepared || stage_gpu[A650_CP_RB_CNTL] != 0x0800020cu) hw.bad_order = TRUE;
        if (sim_fail == 3) return -1;
    }
    return 0;
}
static int SimStop(void *context, A650EngineStage stage)
{
    ElishBoardPort *p = context;
    if (stage != p->late_stage || !p->board.gpu.ready || !live_iovas) hw.bad_order = TRUE;
    if (stage == A650_ENGINE_SQE && sim_fail == 3 && !sim_stops++) return -1;
    return 0;
}
static int SimWait(void *context, uint32_t ms)
{
    ElishBoardPort *p = context;
    return p->late_stage != A650_ENGINE_SQE || ms != 100;
}
static unsigned mmuPins, mmuReturns;
static BOOLEAN mmuDeny, mmuBusy;
static BOOLEAN skipCompletion;
static NTSTATUS MockUnmapActive(PVOID ctx, PVOID vote, PVOID token, BOOLEAN *completed)
{
    if (!vote || !completed || *completed || ctx != &wdk_map || mmuPins != mmuReturns + 1)
        return STATUS_INVALID_DEVICE_STATE;
    if (skipCompletion) return STATUS_SUCCESS;
    NTSTATUS result = wdk_ops.unmap_sync(ctx, token);
    if (result == STATUS_SUCCESS) *completed = TRUE;
    return result;
}
static unsigned checkedSyncs;
static NTSTATUS MockSyncActive(PVOID ctx, PVOID vote, BOOLEAN *completed)
{
    if (!vote || !completed || *completed || ctx != &wdk_map || mmuPins != mmuReturns + 1)
        return STATUS_INVALID_DEVICE_STATE;
    ++checkedSyncs;
    if (skipCompletion) return STATUS_SUCCESS;
    NTSTATUS result = wdk_ops.sync(ctx);
    if (result == STATUS_SUCCESS) *completed = TRUE;
    return result;
}
static NTSTATUS MockMmuReserve(PVOID ctx, PDEVICE_OBJECT pdo, ULONG sid, ULONG bank)
{
    if (mmuDeny || ctx != &wdk_map || pdo != &mmu1_pdo || sid != 5 || bank != 3 ||
        mmuPins != mmuReturns || live_iovas) return STATUS_TIMEOUT;
    ++mmuPins;
    return STATUS_SUCCESS;
}
static NTSTATUS MockMmuReturn(PVOID ctx)
{
    if (mmuBusy || ctx != &wdk_map || mmuPins != mmuReturns + 1 || live_iovas || live_mdls)
        return STATUS_TIMEOUT;
    ++mmuReturns;
    return STATUS_SUCCESS;
}
static uint64_t serviceKey;
static unsigned serviceMode, serviceSends;
static uint64_t previousActiveKey;
static int SubmitGpuDemand(void *ctx, uint64_t key, uint64_t peak)
{
    if (ctx != &hw || !ledger_locked || dma_step || live_iovas || votes.active != 3 ||
        key != serviceKey + 1 || peak != (servicePeak ? 0 : 1171875000)) hw.bad_order = TRUE;
    if (serviceMode == 4) return ELISH_RPMH_BUSY;
    serviceKey = key;
    servicePeak = peak;
    ++serviceSends;
    return serviceMode == 1 ? ELISH_RPMH_IO : 0;
}
static int ReadGpuDemand(void *ctx, unsigned polls, uint64_t *key, uint64_t *peak)
{
    if (ctx != &hw || !ledger_locked || !polls) hw.bad_order = TRUE;
    unsigned fault = 0;
    if (serviceMode >= 5 && servicePeak && polls == 1 &&
        dma_step == (serviceMode < 11 ? 0u : 3u) && votes.reads == 9 + 3*((serviceMode-5)/6))
        fault = 5 + (serviceMode-5)%6;
    if (fault == 5) return ELISH_RPMH_TIMEOUT;
    *key = serviceMode == 2 || fault == 6 ? serviceKey - 1 : serviceKey;
    if (previousActiveKey && servicePeak) *key = previousActiveKey;
    *peak = serviceMode == 3 || fault == 7 ? servicePeak ^ 1 : servicePeak;
    return serviceMode == 1 ? ELISH_RPMH_TIMEOUT : 0;
}
static ElishGrantInterface testGrant;
static NTSTATUS mmuHeaderStatus;
NTSTATUS ElishProbeMmu1V1(PDEVICE_OBJECT pdo)
{
    return pdo==&mmu1_pdo ? mmuHeaderStatus : STATUS_NO_SUCH_DEVICE;
}
static unsigned finalNotices;
static VOID CountFinalDrain(PVOID arg) { ++*(unsigned *)arg; }
static unsigned grantCount,grantQueries;
static VOID HoldTestGrant(PVOID context) { (void)context; ++grantCount; }
static VOID ReturnTestGrant(PVOID context) { (void)context; --grantCount; }
static NTSTATUS FetchTestGrant(PDEVICE_OBJECT target,ElishGrantInterface *lease)
{
    ++grantQueries;
    if (target!=&mock_pdo) return STATUS_NOT_SUPPORTED;
    if (answerFromBoard) {
        IO_STACK_LOCATION q={0};
        q.MajorFunction=IRP_MJ_PNP;
        q.MinorFunction=IRP_MN_QUERY_INTERFACE;
        q.Parameters.QueryInterface.InterfaceType=&ElishGrantGuid;
        q.Parameters.QueryInterface.Version=ELISH_GRANT_VERSION;
        q.Parameters.QueryInterface.Size=sizeof(*lease);
        q.Parameters.QueryInterface.Interface=&lease->header;
        return ElishAnswerBoardGrant(answerSource,target,&q);
    }
    *lease=testGrant;
    HoldTestGrant(lease->header.Context);
    return STATUS_SUCCESS;
}
static int TestPlatformOwner(const A650HardwarePort *late, DXGKRNL_INTERFACE *dxgk,
                             const ElishDdrClient *clients, const uint32_t *applied)
{
    static ElishPlatformOwner owner, wrong;
    static ElishRuntimeProfile alternate;
    alternate = fixture;
    ElishPlatformGrant g = {0};
    g.profile = &alternate;
    g.apss = (ElishApssReservation){&hw, 0, PlatformPin, PlatformUnpin};
    g.lock = (ElishDdrLock){&hw, EnterLedger, LeaveLedger};
    g.clients = clients;
    g.applied = applied;
    g.api = &wdk_map.api;
    g.domain = wdk_map.domain;
    g.reset_owner = &wdk_map;
    g.reset_held = LeaseReset;
    g.sid = 5;
    g.bank = 3;
    g.power = power_provider;
    g.gpu = (ElishGpuBinding){NULL, &hw, BindBootGpu, UnbindBootGpu, NULL, 1171875000};
    g.late = *late;
    g.late.prepare_sqe = SimHalt;
    g.late.confirm_gx_hold = SimGx;
    g.late.start = SimStart;
    g.late.stop = SimStop;
    g.late.wait_sqe_ready = SimWait;
    g.late.prepare_hfi = SimPrepare;
    g.late.delay_us = SimDelay;
    g.late.read_reg = NULL;
    g.late.write_reg = NULL;
    g.hfi = 0x60001000;
    g.log = 0x60005000;
    g.ring_va = MOCK_RING_VA;
    g.fence_va = MOCK_FENCE_VA;
    CHECK(!EnterLedger(&hw));
    g.count = ELISH_DDR_MAX - 1;
    CHECK(ElishInitPlatform(&owner, &g) == STATUS_INVALID_PARAMETER && !owner.consumed);
    g.count = ELISH_DDR_MAX;
    alternate.mmu1_pdo = &mock_pdo;
    CHECK(ElishInitPlatform(&owner, &g) == STATUS_INVALID_PARAMETER && !owner.ready);
    alternate.mmu1_pdo = &mmu1_pdo;
    g.bank = 0;
    CHECK(ElishInitPlatform(&wrong, &g) == STATUS_INVALID_PARAMETER && !wrong.ddr.enabled && !wrong.publisher.profile);
    g.bank = 3;
    static ElishPlatformOwner hal;
    CHECK(ElishInitPlatform(&hal, &g) == STATUS_SUCCESS && hal.gmu.domain);
    CHECK(ElishDrainPlatform(&hal) == STATUS_SUCCESS && hal.gmu.retired);
    ElishGmuProvider provider = {&mmu1_pdo, wdk_ops, MockMmuReserve, MockMmuReturn, MockSyncActive, MockUnmapActive};
    CHECK(ElishInitMappedPlatform(&owner, &g, &provider) == STATUS_INVALID_PARAMETER);
    g.api = NULL;
    g.domain = NULL;
    provider.mmu1 = &foreign_pdo;
    CHECK(ElishInitMappedPlatform(&owner, &g, &provider) == STATUS_INVALID_PARAMETER);
    provider.mmu1 = &mmu1_pdo;
    provider.ops.stream_id = 4;
    CHECK(ElishInitMappedPlatform(&owner, &g, &provider) == STATUS_INVALID_PARAMETER);
    provider.ops.stream_id = 5;
    provider.ops.context_bank = 0;
    CHECK(ElishInitMappedPlatform(&owner, &g, &provider) == STATUS_INVALID_PARAMETER);
    provider.ops.context_bank = 3;
    provider.sync_active = NULL;
    CHECK(ElishInitMappedPlatform(&owner, &g, &provider) == STATUS_INVALID_PARAMETER);
    provider.sync_active = MockSyncActive;
    provider.unmap_active = NULL;
    CHECK(ElishInitMappedPlatform(&owner, &g, &provider) == STATUS_INVALID_PARAMETER);
    provider.unmap_active = MockUnmapActive;
    CHECK(!owner.consumed && ElishInitMappedPlatform(&owner, &g, &provider) == STATUS_SUCCESS);
    CHECK(!owner.gmu.domain && !owner_pins && !triggers && !mmuPins);
    LeaveLedger(&hw);
    linkedPublisher = &owner.publisher;
    ElishRuntimeInterface binding = {0};
    CHECK(ElishQueryRuntime(&mock_pdo, &binding) == STATUS_SUCCESS && binding.profile == &owner.profile);
    CHECK(!EnterLedger(&hw));
    CHECK(ElishDrainPlatform(&owner) == STATUS_DEVICE_BUSY);
    LeaveLedger(&hw);
    DXGK_DEVICE_INFO info = {0};
    MockResourceList resources;
    MockGpu0Resources(&resources);
    info.PhysicalDeviceObject = &mock_pdo;
    info.TranslatedResourceList = &resources.header;
    ElishA650DriverFirmware fw = {0};
    A650HardwarePort port = {0};
    native_test_image = gmu_fixture;
    native_test_bytes = (ULONG)gmu_fixture_bytes;
    native_test_sqe = sqe_fixture;
    alternate.mmu1_pdo = &foreign_pdo;
    CHECK(RealAcquireA650Port(NULL, &info, &alternate, dxgk, &port, &fw) == STATUS_DEVICE_CONFIGURATION_ERROR);
    CHECK(!mock_fw_live && !owner_pins && !dma_step && !votes.active);
    mock_smmu_probe_status = STATUS_TIMEOUT;
    CHECK(RealAcquireA650Port(NULL, &info, binding.profile, dxgk, &port, &fw) == STATUS_INVALID_DEVICE_STATE);
    CHECK(!mock_fw_live && !owner_pins && !dma_step && !votes.active);
    mock_smmu_probe_status = STATUS_SUCCESS;
    CHECK(RealAcquireA650Port(NULL, &info, binding.profile, dxgk, &port, &fw) == STATUS_SUCCESS);
    active_ledger = &owner.ddr;
    A650GmuFirmwarePlan plan;
    CHECK(a650_engine_validate_port(&port, &plan) == A650_START_OK);
    CHECK(!port.start(port.context, A650_ENGINE_POWERED, NULL, NULL) && votes.active == 3);
    hw.stage = A650_ENGINE_POWERED;
    CHECK(!port.start(port.context, A650_ENGINE_SMMU, NULL, NULL) && owner_pins == 1 && owner_unpins == 1);
    CHECK(!EnterLedger(&hw));
    CHECK(elish_ddr_claim_gpu_locked(active_ledger, &wrong) == ELISH_RPMH_BUSY);
    CHECK(elish_ddr_gpu_locked(active_ledger, &wrong, 2, 0) == ELISH_RPMH_BUSY);
    CHECK(elish_ddr_owner_set_locked(active_ledger, 2, ELISH_DDR_GPU, 0, 0, 0) == ELISH_RPMH_INVALID);
    CHECK(elish_ddr_owner_set_locked(active_ledger, UINT64_MAX, ELISH_DDR_USB, 0, 0, 0) == ELISH_RPMH_BUSY);
    LeaveLedger(&hw);
    hw.stage = A650_ENGINE_SMMU;
    CHECK(!port.start(port.context, A650_ENGINE_GMU, NULL, &plan) && live_iovas == 6);
    CHECK(owner.mapped == 6 && mmuPins == 1 && !mmuReturns);
    CHECK(checkedSyncs == 1);
    const ULONG *savedReset = mock_gmu_domain.cm3_reset;
    const ULONG assertedReset = 1;
    mock_gmu_domain.cm3_reset = &assertedReset;
    skipCompletion = TRUE;
    CHECK(owner.port.supplied.gmu.sync(&owner) == STATUS_INVALID_DEVICE_STATE && checkedSyncs == 2);
    PVOID lastToken = owner.mappings[5];
    CHECK(owner.port.supplied.gmu.unmap_sync(&owner, lastToken) == STATUS_INVALID_DEVICE_STATE);
    CHECK(owner.mapped == 6 && owner.mappings[5] == lastToken && live_iovas == 6);
    skipCompletion = FALSE;
    PVOID savedVote = owner.port.board.power.tokens[ElishMmu1Active];
    owner.port.board.power.tokens[ElishMmu1Active] = NULL;
    CHECK(owner.port.supplied.gmu.sync(&owner) == STATUS_INVALID_DEVICE_STATE && checkedSyncs == 2);
    owner.port.board.power.tokens[ElishMmu1Active] = savedVote;
    mock_gmu_domain.cm3_reset = savedReset;
    puts("PASS: MMU1 rejects missing vote and successful no-op sync/unmap, retains all six mappings");
    providerIrql = DISPATCH_LEVEL;
    CHECK(owner.port.supplied.gmu.sync(&owner) == STATUS_INVALID_DEVICE_STATE);
    providerIrql = PASSIVE_LEVEL;
    CHECK(owner.port.supplied.gmu.unmap_sync(&owner, owner.mappings[0]) == STATUS_INVALID_DEVICE_STATE);
    CHECK(owner.mapped == 6 && live_iovas == 6);
    CHECK(!port.start(port.context, A650_ENGINE_HFI, NULL, NULL));
    CHECK(!port.stop(port.context, A650_ENGINE_HFI) && !port.stop(port.context, A650_ENGINE_GMU));
    CHECK(!port.stop(port.context, A650_ENGINE_SMMU) && !owner.mapped);
    mmuBusy = TRUE;
    CHECK(port.stop(port.context, A650_ENGINE_POWERED) && owner.claimed && !mmuReturns);
    mmuBusy = FALSE;
    CHECK(!port.stop(port.context, A650_ENGINE_POWERED) && !owner.claimed && mmuReturns == 1);
    CHECK(!active_ledger->gpu_owner && !live_iovas && !live_mdls && !votes.active && !dma_step);
    CHECK(owner_pins == 2 && owner_unpins == 2 && triggers == 2 && !hw.bad_order);
    ElishReleaseDriverFirmware(&fw);
    owner_board = &owner.port.board;
    for (sim_fail = 1; sim_fail <= 4; ++sim_fail) {
        RtlZeroMemory(stage_gpu, sizeof(stage_gpu));
        RtlZeroMemory(stage_parent, sizeof(stage_parent));
        A650Engine engine = {0};
        A650RenderBackend backend = {0};
        CHECK(RealAcquireA650Port(NULL, &info, binding.profile, dxgk, &port, &fw) == STATUS_SUCCESS);
        CHECK(port.read_reg(port.context, A650_CP_RB_RPTR) == UINT32_MAX);
        A650EngineStartResult result = a650_engine_open(&engine, &port, &backend);
        if (sim_fail < 3) {
            CHECK(result == (sim_fail == 1 ? A650_START_ZAP_AUTH : A650_START_SQE));
            CHECK(!stage_gpu[0x830] && !stage_gpu[A650_CP_RB_CNTL] && !sim_packets);
        } else if (sim_fail == 3) {
            CHECK(sim_ack==6 && !hw.bad_order);
            puts("PASS: original HOST_DDR profile with corrected vote indices reaches SQE");
            CHECK(result == A650_START_SQE && engine.stage == A650_ENGINE_SQE && sim_stops == 1);
            CHECK(live_iovas == 6 && dma_step == 3 && owner.ddr.gpu_owner && votes.active == 3);
            CHECK(!a650_engine_close(&engine) && sim_stops == 2);
        } else {
            CHECK(result == A650_START_OK && sim_packets == 2 && engine.write_index == 11);
            CHECK(sim_ack==6 && owner.ddr.gpu_owner && !hw.bad_order);
            puts("PASS: six generated bin1 HFI packets, GX index 1 DDR index 0, host DDR held through SQE");
            uint64_t sqe = MOCK_RING_VA + ELISH_SQE_OFFSET;
            CHECK(stage_gpu[0x830] == (ULONG)sqe && stage_gpu[0x831] == (ULONG)(sqe >> 32));
            UCHAR *code = (UCHAR *)engine.port.ring_cpu + ELISH_SQE_OFFSET;
            CHECK(!memcmp(code, sqe_fixture+4, sizeof(sqe_fixture)-4) && !code[ELISH_SQE_DMA_BYTES-1]);
            CHECK(!*owner.port.board.gpu.dma.fence_cpu && engine.port.ring_cpu[0] == 0x70c80008u &&
                  engine.port.ring_cpu[9] == 0x70e60001u);
            CHECK(!backend.enable_irq(backend.context) && stage_gpu[A650_RBBM_INT_MASK] == 0x100200u);
            uint32_t id = 0;
            stage_gpu[A650_RBBM_INT_CLEAR] = 0;
            stage_gpu[A650_RBBM_INT_STATUS] = UINT32_MAX;
            CHECK(backend.interrupt(backend.context, &id) == A650_IRQ_NONE && !stage_gpu[A650_RBBM_INT_CLEAR]);
            stage_gpu[A650_RBBM_INT_STATUS] = 1;
            CHECK(backend.interrupt(backend.context, &id) == A650_IRQ_NONE && !stage_gpu[A650_RBBM_INT_CLEAR]);
            stage_gpu[A650_RBBM_INT_STATUS] |= A650_IRQ_CACHE_FLUSH_TS;
            CHECK(backend.interrupt(backend.context, &id) == A650_IRQ_ACK &&
                  stage_gpu[A650_RBBM_INT_CLEAR] == A650_IRQ_CACHE_FLUSH_TS);
            port.write_reg(port.context, A650_RBBM_INT_CLEAR, 1);
            port.write_reg(port.context, 0x830, 0);
            port.write_reg(port.context, UINT32_MAX, 0);
            CHECK(stage_gpu[A650_RBBM_INT_CLEAR] == A650_IRQ_CACHE_FLUSH_TS &&
                  stage_gpu[0x830] == (ULONG)sqe && port.read_reg(port.context, 0x830) == UINT32_MAX);
            backend.disable_irq(backend.context);
            CHECK(!stage_gpu[A650_RBBM_INT_MASK] && !backend.close(backend.context));
        }
        CHECK(!dma_step && !owner.ddr.gpu_owner && !votes.active && !live_iovas && !live_mdls &&
              !owner.claimed && !owner.port.attempted && !hw.bad_order);
        CHECK(port.read_reg(port.context, A650_CP_RB_WPTR) == UINT32_MAX);
        ElishReleaseDriverFirmware(&fw);
    }
    CHECK(owner_pins == 10 && owner_unpins == 10);
    puts("PASS: native HFI ACK model, ZAP denied, halt denied, SQE retry pins DMA, two CP packets and filtered IRQ");
    ElishReleaseRuntime(&binding);
    const A650HardwarePort *saved = mock_hardware_port;
    mock_hardware_port = NULL;
    DXGKRNL_INTERFACE ddi = *dxgk;
    ddi.DxgkCbGetDeviceInformation = SimDeviceInfo;
    PVOID device = NULL;
    ULONG sources = 1, children = 1;
    DXGK_START_INFO start = {0};
    CHECK(callbacks.DxgkDdiAddDevice(&mock_pdo, &device) == STATUS_SUCCESS && device);
    /* AddDevice holds the runtime binding across StartDevice retries until RemoveDevice. */
    const LONG bound_refs = owner.publisher.references;
    CHECK(bound_refs > 0);
    mmuDeny = TRUE;
    CHECK(callbacks.DxgkDdiStartDevice(device, &start, &ddi, &sources, &children) == STATUS_IO_DEVICE_ERROR);
    CHECK(!owner.claimed && !owner.port.attempted && !votes.active && owner_pins == 10 &&
          !dma_step && !live_iovas && !mock_fw_live && mmuPins == mmuReturns);
    mmuDeny = FALSE;
    for (sim_fail = 6; sim_fail <= 11; ++sim_fail) {
        RtlZeroMemory(stage_parent, sizeof(stage_parent));
        CHECK(callbacks.DxgkDdiStartDevice(device, &start, &ddi, &sources, &children) == STATUS_IO_DEVICE_ERROR);
        CHECK(!sim_ack && !stage_parent[0x1e650/4] && !dma_step && !votes.active && !mock_fw_live);
        CHECK(!live_iovas && !live_mdls && owner.publisher.references == bound_refs && owner_pins == owner_unpins);
    }
    sim_fail = 5;
    sim_packets = 0;
    RtlZeroMemory(stage_gpu, sizeof(stage_gpu));
    RtlZeroMemory(stage_parent, sizeof(stage_parent));
    CHECK(callbacks.DxgkDdiStartDevice(device, &start, &ddi, &sources, &children) == STATUS_IO_DEVICE_ERROR);
    CHECK(!sim_packets && !stage_gpu[0x830] && !stage_gpu[A650_CP_RB_CNTL] &&
          !live_iovas && !dma_step && !votes.active && !mock_fw_live);
    sim_fail = 0;
    RtlZeroMemory(stage_parent, sizeof(stage_parent));
    CHECK(callbacks.DxgkDdiStartDevice(device, &start, &ddi, &sources, &children) == STATUS_SUCCESS);
    CHECK(!sources && !children && sim_packets == 2 && live_iovas == 6 && owner.ddr.gpu_owner);
    stage_gpu[A650_RBBM_INT_STATUS] = A650_IRQ_CACHE_FLUSH_TS;
    CHECK(!callbacks.DxgkDdiInterruptRoutine(device, 1));
    CHECK(callbacks.DxgkDdiInterruptRoutine(device, 0));
    ambiguous_sync = TRUE;
    CHECK(callbacks.DxgkDdiStopDevice(device) == STATUS_IO_DEVICE_ERROR);
    CHECK(dma_step == 3 && votes.active == 3 && live_iovas == 6 && mock_fw_live);
    ambiguous_sync = FALSE;
    CHECK(callbacks.DxgkDdiStopDevice(device) == STATUS_SUCCESS);
    CHECK(!callbacks.DxgkDdiInterruptRoutine(device, 0));
    CHECK(callbacks.DxgkDdiRemoveDevice(device) == STATUS_SUCCESS);
    CHECK(!owner.publisher.references && !owner.ddr.gpu_owner && !live_iovas && !live_mdls &&
          !dma_step && !votes.active && !mock_fw_live && !hw.bad_order && owner_pins == 26 && owner_unpins == 26);
    puts("PASS: WDDM rejects six invalid plans before doorbell, six HFI ACKs, GX retry, CP, IRQ, drain");
    mock_hardware_port = saved;
    owner_board = NULL;
    CHECK(!EnterLedger(&hw));
    CHECK(ElishDrainPlatform(&owner) == STATUS_SUCCESS && owner.gmu.retired && !owner.ddr.enabled);
    CHECK(mmuPins == 13 && mmuReturns == mmuPins && !owner.mapped);
    puts("PASS: MMU1 provider, HAL exclusion, wrong PDO/SID/bank, denial before APSS, retry and 13 releases");
    LeaveLedger(&hw);
    CHECK(ElishQueryRuntime(&mock_pdo, &binding) == STATUS_NO_SUCH_DEVICE);
    static ElishPlatformOwner shared, stale;
    ElishDdrService service = {&hw, SubmitGpuDemand, ReadGpuDemand, g.lock};
    alternate.mmu1_pdo = &mmu1_pdo;
    CHECK(!EnterLedger(&hw));
    CHECK(ElishInitServicePlatform(&shared, &g, &provider, &service) == STATUS_INVALID_PARAMETER);
    g.clients = NULL;
    g.applied = NULL;
    g.count = 0;
    CHECK(ElishInitServicePlatform(&shared, &g, &provider, &service) == STATUS_INVALID_PARAMETER);
    RtlZeroMemory(&g.apss, sizeof(g.apss));
    servicePeak = 1;
    CHECK(ElishInitServicePlatform(&stale, &g, &provider, &service) == STATUS_DEVICE_BUSY);
    servicePeak = 0;
    CHECK(ElishInitServicePlatform(&shared, &g, &provider, &service) == STATUS_SUCCESS);
    CHECK(!shared.apss.initialized && !shared.ddr.io.claim && shared.ddr.count == 1);
    CHECK(elish_ddr_owner_set_locked(&shared.ddr, 1, ELISH_DDR_CPU, 0, 0, 0) == ELISH_RPMH_INVALID);
    LeaveLedger(&hw);
    const unsigned oldTriggers = triggers;
    linkedPublisher = &shared.publisher;
    active_ledger = &shared.ddr;
    owner_board = &shared.port.board;
    mock_hardware_port = NULL;
    device = NULL;
    CHECK(callbacks.DxgkDdiAddDevice(&mock_pdo, &device) == STATUS_SUCCESS && device);
    serviceMode = 4;
    CHECK(callbacks.DxgkDdiStartDevice(device, &start, &ddi, &sources, &children) == STATUS_IO_DEVICE_ERROR);
    CHECK(!serviceSends && !shared.claimed && !votes.active && !dma_step && !shared.ddr.armed);
    serviceMode = 1;
    CHECK(callbacks.DxgkDdiStartDevice(device, &start, &ddi, &sources, &children) == STATUS_IO_DEVICE_ERROR);
    CHECK(serviceSends == 1 && !dma_step && shared.ddr.armed && shared.claimed && votes.active == 3);
    for (serviceMode = 2; serviceMode <= 3; ++serviceMode) {
        CHECK(callbacks.DxgkDdiStopDevice(device) == STATUS_IO_DEVICE_ERROR);
        CHECK(!dma_step && !shared.ddr.gpu_confirmed && shared.ddr.armed && serviceSends == 1);
    }
    serviceMode = 0;
    CHECK(callbacks.DxgkDdiStopDevice(device) == STATUS_SUCCESS);
    CHECK(serviceSends == 2 && !servicePeak && !shared.claimed && !votes.active);
    sim_packets = 0;
    RtlZeroMemory(stage_parent, sizeof(stage_parent));
    RtlZeroMemory(stage_gpu, sizeof(stage_gpu));
    CHECK(callbacks.DxgkDdiStartDevice(device, &start, &ddi, &sources, &children) == STATUS_SUCCESS);
    CHECK(sim_ack == 6 && sim_packets == 2 && live_iovas == 6 && shared.ddr.gpu_confirmed == 3);
    serviceMode = 1;
    CHECK(callbacks.DxgkDdiStopDevice(device) == STATUS_IO_DEVICE_ERROR);
    CHECK(!live_iovas && !dma_step && serviceSends == 4 && shared.claimed && votes.active == 3);
    serviceMode = 2;
    CHECK(callbacks.DxgkDdiStopDevice(device) == STATUS_IO_DEVICE_ERROR && shared.ddr.gpu_confirmed == 3);
    serviceMode = 0;
    CHECK(callbacks.DxgkDdiStopDevice(device) == STATUS_SUCCESS && serviceSends == 4);
    for (serviceMode = 5; serviceMode <= 88; ++serviceMode) {
        unsigned phase = (serviceMode - 5) / 6;
        unsigned post = phase >= 2;
        unsigned creates = dma_create_calls;
        unsigned kind = serviceMode - phase * 6;
        unsigned binds = gpuBindCalls, unbinds = gpuUnbindCalls;
        RtlZeroMemory(&votes, sizeof(votes));
        if (kind >= 8) votes.fault_at = kind - 1 + phase * 3;
        sim_packets = 0;
        sim_ack = 0;
        RtlZeroMemory(stage_parent, sizeof(stage_parent));
        CHECK(callbacks.DxgkDdiStartDevice(device, &start, &ddi, &sources, &children) == STATUS_IO_DEVICE_ERROR);
        CHECK(dma_create_calls == creates + (phase != 0));
        CHECK(votes.reads == (kind >= 8 ? kind - 1 : 9) + phase * 3 + (phase >= 6 ? 3u : 0u));
        CHECK(stage_parent[0x1e000/4] == (phase >= 4 ? 1u : 0u));
        CHECK(stage_parent[0x1e0b4/4] == (phase >= 5 ? 0x4052u : 0u));
        CHECK(stage_parent[0x1e618/4] == (phase >= 7 ? 1u : 0u));
        CHECK(sim_ack == (phase >= 7 ? phase - 7 : 0));
        CHECK(gpuBindCalls == binds + post && gpuUnbindCalls == unbinds + post);
        CHECK(stage_parent[0x1e650/4] == (phase >= 8 ? 1u : 0u) &&
              !sim_packets && !shared.claimed && !dma_step &&
              !live_iovas && !live_mdls && !mock_fw_live && !votes.active && !shared.ddr.gpu_owner &&
              serviceSends == 4 + 2 * (serviceMode - 4) && !servicePeak && !hw.bad_order);
    }
    serviceMode = 0;
    RtlZeroMemory(&votes, sizeof(votes));
    puts("PASS: 84 DDR/CX-AHB-CX failures, six before physical DMA allocation, then bind, CM3, HFI and final ACK before ZAP");
    RtlZeroMemory(stage_parent,sizeof(stage_parent));
    votes.down_after = 25; /* CX stays down at the first post-CM3 sample. */
    CHECK(callbacks.DxgkDdiStartDevice(device,&start,&ddi,&sources,&children)==STATUS_IO_DEVICE_ERROR);
    CHECK(live_iovas==6 && dma_step==3 && votes.active==3 && shared.claimed && servicePeak);
    CHECK(!stage_parent[0x1e000/4] && !stage_parent[0x1e618/4] && !hw.bad_order);
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_IO_DEVICE_ERROR);
    CHECK(!stage_parent[0x1e000/4] && live_iovas==6 && servicePeak && votes.active==3);
    votes.down_after = 0;
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_SUCCESS);
    CHECK(stage_parent[0x1e000/4]==1 && !live_iovas && !dma_step && !votes.active &&
          !shared.claimed && !servicePeak && !hw.bad_order);
    puts("PASS: sustained CX loss blocks reset and retains four mappings through Stop until bus recovery");
    RtlZeroMemory(&votes,sizeof(votes));
    PVOID saved_adapter = power_adapter;
    unsigned saved_transitions = transitions;
    power_adapter = device;
    PDXGKDDISETPOWERCOMPONENTFSTATE move = callbacks.DxgkDdiSetPowerComponentFState;
    CHECK(move(device,1,0)==STATUS_SUCCESS);
    RtlZeroMemory(stage_parent,sizeof(stage_parent));
    RtlZeroMemory(stage_gpu,sizeof(stage_gpu));
    CHECK(callbacks.DxgkDdiStartDevice(device,&start,&ddi,&sources,&children)==STATUS_SUCCESS);
    const uint64_t firstActive = shared.ddr.gpu_confirmed;
    CHECK(firstActive==serviceKey && servicePeak==1171875000 && sim_ack==6);
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_SUCCESS && !servicePeak);
    CHECK(move(device,1,1)==STATUS_SUCCESS && move(device,1,0)==STATUS_SUCCESS);
    previousActiveKey = firstActive;
    RtlZeroMemory(stage_parent,sizeof(stage_parent));
    RtlZeroMemory(stage_gpu,sizeof(stage_gpu));
    sim_packets = sim_ack = 0;
    CHECK(callbacks.DxgkDdiStartDevice(device,&start,&ddi,&sources,&children)==STATUS_IO_DEVICE_ERROR);
    CHECK(serviceKey==firstActive+2 && servicePeak==1171875000 && shared.ddr.armed &&
          !dma_step && !live_iovas && !sim_ack && !sim_packets && !stage_parent[0x1e618/4]);
    previousActiveKey = 0;
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_SUCCESS && !servicePeak);
    CHECK(callbacks.DxgkDdiStartDevice(device,&start,&ddi,&sources,&children)==STATUS_SUCCESS);
    CHECK(shared.ddr.gpu_confirmed==firstActive+4 && sim_ack==6 && sim_packets==2);
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_SUCCESS && !servicePeak);
    CHECK(move(device,1,1)==STATUS_SUCCESS && transitions==saved_transitions+4);
    power_adapter = saved_adapter;
    transitions = saved_transitions;
    puts("PASS: F0-F1-F0, stale same-peak DDR receipt rejected before DMA, fresh retry reaches six HFI ACKs and CP");
    CHECK(callbacks.DxgkDdiRemoveDevice(device) == STATUS_SUCCESS);
    CHECK(!EnterLedger(&hw));
    CHECK(ElishDrainPlatform(&shared) == STATUS_SUCCESS && !shared.ddr.enabled);
    LeaveLedger(&hw);
    CHECK(!servicePeak && !hw.bad_order && triggers == oldTriggers && owner_pins == 26 &&
          !votes.active && !live_mdls && !mock_fw_live && mmuPins == mmuReturns);
    puts("PASS: shared DDR service WDDM, busy, ambiguous send, stale key, wrong peak, late ACK, no direct APSS");
    /* A fresh DDR service client and a dedicated HAL domain. */
    static ElishPlatformOwner halClient;
    ElishPlatformGrant hg = g;
    CHECK(!EnterLedger(&hw));
    serviceKey = serviceSends = 0;
    CHECK(ElishInitHalServicePlatform(&halClient,&hg,&service)==STATUS_INVALID_PARAMETER);
    hg.api = &wdk_map.api;
    CHECK(ElishInitHalServicePlatform(&halClient,&hg,&service)==STATUS_INVALID_PARAMETER);
    hg.domain = wdk_map.domain;
    CHECK(ElishInitHalServicePlatform(&halClient,&hg,NULL)==STATUS_INVALID_PARAMETER);
    hg.apss.owner = &hw;
    CHECK(ElishInitHalServicePlatform(&halClient,&hg,&service)==STATUS_INVALID_PARAMETER);
    hg.apss.owner = NULL;
    CHECK(!halClient.consumed && ElishInitHalServicePlatform(&halClient,&hg,&service)==STATUS_SUCCESS);
    CHECK(halClient.gmu.domain==hg.domain && !halClient.provider.pin && !halClient.apss.initialized);
    LeaveLedger(&hw);
    linkedPublisher = &halClient.publisher;
    active_ledger = &halClient.ddr;
    owner_board = &halClient.port.board;
    device = NULL;
    RtlZeroMemory(&votes,sizeof(votes));
    RtlZeroMemory(stage_parent,sizeof(stage_parent));
    RtlZeroMemory(stage_gpu,sizeof(stage_gpu));
    sim_packets = sim_ack = 0;
    CHECK(callbacks.DxgkDdiAddDevice(&mock_pdo,&device)==STATUS_SUCCESS && device);
    serviceMode = 2;
    CHECK(callbacks.DxgkDdiStartDevice(device,&start,&ddi,&sources,&children)==STATUS_IO_DEVICE_ERROR);
    CHECK(serviceSends==1 && halClient.ddr.armed && !dma_step && !live_iovas && !sim_ack);
    serviceMode = 0;
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_SUCCESS && serviceSends==2 && !servicePeak);
    CHECK(callbacks.DxgkDdiStartDevice(device,&start,&ddi,&sources,&children)==STATUS_SUCCESS);
    CHECK(live_iovas==6 && live_mdls==6 && sim_ack==6 && sim_packets==2 && serviceSends==3);
    const unsigned beforeHalUnmap = unmaps;
    stall_flush = TRUE;
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_IO_DEVICE_ERROR);
    CHECK(halClient.claimed && live_iovas==5 && live_mdls==6 && dma_step==3 &&
          serviceSends==3 && servicePeak && unmaps==beforeHalUnmap+1);
    stall_flush = FALSE;
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_SUCCESS);
    CHECK(!live_iovas && !live_mdls && !dma_step && !servicePeak && serviceSends==4 &&
          unmaps==beforeHalUnmap+6 && !hw.bad_order && owner_pins==26 && triggers==oldTriggers);
    CHECK(callbacks.DxgkDdiRemoveDevice(device)==STATUS_SUCCESS);
    CHECK(!EnterLedger(&hw));
    CHECK(ElishDrainPlatform(&halClient)==STATUS_SUCCESS && halClient.gmu.retired && !halClient.ddr.enabled);
    LeaveLedger(&hw);
    puts("PASS: WDDM shared DDR + HAL GMU, stale ACK blocks DMA, six HFI ACKs, CP, flush retry without double unmap or direct APSS");
    static ElishGpu0 filter;
    static ElishDdrOwner aggregate;
    static ElishPlatformOwner halLinked, rejected, duplicate;
    CHECK(!EnterLedger(&hw));
    static ElishApssWdk sharedApss;
    ElishRpmhIo sharedIo = {0};
    const ElishApssReservation reservation = {&hw, 0, PlatformPin, PlatformUnpin};
    CHECK(ElishInitApssWdk(&sharedApss, &reservation, &sharedIo) == STATUS_SUCCESS);
    CHECK(!elish_ddr_owner_init(&aggregate, &sharedIo, &g.lock, clients, ELISH_DDR_MAX, applied));
    ElishPlatformGrant bad = g;
    bad.lock.context = &aggregate;
    CHECK(ElishConnectPlatformLocked(&rejected,&bad,&provider,&aggregate)==STATUS_INVALID_PARAMETER);
    CHECK(ElishConnectPlatformLocked(&rejected,&hg,&provider,&aggregate)==STATUS_INVALID_PARAMETER);
    CHECK(ElishConnectPlatformLocked(&rejected,&g,NULL,&aggregate)==STATUS_INVALID_PARAMETER);
    bad = g;
    bad.bank = 0;
    CHECK(ElishConnectPlatformLocked(&rejected,&bad,&provider,&aggregate)==STATUS_INVALID_PARAMETER);
    CHECK(!aggregate.gpu_owner && !rejected.shared_gpu.ledger && !rejected.publisher.profile);
    CHECK(ElishConnectPlatformLocked(&halLinked,&hg,NULL,&aggregate)==STATUS_SUCCESS);
    CHECK(halLinked.gmu.domain==hg.domain && aggregate.gpu_owner==&halLinked.shared_gpu);
    CHECK(ElishDrainPlatform(&halLinked)==STATUS_SUCCESS && !aggregate.gpu_owner);
    g.late.map = SimMapIb;
    g.late.unmap = SimUnmapIb;
    linkedPublisher = &filter.owner.publisher;
    device = NULL;
    CHECK(callbacks.DxgkDdiAddDevice(&mock_pdo, &device) == STATUS_SUCCESS && device);
    CHECK(!filter.owner.publisher.references && !((ElishRenderAdapter *)device)->runtime_ready);
    filter.owner.publisher.profile = &rejected.profile;
    CHECK(callbacks.DxgkDdiStartDevice(device,&start,&ddi,&sources,&children)==STATUS_INVALID_PARAMETER);
    CHECK(!filter.owner.publisher.references && !qobjects && !((ElishRenderAdapter *)device)->runtime_ready);
    filter.owner.publisher.profile = NULL;
    provider.ops.map_internal=SimAssigned;
    g.hfi=g.log=0;
    mdl_buffers[4]=gmu_log;
    mdl_buffers[5]=gmu_hfi;
    LeaveLedger(&hw);
    testGrant=(ElishGrantInterface){{sizeof(testGrant),ELISH_GRANT_VERSION,&hw,
               HoldTestGrant,ReturnTestGrant},&g,&provider,&aggregate};
    MockResourceList bus=resources;
    CM_PARTIAL_RESOURCE_DESCRIPTOR *rows=bus.header.List[0].PartialResourceList.PartialDescriptors;
    rows[2].u.Interrupt.Vector=0x73;
    rows[5].u.Interrupt.Vector=0x14d;
    rows[12].u.Interrupt.Vector=0xce;
    rows[13].u.Interrupt.Vector=0xcf;
    CHECK(ElishGpu0Start(&filter,&mock_pdo,&mock_pdo,&bus.header,&resources.header,FetchTestGrant)
          ==STATUS_DEVICE_CONFIGURATION_ERROR && grantQueries==1 && !grantCount);
    rows[5].u.Interrupt.Vector=0x14c;
    CHECK(ElishGpu0Start(&filter,&mock_pdo,&mmu1_pdo,&bus.header,&resources.header,FetchTestGrant)
          ==STATUS_NOT_SUPPORTED && !grantCount);
    CHECK(ElishGpu0Start(&filter,&mmu1_pdo,&mock_pdo,&bus.header,&resources.header,FetchTestGrant)
          ==STATUS_INVALID_PARAMETER && !grantCount && !filter.online);
    ElishPlatformGrant invalidHal=hg;
    invalidHal.reset_owner=NULL;
    testGrant.grant=&invalidHal;
    testGrant.provider=NULL;
    CHECK(ElishGpu0Start(&filter,&mock_pdo,&mock_pdo,&bus.header,&resources.header,FetchTestGrant)
          ==STATUS_INVALID_PARAMETER && !grantCount && !filter.owner.consumed && !aggregate.gpu_owner);
    testGrant.grant=&g;
    testGrant.provider=&provider;
    mmuHeaderStatus=STATUS_NOT_SUPPORTED;
    CHECK(ElishGpu0Start(&filter,&mock_pdo,&mock_pdo,&bus.header,&resources.header,FetchTestGrant)
          ==STATUS_DEVICE_CONFIGURATION_ERROR && !grantCount && !aggregate.gpu_owner && !filter.online);
    mmuHeaderStatus=STATUS_SUCCESS;
    CHECK(ElishGpu0OptionalStartStatus(&filter,STATUS_SUCCESS,STATUS_DEVICE_CONFIGURATION_ERROR)==STATUS_SUCCESS);
    CHECK(ElishGpu0OptionalStartStatus(&filter,STATUS_SUCCESS,STATUS_NOT_SUPPORTED)==STATUS_SUCCESS);
    CHECK(ElishGpu0OptionalStartStatus(&filter,STATUS_IO_DEVICE_ERROR,STATUS_NOT_SUPPORTED)==STATUS_IO_DEVICE_ERROR);
    filter.owner.shared_gpu.ledger=&aggregate;
    CHECK(ElishGpu0OptionalStartStatus(&filter,STATUS_SUCCESS,STATUS_DEVICE_BUSY)==STATUS_DEVICE_BUSY);
    filter.owner.shared_gpu.ledger=NULL;
    const ElishConfigVotes configVotes={&hw,BeginVotes,FinishVotes};
    CHECK(!EnterLedger(&hw));
    CHECK(ElishInitBoardSourceLocked(&sourceGpu,&g,&provider,&aggregate,&sharedApss,&configVotes)==STATUS_SUCCESS);
    LeaveLedger(&hw);
    answerFromBoard=TRUE;
    {
        IO_STACK_LOCATION query={0};
        ElishGrantInterface outGrant={0};
        query.MajorFunction=IRP_MJ_PNP;
        query.MinorFunction=IRP_MN_QUERY_INTERFACE;
        query.Parameters.QueryInterface.InterfaceType=&ElishGrantGuid;
        query.Parameters.QueryInterface.Size=sizeof(outGrant);
        query.Parameters.QueryInterface.Interface=&outGrant.header;
        query.Parameters.QueryInterface.Version=ELISH_GRANT_VERSION;
        CHECK(ElishAnswerBoardGrant(&sourceGpu,&mmu1_pdo,&query)==STATUS_INVALID_PARAMETER);
        ++query.Parameters.QueryInterface.Version;
        CHECK(ElishAnswerBoardGrant(&sourceGpu,&mock_pdo,&query)==STATUS_NOT_SUPPORTED);
        CHECK(!sourceGpu.refs && !outGrant.header.Context);
        puts("PASS: board grant rejects foreign PDO and version without reference");
    }
    puts("PASS: missing MMU1 v1 rejects provider and drops grant before DDR ownership");
    CHECK(ElishGpu0Start(&filter,&mock_pdo,&mock_pdo,&bus.header,&resources.header,FetchTestGrant)
          ==STATUS_SUCCESS && sourceGpu.refs==1 && filter.online);
    ElishGpu0Offline(&filter);
    CHECK(ElishGpu0Query(&filter,NULL)==STATUS_NOT_SUPPORTED);
    CHECK(filter.owner.port.claim(&filter.owner.port)==STATUS_INVALID_DEVICE_STATE);
    CM_PARTIAL_RESOURCE_DESCRIPTOR *gfx=&resources.header.List[0].PartialResourceList.PartialDescriptors[5];
    ++gfx->u.Interrupt.Vector;
    CHECK(ElishGpu0Start(&filter,&mock_pdo,&mock_pdo,&bus.header,&resources.header,FetchTestGrant)
          ==STATUS_DEVICE_CONFIGURATION_ERROR && sourceGpu.refs==1 && !filter.online);
    CHECK(ElishGpu0OptionalStartStatus(&filter,STATUS_SUCCESS,STATUS_DEVICE_CONFIGURATION_ERROR)==STATUS_SUCCESS);
    CHECK(!sourceGpu.refs && !filter.pdo && !filter.owner.ready && !filter.lease.grant && !aggregate.gpu_owner);
    --gfx->u.Interrupt.Vector;
    CHECK(ElishGpu0Start(&filter,&mock_pdo,&mock_pdo,&bus.header,&resources.header,FetchTestGrant)
          ==STATUS_SUCCESS && sourceGpu.refs==1 && filter.online);
    ElishRuntimeInterface probeBinding={0};
    IO_STACK_LOCATION request={0};
    request.MajorFunction=IRP_MJ_PNP;
    request.MinorFunction=IRP_MN_QUERY_INTERFACE;
    request.Parameters.QueryInterface.InterfaceType=&ElishRuntimeGuid;
    request.Parameters.QueryInterface.Size=sizeof(probeBinding);
    request.Parameters.QueryInterface.Version=ELISH_RUNTIME_VERSION;
    request.Parameters.QueryInterface.Interface=&probeBinding.header;
    CHECK(ElishGpu0Query(&filter,&request)==STATUS_SUCCESS && probeBinding.profile==&filter.owner.profile);
    CHECK(ElishGpu0Drain(&filter)==STATUS_DEVICE_BUSY && sourceGpu.refs==1 && !filter.online);
    CHECK(ElishGpu0OptionalStartStatus(&filter,STATUS_SUCCESS,STATUS_NOT_SUPPORTED)==STATUS_NOT_SUPPORTED);
    CHECK(sourceGpu.refs==1 && filter.owner.ready && filter.lease.grant && filter.pdo);
    puts("PASS: optional GPU0 preserves base START after idle IRQ rebalance drain, rejects live runtime and pending rollback");
    ElishReleaseRuntime(&probeBinding);
    CHECK(ElishGpu0Start(&filter,&mock_pdo,&mock_pdo,&bus.header,&resources.header,FetchTestGrant)
          ==STATUS_SUCCESS && sourceGpu.refs==1 && filter.online);
    CHECK(!EnterLedger(&hw));
    CHECK(ElishConnectPlatformLocked(&duplicate,&g,&provider,&aggregate)==STATUS_DEVICE_BUSY);
    CHECK(ElishRetireBoardSourceLocked(&sourceGpu)==STATUS_DEVICE_BUSY);
    CHECK(ElishRetireApssWdk(&sharedApss)==STATUS_DEVICE_BUSY);
    CHECK(!duplicate.publisher.profile && !duplicate.shared_gpu.ledger && aggregate.gpu_owner==&filter.owner.shared_gpu);
    LeaveLedger(&hw);
    active_ledger = &filter.owner.ddr;
    owner_board = &filter.owner.port.board;
    for (configFault=1;configFault<=4;) {
        const unsigned fault=configFault;
        ElishPoweredDomain checkPower={0};
        const unsigned sent=configTriggers;
        CHECK(stage_ops.start_power(&checkPower,&sourceGpu.grant.power)==A650_POWER_START_RETAINED);
        CHECK(votes.active==1 && !live_iovas && !dma_step && !aggregate.armed && !sourceGpu.active);
        if (fault==4) {
            CHECK(configPinned && configKey && configTriggers==sent && rpmh_regs[4]==3);
            CHECK(stage_ops.stop_power(&checkPower)!=0 && configPinned && votes.active==1);
        } else if (fault==1) {
            CHECK(!configPinned && !configKey && configCancels==1 && configTriggers==sent);
        } else {
            CHECK(configPinned && configKey && configTriggers==sent+1 && sourceGpu.tx.commands==2);
            unsigned blockedSlot=9;
            uint32_t rejectedRead=0;
            CHECK(sharedIo.claim(sharedIo.context,configKey,&blockedSlot) && blockedSlot==9);
            CHECK(sharedIo.read(sharedIo.context,4,&rejectedRead));
            CHECK(sharedIo.write(sharedIo.context,0x1c,0));
            sharedIo.finish(sharedIo.context,configKey,0);
            CHECK(configPinned && sharedApss.config_route);
            CHECK(elish_rpmh_ddr_poll(&sourceGpu.tx,1)==ELISH_RPMH_INVALID);
            CHECK(elish_rpmh_cfg_cancel_unsubmitted(&sourceGpu.tx)==ELISH_RPMH_INVALID);
            CHECK(stage_ops.stop_power(&checkPower)!=0 && configPinned && configTriggers==sent+1);
            CHECK(sourceGpu.io.write(sourceGpu.io.context,0x34,0x50000));
            CHECK(sourceGpu.io.write(sourceGpu.io.context,0x1c,7));
            CHECK(sourceGpu.io.write(sourceGpu.io.context,0x60,0x60000001));
            if (fault==2) CHECK(sourceGpu.tx.incomplete_mask==2);
            rpmh_regs[1]|=1;
            rpmh_regs[0x50/4]=0x10100;
        }
        configFault=0;
        CHECK(!stage_ops.stop_power(&checkPower) && !votes.active && !configKey && !configPinned);
        CHECK(configTriggers==sent+((fault==1 || fault==4) ? 0u : 2u));
        if (fault==4) CHECK(!rpmh_regs[4] && configCancels==2);
        configFault=fault+1;
    }
    configFault=0;
    puts("PASS: invalid SN11, missing CN0, late IRQ and WAIT readback, verified pre-trigger cancel");
    delay_ack = TRUE;
    CHECK(callbacks.DxgkDdiStartDevice(device, &start, &ddi, &sources, &children) == STATUS_IO_DEVICE_ERROR);
    CHECK(filter.owner.publisher.references == 1 && !qobjects && ((ElishRenderAdapter *)device)->runtime_ready);
    puts("PASS: late MMU1/DDR publisher after AddDevice, malformed profile rejected, StartDevice rebound once");
    CHECK(aggregate.armed && filter.owner.ddr.armed && !dma_step && triggers == oldTriggers + 1);
    {
        unsigned blockedSlot=9;
        CHECK(sourceGpu.io.claim(sourceGpu.io.context,1,&blockedSlot) && blockedSlot==9);
        CHECK(sourceGpu.io.write(sourceGpu.io.context,0x1c,0));
        sourceGpu.io.finish(sourceGpu.io.context,1,0);
        CHECK(!sharedApss.config_route && sharedApss.token==1);
        puts("PASS: single APSS slot rejects cross-route claim, write and finish with matching token");
    }
    CHECK(!EnterLedger(&hw));
    CHECK(ElishDrainPlatform(&filter.owner)==STATUS_DEVICE_BUSY && aggregate.gpu_owner==&filter.owner.shared_gpu);
    LeaveLedger(&hw);
    ElishApssCompletion gpuNotice, usbNotice;
    CHECK(!EnterLedger(&hw));
    CHECK(ElishCaptureApssLocked(&sharedApss,&aggregate,1,ELISH_DDR_GPU,&gpuNotice)==STATUS_SUCCESS);
    LeaveLedger(&hw);
    CHECK(ElishCompleteApssDdr(&sharedApss, &aggregate, &gpuNotice) == STATUS_DEVICE_BUSY);
    CompleteSlot();
    CHECK(ElishCompleteApssDdr(&sharedApss, &aggregate, &gpuNotice) == STATUS_SUCCESS);
    CHECK(!EnterLedger(&hw));
    CHECK(elish_ddr_owner_set_locked(&aggregate, 2, ELISH_DDR_USB, 5400000, 900000000, 0x40) == ELISH_DDR_PENDING);
    CHECK(ElishCaptureApssLocked(&sharedApss,&aggregate,2,ELISH_DDR_USB,&gpuNotice)==STATUS_DEVICE_BUSY);
    CHECK(ElishCaptureApssLocked(&sharedApss,&aggregate,2,ELISH_DDR_USB,&usbNotice)==STATUS_SUCCESS);
    LeaveLedger(&hw);
    CHECK(callbacks.DxgkDdiStopDevice(device) == STATUS_IO_DEVICE_ERROR);
    CHECK(aggregate.armed && aggregate.pending.id == ELISH_DDR_USB && triggers == oldTriggers + 2);
    CompleteSlot();
    const unsigned beforeUsb = irqClears;
    CHECK(ElishCompleteApssDdr(&sharedApss, &aggregate, &gpuNotice) == STATUS_INVALID_DEVICE_STATE);
    CHECK(aggregate.armed && irqClears == beforeUsb && aggregate.gpu_confirmed == 1);
    CHECK(ElishCompleteApssDdr(&sharedApss, &aggregate, &usbNotice) == STATUS_SUCCESS);
    CHECK(irqClears == beforeUsb + 1 && aggregate.gpu_confirmed == 1);
    CHECK(ElishReleaseApssNotice(&sharedApss,&usbNotice)==STATUS_SUCCESS);
    CHECK(ElishRetireApssWdk(&sharedApss)==STATUS_DEVICE_BUSY);
    CHECK(ElishReleaseApssNotice(&sharedApss,&gpuNotice)==STATUS_SUCCESS);
    puts("PASS: deferred APSS completion ignores stale GPU notice on reused USB slot");
    delay_ack = FALSE;
    CHECK(callbacks.DxgkDdiStopDevice(device) == STATUS_SUCCESS && triggers == oldTriggers + 3);
    CHECK(filter.owner.shared_gpu.client_key == 2 && filter.owner.shared_gpu.ledger_key == 3 && aggregate.gpu_confirmed == 3);
    RtlZeroMemory(stage_parent, sizeof(stage_parent));
    RtlZeroMemory(stage_gpu, sizeof(stage_gpu));
    sim_packets = 0;
    CHECK(callbacks.DxgkDdiStartDevice(device, &start, &ddi, &sources, &children) == STATUS_SUCCESS);
    CHECK(sim_packets == 2 && sim_ack == 6 && live_iovas == 6 && aggregate.clients[0].peak == 1171875000);
    CHECK(stage_parent[0x1e400/4]==0x60001003 && stage_parent[0x1e614/4]==0x60005000);
    CHECK(gmu_hfi[7]==0x60005000+4*MOCK_CMD && gmu_hfi[19]==0x60005000+4*MOCK_ACK);
#ifndef ELISH_DUAL_HFI
    CHECK(gmu_hfi[31]==0x600070b0);
#endif
    CHECK(filter.owner.port.irq.vector && filter.owner.port.irq.affinity && stage_gpu[A650_RBBM_INT_MASK]==0x100200u);
    MDL linkedMdl;
    HANDLE linkedDevice = NULL;
    DXGKARG_SUBMITCOMMANDVIRTUAL linkedSubmit = {0};
    DXGKARG_QUERYCURRENTFENCE linkedFence = {0};
    DXGKARG_BUILDPAGINGBUFFER linkedUnmap = {0};
    CHECK(!CreateTestOwner(device,&linkedDevice,&linkedSubmit.hContext));
    MmInitializeMdl(&linkedMdl,command_pages,sizeof(command_pages));
    CHECK(MapPages(device,&linkedMdl,0,1)==STATUS_SUCCESS);
    linkedSubmit.DmaBufferVirtualAddress=A650_APERTURE_BASE;
    linkedSubmit.DmaBufferSize=24;
    linkedSubmit.SubmissionFenceId=43;
    const unsigned noticesBefore=hw.notifications, dpcsBefore=hw.notified_dpcs;
    const ULONG wp=stage_gpu[A650_CP_RB_WPTR];
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(device,&linkedSubmit)==STATUS_SUCCESS);
    CHECK(stage_gpu[A650_CP_RB_WPTR]==wp+9 && !*filter.owner.port.board.gpu.dma.fence_cpu);
    CHECK(callbacks.DxgkDdiQueryCurrentFence(device,&linkedFence)==STATUS_SUCCESS && !linkedFence.CurrentFence);
    /* The simulated GPU consumes the IB and publishes the first sequence. */
    stage_gpu[A650_CP_RB_RPTR]=wp+9;
    *filter.owner.port.board.gpu.dma.fence_cpu=1;
    stage_gpu[A650_RBBM_INT_STATUS]=A650_IRQ_CACHE_FLUSH_TS;
    CHECK(!callbacks.DxgkDdiInterruptRoutine(device,1));
    CHECK(hw.notifications==noticesBefore);
    CHECK(callbacks.DxgkDdiInterruptRoutine(device,0));
    CHECK(stage_gpu[A650_RBBM_INT_CLEAR]==A650_IRQ_CACHE_FLUSH_TS);
    stage_gpu[A650_RBBM_INT_STATUS]=0;
    callbacks.DxgkDdiDpcRoutine(device);
    CHECK(hw.notifications==noticesBefore+1 && hw.last_id==43 && hw.last_type==DXGK_INTERRUPT_DMA_COMPLETED &&
          hw.notified_dpcs==dpcsBefore+1);
    CHECK(callbacks.DxgkDdiQueryCurrentFence(device,&linkedFence)==STATUS_SUCCESS && linkedFence.CurrentFence==43);
    linkedUnmap.Operation=DXGK_OPERATION_UNMAP_APERTURE_SEGMENT;
    linkedUnmap.UnmapApertureSegment.SegmentId=A650_APERTURE_SEGMENT;
    linkedUnmap.UnmapApertureSegment.NumberOfPages=1;
    linkedUnmap.UnmapApertureSegment.DummyPage.QuadPart=0x200000;
    CHECK(callbacks.DxgkDdiBuildPagingBuffer(device,&linkedUnmap)==STATUS_SUCCESS && linkedEngine.dummy==0x200000);
    CHECK(callbacks.DxgkDdiDestroyContext(linkedSubmit.hContext)==STATUS_SUCCESS);
    CHECK(callbacks.DxgkDdiDestroyDevice(linkedDevice)==STATUS_SUCCESS);
    puts("PASS: linked WDDM IB, WPTR +9, simulated fence 1 -> IRQ -> DPC -> Windows fence 43 -> unmap");
    puts("PASS: single platform connect, DDR bridge -> MMU1 -> DMA -> HFI -> CP IRQ, no second GPU owner");
    const unsigned plannedClear = irqClears + 1;
    failClearRead = plannedClear;
    CHECK(callbacks.DxgkDdiStopDevice(device) == STATUS_IO_DEVICE_ERROR);
    CHECK(!failClearRead && irqClears == plannedClear && triggers == oldTriggers + 5 &&
          aggregate.transaction.state == ELISH_RPMH_VERIFY_IRQ && aggregate.transaction.token == 5 &&
          aggregate.armed && filter.owner.ddr.armed && filter.owner.claimed && votes.active == 3 &&
          !live_iovas && !dma_step && aggregate.gpu_confirmed == 4 && filter.owner.ddr.gpu_confirmed == 3);
    CHECK(callbacks.DxgkDdiStopDevice(device) == STATUS_SUCCESS);
    CHECK(irqClears == plannedClear && !aggregate.armed && !filter.owner.ddr.armed && !filter.owner.claimed);
    {
        PVOID cxToken=NULL;
        configFault=5;
        CHECK(BoardAcquire(&sourceGpu,ElishCxF0,&cxToken)==STATUS_DEVICE_CONFIGURATION_ERROR);
        CHECK(cxToken && configTriggers==8 && !configKey && !sourceGpu.active);
        CHECK(BoardRelease(&sourceGpu,ElishCxF0,cxToken)==STATUS_SUCCESS);
        configFault=0;
        CHECK(BoardAcquire(&sourceGpu,ElishCxF0,&cxToken)==STATUS_SUCCESS);
        configFault=6;
        CHECK(BoardRelease(&sourceGpu,ElishCxF0,cxToken)!=STATUS_SUCCESS);
        CHECK(sourceGpu.active && !configKey && sourceGpu.last!=UINT64_MAX && configTriggers==9);
        configFault=5;
        CHECK(BoardRelease(&sourceGpu,ElishCxF0,cxToken)==STATUS_SUCCESS);
        CHECK(sourceGpu.last==UINT64_MAX && !sourceGpu.active && !votes.active);
        configFault=0;
        puts("PASS: last key reserved for release and reused after pin refusal");
    }
    CHECK(ElishGpu0Drain(&filter)==STATUS_DEVICE_BUSY && sourceGpu.refs==1 && !filter.online);
    puts("PASS: StopDevice retries IRQ readback through shared DDR owner, power retained, no second clear");
    RuntimeReference(&filter.owner.publisher);
    CHECK(ElishArmLastRelease(&filter.owner.publisher,CountFinalDrain,&finalNotices));
    CHECK(callbacks.DxgkDdiRemoveDevice(device) == STATUS_SUCCESS);
    CHECK(!finalNotices && sourceGpu.refs==1 && ElishGpu0Drain(&filter)==STATUS_DEVICE_BUSY);
    RuntimeDereference(&filter.owner.publisher);
    CHECK(finalNotices==1 && !ElishArmLastRelease(&filter.owner.publisher,CountFinalDrain,&finalNotices));
    puts("PASS: late last interface drop schedules one final drain without polling references");
    CHECK(ElishGpu0Drain(&filter)==STATUS_SUCCESS && !filter.owner.shared_gpu.ledger && !sourceGpu.refs && !filter.online);
    CHECK(ElishGpu0Drain(&filter)==STATUS_SUCCESS && !sourceGpu.refs);
    puts("PASS: GPU0 lower raw GSI, absent grant, foreign PDO, v12 query, stop, changed IRQ, restart and final drain");
    CHECK(!EnterLedger(&hw));
    mdl_buffers[4]=gmu_hfi;
    mdl_buffers[5]=gmu_log;
    puts("PASS: assigned log and HFI addresses reach CM3 registers and all three FWT4B queues");
    CHECK(ElishRetireBoardSourceLocked(&sourceGpu)==STATUS_SUCCESS);
    CHECK(ElishRetireApssWdk(&sharedApss) == STATUS_SUCCESS && owner_pins == 31 && owner_unpins == 31);
    LeaveLedger(&hw);
    CHECK(!aggregate.gpu_owner && !aggregate.clients[0].peak && aggregate.clients[3].peak == 900000000 &&
          aggregate.gpu_confirmed == 5 && filter.owner.ddr.gpu_confirmed == 4 && triggers == oldTriggers + 5);
    CHECK(lastDdr[0] == (0x60000000u | (5u << 14) | 1333u) &&
          lastDdr[1] == (0x60000000u | (4u << 14) | 900u) &&
          lastDdr[2] == 0x60000048u && !hw.bad_order && !live_iovas && !votes.active);
    CHECK(configTriggers==10 && configCommits==10 && !configKey && !configPinned &&
          priorConfig[0]==0x60000007 && priorConfig[1]==0x60000005);
    puts("PASS: board grant -> CX -> SN11/CN0 -> MMU1 -> GX -> shared DDR -> HFI -> IRQ -> fresh peer votes");
    puts("PASS: WDDM -> shared owner -> RPMh, USB interleaving, 4 GPU receipts / 5 aggregate requests, peer MC0 SH0 ACV preserved");
    static ElishGpu0 remoteGpu;
    CHECK(!TestOob());
    hg.gx_oob=TRUE;
    hg.late.confirm_gx_hold=NULL;
    hg.api=NULL;
    hg.domain=NULL;
    hg.stream=&testStream;
    static ElishDdrOwner remoteLedger;
    const ElishConfigService cfgSvc={&hw,SubmitConfigRequest,ReadConfigRequest};
    serviceKey=serviceSends=serviceMode=0;
    CHECK(!EnterLedger(&hw));
    CHECK(!elish_ddr_service_init(&remoteLedger,&service,&hg.lock));
    remoteMask=1;
    CHECK(ElishInitServiceBoardLocked(&serviceBoard,&hg,NULL,&remoteLedger,&cfgSvc)==STATUS_DEVICE_BUSY);
    remoteMask=0;
    CHECK(ElishInitServiceBoardLocked(&serviceBoard,&hg,NULL,&remoteLedger,&cfgSvc)==STATUS_SUCCESS);
    LeaveLedger(&hw);
    answerSource=&serviceBoard;
    CHECK(ElishGpu0Start(&remoteGpu,&mock_pdo,&mock_pdo,&bus.header,&resources.header,FetchTestGrant)==STATUS_SUCCESS);
    CHECK(serviceBoard.refs==1 && !serviceBoard.config && !remoteGpu.owner.apss.initialized);
    linkedPublisher=&remoteGpu.owner.publisher;
    active_ledger=&remoteGpu.owner.ddr;
    owner_board=&remoteGpu.owner.port.board;
    device=NULL;
    RtlZeroMemory(&votes,sizeof(votes));
    RtlZeroMemory(stage_parent,sizeof(stage_parent));
    RtlZeroMemory(stage_gpu,sizeof(stage_gpu));
    sim_packets=sim_ack=0;
    CHECK(callbacks.DxgkDdiAddDevice(&mock_pdo,&device)==STATUS_SUCCESS && device);
    remoteKey=42; /* Another client lifetime completed before our first request. */
    remoteFault=1;
    CHECK(callbacks.DxgkDdiStartDevice(device,&start,&ddi,&sources,&children)==STATUS_IO_DEVICE_ERROR);
    CHECK(remoteSends==1 && votes.active==1 && !serviceSends && !dma_step && !live_iovas);
    for (remoteFault=2;remoteFault<=3;++remoteFault) {
        CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_IO_DEVICE_ERROR);
        CHECK(remoteSends==1 && votes.active==1 && !serviceSends);
    }
    remoteFault=4;
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_IO_DEVICE_ERROR && votes.active==1 && remoteSends==1);
    remoteFault=0;
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_SUCCESS && remoteSends==2 && !votes.active);
    serviceMode=1;
    CHECK(callbacks.DxgkDdiStartDevice(device,&start,&ddi,&sources,&children)==STATUS_IO_DEVICE_ERROR);
    CHECK(serviceSends==1 && remoteLedger.armed && !dma_step && !live_iovas && votes.active==3);
    serviceMode=0;
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_SUCCESS && serviceSends==2);
    remoteFault=6;
    const unsigned beforeCfgLoss=dma_create_calls;
    CHECK(callbacks.DxgkDdiStartDevice(device,&start,&ddi,&sources,&children)==STATUS_IO_DEVICE_ERROR);
    CHECK(serviceSends==4 && !servicePeak && !live_iovas && !dma_step && !sim_ack &&
          dma_create_calls==beforeCfgLoss && !votes.active && !remoteMask && !remoteGpu.owner.claimed);
    remoteFault=0;
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_SUCCESS && !servicePeak && !votes.active);
    puts("PASS: config receipt lost during DDR wait blocks DMA before first allocation");
    CHECK(callbacks.DxgkDdiStartDevice(device,&start,&ddi,&sources,&children)==STATUS_SUCCESS);
    CHECK(serviceSends==5 && remoteSends==7 && live_iovas==6 && sim_ack==6 && sim_packets==2);
    CHECK(halStage==3 && remoteGpu.owner.gmu.attached && remoteGpu.owner.gmu.domain==wdk_map.domain);
    CHECK(oobPolls==3 && remoteGpu.owner.port.oob_state==ElishOobHeld);
    remoteFault=2;
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_IO_DEVICE_ERROR && votes.active==3 && live_iovas==6);
    CHECK(remoteGpu.owner.port.oob_state==ElishOobHeld && stage_parent[0x1e650/4]==0x40000000u);
    remoteFault=5;
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_IO_DEVICE_ERROR && votes.active==1 && remoteSends==8);
    CHECK(!remoteGpu.owner.port.oob_state && stage_parent[0x1e650/4]==0x80000000u);
    CHECK(!halStage && !remoteGpu.owner.gmu.attached && !remoteGpu.owner.gmu.device);
    puts("PASS: HFI x6 -> GPU_SET -> ACK -> ZAP -> SQE -> CP, bus loss retains hold, GPU_CLEAR on recovery");
    remoteFault=0;
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_SUCCESS && remoteSends==8 && serviceSends==6);
    oobFault=1;
    oobPolls=sim_packets=sim_ack=0;
    RtlZeroMemory(stage_parent,sizeof(stage_parent));
    RtlZeroMemory(stage_gpu,sizeof(stage_gpu));
    CHECK(callbacks.DxgkDdiStartDevice(device,&start,&ddi,&sources,&children)==STATUS_IO_TIMEOUT);
    CHECK(sim_ack==6 && !sim_packets && oobPolls==100 && !live_iovas && !votes.active &&
          !remoteGpu.owner.port.oob_state && stage_parent[0x1e650/4]==0x80000000u &&
          !stage_gpu[A650_CP_RB_CNTL] && !remoteMask && !servicePeak);
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_SUCCESS);
    oobFault=oobPolls=0;
    CHECK(callbacks.DxgkDdiStartDevice(device,&start,&ddi,&sources,&children)==STATUS_SUCCESS);
    CHECK(sim_ack==6 && sim_packets==2 && oobPolls==3);
    const unsigned beforeDetach=unmaps;
    halError=10;
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_IO_DEVICE_ERROR && halStage==3);
    CHECK(!live_iovas && !live_mdls && unmaps==beforeDetach+6 && votes.active==3 && servicePeak);
    halError=0;
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_SUCCESS && !remoteGpu.owner.port.oob_state);
    CHECK(!halStage && unmaps==beforeDetach+6 && !votes.active && !servicePeak && !halWrong);
    puts("PASS: ACPI GMU attach under reset -> six maps -> OOB -> detach retry with DDR held, no duplicate unmap");
    puts("PASS: WDDM GX timeout before CP, GPU_CLEAR and full rollback, clean restart");
    sim_five=1;
    for (reject_five=1;reject_five<=5;++reject_five) {
        oobPolls=sim_packets=sim_ack=0;
        RtlZeroMemory(stage_parent,sizeof(stage_parent));
        RtlZeroMemory(stage_gpu,sizeof(stage_gpu));
        CHECK(!NT_SUCCESS(callbacks.DxgkDdiStartDevice(device,&start,&ddi,&sources,&children)));
        CHECK(sim_ack==reject_five && !sim_packets && !oobPolls && !hw.bad_order);
        CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_SUCCESS);
        CHECK(!servicePeak && !remoteMask && !live_iovas && !live_mdls && !votes.active && !dma_step);
    }
    reject_five=0;
    CHECK(callbacks.DxgkDdiStartDevice(device,&start,&ddi,&sources,&children)==STATUS_SUCCESS);
    CHECK(sim_ack==5 && sim_packets==2 && oobPolls==3 && !hw.bad_order);
    CHECK(callbacks.DxgkDdiStopDevice(device)==STATUS_SUCCESS);
    CHECK(!servicePeak && !remoteMask && !live_iovas && !live_mdls && !votes.active && !dma_step);
    sim_five=0;
    puts("PASS: five HFI commands, each NACK drains before GX, restart -> OOB -> SQE -> CP");
    CHECK(callbacks.DxgkDdiRemoveDevice(device)==STATUS_SUCCESS);
    serviceMode=3;
    CHECK(ElishGpu0Drain(&remoteGpu)==STATUS_DEVICE_BUSY && serviceBoard.refs==1);
    serviceMode=0;
    CHECK(ElishGpu0Drain(&remoteGpu)==STATUS_SUCCESS && !serviceBoard.refs);
    CHECK(!EnterLedger(&hw));
    CHECK(ElishRetireBoardSourceLocked(&serviceBoard)==STATUS_SUCCESS);
    LeaveLedger(&hw);
    CHECK(!hw.bad_order && !votes.active && !live_iovas && !dma_step && !remoteMask && !servicePeak &&
          owner_pins==31 && owner_unpins==31 && configTriggers==10 && triggers==oldTriggers+5);
    puts("PASS: GPU0 grant -> external SN11/CN0 + DDR -> HAL GMU -> six HFI ACKs -> drain without APSS pin");
    mock_hardware_port = saved;
    owner_board = NULL;
    linkedPublisher = NULL;
    active_ledger = &test_ddr;
    native_test_image = NULL;
    native_test_sqe = NULL;
    native_test_bytes = 0;
    RtlZeroMemory(&hw, sizeof(hw));
    RtlZeroMemory(&votes, sizeof(votes));
    triggers = 0;
    puts("PASS: v12 owner -> MMU1 identity -> APSS pin -> DDR ACK -> DMA -> 6 GMU maps -> HFI -> drain, foreign vote refused");
    return 0;
}
