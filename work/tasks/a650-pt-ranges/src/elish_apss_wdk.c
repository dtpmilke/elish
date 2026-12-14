#include "elish_apss_wdk.h"

enum { Ready, Pinning, Active, Ending, Retired };
enum {
    TcsStride = 672, CmdStride = 20,
    IrqStatus = 4, IrqClear = 8, Wait = 0x10, Control = 0x14, Enable = 0x1c,
    Message = 0x30, Address = 0x34, Data = 0x38, Status = 0x3c, Commands = 3
};

static BOOLEAN GrantValid(const ElishApssGrant *g, ULONG slot, uint64_t token)
{
    /* elish APSS, not the separate display RSC. Do not infer ownership
       from a matching address: pin must also hold the exclusive slot. */
    const uint64_t drv2 = UINT64_C(0x18220000);
    const SIZE_T tcs = 0xd00;
    if (slot > 1 || g->drv_id != 2 || g->tcs_physical != drv2 + tcs ||
        g->token != token || g->bytes > 0x10000u - tcs) return FALSE;
    SIZE_T required = slot * TcsStride + (Commands - 1) * CmdStride + Status + sizeof(ULONG);
    return g->cookie && g->slot == slot && g->window && !((ULONG_PTR)g->window & 3) &&
           g->bytes >= required && (ULONG_PTR)g->window <= MAXULONG_PTR - (g->bytes - 1);
}

static int ClaimRoute(void *context, uint64_t token, unsigned *slot,BOOLEAN cfg)
{
    ElishApssWdk *ctx = context;
    if (!token || !slot) return -1;
    KIRQL irql;
    KeAcquireSpinLock(&ctx->lock, &irql);
    if (ctx->phase != Ready || (cfg && !ctx->config_bound)) {
        KeReleaseSpinLock(&ctx->lock, irql);
        return -1;
    }
    ctx->phase = Pinning;
    ctx->config_route=cfg;
    KeReleaseSpinLock(&ctx->lock, irql);

    ElishApssGrant grant = {0};
    ULONG requested = ctx->reservation.active_slot;
    NTSTATUS status = ctx->reservation.pin(ctx->reservation.owner, requested, token, &grant);
    BOOLEAN acquired = status == STATUS_SUCCESS && GrantValid(&grant, requested, token);
    if (!acquired && grant.cookie)
        ctx->reservation.unpin(ctx->reservation.owner, grant.cookie);

    KeAcquireSpinLock(&ctx->lock, &irql);
    if (acquired) {
        ctx->grant = grant;
        ctx->token = token;
        ctx->phase = Active;
        *slot = requested;
    } else {
        ctx->config_route=FALSE;
        ctx->phase = Ready;
    }
    KeReleaseSpinLock(&ctx->lock, irql);
    return acquired ? 0 : -1;
}

static void FinishRoute(void *context, uint64_t token, unsigned slot,BOOLEAN cfg)
{
    ElishApssWdk *ctx = context;
    KIRQL irql;
    KeAcquireSpinLock(&ctx->lock, &irql);
    if (ctx->phase != Active || ctx->config_route!=cfg || ctx->token != token || ctx->grant.slot != slot) {
        KeReleaseSpinLock(&ctx->lock, irql);
        return;
    }
    ctx->phase = Ending;
    PVOID cookie = ctx->grant.cookie;
    RtlZeroMemory(&ctx->grant, sizeof(ctx->grant));
    ctx->token = 0;
    KeReleaseSpinLock(&ctx->lock, irql);
    ctx->reservation.unpin(ctx->reservation.owner, cookie);
    KeAcquireSpinLock(&ctx->lock, &irql);
    ctx->config_route=FALSE;
    ctx->phase = Ready;
    KeReleaseSpinLock(&ctx->lock, irql);
}

