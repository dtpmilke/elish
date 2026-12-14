#ifndef ELISH_GPU_ICB_LEASE_H
#define ELISH_GPU_ICB_LEASE_H
#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint32_t address, payload;
} ElishIcbVote;
typedef enum {
    ELISH_ICB_IDLE, ELISH_ICB_APPLYING, ELISH_ICB_ACTIVE, ELISH_ICB_RELEASING,
    ELISH_ICB_RECOVERY
} ElishIcbPhase;
typedef struct {
    void *context;
    /* Backend owns interconnect arbitration. Test-only backends are not
       deployable. Verify a scoped per-client lease, not raw RPMh access. */
    int (*authorize)(void *,uint64_t lease);
    /* Supply a complete active-only vote set for THIS client. It must be
       aggregated with other clients, never replace their DDR vote. */
    int (*submit)(void *,uint64_t lease,const ElishIcbVote *,size_t);
    /* Called after any submit attempt; release only this lease (idempotent).
       Zero means its contribution is gone and remaining votes are committed. */
    int (*retire)(void *,uint64_t lease);
} ElishIcbOwner;
typedef struct {
    ElishIcbOwner owner;
    uint64_t lease;
    ElishIcbPhase phase;
    int submit_error, retire_error;
} ElishIcb;
enum { ELISH_ICB_INVALID=-1, ELISH_ICB_BUSY=-2 };
/* Use only a board-reduced packet previously constructed by a650_bw_candidate.
   ddr_row must come from the qualified transport performance policy.
   The caller serializes operations and keeps the owner's lifetime valid. */
int elish_gpu_icb_acquire(ElishIcb *,const ElishIcbOwner *,uint64_t lease,
                          const uint32_t *packet,size_t count,unsigned ddr_row);
int elish_gpu_icb_release(ElishIcb *);
#endif
