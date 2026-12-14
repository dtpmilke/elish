#include "a650_engine.h"
#include "a650_hfi_five.h"

#include <intrin.h>
#include <string.h>

#define A650_RB_CNTL_32K_NO_SHADOW (12u | (2u << 8) | (1u << 27))
#define A650_IRQ_MASK (A650_IRQ_CACHE_FLUSH_TS | A650_IRQ_CP_ERROR)
#define A650_CP_EVENT_WRITE 0x46u
#define A650_CP_ME_INIT 0x48u
#define A650_CP_SET_SECURE_MODE 0x66u
#define A650_RBBM_AHB_BUSY 1u
#define A650_RBBM_HANG_DETECT (1u << 23)
#define A650_EVENT_CACHE_FLUSH_TS (UINT32_C(0x80000000) | 4u)
#define A650_SQE_TIMEOUT_MS 100u
#define A650_CP_TIMEOUT_US 100000u
#define A650_RPTR_RETRIES 10u
#define A650_RPTR_DELAY_US 10u
#define A650_GMU_CX_BUSY_IGN_AHB (1u << 23)
#define A650_GMU_WPTR_DROPPED 1u
#define A650_GMU_POLL_US 100u
#define A650_CM3_TIMEOUT_US 100000u
#define A650_HFI_QUEUE_TIMEOUT_US 10000u
#define A650_HFI_ACK_TIMEOUT_US 1000000u
#define A650_GX_TIMEOUT_US 10000u
#define A650_GX_OFF_MASK ((1u << 6) | (1u << 7))
#define A650_HFI_START_ID 10u
#define A650_HFI_LEGACY_ACK_ID 126u
#define A650_HFI_ACK_TYPE 1u
#define A650_HFI_ERROR_ID 100u
#define A650_HFI_RESPONSE_WORDS 19u
#define A650_HW_RING_BYTES ((uint64_t)A650_HW_RING_WORDS * sizeof(uint32_t))

static uint32_t atomic_read(volatile long *value)
{
    return (uint32_t)_InterlockedCompareExchange(value, 0, 0);
}

static int range_disjoint(uint64_t a, uint64_t a_bytes, uint64_t b, uint64_t b_bytes)
{
    return a <= b ? b - a >= a_bytes : a - b >= b_bytes;
}

static int valid_port(const A650HardwarePort *port)
{
    return (!!port->ring_cpu != !!port->bound_ring) && port->ring_va && port->fence_va &&
           !(port->ring_va & (A650_PAGE_BYTES - 1u)) && !(port->fence_va & 3u) &&
           port->ring_va <= UINT64_MAX - A650_HW_RING_BYTES && port->fence_va <= UINT64_MAX - 4u &&
           range_disjoint(port->ring_va, A650_HW_RING_BYTES, port->fence_va, 4) &&
           range_disjoint(port->ring_va, A650_HW_RING_BYTES, A650_APERTURE_BASE, A650_APERTURE_SIZE) &&
           range_disjoint(port->fence_va, 4, A650_APERTURE_BASE, A650_APERTURE_SIZE) &&
           port->start && port->wait_sqe_ready && port->read_gmu && port->delay_us && port->confirm_gx_hold &&
           port->prepare_hfi && port->send_hfi && port->receive_hfi &&
           port->stop && port->map && port->unmap &&
           port->read_reg && port->write_reg && port->clear_fence && port->read_fence && port->publish_ring;
}

A650EngineStartResult a650_engine_validate_port(const A650HardwarePort *port,
                                                A650GmuFirmwarePlan *firmware)
{
    if (!firmware)
        return A650_START_INVALID_PORT;
    if (!port || !valid_port(port)) {
        memset(firmware, 0, sizeof(*firmware));
        return A650_START_INVALID_PORT;
    }
    if (a650_gmu_fw_plan(port->gmu_image, port->gmu_image_bytes, firmware))
        return A650_START_GMU_FIRMWARE;
    return A650_START_OK;
}

static int wait_gmu_status(const A650HardwarePort *port, A650GmuRegister reg,
                           uint32_t mask, uint32_t expected, uint32_t timeout_us)
{
    for (uint32_t elapsed = 0;; elapsed += A650_GMU_POLL_US) {
        const uint32_t value = port->read_gmu(port->context, reg);
        if (value != UINT32_MAX && (value & mask) == expected)
            return 0;
        if (elapsed >= timeout_us)
            return -1;
        port->delay_us(port->context, A650_GMU_POLL_US);
    }
}

