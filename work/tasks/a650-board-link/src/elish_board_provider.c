#include "elish_board_provider.h"

/* No passive lock is taken under this gate. A request admitted before
   STOP still belongs to the pinned arbiter until the upper client drains. */
static BOOLEAN AdmitVote(ElishBoardProvider *p)
{
    KIRQL irql;
    KeAcquireSpinLock(&p->gate,&irql);
    BOOLEAN allowed=p->online;
    KeReleaseSpinLock(&p->gate,irql);
    return allowed;
}

/* Config and DDR use a single external arbiter under grant.lock. Do not
   translate a submit return into a receipt. Only BUSY means not sent. */
static int SubmitConfig(PVOID ctx,uint64_t key,BOOLEAN on)
{
    ElishBoardProvider *p=ctx;
    const ElishConfigService *s=&p->client->config;
    if (on && !AdmitVote(p)) return ELISH_RPMH_BUSY;
    if (!on) {
        /* Retain SN11/CN0 through the real zero receipt, even after STOP.
           A cached zero from before a pending vote cannot release CX. */
        const ElishDdrOwner *l=&p->ledger;
        const ElishDdrService *d=&p->client->ddr;
        uint64_t issued=UINT64_MAX,peak=UINT64_MAX;
        if (!l->enabled || l->armed || l->transaction.token || l->clients[0].peak ||
            l->gpu_confirmed!=l->last_token ||
            d->read_ack(d->context,1,&issued,&peak) || issued!=l->gpu_confirmed || peak)
            return ELISH_RPMH_BUSY;
    }
    int rc=s->submit(s->context,key,on);
    if (rc!=ELISH_RPMH_BUSY) {
        p->configKey=key;
        p->configOn=on;
    }
    return rc;
}

static int ReadConfig(PVOID ctx,unsigned polls,uint64_t *key,unsigned *mask)
{
    ElishBoardProvider *p=ctx;
    const ElishConfigService *s=&p->client->config;
    return s->read_ack(s->context,polls,key,mask);
}

static BOOLEAN ConfirmConfig(ElishBoardProvider *p)
{
    uint64_t key=0;
    unsigned mask=0;
    return p->configOn && p->configKey && p->ledger.config_owner &&
        !ReadConfig(p,1,&key,&mask) && key==p->configKey && mask==3u;
}

static int SubmitDdr(PVOID ctx,uint64_t key,uint64_t peak)
{
    ElishBoardProvider *p=ctx;
    const ElishDdrService *s=&p->client->ddr;
    if (peak && (!AdmitVote(p) || !ConfirmConfig(p))) return ELISH_RPMH_BUSY;
    return s->submit(s->context,key,peak);
}

static int ReadDdr(PVOID ctx,unsigned polls,uint64_t *key,uint64_t *peak)
{
    ElishBoardProvider *p=ctx;
    const ElishDdrService *s=&p->client->ddr;
    return s->read_ack(s->context,polls,key,peak);
}

static NTSTATUS DetachNative(ElishNativeInput *in)
{
    const ElishDdrLock lock=in->resources.ledger->lock;
    if (lock.enter(lock.context)) return STATUS_DEVICE_BUSY;
    BOOLEAN ok=in->drained(in) && InterlockedCompareExchange(&in->state,0,2)==2;
    lock.leave(lock.context);
    return ok ? STATUS_SUCCESS : STATUS_INVALID_DEVICE_STATE;
}

static IO_WORKITEM_ROUTINE RetireProvider;
_Use_decl_annotations_
static VOID RetireProvider(PDEVICE_OBJECT device,PVOID context)
{
    ElishBoardProvider *p=context;
    if (!p || !p->client || !p->cleanup || device!=p->device) {
        DbgPrintEx(DPFLTR_IHVVIDEO_ID,DPFLTR_ERROR_LEVEL,
                   "ELISH_PROVIDER invalid retirement context, retaining resources\n");
        return;
    }
    INTERFACE pin=p->client->lifetime;
    NTSTATUS native=p->client->native ? DetachNative(p->client->native) : STATUS_SUCCESS;
    if (native==STATUS_DEVICE_BUSY && p->cleanupRetries<8) {
        ++p->cleanupRetries;
        IoQueueWorkItem(p->cleanup,RetireProvider,DelayedWorkQueue,p);
        return;
    }
    IoFreeWorkItem(p->cleanup);
    /* Only a broken upper lifetime contract can strand a claim after
       the last reference. Never recycle backing memory in that case. */
    if (p->client->native ? native!=STATUS_SUCCESS :
        (p->ledger.gpu_owner || p->ledger.config_owner || p->ledger.armed ||
        p->ledger.transaction.token || p->ledger.clients[0].peak || p->configOn)) {
        DbgPrintEx(DPFLTR_IHVVIDEO_ID,DPFLTR_ERROR_LEVEL,
                   "ELISH_PROVIDER undrained final release, retaining resources\n");
        return;
    }
    pin.InterfaceDereference(pin.Context);
    ObDereferenceObject(p->mmu);
    ObDereferenceObject(p->gpu);
    ObDereferenceObject(device);
}

