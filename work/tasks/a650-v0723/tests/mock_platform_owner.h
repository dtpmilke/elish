/* Exercise the lower-stack code against RAM and the same WDDM mocks. */
#include "../src/elish_platform_owner.h"
static ULONG PlatformRead(volatile ULONG *p)
{
    uint32_t v = 0;
    if (ReadSlot(&hw, (unsigned)((ULONG_PTR)p - (ULONG_PTR)rpmh_regs), &v))
        hw.bad_order = TRUE;
    return v;
}
static void PlatformWrite(volatile ULONG *p, ULONG v)
{
    if (WriteSlot(&hw, (unsigned)((ULONG_PTR)p - (ULONG_PTR)rpmh_regs), v))
        hw.bad_order = TRUE;
}
#undef READ_REGISTER_ULONG
#undef WRITE_REGISTER_ULONG
#undef KeInitializeSpinLock
#undef KeAcquireSpinLock
#undef KeReleaseSpinLock
#undef KeMemoryBarrier
#undef KeStallExecutionProcessor
#define READ_REGISTER_ULONG PlatformRead
#define WRITE_REGISTER_ULONG PlatformWrite
#define KeInitializeSpinLock(p) (*(p)=0)
#define KeAcquireSpinLock(p,i) (*(i)=0, *(p)=1)
#define KeReleaseSpinLock(p,i) (*(p)=(i))
#define KeMemoryBarrier() ((void)0)
#define KeStallExecutionProcessor(us) ((void)(us))
#include "../src/elish_apss_wdk.c"
#include "../src/elish_platform_owner.c"
#undef READ_REGISTER_ULONG
#undef WRITE_REGISTER_ULONG
#undef KeInitializeSpinLock
#undef KeAcquireSpinLock
#undef KeReleaseSpinLock
#undef KeMemoryBarrier
#undef KeStallExecutionProcessor

