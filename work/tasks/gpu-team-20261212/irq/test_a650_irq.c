#include "a650_irq.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const A650FirmwareResource ssd3[] = {
    {"MDP_REGS",        "DISPLAY",  A650_RESOURCE_MEMORY,    {.memory = {0x0ae00000, 0x140000}}},
    {"DP_PHY_REGS",     "DISPLAY",  A650_RESOURCE_MEMORY,    {.memory = {0x088e0000, 0x0f4000}}},
    {"VSYNC_INTERRUPT", "DISPLAY",  A650_RESOURCE_LEVEL_IRQ, {.gsi = 0x073}},
    {"GFX_REGS",        "GRAPHICS", A650_RESOURCE_MEMORY,    {.memory = {0x03d00000, 0x040000}}},
    {"GFX_REG_CONT",    "GRAPHICS", A650_RESOURCE_MEMORY,    {.memory = {0x03d60000, 0x03f000}}},
    {"GFX_INTERRUPT",   "GRAPHICS", A650_RESOURCE_LEVEL_IRQ, {.gsi = 0x14c}},
    {"GPU_PDC_SEQ_MEM", "GRAPHICS", A650_RESOURCE_MEMORY,    {.memory = {0x0b290000, 0x00ffff}}},
    {"GPU_PDC_REGS",    "GRAPHICS", A650_RESOURCE_MEMORY,    {.memory = {0x0b490000, 0x010000}}},
    {"GPU_CC",          "GRAPHICS", A650_RESOURCE_MEMORY,    {.memory = {0x03d90000, 0x009000}}},
    {"GPU_RPMH_CPRF",   "GRAPHICS", A650_RESOURCE_MEMORY,    {.memory = {0x0c200000, 0x00ffff}}},
    {"GPU_RSCC",        "GRAPHICS", A650_RESOURCE_MEMORY,    {.memory = {0x03de0000, 0x010000}}},
    {"VIDEO_REGS",      "VIDEO",    A650_RESOURCE_MEMORY,    {.memory = {0x0aa00000, 0x200000}}},
    {"VIDC_INTERRUPT",  "VIDEO",    A650_RESOURCE_LEVEL_IRQ, {.gsi = 0x0ce}},
    {"VIDC_WD_INTERRUPT", "VIDEO",  A650_RESOURCE_LEVEL_IRQ, {.gsi = 0x0cf}},
};

enum { RESOURCE_COUNT = sizeof(ssd3) / sizeof(ssd3[0]), VSYNC = 2, GFX = 5, VIDEO = 12 };

static void make_pnp(const A650FirmwareResource *firmware, size_t count,
                     A650PnpResource *raw, A650PnpResource *translated)
{
    for (size_t i = 0; i < count; ++i) {
        A650PnpResource bus = {0};
        A650PnpResource system = {0};
        bus.descriptor_index = system.descriptor_index = i;
        bus.kind = system.kind = firmware[i].kind;
        if (bus.kind == A650_RESOURCE_MEMORY) {
            bus.value.memory = system.value.memory = firmware[i].raw.memory;
            system.value.memory.base += UINT64_C(0x100000000);
        } else {
            bus.value.irq.vector = firmware[i].raw.gsi;
            system.value.irq = (A650LineInterrupt){0x80u + (uint32_t)i, 7, UINT64_C(1) << 40, 2};
        }
        raw[i] = bus;
        translated[i] = system;
    }
}

