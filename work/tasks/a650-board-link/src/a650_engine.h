#ifndef ELISH_A650_ENGINE_H
#define ELISH_A650_ENGINE_H

#include "a650_gmu_fw.h"

#include "a650_render.h"

/* Register offsets are DWORD addresses from the Linux A6xx register map. */
enum {
    A650_RBBM_INT_CLEAR = 0x0037,
    A650_RBBM_INT_MASK = 0x0038,
    A650_RBBM_INT_STATUS = 0x0201,
    A650_RBBM_STATUS = 0x0210,
    A650_CP_RB_BASE = 0x0800,
    A650_CP_RB_BASE_HI = 0x0801,
    A650_CP_RB_CNTL = 0x0802,
    A650_CP_RB_RPTR = 0x0806,
    A650_CP_RB_WPTR = 0x0807,
    A650_IRQ_CP_ERROR = 1u << 9,
    A650_IRQ_CACHE_FLUSH_TS = 1u << 20,
    A650_HW_RING_WORDS = 8192
};

typedef enum A650EngineStage {
    A650_ENGINE_OFF,
    A650_ENGINE_POWERED,
    A650_ENGINE_SMMU,
    A650_ENGINE_GMU,
    A650_ENGINE_HFI,
    A650_ENGINE_ZAP_LOADED,
    A650_ENGINE_ZAP_AUTHENTICATED,
    A650_ENGINE_SQE
} A650EngineStage;

typedef enum A650EngineStartResult {
    A650_START_OK,
    A650_START_INVALID_PORT,
    A650_START_POWER,
    A650_START_SMMU,
    A650_START_GMU,
    A650_START_CM3_TIMEOUT,
    A650_START_HFI,
    A650_START_HFI_QUEUE_TIMEOUT,
    A650_START_HFI_ACK_TIMEOUT,
    A650_START_HFI_PROTOCOL,
    A650_START_SQE,
    A650_START_GMU_FIRMWARE,
    A650_START_ZAP_LOAD,
    A650_START_ZAP_AUTH,
    A650_START_CP_INIT,
    A650_START_CP_SECURE_EXIT,
    A650_START_GX_OWNERSHIP,
    A650_START_GX_UNREADABLE,
    A650_START_GX_TIMEOUT
} A650EngineStartResult;

/* The native port resolves these selectors to its mapped GMU window. */
typedef enum A650GmuRegister {
    A650_GMU_DTCM_FW_VERSION,
    A650_GMU_CM3_FW_INIT_RESULT,
    A650_GMU_HFI_CTRL_STATUS,
    A650_GMU_AO_GPU_CX_BUSY_STATUS,
    A650_GMU_AHB_FENCE_STATUS,
    A650_GMU_SPTPRAC_PWR_CLK_STATUS
} A650GmuRegister;

typedef enum A650HfiProfile {
    A650_HFI_UNSET,
    A650_HFI_PLATFORM_PREPARED,
    A650_HFI_FWT4B,
    /* Native board input only. Host holds DDR through stop. Leave slot 0
       empty, provide compatible slots 1..5 and confirm SN11 policy. */
    A650_HFI_HOST_DDR,
    /* Explicit provider attestation of bin 1 and matching GMU firmware.
       All six packet slots must be empty. Native code owns the entire plan. */
    A650_HFI_HOST_DDR_BIN1,
    /* Explicit bin 1 + five-command firmware attestation. Native input
       has empty slots. The board supplies the verified bin 1 template. */
    A650_HFI_HOST_DDR_FIVE
} A650HfiProfile;

typedef struct A650HfiPlan {
    A650HfiProfile profile;
    uint32_t first_sequence;
    /* FWT4B packets or FIVE template in slot 0. Borrowed until HFI stop. */
    const uint32_t *packet[6];
    size_t words[6];
    /* Native v5. The owner must explicitly select the endpoint
       and confirm the wait policy. Zero-initialization grants nothing. */
    uint32_t elish_endpoint;
    uint32_t elish_wait_mask;
    uint32_t elish_routes_confirmed;
} A650HfiPlan;

/* The GMU failed before publication but still owns mappings. The engine
   must call stop(GMU) before dropping the SMMU and power references. */
#define A650_GMU_START_RETAINED (-2)
#define A650_LATE_START_RETAINED (-5)
/* Failure before PIL is entered. HFI still owns OOB cleanup. */
#define A650_OOB_FAILED (-6)
#define A650_OOB_TIMEOUT (-7)
/* A partial power request still needs stop(POWERED). */
#define A650_POWER_START_RETAINED (-3)
/* The GPU domain still owns DMA even though bind failed. */
#define A650_SMMU_START_RETAINED (-4)

