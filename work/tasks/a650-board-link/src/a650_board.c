#include "a650_board.h"
#include "elish_bw.h"
#include "elish_arc.h"

static BOOLEAN BoardValid(const ElishBoardConfig *c)
{
    return c && c->regs.adapter && c->regs.adapter == c->dma.adapter &&
        c->gpu.adapter == c->dma.adapter && c->gpu.bind && c->gpu.unbind &&
        c->gpu.ddr && c->gpu.peak_bps && c->dma.allocate_boot && c->dma.release_boot &&
        c->regs.start_power && c->regs.stop_power && c->regs.open && c->regs.close &&
        c->regs.start_gmu_stage && c->regs.stop_cm3 && c->power.acquire && c->power.release && c->power.sample &&
        ElishValidateGmuRequest(&c->gmu,c->hfi,c->log);
}

int ElishBoardStart(ElishBoard *b, A650EngineStage stage, const ElishBoardConfig *config,
                    const A650GmuFirmwarePlan *firmware)
{
    if (!b || b->draining || stage != b->stage + 1 ||
        (stage == A650_ENGINE_GMU) != (firmware != NULL))
        return -1;
    const ElishBoardConfig *c = &b->config;
    int result;
    switch (stage) {
    case A650_ENGINE_POWERED:
        if (!BoardValid(config))
            return -1;
        b->config = *config;
        result = c->regs.start_power(&b->power, &c->power);
        if (result && result != A650_POWER_START_RETAINED)
            return result;
        break;
    case A650_ENGINE_SMMU:
        result = ElishStartGpuMemory(&b->power, &b->gpu, &c->dma, &c->gpu,
                                     c->ring_va, c->fence_va);
        if (result && result != A650_SMMU_START_RETAINED)
            return result;
        if (!result && c->regs.open(&c->regs, &b->maps) != STATUS_SUCCESS)
            result = A650_SMMU_START_RETAINED;
        break;
    case A650_ENGINE_GMU:
        result = c->regs.start_gmu_stage(&c->regs, &b->maps, &c->gmu, c->hfi,
                                         c->log, &b->power, firmware);
        if (result && result != A650_GMU_START_RETAINED)
            return result;
        break;
    default:
        return -1;
    }
    b->stage = stage;
    b->draining = result != 0;
    return result;
}

int ElishBoardStop(ElishBoard *b, A650EngineStage stage)
{
    if (!b || stage != b->stage || stage == A650_ENGINE_OFF)
        return -1;
    const ElishA650RegisterOps *r = &b->config.regs;
    b->draining = TRUE;
    switch (stage) {
    case A650_ENGINE_GMU:
        /* Stop may run because the bus just disappeared. Avoid reset MMIO
           until CX/AHB recover. Keep all mappings and power leases for retry. */
        if (b->power.domain.count && !ElishMmuBusReady(&b->power))
            return -1;
        if (r->stop_cm3(r, &b->maps, &b->power.domain) != STATUS_SUCCESS)
            return -1;
        break;
    case A650_ENGINE_SMMU:
        if (b->power.domain.count || r->close(r, &b->maps) != STATUS_SUCCESS ||
            ElishStopGpuMemory(&b->power))
            return -1;
        break;
    case A650_ENGINE_POWERED:
        if (b->maps.gpu || b->maps.gmu_parent || r->stop_power(&b->power))
            return -1;
        RtlZeroMemory(b, sizeof(*b));
        return 0;
    default:
        return -1;
    }
    b->stage = (A650EngineStage)(stage - 1);
    return 0;
}

#include "a650_render_platform.h"

