#include "a6xx_pnp.h"
#include <string.h>

ElishPnpResult elish_add(ElishAdapter *adapter)
{
    if (adapter->state != ELISH_PNP_NEW)
        return ELISH_PNP_STATE;
    adapter->state = ELISH_PNP_ADDED;
    return ELISH_PNP_OK;
}

ElishPnpResult elish_start(ElishAdapter *adapter, const ElishBackend *backend)
{
    ElishResources resources = {0};
    ElishPnpResult result;
    if (adapter->state != ELISH_PNP_ADDED)
        return ELISH_PNP_STATE;
    result = backend->probe(backend->context, &resources);
    if (result != ELISH_PNP_OK)
        return result;
    if (resources.chip_id != ELISH_A650_CHIP_ID)
        return ELISH_PNP_CHIP;
    if (!resources.memory_ranges || !resources.interrupts)
        return ELISH_PNP_RESOURCES;
    memset(adapter->ring_words, 0, sizeof(adapter->ring_words));
    if (a6xx_device_init(&adapter->gpu, A6XX_GPU_A650, adapter->ring_words,
                         sizeof(adapter->ring_words) / sizeof(adapter->ring_words[0])))
        return ELISH_PNP_BACKEND;
    result = backend->enable(backend->context, &resources);
    if (result != ELISH_PNP_OK) {
        backend->disable(backend->context);
        memset(&adapter->gpu, 0, sizeof(adapter->gpu));
        return result;
    }
    adapter->active_backend = *backend;
    adapter->state = ELISH_PNP_STARTED;
    return ELISH_PNP_OK;
}

ElishPnpResult elish_stop(ElishAdapter *adapter)
{
    if (adapter->state == ELISH_PNP_ADDED)
        return ELISH_PNP_OK;
    if (adapter->state != ELISH_PNP_STARTED)
        return ELISH_PNP_STATE;
    adapter->active_backend.disable(adapter->active_backend.context);
    memset(&adapter->active_backend, 0, sizeof(adapter->active_backend));
    memset(&adapter->gpu, 0, sizeof(adapter->gpu));
    adapter->state = ELISH_PNP_ADDED;
    return ELISH_PNP_OK;
}

ElishPnpResult elish_remove(ElishAdapter *adapter)
{
    ElishPnpResult result = elish_stop(adapter);
    if (result == ELISH_PNP_OK)
        adapter->state = ELISH_PNP_REMOVED;
    return result;
}
