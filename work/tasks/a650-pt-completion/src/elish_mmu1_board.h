#pragma once
#include "elish_board_source.h"
#include "elish_mmu1_power.h"

/* Nonpaged. No default binding. The provider must serialize PnP, own
   the MMU1 lifetime and supply only CX/GX rails in grant.power. */
typedef struct ElishMmu1Board {
    ElishBoardSource source;
    ElishMmu1Power power;
} ElishMmu1Board;
NTSTATUS ElishInitMmu1BoardLocked(ElishMmu1Board *,const ElishPlatformGrant *,
    const ElishMmu1Binding *,const ElishGmuProvider *,ElishDdrOwner *,
    ElishApssWdk *,const ElishConfigVotes *,const ElishConfigService *);
NTSTATUS ElishRetireMmu1BoardLocked(ElishMmu1Board *);