static int NativeStart(void *context, A650EngineStage stage, const A6xxProfile *profile,
                       const A650GmuFirmwarePlan *firmware)
{
    ElishBoardPort *p = context;
    if (stage == A650_ENGINE_POWERED) {
        if (p->attempted || p->board.stage != A650_ENGINE_OFF || !p->firmware)
            return -1;
        p->attempted = TRUE;
        if (p->claim(p) != STATUS_SUCCESS)
            return A650_POWER_START_RETAINED;
    }
    if (!p->attempted)
        return -1;
    if (stage <= A650_ENGINE_GMU) {
        int result = ElishBoardStart(&p->board, stage, &p->supplied, firmware);
        return result && stage == A650_ENGINE_POWERED ? A650_POWER_START_RETAINED : result;
    }
    if (p->board.stage != A650_ENGINE_GMU || p->board.draining)
        return -1;
    if (stage == A650_ENGINE_HFI) {
        if (p->late_stage || !ElishGmuPowerReady(&p->board.power) ||
            p->board.config.regs.start_hfi(&p->board.maps) != STATUS_SUCCESS)
            return -1;
        p->late_stage = stage;
        return 0;
    }
    if (stage != p->late_stage + 1 || stage > A650_ENGINE_SQE ||
        (stage == A650_ENGINE_SQE && !p->sqe_prepared))
        return -1;
    /* The last HFI ACK can arrive after the original DDR vote was lost. */
    if (stage == A650_ENGINE_ZAP_LOADED) {
        ElishBoard *b=&p->board;
        if (!ElishGmuPowerReady(&b->power)) return -1;
        if (p->gx_oob) {
            /* HFI exchanges have completed. Keep HFI as the cleanup
               stage until a fresh ACK and a usable GX are observed. */
            const ElishA650RegisterOps *r=&b->config.regs;
            const int rc=ElishGmuGpuRequest(r,&b->maps,&p->oob_state,p->late.delay_us,p);
            if (rc==A650_OOB_TIMEOUT) return rc;
            if (rc || !ElishGmuPowerReady(&b->power) ||
                (r->read_gmu(r,&b->maps,A650_GMU_SPTPRAC_PWR_CLK_STATUS)&0xc0u))
                return A650_OOB_FAILED;
        }
    }
    /* Even a failed start may have acquired PIL or started CP. Stop must
       confirm quiescence/absence before the lower stages can unwind. */
    p->late_stage = stage;
    return p->late.start(p, stage, profile, firmware) ? A650_LATE_START_RETAINED : 0;
}

static int NativeStop(void *context, A650EngineStage stage)
{
    ElishBoardPort *p = context;
    if (!p->attempted)
        return -1;
    if (stage >= A650_ENGINE_HFI) {
        if (stage != p->late_stage || (stage > A650_ENGINE_HFI && p->late.stop(p, stage)))
            return -1;
        if (stage==A650_ENGINE_HFI && p->oob_state!=ElishOobIdle &&
            (!ElishMmuBusReady(&p->board.power) ||
             ElishGmuGpuRelease(&p->board.config.regs,&p->board.maps,&p->oob_state)))
            return -1;
        if (stage >= A650_ENGINE_ZAP_AUTHENTICATED)
            p->sqe_prepared = FALSE;
        p->late_stage = stage == A650_ENGINE_HFI ? A650_ENGINE_OFF : (A650EngineStage)(stage - 1);
        return 0;
    }
    if (p->late_stage) return -1;
    /* GMU stop has confirmed reset. The SMMU stage still owns the
       parent mapping, CX and DDR, including on a failed readback. */
    if (stage==A650_ENGINE_SMMU && p->oob_state!=ElishOobIdle &&
        (!ElishMmuBusReady(&p->board.power) ||
         ElishGmuGpuDrain(&p->board.config.regs,&p->board.maps,&p->oob_state)))
        return -1;
    if (stage != A650_ENGINE_POWERED)
        return ElishBoardStop(&p->board, stage);
    if (p->board.stage != A650_ENGINE_OFF && ElishBoardStop(&p->board, stage))
        return -1;
    if (p->release(p) != STATUS_SUCCESS)
        return -1;
    p->attempted = FALSE;
    p->firmware = NULL;
    return 0;
}

