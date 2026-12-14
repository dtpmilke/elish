#ifndef ELISH_BOOT_ONCE_H
#define ELISH_BOOT_ONCE_H

#include <stdint.h>

/* Only the board adapter may classify a reset as an explicit Windows request. */
enum elish_boot_mode {
    ELISH_BOOT_NORMAL = 0,
    ELISH_BOOT_RECOVERY,
    ELISH_BOOT_REQUESTED
};

enum elish_boot_result {
    ELISH_ANDROID_DEFAULT = 0,
    ELISH_ANDROID_NO_REQUEST,
    ELISH_ANDROID_CONSUME_FAILED,
    ELISH_ANDROID_IMAGE_REJECTED,
    ELISH_ANDROID_HANDOFF_RETURNED
};

struct elish_boot_ops {
    void *context;
    /* Return the ID bound to this reset, or zero for no valid request. */
    uint64_t (*read_request)(void *context);
    /* Atomically consume this exact ID. Return success only after readback. */
    int (*consume_request)(void *context, uint64_t id);
    /* Stage an immutable copy of the pinned bdfsid prefix from boot_b. */
    int (*stage_verified_boot_b)(void *context);
    /* A successful handoff does not return. A return must leave Android bootable. */
    void (*enter_staged_boot_b)(void *context);
};

enum elish_boot_result elish_boot_once(enum elish_boot_mode mode,
                                     const struct elish_boot_ops *ops);

#endif
