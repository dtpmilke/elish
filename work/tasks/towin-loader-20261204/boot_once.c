#include "boot_once.h"

enum elish_boot_result elish_boot_once(enum elish_boot_mode mode,
                                     const struct elish_boot_ops *ops)
{
    if (mode != ELISH_BOOT_REQUESTED || !ops ||
        !ops->read_request || !ops->consume_request ||
        !ops->stage_verified_boot_b || !ops->enter_staged_boot_b)
        return ELISH_ANDROID_DEFAULT;

    uint64_t id = ops->read_request(ops->context);
    if (!id)
        return ELISH_ANDROID_NO_REQUEST;

    /* A rejected image or an interrupted handoff must not rearm the request. */
    if (!ops->consume_request(ops->context, id))
        return ELISH_ANDROID_CONSUME_FAILED;

    if (!ops->stage_verified_boot_b(ops->context))
        return ELISH_ANDROID_IMAGE_REJECTED;

    ops->enter_staged_boot_b(ops->context);
    return ELISH_ANDROID_HANDOFF_RETURNED;
}