static void expect(const char *label, A650IrqResult wanted,
                   const A650FirmwareResource *firmware, size_t firmware_count,
                   const A650PnpResource *raw, size_t raw_count,
                   const A650PnpResource *translated, size_t translated_count,
                   size_t wanted_index)
{
    A650GfxInterrupt out = {1, 1, {1, 1, 1, 1}};
    const A650IrqResult actual = a650_find_gfx_interrupt(
        firmware, firmware_count, raw, raw_count, translated, translated_count, &out);
    if (actual != wanted) {
        fprintf(stderr, "FAIL %s: status=%d expected=%d\n", label, (int)actual, (int)wanted);
        exit(EXIT_FAILURE);
    }

    const A650LineInterrupt empty = {0};
    const A650LineInterrupt wanted_irq = wanted == A650_IRQ_OK ? translated[wanted_index].value.irq : empty;
    const uint32_t wanted_gsi = wanted == A650_IRQ_OK ? firmware[wanted_index].raw.gsi : 0;
    if (out.descriptor_index != wanted_index || out.raw_gsi != wanted_gsi ||
        out.translated.vector != wanted_irq.vector || out.translated.level != wanted_irq.level ||
        out.translated.affinity != wanted_irq.affinity || out.translated.group != wanted_irq.group) {
        fprintf(stderr, "FAIL %s: incorrect or uncleared output\n", label);
        exit(EXIT_FAILURE);
    }
    printf("PASS %s\n", label);
}