/* Xiaomi a6xx_gmu_gx_is_on and Linux a6xx_gmu.xml.h use bits 6/7.
   Read only GMU status here. No GPU-side access is permitted yet. */
static A650EngineStartResult wait_gx(const A650HardwarePort *port)
{
    for (uint32_t elapsed = 0;; elapsed += A650_GMU_POLL_US) {
        if (port->confirm_gx_hold(port->context))
            return A650_START_GX_OWNERSHIP;
        const uint32_t status = port->read_gmu(port->context, A650_GMU_SPTPRAC_PWR_CLK_STATUS);
        if (status == UINT32_MAX)
            return A650_START_GX_UNREADABLE;
        if (!(status & A650_GX_OFF_MASK))
            return A650_START_OK;
        if (elapsed >= A650_GX_TIMEOUT_US)
            return A650_START_GX_TIMEOUT;
        port->delay_us(port->context, A650_GMU_POLL_US);
    }
}

/* No waiting here, including at interrupt IRQL. A failed observation latches
   a fault for this queue. Close may retry after the provider restores GX,
   but recovery never rearms submissions on the old queue. */
static int gx_access(A650Engine *engine)
{
    const A650HardwarePort *port = &engine->port;
    if (!port->confirm_gx_hold(port->context)) {
        const uint32_t state = port->read_gmu(port->context, A650_GMU_SPTPRAC_PWR_CLK_STATUS);
        if (state != UINT32_MAX && !(state & A650_GX_OFF_MASK))
            return 1;
    }
    _InterlockedExchange(&engine->faulted, 1);
    return 0;
}

static int wait_cm3(const A650HardwarePort *port)
{
    const uint32_t version = port->read_gmu(port->context, A650_GMU_DTCM_FW_VERSION);
    if (version == UINT32_MAX)
        return -1;
    if (version <= UINT32_C(0x20010004))
        return wait_gmu_status(port, A650_GMU_CM3_FW_INIT_RESULT, UINT32_MAX,
                               UINT32_C(0xbabeface), A650_CM3_TIMEOUT_US);
    return wait_gmu_status(port, A650_GMU_CM3_FW_INIT_RESULT, 0x1ffu, 0x100u, A650_CM3_TIMEOUT_US);
}

static A650EngineStartResult exchange_hfi(const A650HardwarePort *port,
                                         const uint32_t *packet, size_t words)
{
    const uint32_t command = packet[0];
    if (port->send_hfi(port->context, packet, words))
        return A650_START_HFI_PROTOCOL;

    for (uint32_t elapsed = 0;; elapsed += A650_GMU_POLL_US) {
        uint32_t response[A650_HFI_RESPONSE_WORDS];
        size_t count = 0;
        if (port->receive_hfi(port->context, response, A650_HFI_RESPONSE_WORDS, &count))
            return A650_START_HFI_PROTOCOL;
        if (count) {
            if (count > A650_HFI_RESPONSE_WORDS || ((response[0] >> 8) & 0xffu) != count)
                return A650_START_HFI_PROTOCOL;
            const uint32_t id = response[0] & 0xffu;
            /* V2 identifies replies by type. The outer ID can be the
               original command ID (START=10). Match the embedded request
               including its length and sequence, never just the outer ID. */
            const uint32_t type = (response[0] >> 16) & 0xfu;
            if (type == A650_HFI_ACK_TYPE) {
                if (count < 3)
                    return A650_START_HFI_PROTOCOL;
                if (response[1] == command) {
                    if (id != (command & 0xffu) && id != A650_HFI_LEGACY_ACK_ID)
                        return A650_START_HFI_PROTOCOL;
                    return response[2] == 0 ? A650_START_OK : A650_START_HFI_PROTOCOL;
                }
            } else if (id == A650_HFI_ERROR_ID || id == A650_HFI_LEGACY_ACK_ID) {
                return A650_START_HFI_PROTOCOL;
            }
        }
        if (elapsed >= A650_HFI_ACK_TIMEOUT_US)
            return A650_START_HFI_ACK_TIMEOUT;
        port->delay_us(port->context, A650_GMU_POLL_US);
    }
}

