#include "elish_platform_owner.h"
#include "elish_bw.h"

static BOOLEAN MappingReady(ElishPlatformOwner *o)
{
    return o->port.io_users>=0 && o->claimed && o->ready && KeGetCurrentIrql() == PASSIVE_LEVEL &&
           !o->gmu.retired && o->gmu.reset_held(o->gmu.owner);
}

static NTSTATUS ProviderMap(PVOID ctx, ULONG va, SIZE_T bytes, PVOID *cpu, PVOID *token)
{
    ElishPlatformOwner *o = ctx;
    if (!cpu || !token || !MappingReady(o) || o->mapped >= RTL_NUMBER_OF(o->mappings) ||
        (o->provider.ops.map_internal && o->mapped >= 4))
        return STATUS_INVALID_DEVICE_STATE;
    *cpu = NULL;
    *token = NULL;
    ElishA650GmuDomainOps *ops = &o->provider.ops;
    NTSTATUS status = ops->map_fixed(ops->context, va, bytes, cpu, token);
    /* A partial mapping must survive even a failed map until unmap_sync. */
    if (*token) o->mappings[o->mapped++] = *token;
    return status;
}

static NTSTATUS ProviderInternal(PVOID ctx, ElishGmuBuffer kind, SIZE_T bytes,
                                 ULONGLONG *actual, PVOID *cpu, PVOID *token)
{
    ElishPlatformOwner *o=ctx;
    if (!actual || !cpu || !token || !MappingReady(o) || !o->provider.ops.map_internal ||
        !((o->mapped==4 && kind==ElishGmuLog) || (o->mapped==5 && kind==ElishGmuHfi)))
        return STATUS_INVALID_DEVICE_STATE;
    *cpu=NULL;
    *token=NULL;
    *actual=0;
    ElishA650GmuDomainOps *ops=&o->provider.ops;
    NTSTATUS status=ops->map_internal(ops->context,kind,bytes,actual,cpu,token);
    if (*token) o->mappings[o->mapped++]=*token;
    return status;
}

static NTSTATUS ProviderSync(PVOID ctx)
{
    ElishPlatformOwner *o = ctx;
    if (!MappingReady(o) || o->mapped != RTL_NUMBER_OF(o->mappings))
        return STATUS_INVALID_DEVICE_STATE;
    ElishPoweredDomain *power = &o->port.board.power;
    PVOID vote = power->tokens[ElishMmu1Active];
    /* ElishGmuPowerReady samples CX/AHB before preparation and again in
       ProgramCm3. Only the provider can confirm the actual MMU1 vote. */
    if (!vote || !power->ready || power->held != ElishPowerRequestCount)
        return STATUS_INVALID_DEVICE_STATE;
    BOOLEAN completed = FALSE;
    NTSTATUS status = o->provider.sync_active(o->provider.ops.context, vote, &completed);
    if (status != STATUS_SUCCESS) return status;
    if (completed != TRUE || !power->ready || power->tokens[ElishMmu1Active] != vote ||
        power->held != ElishPowerRequestCount || !MappingReady(o))
        return STATUS_INVALID_DEVICE_STATE;
    return STATUS_SUCCESS;
}

static NTSTATUS ProviderUnmap(PVOID ctx, PVOID token)
{
    ElishPlatformOwner *o = ctx;
    if (!MappingReady(o) || !o->mapped || o->mappings[o->mapped - 1] != token)
        return STATUS_INVALID_DEVICE_STATE;
    PVOID vote = o->port.board.power.tokens[ElishMmu1Active];
    if (!vote) return STATUS_INVALID_DEVICE_STATE;
    BOOLEAN completed = FALSE;
    NTSTATUS status = o->provider.unmap_active(o->provider.ops.context, vote, token, &completed);
    if (status != STATUS_SUCCESS) return status;
    if (completed != TRUE) return STATUS_INVALID_DEVICE_STATE;
    o->mappings[--o->mapped] = NULL;
    return STATUS_SUCCESS;
}

