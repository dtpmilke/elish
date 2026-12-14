/* A650 transport fake. It owns memory and events; the driver owns sequencing,
   ring construction, doorbell writes and the WDDM ISR/DPC. */
#include "../src/a650_hfi.h"
#define MOCK_WRAP_START 8187u
#define MOCK_BOOT_START (MOCK_WRAP_START - 11u)

static struct {
    A650EngineStage stage;
    A650EngineStage fail_wait;
    A650EngineStage fail_stop;
    A650EngineStage fail_start;
    unsigned starts, waits, stops, syncs;
    unsigned gx_status, gx_reads, gpu_writes;
    unsigned gx_confirmations, gx_deny_at, gx_ready_us;
    BOOLEAN gx_ready, deny_runtime, lose_on_publish, lose_on_retry, lose_before_irq;
    unsigned runtime_checks, gpu_reads;
    BOOLEAN drop_arm, drop_disarm, unreadable_mask;
    BOOLEAN lose_mask_on_publish, lose_mask_on_drop;
    unsigned rptr_ticks, rptr_reads;
    BOOLEAN fault_before_publish;
    BOOLEAN fail_sync;
    uint32_t gmu_delay, stage_delay, hfi_command, cm3_ready_us, ack_delay_us;
    unsigned hfi_replies;
    unsigned replay, sent, fail_at, fail_kind;
    BOOLEAN legacy_marker, cm3_ready, hfi_ready, hfi_ack;
    BOOLEAN zap_loaded, zap_authenticated;
    BOOLEAN stale_only, nack, truncated_ack;
    BOOLEAN legacy_ack_id, firmware_error, wrong_size_echo;
    unsigned maps, unmaps, publish, doorbells;
    unsigned boot_packets, boot_publications, stall_boot_packet;
    unsigned drop_writes, wptr_attempts;
    BOOLEAN dropped, cx_busy, unreadable_fence;
    PVOID inline_irq_adapter;
    A650RenderBackend *fault_on_retry;
    uint32_t retry_fault_id;
    uint32_t inline_status;
    unsigned notifications, queued_dpcs, notified_dpcs;
    uint32_t mask, status, ack, rptr, wptr, before_wptr;
    uint32_t ring_lo, ring_hi, ring_control;
    uint32_t last_id, last_type;
    BOOLEAN mapped_boot;
    BOOLEAN bad_order;
    BOOLEAN reject_publish;
} hw;
static uint32_t *hardware_ring;
static volatile uint32_t *hardware_fence;
static ElishA650Resources hardware_resources;
/* Exercise the Windows GMU adapter beneath the same WDDM lifecycle,
   replacing only hardware register storage and SMMU callbacks. */
static ElishA650RegisterOps stage_ops;
static ULONG stage_parent[0x3f000 / sizeof(ULONG)];
static ULONG stage_gpu[0x40000 / sizeof(ULONG)];
#include "../src/a650_board.h"
static ElishBoard board;
#define power_state board.power
#define boot_gpu board.gpu
static struct {
    unsigned active, released, fail_get, fail_put, omit, token[3];
    unsigned reads, fault_at, sample_index, down_after;
    ULONG bad_value;
    NTSTATUS failure;
} votes;

static NTSTATUS MockAcquirePower(PVOID context, ElishPowerRequest request, PVOID *token)
{
    unsigned i = (unsigned)request;
    if (context != &votes || votes.active != i || i >= 3 || hw.mapped_boot)
        hw.bad_order = TRUE;
    if (i >= 3)
        return STATUS_INVALID_DEVICE_STATE;
    if (votes.omit != i + 1) {
        *token = &votes.token[i];
        ++votes.active;
    }
    return votes.fail_get == i + 1 ? votes.failure : STATUS_SUCCESS;
}

static NTSTATUS MockReleasePower(PVOID context, ElishPowerRequest request, PVOID token)
{
    unsigned i = (unsigned)request;
    if (context != &votes || i >= 3 || votes.active != i + 1 || token != &votes.token[i] ||
        hw.mapped_boot || mock_gmu_domain.active || power_state.domain.count) {
        hw.bad_order = TRUE;
        return STATUS_INVALID_DEVICE_STATE;
    }
    if (votes.fail_put == i + 1)
        return STATUS_PENDING;
    --votes.active;
    ++votes.released;
    return STATUS_SUCCESS;
}
static NTSTATUS MockSample(PVOID context, PVOID mmu, ElishPowerSignal signal, ULONG *value)
{
    if (context != &votes || mmu != &votes.token[1] || votes.active < 2 ||
        signal != (votes.sample_index == 1 ? ElishGahb : ElishCxgd) ||
        (hw.mapped_boot && hw.stage != A650_ENGINE_SMMU && hw.stage != A650_ENGINE_GMU))
        hw.bad_order = TRUE;
    if (++votes.reads == votes.fault_at || (votes.down_after && votes.reads >= votes.down_after)) {
        votes.sample_index = 0;
        *value = votes.bad_value;
        return votes.failure;
    }
    votes.sample_index = (votes.sample_index + 1) % 3;
    *value = signal == ElishCxgd ? 0x80000000u : 1u;
    return STATUS_SUCCESS;
}
static const ElishPowerProvider power_provider = {&votes, MockAcquirePower, MockReleasePower, MockSample};
static ElishPowerProvider cx_provider;
static ElishCxBridge bridge;
static unsigned cx_active, cx_idle;
static PVOID power_adapter;
static ElishRuntimeProfile fixture;
static ElishBoardPort native_fixture;
static UINT published_count;
static NTSTATUS transition_status;
static unsigned transitions;
static BOOLEAN stopInsideTransition;
static NTSTATUS nestedStop;

static NTSTATUS MockTransition(PDEVICE_OBJECT pdo, UINT index, UINT from, UINT to)
{
    if (pdo != &mock_pdo || from == to || index >= 12 ||
        ((ElishRenderAdapter *)power_adapter)->fstate[index] != from ||
        callbacks.DxgkDdiSetPowerComponentFState(power_adapter, index, from) != STATUS_INVALID_PARAMETER)
        return STATUS_INVALID_PARAMETER;
    if (stopInsideTransition)
        nestedStop=callbacks.DxgkDdiPowerRuntimeControlRequest(power_adapter,&StoppedPower,NULL,0,NULL,0,NULL);
    ++transitions;
    return transition_status;
}

static uint8_t board_page[4096];
static uint32_t expected_bw[4][160];
static int TestRuntime(PVOID *adapter)
{
    test_profile = &fixture;
    fixture.pdo = &mock_pdo;
    fixture.mmu1_pdo = &mmu1_pdo;
    fixture.native_port = &native_fixture;
    fixture.providers_known = ELISH_POWER_ALL;
    fixture.icb_snapshot = board_page;
    fixture.icb_snapshot_size = sizeof board_page;
    fixture.transition = MockTransition;
    for (UINT i = 0; i < 12; ++i) {
        DXGK_POWER_RUNTIME_COMPONENT *c = &fixture.component[i];
        const ElishPowerIdentity *identity = &power_identity[i];
        c->StateCount = identity->count;
        c->ComponentGuid = identity->guid;
        RtlCopyMemory(c->ComponentName, identity->name, sizeof(identity->name));
        RtlCopyMemory(c->States, identity->states, sizeof(identity->states));
        c->ComponentMapping.ComponentType = DXGK_POWER_COMPONENT_OTHER;
        fixture.initial[i] = i ? identity->count - 1 : 0;
    }
    /* Synthetic edge only for the ordering test. Display stays in F0
       throughout even when graphics is idle, as in the saved snapshot. */
    fixture.component[3].ProviderCount = 1;
    fixture.component[3].Providers[0] = 1;
    const NTSTATUS rejected[] = {STATUS_SUCCESS, STATUS_INSUFFICIENT_RESOURCES,
        STATUS_INVALID_DEVICE_STATE, STATUS_IO_DEVICE_ERROR, STATUS_INVALID_PARAMETER,
        STATUS_INVALID_PARAMETER, STATUS_INVALID_PARAMETER};
    for (qmode = 1; qmode <= 6; ++qmode) {
        CHECK(callbacks.DxgkDdiAddDevice(&mock_pdo, adapter) == rejected[qmode] && !*adapter);
        CHECK(!qobjects && !qrefs);
    }
    qmode = 0;
    for (unsigned n = 0; n < 22; ++n) {
        static ElishRuntimeProfile broken;
        broken = fixture;
        test_profile = &broken;
        switch (n) {
        case 0: broken.component[1].ProviderCount = 1; broken.component[1].Providers[0] = 3; break;
        case 1: broken.component[3].Providers[0] = 12; break;
        case 2: broken.component[1].ComponentGuid = broken.component[0].ComponentGuid; break;
        case 3: broken.component[2].StateCount = 2; break;
        case 4: broken.component[0].ProviderCount = 1; broken.component[0].Providers[0] = 1; break;
        case 5: broken.pdo = &foreign_pdo; break;
        case 6: broken.component[1].Flags.DriverCompletesFStateTransition = 1; break;
        case 7: broken.component[1].ComponentGuid.Data1 ^= 1; break;
        case 8: broken.component[1].ComponentName[0] = 'X'; break;
        case 9: ++broken.component[1].States[1].TransitionLatency; break;
        case 10: ++broken.component[2].States[2].ResidencyRequirement; break;
        case 11: ++broken.component[11].States[0].NominalPower; break;
        case 12: broken.providers_known = 0; break;
        case 13: broken.providers_known &= ~(1u << 11); break;
        case 14: broken.component[3].ProviderCount = 2; broken.component[3].Providers[1] = 1; break;
        case 15: broken.component[3].ProviderCount = DXGK_MAX_POWER_COMPONENT_PROVIDERS + 1; break;
        case 16: broken.component[3].Providers[0] = 3; break;
        case 17: broken.component[1].Flags.Value = 0x80000000u; break;
        case 18: broken.component[1].ComponentMapping.ComponentType = DXGK_POWER_COMPONENT_ENGINE; break;
        case 20: broken.icb_snapshot = NULL; break;
        case 21: broken.icb_snapshot_size = 143; break;
        default: broken.transition = NULL; break;
        }
        CHECK(callbacks.DxgkDdiAddDevice(&mock_pdo, adapter) == STATUS_INVALID_PARAMETER && !*adapter);
        CHECK(!qobjects && !qrefs);
    }
    /* Synthetic diamond: 4 needs 2 and 3; each in turn needs 1.
       This checks ordering, not the physical GPU0 dependency graph. */
    static ElishRuntimeProfile diamond;
    diamond = fixture;
    diamond.component[2].ProviderCount = 1;
    diamond.component[2].Providers[0] = 1;
    diamond.component[4].ProviderCount = 2;
    diamond.component[4].Providers[0] = 2;
    diamond.component[4].Providers[1] = 3;
    test_profile = &diamond;
    PDXGKDDISETPOWERCOMPONENTFSTATE move = callbacks.DxgkDdiSetPowerComponentFState;
    const NTSTATUS ambiguous[] = {STATUS_PENDING, STATUS_TIMEOUT, STATUS_IO_TIMEOUT};
    for (UINT n = 0; n < 3; ++n) {
        PVOID probe = NULL;
        CHECK(callbacks.DxgkDdiAddDevice(&mock_pdo, &probe) == STATUS_SUCCESS);
        power_adapter = probe;
        transitions = 0;
        transition_status = STATUS_SUCCESS;
        CHECK(move(probe, 4, 0) == STATUS_INVALID_PARAMETER && !transitions);
        CHECK(move(probe, 1, 0) == STATUS_SUCCESS && move(probe, 2, 0) == STATUS_SUCCESS);
        CHECK(move(probe, 4, 0) == STATUS_INVALID_PARAMETER && transitions == 2);
        CHECK(move(probe, 3, 0) == STATUS_SUCCESS && move(probe, 4, 0) == STATUS_SUCCESS);
        CHECK(move(probe, 2, 2) == STATUS_INVALID_PARAMETER && move(probe, 3, 2) == STATUS_INVALID_PARAMETER);
        CHECK(move(probe, 4, 2) == STATUS_SUCCESS && move(probe, 2, 2) == STATUS_SUCCESS);
        CHECK(move(probe, 1, 1) == STATUS_INVALID_PARAMETER && transitions == 6);
        transition_status = ambiguous[n];
        CHECK(move(probe, 3, 2) == STATUS_INVALID_DEVICE_STATE && transitions == 7);
        CHECK(((ElishRenderAdapter *)probe)->fstate[3] == 0);
        CHECK(move(probe, 3, 2) == STATUS_INVALID_DEVICE_STATE);
        CHECK(move(probe, 3, 0) == STATUS_INVALID_DEVICE_STATE);
        CHECK(move(probe, 1, 1) == STATUS_INVALID_DEVICE_STATE && transitions == 7);
        CHECK(callbacks.DxgkDdiRemoveDevice(probe) == STATUS_SUCCESS);
        CHECK(!qobjects && !qrefs);
        power_adapter = NULL;
    }
    transitions = 0;
    puts("PASS: synthetic provider diamond, 3 ambiguous completions quarantined without retry");
    test_profile = &fixture;
    qmode = 7;
    CHECK(callbacks.DxgkDdiAddDevice(&mock_pdo, adapter) == STATUS_SUCCESS);
    CHECK(qrefs == 1 && !qobjects && qwaits == 2);
    qmode = 0;
    PVOID second = NULL;
    CHECK(callbacks.DxgkDdiAddDevice(&mock_pdo, &second) == STATUS_DEVICE_BUSY && !second);
    INTERFACE *header = &((ElishRenderAdapter *)*adapter)->binding.header;
    header->InterfaceReference(header->Context);
    CHECK(qrefs == 2 && ElishWithdrawRuntime(&publisher) == STATUS_DEVICE_BUSY);
    header->InterfaceDereference(header->Context);
    CHECK(qrefs == 1 && ElishWithdrawRuntime(&publisher) == STATUS_DEVICE_BUSY);
    puts("PASS: PnP query v12 pending success/error, timeout, IRP allocation, bad header, PDO, profile and rundown");
    power_adapter = *adapter;
    test_profile = NULL;
    DXGKARG_QUERYADAPTERINFO q = {0};
    DXGK_DRIVERCAPS caps={0};
    q.Type=DXGKQAITYPE_DRIVERCAPS;
    q.pOutputData=&caps;
    q.OutputDataSize=sizeof(caps)-1;
    CHECK(callbacks.DxgkDdiQueryAdapterInfo(*adapter,&q)==STATUS_BUFFER_TOO_SMALL);
    ++q.OutputDataSize;
    CHECK(callbacks.DxgkDdiQueryAdapterInfo(*adapter,&q)==STATUS_SUCCESS &&
          caps.SupportRuntimePowerManagement && caps.GpuEngineTopology.NbAsymetricProcessingNodes==1 &&
          !caps.SupportSurpriseRemoval && caps.WDDMVersion==DXGKDDI_WDDMv2_9);
    PDXGKDDIPOWERRUNTIMECONTROLREQUEST control=callbacks.DxgkDdiPowerRuntimeControlRequest;
    SIZE_T returned=1;
    CHECK(control && control(*adapter,&ElishRuntimeGuid,NULL,0,NULL,0,&returned)==STATUS_NOT_SUPPORTED && !returned);
    CHECK(control(*adapter,&StartedPower,NULL,0,NULL,0,NULL)==STATUS_INVALID_DEVICE_STATE);
    CHECK(control(*adapter,&PreparePower,NULL,1,NULL,0,NULL)==STATUS_INVALID_PARAMETER);
    CHECK(control(*adapter,&PreparePower,NULL,0,NULL,0,NULL)==STATUS_SUCCESS);
    CHECK(control(*adapter,&StartedPower,NULL,0,NULL,0,NULL)==STATUS_SUCCESS);
    CHECK(control(*adapter,&PreparePower,NULL,0,NULL,0,NULL)==STATUS_INVALID_DEVICE_STATE);
    CHECK(control(*adapter,&StoppedPower,NULL,0,NULL,0,NULL)==STATUS_SUCCESS);
    CHECK(callbacks.DxgkDdiSetPowerComponentFState(*adapter,1,0)==STATUS_INVALID_DEVICE_STATE && !transitions);
    CHECK(control(*adapter,&PreparePower,NULL,0,NULL,0,NULL)==STATUS_SUCCESS);
    CHECK(control(*adapter,&StartedPower,NULL,0,NULL,0,NULL)==STATUS_SUCCESS);
    puts("PASS: DRIVERCAPS runtime power, prepare/start/stop, blocked F-state after stop, restart");
    q.Type = DXGKQAITYPE_NUMPOWERCOMPONENTS;
    q.pOutputData = &published_count;
    q.OutputDataSize = sizeof(published_count) - 1;
    CHECK(callbacks.DxgkDdiQueryAdapterInfo(*adapter, &q) == STATUS_INVALID_PARAMETER && !published_count);
    ++q.OutputDataSize;
    CHECK(callbacks.DxgkDdiQueryAdapterInfo(*adapter, &q) == STATUS_SUCCESS && published_count == 12);
    DXGK_POWER_RUNTIME_COMPONENT result;
    UINT i;
    q.Type = DXGKQAITYPE_POWERCOMPONENTINFO;
    q.pInputData = &i;
    q.InputDataSize = sizeof(i);
    q.pOutputData = &result;
    q.OutputDataSize = sizeof(result);
    for (i = 0; i < published_count; ++i) {
        CHECK(callbacks.DxgkDdiQueryAdapterInfo(*adapter, &q) == STATUS_SUCCESS);
        DXGK_POWER_RUNTIME_COMPONENT expected=fixture.component[i];
        if (i==1) {
            expected.ComponentMapping.ComponentType=DXGK_POWER_COMPONENT_ENGINE;
            expected.ComponentMapping.EngineDesc.NodeIndex=0;
        }
        CHECK(!memcmp(&result,&expected,sizeof(result)));
    }
    CHECK(callbacks.DxgkDdiQueryAdapterInfo(*adapter, &q) == STATUS_INVALID_PARAMETER);
    i = 1;
    --q.OutputDataSize;
    CHECK(callbacks.DxgkDdiQueryAdapterInfo(*adapter, &q) == STATUS_INVALID_PARAMETER);
    ++q.OutputDataSize;
    --q.InputDataSize;
    CHECK(callbacks.DxgkDdiQueryAdapterInfo(*adapter, &q) == STATUS_INVALID_PARAMETER);
    CHECK(!memcmp(&result, &fixture.component[11], sizeof(result)));
    PDXGKDDISETPOWERCOMPONENTFSTATE set = callbacks.DxgkDdiSetPowerComponentFState;
    CHECK(set(*adapter, 12, 0) == STATUS_INVALID_PARAMETER && set(*adapter, 1, 2) == STATUS_INVALID_PARAMETER);
    CHECK(set(*adapter, 2, 1) == STATUS_INVALID_PARAMETER && set(*adapter, 3, 0) == STATUS_INVALID_PARAMETER);
    CHECK(set(*adapter, 0, 0) == STATUS_SUCCESS && transitions == 0);
    transition_status = STATUS_IO_DEVICE_ERROR;
    stopInsideTransition=TRUE;
    CHECK(set(*adapter, 1, 0) == STATUS_INVALID_PARAMETER && transitions == 1);
    stopInsideTransition=FALSE;
    CHECK(nestedStop==STATUS_DEVICE_BUSY && set(*adapter,1,0)==STATUS_INVALID_DEVICE_STATE && transitions==1);
    CHECK(control(*adapter,&StoppedPower,NULL,0,NULL,0,NULL)==STATUS_SUCCESS);
    CHECK(control(*adapter,&PreparePower,NULL,0,NULL,0,NULL)==STATUS_SUCCESS);
    CHECK(control(*adapter,&StartedPower,NULL,0,NULL,0,NULL)==STATUS_SUCCESS);
    puts("PASS: reentrant STOPPED during F-state closes admission, no premature completion or second transition");
    transition_status = STATUS_SUCCESS;
    CHECK(set(*adapter, 1, 0) == STATUS_SUCCESS && transitions == 2);
    CHECK(set(*adapter, 1, 0) == STATUS_SUCCESS && transitions == 2);
    CHECK(set(*adapter, 3, 0) == STATUS_SUCCESS && set(*adapter, 1, 1) == STATUS_INVALID_PARAMETER);
    CHECK(set(*adapter, 3, 2) == STATUS_SUCCESS && set(*adapter, 1, 1) == STATUS_SUCCESS);
    CHECK(set(*adapter, 2, 0) == STATUS_SUCCESS && set(*adapter, 2, 1) == STATUS_SUCCESS);
    CHECK(set(*adapter, 2, 0) == STATUS_SUCCESS && set(*adapter, 2, 2) == STATUS_SUCCESS);
    CHECK(transitions == 9);
    puts("PASS: WDDM 12 power descriptors, 22 invalid profiles, PMCL identities and F0/F1/F2");
    return 0;
}