static A650EngineStartResult start_hfi_v2(const A650HardwarePort *port)
{
    A650HfiPlan plan = {0};
    if (wait_gmu_status(port, A650_GMU_HFI_CTRL_STATUS, 1, 1, A650_HFI_QUEUE_TIMEOUT_US))
        return A650_START_HFI_QUEUE_TIMEOUT;
    if (port->prepare_hfi(port->context, &plan) || plan.first_sequence > 0xfffu)
        return A650_START_HFI_PROTOCOL;
    if (plan.profile == A650_HFI_PLATFORM_PREPARED) {
        const uint32_t start = (plan.first_sequence << 20) | (1u << 8) | A650_HFI_START_ID;
        return exchange_hfi(port, &start, 1);
    }
    if (plan.profile == A650_HFI_HOST_DDR_FIVE) {
        A650FivePackets packets;
        if (!a650_build_five(&plan, &packets)) return A650_START_HFI_PROTOCOL;
        for (unsigned i=0; i<5; ++i) {
            A650EngineStartResult rc=exchange_hfi(port, packets.data[i], packets.words[i]);
            if (rc!=A650_START_OK) return rc;
        }
        return A650_START_OK;
    }
    if (plan.profile != A650_HFI_FWT4B)
        return A650_START_HFI_PROTOCOL;

    /* Validate the entire captured layout before publishing the first table.
       Payload selection and firmware compatibility belong to the provider. */
    static const uint32_t ids[] = {3, 4, 14, 30, A650_HFI_START_ID, 30};
    static const uint32_t lengths[] = {160, 59, 2, 4, 2, 4};
    for (uint32_t i = 0; i < 6; ++i) {
        const uint32_t sequence = (plan.first_sequence + i) & 0xfffu;
        const uint32_t expected = (sequence << 20) | (lengths[i] << 8) | ids[i];
        if (!plan.packet[i] || plan.words[i] != lengths[i] || plan.packet[i][0] != expected)
            return A650_START_HFI_PROTOCOL;
    }
    for (uint32_t i = 0; i < 6; ++i) {
        A650EngineStartResult status = exchange_hfi(port, plan.packet[i], plan.words[i]);
        if (status != A650_START_OK)
            return status;
    }
    return A650_START_OK;
}

static uint64_t read_sequence(volatile long long *value)
{
    return (uint64_t)_InterlockedCompareExchange64(value, 0, 0);
}

/* Called with GX access confirmed. A lost mask must not be silently
   re-armed here: Stop or the fault ISR may be disabling interrupts. */
static int irq_mask_matches(A650Engine *engine, uint32_t expected)
{
    if (engine->port.read_reg(engine->port.context, A650_RBBM_INT_MASK) != expected) {
        _InterlockedExchange(&engine->faulted, 1);
        return 0;
    }
    return 1;
}

/* Retry only the same pointer when GMU reports a dropped write. The port
   supplies the MMIO barrier. An unreadable register is not an idle GMU. */
static int write_wptr(A650Engine *engine, uint32_t write, uint64_t sequence)
{
    const A650HardwarePort *port = &engine->port;
    for (unsigned attempt = 0; ; ++attempt) {
        if (atomic_read(&engine->faulted))
            return -1;
        if (sequence && read_sequence(&engine->pending_sequence) != sequence)
            return 0;
        if (!gx_access(engine))
            return -1;
        if (sequence && attempt && !irq_mask_matches(engine, A650_IRQ_MASK))
            return -1;
        port->write_reg(port->context, A650_CP_RB_WPTR, write);
        const uint32_t status = port->read_gmu(port->context, A650_GMU_AHB_FENCE_STATUS);
        if (status == UINT32_MAX)
            return -1;
        if (!(status & A650_GMU_WPTR_DROPPED))
            return 0;
        if (attempt == 200)
            return -1;
        port->delay_us(port->context, 10);
    }
}

/* The ring pointer survives bound_ring(). Take the same interlocked gate
   as the native callbacks for every CPU write, including wrap and fence. */
