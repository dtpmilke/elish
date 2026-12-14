#include "a650_board.h"

static BOOLEAN BoardValid(const ElishBoardConfig *c)
{
    return c && c->regs.adapter && c->regs.adapter == c->dma.adapter &&
        c->gpu.adapter == c->dma.adapter && c->gpu.bind && c->gpu.unbind &&
        c->gpu.ddr && c->gpu.peak_bps && c->dma.allocate_boot && c->dma.release_boot &&
        c->regs.start_power && c->regs.stop_power && c->regs.open && c->regs.close &&
        c->regs.start_gmu_stage && c->regs.stop_cm3 && c->power.acquire && c->power.release &&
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
