#include "elish_native_power.h"
#include "elish_bw.h"

static NTSTATUS PinNative(PVOID ctx,ULONG slot,uint64_t token,ElishApssGrant *g)
{
    ElishNativePower *n=ctx;
    if (!n->ready || n->slot.active_slot!=slot) return STATUS_DEVICE_NOT_READY;
    return n->slot.pin(n->slot.owner,slot,token,g);
}
static VOID UnpinNative(PVOID ctx,PVOID cookie)
{
    ElishNativePower *n=ctx;
    n->slot.unpin(n->slot.owner,cookie);
}

/* Keep both the peer average and any higher peer peak. The valid bit
   follows X|Y, and each of the two distinct VCDs requires commit. */
static BOOLEAN Aggregate(const uint32_t peers[2],const uint32_t floor[2],
                         BOOLEAN on,uint32_t words[2])
{
    for (unsigned i=0;i<2;++i) {
        uint32_t v=peers[i];
        if (!floor[i] || floor[i]>0x3fffu || (v&0xd0000000u)!=0x40000000u ||
            (!!(v&0x20000000u)!=!!(v&0x0fffffffu))) return FALSE;
        if (on && (v&0x3fffu)<floor[i]) v=(v&~0x3fffu)|0x20000000u|floor[i];
        words[i]=v;
    }
    return TRUE;
}

NTSTATUS ElishNativePeersLocked(ElishNativePower *n,const uint32_t peers[2],const uint32_t applied[2])
{
    uint32_t expected[2];
    if (!n || !n->ready || !peers || !applied || KeGetCurrentIrql()!=PASSIVE_LEVEL)
        return STATUS_INVALID_PARAMETER;
    if (n->pending || n->ledger.armed || n->ledger.transaction.token) return STATUS_DEVICE_BUSY;
    n->peers_valid=FALSE;
    if (!Aggregate(peers,n->floor,n->active,expected) ||
        expected[0]!=applied[0] || expected[1]!=applied[1]) return STATUS_DEVICE_CONFIGURATION_ERROR;
    n->peers[0]=peers[0];
    n->peers[1]=peers[1];
    n->peers_valid=TRUE;
    return STATUS_SUCCESS;
}

static int NativeAdmission(void *ctx)
{
    ElishNativePower *n=ctx;
    return InterlockedCompareExchange(&n->input.state,0,0)==1 &&
           n->peers_valid && n->active && !n->pending && n->ledger.config_owner;
}

static NTSTATUS BeginNative(PVOID ctx,BOOLEAN on,uint64_t *key,uint32_t words[2])
{
    ElishNativePower *n=ctx;
    if (!key || !words) return STATUS_INVALID_PARAMETER;
    *key=0;
    if (on && InterlockedCompareExchange(&n->input.state,0,0)!=1) return STATUS_DEVICE_BUSY;
    if (!n->ready || !n->peers_valid || n->pending || n->active==on || !n->ledger.gpu_owner ||
        !n->ledger.config_owner || n->ledger.armed || n->ledger.transaction.token ||
        n->committed==UINT64_MAX || (on && n->committed==UINT64_MAX-1))
        return STATUS_DEVICE_BUSY;
    if (n->ledger.count!=ELISH_DDR_MAX) return STATUS_DEVICE_CONFIGURATION_ERROR;
    for (size_t i=0;i<n->ledger.count;++i) {
        const ElishDdrClient *v=&n->ledger.clients[i];
        if (v->id==ELISH_DDR_GPU && (v->average || v->peak)) return STATUS_DEVICE_BUSY;
    }
    if (!Aggregate(n->peers,n->floor,on,words)) return STATUS_DEVICE_CONFIGURATION_ERROR;
    *key=n->pending=n->committed+1;
    n->requested=on;
    return STATUS_SUCCESS;
}
static VOID FinishNative(PVOID ctx,uint64_t key,BOOLEAN ack)
{
    ElishNativePower *n=ctx;
    if (!key || key!=n->pending || n->transport.config_route) return;
    if (ack) {
        n->committed=key;
        n->active=n->requested;
    }
    n->pending=0;
}