static int begin_ring_write(A650Engine *engine)
{
    volatile long *gate=engine->ring_users;
    if (!gate) return 1;
    long prior=_InterlockedCompareExchange(gate,0,0);
    while (prior>=0 && prior<0x7fffffffL) {
        long seen=_InterlockedCompareExchange(gate,prior+1,prior);
        if (seen==prior) return 1;
        prior=seen;
    }
    return 0;
}

static int finish_ring_write(A650Engine *engine)
{
    int result=engine->port.publish_ring(engine->port.context);
    if (engine->ring_users && _InterlockedDecrement(engine->ring_users)<0) return -1;
    return result;
}

static int submit_startup_packet(A650Engine *engine, unsigned opcode, const uint32_t *payload, unsigned count)
{
    const A650HardwarePort *port = &engine->port;
    uint32_t write = engine->write_index;
    if (!begin_ring_write(engine)) return -1;
    port->ring_cpu[write] = a650_type7_header(opcode, count);
    for (unsigned i = 0; i < count; ++i) {
        write = (write + 1u) % A650_HW_RING_WORDS;
        port->ring_cpu[write] = payload[i];
    }
    write = (write + 1u) % A650_HW_RING_WORDS;
    if (finish_ring_write(engine))
        return -1;
    if (write_wptr(engine, write, 0))
        return -1;

    for (uint32_t elapsed = 0;; elapsed += A650_GMU_POLL_US) {
        if (!gx_access(engine))
            return -1;
        const uint32_t irq = port->read_reg(port->context, A650_RBBM_INT_STATUS);
        if (irq & (A650_IRQ_CP_ERROR | A650_RBBM_HANG_DETECT))
            return -1;
        if (port->read_reg(port->context, A650_CP_RB_RPTR) == write &&
            !(port->read_reg(port->context, A650_RBBM_STATUS) & ~A650_RBBM_AHB_BUSY) &&
            !(port->read_gmu(port->context, A650_GMU_AO_GPU_CX_BUSY_STATUS) & A650_GMU_CX_BUSY_IGN_AHB)) {
            engine->write_index = write;
            return 0;
        }
        if (elapsed == A650_CP_TIMEOUT_US)
            return -1;
        port->delay_us(port->context, A650_GMU_POLL_US);
    }
}

static int engine_map(void *context, const A650Map *map)
{
    A650Engine *engine = context;
    if (engine->stage != A650_ENGINE_SQE || !engine->ring_programmed || atomic_read(&engine->faulted))
        return -1;
    return engine->port.map(engine->port.context, map);
}

static int engine_unmap(void *context, const A650Map *map, uint64_t dummy)
{
    A650Engine *engine = context;
    if (engine->stage != A650_ENGINE_SQE || !engine->ring_programmed || atomic_read(&engine->faulted))
        return -1;
    return engine->port.unmap(engine->port.context, map, dummy);
}

/* The CPU retains the full sequence. Zero is reserved for cleared writeback.
   Only one IB can be outstanding, including across a token wrap. */
static uint32_t fence_token(uint64_t sequence)
{
    return (uint32_t)((sequence - 1u) % UINT32_MAX) + 1u;
}

/* Only after retirement, under the submit lock. Never infer completion
   from RPTR. No ring writes or WPTR publication during these checks. */
static int wait_for_rptr(A650Engine *engine)
{
    const A650HardwarePort *port = &engine->port;
    for (unsigned retry = 0; ; ++retry) {
        if (atomic_read(&engine->faulted) || read_sequence(&engine->pending_sequence))
            return -1;
        if (!gx_access(engine))
            return -1;
        const uint32_t read = port->read_reg(port->context, A650_CP_RB_RPTR);
        if (read >= A650_HW_RING_WORDS)
            return -1;
        if (read == engine->write_index)
            return atomic_read(&engine->faulted) ? -1 : 0;
        if (retry == A650_RPTR_RETRIES)
            return A650_KICK_RPTR_TIMEOUT;
        port->delay_us(port->context, A650_RPTR_DELAY_US);
    }
}

