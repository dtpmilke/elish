#ifndef A650_IRQ_H
#define A650_IRQ_H

#include <stddef.h>
#include <stdint.h>

typedef enum {
    A650_RESOURCE_UNSUPPORTED = 0,
    A650_RESOURCE_MEMORY,
    A650_RESOURCE_LEVEL_IRQ
} A650ResourceKind;

typedef struct {
    uint64_t base;
    uint64_t length;
} A650MemoryResource;

typedef struct {
    uint32_t vector;
    uint32_t level;
    uint64_t affinity;
    uint16_t group;
} A650LineInterrupt;

/* One _CRS descriptor annotated by the corresponding RESI RESOURCE row. */
typedef struct {
    const char *role;
    const char *owner;
    A650ResourceKind kind;
    union {
        A650MemoryResource memory;
        uint32_t gsi;
    } raw;
} A650FirmwareResource;

/* Record the original list index before performing any normalization. */
typedef struct {
    size_t descriptor_index;
    A650ResourceKind kind;
    union {
        A650MemoryResource memory;
        A650LineInterrupt irq;
    } value;
} A650PnpResource;

typedef struct {
    size_t descriptor_index;
    uint32_t raw_gsi;
    A650LineInterrupt translated;
} A650GfxInterrupt;

typedef enum {
    A650_IRQ_OK = 0,
    A650_IRQ_INVALID_ARGUMENT,
    A650_IRQ_MISSING_GFX,
    A650_IRQ_DESYNCHRONIZED,
    A650_IRQ_AMBIGUOUS
} A650IrqResult;

/* Complete arrays in descriptor order from the same GPU0 resource assignment.
 * Firmware rows are expected to be validated _CRS/RESI data from that GPU0.
 * A non-null output is cleared on every failure.
 */
A650IrqResult a650_find_gfx_interrupt(
    const A650FirmwareResource *firmware, size_t firmware_count,
    const A650PnpResource *raw, size_t raw_count,
    const A650PnpResource *translated, size_t translated_count,
    A650GfxInterrupt *out);

#endif
