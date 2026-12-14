#include "elish_board_source.h"
#include "elish_bw.h"

static NTSTATUS PollConfig(ElishBoardSource *s)
{
    const uint64_t token=s->tx.token;
    if (s->service.submit) {
        uint64_t actual=0;
        unsigned mask=~0u;
        if (!token || s->service.read_ack(s->service.context,50,&actual,&mask) ||
            actual!=token || mask!=(s->requested ? 3u : 0u)) return STATUS_IO_TIMEOUT;
        s->last=token;
        s->active=s->requested;
        s->tx.token=0;
        return STATUS_SUCCESS;
    }
    if (s->tx.state==ELISH_RPMH_CFG_PRETRIGGER) {
        if (elish_rpmh_cfg_cancel_unsubmitted(&s->tx)) return STATUS_IO_DEVICE_ERROR;
        s->votes.finish(s->votes.owner,token,FALSE);
        return STATUS_SUCCESS;
    }
    int rc=elish_rpmh_cfg_poll(&s->tx,50);
    if (rc) return rc==ELISH_RPMH_TIMEOUT ? STATUS_IO_TIMEOUT : STATUS_IO_DEVICE_ERROR;
    s->last=token;
    s->active=s->requested;
    s->votes.finish(s->votes.owner,token,TRUE);
    return STATUS_SUCCESS;
}

static NTSTATUS SetConfigLocked(ElishBoardSource *s,BOOLEAN on)
{
    if (s->tx.token) {
        NTSTATUS status=PollConfig(s);
        if (status!=STATUS_SUCCESS) return status;
    }
    if (s->active==on) return STATUS_SUCCESS;
    if (!s->ledger->enabled || s->ledger->armed || s->ledger->transaction.token ||
        !s->ledger->gpu_owner) return STATUS_DEVICE_BUSY;

    if (s->service.submit) {
        /* Another source may have completed a whole power cycle between
           our initialization and the exclusive DDR bridge claim. */
        if (on) {
            uint64_t settled=0;
            unsigned mask=~0u;
            if (s->service.read_ack(s->service.context,1,&settled,&mask) ||
                mask || settled<s->last) return STATUS_DEVICE_BUSY;
            s->last=settled;
        }
        if (s->last==UINT64_MAX || (on && s->last==UINT64_MAX-1)) return STATUS_DEVICE_BUSY;
        const uint64_t next=s->last+1;
        if (s->service.submit(s->service.context,next,on)==ELISH_RPMH_BUSY)
            return STATUS_DEVICE_BUSY;
        s->requested=on;
        s->tx.token=next;
        return PollConfig(s);
    }
    uint32_t words[2]={0};
    uint64_t key=0;
    NTSTATUS status=s->votes.begin(s->votes.owner,on,&key,words);
    if (status!=STATUS_SUCCESS) {
        if (key) s->votes.finish(s->votes.owner,key,FALSE);
        return NT_SUCCESS(status) ? STATUS_INVALID_DEVICE_STATE : status;
    }
    if (!key || key<=s->last || (on && (key==UINT64_MAX ||
        !(words[0]&0x20000000u) || !(words[1]&0x20000000u)))) {
        if (key) s->votes.finish(s->votes.owner,key,FALSE);
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    }
    s->requested=on;
    int rc=elish_rpmh_cfg_start(&s->tx,&s->io,key,words);
    if (rc) {
        /* An uncertain trigger retains the slot AND the aggregate. Never
           replay it. A later teardown can poll a late completion. */
        if (!s->tx.token) s->votes.finish(s->votes.owner,key,FALSE);
        return rc==ELISH_RPMH_BUSY ? STATUS_DEVICE_BUSY : STATUS_IO_DEVICE_ERROR;
    }
    return PollConfig(s);
}