static int engine_kick(void *context, const A6xxRing *ring, uint64_t sequence, uint32_t submission_id)
{
    A650Engine *engine = context;
    const A650HardwarePort *port = &engine->port;
    if (engine->stage != A650_ENGINE_SQE || !engine->ring_programmed || atomic_read(&engine->faulted) || !sequence ||
        ring->used_words != 4 || engine->write_index >= A650_HW_RING_WORDS)
        return -1;
    const int ready = wait_for_rptr(engine);
    if (ready)
        return ready;
    if (!begin_ring_write(engine)) return -1;

    const uint32_t event[] = {a650_type7_header(A650_CP_EVENT_WRITE, 4), A650_EVENT_CACHE_FLUSH_TS,
        (uint32_t)port->fence_va, (uint32_t)(port->fence_va >> 32), fence_token(sequence)};
    uint32_t write = engine->write_index;
    for (size_t i = 0; i < ring->used_words; ++i) {
        port->ring_cpu[write] = ring->words[(ring->read_pos + i) % ring->capacity];
        write = (write + 1u) % A650_HW_RING_WORDS;
    }
    for (size_t i = 0; i < sizeof(event) / sizeof(event[0]); ++i) {
        port->ring_cpu[write] = event[i];
        write = (write + 1u) % A650_HW_RING_WORDS;
    }
    if (finish_ring_write(engine) || atomic_read(&engine->faulted) || !gx_access(engine) ||
        !irq_mask_matches(engine, A650_IRQ_MASK) || atomic_read(&engine->faulted))
        return -1;

    _InterlockedExchange(&engine->pending_id, (long)submission_id);
    _InterlockedExchange64(&engine->pending_sequence, (long long)sequence);
    engine->write_index = write;
    /* The submission is irrevocable at publication. A racing ISR may already
       have reported this fence to Windows. On indeterminate delivery retain
       ownership until a matching IRQ or a quiescing close. */
    engine->unconfirmed_sequence = write_wptr(engine, write, sequence) ? sequence : 0;
    return 0;
}

static int engine_completed(void *context, uint64_t *sequence)
{
    A650Engine *engine = context;
    if (atomic_read(&engine->faulted))
        return -1;
    *sequence = read_sequence(&engine->completed_sequence);
    if (engine->unconfirmed_sequence && *sequence != engine->unconfirmed_sequence)
        return -1;
    return 0;
}

/* A void MMIO write is not a receipt. Check only the mask register, never
   the W1C status. Failure leaves close responsible for a verified disarm. */
static int program_irq_mask(A650Engine *engine, uint32_t value)
{
    const A650HardwarePort *port = &engine->port;
    port->write_reg(port->context, A650_RBBM_INT_MASK, value);
    return gx_access(engine) && irq_mask_matches(engine, value) ? 0 : -1;
}

static int engine_enable_irq(void *context)
{
    A650Engine *engine = context;
    if (engine->stage != A650_ENGINE_SQE || !engine->ring_programmed ||
        atomic_read(&engine->faulted) || !gx_access(engine))
        return -1;
    return program_irq_mask(engine, A650_IRQ_MASK) || atomic_read(&engine->faulted) ? -1 : 0;
}

static void engine_disable_irq(void *context)
{
    A650Engine *engine = context;
    if (gx_access(engine))
        engine->port.write_reg(engine->port.context, A650_RBBM_INT_MASK, 0);
}

static A650IrqResult resolve_interrupt(A650Engine *engine, uint32_t status, uint32_t *submission_id)
{
    const A650HardwarePort *port = &engine->port;
    engine->deferred_sequence = 0;
    if (atomic_read(&engine->faulted))
        return A650_IRQ_ACK;

    const uint64_t pending = read_sequence(&engine->pending_sequence);
    const uint32_t expected = pending ? fence_token(pending) : 0;
    const uint32_t observed = status & A650_IRQ_CACHE_FLUSH_TS ? port->read_fence(port->context) : 0;
    const int prior_wrap = pending > UINT32_MAX && expected == 1 && observed == UINT32_MAX;
    if ((status & A650_IRQ_CP_ERROR) || (pending && observed > expected && !prior_wrap)) {
        _InterlockedExchange(&engine->faulted, 1);
        port->write_reg(port->context, A650_RBBM_INT_MASK, 0);
        if (!pending)
            return A650_IRQ_ACK;
        *submission_id = atomic_read(&engine->pending_id);
        return A650_IRQ_FAULT;
    }
    if (!pending)
        return A650_IRQ_ACK;
    if (observed != expected) {
        engine->deferred_sequence = pending;
        return A650_IRQ_DEFERRED;
    }
    *submission_id = atomic_read(&engine->pending_id);
    _InterlockedExchange64(&engine->pending_sequence, 0);
    /* Publish retirement last so the next submission observes a free slot. */
    _InterlockedExchange64(&engine->completed_sequence, (long long)pending);
    return A650_IRQ_COMPLETE;
}