static int NativeGxHeld(ElishBoardPort *p)
{
    if (!p->gx_oob) return p->late.confirm_gx_hold(p);
    return InterlockedCompareExchange(&p->oob_state,0,0)!=ElishOobHeld;
}

static int NativePrepareSqe(void *context)
{
    ElishBoardPort *p = context;
    ElishBoard *b = &p->board;
    if (p->late_stage != A650_ENGINE_ZAP_AUTHENTICATED || p->sqe_prepared ||
        !b->gpu.ready || !b->gpu.dma.ring_cpu || !p->firmware || b->draining ||
        NativeGxHeld(p) || p->late.prepare_sqe(p) || NativeGxHeld(p))
        return -1;
    const ElishA650RegisterOps *r = &b->config.regs;
    ULONG gx = r->read_gmu(r, &b->maps, A650_GMU_SPTPRAC_PWR_CLK_STATUS);
    if (gx & 0xc0u) return -1;
    UCHAR *cpu = (UCHAR *)b->gpu.dma.ring_cpu + ELISH_SQE_OFFSET;
    uint64_t va = b->gpu.bound_va + ELISH_SQE_OFFSET;
    if (r->stage_sqe(r, &b->maps, cpu, ELISH_SQE_DMA_BYTES, va,
                     p->firmware->sqe_image, p->firmware->sqe_image_bytes) != STATUS_SUCCESS)
        return -1;
    p->sqe_prepared = TRUE;
    return 0;
}

/* Called in batches after engine GX checks, including at interrupt IRQL.
   The lifetime of maps.gpu extends past interrupt synchronization. */
static volatile ULONG *NativeGpuWindow(ElishBoardPort *p, uint32_t reg)
{
    ElishBoard *b = &p->board;
    if (!p->sqe_prepared || b->draining || !b->maps.gpu ||
        reg >= b->config.regs.resources.gpu_length / sizeof(ULONG))
        return NULL;
    return (volatile ULONG *)b->maps.gpu + reg;
}

static uint32_t NativeRead(void *context, uint32_t reg)
{
    if (reg != A650_RBBM_INT_MASK && reg != A650_RBBM_INT_STATUS && reg != A650_RBBM_STATUS &&
        reg != A650_CP_RB_RPTR && reg != A650_CP_RB_WPTR)
        return UINT32_MAX;
    volatile ULONG *addr = NativeGpuWindow(context, reg);
    return addr ? READ_REGISTER_ULONG(addr) : UINT32_MAX;
}

static void NativeWrite(void *context, uint32_t reg, uint32_t value)
{
    const uint32_t mask = A650_IRQ_CACHE_FLUSH_TS | A650_IRQ_CP_ERROR;
    switch (reg) {
    case A650_RBBM_INT_MASK:
    case A650_RBBM_INT_CLEAR:
        if (value & ~mask) return;
        break;
    case A650_CP_RB_WPTR:
        if (value >= A650_HW_RING_WORDS) return;
        break;
    case A650_CP_RB_BASE:
    case A650_CP_RB_BASE_HI:
    case A650_CP_RB_CNTL:
        if (((ElishBoardPort *)context)->late_stage != A650_ENGINE_ZAP_AUTHENTICATED) return;
        break;
    default: return;
    }
    volatile ULONG *addr = NativeGpuWindow(context, reg);
    if (!addr) return;
    WRITE_REGISTER_ULONG(addr, value);
    if (reg == A650_CP_RB_WPTR) KeMemoryBarrier();
}

static uint32_t *NativeRing(void *context)
{
    ElishBoardPort *p = context;
    return p->board.gpu.ready && p->board.gpu.bound_va == p->supplied.ring_va ?
           p->board.gpu.dma.ring_cpu : NULL;
}

