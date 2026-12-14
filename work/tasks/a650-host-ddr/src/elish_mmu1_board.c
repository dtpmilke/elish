#include "elish_mmu1_board.h"

NTSTATUS ElishInitMmu1BoardLocked(ElishMmu1Board *board,const ElishPlatformGrant *grant,
    const ElishMmu1Binding *binding,const ElishGmuProvider *provider,ElishDdrOwner *ledger,
    ElishApssWdk *shared,const ElishConfigVotes *votes,const ElishConfigService *service)
{
    if (!board || !grant || !binding || !provider || !ledger || !grant->profile ||
        board->source.ready || board->source.ledger || board->source.refs ||
        binding->pdo!=grant->profile->mmu1_pdo || binding->pdo!=provider->mmu1 ||
        (service ? (shared!=NULL || votes!=NULL) : (!shared || !votes)))
        return STATUS_INVALID_PARAMETER;
    ElishPlatformGrant wired=*grant;
    NTSTATUS status=ElishInitMmu1Power(&board->power,binding,&grant->power,&wired.power);
    if (status!=STATUS_SUCCESS) return status;
    /* Both initializers copy the grant. Nothing points at wired on return. */
    status=service ? ElishInitServiceBoardLocked(&board->source,&wired,provider,ledger,service)
                   : ElishInitBoardSourceLocked(&board->source,&wired,provider,ledger,shared,votes);
    if (status!=STATUS_SUCCESS && ElishRetireMmu1Power(&board->power)!=STATUS_SUCCESS)
        return STATUS_DEVICE_BUSY;
    return status;
}

NTSTATUS ElishRetireMmu1BoardLocked(ElishMmu1Board *board)
{
    if (!board || !board->power.ready || KeGetCurrentIrql()!=PASSIVE_LEVEL)
        return STATUS_INVALID_DEVICE_STATE;
    /* The source can still be used by outstanding references. Check them
       first, before inspecting the serialized adapter state. */
    if (InterlockedCompareExchange(&board->source.refs,0,0)) return STATUS_DEVICE_BUSY;
    ElishMmu1Power *power=&board->power;
    if (power->busy || power->active || power->file || power->cx || power->gx || power->ptHeld)
        return STATUS_DEVICE_BUSY;
    NTSTATUS status=ElishRetireBoardSourceLocked(&board->source);
    return status==STATUS_SUCCESS ? ElishRetireMmu1Power(power) : status;
}