int main(void)
{
    A650FirmwareResource firmware[RESOURCE_COUNT];
    A650PnpResource raw[RESOURCE_COUNT];
    A650PnpResource translated[RESOURCE_COUNT];
    memcpy(firmware, ssd3, sizeof(firmware));
    make_pnp(firmware, RESOURCE_COUNT, raw, translated);

    expect("SSD3 positions; use translated fields", A650_IRQ_OK,
           firmware, RESOURCE_COUNT, raw, RESOURCE_COUNT, translated, RESOURCE_COUNT, GFX);
    expect("missing raw list", A650_IRQ_INVALID_ARGUMENT,
           firmware, RESOURCE_COUNT, NULL, 0, translated, RESOURCE_COUNT, 0);
    expect("truncated translated list", A650_IRQ_DESYNCHRONIZED,
           firmware, RESOURCE_COUNT, raw, RESOURCE_COUNT, translated, RESOURCE_COUNT - 1u, 0);
    expect("truncated RESI/CRS table", A650_IRQ_DESYNCHRONIZED,
           firmware, RESOURCE_COUNT - 1u, raw, RESOURCE_COUNT, translated, RESOURCE_COUNT, 0);

    const A650PnpResource saved_gfx = translated[GFX];
    const A650PnpResource saved_vsync = translated[VSYNC];
    translated[GFX] = saved_vsync;
    translated[VSYNC] = saved_gfx;
    expect("translated IRQs reordered", A650_IRQ_DESYNCHRONIZED,
           firmware, RESOURCE_COUNT, raw, RESOURCE_COUNT, translated, RESOURCE_COUNT, 0);
    translated[VSYNC] = saved_vsync;
    translated[GFX] = saved_gfx;
    translated[GFX].kind = A650_RESOURCE_UNSUPPORTED;
    expect("unsupported translated IRQ descriptor", A650_IRQ_DESYNCHRONIZED,
           firmware, RESOURCE_COUNT, raw, RESOURCE_COUNT, translated, RESOURCE_COUNT, 0);
    translated[GFX] = saved_gfx;
    translated[GFX].value.irq.affinity = 0;
    expect("translated GFX lacks affinity", A650_IRQ_DESYNCHRONIZED,
           firmware, RESOURCE_COUNT, raw, RESOURCE_COUNT, translated, RESOURCE_COUNT, 0);
    translated[GFX] = saved_gfx;
    translated[GFX].value.irq.vector = 0;
    expect("translated GFX lacks vector", A650_IRQ_DESYNCHRONIZED,
           firmware, RESOURCE_COUNT, raw, RESOURCE_COUNT, translated, RESOURCE_COUNT, 0);
    translated[GFX] = saved_gfx;
    translated[0].value.memory.length++;
    expect("translated memory length changed", A650_IRQ_DESYNCHRONIZED,
           firmware, RESOURCE_COUNT, raw, RESOURCE_COUNT, translated, RESOURCE_COUNT, 0);
    translated[0].value.memory.length--;
    raw[0].value.memory.base++;
    expect("raw memory base differs from CRS", A650_IRQ_DESYNCHRONIZED,
           firmware, RESOURCE_COUNT, raw, RESOURCE_COUNT, translated, RESOURCE_COUNT, 0);
    raw[0].value.memory.base--;
    raw[GFX].value.irq.vector = raw[VSYNC].value.irq.vector;
    expect("VSYNC raw IRQ substituted for GFX", A650_IRQ_DESYNCHRONIZED,
           firmware, RESOURCE_COUNT, raw, RESOURCE_COUNT, translated, RESOURCE_COUNT, 0);
    raw[GFX].value.irq.vector = firmware[GFX].raw.gsi;

    firmware[GFX].role = "INVALID_INTERRUPT";
    expect("raw GSI present with no GFX role", A650_IRQ_MISSING_GFX,
           firmware, RESOURCE_COUNT, raw, RESOURCE_COUNT, translated, RESOURCE_COUNT, 0);
    firmware[GFX] = ssd3[GFX];
    firmware[GFX].owner = "VIDEO";
    expect("GFX role under wrong owner", A650_IRQ_DESYNCHRONIZED,
           firmware, RESOURCE_COUNT, raw, RESOURCE_COUNT, translated, RESOURCE_COUNT, 0);
    firmware[GFX] = ssd3[GFX];
    firmware[0].role = firmware[GFX].role;
    firmware[0].owner = firmware[GFX].owner;
    expect("GFX role bound to memory", A650_IRQ_DESYNCHRONIZED,
           firmware, RESOURCE_COUNT, raw, RESOURCE_COUNT, translated, RESOURCE_COUNT, 0);
    firmware[0] = ssd3[0];
    firmware[VIDEO].role = firmware[GFX].role;
    firmware[VIDEO].owner = firmware[GFX].owner;
    expect("duplicate GFX role", A650_IRQ_AMBIGUOUS,
           firmware, RESOURCE_COUNT, raw, RESOURCE_COUNT, translated, RESOURCE_COUNT, 0);
    firmware[VIDEO] = ssd3[VIDEO];
    firmware[VIDEO].raw.gsi = raw[VIDEO].value.irq.vector = firmware[GFX].raw.gsi;
    expect("duplicate raw GFX GSI", A650_IRQ_AMBIGUOUS,
           firmware, RESOURCE_COUNT, raw, RESOURCE_COUNT, translated, RESOURCE_COUNT, 0);
    firmware[VIDEO] = ssd3[VIDEO];
    raw[VIDEO].value.irq.vector = firmware[VIDEO].raw.gsi;
    translated[VIDEO].value.irq.vector = translated[GFX].value.irq.vector;
    expect("duplicate translated GFX group and vector", A650_IRQ_AMBIGUOUS,
           firmware, RESOURCE_COUNT, raw, RESOURCE_COUNT, translated, RESOURCE_COUNT, 0);

    const A650FirmwareResource non_gfx[] = {ssd3[VSYNC], ssd3[VIDEO], ssd3[VIDEO + 1]};
    make_pnp(non_gfx, 3, raw, translated);
    expect("only VSYNC and VIDEO interrupts", A650_IRQ_MISSING_GFX,
           non_gfx, 3, raw, 3, translated, 3, 0);

    firmware[GFX] = ssd3[VIDEO];
    firmware[VIDEO] = ssd3[GFX];
    firmware[VIDEO].raw.gsi = 0x24cu;
    make_pnp(firmware, RESOURCE_COUNT, raw, translated);
    expect("GFX role at a different index with a new GSI and vector", A650_IRQ_OK,
           firmware, RESOURCE_COUNT, raw, RESOURCE_COUNT, translated, RESOURCE_COUNT, VIDEO);

    return EXIT_SUCCESS;
}