static NTSTATUS ClaimAdmitted(ElishBoardPort *port)
{
    ElishPlatformOwner *o = (ElishPlatformOwner *)port;
    if (KeGetCurrentIrql() != PASSIVE_LEVEL || !o->ready || o->claimed || o->publisher.references <= 0 ||
        !port->attempted || !port->irq.vector || !port->irq.affinity ||
        port->pdo != o->profile.pdo || port->supplied.gpu.ddr != &o->ddr ||
        o->gmu.retired || o->mapped ||
        (o->provider.pin ? (port->supplied.gmu.context != o || o->provider.mmu1 != o->profile.mmu1_pdo)
                         : (port->supplied.gmu.context != &o->gmu ||
                            (!o->gmu.domain && !o->gmu.stream.authorize) || o->gmu.closing)))
        return STATUS_INVALID_DEVICE_STATE;
    ElishDdrOwner *s = &o->ddr;
    if (s->lock.enter(s->lock.context)) return STATUS_DEVICE_BUSY;
    BOOLEAN idle = s->enabled && !s->gpu_owner && !s->armed && !s->transaction.token;
    s->lock.leave(s->lock.context);
    if (!idle) return STATUS_DEVICE_BUSY;
    if (o->provider.pin) {
        NTSTATUS status = o->provider.pin(o->provider.ops.context, o->provider.mmu1,
            o->provider.ops.stream_id, o->provider.ops.context_bank);
        if (status != STATUS_SUCCESS) return STATUS_DEVICE_BUSY;
    }
    o->claimed = TRUE;
    return STATUS_SUCCESS;
}

static NTSTATUS ClaimPlatform(ElishBoardPort *port)
{
    ElishPlatformOwner *o=(ElishPlatformOwner *)port;
    if (!o->admission) return ClaimAdmitted(port);
    if (!ExAcquireRundownProtection(o->admission)) return STATUS_INVALID_DEVICE_STATE;
    const ElishA650CpInterrupt *a=&o->assigned_irq, *b=&port->irq;
    NTSTATUS status=(a->vector==b->vector && a->level==b->level && a->group==b->group &&
        a->affinity==b->affinity && a->descriptor_index==b->descriptor_index) ?
        ClaimAdmitted(port) : STATUS_DEVICE_CONFIGURATION_ERROR;
    ExReleaseRundownProtection(o->admission);
    return status;
}

static NTSTATUS ReleasePlatform(ElishBoardPort *port)
{
    ElishPlatformOwner *o = (ElishPlatformOwner *)port;
    if (KeGetCurrentIrql() != PASSIVE_LEVEL || port->board.stage != A650_ENGINE_OFF) return STATUS_DEVICE_BUSY;
    if (!o->claimed) return STATUS_SUCCESS;
    if (o->gmu.stream.authorize && (o->gmu.device || o->gmu.domain || o->gmu.attached || o->gmu.closing))
        return STATUS_DEVICE_BUSY;
    if (o->mapped) return STATUS_DEVICE_BUSY;
    for (ULONG i = 0; i < RTL_NUMBER_OF(o->gmu.slots); ++i) {
        const ElishGmuMapSlot *s = &o->gmu.slots[i];
        if (s->mdl || s->cpu || s->mapped || s->uncertain) return STATUS_DEVICE_BUSY;
    }
    if (o->provider.unpin && o->provider.unpin(o->provider.ops.context) != STATUS_SUCCESS)
        return STATUS_DEVICE_BUSY;
    o->claimed = FALSE;
    return STATUS_SUCCESS;
}

