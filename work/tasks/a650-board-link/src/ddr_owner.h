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
/* Dedicated APSS GPU client of the platform arbiter. The provider holds
   exclusive ownership of this client through drain and aggregates peers.
   Under the same lock, read_ack returns 0 only for a settled ACTIVE request,
   with no pending transition. Key 0 / peak 0 denotes a fresh client.
   submit sends average 0, peak in bytes/sec. BUSY alone guarantees no
   submission. All other outcomes require a matching receipt, never replay.
   Callbacks are synchronous and must not retain output pointers.
   read_ack must remain callable through DropGrant, including after
   GPU0 detach during delayed drain. Read only the independent arbiter's
   settled receipt, with no GPU0 MMIO or I/O to the removed stack. */
typedef struct {
    void *context;
    int (*submit)(void *, uint64_t key, uint64_t peak);
    int (*read_ack)(void *, unsigned polls, uint64_t *key, uint64_t *peak);
    ElishDdrLock lock;
} ElishDdrService;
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
    ElishDdrService service;
    /* A board config transaction pins the GPU bridge from submission
       through the final off ACK, including a delayed acknowledgement. */
    const void *config_owner;
    /* Optional board gate for new demand. Zero votes always drain. */
    int (*gpu_admit)(void *);
    void *admission;
} ElishDdrOwner;
/* Bridge from a fresh GPU client to the single existing APSS ledger.
   Open under its lock before publication. Close under that lock after
   platform drain. The bridge and its context must outlive all callbacks. */
typedef struct {
    ElishDdrOwner *ledger;
    uint64_t client_key, ledger_key, peak;
} ElishDdrBridge;
int elish_ddr_open_locked(ElishDdrBridge *, ElishDdrOwner *, ElishDdrService *);
int elish_ddr_close_locked(ElishDdrBridge *);
int elish_ddr_service_init(ElishDdrOwner *, const ElishDdrService *, const ElishDdrLock *);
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
/* Recheck the same GPU receipt under the ledger lock after DMA binding.
   Never poll or complete another client's transaction here. */
int elish_ddr_confirm_locked(const ElishDdrOwner *, const void *, uint64_t key, uint64_t peak);
#endif

