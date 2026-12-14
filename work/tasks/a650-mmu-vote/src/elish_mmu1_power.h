#pragma once
#include "a650_windows_io.h"

/* Only the board owner can attest a live instance of the reviewed v1
   image. Pin the MMU1 PDO and its PnP lifetime through the last release.
   Never derive a callback from an image offset. On query-remove drain the
   GPU before allowing removal. All calls serialized at PASSIVE_LEVEL. */
typedef NTSTATUS (*ElishMmu1VoteFn)(PVOID,BOOLEAN);
typedef struct ElishMmu1Binding {
    PDEVICE_OBJECT pdo;
    PVOID mmu_context;
    ElishMmu1VoteFn vote;
    BOOLEAN sclck_enabled;
    UCHAR image_sha256[32];
} ElishMmu1Binding;
typedef struct ElishMmu1Power {
    ElishMmu1Binding binding;
    ElishPowerProvider rails;
    INTERFACE held;
    PFILE_OBJECT file;
    PVOID cx,gx;
    BOOLEAN busy,active,ready,cx_ready;
} ElishMmu1Power;

/* Fresh zeroed storage. Supply the result to grant.power before publishing
   the board source. rails owns CX and GX only. Its sampler receives the
   verified MMU1 context under a live vote. The map provider receives that
   same context as its MMU1 token and must check actual TLB completion. */
NTSTATUS ElishInitMmu1Power(ElishMmu1Power *,const ElishMmu1Binding *,
                            const ElishPowerProvider *,ElishPowerProvider *);
NTSTATUS ElishRetireMmu1Power(ElishMmu1Power *);

/* Archived qcsmmu-hupcf v1. The ordinary PnP probe remains header-only. */
typedef struct ElishMmu1Header {
    INTERFACE header;
    ULONG signature;
    ULONG reserved;
    ElishMmu1VoteFn vote;
    UCHAR opaque[0x198-0x30];
} ElishMmu1Header;
C_ASSERT(sizeof(ElishMmu1Header)==0x198);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,signature)==0x20);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,vote)==0x28);