static unsigned owner_pins, owner_unpins;
static NTSTATUS PlatformPin(PVOID owner, ULONG slot, uint64_t token, ElishApssGrant *out)
{
    if (!ledger_locked || owner != &hw || slot || !token || votes.active != 3 || dma_step)
        return STATUS_INVALID_DEVICE_STATE;
    *out = (ElishApssGrant){(volatile ULONG *)rpmh_regs, sizeof(rpmh_regs), owner, slot};
    ++owner_pins;
    return STATUS_SUCCESS;
}
static VOID PlatformUnpin(PVOID owner, PVOID cookie)
{
    if (!ledger_locked || owner != &hw || cookie != owner) hw.bad_order = TRUE;
    ++owner_unpins;
}
/* RAM-only firmware/secure provider. No physical ACK or authentication. */
static unsigned sim_fail, sim_stops, sim_packets;
static int SimHalt(void *context)
{
    ElishBoardPort *p = context;
    if (sim_fail == 5) stage_parent[(0xa000 + 0x14340)/4] = 0x80;
    return p->late_stage != A650_ENGINE_ZAP_AUTHENTICATED || sim_fail == 2;
}
static NTSTATUS APIENTRY SimDeviceInfo(HANDLE device, PDXGK_DEVICE_INFO info)
{
    static MockResourceList list;
    MockGpu0Resources(&list);
    info->TranslatedResourceList = &list.header;
    return MockDeviceInfo(device, info);
}
static int SimGx(void *context)
{
    ElishBoardPort *p = context;
    return votes.active != 3 || p->late_stage < A650_ENGINE_ZAP_AUTHENTICATED;
}
static int SimPrepare(void *context, A650HfiPlan *plan)
{
    (void)context;
    plan->profile = A650_HFI_PLATFORM_PREPARED;
    plan->first_sequence = 1;
    return 0;
}
static void SimDelay(void *context, uint32_t us)
{
    ElishBoardPort *p = context;
    (void)us;
    if (!p->late_stage) {
        stage_parent[0x1e070/4] = stage_parent[0x14fe0/4] <= 0x20010004u ? 0xbabefaceu : 0x100u;
    } else if (p->late_stage == A650_ENGINE_HFI) {
        stage_parent[0x1e600/4] = 1;
        if (gmu_hfi[17] && !gmu_hfi[29]) {
            if (gmu_hfi[1024] != 0x0010010au || stage_parent[0x1e650/4] != 1) hw.bad_order = TRUE;
            gmu_hfi[16] = gmu_hfi[17];
            gmu_hfi[2048] = 0x0001030a;
            gmu_hfi[2049] = gmu_hfi[1024];
            gmu_hfi[2050] = 0;
            gmu_hfi[29] = 4;
        }
    } else if (p->late_stage == A650_ENGINE_SQE) {
        ++sim_packets;
        stage_gpu[A650_CP_RB_RPTR] = stage_gpu[A650_CP_RB_WPTR];
    }
}
static int SimStart(void *context, A650EngineStage stage, const A6xxProfile *profile,
                    const A650GmuFirmwarePlan *plan)
{
    ElishBoardPort *p = context;
    (void)profile; (void)plan;
    if (gmu_hfi[28] != 4 || !p->attempted || live_iovas != 4) hw.bad_order = TRUE;
    if (stage == A650_ENGINE_ZAP_AUTHENTICATED && sim_fail == 1) return -1;
    if (stage == A650_ENGINE_SQE) {
        if (!p->sqe_prepared || stage_gpu[A650_CP_RB_CNTL] != 0x0800020cu) hw.bad_order = TRUE;
        if (sim_fail == 3) return -1;
    }
    return 0;
}
static int SimStop(void *context, A650EngineStage stage)
{
    ElishBoardPort *p = context;
    if (stage != p->late_stage || !p->board.gpu.ready || !live_iovas) hw.bad_order = TRUE;
    if (stage == A650_ENGINE_SQE && sim_fail == 3 && !sim_stops++) return -1;
    return 0;
}
static int SimWait(void *context, uint32_t ms)
{
    ElishBoardPort *p = context;
    return p->late_stage != A650_ENGINE_SQE || ms != 100;
}
static int TestPlatformOwner(const A650HardwarePort *late, DXGKRNL_INTERFACE *dxgk,
                             const ElishDdrClient *clients, const uint32_t *applied)
{
    static ElishPlatformOwner owner, wrong;
    static ElishRuntimeProfile alternate;
    alternate = fixture;
    ElishPlatformGrant g = {0};
    g.profile = &alternate;
    g.apss = (ElishApssReservation){&hw, 0, PlatformPin, PlatformUnpin};
    g.lock = (ElishDdrLock){&hw, EnterLedger, LeaveLedger};
    g.clients = clients;
    g.applied = applied;
    g.api = &wdk_map.api;
    g.domain = wdk_map.domain;
    g.reset_owner = &wdk_map;
    g.reset_held = LeaseReset;
    g.sid = 5;
    g.bank = 3;
    g.power = power_provider;
    g.gpu = (ElishGpuBinding){NULL, &hw, BindBootGpu, UnbindBootGpu, NULL, 1171875000};
    g.late = *late;
    g.late.prepare_sqe = SimHalt;
    g.late.confirm_gx_hold = SimGx;
    g.late.start = SimStart;
    g.late.stop = SimStop;
    g.late.wait_sqe_ready = SimWait;
    g.late.prepare_hfi = SimPrepare;
    g.late.delay_us = SimDelay;
    g.late.read_reg = NULL;
    g.late.write_reg = NULL;
    g.hfi = 0x60001000;
    g.log = 0x60005000;
    g.ring_va = MOCK_RING_VA;
    g.fence_va = MOCK_FENCE_VA;
    CHECK(!EnterLedger(&hw));
    g.count = ELISH_DDR_MAX - 1;
    CHECK(ElishInitPlatform(&owner, &g) == STATUS_INVALID_PARAMETER && !owner.consumed);
    g.count = ELISH_DDR_MAX;
    alternate.mmu1_pdo = &mock_pdo;
    CHECK(ElishInitPlatform(&owner, &g) == STATUS_INVALID_PARAMETER && !owner.ready);
    alternate.mmu1_pdo = &mmu1_pdo;
    g.bank = 0;
    CHECK(ElishInitPlatform(&wrong, &g) == STATUS_INVALID_PARAMETER && !wrong.ddr.enabled && !wrong.publisher.profile);
    g.bank = 3;
    CHECK(ElishInitPlatform(&owner, &g) == STATUS_SUCCESS && !owner_pins && !triggers);
    LeaveLedger(&hw);
    linkedPublisher = &owner.publisher;
    ElishRuntimeInterface binding = {0};
    CHECK(ElishQueryRuntime(&mock_pdo, &binding) == STATUS_SUCCESS && binding.profile == &owner.profile);
    CHECK(!EnterLedger(&hw));
    CHECK(ElishDrainPlatform(&owner) == STATUS_DEVICE_BUSY);
    LeaveLedger(&hw);
    DXGK_DEVICE_INFO info = {0};
    MockResourceList resources;
    MockGpu0Resources(&resources);
    info.PhysicalDeviceObject = &mock_pdo;
    info.TranslatedResourceList = &resources.header;
    ElishA650DriverFirmware fw = {0};
    A650HardwarePort port = {0};
    native_test_image = gmu_fixture;
    native_test_bytes = (ULONG)gmu_fixture_bytes;
    native_test_sqe = sqe_fixture;
    alternate.mmu1_pdo = &foreign_pdo;
    CHECK(RealAcquireA650Port(NULL, &info, &alternate, dxgk, &port, &fw) == STATUS_DEVICE_CONFIGURATION_ERROR);
    CHECK(!mock_fw_live && !owner_pins && !dma_step && !votes.active);
    mock_smmu_probe_status = STATUS_TIMEOUT;
    CHECK(RealAcquireA650Port(NULL, &info, binding.profile, dxgk, &port, &fw) == STATUS_INVALID_DEVICE_STATE);
    CHECK(!mock_fw_live && !owner_pins && !dma_step && !votes.active);
    mock_smmu_probe_status = STATUS_SUCCESS;
    CHECK(RealAcquireA650Port(NULL, &info, binding.profile, dxgk, &port, &fw) == STATUS_SUCCESS);
    active_ledger = &owner.ddr;
    A650GmuFirmwarePlan plan;
    CHECK(a650_engine_validate_port(&port, &plan) == A650_START_OK);
    CHECK(!port.start(port.context, A650_ENGINE_POWERED, NULL, NULL) && votes.active == 3);
    hw.stage = A650_ENGINE_POWERED;
    CHECK(!port.start(port.context, A650_ENGINE_SMMU, NULL, NULL) && owner_pins == 1 && owner_unpins == 1);
    CHECK(!EnterLedger(&hw));
    CHECK(elish_ddr_claim_gpu_locked(active_ledger, &wrong) == ELISH_RPMH_BUSY);
    CHECK(elish_ddr_gpu_locked(active_ledger, &wrong, 2, 0) == ELISH_RPMH_BUSY);
    CHECK(elish_ddr_owner_set_locked(active_ledger, 2, ELISH_DDR_GPU, 0, 0, 0) == ELISH_RPMH_INVALID);
    CHECK(elish_ddr_owner_set_locked(active_ledger, UINT64_MAX, ELISH_DDR_USB, 0, 0, 0) == ELISH_RPMH_BUSY);
    LeaveLedger(&hw);
    hw.stage = A650_ENGINE_SMMU;
    CHECK(!port.start(port.context, A650_ENGINE_GMU, NULL, &plan) && live_iovas == 4);
    CHECK(!port.start(port.context, A650_ENGINE_HFI, NULL, NULL));
    CHECK(!port.stop(port.context, A650_ENGINE_HFI) && !port.stop(port.context, A650_ENGINE_GMU));
    CHECK(!port.stop(port.context, A650_ENGINE_SMMU) && !port.stop(port.context, A650_ENGINE_POWERED));
    CHECK(!active_ledger->gpu_owner && !live_iovas && !live_mdls && !votes.active && !dma_step);
    CHECK(owner_pins == 2 && owner_unpins == 2 && triggers == 2 && !hw.bad_order);
    ElishReleaseDriverFirmware(&fw);
    owner_board = &owner.port.board;
    for (sim_fail = 1; sim_fail <= 4; ++sim_fail) {
        RtlZeroMemory(stage_gpu, sizeof(stage_gpu));
        RtlZeroMemory(stage_parent, sizeof(stage_parent));
        A650Engine engine = {0};
        A650RenderBackend backend = {0};
        CHECK(RealAcquireA650Port(NULL, &info, binding.profile, dxgk, &port, &fw) == STATUS_SUCCESS);
        CHECK(port.read_reg(port.context, A650_CP_RB_RPTR) == UINT32_MAX);
        A650EngineStartResult result = a650_engine_open(&engine, &port, &backend);
        if (sim_fail < 3) {
            CHECK(result == (sim_fail == 1 ? A650_START_ZAP_AUTH : A650_START_SQE));
            CHECK(!stage_gpu[0x830] && !stage_gpu[A650_CP_RB_CNTL] && !sim_packets);
        } else if (sim_fail == 3) {
            CHECK(result == A650_START_SQE && engine.stage == A650_ENGINE_SQE && sim_stops == 1);
            CHECK(live_iovas == 4 && dma_step == 3 && owner.ddr.gpu_owner && votes.active == 3);
            CHECK(!a650_engine_close(&engine) && sim_stops == 2);
        } else {
            CHECK(result == A650_START_OK && sim_packets == 2 && engine.write_index == 11);
            uint64_t sqe = MOCK_RING_VA + ELISH_SQE_OFFSET;
            CHECK(stage_gpu[0x830] == (ULONG)sqe && stage_gpu[0x831] == (ULONG)(sqe >> 32));
            UCHAR *code = (UCHAR *)engine.port.ring_cpu + ELISH_SQE_OFFSET;
            CHECK(!memcmp(code, sqe_fixture+4, sizeof(sqe_fixture)-4) && !code[ELISH_SQE_DMA_BYTES-1]);
            CHECK(!*owner.port.board.gpu.dma.fence_cpu && engine.port.ring_cpu[0] == 0x70c80008u &&
                  engine.port.ring_cpu[9] == 0x70e60001u);
            CHECK(!backend.enable_irq(backend.context) && stage_gpu[A650_RBBM_INT_MASK] == 0x100200u);
            uint32_t id = 0;
            stage_gpu[A650_RBBM_INT_CLEAR] = 0;
            stage_gpu[A650_RBBM_INT_STATUS] = UINT32_MAX;
            CHECK(backend.interrupt(backend.context, &id) == A650_IRQ_NONE && !stage_gpu[A650_RBBM_INT_CLEAR]);
            stage_gpu[A650_RBBM_INT_STATUS] = 1;
            CHECK(backend.interrupt(backend.context, &id) == A650_IRQ_NONE && !stage_gpu[A650_RBBM_INT_CLEAR]);
            stage_gpu[A650_RBBM_INT_STATUS] |= A650_IRQ_CACHE_FLUSH_TS;
            CHECK(backend.interrupt(backend.context, &id) == A650_IRQ_ACK &&
                  stage_gpu[A650_RBBM_INT_CLEAR] == A650_IRQ_CACHE_FLUSH_TS);
            port.write_reg(port.context, A650_RBBM_INT_CLEAR, 1);
            port.write_reg(port.context, 0x830, 0);
            port.write_reg(port.context, UINT32_MAX, 0);
            CHECK(stage_gpu[A650_RBBM_INT_CLEAR] == A650_IRQ_CACHE_FLUSH_TS &&
                  stage_gpu[0x830] == (ULONG)sqe && port.read_reg(port.context, 0x830) == UINT32_MAX);
            backend.disable_irq(backend.context);
            CHECK(!stage_gpu[A650_RBBM_INT_MASK] && !backend.close(backend.context));
        }
        CHECK(!dma_step && !owner.ddr.gpu_owner && !votes.active && !live_iovas && !live_mdls &&
              !owner.claimed && !owner.port.attempted && !hw.bad_order);
        CHECK(port.read_reg(port.context, A650_CP_RB_WPTR) == UINT32_MAX);
        ElishReleaseDriverFirmware(&fw);
    }
    CHECK(owner_pins == 10 && owner_unpins == 10);
    puts("PASS: native HFI ACK model, ZAP denied, halt denied, SQE retry pins DMA, two CP packets and filtered IRQ");
    ElishReleaseRuntime(&binding);
    const A650HardwarePort *saved = mock_hardware_port;
    mock_hardware_port = NULL;
    DXGKRNL_INTERFACE ddi = *dxgk;
    ddi.DxgkCbGetDeviceInformation = SimDeviceInfo;
    PVOID device = NULL;
    ULONG sources = 1, children = 1;
    DXGK_START_INFO start = {0};
    CHECK(callbacks.DxgkDdiAddDevice(&mock_pdo, &device) == STATUS_SUCCESS && device);
    sim_fail = 5;
    sim_packets = 0;
    RtlZeroMemory(stage_gpu, sizeof(stage_gpu));
    RtlZeroMemory(stage_parent, sizeof(stage_parent));
    CHECK(callbacks.DxgkDdiStartDevice(device, &start, &ddi, &sources, &children) == STATUS_IO_DEVICE_ERROR);
    CHECK(!sim_packets && !stage_gpu[0x830] && !stage_gpu[A650_CP_RB_CNTL] &&
          !live_iovas && !dma_step && !votes.active && !mock_fw_live);
    sim_fail = 0;
    RtlZeroMemory(stage_parent, sizeof(stage_parent));
    CHECK(callbacks.DxgkDdiStartDevice(device, &start, &ddi, &sources, &children) == STATUS_SUCCESS);
    CHECK(!sources && !children && sim_packets == 2 && live_iovas == 4 && owner.ddr.gpu_owner);
    stage_gpu[A650_RBBM_INT_STATUS] = A650_IRQ_CACHE_FLUSH_TS;
    CHECK(!callbacks.DxgkDdiInterruptRoutine(device, 1));
    CHECK(callbacks.DxgkDdiInterruptRoutine(device, 0));
    ambiguous_sync = TRUE;
    CHECK(callbacks.DxgkDdiStopDevice(device) == STATUS_IO_DEVICE_ERROR);
    CHECK(dma_step == 3 && votes.active == 3 && live_iovas == 4 && mock_fw_live);
    ambiguous_sync = FALSE;
    CHECK(callbacks.DxgkDdiStopDevice(device) == STATUS_SUCCESS);
    CHECK(!callbacks.DxgkDdiInterruptRoutine(device, 0));
    CHECK(callbacks.DxgkDdiRemoveDevice(device) == STATUS_SUCCESS);
    CHECK(!owner.publisher.references && !owner.ddr.gpu_owner && !live_iovas && !live_mdls &&
          !dma_step && !votes.active && !mock_fw_live && !hw.bad_order && owner_pins == 14 && owner_unpins == 14);
    puts("PASS: WDDM Add -> v3 -> GX loss -> restart -> CP -> line IRQ -> sync timeout pins DMA -> stop/remove");
    mock_hardware_port = saved;
    owner_board = NULL;
    CHECK(!EnterLedger(&hw));
    CHECK(ElishDrainPlatform(&owner) == STATUS_SUCCESS && owner.gmu.retired && !owner.ddr.enabled);
    LeaveLedger(&hw);
    CHECK(ElishQueryRuntime(&mock_pdo, &binding) == STATUS_NO_SUCH_DEVICE);
    linkedPublisher = NULL;
    active_ledger = &test_ddr;
    native_test_image = NULL;
    native_test_sqe = NULL;
    native_test_bytes = 0;
    RtlZeroMemory(&hw, sizeof(hw));
    RtlZeroMemory(&votes, sizeof(votes));
    triggers = 0;
    puts("PASS: v3 owner -> MMU1 identity -> APSS pin -> DDR ACK -> DMA -> 4 GMU maps -> HFI -> drain, foreign vote refused");
    return 0;
}
