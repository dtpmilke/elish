#pragma once
#include "elish_mmu1_board.h"

/* Board-owned GraphicsGmuPT. Only the full MDL path is supported.
   Reserve three exact cache spans, dummy, log and HFI in that order.
   All objects start unbound, use the normal full-size MDL operation
   (no sparse or secondary binding) and remain exclusive until close.
   The owner validates object extents and the dedicated GraphicsGmuPT
   attachment against its live MMU1 allocation, not a registry snapshot. */
typedef struct ElishPtRange {
    PVOID object;
    ULONGLONG va;
    SIZE_T bytes;
    /* Owner attests bidirectional DMA coherence with MmCached CPU views
       over this reservation's entire lifetime, including live HFI. */
    BOOLEAN coherent;
} ElishPtRange;
typedef struct ElishPtTable {
    PVOID table;
    PVOID lease;
    ULONG sid,bank;
    /* Actual creation inputs and live attachment reported under lease.
       The selector is distinct from the bank and from the stream ID. */
    ULONGLONG base,bytes;
    ULONG createFlags,selector,attachFlags;
    PVOID bankContext,attachment;
    ElishPtRange ranges[ELISH_GMU_MAP_COUNT];
} ElishPtTable;
/* Optional direct v1 mode instead of board open/close. pin must hold
   exclusive use through unpin. Each reservation belongs to its slot.
   Failure with an object transfers cleanup to the caller. A failed
   unreserve retains that slot. All callbacks are synchronous. */
typedef struct ElishPtLife {
    BOOLEAN (*exclusive)(PVOID context,PVOID vote,PVOID bank);
    BOOLEAN (*attached)(PVOID context,PVOID table,PVOID bank,PVOID attachment);
    NTSTATUS (*reserve)(PVOID context,PVOID table,ULONG slot,ElishPtRange *range);
    NTSTATUS (*unreserve)(PVOID context,PVOID table,ULONG slot,PVOID object);
    /* Consult independent ownership evidence. Never dereference a stale
       handle. TRUE means still owned and safe to retry, FALSE consumed. */
    NTSTATUS (*retained)(PVOID context,PVOID handle,BOOLEAN attachment,BOOLEAN *owned);
    /* With both reservation callbacks absent, require independent evidence
       of the profile, DMA coherence and actual child extent. */
    BOOLEAN (*acceptRange)(PVOID context,PVOID table,ULONG slot,ULONG flags,const ElishPtRange *);
    NTSTATUS (*rangeRetained)(PVOID context,PVOID handle,BOOLEAN parent,BOOLEAN *owned);
} ElishPtLife;
/* Provider evidence, not a register layout. Under exclusive ownership
   count observed invalidation+sync operations on this attachment, never
   calls to flush or idle status reads. Completion follows a matching
   hardware completion observation. A reset/rebind changes generation.
   Samples are atomic and cannot borrow evidence from another bank. */
typedef struct ElishPtObservation {
    PVOID vote,table,bankContext,attachment;
    ULONGLONG generation,issued,completed;
    ULONG sid,bank;
    BOOLEAN powered;
    /* Independently observed count for this dedicated table. */
    ULONG activeAttachments;
} ElishPtObservation;
typedef struct ElishPtOwner {
    PVOID context;
    ElishPtV1 expected; /* From the pinned provider, never synthesized from RVAs. */
    /* Pin failure leaves no claim. Unpin failure retains the claim. */
    NTSTATUS (*pin)(PVOID,PDEVICE_OBJECT,ULONG,ULONG);
    NTSTATUS (*unpin)(PVOID);
    /* Under reset and an active MMU1 vote. No retained output pointer.
       Partial reservations must return a cleanup lease even on error. */
    /* Third argument is the selected CB3 context, borrowed until close.
       Report the actual context used for attach in the returned table. */
    NTSTATUS (*open)(PVOID,PVOID,PVOID,ElishPtTable *);
    /* Resume from the first remaining range/context after partial close.
       Keep the lease valid and exclusive on failure. Do not replay a
       completed release. Only success consumes the lease. */
    NTSTATUS (*close)(PVOID,PVOID);
    /* On ambiguous bind/unbind report whether this exact MDL is still
       bound. Return failure if partial, pending or otherwise unknown. */
    NTSTATUS (*resolve)(PVOID,PVOID,PMDL,BOOLEAN *);
    /* Return failure if hardware evidence cannot be obtained. */
    NTSTATUS (*observe)(PVOID,PVOID,PVOID,ElishPtObservation *);
    /* Confirm this exact cached CPU view and MDL for the full DMA lifetime. */
    BOOLEAN (*coherentView)(PVOID,const ElishPtRange *,PMDL,PVOID);
    /* The platform must keep the clock and rail lease stable throughout
       each operation until the MMU vote is dropped. No MMIO in this check. */
    BOOLEAN (*power_held)(PVOID,PVOID);
    ElishPtLife life;
} ElishPtOwner;
typedef struct ElishPtPage {
    PMDL mdl;
    PVOID cpu;
    BOOLEAN bound,ambiguous,dirty;
} ElishPtPage;
typedef struct ElishGmuPt {
    ElishPtOwner owner;
    ElishPtTable table;
    ElishPtPage pages[ELISH_GMU_MAP_COUNT];
    ElishMmu1Power *power;
    volatile LONG *admission;
    const ElishPowerProvider *bus;
    PVOID reset_owner;
    BOOLEAN (*reset_held)(PVOID);
    ULONG count;
    BOOLEAN pinned,initialized,draining;
    ULONG reservedCount;
    PVOID parents[3];
    ULONG parentCount;
    BOOLEAN rangeUnknown;
    BOOLEAN releaseUnknown;
    ULONGLONG generation,lastCompleted;
} ElishGmuPt;
typedef struct ElishPtBoard {
    ElishMmu1Board board;
    ElishGmuPt pt;
} ElishPtBoard;
NTSTATUS ElishInitPtBoardLocked(ElishPtBoard *,const ElishPlatformGrant *,
    const ElishMmu1Binding *,const ElishPtOwner *,ElishDdrOwner *,
    ElishApssWdk *,const ElishConfigVotes *,const ElishConfigService *);