static NTSTATUS InitOwner(ElishPlatformOwner *o, const ElishPlatformGrant *g, const ElishGmuProvider *p,
                          const ElishDdrService *service)
{
    if (!o || !g || o->consumed || !g->profile || !g->profile->pdo ||
        (service ? (g->count || g->clients || g->applied || g->apss.owner || g->apss.pin ||
                    g->apss.unpin || g->apss.active_slot) : g->count != ELISH_DDR_MAX) ||
        !g->profile->mmu1_pdo || g->profile->mmu1_pdo == g->profile->pdo ||
        !g->profile->transition || g->profile->providers_known != ELISH_POWER_ALL ||
        !ElishBandwidthDb(g->profile->icb_snapshot, g->profile->icb_snapshot_size) ||
        !g->late.prepare_hfi ||
        !g->power.acquire || !g->power.release || !g->power.sample ||
        !g->gpu.bind || !g->gpu.unbind || !g->gpu.peak_bps || g->gpu.ddr || g->gpu.adapter ||
        !g->late.start || !g->late.stop || !g->late.prepare_sqe ||
        (g->gx_oob && (g->gx_oob!=TRUE || g->late.confirm_gx_hold || !g->late.delay_us)) ||
        !g->ring_va || g->ring_va % PAGE_SIZE ||
        g->ring_va > UINT64_MAX - ELISH_BOOT_DMA_BYTES ||
        g->fence_va != g->ring_va + ELISH_RING_BYTES)
        return STATUS_INVALID_PARAMETER;
    if (!p && !ElishHalGrantValid(g)) return STATUS_INVALID_PARAMETER;
    if (p && (g->stream || g->api || g->domain || !g->reset_held || !g->reset_owner ||
        p->mmu1 != g->profile->mmu1_pdo || !p->ops.context || !p->pin || !p->unpin ||
        !p->sync_active || !p->unmap_active ||
        !ElishValidateGmuDomainOps(&p->ops) || g->sid != p->ops.stream_id ||
        g->bank != p->ops.context_bank || !ElishValidateGmuRequest(&p->ops,g->hfi,g->log)))
        return STATUS_INVALID_PARAMETER;
    o->consumed = TRUE;
    ElishRpmhIo io = {0};
    NTSTATUS result;
    if (service) {
        int rc = elish_ddr_service_init(&o->ddr, service, &g->lock);
        if (rc) return rc == ELISH_RPMH_BUSY ? STATUS_DEVICE_BUSY : STATUS_INVALID_PARAMETER;
    } else {
        result = ElishInitApssWdk(&o->apss, &g->apss, &io);
        if (result != STATUS_SUCCESS) return result;
        if (elish_ddr_owner_init(&o->ddr, &io, &g->lock, g->clients, g->count, g->applied)) {
            result = STATUS_INVALID_PARAMETER;
            goto fail;
        }
    }
    if (elish_ddr_claim_gpu_locked(&o->ddr, o) || elish_ddr_release_gpu_locked(&o->ddr, o)) {
        result = STATUS_DEVICE_BUSY;
        goto fail;
    }
    ElishBoardConfig *c = &o->port.supplied;
    if (p) {
        o->provider = *p;
        o->gmu.owner = g->reset_owner;
        o->gmu.reset_held = g->reset_held;
        c->gmu.context = o;
        c->gmu.stream_id = g->sid;
        c->gmu.context_bank = g->bank;
        c->gmu.map_fixed = ProviderMap;
        c->gmu.map_internal = p->ops.map_internal ? ProviderInternal : NULL;
        c->gmu.sync = ProviderSync;
        c->gmu.unmap_sync = ProviderUnmap;
    } else if (g->stream) {
        result=ElishBindGmuAcpi(&o->gmu,g->stream,g->reset_owner,g->reset_held,g->hfi,g->log,&c->gmu);
        if (result!=STATUS_SUCCESS) goto fail;
    } else {
        result = ElishBindGmuWdkMap(&o->gmu, g->api, g->domain, g->reset_owner, g->reset_held,
                                    g->sid, g->bank, g->hfi, g->log, &c->gmu);
        if (result != STATUS_SUCCESS) goto fail;
    }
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
    o->port.gx_oob = g->gx_oob;
    o->profile = *g->profile;
    o->profile.native_port = &o->port;
    o->ready = TRUE;
    o->publisher.profile = &o->profile;
    return STATUS_SUCCESS;
fail:
    o->ddr.enabled = 0;
    if (!service) (void)ElishRetireApssWdk(&o->apss);
    return result;
}

