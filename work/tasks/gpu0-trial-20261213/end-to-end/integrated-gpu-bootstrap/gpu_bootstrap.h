#ifndef ELISH_GPU_BOOTSTRAP_H
#define ELISH_GPU_BOOTSTRAP_H
#include "elish_power_seq.h"
#include "ddr_owner.h"
typedef struct {
    ElishPowerSeq power;
    ElishPowerOps device;
    ElishDdrOwner *ddr;
    uint64_t peak_bps;
    int (*runtime_vote_confirmed)(void *,uint64_t);
    unsigned own_boot_vote, transferred;
} ElishGpuBootstrap;
/* Serialize at PASSIVE_LEVEL with the sole APSS owner. The supplied DDR
 * object is that owner's live instance, not a second hardware writer. */
int elish_gpu_bootstrap_begin(ElishGpuBootstrap *,ElishDdrOwner *,const ElishPowerOps *,
                             int (*)(void *,uint64_t),uint64_t,uint64_t);
int elish_gpu_bootstrap_map(ElishGpuBootstrap *);
int elish_gpu_bootstrap_cm3(ElishGpuBootstrap *);
int elish_gpu_bootstrap_after_hfi(ElishGpuBootstrap *);
int elish_gpu_bootstrap_handoff(ElishGpuBootstrap *);
int elish_gpu_bootstrap_stop(ElishGpuBootstrap *);
#endif