static NTSTATUS SetConfig(ElishBoardSource *s,BOOLEAN on)
{
    const ElishDdrLock lock=s->ledger->lock;
    if (lock.enter(lock.context)) return STATUS_DEVICE_BUSY;
    ElishDdrOwner *ledger=s->ledger;
    NTSTATUS status=STATUS_DEVICE_BUSY;
    if (s->gpu_claim) {
        if (ledger->config_owner!=s || ledger->gpu_owner!=s->gpu_claim || !ledger->enabled)
            goto done;
    } else if (on) {
        if (!ledger->enabled || !ledger->gpu_owner || ledger->config_owner) goto done;
        s->gpu_claim=ledger->gpu_owner;
        ledger->config_owner=s;
    } else {
        /* CX may have been acquired before configuration could start. */
        if (!s->active && !s->tx.token) status=STATUS_SUCCESS;
        goto done;
    }
    status=SetConfigLocked(s,on);
    if (!s->active && !s->tx.token) {
        ledger->config_owner=NULL;
        s->gpu_claim=NULL;
    }
done:
    lock.leave(lock.context);
    return status;
}

/* Called before MMU1/GX and from the existing bus checks around DMA, CM3
   and teardown. Release the passive lock before calling platform code. */
static BOOLEAN ConfigStillActive(ElishBoardSource *s)
{
    if (!s->cx || !s->active || s->tx.token) return FALSE;
    const ElishDdrLock lock=s->ledger->lock;
    if (KeGetCurrentIrql()!=PASSIVE_LEVEL || lock.enter(lock.context)) return FALSE;
    uint64_t key=0;
    unsigned mask=0;
    BOOLEAN valid=s->ledger->enabled && s->gpu_claim && s->ledger->config_owner==s &&
        s->ledger->gpu_owner==s->gpu_claim;
    if (valid && s->service.submit)
        valid=!s->service.read_ack(s->service.context,1,&key,&mask) && key==s->last && mask==3u;
    lock.leave(lock.context);
    return valid;
}

static NTSTATUS BoardAcquireEntered(PVOID context,ElishPowerRequest request,PVOID *token)
{
    ElishBoardSource *s=context;
    if (!token || !s->ready || s->refs<=0 || KeGetCurrentIrql()!=PASSIVE_LEVEL)
        return STATUS_INVALID_DEVICE_STATE;
    *token=NULL;
    if (request!=ElishCxF0) {
        if ((request!=ElishMmu1Active && request!=ElishGxReference) ||
            !ConfigStillActive(s)) return STATUS_INVALID_DEVICE_STATE;
        BOOLEAN mmu=request==ElishMmu1Active;
        if (s->gx_token || (mmu ? s->mmu_token!=NULL : !s->mmu_ready))
            return STATUS_INVALID_DEVICE_STATE;
        NTSTATUS acquired=s->platform.acquire(s->platform.context,request,token);
        /* A partial acquisition still owns its token until release succeeds. */
        if (mmu) {
            s->mmu_token=*token;
            s->mmu_ready=acquired==STATUS_SUCCESS && *token!=NULL;
        } else s->gx_token=*token;
        return acquired==STATUS_SUCCESS && !*token ? STATUS_INVALID_DEVICE_STATE : acquired;
    }
    if (s->cx || s->active || s->tx.token) return STATUS_DEVICE_BUSY;
    NTSTATUS status=s->platform.acquire(s->platform.context,request,&s->cx);
    if (s->cx) *token=s;
    if (status!=STATUS_SUCCESS) return status;
    if (!s->cx) return STATUS_INVALID_DEVICE_STATE;
    /* Returning the token even on failure lets StopPower drain late ACKs. */
    return SetConfig(s,TRUE);
}

static NTSTATUS BoardAcquire(PVOID context,ElishPowerRequest request,PVOID *token)
{
    ElishBoardSource *s=context;
    if (InterlockedCompareExchange(&s->admission,1,0)) {
        if (token) *token=NULL;
        return STATUS_INVALID_DEVICE_STATE;
    }
    NTSTATUS status=BoardAcquireEntered(context,request,token);
    InterlockedDecrement(&s->admission);
    return status;
}

