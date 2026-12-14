#include "elish_gpu0.h"

/* PnP state changes are serialized by the stack. Query may race STOP. */
void ElishGpu0Offline(ElishGpu0 *d)
{
    if (InterlockedExchange(&d->online,0)) {
        ExWaitForRundownProtectionRelease(&d->gate);
        ExRundownCompleted(&d->gate);
    }
}

NTSTATUS ElishGpu0Query(ElishGpu0 *d,const IO_STACK_LOCATION *stack)
{
    if (!InterlockedCompareExchange(&d->online,0,0)) return STATUS_NOT_SUPPORTED;
    if (!ExAcquireRundownProtection(&d->gate)) return STATUS_NOT_SUPPORTED;
    NTSTATUS status=ElishAnswerRuntime(&d->owner.publisher,d->pdo,stack);
    ExReleaseRundownProtection(&d->gate);
    return status;
}

static void DropGrant(ElishGrantInterface *lease)
{
    INTERFACE h=lease->header;
    RtlZeroMemory(lease,sizeof(*lease));
    if (h.InterfaceDereference) h.InterfaceDereference(h.Context);
}

/* Only a detached optional client can be skipped. On rebalance the old
   grant, IRQ and any pending rollback remain authoritative. */
NTSTATUS ElishGpu0OptionalStartStatus(ElishGpu0 *d,NTSTATUS lower,NTSTATUS local)
{
    if (lower!=STATUS_SUCCESS) return lower;
    if (local==STATUS_SUCCESS || d->online || d->owner.port.io_users || d->owner.claimed ||
        d->owner.mapped || d->owner.port.attempted || d->owner.port.board.stage!=A650_ENGINE_OFF ||
        d->owner.ddr.armed || d->owner.ddr.transaction.token || d->owner.ddr.gpu_owner) return local;
    if (d->owner.ready) {
        /* STOP closed query admission. Only recycle an idle owner after
           the publisher, shared DDR client and grant have all drained. */
        if (!d->lease.grant || !d->pdo || ElishGpu0Drain(d)!=STATUS_SUCCESS) return local;
        RtlZeroMemory(&d->owner,sizeof(d->owner));
        d->pdo=NULL;
    }
    if (d->owner.ready || d->owner.claimed ||
        d->owner.mapped || d->owner.shared_gpu.ledger || d->lease.grant ||
        d->lease.header.InterfaceDereference || d->pdo) return local;
    return STATUS_SUCCESS;
}

