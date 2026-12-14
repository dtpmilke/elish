#ifndef ELISH_A650_RENDER_H
#define ELISH_A650_RENDER_H

#include "a6xx_hw.h"

#define A650_APERTURE_BASE UINT64_C(0x100000000)
#define A650_APERTURE_SIZE UINT64_C(0x04000000)
#define A650_APERTURE_SEGMENT 1u
#define A650_PAGE_BYTES 4096u

typedef enum A650RenderResult {
    A650_RENDER_OK,
    A650_RENDER_INVALID,
    A650_RENDER_BUSY,
    A650_RENDER_NO_SPACE,
    A650_RENDER_BACKEND_ERROR,
    A650_RENDER_RPTR_TIMEOUT
} A650RenderResult;

typedef struct A650Map {
    uint64_t va;
    uint64_t bytes;
    const void *pages;
    uint32_t page_offset;
    uint8_t coherent;
    uint8_t logical;
    uint64_t logical_base;
} A650Map;

typedef enum A650IrqResult {
    A650_IRQ_NONE,
    A650_IRQ_ACK,
    A650_IRQ_COMPLETE,
    A650_IRQ_FAULT,
    A650_IRQ_DEFERRED
} A650IrqResult;

/* Special kick failure before any packet writes. Other failures are generic. */
#define A650_KICK_RPTR_TIMEOUT (-2)

typedef struct A650RenderBackend {
    void *context;
    int (*map)(void *context, const A650Map *map);
    int (*unmap)(void *context, const A650Map *map, uint64_t dummy_page);
    /* Failure must leave the queue unpublished. The backend owns barriers
       and all hardware packet trailers, fence writeback and notifications. */
    int (*kick)(void *context, const A6xxRing *ring, uint64_t sequence, uint32_t submission_id);
    /* Also called while idle to surface a latched CP fault. */
    int (*completed)(void *context, uint64_t *sequence);
    /* Close quiesces the engine and releases every remaining mapping. */
    int (*close)(void *context);
    /* A failure leaves the interrupt source disabled. */
    int (*enable_irq)(void *context);
    void (*disable_irq)(void *context);
    A650IrqResult (*interrupt)(void *context, uint32_t *submission_id);
    /* Called only under the same interrupt synchronization as interrupt(). */
    A650IrqResult (*retry_interrupt)(void *context, uint32_t *submission_id);
} A650RenderBackend;

/* All operations on a queue are serialized by its caller. */
typedef struct A650RenderQueue {
    A6xxDevice gpu;
    uint32_t ring[64];
    A650Map maps[16];
    A650RenderBackend backend;
    uint32_t submitted_id;
    uint32_t completed_id;
} A650RenderQueue;

uint32_t a650_type7_header(unsigned opcode, unsigned dwords);
A650RenderResult a650_render_open(A650RenderQueue *queue, const A650RenderBackend *backend);
A650RenderResult a650_render_map(A650RenderQueue *queue, const A650Map *map);
A650RenderResult a650_render_unmap(A650RenderQueue *queue, uint64_t va, uint64_t bytes, uint64_t dummy_page);
A650RenderResult a650_render_submit(A650RenderQueue *queue, uint64_t va, uint32_t bytes, uint32_t submission_id);
A650RenderResult a650_render_poll(A650RenderQueue *queue, uint32_t *completed_id);
A650RenderResult a650_render_close(A650RenderQueue *queue);

#endif