static A650IrqResult engine_interrupt(void *context, uint32_t *submission_id)
{
    A650Engine *engine = context;
    const A650HardwarePort *port = &engine->port;
    if (!gx_access(engine))
        return A650_IRQ_NONE;
    const uint32_t raw = port->read_reg(port->context, A650_RBBM_INT_STATUS);
    /* An inaccessible bank reads as all ones. Do not claim the interrupt,
       clear status, or fabricate a CP error for the pending submission. */
    if (raw == UINT32_MAX)
        return A650_IRQ_NONE;
    const uint32_t status = raw & A650_IRQ_MASK;
    if (!status)
        return A650_IRQ_NONE;
    port->write_reg(port->context, A650_RBBM_INT_CLEAR, status);
    return resolve_interrupt(engine, status, submission_id);
}

static A650IrqResult retry_interrupt(void *context, uint32_t *submission_id)
{
    A650Engine *engine = context;
    if (!engine->deferred_sequence ||
        engine->deferred_sequence != read_sequence(&engine->pending_sequence)) {
        engine->deferred_sequence = 0;
        return A650_IRQ_NONE;
    }
    /* The timestamp was acknowledged in the ISR. A newly latched CP fault
       takes precedence and must be acknowledged before masking the source. */
    if (!gx_access(engine))
        return A650_IRQ_NONE;
    const A650HardwarePort *port = &engine->port;
    const uint32_t status = port->read_reg(port->context, A650_RBBM_INT_STATUS);
    if (status == UINT32_MAX)
        return A650_IRQ_DEFERRED;
    if (status & A650_IRQ_CP_ERROR)
        port->write_reg(port->context, A650_RBBM_INT_CLEAR, A650_IRQ_CP_ERROR);
    return resolve_interrupt(engine, A650_IRQ_CACHE_FLUSH_TS | (status & A650_IRQ_CP_ERROR), submission_id);
}

int a650_engine_close(void *context)
{
    A650Engine *engine = context;
    const A650HardwarePort *port = &engine->port;
    /* A failed SQE stop can leave the engine owned after the mask was
       already cleared. Recheck the hold on every retry, not just once. */
    if (!engine->ring_programmed && engine->stage == A650_ENGINE_SQE && !gx_access(engine))
        return -1;
    if (engine->ring_programmed) {
        if (!gx_access(engine))
            return -1;
        if (program_irq_mask(engine, 0))
            return -1;
        engine->ring_programmed = 0;
    }
    while (engine->stage != A650_ENGINE_OFF) {
        if (port->stop(port->context, engine->stage))
            return -1;
        engine->stage = (A650EngineStage)(engine->stage - 1);
    }
    memset(engine, 0, sizeof(*engine));
    return 0;
}

A650EngineStartResult a650_engine_open(A650Engine *engine, const A650HardwarePort *port, A650RenderBackend *backend)
{
    return a650_engine_open_guarded(engine,port,backend,NULL);
}

