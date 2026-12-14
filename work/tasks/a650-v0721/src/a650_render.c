#include "a650_render.h"
#include <string.h>

#define A650_MAP_COUNT (sizeof(((A650RenderQueue *)0)->maps) / sizeof(A650Map))
#define A650_CP_INDIRECT_BUFFER 0x3fu
#define A650_MAX_IB_DWORDS 0x000fffffu

static unsigned odd_parity(uint32_t value)
{
    value ^= value >> 16;
    value ^= value >> 8;
    value ^= value >> 4;
    value ^= value >> 2;
    value ^= value >> 1;
    return (value ^ 1u) & 1u;
}

uint32_t a650_type7_header(unsigned opcode, unsigned dwords)
{
    return UINT32_C(0x70000000) | dwords | odd_parity(dwords) << 15 |
           opcode << 16 | odd_parity(opcode) << 23;
}

static int aperture_contains(uint64_t va, uint64_t bytes)
{
    return va >= A650_APERTURE_BASE && bytes != 0 && bytes <= A650_APERTURE_SIZE &&
           va - A650_APERTURE_BASE <= A650_APERTURE_SIZE - bytes;
}

A650RenderResult a650_render_open(A650RenderQueue *queue, const A650RenderBackend *backend)
{
    if (queue->gpu.profile || !backend->map || !backend->unmap ||
        !backend->kick || !backend->completed || !backend->close)
        return A650_RENDER_INVALID;

    memset(queue, 0, sizeof(*queue));
    if (a6xx_device_init(&queue->gpu, A6XX_GPU_A650, queue->ring, sizeof(queue->ring) / sizeof(queue->ring[0])))
        return A650_RENDER_INVALID;
    queue->backend = *backend;
    return A650_RENDER_OK;
}

/* Serialized by the same adapter lock as submit and QueryCurrentFence.
   ISR only publishes the completed sequence. Never retire on a bare RPTR. */
static A650RenderResult require_idle(A650RenderQueue *queue)
{
    if (!queue->gpu.ring.used_words)
        return A650_RENDER_OK;
    uint32_t completed;
    const A650RenderResult result = a650_render_poll(queue, &completed);
    if (result != A650_RENDER_OK)
        return result;
    return queue->gpu.ring.used_words ? A650_RENDER_BUSY : A650_RENDER_OK;
}

A650RenderResult a650_render_map(A650RenderQueue *queue, const A650Map *map)
{
    if (!queue->gpu.profile || !aperture_contains(map->va, map->bytes) ||
        ((map->va | map->bytes) & (A650_PAGE_BYTES - 1u)) != 0)
        return A650_RENDER_INVALID;
    if (map->logical ? (map->pages || map->page_offset ||
                         (map->logical_base & (A650_PAGE_BYTES - 1u)) ||
                         map->logical_base > UINT64_MAX - (map->bytes - 1)) : !map->pages)
        return A650_RENDER_INVALID;
    const A650RenderResult idle = require_idle(queue);
    if (idle != A650_RENDER_OK)
        return idle;

    A650Map *free_map = NULL;
    for (size_t i = 0; i < A650_MAP_COUNT; ++i) {
        A650Map *current = &queue->maps[i];
        if (!current->bytes) {
            if (!free_map)
                free_map = current;
        } else if (map->va < current->va + current->bytes && current->va < map->va + map->bytes) {
            return A650_RENDER_INVALID;
        }
    }
    if (!free_map)
        return A650_RENDER_NO_SPACE;
    if (queue->backend.map(queue->backend.context, map))
        return A650_RENDER_BACKEND_ERROR;
    *free_map = *map;
    return A650_RENDER_OK;
}

A650RenderResult a650_render_unmap(A650RenderQueue *queue, uint64_t va, uint64_t bytes, uint64_t dummy_page)
{
    if (!queue->gpu.profile || !aperture_contains(va, bytes) || (dummy_page & (A650_PAGE_BYTES - 1u)))
        return A650_RENDER_INVALID;
    const A650RenderResult idle = require_idle(queue);
    if (idle != A650_RENDER_OK)
        return idle;

    for (size_t i = 0; i < A650_MAP_COUNT; ++i) {
        A650Map *map = &queue->maps[i];
        if (map->va == va && map->bytes == bytes) {
            if (queue->backend.unmap(queue->backend.context, map, dummy_page))
                return A650_RENDER_BACKEND_ERROR;
            memset(map, 0, sizeof(*map));
            return A650_RENDER_OK;
        }
    }
    return A650_RENDER_INVALID;
}

A650RenderResult a650_render_submit(A650RenderQueue *queue, uint64_t va, uint32_t bytes, uint32_t submission_id)
{
    if (!queue->gpu.profile || !aperture_contains(va, bytes) ||
        ((va | bytes) & 3u) || bytes / 4u > A650_MAX_IB_DWORDS)
        return A650_RENDER_INVALID;
    const A650RenderResult idle = require_idle(queue);
    if (idle != A650_RENDER_OK)
        return idle;

    size_t i;
    for (i = 0; i < A650_MAP_COUNT; ++i) {
        const A650Map *map = &queue->maps[i];
        if (va >= map->va && bytes <= map->bytes && va - map->va <= map->bytes - bytes)
            break;
    }
    if (i == A650_MAP_COUNT)
        return A650_RENDER_INVALID;

    const uint32_t ib[] = {a650_type7_header(A650_CP_INDIRECT_BUFFER, 3), (uint32_t)va,
                           (uint32_t)(va >> 32), bytes / 4u};
    const A6xxRing snapshot = queue->gpu.ring;
    uint64_t sequence;
    if (a6xx_ring_submit(&queue->gpu, ib, sizeof(ib) / sizeof(ib[0]), &sequence))
        return A650_RENDER_NO_SPACE;
    const int kick = queue->backend.kick(queue->backend.context, &queue->gpu.ring, sequence, submission_id);
    if (kick) {
        queue->gpu.ring = snapshot;
        return kick == A650_KICK_RPTR_TIMEOUT ? A650_RENDER_RPTR_TIMEOUT : A650_RENDER_BACKEND_ERROR;
    }
    queue->submitted_id = submission_id;
    return A650_RENDER_OK;
}

A650RenderResult a650_render_poll(A650RenderQueue *queue, uint32_t *completed_id)
{
    if (!queue->gpu.profile || !completed_id)
        return A650_RENDER_INVALID;
    uint64_t sequence;
    if (queue->backend.completed(queue->backend.context, &sequence))
        return A650_RENDER_BACKEND_ERROR;
    if (queue->gpu.ring.used_words) {
        if (a6xx_ring_retire(&queue->gpu, sequence))
            return A650_RENDER_BACKEND_ERROR;
        if (!queue->gpu.ring.used_words)
            queue->completed_id = queue->submitted_id;
    }
    *completed_id = queue->completed_id;
    return A650_RENDER_OK;
}

A650RenderResult a650_render_close(A650RenderQueue *queue)
{
    if (queue->gpu.profile && queue->backend.close(queue->backend.context))
        return A650_RENDER_BACKEND_ERROR;
    memset(queue, 0, sizeof(*queue));
    return A650_RENDER_OK;
}