static uint32_t NativeGmu(void *context, A650GmuRegister reg)
{
    ElishBoard *b = &((ElishBoardPort *)context)->board;
    return b->config.regs.read_gmu(&b->config.regs, &b->maps, reg);
}

static int NativePrepareHfi(void *context, A650HfiPlan *plan)
{
    ElishBoardPort *p = context;
    if (!plan || p->late_stage != A650_ENGINE_HFI || p->board.draining ||
        p->late.prepare_hfi(p, plan) || plan->elish_routes_confirmed != 1)
        return -1;
    if (plan->profile==A650_HFI_HOST_DDR_FIVE) {
        if (!p->bin1_valid || p->board.gpu.binding.peak_bps<1171875000u ||
            !ElishGmuPowerReady(&p->board.power)) return -1;
        for (unsigned i=0;i<6;++i) if (plan->packet[i] || plan->words[i]) return -1;
        plan->packet[0]=p->performance;
        plan->words[0]=RTL_NUMBER_OF(p->performance);
        return 0;
    }
    if (plan->profile==A650_HFI_HOST_DDR_BIN1 &&
        (!p->bin1_valid || p->board.gpu.binding.peak_bps<1171875000u ||
         !ElishBin1Commands(plan,p->performance,p->hfi_control))) return -1;
    if (!plan->packet[4] || plan->words[4]!=2 || plan->packet[4][1]!=0) return -1;
    if (plan->profile==A650_HFI_HOST_DDR || plan->profile==A650_HFI_HOST_DDR_BIN1) {
        if (plan->packet[0] || plan->words[0] || !ElishHostVotesValid(plan) ||
            !ElishGmuPowerReady(&p->board.power) ||
            !ElishBuildHostDdrBandwidth(p->bandwidth,RTL_NUMBER_OF(p->bandwidth),
                plan->first_sequence,plan->elish_endpoint,plan->elish_wait_mask)) return -1;
        plan->words[0]=RTL_NUMBER_OF(p->bandwidth);
        plan->profile=A650_HFI_FWT4B;
    } else if (plan->profile!=A650_HFI_FWT4B ||
               !ElishBuildBandwidth(p->bandwidth,plan->packet[0],plan->words[0],
                   plan->first_sequence,plan->elish_endpoint,plan->elish_wait_mask)) return -1;
    plan->packet[0] = p->bandwidth;
    return 0;
}

static int NativeSend(void *context, const uint32_t *words, size_t n)
{
    ElishBoardPort *p = context;
    ElishBoard *b = &p->board;
    PVOID hfi = b->power.domain.boot.hfi;
    if (!words || !n || n > MAXULONG || !hfi || p->late_stage != A650_ENGINE_HFI ||
        b->stage != A650_ENGINE_GMU || b->draining || !ElishGmuPowerReady(&b->power))
        return -1;
    return b->config.regs.send_hfi(&b->maps, hfi, (const ULONG *)words, (ULONG)n) == STATUS_SUCCESS ? 0 : -1;
}

static int NativeReceive(void *context, uint32_t *words, size_t capacity, size_t *count)
{
    ElishBoard *b = &((ElishBoardPort *)context)->board;
    PVOID hfi = b->power.domain.boot.hfi;
    ULONG n = 0;
    if (!hfi || !words || !count || capacity > MAXULONG)
        return -1;
    *count = 0;
    if (b->config.regs.receive_hfi(hfi, (ULONG *)words, (ULONG)capacity, &n) != STATUS_SUCCESS ||
        n > capacity)
        return -1;
    *count = n;
    return 0;
}

static int NativeClear(void *context)
{
    ElishBoard *b = &((ElishBoardPort *)context)->board;
    if (!b->gpu.ready || !b->gpu.dma.fence_cpu)
        return -1;
    *b->gpu.dma.fence_cpu = 0;
    KeMemoryBarrier();
    return 0;
}

