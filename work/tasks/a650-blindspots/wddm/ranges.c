#include "a650_render.h"
#include <stdio.h>

static int map_ok(void *context, const A650Map *map) { (void)context; (void)map; return 0; }
static int unmap_ok(void *context, const A650Map *map, uint64_t dummy)
{ (void)context; (void)map; (void)dummy; return 0; }
static int kick_ok(void *context, const A6xxRing *ring, uint64_t seq, uint32_t id)
{ (void)context; (void)ring; (void)seq; (void)id; return 0; }
static int idle(void *context, uint64_t *sequence)
{ (void)context; *sequence = 0; return 0; }
static int close_ok(void *context) { (void)context; return 0; }

int main(void)
{
    A650RenderQueue q = {0};
    A650RenderBackend backend = {
        .map = map_ok, .unmap = unmap_ok, .kick = kick_ok, .completed = idle, .close = close_ok
    };
    A650Map map = {
        .va = A650_APERTURE_BASE, .bytes = 2 * A650_PAGE_BYTES, .logical = 1, .logical_base = 0x100000
    };
    if (a650_render_open(&q, &backend) || a650_render_map(&q, &map)) return 1;
    A650RenderResult partial = a650_render_unmap(&q, map.va + A650_PAGE_BYTES, A650_PAGE_BYTES, 0x400000);
    if (a650_render_unmap(&q, map.va, map.bytes, 0x400000)) return 1;
    map.bytes = A650_PAGE_BYTES;
    for (unsigned i = 0; i < 16; ++i) {
        map.va = A650_APERTURE_BASE + i * A650_PAGE_BYTES;
        map.logical_base = 0x100000 + i * A650_PAGE_BYTES;
        if (a650_render_map(&q, &map)) return 1;
    }
    A650RenderResult cross = a650_render_submit(&q, A650_APERTURE_BASE + A650_PAGE_BYTES - 4, 8, 1);
    map.va += A650_PAGE_BYTES;
    map.logical_base += A650_PAGE_BYTES;
    A650RenderResult seventeenth = a650_render_map(&q, &map);
    printf("partial unmap=%d, cross-map submit=%d, 17th page map=%d (INVALID=%d, NO_SPACE=%d)\n",
           partial, cross, seventeenth, A650_RENDER_INVALID, A650_RENDER_NO_SPACE);
    return partial != A650_RENDER_INVALID || cross != A650_RENDER_INVALID ||
           seventeenth != A650_RENDER_NO_SPACE;
}
