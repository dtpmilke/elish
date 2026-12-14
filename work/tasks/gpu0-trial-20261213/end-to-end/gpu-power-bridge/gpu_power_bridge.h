#ifndef ELISH_GPU_POWER_BRIDGE_H
#define ELISH_GPU_POWER_BRIDGE_H
#include "elish_power_seq.h"
#include "elish_gpu_icb_lease.h"
typedef struct {
    ElishPowerSeq power;
    ElishIcb bus;
    ElishPowerOps device;
    ElishIcbOwner interconnect;
    uint32_t packet[160];
    unsigned row;
} ElishGpuPower;
/* PASSIVE_LEVEL, serialized by caller. Use only with a board-qualified
 * provider that owns the GPU and aggregates per-client shared votes.
 * Zero initialize. Never overwrite a lease with incomplete rundown. */
int elish_gpu_power_begin(ElishGpuPower *,const ElishPowerOps *,
                          const ElishIcbOwner *,uint64_t,const uint32_t *,size_t,unsigned);
int elish_gpu_power_map(ElishGpuPower *);
int elish_gpu_power_cm3(ElishGpuPower *);
int elish_gpu_power_hfi_ready(ElishGpuPower *);
int elish_gpu_power_stop(ElishGpuPower *);
#endif
