#ifndef ELISH_A650_BOARD_H
#define ELISH_A650_BOARD_H
#include "a650_windows_io.h"
#include "a650_driver_firmware.h"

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

/* One nonpaged object per PDO. All late callbacks take this object as
   context. claim reserves this adapter's GPU client, domains and IRQ
   through the last successful release. No asynchronous callbacks.
   release must drain even a failed claim, using this object as identity. */
typedef struct ElishBoardPort {
    PDEVICE_OBJECT pdo;
    ElishBoardConfig supplied;
    ElishBoard board;
    ElishA650CpInterrupt irq;
    /* Borrowed until the final release. SQE must use the same pinned
       DriverStore image, never a second late firmware lookup. */
    const ElishA650DriverFirmware *firmware;
    /* Each late callback takes this port as context. Even a failed start
       of ZAP or SQE requires stop to confirm absence or quiescence. */
    A650HardwarePort late;
    NTSTATUS (*claim)(struct ElishBoardPort *);
    NTSTATUS (*release)(struct ElishBoardPort *);
    BOOLEAN attempted;
    A650EngineStage late_stage;
    BOOLEAN sqe_prepared;
    uint32_t bandwidth[160]; /* per-port, valid through HFI stop */
    volatile LONG io_users; /* bit 31 permanently closes admission on surprise */
    BOOLEAN gx_oob;
    volatile LONG oob_state; /* serialized at start/stop, observed at DIRQL */
    uint32_t performance[59];
    uint32_t hfi_control[4][4];
    BOOLEAN bin1_valid;
} ElishBoardPort;

/* Register access also occurs at DIRQL, above the rundown API's limit. */
static __forceinline BOOLEAN ElishEnterPort(ElishBoardPort *p)
{
    if (!p) return FALSE;
    LONG prior=InterlockedCompareExchange(&p->io_users,0,0);
    while (prior>=0 && prior<MAXLONG) {
        LONG seen=InterlockedCompareExchange(&p->io_users,prior+1,prior);
        if (seen==prior) return TRUE;
        prior=seen;
    }
    return FALSE;
}

static __forceinline void ElishLeavePort(ElishBoardPort *p)
{
    InterlockedDecrement(&p->io_users);
}

static __forceinline void ElishClosePort(ElishBoardPort *p)
{
    InterlockedOr(&p->io_users,(LONG)0x80000000u);
}
struct ElishRuntimeProfile;
NTSTATUS ElishResolveBoardPort(PDEVICE_OBJECT pdo, const struct ElishRuntimeProfile *runtime, const ElishA650RegisterOps *regs,
                               const ElishA650DmaOps *dma, const ElishA650CpInterrupt *irq,
                               const ElishA650DriverFirmware *fw, A650HardwarePort *out);
#endif
