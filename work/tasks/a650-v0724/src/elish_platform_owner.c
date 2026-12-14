#include "elish_platform_owner.h"
#include "elish_bw.h"

static NTSTATUS ClaimPlatform(ElishBoardPort *port)
{
    ElishPlatformOwner *o = (ElishPlatformOwner *)port;
    if (!o->ready || o->claimed || o->publisher.references <= 0 ||
        !port->attempted || !port->irq.vector || !port->irq.affinity ||
        port->pdo != o->profile.pdo || port->supplied.gpu.ddr != &o->ddr ||
        port->supplied.gmu.context != &o->gmu || o->gmu.retired || !o->gmu.domain)
        return STATUS_INVALID_DEVICE_STATE;
    ElishDdrOwner *s = &o->ddr;
    if (s->lock.enter(s->lock.context)) return STATUS_DEVICE_BUSY;
    BOOLEAN idle = s->enabled && !s->gpu_owner && !s->armed && !s->transaction.token;
    s->lock.leave(s->lock.context);
    if (!idle) return STATUS_DEVICE_BUSY;
    o->claimed = TRUE;
    return STATUS_SUCCESS;
}

static NTSTATUS ReleasePlatform(ElishBoardPort *port)
{
    ElishPlatformOwner *o = (ElishPlatformOwner *)port;
    if (port->board.stage != A650_ENGINE_OFF) return STATUS_DEVICE_BUSY;
    if (!o->claimed) return STATUS_SUCCESS;
    for (ULONG i = 0; i < RTL_NUMBER_OF(o->gmu.slots); ++i) {
        const ElishGmuMapSlot *s = &o->gmu.slots[i];
        if (s->mdl || s->cpu || s->mapped || s->uncertain) return STATUS_DEVICE_BUSY;
    }
    o->claimed = FALSE;
    return STATUS_SUCCESS;
}

NTSTATUS ElishInitPlatform(ElishPlatformOwner *o, const ElishPlatformGrant *g)
{
    if (!o || !g || o->consumed || !g->profile || !g->profile->pdo || g->count != ELISH_DDR_MAX ||
        !g->profile->mmu1_pdo || g->profile->mmu1_pdo == g->profile->pdo ||
        !g->profile->transition || g->profile->providers_known != ELISH_POWER_ALL ||
        !ElishBandwidthDb(g->profile->icb_snapshot, g->profile->icb_snapshot_size) ||
        !g->late.prepare_hfi ||
        !g->power.acquire || !g->power.release || !g->power.sample ||
        !g->gpu.bind || !g->gpu.unbind || !g->gpu.peak_bps || g->gpu.ddr || g->gpu.adapter ||
        !g->late.start || !g->late.stop || !g->late.prepare_sqe ||
        !g->ring_va || g->ring_va % PAGE_SIZE ||
        g->ring_va > UINT64_MAX - ELISH_BOOT_DMA_BYTES ||
        g->fence_va != g->ring_va + ELISH_RING_BYTES)
        return STATUS_INVALID_PARAMETER;
    o->consumed = TRUE;
    ElishRpmhIo io = {0};
    NTSTATUS result = ElishInitApssWdk(&o->apss, &g->apss, &io);
    if (result != STATUS_SUCCESS) return result;
    if (elish_ddr_owner_init(&o->ddr, &io, &g->lock, g->clients, g->count, g->applied)) {
        result = STATUS_INVALID_PARAMETER;
        goto fail;
    }
    if (elish_ddr_claim_gpu_locked(&o->ddr, o) || elish_ddr_release_gpu_locked(&o->ddr, o)) {
        result = STATUS_DEVICE_BUSY;
        goto fail;
    }
    ElishBoardConfig *c = &o->port.supplied;
    result = ElishBindGmuWdkMap(&o->gmu, g->api, g->domain, g->reset_owner, g->reset_held,
                                g->sid, g->bank, g->hfi, g->log, &c->gmu);
    if (result != STATUS_SUCCESS) goto fail;
    c->power = g->power;
    c->gpu = g->gpu;
    c->gpu.ddr = &o->ddr;
    c->ring_va = g->ring_va;
    c->fence_va = g->fence_va;
    c->hfi = g->hfi;
    c->log = g->log;
    o->port.pdo = g->profile->pdo;
    o->port.claim = ClaimPlatform;
    o->port.release = ReleasePlatform;
    o->port.late = g->late;
    o->profile = *g->profile;
    o->profile.native_port = &o->port;
    o->ready = TRUE;
    o->publisher.profile = &o->profile;
    return STATUS_SUCCESS;
fail:
    o->ddr.enabled = 0;
    (void)ElishRetireApssWdk(&o->apss);
    return result;
}

NTSTATUS ElishDrainPlatform(ElishPlatformOwner *o)
{
    if (!o || !o->ready) return STATUS_INVALID_DEVICE_STATE;
    if (ElishWithdrawRuntime(&o->publisher) != STATUS_SUCCESS || o->claimed ||
        o->port.attempted || o->port.board.stage != A650_ENGINE_OFF ||
        o->ddr.armed || o->ddr.transaction.token || o->ddr.gpu_owner)
        return STATUS_DEVICE_BUSY;
    if (!o->gmu.retired && ElishRetireGmuWdkMap(&o->gmu) != STATUS_SUCCESS)
        return STATUS_DEVICE_BUSY;
    if (ElishRetireApssWdk(&o->apss) != STATUS_SUCCESS) return STATUS_DEVICE_BUSY;
    o->ddr.enabled = 0;
    o->ready = FALSE;
    o->publisher.profile = NULL;
    return STATUS_SUCCESS;
}