/* The provider owns platform resources. Start/stop act on one stage, and
   failures leave that operation unpublished. A GMU start with incomplete
   rollback returns A650_GMU_START_RETAINED. POWERED similarly returns
   A650_POWER_START_RETAINED for outstanding holds. SMMU stage binds the GPU and
   maps ring/fence in its domain. Before releasing GMU reset, the provider
   installs its GMU-domain boot mappings and populates the HFI table.
   GMU stop must hold reset before SMMU stop can tear those mappings down.
   For ZAP_LOADED, the platform must stage the signed A650 ZAP image through
   the platform loader. ZAP_AUTHENTICATED requires successful authentication
   by secure firmware. SQE starts the command processor with an empty ring.
   The engine submits CP_ME_INIT and switches out of secure mode through CP.
   Stop(SQE) must quiesce CP before releasing ZAP ownership in reverse order.
   Map/unmap synchronize IOTLB before return.
   MMIO and read_fence must be resident and callable at GPU interrupt IRQL. */
typedef struct A650HardwarePort {
    void *context;
    uint32_t *ring_cpu;
    uint64_t ring_va;
    uint64_t fence_va;
    const uint8_t *gmu_image;
    size_t gmu_image_bytes;
    /* A validated plan is supplied only for GMU. Its lifetime ends on return. */
    int (*start)(void *context, A650EngineStage stage, const A6xxProfile *profile,
                 const A650GmuFirmwarePlan *firmware);
    int (*wait_sqe_ready)(void *context, uint32_t timeout_ms);
    uint32_t (*read_gmu)(void *context, A650GmuRegister reg);
    /* 10 us RPTR/doorbell retry, 100 us readiness poll. Start must allow
       passive waits and must not spin for the full HFI response window. */
    void (*delay_us)(void *context, uint32_t delay);
    /* Reserve fresh sequence numbers. PLATFORM_PREPARED means the provider
       has already configured the tables and features. Send copies synchronously. */
    int (*prepare_hfi)(void *context, A650HfiPlan *plan);
    int (*send_hfi)(void *context, const uint32_t *packet, size_t words);
    /* A successful read with count=0 means empty. Exclude ring padding. */
    int (*receive_hfi)(void *context, uint32_t *words, size_t capacity, size_t *count);
    int (*stop)(void *context, A650EngineStage stage);
    int (*map)(void *context, const A650Map *map);
    int (*unmap)(void *context, const A650Map *map, uint64_t dummy_page);
    uint32_t (*read_reg)(void *context, uint32_t dword);
    /* WPTR requires a full device barrier before the GMU fence status read. */
    void (*write_reg)(void *context, uint32_t dword, uint32_t value);
    int (*clear_fence)(void *context);
    uint32_t (*read_fence)(void *context);
    /* Publish ring writes to the GPU before the MMIO doorbell. */
    int (*publish_ring)(void *context);
    /* Resident and nonblocking at GPU interrupt IRQL, as is read_gmu.
       Non-acquiring check. The provider must already own a stable GX
       power request through SQE quiescence and the last GPU register access.
       Return zero only with that guarantee. A PoFx state alone is insufficient. */
    int (*confirm_gx_hold)(void *context);
    /* Exclusive alternative to ring_cpu. Called once after SMMU start.
       The mapping stays live until successful SMMU stop. */
    uint32_t *(*bound_ring)(void *context);
    /* Native only. After ZAP auth and GX validation, before any GPU writes.
       The lower hook only observes an existing CP halt held through
       start(SQE). No acquisition or CP enable here, including on failure. */
    int (*prepare_sqe)(void *context);
} A650HardwarePort;

typedef struct A650Engine {
    A650HardwarePort port;
    A650EngineStage stage;
    uint32_t write_index;
    int ring_programmed;
    /* Submit/poll lock only. A late matching IRQ can still resolve this. */
    uint64_t unconfirmed_sequence;
    volatile long long pending_sequence;
    volatile long long completed_sequence;
    /* Serialized by the interrupt lock. Never armed by a memory read alone. */
    uint64_t deferred_sequence;
    volatile long pending_id;
    volatile long faulted;
    volatile long *ring_users; /* native port's shared surprise-removal counter */
} A650Engine;

/* Checks the port without invoking callbacks. On success the plan borrows gmu_image;
   on failure a supplied output is cleared. No device resources are acquired. */
A650EngineStartResult a650_engine_validate_port(const A650HardwarePort *port,
                                                A650GmuFirmwarePlan *firmware);
A650EngineStartResult a650_engine_open(A650Engine *engine, const A650HardwarePort *port, A650RenderBackend *backend);
A650EngineStartResult a650_engine_open_guarded(A650Engine *engine,const A650HardwarePort *port,
                                              A650RenderBackend *backend,volatile long *users);
int a650_engine_close(void *context);

#endif
