#include "boot_once.h"

#include <assert.h>
#include <setjmp.h>
#include <stdio.h>

struct simulated_device {
    uint64_t request;
    unsigned reads;
    unsigned consumes;
    unsigned stages;
    unsigned starts;
    int consume_fails;
    int boot_b_valid;
    jmp_buf *handoff;
};

static uint64_t read_request(void *context)
{
    struct simulated_device *device = context;
    ++device->reads;
    return device->request;
}

static int consume_request(void *context, uint64_t id)
{
    struct simulated_device *device = context;
    ++device->consumes;
    if (device->consume_fails || !id || device->request != id)
        return 0;
    device->request = 0;
    return 1;
}

static int stage_boot_b(void *context)
{
    struct simulated_device *device = context;
    assert(device->request == 0);
    ++device->stages;
    return device->boot_b_valid;
}

static void enter_boot_b(void *context)
{
    struct simulated_device *device = context;
    assert(device->request == 0 && device->boot_b_valid);
    ++device->starts;
    if (device->handoff)
        longjmp(*device->handoff, 1);
}

static struct elish_boot_ops operations(struct simulated_device *device)
{
    return (struct elish_boot_ops) {
        .context = device,
        .read_request = read_request,
        .consume_request = consume_request,
        .stage_verified_boot_b = stage_boot_b,
        .enter_staged_boot_b = enter_boot_b,
    };
}

static void defaults_to_android(void)
{
    struct simulated_device device = {.request = 7, .boot_b_valid = 1};
    struct elish_boot_ops ops = operations(&device);
    assert(elish_boot_once(ELISH_BOOT_NORMAL, &ops) == ELISH_ANDROID_DEFAULT);
    assert(elish_boot_once(ELISH_BOOT_RECOVERY, &ops) == ELISH_ANDROID_DEFAULT);
    assert(elish_boot_once((enum elish_boot_mode) 99, &ops) == ELISH_ANDROID_DEFAULT);
    assert(elish_boot_once(ELISH_BOOT_REQUESTED, NULL) == ELISH_ANDROID_DEFAULT);
    ops.consume_request = NULL;
    assert(elish_boot_once(ELISH_BOOT_REQUESTED, &ops) == ELISH_ANDROID_DEFAULT);
    assert(device.reads == 0 && device.consumes == 0 && device.stages == 0 &&
           device.starts == 0);
}

static void requested_boot_occurs_once(void)
{
    /* Storage persists across the non-returning handoff and modeled restart. */
    static struct simulated_device device;
    jmp_buf handoff;
    device = (struct simulated_device) {
        .request = 42, .boot_b_valid = 1, .handoff = &handoff
    };
    struct elish_boot_ops ops = operations(&device);
    if (setjmp(handoff) == 0) {
        elish_boot_once(ELISH_BOOT_REQUESTED, &ops);
        assert(0 && "handoff should not return");
    }
    assert(device.starts == 1 && device.stages == 1 && device.consumes == 1);
    assert(elish_boot_once(ELISH_BOOT_NORMAL, &ops) == ELISH_ANDROID_DEFAULT);
    assert(elish_boot_once(ELISH_BOOT_REQUESTED, &ops) == ELISH_ANDROID_NO_REQUEST);
    assert(device.starts == 1 && device.stages == 1 && device.consumes == 1);
}

static void rejects_bad_image_and_failed_consumption(void)
{
    struct simulated_device device = {.request = 11};
    struct elish_boot_ops ops = operations(&device);
    assert(elish_boot_once(ELISH_BOOT_REQUESTED, &ops) == ELISH_ANDROID_IMAGE_REJECTED);
    assert(device.request == 0 && device.starts == 0 && device.stages == 1);
    assert(elish_boot_once(ELISH_BOOT_REQUESTED, &ops) == ELISH_ANDROID_NO_REQUEST);
    device.request = 12;
    device.consume_fails = 1;
    assert(elish_boot_once(ELISH_BOOT_REQUESTED, &ops) == ELISH_ANDROID_CONSUME_FAILED);
    assert(device.request == 12 && device.starts == 0 && device.stages == 1);
    assert(elish_boot_once(ELISH_BOOT_NORMAL, &ops) == ELISH_ANDROID_DEFAULT);
    assert(device.starts == 0);
}

static void handles_returned_handoff(void)
{
    struct simulated_device device = {.request = 13, .boot_b_valid = 1};
    struct elish_boot_ops ops = operations(&device);
    assert(elish_boot_once(ELISH_BOOT_REQUESTED, &ops) == ELISH_ANDROID_HANDOFF_RETURNED);
    assert(device.request == 0 && device.starts == 1);
    assert(elish_boot_once(ELISH_BOOT_REQUESTED, &ops) == ELISH_ANDROID_NO_REQUEST);
    assert(device.starts == 1);
}

int main(void)
{
    defaults_to_android();
    requested_boot_occurs_once();
    rejects_bad_image_and_failed_consumption();
    handles_returned_handoff();
    puts("PASS normal/recovery, arm-once, replay, bad B, failed clear, returned handoff");
    return 0;
}
