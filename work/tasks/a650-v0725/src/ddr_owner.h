#ifndef ELISH_DDR_OWNER_H
#define ELISH_DDR_OWNER_H
#include <stddef.h>
#include <stdint.h>
#include "rpmh_boot.h"

/* Local ledger identities, never Windows ICB numbers. The first four
   represent the named routes to EBI via LLCC. OTHER buckets account for
   every remaining APSS demand crossing either node, even when it is zero.
   The platform owner aggregates each bucket with sum(avg) and max(peak).
   Sleep votes and display-rsc belong to different command sets. */
enum {
    ELISH_DDR_GPU = 1, ELISH_DDR_CPU, ELISH_DDR_PCIE, ELISH_DDR_USB,
    ELISH_DDR_OTHER_BOTH, ELISH_DDR_OTHER_LLCC, ELISH_DDR_OTHER_EBI,
    ELISH_DDR_MAX = ELISH_DDR_OTHER_EBI
};
typedef struct { uint32_t id; uint64_t average,peak; } ElishDdrClient;
typedef struct {
    void *context;
    /* Same platform-wide lock for all ledger writers. Nonrecursive.
       The lock must support polling a TCS at PASSIVE_LEVEL. */
    int (*enter)(void *);
    void (*leave)(void *);
} ElishDdrLock;
typedef struct {
    ElishDdrClient clients[ELISH_DDR_MAX], pending;
    ElishRpmhIo io;
    ElishDdrLock lock;
    ElishRpmhTx transaction;
    size_t count, changed;
    uint64_t last_token, gpu_confirmed;
    uint32_t acv_other, pending_other;
    unsigned enabled, armed;
    const void *gpu_owner;
} ElishDdrOwner;
enum { ELISH_DDR_PENDING=1 };
/* Handoff runs under platform exclusion before publishing the object.
   applied[] is the sole owner's last ACKed ACTIVE vector MC0/SH0/ACV.
   Dropping a snapshot into an active system with another writer is invalid. */
int elish_ddr_owner_init(ElishDdrOwner *,const ElishRpmhIo *,const ElishDdrLock *,
                         const ElishDdrClient *,size_t,const uint32_t applied[3]);
int elish_ddr_owner_values(const ElishDdrClient *,size_t,uint32_t,uint32_t out[3]);
/* Caller holds lock for the complete inspect/submit or poll/receipt step. */
/* other_acv carries the same owner's remaining ACV bits, excluding APPS_ACV.
   A peer can update them together with its own demand in one transaction. */
int elish_ddr_owner_set_locked(ElishDdrOwner *,uint64_t,uint32_t,uint64_t,uint64_t,uint32_t other_acv);
int elish_ddr_owner_poll_locked(ElishDdrOwner *,unsigned);
/* Caller holds the ledger lock. A claim spans ACK, DMA and final unmap. */
int elish_ddr_claim_gpu_locked(ElishDdrOwner *, const void *);
int elish_ddr_release_gpu_locked(ElishDdrOwner *, const void *);
int elish_ddr_gpu_locked(ElishDdrOwner *, const void *, uint64_t key, uint64_t peak);
#endif

