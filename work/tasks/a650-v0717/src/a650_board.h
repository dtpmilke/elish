#ifndef ELISH_A650_BOARD_H
#define ELISH_A650_BOARD_H
#include "a650_windows_io.h"

/* Serialized at PASSIVE_LEVEL. The platform supplies and pins the shared
   DDR owner, clocks, stream bindings and callbacks until the final Stop.
   Neither enumeration nor a successful Windows resource query grants them. */
typedef struct ElishBoardConfig {
    ElishA650RegisterOps regs;
    ElishA650DmaOps dma;
    ElishPowerProvider power;
    ElishGpuBinding gpu;
    ElishA650GmuDomainOps gmu;
    uint64_t ring_va, fence_va;
    ULONG hfi, log;
} ElishBoardConfig;

typedef struct ElishBoard {
    ElishBoardConfig config;
    ElishPoweredDomain power;
    ElishGpuMemory gpu;
    ElishA650RegisterMaps maps;
    A650EngineStage stage;
    BOOLEAN draining;
} ElishBoard;

/* Zero initialize the board. Config is consumed only on POWERED.
   Later stages use the saved copy, including after partial failure. */
int ElishBoardStart(ElishBoard *b, A650EngineStage stage, const ElishBoardConfig *config,
                    const A650GmuFirmwarePlan *firmware);
int ElishBoardStop(ElishBoard *b, A650EngineStage stage);
#endif
