#include "a650_gmu_fw.h"

#define GMU_HEADER_BYTES 16u
#define GMU_PAYLOAD_MARKER UINT32_C(0xefbeadde)
#define GMU_RESERVATION 1u
#define GMU_DUMMY_RESERVATION 7u

typedef struct GmuRegion {
    A650GmuFwRegion id;
    uint32_t address;
    uint32_t bytes;
} GmuRegion;

/* These are GMU virtual addresses, not CPU physical addresses. */
static const GmuRegion regions[] = {
    { A650_GMU_FW_ITCM,   0x00000000, 0x00004000 },
    { A650_GMU_FW_DTCM,   0x10004000, 0x00004000 },
    { A650_GMU_FW_ICACHE, 0x00004000, 0x00ffc000 },
    { A650_GMU_FW_DUMMY,  0x60000000, 0x00001000 },
};

static uint32_t ReadLe32(const uint8_t *bytes)
{
    return (uint32_t)bytes[0] | ((uint32_t)bytes[1] << 8) |
           ((uint32_t)bytes[2] << 16) | ((uint32_t)bytes[3] << 24);
}

static int ResolveBlock(uint32_t address, uint32_t bytes, A650GmuFwBlock *out)
{
    if (!bytes || ((address | bytes) & 3u))
        return -1;
    for (size_t i = 0; i < sizeof(regions) / sizeof(regions[0]); ++i) {
        const GmuRegion *region = &regions[i];
        if (address < region->address || bytes > region->bytes)
            continue;
        const uint32_t offset = address - region->address;
        if (offset > region->bytes - bytes)
            continue;
        out->region = region->id;
        out->offset = offset;
        out->bytes = bytes;
        return 0;
    }
    return -1;
}

static int AppendPayload(A650GmuFirmwarePlan *plan, const A650GmuFwBlock *block)
{
    if (plan->payload_count == A650_GMU_FW_MAX_BLOCKS)
        return -1;
    for (size_t i = 0; i < plan->payload_count; ++i) {
        const A650GmuFwBlock *previous = &plan->payloads[i];
        if (previous->region == block->region &&
            previous->offset < block->offset + block->bytes &&
            block->offset < previous->offset + previous->bytes)
            return -1;
    }
    plan->payloads[plan->payload_count++] = *block;
    return 0;
}

static int IsReserved(const A650GmuFirmwarePlan *plan, const A650GmuFwBlock *payload)
{
    for (size_t i = 0; i < plan->reservation_count; ++i) {
        const A650GmuFwBlock *reservation = &plan->reservations[i];
        if (reservation->region == payload->region && reservation->offset <= payload->offset &&
            payload->offset + payload->bytes <= reservation->offset + reservation->bytes)
            return 1;
    }
    return 0;
}

int a650_gmu_fw_plan(const uint8_t *image, size_t bytes, A650GmuFirmwarePlan *out)
{
    A650GmuFirmwarePlan plan = {0};
    *out = plan;
    if (!image || bytes < GMU_HEADER_BYTES || bytes > A650_GMU_FW_MAX_BYTES)
        return -1;

    size_t position = 0;
    while (position < bytes) {
        if (bytes - position < GMU_HEADER_BYTES)
            return -1;
        const uint8_t *header = image + position;
        const uint32_t address = ReadLe32(header);
        const uint32_t size = ReadLe32(header + 4);
        const uint32_t type = ReadLe32(header + 8);
        const uint32_t value = ReadLe32(header + 12);
        A650GmuFwBlock block = {0};
        position += GMU_HEADER_BYTES;

        if (size > bytes - position || ResolveBlock(address, size ? size : value, &block))
            return -1;
        if (size) {
            if (type != GMU_PAYLOAD_MARKER || value != GMU_PAYLOAD_MARKER)
                return -1;
            block.image_offset = (uint32_t)position;
            if (AppendPayload(&plan, &block))
                return -1;
        } else {
            const uint32_t expected_type = block.region == A650_GMU_FW_DUMMY ? GMU_DUMMY_RESERVATION : GMU_RESERVATION;
            if (type != expected_type || plan.reservation_count == A650_GMU_FW_MAX_BLOCKS)
                return -1;
            /* Reservations can overlap. They describe coverage, not copies. */
            plan.reservations[plan.reservation_count++] = block;
        }
        position += size;
    }

    int has_entry = 0, has_dtcm = 0;
    for (size_t i = 0; i < plan.payload_count; ++i) {
        const A650GmuFwBlock *block = &plan.payloads[i];
        if (!IsReserved(&plan, block))
            return -1;
        has_entry |= block->region == A650_GMU_FW_ITCM && block->offset == 0;
        has_dtcm |= block->region == A650_GMU_FW_DTCM;
    }
    if (!has_entry || !has_dtcm)
        return -1;
    plan.image = image;
    plan.image_bytes = bytes;
    *out = plan;
    return 0;
}

int a650_gmu_fw_upload(const A650GmuFirmwarePlan *plan, const A650GmuUploadTarget *target)
{
    if (!plan || !plan->image || !target || !target->write || !plan->payload_count ||
        plan->payload_count > A650_GMU_FW_MAX_BLOCKS)
        return -1;

    /* Check every destination before the first MMIO or DMA write. */
    for (size_t i = 0; i < plan->payload_count; ++i) {
        const A650GmuFwBlock *block = &plan->payloads[i];
        if ((unsigned)block->region >= A650_GMU_FW_REGION_COUNT ||
            !block->bytes || ((block->offset | block->bytes | block->image_offset) & 3u) ||
            block->bytes > plan->image_bytes || block->image_offset > plan->image_bytes - block->bytes)
            return -1;
        const size_t capacity = target->capacity[block->region];
        if (block->bytes > capacity || block->offset > capacity - block->bytes)
            return -1;
    }

    for (size_t i = 0; i < plan->payload_count; ++i) {
        const A650GmuFwBlock *block = &plan->payloads[i];
        target->write(target->context, block, plan->image + block->image_offset);
    }
    return 0;
}