static NTSTATUS BoardRelease(PVOID context,ElishPowerRequest request,PVOID token)
{
    ElishBoardSource *s=context;
    if (!s->cx || !token || KeGetCurrentIrql()!=PASSIVE_LEVEL) return STATUS_INVALID_DEVICE_STATE;
    if (request==ElishMmu1Active || request==ElishGxReference) {
        BOOLEAN mmu=request==ElishMmu1Active;
        PVOID *held=mmu ? &s->mmu_token : &s->gx_token;
        if (token!=*held) return STATUS_INVALID_DEVICE_STATE;
        if (mmu && s->gx_token) return STATUS_DEVICE_BUSY;
        NTSTATUS released=s->platform.release(s->platform.context,request,token);
        if (released==STATUS_SUCCESS) {
            *held=NULL;
            if (mmu) s->mmu_ready=FALSE;
        }
        return released;
    }
    if (request!=ElishCxF0 || token!=s) return STATUS_INVALID_PARAMETER;
    /* Check before touching SN11/CN0, even if lower release would refuse. */
    if (s->mmu_token || s->gx_token) return STATUS_DEVICE_BUSY;
    NTSTATUS status=SetConfig(s,FALSE);
    if (status!=STATUS_SUCCESS) return status;
    status=s->platform.release(s->platform.context,request,s->cx);
    if (status==STATUS_SUCCESS) s->cx=NULL;
    return status;
}

static NTSTATUS BoardSample(PVOID context,PVOID mmu,ElishPowerSignal signal,ULONG *out)
{
    ElishBoardSource *s=context;
    if (!mmu || !out || !s->mmu_ready || mmu!=s->mmu_token ||
        !ConfigStillActive(s)) return STATUS_INVALID_DEVICE_STATE;
    return s->platform.sample(s->platform.context,mmu,signal,out);
}

static NTSTATUS InitSource(ElishBoardSource *s,const ElishPlatformGrant *g,
    const ElishGmuProvider *p,ElishDdrOwner *ledger,ElishApssWdk *shared,
    const ElishConfigVotes *supply,const ElishConfigService *service)
{
    if (!s || s->ready || s->refs || s->ledger || !g || !ledger ||
        KeGetCurrentIrql()!=PASSIVE_LEVEL || !ledger->enabled || ledger->armed ||
        ledger->transaction.token || ledger->gpu_owner || ledger->config_owner ||
        g->lock.context!=ledger->lock.context || !g->lock.enter || !g->lock.leave ||
        g->lock.enter!=ledger->lock.enter || g->lock.leave!=ledger->lock.leave ||
        !g->profile || !g->profile->pdo || !g->profile->mmu1_pdo ||
        g->profile->pdo==g->profile->mmu1_pdo ||
        !ElishBandwidthDb(g->profile->icb_snapshot,g->profile->icb_snapshot_size) ||
        !g->power.acquire || !g->power.release || !g->power.sample ||
        g->sid!=ELISH_GMU_KERNEL_SID || g->bank!=ELISH_GMU_KERNEL_CB ||
        (p ? (g->stream || g->api || g->domain || p->mmu1!=g->profile->mmu1_pdo ||
              !p->pin || !p->unpin || !p->sync_active || !p->unmap_active ||
              !ElishValidateGmuRequest(&p->ops,g->hfi,g->log))
           : !ElishHalGrantValid(g))) return STATUS_INVALID_PARAMETER;
    if (service) {
        if (!service->context || !service->submit || !service->read_ack ||
            service->context!=ledger->service.context || !ledger->service.submit ||
            !ledger->service.read_ack || ledger->io.claim || shared || supply ||
            g->apss.owner || g->apss.pin || g->apss.unpin || g->apss.active_slot ||
            g->clients || g->applied || g->count) return STATUS_INVALID_PARAMETER;
        uint64_t key=0;
        unsigned mask=~0u;
        if (service->read_ack(service->context,1,&key,&mask) || mask || key>=UINT64_MAX-1)
            return STATUS_DEVICE_BUSY;
        s->last=key;
        s->service=*service;
    } else {
        if (!shared || !supply || !supply->begin || !supply->finish || !supply->owner ||
            shared->initialized!=1 || ledger->io.context!=shared || ledger->service.submit ||
            supply->owner!=shared->reservation.owner) return STATUS_INVALID_PARAMETER;
        NTSTATUS status=ElishInitConfigApss(shared,&s->io);
        if (status!=STATUS_SUCCESS) return status;
        s->config=shared;
        s->votes=*supply;
    }
    s->ledger=ledger;
    s->grant=*g;
    if (p) s->mmu=*p;
    s->platform=g->power;
    s->grant.power=(ElishPowerProvider){s,BoardAcquire,BoardRelease,BoardSample};
    s->ready=TRUE;
    return STATUS_SUCCESS;
}