static BOOLEAN NativeDrained(const ElishNativeInput *in)
{
    const ElishNativePower *n=CONTAINING_RECORD(in,ElishNativePower,input);
    const ElishDdrOwner *l=&n->ledger;
    if (!n->ready || n->active || n->pending || n->transport.config_bound ||
        n->transport.config_route || l->gpu_owner || l->config_owner ||
        l->count!=ELISH_DDR_MAX || ((l->armed || l->transaction.token) &&
        l->pending.id==ELISH_DDR_GPU)) return FALSE;
    for (size_t i=0;i<l->count;++i)
        if (l->clients[i].id==ELISH_DDR_GPU)
            return !l->clients[i].average && !l->clients[i].peak;
    return FALSE;
}

NTSTATUS ElishNativeOpenLocked(ElishNativePower *n,const ElishBoardClient *c,
    const uint32_t peers[2],const uint32_t applied[2],const uint32_t floor[2])
{
    if (!n || n->ready || n->transport.initialized || !c || !c->grant ||
        !c->binding || !c->pt || !peers || !applied || !floor || c->native ||
        c->ddr.context || c->ddr.submit || c->ddr.read_ack || c->ddr.lock.context ||
        c->ddr.lock.enter || c->ddr.lock.leave || c->config.context ||
        c->config.submit || c->config.read_ack || KeGetCurrentIrql()!=PASSIVE_LEVEL)
        return STATUS_INVALID_PARAMETER;
    const ElishPlatformGrant *g=c->grant;
    uint32_t check[2];
    if (!g->profile || !ElishBandwidthDb(g->profile->icb_snapshot,g->profile->icb_snapshot_size) ||
        !g->apss.owner || !g->apss.pin || !g->apss.unpin || g->apss.active_slot>1 ||
        !Aggregate(peers,floor,FALSE,check) || check[0]!=applied[0] || check[1]!=applied[1])
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    ElishApssReservation r={n,g->apss.active_slot,PinNative,UnpinNative};
    ElishRpmhIo io={0};
    NTSTATUS st=ElishInitApssWdk(&n->transport,&r,&io);
    if (st!=STATUS_SUCCESS) return st;
    if (elish_ddr_owner_init(&n->ledger,&io,&g->lock,g->clients,g->count,g->applied) ||
        elish_ddr_claim_gpu_locked(&n->ledger,n) || elish_ddr_release_gpu_locked(&n->ledger,n)) {
        if (ElishRetireApssWdk(&n->transport)!=STATUS_SUCCESS) return STATUS_DEVICE_BUSY;
        RtlZeroMemory(n,sizeof(*n));
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    }
    n->slot=g->apss;
    n->grant=*g;
    n->grant.apss=(ElishApssReservation){0};
    n->grant.clients=NULL;
    n->grant.count=0;
    n->grant.applied=NULL;
    n->votes=(ElishConfigVotes){n,BeginNative,FinishNative};
    n->ledger.gpu_admit=NativeAdmission;
    n->ledger.admission=n;
    n->input.resources=(ElishBoardResources){&n->grant,c->binding,c->pt,&n->ledger,&n->transport,&n->votes,NULL};
    n->client=*c;
    n->client.grant=&n->grant;
    n->client.native=&n->input;
    n->input.drained=NativeDrained;
    for (unsigned i=0;i<2;++i) { n->peers[i]=peers[i]; n->floor[i]=floor[i]; }
    n->peers_valid=TRUE;
    n->ready=TRUE;
    return STATUS_SUCCESS;
}

NTSTATUS ElishNativeCloseLocked(ElishNativePower *n)
{
    if (!n || !n->ready || KeGetCurrentIrql()!=PASSIVE_LEVEL) return STATUS_INVALID_PARAMETER;
    if (InterlockedCompareExchange(&n->input.state,0,0) ||
        n->active || n->pending || n->ledger.config_owner || n->ledger.gpu_owner ||
        n->ledger.armed || n->ledger.transaction.token ||
        ElishRetireApssWdk(&n->transport)!=STATUS_SUCCESS) return STATUS_DEVICE_BUSY;
    RtlZeroMemory(n,sizeof(*n));
    return STATUS_SUCCESS;
}

NTSTATUS ElishNativePnp(ElishBoardProvider *p,const IO_STACK_LOCATION *s,ElishNativePower *n)
{
    if (!p || !s || !n || !n->ready) return STATUS_INVALID_PARAMETER;
    return ElishProviderPnp(p,s,s->MinorFunction==IRP_MN_START_DEVICE ? &n->client : NULL);
}
