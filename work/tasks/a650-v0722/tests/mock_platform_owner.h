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
    ElishReleaseRuntime(&binding);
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
    puts("PASS: v2 owner -> MMU1 identity -> APSS pin -> DDR ACK -> DMA -> 4 GMU maps -> HFI -> drain, foreign vote refused");
    return 0;
}
