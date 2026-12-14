#include "a650_irq.h"

#include <string.h>

static int matches_firmware(const A650FirmwareResource *firmware,
                            const A650PnpResource *raw,
                            const A650PnpResource *translated,
                            size_t index)
{
    if (raw->descriptor_index != index || translated->descriptor_index != index ||
        raw->kind != firmware->kind || translated->kind != firmware->kind)
        return 0;

    switch (firmware->kind) {
    case A650_RESOURCE_MEMORY:
        return firmware->raw.memory.length != 0 &&
               raw->value.memory.base == firmware->raw.memory.base &&
               raw->value.memory.length == firmware->raw.memory.length &&
               translated->value.memory.length == firmware->raw.memory.length;
    case A650_RESOURCE_LEVEL_IRQ:
        return raw->value.irq.vector == firmware->raw.gsi &&
               translated->value.irq.vector != 0 && translated->value.irq.affinity != 0;
    default:
        return 0;
    }
}

A650IrqResult a650_find_gfx_interrupt(
    const A650FirmwareResource *firmware, size_t firmware_count,
    const A650PnpResource *raw, size_t raw_count,
    const A650PnpResource *translated, size_t translated_count,
    A650GfxInterrupt *out)
{
    if (out == NULL)
        return A650_IRQ_INVALID_ARGUMENT;
    const A650GfxInterrupt empty = {0};
    *out = empty;
    if (firmware == NULL || raw == NULL || translated == NULL)
        return A650_IRQ_INVALID_ARGUMENT;
    if (firmware_count != raw_count || firmware_count != translated_count)
        return A650_IRQ_DESYNCHRONIZED;

    size_t gfx_index = firmware_count;
    for (size_t index = 0; index < firmware_count; ++index) {
        const A650FirmwareResource *entry = &firmware[index];
        if (entry->role == NULL || entry->owner == NULL ||
            !matches_firmware(entry, &raw[index], &translated[index], index))
            return A650_IRQ_DESYNCHRONIZED;

        if (strcmp(entry->role, "GFX_INTERRUPT") != 0)
            continue;
        if (entry->kind != A650_RESOURCE_LEVEL_IRQ || strcmp(entry->owner, "GRAPHICS") != 0)
            return A650_IRQ_DESYNCHRONIZED;
        if (gfx_index != firmware_count)
            return A650_IRQ_AMBIGUOUS;
        gfx_index = index;
    }
    if (gfx_index == firmware_count)
        return A650_IRQ_MISSING_GFX;

    const uint32_t gfx_gsi = raw[gfx_index].value.irq.vector;
    const A650LineInterrupt gfx_irq = translated[gfx_index].value.irq;
    for (size_t index = 0; index < firmware_count; ++index) {
        if (index == gfx_index || raw[index].kind != A650_RESOURCE_LEVEL_IRQ)
            continue;
        const A650LineInterrupt *other_irq = &translated[index].value.irq;
        if (raw[index].value.irq.vector == gfx_gsi ||
            (other_irq->vector == gfx_irq.vector && other_irq->group == gfx_irq.group))
            return A650_IRQ_AMBIGUOUS;
    }

    out->descriptor_index = gfx_index;
    out->raw_gsi = gfx_gsi;
    out->translated = gfx_irq;
    return A650_IRQ_OK;
}
