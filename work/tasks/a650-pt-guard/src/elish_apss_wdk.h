#ifndef ELISH_APSS_WDK_H
#define ELISH_APSS_WDK_H
#include <ntddk.h>
#include "ddr_owner.h"

/* A live exclusive ownership grant for the specified APSS DRV2 ACTIVE
   slot. Window starts at the TCS register block (IRQ_STATUS at +4).
   Keep mapping, controller power and slot reserved until unpin(cookie).
   The owner also serializes all updates of the three aggregate BCM votes.
   A failing pin may return a cookie for unconditional synchronous cleanup. */
typedef struct {
    volatile ULONG *window;
    SIZE_T bytes;
    PVOID cookie;
    ULONG slot;
    /* Supplied from the owner's existing translated mapping and live
       reservation. Identification only, never a request to map a PA. */
    ULONG drv_id;
    uint64_t tcs_physical;
    uint64_t token;
} ElishApssGrant;

typedef struct {
    PVOID owner;
    ULONG active_slot;
    NTSTATUS (*pin)(PVOID owner, ULONG active_slot, uint64_t token, ElishApssGrant *grant);
    VOID (*unpin)(PVOID owner, PVOID cookie);
} ElishApssReservation;

/* Fresh zeroed, nonpaged context. All transaction calls are serialized by
   the DDR owner; callers stop dispatching before freeing retired context. */
typedef struct {
    KSPIN_LOCK lock;
    volatile LONG initialized;
    ULONG phase;
    uint64_t token;
    ElishApssReservation reservation;
    ElishApssGrant grant;
    /* Caller-owned nonpaged notices, one current and one draining. */
    PVOID notices[2];
    BOOLEAN config_route,config_bound;
} ElishApssWdk;

NTSTATUS ElishInitApssWdk(ElishApssWdk *ctx, const ElishApssReservation *reservation, ElishRpmhIo *io);
NTSTATUS ElishInitConfigApss(ElishApssWdk *,ElishRpmhIo *);
NTSTATUS ElishDropConfigApss(ElishApssWdk *);
NTSTATUS ElishRetireApssWdk(ElishApssWdk *ctx);
/* Deferred notification from the exclusive platform owner, never an ISR.
   Snapshot the grant identity and aggregate client at submission, not from
   the current slot when a delayed worker runs. Keep the ledger and transport
   alive until all workers have drained. No lock held on entry. */
typedef struct {
    PVOID cookie;
    uint64_t token;
    ULONG drv_id, slot, client;
} ElishApssCompletion;
/* Capture under the shared DDR lock after submission and before queuing.
   Keep the unique output address stable until its last worker returns.
   Release exactly once, including on queue failure. A busy capture leaves
   the transaction pending for normal polling. No ISR or DPC calls. */
_IRQL_requires_(PASSIVE_LEVEL)
NTSTATUS ElishCaptureApssLocked(ElishApssWdk *, const ElishDdrOwner *, uint64_t token,
                                ULONG client, ElishApssCompletion *);
_IRQL_requires_(PASSIVE_LEVEL)
NTSTATUS ElishReleaseApssNotice(ElishApssWdk *, const ElishApssCompletion *);
/* Pass the original captured address, never a copy or released notice.
   BUSY includes partial ACKs and pending cleanup readback. Retry the same notice within
   the owner's deadline. Never resubmit a vote or release the slot on BUSY. */
_IRQL_requires_(PASSIVE_LEVEL)
NTSTATUS ElishCompleteApssDdr(ElishApssWdk *, ElishDdrOwner *, const ElishApssCompletion *);
#endif