NTSTATUS ElishGpu0Start(ElishGpu0 *d,PDEVICE_OBJECT pdo,PDEVICE_OBJECT fetchTarget,
                       const CM_RESOURCE_LIST *raw,const CM_RESOURCE_LIST *translated,
                       ElishFetchGrant fetch)
{
    if (!d || !pdo || !fetchTarget || !fetch || KeGetCurrentIrql()!=PASSIVE_LEVEL ||
        InterlockedCompareExchange(&d->online,0,0)) return STATUS_INVALID_DEVICE_STATE;
    if (!d->owner.ready && d->owner.shared_gpu.ledger) {
        if (ElishGpu0Drain(d)!=STATUS_SUCCESS) return STATUS_DEVICE_BUSY;
        RtlZeroMemory(&d->owner,sizeof(d->owner));
    }
    ElishA650CpInterrupt irq={0};
    ElishGrantInterface lease={0};
    NTSTATUS status=fetch(fetchTarget,&lease);
    if (status!=STATUS_SUCCESS) return NT_SUCCESS(status) ? STATUS_INVALID_DEVICE_STATE : status;
    const ElishPlatformGrant *g=lease.grant;
    if (lease.header.Size!=sizeof(lease) || lease.header.Version!=ELISH_GRANT_VERSION ||
        !lease.header.InterfaceReference || !lease.header.InterfaceDereference ||
        !g || !g->profile || g->profile->pdo!=pdo || !lease.ledger ||
        !g->lock.enter || !g->lock.leave) {
        DropGrant(&lease);
        return STATUS_INVALID_PARAMETER;
    }
    status=ElishGpu0MatchResources(raw,translated,&irq);
    if (status!=STATUS_SUCCESS || d->owner.port.io_users<0) {
        DropGrant(&lease);
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    }
    /* Validate the exact MMU1 instance before taking the shared power
       lock. Only the private provider branch consumes qcsmmu v1. */
    if (lease.provider) {
        PDEVICE_OBJECT mmu=g->profile->mmu1_pdo;
        if (!mmu || mmu==pdo || lease.provider->mmu1!=mmu) status=STATUS_INVALID_PARAMETER;
        else status=ElishProbeMmu1V1(mmu);
        if (status!=STATUS_SUCCESS) {
            DropGrant(&lease);
            return status==STATUS_NOT_SUPPORTED ? STATUS_DEVICE_CONFIGURATION_ERROR : status;
        }
    }
    if (d->owner.ready) {
        /* Miniport retains its interface until RemoveDevice. Never replace a
           live profile or silently move to another IRQ during rebalance. */
        if (pdo!=d->pdo || g!=d->lease.grant || lease.ledger!=d->lease.ledger ||
            lease.provider!=d->lease.provider || lease.header.Context!=d->lease.header.Context ||
            irq.vector!=d->owner.assigned_irq.vector || irq.group!=d->owner.assigned_irq.group ||
            irq.level!=d->owner.assigned_irq.level || irq.affinity!=d->owner.assigned_irq.affinity ||
            d->owner.claimed || d->owner.mapped ||
            d->owner.port.attempted || d->owner.port.board.stage!=A650_ENGINE_OFF ||
            d->owner.ddr.armed || d->owner.ddr.gpu_owner || d->owner.ddr.transaction.token)
            status=STATUS_DEVICE_CONFIGURATION_ERROR;
        DropGrant(&lease);
        if (status==STATUS_SUCCESS) ExReInitializeRundownProtection(&d->gate);
    } else {
        if (g->lock.enter(g->lock.context)) status=STATUS_DEVICE_BUSY;
        else {
            status=ElishConnectPlatformLocked(&d->owner,g,lease.provider,lease.ledger);
            g->lock.leave(g->lock.context);
        }
        if (status!=STATUS_SUCCESS) {
            /* A failed InitOwner may consume its private storage. Recycle
               only if never published and the shared ledger is detached. */
            if (d->owner.shared_gpu.ledger) {
                d->lease=lease;
                return STATUS_DEVICE_BUSY;
            }
            RtlZeroMemory(&d->owner,sizeof(d->owner));
            DropGrant(&lease);
        }
        else {
            d->lease=lease;
            d->pdo=pdo;
            d->owner.assigned_irq=irq;
            ExInitializeRundownProtection(&d->gate);
            d->owner.admission=&d->gate;
        }
    }
    if (status==STATUS_SUCCESS) InterlockedExchange(&d->online,1);
    return status;
}

NTSTATUS ElishGpu0Drain(ElishGpu0 *d)
{
    if (!d || KeGetCurrentIrql()!=PASSIVE_LEVEL) return STATUS_INVALID_DEVICE_STATE;
    ElishGpu0Offline(d);
    if (!d->owner.ready && !d->owner.shared_gpu.ledger) return STATUS_SUCCESS;
    const ElishDdrLock lock=d->lease.grant->lock;
    if (lock.enter(lock.context)) return STATUS_DEVICE_BUSY;
    NTSTATUS status=d->owner.ready ? ElishDrainPlatform(&d->owner) :
        (elish_ddr_close_locked(&d->owner.shared_gpu) ? STATUS_DEVICE_BUSY : STATUS_SUCCESS);
    lock.leave(lock.context);
    if (status==STATUS_SUCCESS) DropGrant(&d->lease);
    return status;
}
