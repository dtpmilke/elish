#ifndef ELISH_A6XX_PNP_H
#define ELISH_A6XX_PNP_H

#include "a6xx_hw.h"

#define ELISH_A650_CHIP_ID UINT32_C(0x06050002)

typedef enum ElishPnpResult {
    ELISH_PNP_OK,
    ELISH_PNP_STATE,
    ELISH_PNP_RESOURCES,
    ELISH_PNP_CHIP,
    ELISH_PNP_BACKEND
} ElishPnpResult;

typedef enum ElishPnpState {
    ELISH_PNP_NEW,
    ELISH_PNP_ADDED,
    ELISH_PNP_STARTED,
    ELISH_PNP_REMOVED
} ElishPnpState;

typedef struct ElishResources {
    uint32_t chip_id;
    uint32_t memory_ranges;
    uint32_t interrupts;
} ElishResources;

/* Caller owns storage and serializes lifecycle calls. A failed enable must
 * be safe to unwind with disable. A probe never acquires resources.
 * Backend context must remain valid until Stop or Remove. */
typedef struct ElishBackend {
    ElishPnpResult (*probe)(void *context, ElishResources *resources);
    ElishPnpResult (*enable)(void *context, const ElishResources *resources);
    void (*disable)(void *context);
    void *context;
} ElishBackend;

typedef struct ElishAdapter {
    ElishPnpState state;
    A6xxDevice gpu;
    uint32_t ring_words[64];
    ElishBackend active_backend;
} ElishAdapter;

ElishPnpResult elish_add(ElishAdapter *adapter);
ElishPnpResult elish_start(ElishAdapter *adapter, const ElishBackend *backend);
ElishPnpResult elish_stop(ElishAdapter *adapter);
ElishPnpResult elish_remove(ElishAdapter *adapter);

#endif
