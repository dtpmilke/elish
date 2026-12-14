#ifndef ELISH_RPMH_BOOT_H
#define ELISH_RPMH_BOOT_H
#include <stdint.h>
typedef struct {
    void *context;
    /* The platform owner must pin a real ACTIVE slot AND serialize updates
       of the three aggregate BCM values. A free-looking slot isn't ownership.
       Zero only with a valid exclusive reservation through Finish. */
    int (*claim)(void *, uint64_t, unsigned *index);
    int (*read)(void *, unsigned offset, uint32_t *);
    int (*write)(void *, unsigned offset, uint32_t);
    void (*order)(void *);
    void (*delay_us)(void *,unsigned);
    /* End transfers slot ownership only; it does NOT undo BCM votes.
       Owner later submits recomputed aggregate, never a blind zero vote. */
    void (*finish)(void *,uint64_t,unsigned);
} ElishRpmhIo;
typedef struct {
    ElishRpmhIo io;
    uint64_t token;
    unsigned index, state;
    /* Valid only for the latest coherent status sample under owner lock.
       Bits 0..2 identify missing MC0, SH0, ACV completions respectively. */
    unsigned incomplete_mask;
    unsigned commands; /* 3 DDR or 2 GFX3D_CFG, fixed for the transaction */
} ElishRpmhTx;
enum { ELISH_RPMH_IDLE, ELISH_RPMH_HELD, ELISH_RPMH_PENDING, ELISH_RPMH_DIRTY,
       ELISH_RPMH_VERIFY_TRIGGER_OFF, ELISH_RPMH_VERIFY_CTL_OFF,
       ELISH_RPMH_VERIFY_COMMANDS_OFF, ELISH_RPMH_VERIFY_WAIT_OFF, ELISH_RPMH_VERIFY_IRQ,
       ELISH_RPMH_CFG_PRETRIGGER };
enum { ELISH_RPMH_OK=0, ELISH_RPMH_INVALID=-1, ELISH_RPMH_BUSY=-2,
       ELISH_RPMH_IO=-3, ELISH_RPMH_TIMEOUT=-4 };
/* Window is centered at APSS DRV2 TCS base. Only the elish ACTIVE slots 0/1 are accepted.
   A single call programs one serialized, board-qualified active aggregate.
   Caller owns serialization, transition/cancellation and MMIO lifetime.
   Start initializes a fresh zeroed transaction. Timeout retains the slot. */
int elish_rpmh_ddr_start(ElishRpmhTx *,const ElishRpmhIo *,uint64_t,const uint32_t values[3]);
int elish_rpmh_ddr_poll(ElishRpmhTx *,unsigned polls);
int elish_rpmh_cfg_start(ElishRpmhTx *,const ElishRpmhIo *,uint64_t,const uint32_t values[2]);
int elish_rpmh_cfg_poll(ElishRpmhTx *,unsigned polls);
int elish_rpmh_cfg_cancel_unsubmitted(ElishRpmhTx *);
#endif