NTSTATUS ElishInitPlatform(ElishPlatformOwner *o, const ElishPlatformGrant *g)
{
    return InitOwner(o, g, NULL, NULL);
}

NTSTATUS ElishInitMappedPlatform(ElishPlatformOwner *o, const ElishPlatformGrant *g, const ElishGmuProvider *p)
{
    return p ? InitOwner(o, g, p, NULL) : STATUS_INVALID_PARAMETER;
}

NTSTATUS ElishInitServicePlatform(ElishPlatformOwner *o, const ElishPlatformGrant *g,
                                  const ElishGmuProvider *p, const ElishDdrService *service)
{
    return p && service ? InitOwner(o, g, p, service) : STATUS_INVALID_PARAMETER;
}

NTSTATUS ElishInitHalServicePlatform(ElishPlatformOwner *o, const ElishPlatformGrant *g,
                                     const ElishDdrService *service)
{
    if (!g || !ElishHalGrantValid(g) || !service) return STATUS_INVALID_PARAMETER;
    return InitOwner(o, g, NULL, service);
}

NTSTATUS ElishConnectPlatformLocked(ElishPlatformOwner *o, const ElishPlatformGrant *g,
                                    const ElishGmuProvider *p, ElishDdrOwner *ledger)
{
    if (KeGetCurrentIrql() != PASSIVE_LEVEL) return STATUS_INVALID_DEVICE_STATE;
    if (!o || !g || !ledger || ledger == &o->ddr || o->consumed || o->shared_gpu.ledger ||
        ledger->lock.context != g->lock.context ||
        ledger->lock.enter != g->lock.enter || ledger->lock.leave != g->lock.leave ||
        (p ? (g->stream || g->api || g->domain) : !ElishHalGrantValid(g)))
        return STATUS_INVALID_PARAMETER;
    ElishDdrService client = {0};
    int rc = elish_ddr_open_locked(&o->shared_gpu, ledger, &client);
    if (rc) return rc == ELISH_RPMH_BUSY ? STATUS_DEVICE_BUSY : STATUS_INVALID_PARAMETER;
    NTSTATUS status = InitOwner(o, g, p, &client);
    /* Init only queries the idle client. No GPU vote has been submitted. */
    if (status != STATUS_SUCCESS && elish_ddr_close_locked(&o->shared_gpu))
        return STATUS_DEVICE_BUSY;
    return status;
}

NTSTATUS ElishDrainPlatform(ElishPlatformOwner *o)
{
    if (!o || !o->ready) return STATUS_INVALID_DEVICE_STATE;
    if (ElishWithdrawRuntime(&o->publisher) != STATUS_SUCCESS || o->claimed ||
        o->port.attempted || o->port.board.stage != A650_ENGINE_OFF ||
        o->ddr.armed || o->ddr.transaction.token || o->ddr.gpu_owner)
        return STATUS_DEVICE_BUSY;
    if (o->mapped) return STATUS_DEVICE_BUSY;
    if (o->provider.pin) o->gmu.retired = TRUE;
    if (!o->gmu.retired && ElishRetireGmuWdkMap(&o->gmu) != STATUS_SUCCESS)
        return STATUS_DEVICE_BUSY;
    if (!o->ddr.service.submit && ElishRetireApssWdk(&o->apss) != STATUS_SUCCESS) return STATUS_DEVICE_BUSY;
    if (o->shared_gpu.ledger && elish_ddr_close_locked(&o->shared_gpu)) return STATUS_DEVICE_BUSY;
    o->ddr.enabled = 0;
    o->ready = FALSE;
    o->publisher.profile = NULL;
    return STATUS_SUCCESS;
}