static VOID APIENTRY MockCxActive(HANDLE adapter, UINT index)
{
    PVOID duplicate = NULL;
    if (adapter != &mock_pdo || index != 1 || votes.active || hw.mapped_boot ||
        !bridge.transitioning || bridge.held || cx_active != cx_idle ||
        cx_provider.acquire(&bridge, ElishCxF0, &duplicate) != STATUS_INVALID_DEVICE_STATE)
        hw.bad_order = TRUE;
    ++cx_active;
    if (callbacks.DxgkDdiSetPowerComponentFState(power_adapter, index, 0) != STATUS_SUCCESS)
        hw.bad_order = TRUE;
    ++votes.active;
}

static VOID APIENTRY MockCxIdle(HANDLE adapter, UINT index)
{
    if (adapter != &mock_pdo || index != 1 || votes.active != 1 || hw.mapped_boot ||
        !bridge.transitioning || !bridge.held || mock_gmu_domain.active || power_state.domain.count ||
        cx_active != cx_idle + 1 ||
        cx_provider.release(&bridge, ElishCxF0, &bridge) != STATUS_INVALID_DEVICE_STATE)
        hw.bad_order = TRUE;
    ++cx_idle;
    if (callbacks.DxgkDdiSetPowerComponentFState(power_adapter, index, 1) != STATUS_SUCCESS)
        hw.bad_order = TRUE;
    --votes.active;
    ++votes.released;
}
static BOOLEAN use_windows_gmu;
static NTSTATUS APIENTRY BoardMap(HANDLE adapter, PHYSICAL_ADDRESS address, ULONG length,
                                  BOOLEAN io, BOOLEAN user, MEMORY_CACHING_TYPE cache, PVOID *result)
{
    NTSTATUS status = MockMapRegisters(adapter, address, length, io, user, cache, result);
    if (status == STATUS_SUCCESS && *result == &gmu_register_cookie)
        *result = stage_parent;
    if (status == STATUS_SUCCESS && *result == &gpu_register_cookie)
        *result = stage_gpu;
    return status;
}
static NTSTATUS APIENTRY BoardUnmap(HANDLE adapter, PVOID address)
{
    return MockUnmapRegisters(adapter, address == stage_parent ? &gmu_register_cookie :
                                      address == stage_gpu ? &gpu_register_cookie : address);
}
static ElishA650DmaOps stage_dma;
static NTSTATUS bind_result, unbind_result;
static BOOLEAN no_token, hide_ring;
static ElishDdrOwner test_ddr;
static ElishDdrOwner *active_ledger = &test_ddr;
static uint32_t rpmh_regs[2048];
static unsigned triggers;
static BOOLEAN delay_ack;
static BOOLEAN ledger_locked;
static int EnterLedger(void *ctx)
{
    if (ctx != &hw || ledger_locked) return -1;
    ledger_locked = TRUE;
    return 0;
}
static void LeaveLedger(void *ctx)
{
    if (ctx != &hw || !ledger_locked) hw.bad_order = TRUE;
    ledger_locked = FALSE;
}
static int ClaimSlot(void *ctx, uint64_t key, unsigned *slot)
{
    if (!ledger_locked || ctx != &hw || !key || votes.active != 3 || dma_step)
        hw.bad_order = TRUE;
    *slot = 0;
    return 0;
}
static unsigned irqClears, failClearRead;
static unsigned lateAcv, delayedCreates;
static int ReadSlot(void *ctx, unsigned offset, uint32_t *value)
{
    if (!ledger_locked || ctx != &hw || offset >= sizeof(rpmh_regs))
        return -1;
    if (offset == 4 && failClearRead && irqClears == failClearRead) {
        failClearRead = 0;
        return -1;
    }
    *value = rpmh_regs[offset / 4];
    return 0;
}
static void CompleteSlot(void)
{
    rpmh_regs[1] |= 1;
    for (unsigned j = 0; j < 3; ++j)
        rpmh_regs[(0x3c + 20 * j) / 4] = 0x10100;
}
static int WriteSlot(void *ctx, unsigned offset, uint32_t value)
{
    if (!ledger_locked || ctx != &hw || offset >= sizeof(rpmh_regs))
        return -1;
    if (offset == 8) {
        ++irqClears;
        rpmh_regs[1] &= ~value;
    } else
        rpmh_regs[offset / 4] = value;
    if (offset == 0x14 && value == 0x1010000) {
        ++triggers;
        if (!delay_ack) {
            CompleteSlot();
            if (lateAcv) rpmh_regs[(0x3c+40)/4] = 0x100;
        }
    }
    return 0;
}
static void SlotOrder(void *ctx) { (void)ctx; }
static void SlotDelay(void *ctx, unsigned us)
{
    if (lateAcv && us==10) {
        if (ctx!=&hw || !ledger_locked || dma_step || dma_create_calls!=delayedCreates ||
            !(rpmh_regs[1]&1) || !test_ddr.armed) hw.bad_order=TRUE;
        if (!--lateAcv) rpmh_regs[(0x3c+40)/4]=0x10100;
    }
}
static void FinishSlot(void *ctx, uint64_t key, unsigned slot)
{
    if (!ledger_locked || ctx != &hw || !key || slot)
        hw.bad_order = TRUE;
}

static ElishBoard *owner_board;
static unsigned gpuBindCalls, gpuUnbindCalls;
static NTSTATUS BindBootGpu(PVOID context, const DXGK_ADL *adl, uint64_t va, SIZE_T bytes, PVOID *token)
{
    ++gpuBindCalls;
    if (context != &hw || votes.active != 3 || (owner_board ? owner_board->stage : hw.stage) != A650_ENGINE_POWERED ||
        dma_step != 3 || adl != &boot_adl || adl->BasePageNumber * PAGE_SIZE == va ||
        va != MOCK_RING_VA || bytes != ELISH_BOOT_DMA_BYTES || mock_gmu_domain.active ||
        active_ledger->armed || active_ledger->clients[0].peak != 1171875000)
        hw.bad_order = TRUE;
    if (!no_token)
        *token = &boot_gpu;
    return bind_result;
}

static NTSTATUS UnbindBootGpu(PVOID context, const DXGK_ADL *adl, uint64_t va, PVOID token)
{
    ++gpuUnbindCalls;
    if (context != &hw || adl != &boot_adl || va != MOCK_RING_VA ||
        token != (no_token ? NULL : &boot_gpu) || dma_step != 3 || votes.active != 3 ||
        mock_gmu_domain.active || (owner_board ? owner_board->stage : hw.stage) != A650_ENGINE_SMMU)
        hw.bad_order = TRUE;
    return unbind_result;
}

static uint32_t *BoundRing(void *context)
{
    if (context != &hw || !boot_gpu.ready || hide_ring)
        return NULL;
    hardware_fence = boot_gpu.dma.fence_cpu;
    hardware_ring = boot_gpu.dma.ring_cpu;
    return hardware_ring;
}

static int PortStart(void *context, A650EngineStage stage, const A6xxProfile *profile,
                     const A650GmuFirmwarePlan *firmware)
{
    if (context != &hw || stage != hw.stage + 1 || profile->gpu_id != A6XX_GPU_A650 ||
        strcmp(profile->gmu_firmware, "qcom/a650_gmu.bin") != 0 ||
        strcmp(profile->sqe_firmware, "qcom/a650_sqe.fw") != 0)
        return -1;
    if (stage == A650_ENGINE_GMU) {
        if (!firmware || firmware->image != gmu_fixture || firmware->payload_count != 7)
            return -1;
    } else if (firmware) {
        return -1;
    }
    if (stage == hw.fail_start)
        return -1;
    if (use_windows_gmu && stage <= A650_ENGINE_GMU) {
        ElishBoardConfig config = {
            stage_ops, stage_dma, cx_provider.acquire ? cx_provider : power_provider,
            {&mock_pdo, &hw, BindBootGpu, UnbindBootGpu, &test_ddr, 1171875000},
            {&mock_gmu_domain, 5, 3, MockGmuMap, MockGmuSync, MockGmuUnmap, NULL},
            MOCK_RING_VA, MOCK_FENCE_VA, 0x60001000, 0x60005000
        };
        if (use_wdk)
            config.gmu = wdk_ops;
        int result = stage_ops.board_start(&board, stage, &config, firmware);
        if (result && board.stage == stage)
            hw.stage = stage;
        if (result)
            return result;
    }
    if (use_windows_gmu && (!power_state.ready || votes.active != 3))
        hw.bad_order = TRUE;
    if ((stage == A650_ENGINE_HFI && !hw.cm3_ready) ||
        (stage == A650_ENGINE_ZAP_LOADED && !hw.hfi_ack) ||
        (stage == A650_ENGINE_ZAP_AUTHENTICATED && !hw.zap_loaded) ||
        (stage == A650_ENGINE_SQE && !hw.zap_authenticated))
        hw.bad_order = TRUE;
    hw.stage = stage;
    hw.stage_delay = 0;
    ++hw.starts;
    if (stage == A650_ENGINE_SMMU)
        hw.mapped_boot = TRUE;
    if (stage == A650_ENGINE_ZAP_LOADED)
        hw.zap_loaded = TRUE;
    if (stage == A650_ENGINE_ZAP_AUTHENTICATED)
        hw.zap_authenticated = TRUE;
    if (stage == A650_ENGINE_SQE) {
        if (!hw.mapped_boot || hw.mask || hw.ring_lo != (uint32_t)(MOCK_RING_VA & UINT32_MAX) ||
            hw.ring_hi != (uint32_t)(MOCK_RING_VA >> 32) || hw.ring_control != 0x0800020c)
            hw.bad_order = TRUE;
        hw.rptr = hw.wptr = MOCK_BOOT_START;
        hw.boot_packets = hw.boot_publications = 0;
    }
    return 0;
}