static VOID ProviderRef(PVOID ctx)
{
    ElishBoardProvider *p=ctx;
    InterlockedIncrement(&p->references);
}

static VOID ProviderDrop(PVOID ctx)
{
    ElishBoardProvider *p=ctx;
    if (!InterlockedDecrement(&p->references))
        IoQueueWorkItem(p->cleanup,RetireProvider,DelayedWorkQueue,p);
}

void ElishProviderInit(ElishBoardProvider *p,PDEVICE_OBJECT device,PDEVICE_OBJECT gpu)
{
    RtlZeroMemory(p,sizeof(*p));
    KeInitializeSpinLock(&p->gate);
    p->device=device;
    p->gpu=gpu;
}

static NTSTATUS QueryInput(ElishBoardProvider *p,const IO_STACK_LOCATION *s)
{
    const GUID *id=s->Parameters.QueryInterface.InterfaceType;
    if (!id || !RtlEqualMemory(id,&ElishBoardInputGuid,sizeof(*id)) ||
        s->Parameters.QueryInterface.Version!=ELISH_BOARD_INPUT_VERSION ||
        s->Parameters.QueryInterface.Size!=sizeof(ElishBoardInput)) return STATUS_NOT_SUPPORTED;
    if (!s->Parameters.QueryInterface.Interface || s->Parameters.QueryInterface.InterfaceSpecificData)
        return STATUS_INVALID_PARAMETER;

    KIRQL irql;
    KeAcquireSpinLock(&p->gate,&irql);
    BOOLEAN accepted=p->online;
    if (accepted) ProviderRef(p);
    KeReleaseSpinLock(&p->gate,irql);
    if (!accepted) return STATUS_DEVICE_NOT_READY;
    ElishBoardInput result={{sizeof(result),ELISH_BOARD_INPUT_VERSION,p,ProviderRef,ProviderDrop},
        &p->resources,ELISH_BOARD_NONBLOCKING_REMOVE};
    if (p->client->resolve_mmu1) result.capabilities|=ELISH_BOARD_RESOLVE_MMU1;
    RtlCopyMemory(s->Parameters.QueryInterface.Interface,&result,sizeof(result));
    return STATUS_SUCCESS;
}

/* The native path shares the one hardware ledger with the platform.
   The service path maintains a local receipt cache. Never mix them. */
static NTSTATUS StartNativeLocked(const ElishBoardClient *c,BOOLEAN first)
{
    ElishNativeInput *in=c->native;
    const ElishBoardResources *r=&in->resources;
    ElishDdrOwner *l=r->ledger;
    if (!in->drained || r->grant!=c->grant || r->binding!=c->binding || r->owner!=c->pt ||
        !r->apss || !r->votes || r->service || !l || !l->enabled ||
        l->count!=ELISH_DDR_MAX || l->service.submit || !l->gpu_admit ||
        l->io.context!=r->apss || !l->io.claim ||
        l->lock.enter!=c->grant->lock.enter || l->lock.leave!=c->grant->lock.leave ||
        l->lock.context!=c->grant->lock.context) return STATUS_DEVICE_CONFIGURATION_ERROR;
    if (l->armed || l->transaction.token || l->config_owner || (first && l->gpu_owner))
        return STATUS_DEVICE_BUSY;
    for (size_t i=0;i<l->count;++i)
        if (l->clients[i].id==ELISH_DDR_GPU && (l->clients[i].average || l->clients[i].peak))
            return STATUS_DEVICE_BUSY;
    LONG expected=first ? 0 : 2;
    return InterlockedCompareExchange(&in->state,1,expected)==expected ?
        STATUS_SUCCESS : STATUS_DEVICE_BUSY;
}

/* First publication is transactional. No allocation, callback or passive
   lock acquisition runs under the query gate. */
