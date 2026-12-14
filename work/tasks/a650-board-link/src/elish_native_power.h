#pragma once
#include "elish_board_provider.h"

/* Nonpaged storage in the APSS owner, never a second writer. Initialization
   requires exclusive handoff of the complete, acknowledged ACTIVE ledger.
   All peer changes must then use this ledger and the same passive lock.
   Caller pins storage, rails, mapping and callbacks through final removal. */
typedef struct ElishNativePower {
    ElishApssWdk transport;
    ElishApssReservation slot;
    ElishDdrOwner ledger;
    ElishConfigVotes votes;
    ElishNativeInput input;
    ElishBoardClient client;
    ElishPlatformGrant grant;
    uint32_t peers[2], floor[2];
    uint64_t committed, pending;
    BOOLEAN active, requested, ready, peers_valid;
} ElishNativePower;

/* SN11, CN0 in wire order. peers excludes the GPU, applied includes it.
   floor is the owner's authorized GPU peak in encoded Y units, average 0.
   No guessed bandwidth, stale register snapshot or hard-coded slot. */
NTSTATUS ElishNativeOpenLocked(ElishNativePower *,const ElishBoardClient *,
    const uint32_t peers[2],const uint32_t applied[2],const uint32_t floor[2]);
NTSTATUS ElishNativePeersLocked(ElishNativePower *,const uint32_t [2],const uint32_t [2]);
NTSTATUS ElishNativeCloseLocked(ElishNativePower *);
/* Outside the ledger lock. Initialize provider once with ElishProviderInit.
   Publish only after lower START. Close after the final lifetime drop. */
NTSTATUS ElishNativePnp(ElishBoardProvider *,const IO_STACK_LOCATION *,ElishNativePower *);
