#include "a650_board.h"

static BOOLEAN BoardValid(const ElishBoardConfig *c)
{
    return c && c->regs.adapter && c->regs.adapter == c->dma.adapter &&
        c->gpu.adapter == c->dma.adapter && c->gpu.bind && c->gpu.unbind &&
        c->gpu.ddr && c->gpu.peak_bps && c->dma.allocate_boot && c->dma.release_boot &&
        c->regs.start_power && c->regs.stop_power && c->regs.open && c->regs.close &&
        c->regs.start_gmu_stage && c->regs.stop_cm3 && c->power.acquire && c->power.release && c->power.sample &&
        ElishValidateGmuDomainOps(&c->gmu) && ElishValidateGmuBootIovas(c->hfi, c->log);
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
    if (stage == A650_ENGINE_HFI)
        return p->board.config.regs.start_hfi(&p->board.maps) == STATUS_SUCCESS ? 0 : -1;
    return p->late.start(p, stage, profile, firmware);
}

static int NativeStop(void *context, A650EngineStage stage)
{
    ElishBoardPort *p = context;
    if (!p->attempted)
        return -1;
    if (stage > A650_ENGINE_HFI)
        return p->late.stop(p, stage);
    if (stage == A650_ENGINE_HFI)
        return 0; /* synchronous queues, CM3 reset precedes any unmap */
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

static int NativeSend(void *context, const uint32_t *words, size_t n)
{
    ElishBoard *b = &((ElishBoardPort *)context)->board;
    PVOID hfi = b->power.domain.boot.hfi;
    if (!words || !n || n > MAXULONG || !hfi)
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
    if (p->pdo != pdo || !p->claim || !p->release || !p->late.start || !p->late.stop ||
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
    candidate.start = NativeStart;
    candidate.stop = NativeStop;
    candidate.ring_cpu = NULL;
    candidate.bound_ring = NativeRing;
    candidate.ring_va = config.ring_va;
    candidate.fence_va = config.fence_va;
    candidate.read_gmu = NativeGmu;
    candidate.send_hfi = NativeSend;
    candidate.receive_hfi = NativeReceive;
    candidate.clear_fence = NativeClear;
    candidate.read_fence = NativeFence;
    candidate.publish_ring = NativePublish;
    candidate.gmu_image = fw->gmu_image;
    candidate.gmu_image_bytes = fw->gmu_image_bytes;
    A650GmuFirmwarePlan plan;
    if (a650_engine_validate_port(&candidate, &plan) != A650_START_OK)
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    p->supplied = config;
    p->irq = *irq;
    p->firmware = fw;
    *out = candidate;
    return STATUS_SUCCESS;
}
