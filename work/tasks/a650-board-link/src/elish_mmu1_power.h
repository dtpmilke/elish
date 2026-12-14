#pragma once
#include "a650_windows_io.h"

/* Only the board owner can attest a live instance of the reviewed v1
   image. Pin the MMU1 PDO and its PnP lifetime through the last release.
   Never derive a callback from an image offset. On query-remove drain the
   GPU before allowing removal. All calls serialized at PASSIVE_LEVEL. */
typedef NTSTATUS (*ElishMmu1VoteFn)(PVOID,BOOLEAN);
/* v1 +30 query. Context pointers are borrowed from the referenced MMU,
   never freed or dereferenced by the consumer. */
typedef struct ElishMmuBank {
    UCHAR bank, reserved[7];
    PVOID context;
    ULONG selector, padding;
} ElishMmuBank;
typedef struct ElishMmuBanks {
    ULONGLONG count;
    ElishMmuBank rows[12];
} ElishMmuBanks;
C_ASSERT(sizeof(ElishMmuBanks)==0x128);
C_ASSERT(FIELD_OFFSET(ElishMmuBank,context)==8);
C_ASSERT(FIELD_OFFSET(ElishMmuBank,selector)==0x10);
typedef NTSTATUS (*ElishMmuBanksFn)(PVOID,ULONG,ElishMmuBanks *);
typedef PVOID (*ElishPtCreateFn)(ULONGLONG,ULONGLONG,ULONG);
typedef PVOID (*ElishPtAttachFn)(PVOID,PVOID,ULONG);
typedef NTSTATUS (*ElishPtReleaseFn)(PVOID);
typedef ULONGLONG (*ElishPtValueFn)(PVOID);
typedef PVOID (*ElishPtParentFn)(PVOID,ULONGLONG,ULONG);
typedef PVOID (*ElishPtDynamicFn)(PVOID,ULONGLONG,ULONG,ULONG);
typedef PVOID (*ElishPtFixedFn)(PVOID,ULONGLONG,ULONGLONG,ULONG);
typedef struct ElishRangeApi {
    ElishPtReleaseFn dropChild;
    ElishPtValueFn address;
    ElishPtParentFn parent;
    ElishPtDynamicFn dynamicChild;
    ElishPtFixedFn fixedChild;
    ElishPtReleaseFn dropParent;
    ElishPtValueFn base,length;
} ElishRangeApi;
typedef struct ElishPtV1 {
    NTSTATUS (*bind)(PVOID,PMDL);
    NTSTATUS (*unbind)(PVOID);
    NTSTATUS (*flush)(PVOID);
    ElishMmuBanksFn banks;
    ElishPtCreateFn create;
    ElishPtReleaseFn destroy;
    ElishPtAttachFn attach;
    ElishPtReleaseFn detach;
    ElishRangeApi ranges;
} ElishPtV1;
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
    ElishPtV1 pt;
    /* Resolved inputs pin this immutable copy until board retirement. */
    const ElishPtV1 *resolved_api;
    PFILE_OBJECT file;
    PVOID cx,gx;
    BOOLEAN busy,active,ready,cx_ready,gx_ready;
    /* Serialized by the board. Includes partial open and deferred close. */
    BOOLEAN ptHeld;
} ElishMmu1Power;

/* Fresh zeroed storage. Supply the result to grant.power before publishing
   the board source. rails owns CX and GX only. Its sampler receives the
   verified MMU1 context under a live vote. The map provider receives that
   same context as its MMU1 token and must check actual TLB completion. */
NTSTATUS ElishInitMmu1Power(ElishMmu1Power *,const ElishMmu1Binding *,
                            const ElishPowerProvider *,ElishPowerProvider *);
NTSTATUS ElishRetireMmu1Power(ElishMmu1Power *);

/* PASSIVE_LEVEL, outside the arbiter lock. The board pins and attests
   this exact PDO and loaded image. Outputs are comparison keys only.
   Acquisition must query again and hold the interface while in use. */
NTSTATUS ElishResolveMmu1V1(ElishMmu1Binding *,ElishPtV1 *);

/* Archived qcsmmu-hupcf v1. PnP checks signature and vote presence without calling it. */
typedef struct ElishMmu1Header {
    INTERFACE header;
    ULONG signature;
    ULONG reserved;
    ElishMmu1VoteFn vote;
    ElishMmuBanksFn banks;
    UCHAR opaque[0x50-0x38];
    ElishPtCreateFn create;
    ElishPtReleaseFn destroy;
    UCHAR gap[0x78-0x60];
    ElishPtReleaseFn dropChild;
    UCHAR gap2[0x90-0x80];
    NTSTATUS (*bind)(PVOID,PMDL);
    NTSTATUS (*unbind)(PVOID);
    ElishPtAttachFn attach;
    ElishPtReleaseFn detach;
    UCHAR gap3[0xc0-0xb0];
    ElishPtValueFn address;
    PVOID unusedC8;
    ElishPtParentFn parent;
    PVOID unusedD8;
    ElishPtDynamicFn dynamicChild;
    ElishPtFixedFn fixedChild;
    ElishPtReleaseFn dropParent;
    ElishPtValueFn base,length;
    UCHAR other[0x188-0x108];
    NTSTATUS (*flush)(PVOID);
    UCHAR tail[8];
} ElishMmu1Header;
C_ASSERT(sizeof(ElishMmu1Header)==0x198);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,dropChild)==0x78);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,address)==0xc0);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,parent)==0xd0);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,dynamicChild)==0xe0);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,fixedChild)==0xe8);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,dropParent)==0xf0);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,base)==0xf8);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,length)==0x100);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,create)==0x50);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,destroy)==0x58);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,attach)==0xa0);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,detach)==0xa8);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,banks)==0x30);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,signature)==0x20);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,vote)==0x28);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,bind)==0x90);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,unbind)==0x98);
C_ASSERT(FIELD_OFFSET(ElishMmu1Header,flush)==0x188);

