#include "a650_engine.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(expr) do { if (!(expr)) { \
    fprintf(stderr, "FAIL at line %d: %s\n", __LINE__, #expr); exit(1); \
} } while (0)

static unsigned start_attempts;
static uint32_t ring[A650_HW_RING_WORDS];
static uint32_t *unexpected_ring(void *ctx) { (void)ctx; abort(); }
static uint8_t image[A650_GMU_FW_MAX_BYTES];

static int reject_power(void *ctx, A650EngineStage stage, const A6xxProfile *profile,
                        const A650GmuFirmwarePlan *plan)
{
    CHECK(ctx == &start_attempts && stage == A650_ENGINE_POWERED && profile && !plan);
    ++start_attempts;
    return -1;
}

/* Every other callback is a tripwire. None is allowed on the paths under test. */
static int wait_sqe(void *ctx, uint32_t ms) { abort(); }
static uint32_t read_gmu(void *ctx, A650GmuRegister reg) { abort(); }
static void delay(void *ctx, uint32_t us) { abort(); }
static int prepare(void *ctx, A650HfiPlan *plan) { abort(); }
static int send_packet(void *ctx, const uint32_t *packet, size_t words) { abort(); }
static int receive(void *ctx, uint32_t *words, size_t cap, size_t *count) { abort(); }
static int stop(void *ctx, A650EngineStage stage) { abort(); }
static int map(void *ctx, const A650Map *mapping) { abort(); }
static int unmap(void *ctx, const A650Map *mapping, uint64_t dummy) { abort(); }
static uint32_t read_reg(void *ctx, uint32_t reg) { abort(); }
static void write_reg(void *ctx, uint32_t reg, uint32_t value) { abort(); }
static int sync_buffer(void *ctx) { abort(); }
static uint32_t read_fence(void *ctx) { abort(); }

static unsigned rejected;

static void expect_rejection(const char *name, const A650HardwarePort *port,
                             A650EngineStartResult expected)
{
    A650Engine engine = {0};
    A650RenderBackend backend = {0};
    A650GmuFirmwarePlan plan;
    memset(&plan, 0x55, sizeof(plan));
    A650EngineStartResult checked = a650_engine_validate_port(port, &plan);
    A650EngineStartResult opened = a650_engine_open(&engine, port, &backend);
    if (checked != expected || opened != expected) {
        fprintf(stderr, "%s: validate=%d, open=%d, expected=%d\n",
                name, checked, opened, expected);
        exit(1);
    }
    CHECK(!plan.image && !plan.image_bytes && !plan.payload_count && !plan.reservation_count);
    CHECK(!start_attempts && engine.stage == A650_ENGINE_OFF && !engine.port.start && !backend.kick);
    ++rejected;
}

int main(int argc, char **argv)
{
    CHECK(argc == 2);
    FILE *file = NULL;
    CHECK(fopen_s(&file, argv[1], "rb") == 0 && file);
    size_t bytes = fread(image, 1, sizeof(image), file);
    CHECK(bytes > 1 && fgetc(file) == EOF && !ferror(file));
    CHECK(fclose(file) == 0);

    const A650HardwarePort complete = {
        .context = &start_attempts, .ring_cpu = ring, .ring_va = 0x200000,
        .fence_va = 0x210000, .gmu_image = image, .gmu_image_bytes = bytes,
        .start = reject_power, .wait_sqe_ready = wait_sqe, .read_gmu = read_gmu,
        .delay_us = delay, .prepare_hfi = prepare, .send_hfi = send_packet,
        .receive_hfi = receive, .stop = stop, .map = map, .unmap = unmap,
        .read_reg = read_reg, .write_reg = write_reg, .clear_fence = sync_buffer,
        .read_fence = read_fence, .publish_ring = sync_buffer, .confirm_gx_hold = sync_buffer,
    };

#define REJECT(field, value, result) do { \
    A650HardwarePort partial = complete; partial.field = (value); \
    expect_rejection(#field, &partial, result); \
} while (0)
#define MISSING(field) REJECT(field, NULL, A650_START_INVALID_PORT)

    expect_rejection("NULL port", NULL, A650_START_INVALID_PORT);
    MISSING(start);
    MISSING(stop);
    MISSING(map);
    MISSING(unmap);
    MISSING(wait_sqe_ready);
    MISSING(read_gmu);
    MISSING(delay_us);
    MISSING(prepare_hfi);
    MISSING(send_hfi);
    MISSING(receive_hfi);
    MISSING(read_reg);
    MISSING(write_reg);
    MISSING(clear_fence);
    MISSING(read_fence);
    MISSING(publish_ring);
    MISSING(confirm_gx_hold);
    MISSING(ring_cpu);
    REJECT(bound_ring, unexpected_ring, A650_START_INVALID_PORT);
    REJECT(ring_va, 0, A650_START_INVALID_PORT);
    REJECT(fence_va, complete.ring_va, A650_START_INVALID_PORT);
    REJECT(ring_va, A650_APERTURE_BASE, A650_START_INVALID_PORT);
    REJECT(gmu_image, NULL, A650_START_GMU_FIRMWARE);
    REJECT(gmu_image_bytes, 0, A650_START_GMU_FIRMWARE);
    REJECT(gmu_image_bytes, bytes - 1, A650_START_GMU_FIRMWARE);

    A650Engine engine = {0};
    A650RenderBackend backend = {0};
    A650GmuFirmwarePlan plan;
    CHECK(a650_engine_validate_port(&complete, NULL) == A650_START_INVALID_PORT);
    CHECK(a650_engine_open(NULL, &complete, &backend) == A650_START_INVALID_PORT);
    CHECK(a650_engine_open(&engine, &complete, NULL) == A650_START_INVALID_PORT);
    CHECK(a650_engine_validate_port(&complete, &plan) == A650_START_OK);
    CHECK(plan.image == image && plan.image_bytes == bytes && plan.payload_count && plan.reservation_count);
    CHECK(!start_attempts);
    CHECK(a650_engine_open(&engine, &complete, &backend) == A650_START_POWER);
    CHECK(start_attempts == 1 && !backend.kick && engine.stage == A650_ENGINE_OFF && !engine.port.start);
    printf("PASS %u rejected ports, preflight and open: zero callbacks\n", rejected);
    printf("PASS GMU plan (%zu bytes), zero callbacks; valid port open returned POWER on first callback\n", bytes);
    return 0;
}