static int PortWaitSqe(void *context, uint32_t timeout_ms)
{
    if (context != &hw || hw.stage != A650_ENGINE_SQE || timeout_ms != 100 || !hw.hfi_ack)
        return -1;
    ++hw.waits;
    return 0;
}

static int PortConfirmGx(void *context)
{
    if (hw.gpu_writes) {
        if (context != &hw || hw.stage < A650_ENGINE_ZAP_AUTHENTICATED || !hw.zap_authenticated)
            hw.bad_order = TRUE;
        ++hw.runtime_checks;
        return hw.deny_runtime ? -1 : 0;
    }
    if (context != &hw || hw.stage != A650_ENGINE_ZAP_AUTHENTICATED ||
        !hw.hfi_ack || !hw.zap_authenticated || hw.gpu_writes)
        hw.bad_order = TRUE;
    ++hw.gx_confirmations;
    return hw.gx_deny_at == hw.gx_confirmations ? -1 : 0;
}

static uint32_t PortReadGmu(void *context, A650GmuRegister reg)
{
    ULONG offset;
    if (context != &hw || hw.stage < A650_ENGINE_GMU ||
        ElishA650GmuOffset(&hardware_resources, reg, &offset) != STATUS_SUCCESS) {
        hw.bad_order = TRUE;
        return UINT32_MAX;
    }
    switch (offset) {
    case 0x14340:
        if (hw.gpu_writes) {
            if (hw.stage < A650_ENGINE_ZAP_AUTHENTICATED || hw.deny_runtime)
                hw.bad_order = TRUE;
            return hw.gx_status;
        }
        ++hw.gx_reads;
        if (hw.gx_reads != hw.gx_confirmations || hw.stage != A650_ENGINE_ZAP_AUTHENTICATED)
            hw.bad_order = TRUE;
        if (hw.gx_ready_us && hw.stage_delay >= hw.gx_ready_us)
            hw.gx_status = 0x20;
        hw.gx_ready = !(hw.gx_status & 0xc0);
        return hw.gx_status;
    case 0x24c30:
        if (hw.lose_before_irq && hw.boot_packets == 2)
            hw.deny_runtime = TRUE;
        return hw.cx_busy ? 1u << 23 : 0;
    case 0x24c4c: return hw.unreadable_fence ? UINT32_MAX : hw.dropped;
    case 0xafe0:
        return hw.legacy_marker ? 0x20010004u : 0x20010005u;
    case 0x14070:
        if (hw.stage_delay < 200 || hw.stage_delay < hw.cm3_ready_us || hw.fail_wait == A650_ENGINE_GMU)
            return 0;
        hw.cm3_ready = TRUE;
        return hw.legacy_marker ? 0xbabefaceu : 0x00200100u;
    case 0x14600:
        if (hw.fail_wait == A650_ENGINE_HFI)
            return UINT32_MAX;
        if (hw.stage_delay < 200)
            return 0;
        hw.hfi_ready = TRUE;
        return 0x41;
    }
    hw.bad_order = TRUE;
    return UINT32_MAX;
}

static void PortDelay(void *context, uint32_t delay)
{
    if (context != &hw || (delay != 100 && delay != 10))
        hw.bad_order = TRUE;
    hw.stage_delay += delay;
    hw.gmu_delay += delay;
    if (delay == 10 && hw.lose_on_retry)
        hw.deny_runtime = TRUE;
    if (delay == 10 && hw.rptr_ticks && !--hw.rptr_ticks)
        hw.rptr = hw.wptr;
    if (delay == 10 && hw.fault_on_retry) {
        A650RenderBackend *backend = hw.fault_on_retry;
        hw.fault_on_retry = NULL;
        hw.status |= A650_IRQ_CP_ERROR;
        const A650IrqResult expected = hw.fault_before_publish ? A650_IRQ_ACK : A650_IRQ_FAULT;
        if (backend->interrupt(backend->context, &hw.retry_fault_id) != expected)
            hw.bad_order = TRUE;
    }
}

static ULONG capture[2048], queues[ELISH_HFI_BYTES / sizeof(ULONG)];
static uint32_t packets[6][160];
static const unsigned positions[] = {0x3e0,0x80,0xbc,0xc0,0xc4,0xc8,0xcc};
static const unsigned sizes[] = {160,59,2,4,2,4};

static int TestCapturedQueueHeaders(const char *path)
{
    FILE *f = NULL;
    ULONG header[36];
    CHECK(fopen_s(&f, path, "rb") == 0 && f);
    CHECK(fread(header, sizeof(ULONG), 36, f) == 36 && fgetc(f)==EOF);
    CHECK(fclose(f)==0);
    ElishInitHfiQueues(queues, 0x60005000);
#ifdef ELISH_DUAL_HFI
    CHECK(queues[7]==0x60006000 && queues[19]==0x60007000);
    puts("PASS dual HFI: synthetic page offsets (q118 applies only to FWT4B)");
#else
    CHECK(queues[0]==0x20 && queues[1]==42 && queues[2]==6 &&
          queues[3]==12 && queues[4]==3 && queues[5]==3);
    for (ULONG i=0;i<3;i++) {
        /* Archive was taken after traffic. Only RPTR and WPTR have advanced. */
        CHECK(!memcmp(queues+6+i*12,header+i*12,10*sizeof(ULONG)));
        CHECK(!queues[16+i*12] && !queues[17+i*12]);
    }
    puts("PASS FWT4B: 30 queue fields match captured q118, six live cursors reset");
#endif
    return 0;
}

static int LoadHfiCapture(const char *path)
{
    FILE *f = NULL;
    CHECK(fopen_s(&f, path, "rb") == 0 && f);
    CHECK(fread(capture, sizeof(ULONG), 2048, f) == 2048);
    CHECK(fclose(f) == 0);
    for (unsigned i = 0; i < 6; ++i) {
        for (unsigned j = 0; j < sizes[i]; ++j)
            packets[i][j] = capture[(positions[i] + j) & 1023u];
        CHECK(packets[i][0] == capture[1024 + 0xac + i*4 + 1]);
    }
    return 0;
}

static int PortPrepareHfi(void *context, A650HfiPlan *plan)
{
    if (context != &hw || hw.stage != A650_ENGINE_HFI || !hw.hfi_ready)
        return -1;
    if (!hw.replay) {
        plan->profile = A650_HFI_PLATFORM_PREPARED;
        plan->first_sequence = 9;
        return 0;
    }
    ElishInitHfiQueues(queues, 0);
    queues[16] = queues[17] = positions[0];
    queues[28] = queues[29] = 0xac;
    plan->profile = A650_HFI_FWT4B;
    plan->first_sequence = 0x12c;
    for (unsigned i = 0; i < 6; ++i) {
        plan->packet[i] = packets[i];
        plan->words[i] = sizes[i];
    }
    if (hw.replay == 2) --plan->words[5];
    if (hw.replay == 3) plan->packet[5] = packets[3];
    if (hw.replay == 4) plan->profile = A650_HFI_UNSET;
    if (hw.replay == 5) plan->packet[5] = NULL;
    return 0;
}

static int PortSendHfi(void *context, const uint32_t *packet, size_t size)
{
    if (context != &hw || hw.stage != A650_ENGINE_HFI || !hw.hfi_ready || !packet)
        return -1;
    if (hw.replay) {
        const unsigned i = hw.sent;
        if (i >= 6 || hw.hfi_replies != i || size != sizes[i] || queues[17] != positions[i])
            return -1;
        if (hw.fail_at == i+1 && hw.fail_kind == 1)
            return -1;
        ULONG payload[160];
        memcpy(payload, packet, size * sizeof(ULONG));
        if (ElishWriteHfiCommand(queues, payload, (ULONG)size) || queues[17] != positions[i+1])
            return -1;
        for (unsigned j = 0; j < size; ++j) {
            const unsigned at = (positions[i]+j) & 1023u;
            if (queues[MOCK_CMD+at] != capture[at])
                return -1;
        }
        ++hw.sent;
        ULONG *reply = &queues[MOCK_ACK+queues[29]];
        memcpy(reply, &capture[1024+queues[29]], 4*sizeof(ULONG));
        if (hw.fail_at == hw.sent) {
            if (hw.fail_kind == 2) reply[2] = 1;
            if (hw.fail_kind == 3) reply[1] ^= 1u << 20;
            if (hw.fail_kind == 4) reply[0] ^= 1u;
        }
        queues[29] += 4;
    } else if (size != 1 || packet[0] != 0x0090010a)
        return -1;
    hw.hfi_command = packet[0];
    return 0;
}

static int PortReceiveHfi(void *context, uint32_t *words, size_t capacity, size_t *count)
{
    if (context != &hw || !hw.hfi_command || capacity < 3)
        return -1;
    if (hw.replay) {
        ULONG reply[4], length;
        if (capacity < 4 || ElishReadHfiResponse(queues, reply, 4, &length))
            return -1;
        *count = length;
        if (length) {
            memcpy(words, reply, length*sizeof(ULONG));
            ++hw.hfi_replies;
            hw.hfi_ack = hw.hfi_replies == 6 && !reply[2];
        }
        return 0;
    }
    if (hw.stage_delay - 200u < hw.ack_delay_us) {
        *count = 0;
        return 0;
    }
    ++hw.hfi_replies;
    words[0] = hw.legacy_ack_id ? 0x0001037e : 0x0041030a;
    words[1] = hw.hfi_command;
    words[2] = hw.nack ? 2 : 0;
    *count = hw.truncated_ack ? 2 : 3;
    if (hw.firmware_error) {
        words[0] = 0x00400364; /* request, ID 100, not an ACK */
    } else if (hw.wrong_size_echo) {
        words[1] = (hw.hfi_command & 0xfff00000u) | 0x20a;
    } else if (hw.stale_only) {
        words[1] ^= 0x00100000; /* stale ACK sequence */
    } else if (hw.hfi_replies == 1 && !hw.truncated_ack) {
        /* Retained QCDX Q1 entry (FWT4B), with its ring padding omitted.
           It acknowledges request 0x1350041e, not our HFI v2 START. */
        words[0] = 0x0091031e;
        words[1] = 0x1350041e;
        words[2] = 0;
    } else if (!hw.nack && !hw.truncated_ack) {
        hw.hfi_ack = TRUE;
    }
    return 0;
}

static int PortStop(void *context, A650EngineStage stage)
{
    if (context != &hw || stage != hw.stage || stage == A650_ENGINE_OFF || hw.mask)
        return -1;
    if (stage == hw.fail_stop)
        return -1;
    if (use_windows_gmu && stage <= A650_ENGINE_GMU && stage_ops.board_stop(&board, stage))
        return -1;
    if (use_windows_gmu && stage == A650_ENGINE_SMMU) {
        hardware_ring = NULL;
        hardware_fence = NULL;
    }
    if (use_windows_gmu && stage < A650_ENGINE_GMU && (power_state.domain.count || mock_gmu_domain.active))
        hw.bad_order = TRUE;
    ++hw.stops;
    hw.stage = (A650EngineStage)(stage - 1);
    if (stage == A650_ENGINE_ZAP_AUTHENTICATED)
        hw.zap_authenticated = FALSE;
    if (stage == A650_ENGINE_ZAP_LOADED)
        hw.zap_loaded = FALSE;
    if (stage == A650_ENGINE_HFI) {
        hw.hfi_command = 0;
        hw.hfi_ready = FALSE;
        hw.hfi_ack = FALSE;
    }
    if (stage == A650_ENGINE_GMU)
        hw.cm3_ready = FALSE;
    if (stage == A650_ENGINE_SMMU) {
        hw.mapped_boot = FALSE;
        RtlZeroMemory(simple_engine.mappings, sizeof(simple_engine.mappings));
    }
    return 0;
}

static int PortMap(void *context, const A650Map *map)
{
    if (context != &hw || !hw.mapped_boot || hw.stage != A650_ENGINE_SQE)
        return -1;
    ++hw.maps;
    return MockMap(&simple_engine, map);
}

static int PortUnmap(void *context, const A650Map *map, uint64_t dummy)
{
    if (context != &hw || !hw.mapped_boot || dummy != 0x200000)
        return -1;
    ++hw.unmaps;
    return MockUnmap(&simple_engine, map, dummy);
}

static volatile LONG *remove_on_rptr;
static uint32_t PortRead(void *context, uint32_t reg)
{
    ++hw.gpu_reads;
    if (hw.deny_runtime || (hw.gx_status & 0xc0))
        hw.bad_order = TRUE;
    if (context != &hw || hw.stage < A650_ENGINE_HFI)
        hw.bad_order = TRUE;
    switch (reg) {
    case 0x0038: return hw.unreadable_mask ? UINT32_MAX : hw.mask;
    case 0x0201: return hw.status;
    case 0x0210: return 0;
    case 0x0806:
        ++hw.rptr_reads;
        if (remove_on_rptr) InterlockedOr(remove_on_rptr,(LONG)0x80000000u);
        return hw.rptr;
    case 0x0807: return hw.wptr;
    default: hw.bad_order = TRUE; return 0;
    }
}

static void PortWrite(void *context, uint32_t reg, uint32_t value)
{
    ++hw.gpu_writes;
    if (!hw.gx_ready || hw.deny_runtime || (hw.gx_status & 0xc0))
        hw.bad_order = TRUE;
    if (context != &hw || hw.stage < A650_ENGINE_HFI)
        hw.bad_order = TRUE;
    switch (reg) {
    case 0x0037: hw.ack = value; hw.status &= ~value; break;
    case 0x0038:
        if (!(value ? hw.drop_arm : hw.drop_disarm)) hw.mask = value;
        break;
    case 0x0800: hw.ring_lo = value; break;
    case 0x0801: hw.ring_hi = value; break;
    case 0x0802: hw.ring_control = value; break;
    case 0x0807:
        ++hw.wptr_attempts;
        hw.dropped = hw.drop_writes != 0;
        if (hw.dropped) {
            --hw.drop_writes;
            if (hw.lose_mask_on_drop) hw.mask = 0;
            break;
        }
        if (hw.boot_packets < 2) {
            const uint32_t start = hw.wptr;
            const uint32_t expected_header = hw.boot_packets ? 0x70e60001u : 0x70c80008u;
            const uint32_t expected_end = start + (hw.boot_packets ? 2u : 9u);
            if (hw.boot_publications != hw.boot_packets + 1 || hw.stage != A650_ENGINE_SQE ||
                !hw.zap_authenticated || !hw.waits || hw.mask ||
                hardware_ring[start] != expected_header || value != expected_end)
                hw.bad_order = TRUE;
            ++hw.boot_packets;
            hw.wptr = value;
            if (hw.stall_boot_packet != hw.boot_packets)
                hw.rptr = value;
            break;
        }
        if (!hw.publish || hw.publish != hw.doorbells + 1 || hw.stage != A650_ENGINE_SQE)
            hw.bad_order = TRUE;
        hw.before_wptr = hw.wptr;
        hw.wptr = value;
        ++hw.doorbells;
        if (hw.inline_irq_adapter) {
            hw.rptr = value;
            *hardware_fence = hardware_ring[(hw.before_wptr + 8) % A650_HW_RING_WORDS];
            hw.status |= hw.inline_status;
            if (!callbacks.DxgkDdiInterruptRoutine(hw.inline_irq_adapter, 0))
                hw.bad_order = TRUE;
        }
        break;
    default: hw.bad_order = TRUE; break;
    }
}

static int PortClearFence(void *context)
{
    if (context != &hw || !hw.mapped_boot)
        return -1;
    *hardware_fence = 0;
    return 0;
}

