#include "elish_board_source.h"
#include "elish_bw.h"

static NTSTATUS PollConfig(ElishBoardSource *s)
{
    const uint64_t token=s->tx.token;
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
    NTSTATUS status=SetConfigLocked(s,on);
    lock.leave(lock.context);
    return status;
}

static NTSTATUS BoardAcquire(PVOID context,ElishPowerRequest request,PVOID *token)
{
    ElishBoardSource *s=context;
    if (!token || !s->ready || s->refs<=0 || KeGetCurrentIrql()!=PASSIVE_LEVEL)
        return STATUS_INVALID_DEVICE_STATE;
    *token=NULL;
    if (request!=ElishCxF0) {
        if (!s->active || !s->cx || s->tx.token ||
            (request!=ElishMmu1Active && request!=ElishGxF0)) return STATUS_INVALID_DEVICE_STATE;
        return s->platform.acquire(s->platform.context,request,token);
    }
    if (s->cx || s->active || s->tx.token) return STATUS_DEVICE_BUSY;
    NTSTATUS status=s->platform.acquire(s->platform.context,request,&s->cx);
    if (s->cx) *token=s;
    if (status!=STATUS_SUCCESS) return status;
    if (!s->cx) return STATUS_INVALID_DEVICE_STATE;
    /* Returning the token even on failure lets StopPower drain late ACKs. */
    return SetConfig(s,TRUE);
}

static NTSTATUS BoardRelease(PVOID context,ElishPowerRequest request,PVOID token)
{
    ElishBoardSource *s=context;
    if (!s->cx || !token || KeGetCurrentIrql()!=PASSIVE_LEVEL) return STATUS_INVALID_DEVICE_STATE;
    if (request==ElishMmu1Active || request==ElishGxF0)
        return s->platform.release(s->platform.context,request,token);
    if (request!=ElishCxF0 || token!=s) return STATUS_INVALID_PARAMETER;
    NTSTATUS status=SetConfig(s,FALSE);
    if (status!=STATUS_SUCCESS) return status;
    status=s->platform.release(s->platform.context,request,s->cx);
    if (status==STATUS_SUCCESS) s->cx=NULL;
    return status;
}

static NTSTATUS BoardSample(PVOID context,PVOID mmu,ElishPowerSignal signal,ULONG *out)
{
    ElishBoardSource *s=context;
    if (!s->cx || !s->active || s->tx.token || !mmu || !out) return STATUS_INVALID_DEVICE_STATE;
    return s->platform.sample(s->platform.context,mmu,signal,out);
}

NTSTATUS ElishInitBoardSourceLocked(ElishBoardSource *s,const ElishPlatformGrant *g,
    const ElishGmuProvider *p,ElishDdrOwner *ledger,ElishApssWdk *shared,const ElishConfigVotes *supply)
{
    if (!s || s->ready || s->refs || !g || !ledger || !shared || !supply ||
        KeGetCurrentIrql()!=PASSIVE_LEVEL || !supply->begin || !supply->finish || !supply->owner ||
        shared->initialized!=1 || shared->config_route || ledger->io.context!=shared ||
        supply->owner!=shared->reservation.owner || !ledger->enabled || ledger->armed ||
        ledger->service.submit || ledger->transaction.token || ledger->gpu_owner ||
        g->lock.context!=ledger->lock.context || !g->lock.enter || !g->lock.leave ||
        g->lock.enter!=ledger->lock.enter || g->lock.leave!=ledger->lock.leave ||
        !g->profile || !g->profile->pdo || !g->profile->mmu1_pdo ||
        g->profile->pdo==g->profile->mmu1_pdo ||
        !ElishBandwidthDb(g->profile->icb_snapshot,g->profile->icb_snapshot_size) ||
        !g->power.acquire || !g->power.release || !g->power.sample ||
        g->sid!=ELISH_GMU_KERNEL_SID || g->bank!=ELISH_GMU_KERNEL_CB ||
        (p ? (g->api || g->domain || p->mmu1!=g->profile->mmu1_pdo ||
              !p->pin || !p->unpin || !ElishValidateGmuRequest(&p->ops,g->hfi,g->log))
           : (!g->api || !g->domain))) return STATUS_INVALID_PARAMETER;
    NTSTATUS status=ElishInitConfigApss(&s->config,&shared->reservation,&s->io);
    if (status!=STATUS_SUCCESS) return status;
    s->ledger=ledger;
    s->votes=*supply;
    s->grant=*g;
    if (p) s->mmu=*p;
    s->platform=g->power;
    s->grant.power=(ElishPowerProvider){s,BoardAcquire,BoardRelease,BoardSample};
    s->ready=TRUE;
    return STATUS_SUCCESS;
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
    if (InterlockedCompareExchange(&s->refs,0,0) || s->cx || s->active || s->tx.token ||
        s->ledger->gpu_owner) return STATUS_DEVICE_BUSY;
    NTSTATUS status=ElishRetireApssWdk(&s->config);
    if (status==STATUS_SUCCESS) s->ready=FALSE;
    return status;
}
