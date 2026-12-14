#pragma once
#include "elish_gpu0.h"

/* Only the existing shared APSS owner may supply these operations.
   Begin pins the next complete aggregate for SN11 and CN0 and must
   include peers even on GPU release. Finish commits on ACK or cancels
   before trigger (after verified disarm if programming started).
   Keys increase on commit. Reserve a successor for release and allow
   reuse after cancellation. Both run under the shared ledger lock.
   Until Finish the owner must serialize other changes to these BCMs. */
typedef struct ElishConfigVotes {
    PVOID owner;
    NTSTATUS (*begin)(PVOID,BOOLEAN,uint64_t *,uint32_t [2]);
    VOID (*finish)(PVOID,uint64_t,BOOLEAN);
} ElishConfigVotes;

/* Same exclusive client and lock as the external DDR service. Only BUSY
   guarantees no submission. read_ack reports the settled GPU contribution
   (bit 0 SN11, bit 1 CN0), never the aggregate of unrelated clients. */
typedef struct ElishConfigService {
    PVOID context;
    int (*submit)(PVOID,uint64_t,BOOLEAN);
    int (*read_ack)(PVOID,unsigned,uint64_t *,unsigned *);
} ElishConfigService;

/* Nonpaged, one instance per GPU0 stack. The owning driver pins both
   PDOs, profile, MMU, power callbacks and the shared ledger through retire.
   Serialize init/query/retire in the owner's PnP dispatch. */
typedef struct ElishBoardSource {
    ElishPlatformGrant grant;
    ElishGmuProvider mmu;
    ElishPowerProvider platform;
    ElishConfigVotes votes;
    ElishConfigService service;
    ElishDdrOwner *ledger;
    const void *gpu_claim;
    ElishApssWdk *config;
    ElishRpmhIo io;
    ElishRpmhTx tx;
    uint64_t last;
    PVOID cx,mmu_token,gx_token;
    BOOLEAN mmu_ready;
    volatile LONG refs;
    /* Bit 0 serializes acquire/pin/map. Bit 1 closes admission on STOP.
       A callback already inside exits by decrement, preserving bit 1. */
    volatile LONG admission;
    BOOLEAN requested,active,ready;
} ElishBoardSource;
NTSTATUS ElishInitBoardSourceLocked(ElishBoardSource *,const ElishPlatformGrant *,
    const ElishGmuProvider *,ElishDdrOwner *,ElishApssWdk *,const ElishConfigVotes *);
NTSTATUS ElishAnswerBoardGrant(ElishBoardSource *,PDEVICE_OBJECT,const IO_STACK_LOCATION *);
NTSTATUS ElishInitServiceBoardLocked(ElishBoardSource *,const ElishPlatformGrant *,
    const ElishGmuProvider *,ElishDdrOwner *,const ElishConfigService *);
NTSTATUS ElishRetireBoardSourceLocked(ElishBoardSource *);