static BOOLEAN Allowed(ULONG slot, unsigned offset, BOOLEAN writing, uint32_t value,BOOLEAN cfg)
{
    static const uint32_t addresses[Commands] = {0x50000, 0x50004, 0x5007c};
    static const uint32_t config[2] = {0x500a4,0x50074};
    if (offset == IrqStatus) return !writing;
    if (offset == IrqClear) return writing && value == (1u << slot);
    unsigned base = slot * TcsStride;
    if ((offset & 3) || offset < base) return FALSE;
    unsigned field = offset - base;
    if (field == Wait || field == Enable) return !writing || value == 0 || value == (cfg ? 3u : 7u);
    if (field == Control) return !writing || value == 0 || value == 0x10000 || value == 0x1010000;
    if (field < Message || field > Status + (Commands - 1) * CmdStride) return FALSE;
    unsigned command = (field - Message) / CmdStride;
    if (cfg && command>=RTL_NUMBER_OF(config)) return FALSE;
    field -= command * CmdStride;
    if (field == Status) return !writing;
    if (!writing) return FALSE;
    if (field == Message) return value == 0x10108;
    if (field == Address) return value == (cfg ? config[command] : addresses[command]);
    if (field == Data)
        return (value & 0xd0000000u) == 0x40000000u &&
               ((value & 0x20000000u) != 0) == ((value & 0x0fffffffu) != 0);
    return FALSE;
}

static int ReadRoute(void *context, unsigned offset, uint32_t *value,BOOLEAN cfg)
{
    ElishApssWdk *ctx = context;
    KIRQL irql;
    if (!value) return -1;
    KeAcquireSpinLock(&ctx->lock, &irql);
    BOOLEAN allowed = ctx->phase == Active && ctx->config_route==cfg && Allowed(ctx->grant.slot, offset, FALSE, 0,cfg);
    if (allowed) {
        uint32_t result = READ_REGISTER_ULONG(ctx->grant.window + offset / sizeof(ULONG));
        if (offset == IrqStatus && result != UINT32_MAX)
            result &= 1u << ctx->grant.slot;
        *value = result;
    }
    KeReleaseSpinLock(&ctx->lock, irql);
    return allowed ? 0 : -1;
}

static int WriteRoute(void *context, unsigned offset, uint32_t value,BOOLEAN cfg)
{
    ElishApssWdk *ctx = context;
    KIRQL irql;
    KeAcquireSpinLock(&ctx->lock, &irql);
    BOOLEAN allowed = ctx->phase == Active && ctx->config_route==cfg && Allowed(ctx->grant.slot, offset, TRUE, value,cfg);
    if (allowed)
        WRITE_REGISTER_ULONG(ctx->grant.window + offset / sizeof(ULONG), value);
    KeReleaseSpinLock(&ctx->lock, irql);
    return allowed ? 0 : -1;
}

static void Order(void *context)
{
    UNREFERENCED_PARAMETER(context);
    KeMemoryBarrier();
}

static void Delay(void *context, unsigned us)
{
    UNREFERENCED_PARAMETER(context);
    KeStallExecutionProcessor(us);
}

/* Both views share the phase, reservation and grant. Only the view
   which acquired the slot may access it, even if token values coincide. */
static int Claim(void *c,uint64_t k,unsigned *i) {return ClaimRoute(c,k,i,FALSE);}
static int Read(void *c,unsigned o,uint32_t *v) {return ReadRoute(c,o,v,FALSE);}
static int Write(void *c,unsigned o,uint32_t v) {return WriteRoute(c,o,v,FALSE);}
static void Finish(void *c,uint64_t k,unsigned i) {FinishRoute(c,k,i,FALSE);}
static int ClaimCfg(void *c,uint64_t k,unsigned *i) {return ClaimRoute(c,k,i,TRUE);}
static int ReadCfg(void *c,unsigned o,uint32_t *v) {return ReadRoute(c,o,v,TRUE);}
static int WriteCfg(void *c,unsigned o,uint32_t v) {return WriteRoute(c,o,v,TRUE);}
static void FinishCfg(void *c,uint64_t k,unsigned i) {FinishRoute(c,k,i,TRUE);}