A650EngineStartResult a650_engine_open_guarded(A650Engine *engine,const A650HardwarePort *port,
                                              A650RenderBackend *backend,volatile long *users)
{
    const A6xxProfile *profile = a6xx_profile_for_gpu(A6XX_GPU_A650);
    if (!engine || !backend || engine->stage != A650_ENGINE_OFF || !profile)
        return A650_START_INVALID_PORT;
    A650GmuFirmwarePlan firmware;
    A650EngineStartResult validation = a650_engine_validate_port(port, &firmware);
    if (validation != A650_START_OK)
        return validation;

    static const A650EngineStartResult failures[] = {
        A650_START_INVALID_PORT, A650_START_POWER, A650_START_SMMU,
        A650_START_GMU, A650_START_HFI, A650_START_ZAP_LOAD, A650_START_ZAP_AUTH,
        A650_START_SQE
    };
    A650EngineStartResult failure = A650_START_SQE;

    engine->port = *port;
    engine->ring_users = users;
    for (A650EngineStage stage = A650_ENGINE_POWERED; stage <= A650_ENGINE_SQE;
         stage = (A650EngineStage)(stage + 1)) {
        failure = failures[stage];
        if (stage == A650_ENGINE_SQE) {
            const A650EngineStartResult gx = wait_gx(port);
            if (gx != A650_START_OK) {
                failure = gx;
                goto failed;
            }
            if (port->prepare_sqe && port->prepare_sqe(port->context))
                goto failed;
            /* Retain ownership even if the very first readback fails. */
            engine->ring_programmed = 1;
            if (program_irq_mask(engine, 0))
                goto failed;
            port->write_reg(port->context, A650_RBBM_INT_CLEAR, A650_IRQ_MASK);
            if (port->clear_fence(port->context))
                goto failed;
            port->write_reg(port->context, A650_CP_RB_BASE, (uint32_t)port->ring_va);
            port->write_reg(port->context, A650_CP_RB_BASE_HI, (uint32_t)(port->ring_va >> 32));
            port->write_reg(port->context, A650_CP_RB_CNTL, A650_RB_CNTL_32K_NO_SHADOW);
        }
        const int started = port->start(port->context, stage, profile,
                                        stage == A650_ENGINE_GMU ? &firmware : NULL);
        if (started) {
            if (stage==A650_ENGINE_ZAP_LOADED && (started==A650_OOB_FAILED || started==A650_OOB_TIMEOUT))
                failure=started==A650_OOB_TIMEOUT ? A650_START_GX_TIMEOUT : A650_START_GX_OWNERSHIP;
            if ((stage >= A650_ENGINE_ZAP_LOADED && started == A650_LATE_START_RETAINED) ||
                (stage == A650_ENGINE_GMU && started == A650_GMU_START_RETAINED) ||
                (stage == A650_ENGINE_SMMU && started == A650_SMMU_START_RETAINED) ||
                (stage == A650_ENGINE_POWERED && started == A650_POWER_START_RETAINED))
                engine->stage = stage;
            goto failed;
        }
        engine->stage = stage;
        if (stage == A650_ENGINE_SMMU && port->bound_ring) {
            uint32_t *ring = port->bound_ring(port->context);
            if (!ring || (uintptr_t)ring % sizeof(*ring))
                goto failed;
            engine->port.ring_cpu = ring;
            engine->port.bound_ring = NULL;
        }
        if (stage == A650_ENGINE_GMU && wait_cm3(port)) {
            failure = A650_START_CM3_TIMEOUT;
            goto failed;
        }
        if (stage == A650_ENGINE_HFI) {
            failure = start_hfi_v2(port);
            if (failure != A650_START_OK)
                goto failed;
        }
        if (stage == A650_ENGINE_SQE && port->wait_sqe_ready(port->context, A650_SQE_TIMEOUT_MS))
            goto failed;
    }

    /* SQE must be ready before the engine publishes either startup packet. */
    if (!gx_access(engine)) {
        failure = A650_START_GX_OWNERSHIP;
        goto failed;
    }
    engine->write_index = port->read_reg(port->context, A650_CP_RB_WPTR);
    if (engine->write_index >= A650_HW_RING_WORDS ||
        port->read_reg(port->context, A650_CP_RB_RPTR) != engine->write_index)
        goto failed;

    /* A6xx ME_INIT: enable contexts and error reporting, with header dump
       and workarounds disabled. Secure exit runs only after ZAP auth. */
    static const uint32_t me_init[] = {0x2fu, 3u, 0x20000000u, 0u, 0u, 0u, 0u, 0u};
    static const uint32_t secure_mode = 0;
    failure = A650_START_CP_INIT;
    if (submit_startup_packet(engine, A650_CP_ME_INIT, me_init, sizeof(me_init) / sizeof(me_init[0])))
        goto failed;
    failure = A650_START_CP_SECURE_EXIT;
    if (submit_startup_packet(engine, A650_CP_SET_SECURE_MODE, &secure_mode, 1))
        goto failed;

    *backend = (A650RenderBackend){engine, engine_map, engine_unmap, engine_kick,
                                   engine_completed, a650_engine_close, engine_enable_irq, engine_disable_irq,
                                   engine_interrupt, retry_interrupt};
    return A650_START_OK;

failed:
    (void)a650_engine_close(engine);
    return failure;
}