NTSTATUS ElishRetirePtBoardLocked(ElishPtBoard *);

/* The platform owner pins this immutable set and its dependencies through
   final drain. Call after successful lower START, before forwarding STOP
   and REMOVE, and on QUERY_INTERFACE. Serialize with the shared ledger
   and PnP lock. The returned status is local, never veto REMOVE or STOP. */
typedef struct ElishBoardResources {
    const ElishPlatformGrant *grant;
    const ElishMmu1Binding *binding;
    const ElishPtOwner *owner;
    ElishDdrOwner *ledger;
    ElishApssWdk *apss;
    const ElishConfigVotes *votes;
    const ElishConfigService *service;
} ElishBoardResources;
typedef struct ElishBoardPnp {
    ElishPtBoard storage;
    const ElishBoardResources *resources;
    PDEVICE_OBJECT pdo;
    BOOLEAN online,removed;
} ElishBoardPnp;
NTSTATUS ElishBoardPnpLocked(ElishBoardPnp *,PDEVICE_OBJECT,const IO_STACK_LOCATION *,
                             const ElishBoardResources *);
NTSTATUS ElishBoardDrainLocked(ElishBoardPnp *);

/* Private input from a platform driver. This is not an ACPI or Qualcomm
   interface. Each successful query owns one reference, including restart.
   The owner pins the immutable input, both PDOs, code and ledger through
   the last drop, including delayed cleanup after device detach. REMOVE
   must never wait on this pin. The filter can queue final cleanup only
   after the lower REMOVE returns. Require explicit provider opt-in. */
#define ELISH_BOARD_INPUT_VERSION 1u
#define ELISH_BOARD_NONBLOCKING_REMOVE 1u
/* The owner attests the loaded v1 image and pins the exact PDO. Only
   the consumer resolves the interface, never while holding the DDR lock. */
#define ELISH_BOARD_RESOLVE_MMU1 2u
static const GUID ElishBoardInputGuid =
    {0x01a270ba,0xddc0,0x7b91,{0x96,0x4b,0xe5,0x45,0xe4,0x70,0x59,0xb1}};
typedef struct ElishBoardInput {
    INTERFACE header;
    const ElishBoardResources *resources;
    ULONG capabilities;
} ElishBoardInput;
typedef struct ElishBoardLink {
    ElishBoardPnp board;
    INTERFACE pin;
    const ElishBoardResources *origin;
    ElishBoardResources resolved;
    ElishMmu1Binding identity;
    ElishPtOwner ptOwner;
    /* Serialized PnP diagnostic only. A zero status is meaningful only
       for a stage actually reached during this fetch. */
    struct {
        BOOLEAN directQueried,inputQueried,startCalled,grantQueried;
        NTSTATUS direct,input,start,grant;
        BOOLEAN mmuQueried;
        NTSTATUS mmu;
    } trace;
} ElishBoardLink;
typedef NTSTATUS (*ElishQueryLower)(PDEVICE_OBJECT,const GUID *,USHORT,USHORT,PINTERFACE);
NTSTATUS ElishFetchBoardGrant(ElishBoardLink *,PDEVICE_OBJECT,PDEVICE_OBJECT,
    BOOLEAN,ElishQueryLower,ElishGrantInterface *);
void ElishBlockBoard(ElishBoardLink *,BOOLEAN);
NTSTATUS ElishUnlinkBoard(ElishBoardLink *);
