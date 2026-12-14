#include "../src/a6xx_pnp.h"
#include <stdio.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #x); return 1; } } while (0)

typedef struct Mock {
    ElishResources resources;
    ElishPnpResult probe_result;
    ElishPnpResult enable_result;
    unsigned enables;
    unsigned disables;
    int held;
} Mock;

static ElishPnpResult probe(void *context, ElishResources *resources)
{
    Mock *mock = context;
    *resources = mock->resources;
    return mock->probe_result;
}

static ElishPnpResult enable(void *context, const ElishResources *resources)
{
    Mock *mock = context;
    if (mock->held || resources->chip_id != ELISH_A650_CHIP_ID)
        return ELISH_PNP_STATE;
    ++mock->enables;
    mock->held = 1;
    return mock->enable_result;
}

static void disable(void *context)
{
    Mock *mock = context;
    ++mock->disables;
    mock->held = 0;
}

int main(void)
{
    Mock mock = {{ELISH_A650_CHIP_ID, 1, 1}, ELISH_PNP_OK, ELISH_PNP_OK, 0, 0, 0};
    const ElishBackend backend = {probe, enable, disable, &mock};
    ElishAdapter adapter = {0};
    CHECK(elish_start(&adapter, &backend) == ELISH_PNP_STATE);
    CHECK(elish_add(&adapter) == ELISH_PNP_OK);
    CHECK(elish_add(&adapter) == ELISH_PNP_STATE);
    mock.probe_result = ELISH_PNP_BACKEND;
    CHECK(elish_start(&adapter, &backend) == ELISH_PNP_BACKEND);
    mock.probe_result = ELISH_PNP_OK;
    mock.resources.chip_id ^= 1;
    CHECK(elish_start(&adapter, &backend) == ELISH_PNP_CHIP);
    mock.resources.chip_id = ELISH_A650_CHIP_ID;
    mock.resources.interrupts = 0;
    CHECK(elish_start(&adapter, &backend) == ELISH_PNP_RESOURCES);
    CHECK(mock.enables == 0 && mock.disables == 0);
    mock.resources.interrupts = 1;
    mock.enable_result = ELISH_PNP_BACKEND;
    CHECK(elish_start(&adapter, &backend) == ELISH_PNP_BACKEND);
    CHECK(adapter.state == ELISH_PNP_ADDED && adapter.gpu.profile == NULL);
    CHECK(mock.enables == 1 && mock.disables == 1 && !mock.held);
    mock.enable_result = ELISH_PNP_OK;
    CHECK(elish_start(&adapter, &backend) == ELISH_PNP_OK);
    CHECK(adapter.gpu.profile->gpu_id == A6XX_GPU_A650);
    CHECK(adapter.gpu.ring.words == adapter.ring_words && mock.held);
    CHECK(elish_start(&adapter, &backend) == ELISH_PNP_STATE);
    CHECK(elish_stop(&adapter) == ELISH_PNP_OK);
    CHECK(elish_stop(&adapter) == ELISH_PNP_OK);
    CHECK(mock.disables == 2 && adapter.gpu.ring.words == NULL);
    CHECK(elish_start(&adapter, &backend) == ELISH_PNP_OK);
    CHECK(elish_remove(&adapter) == ELISH_PNP_OK);
    CHECK(elish_remove(&adapter) == ELISH_PNP_STATE);
    CHECK(elish_start(&adapter, &backend) == ELISH_PNP_STATE);
    CHECK(adapter.state == ELISH_PNP_REMOVED && mock.disables == 3 && !mock.held);
    CHECK(elish_add(&adapter) == ELISH_PNP_STATE);
    puts("PASS: mock PnP failure, rollback, stop/restart and removal");
    return 0;
}