static uint32_t PortReadFence(void *context)
{
    if (context != &hw || !hw.mapped_boot)
        hw.bad_order = TRUE;
    return *hardware_fence;
}

static int PortPublishRing(void *context)
{
    if (context != &hw || !hw.mapped_boot || hw.reject_publish)
        return -1;
    if (hw.boot_packets < 2)
        ++hw.boot_publications;
    else {
        ++hw.publish;
        if (hw.lose_mask_on_publish) hw.mask = 0;
        if (hw.lose_on_publish)
            hw.deny_runtime = TRUE;
    }
    return 0;
}

static BOOLEAN ambiguous_sync;
static NTSTATUS APIENTRY MockSyncIrq(HANDLE device, PKSYNCHRONIZE_ROUTINE routine,
                                    PVOID context, ULONG message, PBOOLEAN done)
{
    if (device != &mock_pdo || message)
        return STATUS_INVALID_PARAMETER;
    ++hw.syncs;
    if (hw.fail_sync)
        return STATUS_IO_DEVICE_ERROR;
    *done = routine(context);
    return ambiguous_sync ? STATUS_TIMEOUT : STATUS_SUCCESS;
}

static VOID APIENTRY MockNotifyIrq(HANDLE device, const DXGKARGCB_NOTIFY_INTERRUPT_DATA *data)
{
    if (device != &mock_pdo)
        hw.bad_order = TRUE;
    ++hw.notifications;
    hw.last_type = data->InterruptType;
    if (data->InterruptType == DXGK_INTERRUPT_DMA_COMPLETED)
        hw.last_id = data->DmaCompleted.SubmissionFenceId;
    else if (data->InterruptType == DXGK_INTERRUPT_DMA_FAULTED && data->DmaFaulted.Status == STATUS_IO_DEVICE_ERROR)
        hw.last_id = data->DmaFaulted.FaultedFenceId;
    else
        hw.bad_order = TRUE;
}

static BOOLEAN APIENTRY MockQueueDpc(HANDLE device)
{
    if (device != &mock_pdo)
        hw.bad_order = TRUE;
    ++hw.queued_dpcs;
    return TRUE;
}

static VOID APIENTRY MockNotifyDpc(HANDLE device)
{
    if (device != &mock_pdo)
        hw.bad_order = TRUE;
    ++hw.notified_dpcs;
}

static uint32_t HardwareWord(unsigned index)
{
    return hardware_ring[(hw.before_wptr + index) % A650_HW_RING_WORDS];
}

static int TestHfiReplay(const A650HardwarePort *port)
{
    A650Engine engine = {0};
    A650RenderBackend ops = {0};
    for (unsigned mode = 2; mode <= 5; ++mode) {
        RtlZeroMemory(&hw, sizeof(hw));
        hw.replay = mode;
        CHECK(a650_engine_open(&engine, port, &ops) == A650_START_HFI_PROTOCOL);
        CHECK(!hw.sent && hw.starts == 4 && hw.stops == 4 && !ops.kick);
    }
    for (unsigned stage = 1; stage <= 6; ++stage) {
        for (unsigned kind = 1; kind <= 4; ++kind) {
            RtlZeroMemory(&hw, sizeof(hw));
            hw.replay = 1;
            hw.fail_at = stage;
            hw.fail_kind = kind;
            CHECK(a650_engine_open(&engine, port, &ops) ==
                  (kind == 3 ? A650_START_HFI_ACK_TIMEOUT : A650_START_HFI_PROTOCOL));
            CHECK(hw.sent == stage - (kind == 1 ? 1u : 0u) && hw.hfi_replies == hw.sent);
            CHECK(hw.starts == 4 && hw.stops == 4 && hw.stage == A650_ENGINE_OFF &&
                  !hw.mapped_boot && !hw.ring_control && !hw.boot_packets && !hw.bad_order && !ops.kick);
        }
    }
    RtlZeroMemory(&hw, sizeof(hw));
    hw.replay = 1;
    CHECK(a650_engine_open(&engine, port, &ops) == A650_START_OK);
    CHECK(hw.sent == 6 && hw.hfi_replies == 6 && hw.hfi_ack && !hw.bad_order &&
          hw.boot_packets == 2 && hw.stage == A650_ENGINE_SQE);
    CHECK(ops.close(ops.context) == 0 && hw.stops == 7 && !hw.mapped_boot);
    RtlZeroMemory(&hw, sizeof(hw));
    puts("PASS: FWT4B 6 real packets and ACKs, 4 invalid plans, 24 per-stage failures, rollback and retry");
    return 0;
}

static int TestGmuHandshake(const A650HardwarePort *port)
{
    A650Engine hw_engine = {0};
    A650RenderBackend ops = {0};
    A650HardwarePort truncated = *port;
    --truncated.gmu_image_bytes;
    CHECK(a650_engine_open(&hw_engine, &truncated, &ops) == A650_START_GMU_FIRMWARE);
    CHECK(!hw.starts && !hw.stops && hw.stage == A650_ENGINE_OFF && !ops.kick);
    puts("PASS: malformed GMU firmware stops before the power callback");

    hw.fail_start = A650_ENGINE_POWERED;
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_POWER);
    CHECK(!hw.starts && !hw.stops && !ops.kick);
    hw.fail_start = A650_ENGINE_SMMU;
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_SMMU);
    CHECK(hw.starts == 1 && hw.stops == 1 && hw.stage == A650_ENGINE_OFF && !hw.mapped_boot);
    RtlZeroMemory(&hw, sizeof(hw));
    hw.fail_wait = A650_ENGINE_GMU;
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_CM3_TIMEOUT);
    CHECK(hw.stage == A650_ENGINE_OFF && hw.starts == 3 && hw.stops == 3 &&
          hw.gmu_delay == 100000 && !hw.hfi_replies && !hw.ring_control && !ops.kick);

    RtlZeroMemory(&hw, sizeof(hw));
    hw.stale_only = TRUE;
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_HFI_ACK_TIMEOUT);
    CHECK(hw.stage == A650_ENGINE_OFF && hw.starts == 4 && hw.stops == 4 &&
          hw.gmu_delay == 1000400 && hw.hfi_replies == 10001 && !hw.ring_control && !ops.kick);

    RtlZeroMemory(&hw, sizeof(hw));
    hw.wrong_size_echo = TRUE;
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_HFI_ACK_TIMEOUT);
    CHECK(!hw.hfi_ack && !hw.ring_control && hw.stops == 4);
    RtlZeroMemory(&hw, sizeof(hw));
    hw.firmware_error = TRUE;
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_HFI_PROTOCOL);
    CHECK(!hw.hfi_ack && hw.hfi_replies == 1 && hw.stops == 4);
    RtlZeroMemory(&hw, sizeof(hw));
    hw.nack = TRUE;
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_HFI_PROTOCOL);
    CHECK(hw.stage == A650_ENGINE_OFF && hw.starts == 4 && hw.stops == 4 &&
          hw.hfi_replies == 2 && !hw.ring_control && !ops.kick);

    RtlZeroMemory(&hw, sizeof(hw));
    hw.truncated_ack = TRUE;
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_HFI_PROTOCOL);
    CHECK(hw.stage == A650_ENGINE_OFF && hw.starts == 4 && hw.stops == 4 &&
          hw.hfi_replies == 1 && !hw.ring_control && !ops.kick);

    RtlZeroMemory(&hw, sizeof(hw));
    hw.fail_start = A650_ENGINE_ZAP_LOADED;
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_ZAP_LOAD);
    CHECK(hw.stage == A650_ENGINE_OFF && hw.starts == 4 && hw.stops == 4 &&
          !hw.zap_loaded && !hw.mapped_boot && !hw.waits && !hw.ring_control && !ops.kick);

    RtlZeroMemory(&hw, sizeof(hw));
    hw.fail_start = A650_ENGINE_ZAP_AUTHENTICATED;
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_ZAP_AUTH);
    CHECK(hw.stage == A650_ENGINE_OFF && hw.starts == 5 && hw.stops == 5 &&
          !hw.zap_loaded && !hw.zap_authenticated && !hw.mapped_boot && !hw.waits &&
          !hw.ring_control && !ops.kick && !hw.bad_order);

    RtlZeroMemory(&hw, sizeof(hw));
    hw.gx_status = 0xc0;
    A650EngineStartResult gx_result = a650_engine_open(&hw_engine, port, &ops);
    printf("GX_OFF result=%d reads=%u gpu_writes=%u boots=%u\n",
           (int)gx_result, hw.gx_reads, hw.gpu_writes, hw.boot_packets);
    CHECK(gx_result == A650_START_GX_TIMEOUT && hw.gx_reads == 101 && !hw.gpu_writes &&
          !ops.kick && hw.starts == 6 && hw.stops == 6 && !hw.mapped_boot && !hw.bad_order);
    for (unsigned i = 0; i < 5; ++i) {
        RtlZeroMemory(&hw, sizeof(hw));
        hw.gx_status = i == 0 ? 0x40 : i == 1 ? 0x80 : i == 2 ? UINT32_MAX : i == 3 ? 0 : 0xc0;
        hw.gx_deny_at = i == 3 ? 1 : i == 4 ? 2 : 0;
        const A650EngineStartResult expected = i < 2 ? A650_START_GX_TIMEOUT :
            i == 2 ? A650_START_GX_UNREADABLE : A650_START_GX_OWNERSHIP;
        CHECK(a650_engine_open(&hw_engine, port, &ops) == expected);
        CHECK(hw.gx_reads == (i < 2 ? 101u : i == 3 ? 0u : 1u));
        CHECK(hw.stage == A650_ENGINE_OFF && hw.stops == 6 && !hw.zap_loaded && !hw.mapped_boot &&
              !hw.gpu_writes && !hw.boot_packets && !hw.bad_order && !ops.kick);
    }
    RtlZeroMemory(&hw, sizeof(hw));
    hw.gx_status = 0xc0;
    hw.gx_ready_us = 10000;
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_OK);
    CHECK(hw.gx_reads == 101 && hw.gx_confirmations == 101 && hw.gx_ready &&
          hw.boot_packets == 2 && !hw.bad_order);
    CHECK(ops.close(ops.context) == 0 && hw.stops == 7 && !hw.bad_order);
    RtlZeroMemory(&ops, sizeof(ops));
    puts("PASS: GX power/clock off, unreadable status, missing/lost hold block all GPU writes; ready at deadline");
    RtlZeroMemory(&hw, sizeof(hw));
    hw.stall_boot_packet = 1;
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_CP_INIT);
    CHECK(hw.stage == A650_ENGINE_OFF && hw.stage_delay == 100000 && hw.boot_packets == 1 &&
          hw.stops == 7 && !hw.mapped_boot && !ops.kick && !hw.bad_order);

    RtlZeroMemory(&hw, sizeof(hw));
    hw.stall_boot_packet = 2;
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_CP_SECURE_EXIT);
    CHECK(hw.stage == A650_ENGINE_OFF && hw.stage_delay == 100000 && hw.boot_packets == 2 &&
          hw.stops == 7 && !hw.mapped_boot && !ops.kick && !hw.bad_order);

    RtlZeroMemory(&hw, sizeof(hw));
    hw.cx_busy = TRUE;
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_CP_INIT);
    CHECK(hw.rptr == hw.wptr && hw.stage_delay == 100000 && hw.boot_packets == 1 && hw.stops == 7);
    RtlZeroMemory(&hw, sizeof(hw));
    hw.drop_writes = 300;
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_CP_INIT);
    CHECK(hw.wptr_attempts == 201 && hw.stage_delay == 2000 && !hw.boot_packets && hw.stops == 7);
    RtlZeroMemory(&hw, sizeof(hw));
    hw.unreadable_fence = TRUE;
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_CP_INIT);
    CHECK(hw.wptr_attempts == 1 && hw.stops == 7);
    RtlZeroMemory(&hw, sizeof(hw));
    puts("PASS: GMU busy despite RPTR==WPTR, dropped and unreadable WPTR status block startup");
    volatile LONG closedAtBoot=0;
    remove_on_rptr=&closedAtBoot;
    CHECK(a650_engine_open_guarded(&hw_engine,port,&ops,&closedAtBoot)==A650_START_CP_INIT);
    remove_on_rptr=NULL;
    CHECK(closedAtBoot<0 && !hw.boot_publications && !hw.boot_packets && !hw.wptr_attempts && hw.stops==7);
    puts("PASS: surprise at startup RPTR blocks ME_INIT and both doorbells");
    RtlZeroMemory(&hw,sizeof(hw));
    hw.legacy_marker = TRUE;
    hw.legacy_ack_id = TRUE;
    hw.cm3_ready_us = 100000;
    hw.ack_delay_us = 999900; /* stale reply, then correct ACK right at the deadline */
    CHECK(a650_engine_open(&hw_engine, port, &ops) == 0);
    CHECK(hw.gmu_delay == 1100200);
    CHECK(hw.stage == A650_ENGINE_SQE && hw.starts == 7 && hw.hfi_replies == 2 &&
          hw.cm3_ready && hw.hfi_ack && hw.zap_authenticated && hw.boot_packets == 2 &&
          hw.rptr == MOCK_WRAP_START && hw.wptr == MOCK_WRAP_START && !hw.bad_order);
    static const uint32_t startup[] = {0x70c80008u, 0x2fu, 3u, 0x20000000u, 0u, 0u, 0u, 0u, 0u, 0x70e60001u, 0u};
    CHECK(memcmp(&hardware_ring[MOCK_BOOT_START], startup, sizeof(startup)) == 0);
    uint32_t packet[] = {0x70bf8003, 0, 1, 6};
    A6xxRing retry_ring = {0};
    retry_ring.words = packet;
    retry_ring.capacity = retry_ring.used_words = 4;
    volatile LONG ring_gate=0;
    hw_engine.ring_users=&ring_gate;
    static uint32_t saved_ring[A650_HW_RING_WORDS];
    memcpy(saved_ring,hardware_ring,sizeof(saved_ring));
    unsigned before=hw.wptr_attempts;
    remove_on_rptr=&ring_gate;
    ops.enable_irq(ops.context);
    CHECK(ops.kick(ops.context,&retry_ring,1,70)!=0);
    remove_on_rptr=NULL;
    CHECK(ring_gate<0 && !memcmp(saved_ring,hardware_ring,sizeof(saved_ring)) &&
          before==hw.wptr_attempts && !hw_engine.pending_sequence);
    hw_engine.ring_users=NULL;
    puts("PASS: surprise at RPTR leaves cached DMA ring, fence event and WPTR unchanged");
    hw.drop_writes = 1;
    hw.fault_on_retry = &ops;
    CHECK(ops.kick(ops.context, &retry_ring, 1, 71) == 0);
    uint64_t observed = 0;
    CHECK(hw.retry_fault_id == 71 && !hw.mask && !hw.doorbells && !hw.bad_order);
    CHECK(hw.wptr_attempts == 3 && ops.completed(ops.context, &observed) != 0);
    puts("PASS: CP fault inside dropped-WPTR retry delay prevents a second user doorbell");
    CHECK(ops.close(ops.context) == 0 && hw.stops == 7 && !hw.zap_loaded &&
          !hw.zap_authenticated && !hw.mapped_boot);
    RtlZeroMemory(&hw, sizeof(hw));
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_OK);
    ops.enable_irq(ops.context);
    CHECK(ops.kick(ops.context, &retry_ring, 1, 93) == 0);
    uint32_t report = 0;
    hw.status = A650_IRQ_CACHE_FLUSH_TS;
    CHECK(ops.interrupt(ops.context, &report) == A650_IRQ_DEFERRED && !report);
    *hardware_fence = 1;
    hw.status = UINT32_MAX;
    CHECK(ops.retry_interrupt(ops.context, &report) == A650_IRQ_DEFERRED && !report &&
          hw.status == UINT32_MAX && hw.mask);
    hw.status = A650_IRQ_CP_ERROR | 0x80;
    CHECK(ops.retry_interrupt(ops.context, &report) == A650_IRQ_FAULT && report == 93 &&
          hw.status == 0x80 && !hw.mask && !hw_engine.completed_sequence);
    CHECK(ops.retry_interrupt(ops.context, &report) == A650_IRQ_NONE);
    CHECK(ops.close(ops.context) == 0 && hw.stops == 7 && !hw.bad_order);
    RtlZeroMemory(&hw, sizeof(hw));
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_OK);
    CHECK(ops.enable_irq(ops.context) == 0);
    CHECK(ops.kick(ops.context, &retry_ring, 1, 94) == 0);
    hw.status = A650_IRQ_CACHE_FLUSH_TS;
    CHECK(ops.interrupt(ops.context, &report) == A650_IRQ_DEFERRED);
    CHECK(ops.close(ops.context) == 0 && !hw_engine.deferred_sequence && !hw.bad_order);
    CHECK(ops.retry_interrupt(ops.context, &report) == A650_IRQ_NONE);
    RtlZeroMemory(&hw, sizeof(hw));
    puts("PASS: deferred fence blocked on unreadable status, CP fault wins, close drops deferred state");
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_OK);
    CHECK(ops.enable_irq(ops.context) == 0);
    CHECK(ops.kick(ops.context, &retry_ring, 1, 95) == 0);
    *hardware_fence = 1;
    hw.status = UINT32_MAX;
    const unsigned pre_irq_writes = hw.gpu_writes;
    report = 0;
    CHECK(ops.interrupt(ops.context, &report) == A650_IRQ_NONE && !report);
    CHECK(hw.status == UINT32_MAX && hw.gpu_writes == pre_irq_writes && hw.mask &&
          !hw_engine.faulted && hw_engine.pending_sequence == 1 && !hw_engine.completed_sequence);
    hw.status = A650_IRQ_CACHE_FLUSH_TS;
    CHECK(ops.interrupt(ops.context, &report) == A650_IRQ_COMPLETE && report == 95);
    CHECK(ops.close(ops.context) == 0 && !hw.bad_order);
    puts("PASS: all-ones IRQ read does not claim, clear, fault or retire; next valid timestamp retires");
    for (unsigned loss = 0; loss < 5; ++loss) {
        RtlZeroMemory(&hw, sizeof(hw));
        CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_OK);
        if (loss) CHECK(ops.enable_irq(ops.context) == 0);
        const unsigned initial = hw.wptr_attempts;
        if (loss == 1) hw.lose_mask_on_publish = TRUE;
        if (loss == 2) hw.mask = A650_IRQ_CACHE_FLUSH_TS;
        if (loss == 3) hw.unreadable_mask = TRUE;
        if (loss == 4) {
            hw.drop_writes = 1;
            hw.lose_mask_on_drop = TRUE;
        }
        const int sent = ops.kick(ops.context, &retry_ring, 1, 98);
        CHECK(hw_engine.faulted && hw.mapped_boot && !hw.doorbells && !hw_engine.completed_sequence);
        if (loss == 4) {
            CHECK(!sent && hw.wptr_attempts == initial + 1 && hw_engine.pending_sequence == 1 &&
                  hw_engine.pending_id == 98 && hw_engine.unconfirmed_sequence == 1);
        } else {
            CHECK(sent < 0 && hw.wptr_attempts == initial && !hw_engine.pending_sequence &&
                  !hw_engine.pending_id && hw_engine.write_index == hw.wptr);
        }
        CHECK(ops.completed(ops.context, &observed) != 0);
        hw.unreadable_mask = FALSE;
        CHECK(ops.close(ops.context) == 0 && !hw.mapped_boot && hw.stops == 7 && !hw.bad_order);
    }
    puts("PASS: IRQ mask missing, lost at publish, partial or unreadable blocks WPTR; mask loss after drop retains pending DMA");
    for (unsigned scenario = 0; scenario < 7; ++scenario) {
        RtlZeroMemory(&hw, sizeof(hw));
        CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_OK);
        CHECK(ops.enable_irq(ops.context) == 0);
        const unsigned writes = hw.gpu_writes, reads = hw.gpu_reads;
        if (scenario == 0) hw.deny_runtime = TRUE;
        if (scenario == 1) hw.gx_status = 0x40;
        if (scenario == 2) hw.gx_status = 0x80;
        if (scenario == 3) hw.gx_status = UINT32_MAX;
        if (scenario == 4) hw.lose_on_publish = TRUE;
        if (scenario == 5) {
            hw.drop_writes = 1;
            hw.lose_on_retry = TRUE;
        }
        const int sent = ops.kick(ops.context, &retry_ring, 1, 96);
        if (scenario < 5) {
            CHECK(sent < 0 && !hw_engine.pending_sequence && !hw.doorbells &&
                  hw.gpu_writes == writes && hw.gpu_reads == reads + (scenario == 4));
        } else {
            CHECK(!sent && hw_engine.pending_sequence == 1 && hw.wptr_attempts == 3);
            if (scenario == 5)
                CHECK(!hw.doorbells && hw_engine.unconfirmed_sequence == 1);
            else {
                CHECK(hw.doorbells == 1);
                hw.status = A650_IRQ_CACHE_FLUSH_TS;
                *hardware_fence = 0;
                CHECK(ops.interrupt(ops.context, &report) == A650_IRQ_DEFERRED);
                hw.deny_runtime = TRUE;
                *hardware_fence = 1;
                CHECK(ops.retry_interrupt(ops.context, &report) == A650_IRQ_NONE);
            }
        }
        const unsigned frozen_writes = hw.gpu_writes, frozen_reads = hw.gpu_reads;
        CHECK(ops.interrupt(ops.context, &report) == A650_IRQ_NONE);
        ops.disable_irq(ops.context);
        CHECK(ops.completed(ops.context, &observed) != 0 && !hw_engine.completed_sequence);
        CHECK(ops.close(ops.context) != 0 && hw.mapped_boot && hw.stage == A650_ENGINE_SQE &&
              hw.gpu_writes == frozen_writes && hw.gpu_reads == frozen_reads && !hw.stops && !hw.bad_order);
        hw.gx_status = 0;
        hw.deny_runtime = FALSE;
        CHECK(ops.enable_irq(ops.context) != 0 && ops.kick(ops.context, &retry_ring, 2, 97) < 0);
        CHECK(ops.close(ops.context) == 0 && !hw.mapped_boot && hw.stops == 7 && !hw.bad_order);
    }
    puts("PASS: 7 GX losses at submit, publication, WPTR retry or deferred IRQ retain DMA until quiescence");
    RtlZeroMemory(&hw, sizeof(hw));
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_OK);
    hw.fail_stop = A650_ENGINE_SQE;
    CHECK(ops.close(ops.context) != 0 && !hw_engine.ring_programmed && !hw.stops);
    hw.fail_stop = A650_ENGINE_OFF;
    hw.deny_runtime = TRUE;
    CHECK(ops.close(ops.context) != 0 && hw.stage == A650_ENGINE_SQE && hw.mapped_boot && !hw.stops);
    hw.deny_runtime = FALSE;
    CHECK(!ops.close(ops.context) && hw.stops == 7 && !hw.mapped_boot && !hw.bad_order);
    puts("PASS: retry after SQE stop failure checks GX even when interrupts already masked");
    RtlZeroMemory(&hw, sizeof(hw));
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_OK);
    A650RenderQueue idle = {0};
    CHECK(a650_render_open(&idle, &ops) == A650_RENDER_OK);
    ops.enable_irq(ops.context);
    hw.status = A650_IRQ_CP_ERROR;
    report = 0;
    CHECK(ops.interrupt(ops.context, &report) == A650_IRQ_ACK && !report && !hw.mask);
    uint32_t idle_id = 55;
    A650RenderResult idle_status = a650_render_poll(&idle, &idle_id);
    printf("IDLE_CP faulted=%ld poll=%d output=%u\n", hw_engine.faulted, (int)idle_status, idle_id);
    CHECK(idle_status == A650_RENDER_BACKEND_ERROR && idle_id == 55);
    CHECK(a650_render_close(&idle) == A650_RENDER_OK);
    RtlZeroMemory(&hw, sizeof(hw));
    CHECK(a650_engine_open(&hw_engine, port, &ops) == A650_START_OK);
    ops.enable_irq(ops.context);
    hw.rptr = hw.before_wptr;
    CHECK(hw.rptr != hw.wptr);
    hw.rptr_ticks = 1;
    hw.fault_before_publish = TRUE;
    hw.fault_on_retry = &ops;
    CHECK(ops.kick(ops.context, &retry_ring, 1, 95) != 0);
    CHECK(hw.rptr == hw.wptr && !hw.mask && !hw.publish && !hw.doorbells && !hw.retry_fault_id &&
          hw_engine.faulted && !hw_engine.pending_sequence && !hw.bad_order);
    CHECK(ops.close(ops.context) == 0 && hw.stops == 7);
    RtlZeroMemory(&hw, sizeof(hw));
    puts("PASS: idle CP error fails poll; CP fault during RPTR catch-up blocks publication");
    puts("PASS: CM3 100 ms, HFI queue 10 ms, START ACK 1000 ms; stale/malformed/NACK and rollback");
    puts("PASS: ZAP load and authentication failures preserve the CP ring and unwind the platform stages");
    puts("PASS: CP ME_INIT and authenticated secure exit packets drain in order or roll back on timeout");
    return 0;
}