NTSTATUS ElishInitApssWdk(ElishApssWdk *ctx,const ElishApssReservation *reservation,ElishRpmhIo *io)
{
    if (!ctx || !reservation || !io || !reservation->owner || !reservation->pin ||
        !reservation->unpin || reservation->active_slot > 1)
        return STATUS_INVALID_PARAMETER;
    if (InterlockedCompareExchange(&ctx->initialized, -1, 0) != 0)
        return STATUS_INVALID_DEVICE_STATE;
    KeInitializeSpinLock(&ctx->lock);
    ctx->phase = Ready;
    ctx->reservation = *reservation;
    ctx->config_route=ctx->config_bound=FALSE;
    *io = (ElishRpmhIo){ctx, Claim, Read, Write, Order, Delay, Finish};
    InterlockedExchange(&ctx->initialized, 1);
    return STATUS_SUCCESS;
}

NTSTATUS ElishInitConfigApss(ElishApssWdk *ctx,ElishRpmhIo *io)
{
    if (!ctx || !io || ctx->initialized!=1) return STATUS_INVALID_PARAMETER;
    KIRQL irql;
    KeAcquireSpinLock(&ctx->lock,&irql);
    BOOLEAN ok=ctx->phase==Ready && !ctx->config_bound;
    if (ok) {
        ctx->config_bound=TRUE;
        *io=(ElishRpmhIo){ctx,ClaimCfg,ReadCfg,WriteCfg,Order,Delay,FinishCfg};
    }
    KeReleaseSpinLock(&ctx->lock,irql);
    return ok ? STATUS_SUCCESS : STATUS_DEVICE_BUSY;
}
NTSTATUS ElishDropConfigApss(ElishApssWdk *ctx)
{
    if (!ctx || ctx->initialized!=1) return STATUS_INVALID_PARAMETER;
    KIRQL irql;
    KeAcquireSpinLock(&ctx->lock,&irql);
    BOOLEAN ok=ctx->config_bound && !ctx->config_route;
    if (ok) ctx->config_bound=FALSE;
    KeReleaseSpinLock(&ctx->lock,irql);
    return ok ? STATUS_SUCCESS : STATUS_DEVICE_BUSY;
}

/* Only the transport can enter these states, after all three ACKs. A
   retry resumes readback of the last cleanup write, never submission. */
static BOOLEAN VerifyingCleanup(const ElishRpmhTx *tx)
{
    return tx->state >= ELISH_RPMH_VERIFY_TRIGGER_OFF && tx->state <= ELISH_RPMH_VERIFY_IRQ;
}

static BOOLEAN MatchesClient(ElishApssWdk *ctx, const ElishDdrOwner *ledger,
                             uint64_t token, ULONG client)
{
    const ElishRpmhTx *tx = &ledger->transaction;
    return !ctx->config_route && ledger->enabled && ledger->armed && !ledger->service.submit &&
        ledger->io.context == ctx && ledger->io.claim == Claim &&
        tx->io.context == ctx && tx->io.finish == Finish &&
        tx->index < 2 && ledger->last_token == token && tx->token == token &&
        ledger->count == ELISH_DDR_MAX && ledger->changed < ledger->count &&
        ledger->clients[ledger->changed].id == client && ledger->pending.id == client &&
        (client != ELISH_DDR_GPU || ledger->gpu_owner);
}

_Use_decl_annotations_
NTSTATUS ElishCaptureApssLocked(ElishApssWdk *ctx, const ElishDdrOwner *ledger,
                                uint64_t token, ULONG client, ElishApssCompletion *out)
{
    if (KeGetCurrentIrql() != PASSIVE_LEVEL) return STATUS_INVALID_DEVICE_STATE;
    if (!ctx || !ledger || !out || !token || !client || client > ELISH_DDR_MAX)
        return STATUS_INVALID_PARAMETER;
    if (ledger->transaction.state != ELISH_RPMH_PENDING || !MatchesClient(ctx, ledger, token, client))
        return STATUS_INVALID_DEVICE_STATE;
    KIRQL irql;
    KeAcquireSpinLock(&ctx->lock, &irql);
    NTSTATUS status = STATUS_INVALID_DEVICE_STATE;
    ULONG slot = ledger->transaction.index;
    if (ctx->phase == Active && ctx->token == token && GrantValid(&ctx->grant, slot, token)) {
        status = STATUS_DEVICE_BUSY;
        unsigned i = ctx->notices[0] ? 1 : 0;
        if (!ctx->notices[i] && ctx->notices[0] != out && ctx->notices[1] != out) {
            *out = (ElishApssCompletion){ctx->grant.cookie,token,ctx->grant.drv_id,slot,client};
            ctx->notices[i] = out;
            status = STATUS_SUCCESS;
        }
    }
    KeReleaseSpinLock(&ctx->lock, irql);
    return status;
}

