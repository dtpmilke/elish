#pragma once
#include "elish_gmu_pt.h"

/* Immutable, nonpaged, exclusive GPU client. lifetime pins all referenced
   callbacks, the MMU instance and the APSS arbiter across stop and detach.
   validate must recheck the live assignment on every successful lower START. */
typedef struct ElishNativeInput {
    ElishBoardResources resources;
    volatile LONG state; /* 0 unpublished, 1 admitting, 2 draining */
    BOOLEAN (*drained)(const struct ElishNativeInput *);
} ElishNativeInput;

typedef struct ElishBoardClient {
    INTERFACE lifetime;
    NTSTATUS (*validate)(PVOID,PDEVICE_OBJECT,const IO_STACK_LOCATION *);
    const ElishPlatformGrant *grant;
    const ElishMmu1Binding *binding;
    const ElishPtOwner *pt;
    ElishDdrService ddr;
    ElishConfigService config;
    /* validate must attest the loaded MMU1 image, PDO and clock policy
       on each START. Leave vote, mmu_context and pt.expected empty. */
    BOOLEAN resolve_mmu1;
    ElishNativeInput *native;
} ElishBoardClient;

/* Embed in a nonpaged owner device extension. Never copy after init. */
typedef struct ElishBoardProvider {
    KSPIN_LOCK gate;
    volatile LONG references;
    BOOLEAN online,removed;
    PDEVICE_OBJECT device,gpu,mmu;
    PIO_WORKITEM cleanup;
    unsigned cleanupRetries;
    const ElishBoardClient *client;
    ElishBoardResources resources;
    ElishDdrOwner ledger;
    ElishConfigService config;
    uint64_t configKey;
    BOOLEAN configOn;
} ElishBoardProvider;

void ElishProviderInit(ElishBoardProvider *,PDEVICE_OBJECT,PDEVICE_OBJECT);
/* Serialized PnP changes at PASSIVE_LEVEL. Query may race changes.
   Pass client only for START. Forward unhandled interfaces unchanged. */
NTSTATUS ElishProviderPnp(ElishBoardProvider *,const IO_STACK_LOCATION *,const ElishBoardClient *);
