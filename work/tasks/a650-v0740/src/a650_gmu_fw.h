#ifndef ELISH_A650_GMU_FW_H
#define ELISH_A650_GMU_FW_H

#include <stddef.h>
#include <stdint.h>

#define A650_GMU_FW_MAX_BYTES 0x20000u
#define A650_GMU_FW_MAX_BLOCKS 16u

typedef enum A650GmuFwRegion {
    A650_GMU_FW_ITCM,
    A650_GMU_FW_DTCM,
    A650_GMU_FW_ICACHE,
    A650_GMU_FW_DUMMY,
    A650_GMU_FW_REGION_COUNT
} A650GmuFwRegion;

typedef struct A650GmuFwBlock {
    A650GmuFwRegion region;
    uint32_t offset;
    uint32_t bytes;
    uint32_t image_offset;
} A650GmuFwBlock;

typedef struct A650GmuFirmwarePlan {
    const uint8_t *image;
    size_t image_bytes;
    size_t reservation_count;
    size_t payload_count;
    A650GmuFwBlock reservations[A650_GMU_FW_MAX_BLOCKS];
    A650GmuFwBlock payloads[A650_GMU_FW_MAX_BLOCKS];
} A650GmuFirmwarePlan;

/* The caller keeps image immutable until the synchronous GMU start returns. */
int a650_gmu_fw_plan(const uint8_t *image, size_t bytes, A650GmuFirmwarePlan *out);

typedef struct A650GmuUploadTarget {
    void *context;
    size_t capacity[A650_GMU_FW_REGION_COUNT];
    void (*write)(void *context, const A650GmuFwBlock *block, const uint8_t *data);
} A650GmuUploadTarget;

/* The caller holds CM3 in reset and owns all mappings throughout the upload. */
int a650_gmu_fw_upload(const A650GmuFirmwarePlan *plan, const A650GmuUploadTarget *target);

#endif