_Use_decl_annotations_
NTSTATUS ElishReleaseApssNotice(ElishApssWdk *ctx, const ElishApssCompletion *notice)
{
    if (KeGetCurrentIrql() != PASSIVE_LEVEL) return STATUS_INVALID_DEVICE_STATE;
    if (!ctx || !notice || InterlockedCompareExchange(&ctx->initialized, 1, 1) != 1)
        return STATUS_INVALID_PARAMETER;
    KIRQL irql;
    KeAcquireSpinLock(&ctx->lock, &irql);
    unsigned i = ctx->notices[0] == notice ? 0 : 1;
    BOOLEAN found = ctx->notices[i] == notice;
    if (found) ctx->notices[i] = NULL;
    KeReleaseSpinLock(&ctx->lock, irql);
    return found ? STATUS_SUCCESS : STATUS_INVALID_DEVICE_STATE;
}

_Use_decl_annotations_
NTSTATUS ElishCompleteApssDdr(ElishApssWdk *ctx, ElishDdrOwner *ledger,
                             const ElishApssCompletion *notice)
{
    if (KeGetCurrentIrql() != PASSIVE_LEVEL) return STATUS_INVALID_DEVICE_STATE;
    if (!ctx || !ledger || !notice || !notice->cookie || !notice->token ||
        notice->drv_id != 2 || notice->slot > 1 || !notice->client ||
        notice->client > ELISH_DDR_MAX || !ledger->lock.enter || !ledger->lock.leave)
        return STATUS_INVALID_PARAMETER;
    const ElishApssCompletion n = *notice;
    if (ledger->lock.enter(ledger->lock.context)) return STATUS_DEVICE_BUSY;
    NTSTATUS result = STATUS_INVALID_DEVICE_STATE;
    const ElishRpmhTx *tx = &ledger->transaction;
    if (tx->index == n.slot && (tx->state == ELISH_RPMH_PENDING || VerifyingCleanup(tx)) &&
        MatchesClient(ctx, ledger, n.token, n.client)) {
        KIRQL irql;
        KeAcquireSpinLock(&ctx->lock, &irql);
        BOOLEAN matches = (ctx->notices[0] == notice || ctx->notices[1] == notice) &&
                          ctx->phase == Active && ctx->token == n.token &&
                          ctx->grant.cookie == n.cookie && GrantValid(&ctx->grant, n.slot, n.token);
        KeReleaseSpinLock(&ctx->lock, irql);
        /* The notice is only a wake-up. The transport must independently
           see the owned IRQ, three command completions and final clear. */
        if (matches) {
            int rc = elish_ddr_owner_poll_locked(ledger, 1);
            result = rc == ELISH_RPMH_OK ? STATUS_SUCCESS :
                     (rc == ELISH_RPMH_TIMEOUT ||
                      (rc == ELISH_RPMH_IO && (tx->incomplete_mask || VerifyingCleanup(tx))))
                     ? STATUS_DEVICE_BUSY : STATUS_IO_DEVICE_ERROR;
        }
    }
    ledger->lock.leave(ledger->lock.context);
    return result;
}

NTSTATUS ElishRetireApssWdk(ElishApssWdk *ctx)
{
    if (!ctx || InterlockedCompareExchange(&ctx->initialized, 1, 1) != 1)
        return STATUS_INVALID_DEVICE_STATE;
    KIRQL irql;
    KeAcquireSpinLock(&ctx->lock, &irql);
    BOOLEAN idle = (ctx->phase == Ready || ctx->phase == Retired) &&
                   !ctx->config_bound && !ctx->notices[0] && !ctx->notices[1];
    if (idle) {
        ctx->phase = Retired;
        RtlZeroMemory(&ctx->reservation, sizeof(ctx->reservation));
    }
    KeReleaseSpinLock(&ctx->lock, irql);
    return idle ? STATUS_SUCCESS : STATUS_DEVICE_BUSY;
}