static NTSTATUS claim_status, release_status;
static unsigned claims, drops;
static NTSTATUS ClaimBoard(ElishBoardPort *p)
{
    ++claims;
    if (!p->attempted || p->irq.vector != 0x95 || votes.active || dma_step)
        hw.bad_order = TRUE;
    return claim_status;
}
static NTSTATUS ReleaseBoard(ElishBoardPort *p)
{
    ++drops;
    if (p->board.stage != A650_ENGINE_OFF || votes.active || dma_step || live_mdls || live_iovas)
        hw.bad_order = TRUE;
    return release_status;
}

#include "mock_platform_owner.h"
static int TestNativePort(const A650HardwarePort *template_port, DXGKRNL_INTERFACE *dxgk)
{
    ElishA650DriverFirmware firmware = {0};
    A650HardwarePort port = {0};
    DXGK_DEVICE_INFO info = {0};
    MockResourceList resources;
    MockGpu0Resources(&resources);
    info.PhysicalDeviceObject = &mock_pdo;
    info.TranslatedResourceList = &resources.header;
    native_fixture.pdo = &mock_pdo;
    native_fixture.late = *template_port;
    native_fixture.late.prepare_sqe = SimHalt;
    native_fixture.claim = ClaimBoard;
    native_fixture.release = ReleaseBoard;
    native_fixture.supplied.power = power_provider;
    native_fixture.supplied.gpu = (ElishGpuBinding){&mock_pdo, &hw, BindBootGpu, UnbindBootGpu, &test_ddr, 1171875000};
    native_fixture.supplied.gmu = wdk_ops;
    native_fixture.supplied.hfi = 0x60001000;
    native_fixture.supplied.log = 0x60005000;
    native_fixture.supplied.ring_va = MOCK_RING_VA;
    native_fixture.supplied.fence_va = MOCK_FENCE_VA + 4;
    native_test_image = gmu_fixture;
    native_test_bytes = (ULONG)gmu_fixture_bytes;
    CHECK(!test_profile && qrefs == 1);
    CHECK(RealAcquireA650Port(NULL, &info, ((ElishRenderAdapter *)power_adapter)->runtime, dxgk, &port, &firmware) == STATUS_DEVICE_CONFIGURATION_ERROR);
    CHECK(!port.start && !mock_fw_live && !claims);
    native_fixture.supplied.fence_va = MOCK_FENCE_VA;
    CHECK(RealAcquireA650Port(NULL, &info, ((ElishRenderAdapter *)power_adapter)->runtime, dxgk, &port, &firmware) == STATUS_INVALID_IMAGE_FORMAT);
    CHECK(!native_fixture.firmware && !mock_fw_live && !claims);
    native_test_sqe = sqe_fixture;
    CHECK(RealAcquireA650Port(NULL, &info, ((ElishRenderAdapter *)power_adapter)->runtime, dxgk, &port, &firmware) == STATUS_SUCCESS && port.context == &native_fixture);
    A650GmuFirmwarePlan plan;
    CHECK(a650_engine_validate_port(&port, &plan) == A650_START_OK);
    claim_status = STATUS_TIMEOUT;
    release_status = STATUS_PENDING;
    A650Engine e = {0};
    A650RenderBackend be = {0};
    CHECK(a650_engine_open(&e, &port, &be) == A650_START_POWER && e.stage == A650_ENGINE_POWERED);
    CHECK(native_fixture.attempted && claims == 1 && drops == 1 && !votes.active && !dma_step && !hw.bad_order);
    release_status = claim_status = STATUS_SUCCESS;
    CHECK(!a650_engine_close(&e) && !native_fixture.attempted && drops == 2);
    CHECK(!native_fixture.firmware && port.start(&native_fixture, A650_ENGINE_POWERED, NULL, NULL) != 0 && claims == 1);
    ElishReleaseDriverFirmware(&firmware);
    CHECK(RealAcquireA650Port(NULL, &info, ((ElishRenderAdapter *)power_adapter)->runtime, dxgk, &port, &firmware) == STATUS_SUCCESS);
    CHECK(native_fixture.firmware == &firmware && native_fixture.firmware->sqe_image == sqe_fixture);
    CHECK(a650_engine_validate_port(&port, &plan) == A650_START_OK);
    puts("PASS: missing SQE refused, stale port blocked, new firmware owner acquired");
    mock_gmu_domain.cm3_reset = &stage_parent[0x1e000 / 4];
    CHECK(!port.start(&native_fixture, A650_ENGINE_POWERED, NULL, NULL) && votes.active == 3);
    hw.stage = A650_ENGINE_POWERED;
    CHECK(!port.start(&native_fixture, A650_ENGINE_SMMU, NULL, NULL));
    CHECK(port.bound_ring(&native_fixture) && port.bound_ring(&native_fixture) == native_fixture.board.gpu.dma.ring_cpu);
    hw.stage = A650_ENGINE_SMMU;
    CHECK(!port.start(&native_fixture, A650_ENGINE_GMU, NULL, &plan) && live_iovas == 6);
    CHECK(!port.start(&native_fixture, A650_ENGINE_HFI, NULL, NULL));
    const uint32_t packet[] = {0x0010020a, 0};
    CHECK(!port.send_hfi(&native_fixture, packet, 2) && gmu_hfi[MOCK_CMD] == packet[0] && stage_parent[0x1e650/4] == 1);
    uint32_t response[4];
    size_t count = 1;
    CHECK(!port.receive_hfi(&native_fixture, response, 4, &count) && !count);
    *native_fixture.board.gpu.dma.fence_cpu = 19;
    CHECK(port.read_fence(&native_fixture) == 19 && !port.clear_fence(&native_fixture) && !port.read_fence(&native_fixture) && !port.publish_ring(&native_fixture));
    /* Snapshot an active port. Poison it as on surprise, then make sure
       neither registers nor the provider are reachable through old ops. */
    static ElishBoardPort gone;
    gone=native_fixture;
    gone.sqe_prepared=TRUE;
    gone.board.maps.gpu=stage_gpu;
    gone.board.config.regs.resources.gpu_length=sizeof(stage_gpu);
    const ULONG previousMask=stage_gpu[A650_RBBM_INT_MASK];
    CHECK(!gone.io_users && ElishEnterPort(&gone));
    ElishClosePort(&gone);
    CHECK(!ElishEnterPort(&gone) && (ULONG)gone.io_users==0x80000001u);
    ElishLeavePort(&gone);
    port.write_reg(&gone,A650_RBBM_INT_MASK,previousMask ? 0 : A650_IRQ_CACHE_FLUSH_TS);
    CHECK((ULONG)gone.io_users==0x80000000u && stage_gpu[A650_RBBM_INT_MASK]==previousMask &&
          port.read_reg(&gone,A650_RBBM_INT_MASK)==UINT32_MAX &&
          port.map(&gone,NULL)!=0 && port.send_hfi(&gone,packet,2)!=0 && !port.bound_ring(&gone));
    puts("PASS: surprise closes active port, MMIO, map and HFI while in-flight access drains");
    CHECK(!port.stop(&native_fixture, A650_ENGINE_HFI) && !port.stop(&native_fixture, A650_ENGINE_GMU));
    CHECK(!port.stop(&native_fixture, A650_ENGINE_SMMU) && !port.stop(&native_fixture, A650_ENGINE_POWERED));
    CHECK(claims == 2 && drops == 3 && !hw.bad_order && !dma_step && !votes.active && !live_mdls && !native_fixture.attempted);
    ElishReleaseDriverFirmware(&firmware);

    native_test_image = NULL;
    native_test_sqe = NULL;
    native_test_bytes = 0;
    RtlZeroMemory(&hw, sizeof(hw));
    RtlZeroMemory(&votes, sizeof(votes));
    triggers = 0;
    puts("PASS: real resource path -> claim/retry -> DDR -> GPU/GMU -> HFI queue and fence -> release");
    return 0;
}

