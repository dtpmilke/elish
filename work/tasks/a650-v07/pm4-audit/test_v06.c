/* Audit the production poll loops and packet writer in the read-only v0.6 tree. */
#include <stdio.h>
#include <stdlib.h>
#include "../../a650-v06/src/a650_engine.c"

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL %d: %s\n", __LINE__, #x); exit(1); } } while (0)

typedef struct Probe {
    uint32_t now, ready, command, rptr, wptr;
    unsigned publishes, posts;
} Probe;

static void delay(void *context, uint32_t usec)
{
    Probe *p = context;
    p->now += usec;
}

static uint32_t read_gmu(void *context, A650GmuRegister reg)
{
    Probe *p = context;
    switch (reg) {
    case A650_GMU_DTCM_FW_VERSION: return 0x20010005;
    case A650_GMU_CM3_FW_INIT_RESULT: return p->now >= p->ready ? 0x100 : 0;
    case A650_GMU_HFI_CTRL_STATUS: return 1;
    default: abort();
    }
}

static int prepare(void *context, uint32_t *seq)
{
    (void)context;
    *seq = 0x123;
    return 0;
}

static int send_hfi(void *context, uint32_t command)
{
    ((Probe *)context)->command = command;
    CHECK(command == 0x1230010a);
    return 0;
}

static int receive(void *context, uint32_t *words, size_t capacity, size_t *count)
{
    Probe *p = context;
    *count = 0;
    if (p->now >= p->ready) {
        CHECK(capacity >= 3);
        words[0] = 0x0001037e;
        words[1] = p->command;
        words[2] = 0;
        *count = 3;
    }
    return 0;
}

static uint32_t read_reg(void *context, uint32_t reg)
{
    CHECK(reg == A650_CP_RB_RPTR);
    return ((Probe *)context)->rptr;
}

static int publish(void *context)
{
    ++((Probe *)context)->publishes;
    return 0;
}

static void write_reg(void *context, uint32_t reg, uint32_t value)
{
    Probe *p = context;
    CHECK(reg == A650_CP_RB_WPTR && p->publishes == 1);
    p->wptr = value;
    ++p->posts;
}

int main(void)
{
    Probe p = {0};
    uint32_t buffer[A650_HW_RING_WORDS] = {0};
    A650Engine engine = {0};
    A650HardwarePort *port = &engine.port;
    port->context = &p;
    port->delay_us = delay;
    port->read_gmu = read_gmu;
    port->prepare_hfi = prepare;
    port->send_hfi = send_hfi;
    port->receive_hfi = receive;
    p.ready = 10000;
    CHECK(wait_cm3(port) == 0 && p.now == 10000);
    p.now = 0;
    CHECK(start_hfi_v2(port) == A650_START_OK && p.now == 10000);
    p.ready = 20000;
    p.now = 0;
    CHECK(wait_cm3(port) == -1 && p.now == 10000);
    p.now = 0;
    CHECK(start_hfi_v2(port) == A650_START_HFI_ACK_TIMEOUT && p.now == 10000);
    puts("v0.6: CM3 and HFI ACK available at 10ms pass; both available at 20ms time out at 10ms");

    CHECK(a650_type7_header(0x48, 8) == 0x70c80008);
    CHECK(a650_type7_header(0x66, 1) == 0x70e60001);
    CHECK(a650_type7_header(0x3f, 3) == 0x70bf8003);
    CHECK(a650_type7_header(0x46, 4) == 0x70460004);
    uint32_t ib[] = {a650_type7_header(0x3f, 3), 0x1000, 1, 0x80};
    A6xxRing ring = {.words = ib, .capacity = 4, .used_words = 4};
    engine.stage = A650_ENGINE_SQE;
    engine.ring_programmed = 1;
    engine.write_index = A650_HW_RING_WORDS - 2;
    p.rptr = engine.write_index;
    port->ring_cpu = buffer;
    port->fence_va = UINT64_C(0x1234567800);
    port->read_reg = read_reg;
    port->write_reg = write_reg;
    port->publish_ring = publish;
    CHECK(engine_kick(&engine, &ring, UINT32_MAX, 42) == 0);
    const uint32_t expected[] = {0x70bf8003, 0x1000, 1, 0x80, 0x70460004, 0x80000004,
                                 0x34567800, 0x12, UINT32_MAX};
    for (size_t i = 0; i < sizeof(expected) / sizeof(expected[0]); ++i)
        CHECK(buffer[(p.rptr + i) % A650_HW_RING_WORDS] == expected[i]);
    CHECK(p.wptr == 7 && p.posts == 1 && p.publishes == 1);
    engine.pending_sequence = 0;
    p.rptr = p.wptr;
    CHECK(engine_kick(&engine, &ring, UINT64_C(0x100000000), 43) == -1 && p.posts == 1);
    puts("v0.6: verified four type-7 headers, wrapped 9-DWORD submit, 64-bit fence address");
    puts("v0.6: sequence 0xffffffff is submitted, 0x100000000 is rejected before doorbell");
    return 0;
}
