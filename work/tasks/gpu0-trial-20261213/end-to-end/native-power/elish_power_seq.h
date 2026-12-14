#ifndef ELISH_POWER_SEQ_H
#define ELISH_POWER_SEQ_H
#include <stdint.h>

typedef enum {
    ELISH_PWR_OWNER, ELISH_PWR_CX, ELISH_PWR_CLOCKS, ELISH_PWR_BOOT_BUS,
    ELISH_PWR_DMA, ELISH_PWR_CM3, ELISH_PWR_GX, ELISH_PWR_COUNT
} ElishPowerStage;
enum { ELISH_PWR_OK=0, ELISH_PWR_INVALID=-1, ELISH_PWR_BUSY=-2 };
enum { ELISH_PWR_IDLE, ELISH_PWR_CHANGING, ELISH_PWR_HOST_READY, ELISH_PWR_MAPPED, ELISH_PWR_PREPARED, ELISH_PWR_GPU,
       ELISH_PWR_RECOVERY };
typedef struct {
    void *ctx;
    /* Transaction-scoped leases, zero only for verified synchronous success.
     * OWNER claims the board from a real platform owner; never stack a new
     * hardware writer on top of a live vendor driver. DMA binds with reset
     * held. CM3 starts only after DMA sync. GX verifies a lease after HFI;
     * it must not unconditionally write a regulator to force the rail. */
    int (*acquire)(void *, uint64_t lease, ElishPowerStage);
    /* Must verify idle or reset+DMA quiescence. Must work for partial CM3. */
    int (*quiesce)(void *, uint64_t lease);
    /* Synchronous, idempotent for partial/no-effect acquisition. Release only
     * this owner's vote, never power off a rail used by another consumer. */
    int (*release)(void *, uint64_t lease, ElishPowerStage);
} ElishPowerOps;
typedef struct {
    ElishPowerOps ops;
    uint64_t lease;
    unsigned pending;  /* Includes a partially acquired stage, until released. */
    unsigned phase;
    int first_error, cleanup_error;
    unsigned quiesced;
} ElishPowerSeq;
/* Caller owns serialization, context lifetime and a unique nonzero lease.
 * Zero-initialize a session before first use. */
int elish_power_begin(ElishPowerSeq *, const ElishPowerOps *, uint64_t lease);
int elish_power_map(ElishPowerSeq *);
int elish_power_start_cm3(ElishPowerSeq *);
int elish_power_prepare(ElishPowerSeq *, const ElishPowerOps *, uint64_t lease);
int elish_power_hold_gx_after_hfi(ElishPowerSeq *);
int elish_power_stop(ElishPowerSeq *);
#endif