static int TestHardwareEngine(void)
{
    DXGKRNL_INTERFACE dxgk = {0};
    DXGK_START_INFO start = {0};
    DXGKARG_SUBMITCOMMANDVIRTUAL submit = {0};
    DXGKARG_QUERYCURRENTFENCE fence = {0};
    DXGKARG_BUILDPAGINGBUFFER unmap = {0};
    DXGKARG_BUILDPAGINGBUFFER map = {0};
    MDL ib_mdl;
    PVOID adapter = NULL;
    ULONG sources = 1, children = 1;

    ElishBootDma dma = {0};
    ElishA650DmaOps dma_ops;
    MockResources();
    CHECK(ElishFindA650Resources(&gpu0_resources.header, &hardware_resources) == STATUS_SUCCESS);
    MockConfigureDma(&dxgk);
    CHECK(ElishGetA650DmaOps(&dxgk, &dma_ops) == STATUS_SUCCESS);
    CHECK(dma_ops.allocate_boot(&dma_ops, &dma) == STATUS_SUCCESS);
    hardware_ring = dma.ring_cpu;
    hardware_fence = dma.fence_cpu;

    const A650HardwarePort port = {
        &hw, hardware_ring, dma.ring_logical, dma.fence_logical, gmu_fixture, gmu_fixture_bytes,
        PortStart, PortWaitSqe,
        PortReadGmu, PortDelay, PortPrepareHfi, PortSendHfi, PortReceiveHfi,
        PortStop, PortMap, PortUnmap, PortRead, PortWrite, PortClearFence, PortReadFence, PortPublishRing,
        PortConfirmGx, NULL, NULL
    };
    CHECK(TestHfiReplay(&port) == 0);
    CHECK(!RetryAtInterrupt(NULL));
    CHECK(TestGmuHandshake(&port) == 0);
    mock_hardware_port = &port;
    open_mock = FALSE;
    dxgk.DeviceHandle = &mock_pdo;
    dxgk.DxgkCbGetDeviceInformation = MockDeviceInfo;
    dxgk.DxgkCbSynchronizeExecution = MockSyncIrq;
    dxgk.DxgkCbNotifyInterrupt = MockNotifyIrq;
    dxgk.DxgkCbQueueDpc = MockQueueDpc;
    dxgk.DxgkCbNotifyDpc = MockNotifyDpc;

    CHECK(TestRuntime(&adapter) == 0);
    CHECK(callbacks.DxgkDdiInterruptRoutine && callbacks.DxgkDdiDpcRoutine);
    CHECK(!callbacks.DxgkDdiInterruptRoutine(adapter, 0));
    RtlZeroMemory(&hw, sizeof(hw));
    {
        DXGKRNL_INTERFACE reg_dxgk = dxgk;
        reg_dxgk.DxgkCbMapMemory = BoardMap;
        reg_dxgk.DxgkCbUnmapMemory = BoardUnmap;
        CHECK(ElishGetA650RegisterOps(&reg_dxgk, &gpu0_resources.header, &stage_ops) == STATUS_SUCCESS);
        CHECK(stage_ops.bind_gmu == ElishBindGmuWdkMap && stage_ops.board_start && stage_ops.board_stop);
        use_windows_gmu = TRUE;
        dma_ops.release_boot(&dma_ops, &dma);
        stage_dma = dma_ops;
        mock_logical = UINT64_C(0x390000000);
        A650HardwarePort dynamic_port = port;
        dynamic_port.ring_cpu = NULL;
        dynamic_port.bound_ring = BoundRing;
        mock_hardware_port = &dynamic_port;
        ElishDdrClient clients[] = {
            {ELISH_DDR_GPU, 0, 0}, {ELISH_DDR_CPU, 2700000, 500000000},
            {ELISH_DDR_PCIE, 2700000, 550000000}, {ELISH_DDR_USB, 0, 400000000},
            {ELISH_DDR_OTHER_BOTH, 0, 0}, {ELISH_DDR_OTHER_LLCC, 6600000, 800000000},
            {ELISH_DDR_OTHER_EBI, 2700000, 600000000}
        };
        const ElishRpmhIo io = {&hw, ClaimSlot, ReadSlot, WriteSlot, SlotOrder, SlotDelay, FinishSlot};
        const ElishDdrLock lock = {&hw, EnterLedger, LeaveLedger};
        uint32_t applied[] = {0x60000000u | (3u << 14) | 888u, 0x60000000u | (3u << 14) | 800u, 0x60000028u};
        uint32_t values[3];
        CHECK(!elish_ddr_owner_values(clients, ELISH_DDR_MAX, 0x20, values));
        CHECK(!memcmp(values, applied, sizeof(applied)));
        CHECK(elish_ddr_owner_init(&test_ddr, &io, &lock, clients, ELISH_DDR_MAX-1, applied) == ELISH_RPMH_INVALID);
        clients[3].id = ELISH_DDR_CPU;
        CHECK(elish_ddr_owner_init(&test_ddr, &io, &lock, clients, ELISH_DDR_MAX, applied) == ELISH_RPMH_INVALID);
        clients[3].id = 0xd150; /* independent display vote outside APSS */
        CHECK(elish_ddr_owner_init(&test_ddr, &io, &lock, clients, ELISH_DDR_MAX, applied) == ELISH_RPMH_INVALID);
        clients[3].id = ELISH_DDR_USB;
        for (size_t j = 0; j < 3; ++j) {
            applied[j] ^= (j == 2 ? 8u : 1u);
            CHECK(elish_ddr_owner_init(&test_ddr, &io, &lock, clients, ELISH_DDR_MAX, applied) == ELISH_RPMH_INVALID);
            CHECK(!test_ddr.enabled && !triggers);
            applied[j] ^= (j == 2 ? 8u : 1u);
        }
        ElishDdrClient partial[ELISH_DDR_MAX];
        for (unsigned j = 0; j < ELISH_DDR_MAX; ++j) partial[j] = (ElishDdrClient){j+1, 0, 0};
        partial[ELISH_DDR_OTHER_LLCC-1].peak = 400000000;
        CHECK(!elish_ddr_owner_values(partial, ELISH_DDR_MAX, 0, values));
        CHECK(values[0] == 0x40000000u && values[1] == (0x60000000u | 400u) && values[2] == 0x40000000u);
        CHECK(!elish_ddr_owner_init(&test_ddr, &io, &lock, clients, ELISH_DDR_MAX, applied));
        puts("PASS: APSS topology, separate LLCC/EBI, missing/duplicate/display rows and stale ACKed vector refused");
        CHECK(!TestNativePort(&port, &reg_dxgk));
        CHECK(!TestPlatformOwner(&port, &reg_dxgk, clients, applied));
        delay_ack = TRUE;
        CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_IO_DEVICE_ERROR);
        CHECK(test_ddr.armed && triggers == 1 && !dma_step && votes.active == 3 &&
              hw.stage == A650_ENGINE_SMMU && !hw.gpu_writes && !hw.bad_order);
        CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_IO_DEVICE_ERROR && triggers == 1);
        CompleteSlot();
        CHECK(!EnterLedger(&hw));
        CHECK(!elish_ddr_owner_poll_locked(&test_ddr, 1) && !test_ddr.armed &&
              test_ddr.gpu_confirmed == boot_gpu.pending_vote);
        CHECK(elish_ddr_owner_set_locked(&test_ddr, test_ddr.last_token+1, ELISH_DDR_USB,
                                         5400000, 900000000, 0x40) == ELISH_DDR_PENDING);
        CHECK(test_ddr.clients[3].average == 0 && test_ddr.acv_other == 0x20);
        CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_IO_DEVICE_ERROR && triggers == 2);
        LeaveLedger(&hw);
        CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_IO_DEVICE_ERROR && triggers == 2);
        CompleteSlot();
        CHECK(!EnterLedger(&hw));
        CHECK(!elish_ddr_owner_poll_locked(&test_ddr, 1) && test_ddr.clients[3].peak == 900000000 && test_ddr.acv_other == 0x40);
        LeaveLedger(&hw);
        CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_IO_DEVICE_ERROR && triggers == 3 &&
              test_ddr.armed && votes.active == 3 && !dma_step);
        CompleteSlot();
        CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_SUCCESS && triggers == 3 &&
              !test_ddr.armed && !test_ddr.clients[0].peak && !votes.active && !hw.bad_order);
        CHECK(rpmh_regs[0x38 / 4] == (0x60000000u | (5u << 14) | 1333u));
        CHECK(rpmh_regs[0x4c / 4] == (0x60000000u | (4u << 14) | 900u));
        CHECK(rpmh_regs[0x60 / 4] == 0x60000048u && !ledger_locked);
        puts("PASS: late GPU ACK, busy/contended peer transaction, retire GPU keeps USB/CPU/PCIe and split APSS demands");
        delay_ack = FALSE;
        puts("PASS: late DDR ACK via owner and driver, peer update, no DMA or duplicate RPMh trigger");
        for (unsigned n = 1; n <= 7; ++n) {
            RtlZeroMemory(&votes, sizeof(votes));
            RtlZeroMemory(&hw, sizeof(hw));
            dma_fail_step = n <= 3 ? n : 0;
            no_token = n == 4;
            hide_ring = n == 5;
            bind_result = n == 6 ? STATUS_TIMEOUT : STATUS_SUCCESS;
            unbind_result = n == 6 || no_token ? STATUS_PENDING : STATUS_SUCCESS;
            fail_gmu_map = fail_gpu_unmap = n == 7;
            CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_IO_DEVICE_ERROR);
            if (n == 7) {
                CHECK(board.draining && board.maps.gpu && !board.maps.gmu_parent && dma_step == 3 &&
                      votes.active == 3 && !hw.gpu_writes && !hw.bad_order);
                fail_gmu_map = fail_gpu_unmap = FALSE;
                CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_SUCCESS && !board.maps.gpu);
                puts("PASS: board partial MMIO open pins DDR/DMA and power until unmap retry");
            }
            if (n == 6 || no_token) {
                CHECK(hw.stage == A650_ENGINE_SMMU && dma_step == 3 && votes.active == 3 &&
                      !boot_gpu.ready && boot_gpu.bound_va == MOCK_RING_VA &&
                      (boot_gpu.token == NULL) == no_token && mock_fw_live && !hw.gpu_writes);
                CHECK(stage_ops.stop_power(&power_state) != 0 && votes.active == 3);
                unbind_result = STATUS_SUCCESS;
                CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_SUCCESS);
            }
            CHECK(!power_state.gpu && !dma_step && !votes.active && !mock_fw_live &&
                  !hw.bad_order && !hw.gpu_writes && !bad_dma_cleanup && !mock_gmu_domain.active);
        }
        bind_result = STATUS_SUCCESS;
        RtlZeroMemory(&hw, sizeof(hw));
        puts("PASS: powered GPU DMA, 3 allocation failures, absent token/ring, partial bind and unbind retry");
        const NTSTATUS errors[] = {STATUS_TIMEOUT, STATUS_PENDING, STATUS_INSUFFICIENT_RESOURCES};
        ElishPowerProvider absent = power_provider;
        absent.sample = NULL;
        CHECK(stage_ops.start_power(&power_state, &absent) == -1 && !votes.active);
        for (unsigned pos = 1; pos <= 6; ++pos) {
            for (unsigned kind = 0; kind < 4; ++kind) {
                RtlZeroMemory(&votes, sizeof(votes));
                const unsigned before = triggers;
                votes.fault_at = pos;
                votes.bad_value = kind == 0 ? 0xffffffffu : kind == 1 ? 0 :
                                  pos % 3 == 2 ? 0x80000001u : 0x80000000u;
                votes.failure = kind == 3 ? STATUS_PENDING :
                                kind == 2 && pos % 3 != 2 ? STATUS_TIMEOUT : STATUS_SUCCESS;
                CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_IO_DEVICE_ERROR);
                CHECK(votes.reads == pos && votes.released == (pos <= 3 ? 2u : 3u) &&
                      !votes.active && !power_state.held && !power_state.ready && !dma_step &&
                      !hw.bad_order && !hw.gpu_writes && !mock_fw_live && triggers == before);
            }
        }
        puts("PASS: E190 MMU1 CX/AHB/CX before and after GX, missing sampler and 24 faults, no DDR/DMA");
        for (unsigned slot = 1; slot <= 3; ++slot) {
            for (unsigned k = 0; k < 4; ++k) {
                RtlZeroMemory(&votes, sizeof(votes));
                votes.fail_get = slot;
                votes.failure = k < 3 ? errors[k] : STATUS_SUCCESS;
                votes.omit = k == 3 ? slot : 0;
                CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_IO_DEVICE_ERROR);
                CHECK(hw.stage == A650_ENGINE_OFF && !hw.bad_order && !hw.mapped_boot && !mock_fw_live &&
                      !votes.active && !power_state.held && !power_state.ready && !hw.gpu_writes &&
                      votes.released == slot - (k == 3 ? 1u : 0u));
            }
            RtlZeroMemory(&votes, sizeof(votes));
            votes.fail_get = 3;
            votes.failure = STATUS_TIMEOUT;
            votes.fail_put = slot;
            CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_IO_DEVICE_ERROR);
            CHECK(hw.stage == A650_ENGINE_POWERED && mock_fw_live && !power_state.ready &&
                  power_state.held == slot && votes.active == slot && votes.released == 3 - slot);
            const unsigned acquired = mock_fw_acquires;
            CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_IO_DEVICE_ERROR);
            CHECK(mock_fw_acquires == acquired && votes.active == slot && !hw.bad_order);
            votes.fail_put = 0;
            CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_SUCCESS);
            CHECK(!votes.active && votes.released == 3 && !power_state.held && !mock_fw_live && !hw.bad_order);
        }
        puts("PASS: WDDM power 12 acquire failures and 3 partial rollback retries");
        reg_dxgk.DxgkCbSetPowerComponentActive = MockCxActive;
        reg_dxgk.DxgkCbSetPowerComponentIdle = MockCxIdle;
        reg_dxgk.Version = DXGKDDI_INTERFACE_VERSION_WDDM2_9;
        reg_dxgk.Size = sizeof(reg_dxgk);
        const ElishCxRegistration registered = {reg_dxgk.DeviceHandle, published_count, 1, TRUE};
        for (unsigned n = 0; n < 9; ++n) {
            DXGKRNL_INTERFACE broken = reg_dxgk;
            ElishCxRegistration r = registered;
            switch (n) {
            case 0: broken.Size = FIELD_OFFSET(DXGKRNL_INTERFACE, DxgkCbSetPowerComponentIdle); break;
            case 1: broken.Version = 0; break;
            case 2: broken.DxgkCbSetPowerComponentActive = NULL; break;
            case 3: broken.DxgkCbSetPowerComponentIdle = NULL; break;
            case 4: broken.DeviceHandle = &votes; break;
            case 5: r.adapter = &votes; break;
            case 6: r.registered = FALSE; break;
            case 7: r.component_count = 1; break;
            default: r.cx_index = 0; break;
            }
            CHECK(stage_ops.bind_cx(&stage_ops, &broken, &r, &power_provider, &bridge, &cx_provider)
                  == STATUS_NOT_SUPPORTED && !cx_provider.acquire && !cx_active && !cx_idle);
        }
        CHECK(stage_ops.bind_cx(&stage_ops, &reg_dxgk, &registered, &power_provider, &bridge,
                                &cx_provider) == STATUS_SUCCESS);
        RtlZeroMemory(&votes, sizeof(votes));
        votes.fail_get = 2;
        votes.failure = STATUS_TIMEOUT;
        CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_IO_DEVICE_ERROR);
        CHECK(cx_active == 1 && cx_idle == 1 && !bridge.held && !votes.active && !hw.bad_order);
        RtlZeroMemory(&votes, sizeof(votes));
        RtlZeroMemory(&hw, sizeof(hw));
        mock_gmu_domain.cm3_reset = &stage_parent[0x1e000 / 4];
        mock_gmu_domain.sync_result = STATUS_TIMEOUT;
        mock_gmu_domain.unmap_at = 3;
        mock_gmu_domain.unmap_result = STATUS_PENDING;
        CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_IO_DEVICE_ERROR);
        CHECK(hw.stage == A650_ENGINE_GMU && power_state.domain.count == 3 && mock_gmu_domain.active == 3 &&
              hw.mapped_boot && mock_fw_live && !hw.stops && !hw.bad_order && !hw.hfi_command &&
              !hw.gpu_writes && *mock_gmu_domain.cm3_reset == 1 && !power_state.domain.boot.hfi);
        CHECK(ElishStopGpuMemory(&power_state) != 0 && dma_step == 3 && boot_gpu.ready);
        const unsigned acquisitions = mock_fw_acquires;
        CHECK(cx_active == 2 && cx_idle == 1 && bridge.held);
        CHECK(stage_ops.retire_cx(&bridge) == STATUS_DEVICE_BUSY);
        CHECK(stage_ops.bind_cx(&stage_ops, &reg_dxgk, &registered, &power_provider, &bridge,
                                &cx_provider) == STATUS_DEVICE_BUSY);
        CHECK(cx_provider.release(&bridge, ElishCxF0, &votes) == STATUS_INVALID_DEVICE_STATE && cx_idle == 1);
        CHECK(stage_ops.stop_power(&power_state) != 0 && votes.active == 3 && !votes.released &&
              power_state.ready && !hw.bad_order);
        CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_IO_DEVICE_ERROR);
        CHECK(mock_fw_acquires == acquisitions && !hw.stops && power_state.domain.count == 3);
        CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_IO_DEVICE_ERROR && !hw.stops);
        mock_gmu_domain.unmap_at = 0;
        mock_gmu_domain.sync_result = STATUS_SUCCESS;
        CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_SUCCESS);
        CHECK(!power_state.domain.count && !mock_gmu_domain.active && !hw.mapped_boot && !mock_fw_live &&
              hw.stops == 3 && !hw.bad_order);
        CHECK(!votes.active && votes.released == 3 && !power_state.ready);
        CHECK(cx_idle == 2 && !bridge.held);
        use_wdk = TRUE;
        const unsigned beforeLateAcv=triggers;
        delayedCreates=dma_create_calls;
        lateAcv=199;
        CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_SUCCESS);
        CHECK(!lateAcv && triggers==beforeLateAcv+1 && dma_create_calls==delayedCreates+1 && !hw.bad_order);
        puts("PASS: WDDM ACV arrives on DDR sample 200, one RPMh trigger, physical DMA only after full ACK");
        CHECK(live_mdls == 6 && live_iovas == 6 && board.stage == A650_ENGINE_GMU);
        CHECK(power_state.domain.count == 6 && power_state.domain.boot.hfi == gmu_hfi && !*mock_gmu_domain.cm3_reset);
        CHECK(boot_gpu.ready && dma_step == 3 && hw.boot_packets == 2 && hw.stage == A650_ENGINE_SQE &&
              boot_gpu.dma.ring_logical == mock_logical && hw.ring_hi == 2 && !hw.bad_order);
        CHECK(test_ddr.clients[0].peak == 1171875000 && !test_ddr.armed);
        puts("PASS: CX/MMU1/GX -> DDR ACK -> ADL 0x390000000 -> GPU VA 0x220000000 -> GMU/HFI -> SQE/CP");
        votes.fail_put = 2;
        CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_IO_DEVICE_ERROR);
        CHECK(!power_state.domain.count && !hw.mapped_boot && votes.active == 2 && votes.released == 4 &&
              !power_state.ready && mock_fw_live && !hw.bad_order);
        CHECK(cx_active == 3 && cx_idle == 2 && bridge.held);
        votes.fail_put = 0;
        CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_SUCCESS && !mock_gmu_domain.active &&
              !power_state.domain.count && !hw.bad_order && !mock_fw_live && *mock_gmu_domain.cm3_reset == 1);
        use_windows_gmu = FALSE;
        CHECK(!live_mdls && !live_iovas && !bad_mdl && board.stage == A650_ENGINE_OFF);
        use_wdk = FALSE;
        puts("PASS: WDDM board -> DDR -> DMA -> MMIO -> WDK GMU mappings -> CP -> full drain");
        CHECK(!dma_step && !power_state.gpu && !boot_gpu.token && !bad_dma_cleanup);
        CHECK(!test_ddr.armed && !test_ddr.clients[0].peak && test_ddr.clients[1].peak == 500000000 &&
              test_ddr.clients[1].average == 2700000 && !hw.bad_order);
        puts("PASS: DDR GPU vote released, peer average/peak unchanged");
        mock_logical = MOCK_RING_VA;
        CHECK(dma_ops.allocate_boot(&dma_ops, &dma) == STATUS_SUCCESS);
        hardware_ring = dma.ring_cpu;
        hardware_fence = dma.fence_cpu;
        mock_hardware_port = &port;
        CHECK(votes.released == 6 && !votes.active && !power_state.held);
        CHECK(cx_active == 3 && cx_idle == 3 && !bridge.held && !bridge.transitioning);
        CHECK(transitions == 15 && !hw.bad_order);
        CHECK(callbacks.DxgkDdiSetPowerComponentFState(adapter, 0, 0) == STATUS_SUCCESS && transitions == 15);
        for (UINT i = 0; i < 12; ++i)
            CHECK(callbacks.DxgkDdiSetPowerComponentFState(adapter, i, fixture.initial[i]) == STATUS_SUCCESS);
        CHECK(transitions == 15);
        puts("PASS: restored all 12 observed F-states, primary display remains F0");
        puts("PASS: 6 CX F-state transitions from Active/Idle during WDDM start and stop");
        CHECK(cx_provider.release(&bridge, ElishCxF0, &bridge) == STATUS_INVALID_DEVICE_STATE && cx_idle == 3);
        CHECK(stage_ops.retire_cx(&bridge) == STATUS_SUCCESS && !bridge.adapter && !bridge.active && !bridge.idle);
        CHECK(stage_ops.bind_cx(&stage_ops, &reg_dxgk, &registered, &power_provider, &bridge,
                                &cx_provider) == STATUS_INVALID_DEVICE_STATE);
        CHECK(stage_ops.start_power(&power_state, &cx_provider) == -1 && !power_state.held && cx_active == 3);
        puts("PASS: retired CX rejects stale provider and rebinding");
        puts("PASS: CX WDDM 9 invalid bindings, 3 balanced Active/Idle pairs across MMU1 and GMU failures");
        puts("PASS: WDDM -> Windows GMU adapter, sync timeout + partial unmap retains MMU and power through retry");
    }
    RtlZeroMemory(&hw, sizeof(hw));
    hw.lose_before_irq = TRUE;
    CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_IO_DEVICE_ERROR);
    CHECK(hw.deny_runtime && hw.stage == A650_ENGINE_SQE && hw.mapped_boot && mock_fw_live &&
          !hw.mask && !hw.bad_order && !callbacks.DxgkDdiInterruptRoutine(adapter, 0));
    CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_IO_DEVICE_ERROR && !hw.stops);
    hw.deny_runtime = FALSE;
    CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_SUCCESS && hw.stops == 7 && !mock_fw_live && !hw.bad_order);
    puts("PASS: WDDM loses GX before IRQ arm, retains firmware and DMA, then drains on StopDevice");
    RtlZeroMemory(&hw, sizeof(hw));
    hw.unreadable_mask = TRUE;
    CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_IO_DEVICE_ERROR);
    CHECK(!hw.ring_control && !hw.boot_packets && hw.mapped_boot && mock_fw_live && !hw.bad_order);
    hw.unreadable_mask = FALSE;
    CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_SUCCESS && !hw.mapped_boot && !mock_fw_live);
    RtlZeroMemory(&hw, sizeof(hw));
    hw.drop_arm = TRUE;
    CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_IO_DEVICE_ERROR);
    CHECK(hw.boot_packets == 2 && !hw.mask && !hw.mapped_boot && !mock_fw_live && !hw.bad_order);
    RtlZeroMemory(&hw, sizeof(hw));
    CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_SUCCESS);
    hw.drop_disarm = TRUE;
    CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_IO_DEVICE_ERROR);
    CHECK(hw.mask == 0x100200u && !hw.stops && hw.mapped_boot && mock_fw_live && !hw.bad_order);
    CHECK(!callbacks.DxgkDdiInterruptRoutine(adapter, 0));
    hw.drop_disarm = FALSE;
    hw.unreadable_mask = TRUE;
    CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_IO_DEVICE_ERROR);
    CHECK(!hw.mask && !hw.stops && hw.mapped_boot && mock_fw_live);
    hw.unreadable_mask = FALSE;
    CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_SUCCESS && hw.stops == 7 &&
          !hw.mapped_boot && !mock_fw_live && !hw.bad_order);
    puts("PASS: IRQ mask readback before ring and arm, lost disarm and unreadable retry retain DMA until verified zero");
    RtlZeroMemory(&hw, sizeof(hw));
    hw.fail_start = A650_ENGINE_POWERED;
    CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_IO_DEVICE_ERROR);
    CHECK(!mock_fw_live);
    hw.fail_start = A650_ENGINE_SMMU;
    hw.fail_stop = A650_ENGINE_POWERED;
    CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_IO_DEVICE_ERROR);
    CHECK(hw.stage == A650_ENGINE_POWERED && mock_fw_live == 1);
    const unsigned retained = mock_fw_acquires;
    CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_IO_DEVICE_ERROR);
    CHECK(mock_fw_live == 1 && mock_fw_acquires == retained);
    hw.fail_stop = A650_ENGINE_OFF;
    CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_IO_DEVICE_ERROR);
    CHECK(hw.stage == A650_ENGINE_OFF && hw.starts == 2 && hw.stops == 2 && !hw.mapped_boot);
    CHECK(!mock_fw_live && mock_fw_acquires == retained + 1);
    puts("PASS: firmware pinned across failed power rollback, released before retry");
    RtlZeroMemory(&hw, sizeof(hw));
    hw.fail_wait = A650_ENGINE_HFI;
    CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_IO_TIMEOUT);
    CHECK(hw.stage == A650_ENGINE_OFF && hw.starts == 4 && hw.stops == 4 &&
          !hw.mapped_boot && !hw.mask && !hw.doorbells && !hw.hfi_replies && hw.gmu_delay == 10200);
    hw.fail_wait = A650_ENGINE_OFF;
    CHECK(callbacks.DxgkDdiStartDevice(adapter, &start, &dxgk, &sources, &children) == STATUS_SUCCESS);
    CHECK(sources == 0 && children == 0 && hw.stage == A650_ENGINE_SQE &&
          hw.starts == 11 && hw.waits == 1 && hw.hfi_replies == 2 && hw.mask == 0x00100200 && !hw.bad_order);
    puts("PASS: HFI queue-ready timeout rolls back; newer CM3 and matching HFI v2 START ACK allow SQE");
    puts("PASS: START accepts v2 outer ID 10 and legacy 126, rejects stale sequence, size mismatch, NACK and ERROR");
    HANDLE device = NULL;
    CHECK(CreateTestOwner(adapter, &device, &submit.hContext) == 0);

    MmInitializeMdl(&ib_mdl, command_pages, sizeof(command_pages));
    map.Operation = DXGK_OPERATION_MAP_APERTURE_SEGMENT2;
    map.MapApertureSegment2.SegmentId = A650_APERTURE_SEGMENT;
    map.MapApertureSegment2.NumberOfPages = 1;
    map.MapApertureSegment2.AdlOffset = 1;
    map.MapApertureSegment2.Adl.PageCount = 1;
    CHECK(callbacks.DxgkDdiBuildPagingBuffer(adapter, &map) == STATUS_INVALID_PARAMETER);
    map.MapApertureSegment2.Adl.PageCount = 2;
    CHECK(callbacks.DxgkDdiBuildPagingBuffer(adapter, &map) == STATUS_NOT_SUPPORTED);
    map.MapApertureSegment2.Adl.Flags.Contiguous = TRUE;
    map.MapApertureSegment2.Adl.BasePageNumber = UINT64_MAX / A650_PAGE_BYTES;
    CHECK(callbacks.DxgkDdiBuildPagingBuffer(adapter, &map) == STATUS_INVALID_PARAMETER && !hw.maps);
    map.MapApertureSegment2.Adl.BasePageNumber = MOCK_IB_LOGICAL_PAGE - 1;
    CHECK(callbacks.DxgkDdiBuildPagingBuffer(adapter, &map) == STATUS_SUCCESS && hw.maps == 1);
    RtlZeroMemory(&map, sizeof(map));
    unmap.Operation = DXGK_OPERATION_UNMAP_APERTURE_SEGMENT;
    unmap.UnmapApertureSegment.SegmentId = A650_APERTURE_SEGMENT;
    unmap.UnmapApertureSegment.NumberOfPages = 1;
    unmap.UnmapApertureSegment.DummyPage.QuadPart = 0x200000;
    CHECK(submit.hContext && submit.hContext != adapter);
    submit.DmaBufferVirtualAddress = A650_APERTURE_BASE;
    submit.DmaBufferSize = 24;
    submit.SubmissionFenceId = 71;
    hw.reject_publish = TRUE;
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_IO_DEVICE_ERROR && !hw.doorbells);
    hw.reject_publish = FALSE;
    hw.drop_writes = 2;
    const unsigned attempts = hw.wptr_attempts;
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_SUCCESS);
    CHECK(hw.wptr_attempts == attempts + 3 && hw.doorbells == 1 && !hw.dropped);
    CHECK(callbacks.DxgkDdiBuildPagingBuffer(adapter, &unmap) == STATUS_DEVICE_BUSY && !hw.unmaps);
    CHECK(hw.doorbells == 1 && hw.before_wptr == MOCK_WRAP_START && hw.wptr == 4 && !hw.bad_order);
    CHECK(HardwareWord(0) == 0x70bf8003 && HardwareWord(1) == 0 && HardwareWord(2) == 1 && HardwareWord(3) == 6);
    CHECK(HardwareWord(4) == 0x70460004 && HardwareWord(5) == 0x80000004 &&
          HardwareWord(6) == (uint32_t)(MOCK_FENCE_VA & UINT32_MAX) && HardwareWord(7) == 2 && HardwareWord(8) == 1);
    CHECK(MockResolve(&simple_engine, ((uint64_t)HardwareWord(2) << 32) | HardwareWord(1), HardwareWord(3) * 4u) ==
          command_pages + A650_PAGE_BYTES);
    CHECK(callbacks.DxgkDdiQueryCurrentFence(adapter, &fence) == STATUS_SUCCESS && fence.CurrentFence == 0);
    puts("PASS: SMMU map and Linux IB + CACHE_FLUSH_TS wrap in the 32 KiB ring before the WPTR doorbell");

    hw.status = 0x80;
    CHECK(!callbacks.DxgkDdiInterruptRoutine(adapter, 0) && hw.status == 0x80);
    hw.status |= 0x00100000;
    CHECK(callbacks.DxgkDdiInterruptRoutine(adapter, 0) && hw.ack == 0x00100000 &&
          hw.status == 0x80 && !hw.notifications);
    *hardware_fence = HardwareWord(8);
    hw.rptr = hw.wptr;
    CHECK(hw.queued_dpcs == 1);
    callbacks.DxgkDdiDpcRoutine(adapter);
    CHECK(hw.notifications == 1 && hw.notified_dpcs == 1 && hw.syncs == 1 && hw.queued_dpcs == 1);
    CHECK(callbacks.DxgkDdiQueryCurrentFence(adapter, &fence) == STATUS_SUCCESS);
    printf("ONE_IRQ late writeback: completed=%u notifications=%u queued=%u\n",
           fence.CurrentFence, hw.notifications, hw.queued_dpcs);
    CHECK(fence.CurrentFence == 71 && hw.notifications == 1 && hw.last_id == 71 &&
          hw.last_type == DXGK_INTERRUPT_DMA_COMPLETED);
    callbacks.DxgkDdiDpcRoutine(adapter);
    callbacks.DxgkDdiDpcRoutine(adapter);
    CHECK(hw.notified_dpcs == 1);
    hw.status |= 0x00100000;
    CHECK(callbacks.DxgkDdiInterruptRoutine(adapter, 0) && hw.notifications == 1);
    puts("PASS: stale/shared/duplicate IRQs do not complete work; writeback + IRQ -> WDDM DPC -> fence 71");

    /* Do not make QueryCurrentFence a prerequisite for the next work item. */
    for (uint32_t sequence = 2; sequence <= 4097; ++sequence) {
        if (sequence == 4096)
            ((ElishRenderAdapter *)adapter)->queue.gpu.ring.next_fence = UINT32_MAX;
        const uint32_t token = sequence == 4096 ? UINT32_MAX : sequence == 4097 ? 1u : sequence;
        submit.SubmissionFenceId = sequence + 70;
        hw.unreadable_fence = sequence == 2 || sequence == 3;
        hw.inline_irq_adapter = sequence == 2 ? adapter : NULL;
        hw.inline_status = A650_IRQ_CACHE_FLUSH_TS;
        if (sequence == 9) {
            const ElishRenderAdapter *a = adapter;
            const unsigned reads = hw.rptr_reads, elapsed = hw.stage_delay, writes = hw.wptr_attempts;
            const uint32_t wp = hw.wptr;
            static uint32_t saved[A650_HW_RING_WORDS];
            memcpy(saved, hardware_ring, sizeof(saved));
            hw.rptr = hw.before_wptr;
            hw.rptr_ticks = 11;
            CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_IO_TIMEOUT);
            CHECK(hw.rptr_ticks == 1 && hw.rptr_reads == reads + 11 && hw.stage_delay == elapsed + 100);
            CHECK(hw.publish == 8 && hw.doorbells == 8 && hw.wptr_attempts == writes && hw.wptr == wp);
            CHECK(a->queue.gpu.ring.next_fence == 9 && !a->queue.gpu.ring.used_words &&
                  !a->engine.pending_sequence && a->queue.submitted_id == 78 &&
                  a->queue.completed_id == 78 && !memcmp(saved, hardware_ring, sizeof(saved)));
            hw.rptr_ticks = 0;
            hw.rptr = UINT32_MAX;
            CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_IO_DEVICE_ERROR);
            hw.rptr = A650_HW_RING_WORDS;
            CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_IO_DEVICE_ERROR);
            CHECK(hw.rptr_reads == reads + 13 && hw.stage_delay == elapsed + 100 &&
                  hw.wptr_attempts == writes && !memcmp(saved, hardware_ring, sizeof(saved)));
            hw.rptr = wp;
        }
        if (sequence == 7 || sequence == 8) {
            hw.rptr = hw.before_wptr;
            hw.rptr_ticks = sequence == 7 ? 2 : 10;
        }
        const unsigned start_reads = hw.rptr_reads, start_delay = hw.stage_delay;
        NTSTATUS next = callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit);
        if (!NT_SUCCESS(next))
            printf("AFTER_IRQ next=%lu status=0x%08lx doorbells=%u notifications=%u\n",
                   (ULONG)sequence, (ULONG)next, hw.doorbells, hw.notifications);
        CHECK(next == STATUS_SUCCESS);
        CHECK(hw.doorbells == sequence && HardwareWord(8) == token);
        if (sequence >= 7 && sequence <= 9) {
            const unsigned ticks = sequence == 7 ? 2 : sequence == 8 ? 10 : 0;
            CHECK(hw.rptr_reads == start_reads + ticks + 1 && hw.stage_delay == start_delay + 10 * ticks);
            CHECK(hw.publish == sequence && !hw.rptr_ticks);
            printf("RPTR seq=%u wait_us=%u token=%u publications=%u\n", sequence,
                   hw.stage_delay - start_delay, token, hw.publish);
        }
        if (sequence == 2) {
            CHECK(hw.notifications == 2 && hw.last_id == 72);
        } else if (sequence == 3) {
            CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_IO_DEVICE_ERROR);
            CHECK(callbacks.DxgkDdiBuildPagingBuffer(adapter, &unmap) == STATUS_IO_DEVICE_ERROR && !hw.unmaps);
        } else {
            CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_DEVICE_BUSY);
            if (sequence == 9)
                CHECK(hw.rptr_reads == start_reads + 1 && hw.stage_delay == start_delay);
        }
        hw.rptr = hw.wptr;
        if (sequence == 4 || sequence == 5) {
            hw.status |= A650_IRQ_CACHE_FLUSH_TS;
            CHECK(callbacks.DxgkDdiInterruptRoutine(adapter, 0));
            const unsigned queued = hw.queued_dpcs;
            callbacks.DxgkDdiDpcRoutine(adapter);
            CHECK(hw.notifications == sequence - 1 && hw.queued_dpcs == queued);
            CHECK(callbacks.DxgkDdiBuildPagingBuffer(adapter, &unmap) == STATUS_DEVICE_BUSY);
            *hardware_fence = token;
            hw.fail_sync = TRUE;
            CHECK(callbacks.DxgkDdiQueryCurrentFence(adapter, &fence) == STATUS_SUCCESS &&
                  fence.CurrentFence == sequence + 69 && hw.notifications == sequence - 1);
            hw.fail_sync = FALSE;
            if (sequence == 4) {
                CHECK(callbacks.DxgkDdiQueryCurrentFence(adapter, &fence) == STATUS_SUCCESS &&
                      fence.CurrentFence == sequence + 70 && hw.notifications == sequence);
            } else {
                hw.status |= A650_IRQ_CACHE_FLUSH_TS;
                CHECK(callbacks.DxgkDdiInterruptRoutine(adapter, 0) && hw.notifications == sequence);
            }
            callbacks.DxgkDdiDpcRoutine(adapter);
            CHECK(hw.notified_dpcs == sequence);
            continue;
        }
        if (sequence == 6) {
            *hardware_fence = token;
            callbacks.DxgkDdiDpcRoutine(adapter);
            CHECK(callbacks.DxgkDdiQueryCurrentFence(adapter, &fence) == STATUS_SUCCESS &&
                  fence.CurrentFence == sequence + 69 && hw.notifications == sequence - 1);
            CHECK(callbacks.DxgkDdiBuildPagingBuffer(adapter, &unmap) == STATUS_DEVICE_BUSY);
        }
        if (sequence == 4097) {
            CHECK(*hardware_fence == UINT32_MAX);
            hw.status |= A650_IRQ_CACHE_FLUSH_TS;
            CHECK(callbacks.DxgkDdiInterruptRoutine(adapter, 0) && hw.notifications == 4096);
            CHECK(callbacks.DxgkDdiBuildPagingBuffer(adapter, &unmap) == STATUS_DEVICE_BUSY);
        }
        *hardware_fence = token;
        if (sequence != 4097) {
            hw.status |= A650_IRQ_CACHE_FLUSH_TS;
            CHECK(callbacks.DxgkDdiInterruptRoutine(adapter, 0));
        }
        callbacks.DxgkDdiDpcRoutine(adapter);
        CHECK(hw.last_id == sequence + 70 && hw.notifications == sequence && hw.notified_dpcs == sequence);
    }

    CHECK(callbacks.DxgkDdiBuildPagingBuffer(adapter, &unmap) == STATUS_SUCCESS && hw.unmaps == 1);
    CHECK(callbacks.DxgkDdiQueryCurrentFence(adapter, &fence) == STATUS_SUCCESS && fence.CurrentFence == 4167);
    CHECK(((ElishRenderAdapter *)adapter)->queue.gpu.ring.completed_fence == UINT64_C(0x100000000));
    puts("PASS: 4097 IBs, retry dropped WPTR, IRQ+DPC, 32-bit wrap and unmap without QueryCurrentFence");
    puts("PASS: RPTR deadline, timeout without ring writes, invalid RPTR, retry same token, busy fast path");
    puts("PASS: single IRQ, early DPC, sync failure, query recovery, IRQ race, bare fence blocked, wrap retry");
    CHECK(!MockResolve(&simple_engine, A650_APERTURE_BASE, 24));
    puts("PASS: ADL offset and lifetime through fence 4167; invalid, scattered and overflowing ADLs rejected");
    CHECK(MapPages(adapter, &ib_mdl, 0, 1) == STATUS_SUCCESS && hw.maps == 2);
    submit.SubmissionFenceId = 4168;
    hw.inline_irq_adapter = adapter;
    hw.inline_status = A650_IRQ_CP_ERROR | A650_IRQ_CACHE_FLUSH_TS;
    hw.unreadable_fence = TRUE;
    CHECK(callbacks.DxgkDdiSubmitCommandVirtual(adapter, &submit) == STATUS_SUCCESS);
    CHECK(hw.notifications == 4098 && hw.last_type == DXGK_INTERRUPT_DMA_FAULTED &&
          hw.last_id == 4168 && !hw.mask && hw.doorbells == 4098);
    puts("PASS: inline completion/fault and late IRQ after unreadable WPTR status preserve ownership");
    callbacks.DxgkDdiDpcRoutine(adapter);
    CHECK(callbacks.DxgkDdiQueryCurrentFence(adapter, &fence) == STATUS_IO_DEVICE_ERROR && fence.CurrentFence == 4167);
    const unsigned before_stop = hw.syncs;
    hw.fail_stop = A650_ENGINE_SQE;
    CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_IO_DEVICE_ERROR && hw.stage == A650_ENGINE_SQE);
    CHECK(mock_fw_live == 1);
    hw.fail_stop = A650_ENGINE_OFF;
    CHECK(callbacks.DxgkDdiStopDevice(adapter) == STATUS_SUCCESS && hw.stage == A650_ENGINE_OFF && hw.stops == 11);
    CHECK(!mock_fw_live);
    CHECK(!hw.mapped_boot && hw.syncs == before_stop + 1 && !callbacks.DxgkDdiInterruptRoutine(adapter, 0) && !hw.bad_order);
    CHECK(callbacks.DxgkDdiDestroyContext(submit.hContext) == STATUS_INVALID_HANDLE);
    CHECK(callbacks.DxgkDdiDestroyDevice(device) == STATUS_INVALID_HANDLE);
    CHECK(callbacks.DxgkDdiRemoveDevice(adapter) == STATUS_SUCCESS && allocs == frees);
    CHECK(!qrefs && !qobjects);
    CHECK(ElishWithdrawRuntime(&publisher) == STATUS_SUCCESS);
    ElishRuntimeInterface scratch = {0};
    qstack.Parameters.QueryInterface.Interface = &scratch.header;
    qstack.Parameters.QueryInterface.Version = 5;
    CHECK(ElishAnswerRuntime(&publisher, &mock_pdo, &qstack) == STATUS_NOT_SUPPORTED);
    qstack.Parameters.QueryInterface.Version = ELISH_RUNTIME_VERSION;
    GUID other = ElishRuntimeGuid;
    other.Data1 ^= 1;
    qstack.Parameters.QueryInterface.InterfaceType = &other;
    CHECK(ElishAnswerRuntime(&publisher, &mock_pdo, &qstack) == STATUS_NOT_SUPPORTED);
    qstack.Parameters.QueryInterface.InterfaceType = &ElishRuntimeGuid;
    CHECK(ElishAnswerRuntime(&publisher, &mock_pdo, &qstack) == STATUS_NO_SUCH_DEVICE);
    CHECK(!scratch.profile && qrefs == -1);
    puts("PASS: publisher exclusive lease, extra reference, busy withdrawal, final rundown, foreign GUID/version");
    CHECK(callbacks.DxgkDdiDestroyContext(submit.hContext) == STATUS_INVALID_HANDLE);
    puts("PASS: CP fault fails fence 4168, masks IRQ, and permits teardown retry without releasing an active SMMU domain");
    mock_hardware_port = NULL;
    dma_ops.release_boot(&dma_ops, &dma);
    CHECK(!dma_step && !bad_dma_cleanup);
    return 0;
}