NTSTATUS ElishInitBoardSourceLocked(ElishBoardSource *s,const ElishPlatformGrant *g,
    const ElishGmuProvider *p,ElishDdrOwner *ledger,ElishApssWdk *shared,const ElishConfigVotes *supply)
{
    return InitSource(s,g,p,ledger,shared,supply,NULL);
}
NTSTATUS ElishInitServiceBoardLocked(ElishBoardSource *s,const ElishPlatformGrant *g,
    const ElishGmuProvider *p,ElishDdrOwner *ledger,const ElishConfigService *service)
{
    return InitSource(s,g,p,ledger,NULL,NULL,service);
}
static VOID GrantReference(PVOID context)
{
    InterlockedIncrement(&((ElishBoardSource *)context)->refs);
}
static VOID GrantDereference(PVOID context)
{
    InterlockedDecrement(&((ElishBoardSource *)context)->refs);
}

NTSTATUS ElishAnswerBoardGrant(ElishBoardSource *s,PDEVICE_OBJECT pdo,const IO_STACK_LOCATION *stack)
{
    if (!s || !pdo || !stack || KeGetCurrentIrql()!=PASSIVE_LEVEL) return STATUS_INVALID_PARAMETER;
    if (stack->MajorFunction!=IRP_MJ_PNP || stack->MinorFunction!=IRP_MN_QUERY_INTERFACE ||
        !stack->Parameters.QueryInterface.InterfaceType ||
        memcmp(stack->Parameters.QueryInterface.InterfaceType,&ElishGrantGuid,sizeof(GUID)) ||
        stack->Parameters.QueryInterface.Version!=ELISH_GRANT_VERSION ||
        stack->Parameters.QueryInterface.Size!=sizeof(ElishGrantInterface)) return STATUS_NOT_SUPPORTED;
    if (!s->ready || s->grant.profile->pdo!=pdo || !stack->Parameters.QueryInterface.Interface ||
        stack->Parameters.QueryInterface.InterfaceSpecificData) return STATUS_INVALID_PARAMETER;
    GrantReference(s);
    ElishGrantInterface result={{sizeof(result),ELISH_GRANT_VERSION,s,GrantReference,GrantDereference},
        &s->grant,s->mmu.pin ? &s->mmu : NULL,s->ledger};
    RtlCopyMemory(stack->Parameters.QueryInterface.Interface,&result,sizeof(result));
    return STATUS_SUCCESS;
}

NTSTATUS ElishRetireBoardSourceLocked(ElishBoardSource *s)
{
    if (!s || !s->ready || KeGetCurrentIrql()!=PASSIVE_LEVEL) return STATUS_INVALID_DEVICE_STATE;
    if (InterlockedCompareExchange(&s->refs,0,0) || (InterlockedCompareExchange(&s->admission,0,0)&1) ||
        s->cx || s->active || s->tx.token ||
        s->ledger->gpu_owner || s->gpu_claim || s->ledger->config_owner) return STATUS_DEVICE_BUSY;
    NTSTATUS status=s->service.submit ? STATUS_SUCCESS : ElishDropConfigApss(s->config);
    /* InitSource rejects an old ledger. Clear all borrowed callbacks as
       well, so a subsequent start can change from service to APSS. */
    if (status==STATUS_SUCCESS) RtlZeroMemory(s,sizeof(*s));
    return status;
}