static uint32_t NativeFence(void *context)
{
    ElishBoard *b = &((ElishBoardPort *)context)->board;
    uint32_t fence = *b->gpu.dma.fence_cpu;
    KeMemoryBarrier();
    return fence;
}

static int NativePublish(void *context)
{
    if (!NativeRing(context))
        return -1;
    KeMemoryBarrier();
    return 0;
}

/* Gate the entire callback, including any nested provider or MMIO work. */
static int Guard_start(void *context,A650EngineStage stage,const A6xxProfile *profile,const A650GmuFirmwarePlan *fw)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return -1;
    int result=NativeStart(p,stage,profile,fw);
    ElishLeavePort(p);
    return result;
}

static int Guard_stop(void *context,A650EngineStage stage)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return -1;
    int result=NativeStop(p,stage);
    ElishLeavePort(p);
    return result;
}

static int Guard_prepare_sqe(void *context)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return -1;
    int result=NativePrepareSqe(p);
    ElishLeavePort(p);
    return result;
}

static uint32_t Guard_read_reg(void *context,uint32_t reg)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return UINT32_MAX;
    uint32_t result=NativeRead(p,reg);
    ElishLeavePort(p);
    return result;
}

static void Guard_write_reg(void *context,uint32_t reg,uint32_t value)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return;
    NativeWrite(p,reg,value);
    ElishLeavePort(p);
}

static uint32_t * Guard_bound_ring(void *context)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return NULL;
    uint32_t * result=NativeRing(p);
    ElishLeavePort(p);
    return result;
}

static uint32_t Guard_read_gmu(void *context,A650GmuRegister reg)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return UINT32_MAX;
    uint32_t result=NativeGmu(p,reg);
    ElishLeavePort(p);
    return result;
}

static int Guard_prepare_hfi(void *context,A650HfiPlan *plan)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return -1;
    int result=NativePrepareHfi(p,plan);
    ElishLeavePort(p);
    return result;
}

static int Guard_send_hfi(void *context,const uint32_t *words,size_t n)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return -1;
    int result=NativeSend(p,words,n);
    ElishLeavePort(p);
    return result;
}

static int Guard_receive_hfi(void *context,uint32_t *words,size_t capacity,size_t *count)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return -1;
    int result=NativeReceive(p,words,capacity,count);
    ElishLeavePort(p);
    return result;
}

static int Guard_clear_fence(void *context)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return -1;
    int result=NativeClear(p);
    ElishLeavePort(p);
    return result;
}

static uint32_t Guard_read_fence(void *context)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return 0;
    uint32_t result=NativeFence(p);
    ElishLeavePort(p);
    return result;
}

static int Guard_publish_ring(void *context)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return -1;
    int result=NativePublish(p);
    ElishLeavePort(p);
    return result;
}

static int Guard_map(void *context,const A650Map *map)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return -1;
    int result=p->late.map(p,map);
    ElishLeavePort(p);
    return result;
}

static int Guard_unmap(void *context,const A650Map *map,uint64_t dummy)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return -1;
    int result=p->late.unmap(p,map,dummy);
    ElishLeavePort(p);
    return result;
}

static int Guard_confirm_gx_hold(void *context)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return -1;
    int result=NativeGxHeld(p);
    ElishLeavePort(p);
    return result;
}

static int Guard_wait_sqe_ready(void *context,uint32_t timeout)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return -1;
    int result=p->late.wait_sqe_ready(p,timeout);
    ElishLeavePort(p);
    return result;
}

static void Guard_delay_us(void *context,uint32_t delay)
{
    ElishBoardPort *p=context;
    if (!ElishEnterPort(p)) return;
    p->late.delay_us(p,delay);
    ElishLeavePort(p);
}