static NTSTATUS StartProvider(ElishBoardProvider *p,const IO_STACK_LOCATION *s,const ElishBoardClient *c)
{
    if (p->removed || p->online || !p->device || !p->gpu) return STATUS_INVALID_DEVICE_STATE;
    if (p->client && c!=p->client) return STATUS_DEVICE_BUSY;
    if (!c || !c->lifetime.Context || !c->lifetime.InterfaceReference ||
        !c->lifetime.InterfaceDereference || !c->validate || !c->binding || !c->pt ||
        !c->grant || !c->grant->profile || c->grant->profile->pdo!=p->gpu ||
        !c->binding->pdo || c->binding->pdo==p->gpu ||
        c->binding->pdo!=c->grant->profile->mmu1_pdo ||
        !c->binding->sclck_enabled || c->resolve_mmu1>TRUE ||
        (c->resolve_mmu1 ? (c->binding->mmu_context || c->binding->vote) :
                           (!c->binding->mmu_context || !c->binding->vote)) ||
        !c->pt->context || !c->pt->pin || !c->pt->unpin || !c->pt->observe ||
        !c->pt->resolve || !c->pt->power_held || !c->pt->coherentView ||
        c->grant->sid!=ELISH_GMU_KERNEL_SID || c->grant->bank!=ELISH_GMU_KERNEL_CB ||
        c->grant->hfi || c->grant->log || !c->grant->reset_owner || !c->grant->reset_held ||
        c->grant->api || c->grant->stream || c->grant->domain ||
        c->grant->apss.owner || c->grant->apss.pin || c->grant->apss.unpin ||
        c->grant->apss.active_slot || c->grant->clients || c->grant->count || c->grant->applied ||
        (c->native ? (c->ddr.context || c->config.context || c->ddr.submit || c->ddr.read_ack ||
             c->config.submit || c->config.read_ack || c->ddr.lock.enter || c->ddr.lock.leave || c->ddr.lock.context) :
            (!c->ddr.context || c->ddr.context!=c->config.context ||
             !c->ddr.submit || !c->ddr.read_ack || !c->config.submit || !c->config.read_ack)))
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    const ElishDdrLock lock=c->grant->lock;
    if (!lock.enter || !lock.leave || (!c->native && (lock.enter!=c->ddr.lock.enter ||
        lock.leave!=c->ddr.lock.leave || lock.context!=c->ddr.lock.context)))
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    NTSTATUS status=c->validate(c->lifetime.Context,p->gpu,s);
    if (status!=STATUS_SUCCESS) return NT_SUCCESS(status) ? STATUS_DEVICE_NOT_READY : status;
    BOOLEAN first=p->client==NULL;
    if (first) {
        p->cleanup=IoAllocateWorkItem(p->device);
        if (!p->cleanup) return STATUS_INSUFFICIENT_RESOURCES;
        c->lifetime.InterfaceReference(c->lifetime.Context);
        p->client=c;
    }
    status=STATUS_DEVICE_BUSY;
    if (!lock.enter(lock.context)) {
        uint64_t key=0,issued=0,peak=UINT64_MAX;
        unsigned mask=~0u;
        ElishDdrService ddr={p,SubmitDdr,ReadDdr,lock};
        if (c->native) status=StartNativeLocked(c,first);
        else if (!ReadConfig(p,1,&key,&mask) && !mask && key>=p->configKey && key<UINT64_MAX-1 &&
            !p->configOn && !p->ledger.config_owner && !p->ledger.armed && !p->ledger.transaction.token) {
            if (first) {
                if (!elish_ddr_service_init(&p->ledger,&ddr,&lock)) status=STATUS_SUCCESS;
            } else if (p->ledger.enabled && !p->ledger.clients[0].peak &&
                       !ReadDdr(p,1,&issued,&peak) && !peak && issued==p->ledger.last_token)
                status=STATUS_SUCCESS;
        }
        if (status==STATUS_SUCCESS) p->configKey=key;
        lock.leave(lock.context);
    }
    if (status!=STATUS_SUCCESS) {
        if (first) {
            p->client=NULL;
            c->lifetime.InterfaceDereference(c->lifetime.Context);
            IoFreeWorkItem(p->cleanup);
            p->cleanup=NULL;
        }
        return status;
    }
    if (first) {
        p->mmu=c->binding->pdo;
        ObReferenceObject(p->device);
        ObReferenceObject(p->gpu);
        ObReferenceObject(p->mmu);
        p->config=(ElishConfigService){p,SubmitConfig,ReadConfig};
        p->resources=c->native ? c->native->resources :
            (ElishBoardResources){c->grant,c->binding,c->pt,&p->ledger,NULL,NULL,&p->config};
        ProviderRef(p); /* publication pin survives STOP */
    }
    KIRQL irql;
    KeAcquireSpinLock(&p->gate,&irql);
    p->online=TRUE;
    KeReleaseSpinLock(&p->gate,irql);
    return STATUS_SUCCESS;
}

NTSTATUS ElishProviderPnp(ElishBoardProvider *p,const IO_STACK_LOCATION *s,const ElishBoardClient *client)
{
    if (!p || !s || KeGetCurrentIrql()!=PASSIVE_LEVEL) return STATUS_INVALID_PARAMETER;
    if (s->MajorFunction!=IRP_MJ_PNP) return STATUS_NOT_SUPPORTED;
    switch (s->MinorFunction) {
    case IRP_MN_QUERY_INTERFACE: return QueryInput(p,s);
    case IRP_MN_START_DEVICE: return StartProvider(p,s,client);
    case IRP_MN_STOP_DEVICE:
    case IRP_MN_SURPRISE_REMOVAL:
    case IRP_MN_REMOVE_DEVICE: {
        BOOLEAN drop=FALSE;
        KIRQL irql;
        KeAcquireSpinLock(&p->gate,&irql);
        p->online=FALSE;
        if (!p->removed && p->client && p->client->native)
            InterlockedExchange(&p->client->native->state,2);
        if (s->MinorFunction!=IRP_MN_STOP_DEVICE && !p->removed) {
            p->removed=TRUE;
            drop=p->client!=NULL;
        }
        KeReleaseSpinLock(&p->gate,irql);
        if (drop) ProviderDrop(p);
        return STATUS_SUCCESS;
    }
    default: return STATUS_NOT_SUPPORTED;
    }
}