NTSTATUS ElishResolveBoardPort(PDEVICE_OBJECT pdo, const ElishRuntimeProfile *runtime, const ElishA650RegisterOps *regs,
                               const ElishA650DmaOps *dma, const ElishA650CpInterrupt *irq,
                               const ElishA650DriverFirmware *fw, A650HardwarePort *out)
{
    if (!out || !pdo || !regs || !dma || !irq || !fw)
        return STATUS_INVALID_PARAMETER;
    RtlZeroMemory(out, sizeof(*out));
    if (!runtime || runtime->pdo != pdo || !runtime->native_port)
        return STATUS_NOT_SUPPORTED;
    ElishBoardPort *p = runtime->native_port;
    if (p->attempted || p->board.stage != A650_ENGINE_OFF)
        return STATUS_DEVICE_BUSY;
    if (!ElishBandwidthDb(runtime->icb_snapshot, runtime->icb_snapshot_size) || !p->late.prepare_hfi ||
        p->pdo != pdo || !p->claim || !p->release || !p->late.start || !p->late.stop ||
        !regs->stage_sqe || !p->late.prepare_sqe || p->late_stage || p->sqe_prepared ||
        p->oob_state!=ElishOobIdle || (p->gx_oob && (p->late.confirm_gx_hold || !p->late.delay_us)) ||
        !regs->start_hfi || !regs->send_hfi || !regs->receive_hfi || !regs->read_gmu ||
        !irq->affinity || !irq->vector || !irq->level)
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    ElishBoardConfig config = p->supplied;
    config.regs = *regs;
    config.dma = *dma;
    /* Dxgkrnl provides the handle only at StartDevice. Binding lifetime
       is tied to the validated PDO, not the handle from a previous start. */
    config.gpu.adapter = dma->adapter;
    if (!BoardValid(&config) || config.ring_va > UINT64_MAX - ELISH_BOOT_DMA_BYTES ||
        config.fence_va != config.ring_va + ELISH_RING_BYTES)
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    if (ElishValidateSqeFirmware(fw->sqe_image, fw->sqe_image_bytes) != STATUS_SUCCESS)
        return STATUS_INVALID_IMAGE_FORMAT;

    A650HardwarePort candidate = p->late;
    candidate.context = p;
    if (candidate.map) candidate.map=Guard_map;
    if (candidate.unmap) candidate.unmap=Guard_unmap;
    if (p->gx_oob || candidate.confirm_gx_hold) candidate.confirm_gx_hold=Guard_confirm_gx_hold;
    if (candidate.wait_sqe_ready) candidate.wait_sqe_ready=Guard_wait_sqe_ready;
    if (candidate.delay_us) candidate.delay_us=Guard_delay_us;
    candidate.start = Guard_start;
    candidate.stop = Guard_stop;
    candidate.prepare_sqe = Guard_prepare_sqe;
    candidate.read_reg = Guard_read_reg;
    candidate.write_reg = Guard_write_reg;
    candidate.ring_cpu = NULL;
    candidate.bound_ring = Guard_bound_ring;
    candidate.ring_va = config.ring_va;
    candidate.fence_va = config.fence_va;
    candidate.read_gmu = Guard_read_gmu;
    candidate.prepare_hfi = Guard_prepare_hfi;
    candidate.send_hfi = Guard_send_hfi;
    candidate.receive_hfi = Guard_receive_hfi;
    candidate.clear_fence = Guard_clear_fence;
    candidate.read_fence = Guard_read_fence;
    candidate.publish_ring = Guard_publish_ring;
    candidate.gmu_image = fw->gmu_image;
    candidate.gmu_image_bytes = fw->gmu_image_bytes;
    A650GmuFirmwarePlan plan;
    if (a650_engine_validate_port(&candidate, &plan) != A650_START_OK)
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    p->supplied = config;
    p->bin1_valid=(BOOLEAN)ElishBuildBin1Perf(p->performance,RTL_NUMBER_OF(p->performance),0,
                                             runtime->icb_snapshot,runtime->icb_snapshot_size);
    p->irq = *irq;
    p->firmware = fw;
    *out = candidate;
    return STATUS_SUCCESS;
}
