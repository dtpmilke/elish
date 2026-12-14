/* Offline replay of HFI START responses against the selected engine source. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifndef ENGINE_FILE
#define ENGINE_FILE <a650_engine.c>
#endif
#include ENGINE_FILE

#define EXPECT(expression) do { \
    if (!(expression)) { fprintf(stderr, "Unexpected result at line %d\n", __LINE__); exit(1); } \
} while (0)

typedef struct {
    uint32_t packet[4];
    size_t count;
    uint32_t command;
    unsigned polls;
    int echo_current;
} Fixture;

static uint32_t read_gmu(void *context, A650GmuRegister reg)
{
    (void)context;
    EXPECT(reg == A650_GMU_HFI_CTRL_STATUS);
    return 1;
}

static int prepare(void *context, uint32_t *sequence)
{
    (void)context;
    *sequence = 0x130;
    return 0;
}

static int send(void *context, uint32_t header)
{
    Fixture *fixture = context;
    fixture->command = header;
    return 0;
}

static int receive(void *context, uint32_t *words, size_t capacity, size_t *count)
{
    Fixture *fixture = context;
    *count = 0;
    if (fixture->polls++ != 0)
        return 0;
    EXPECT(capacity >= fixture->count);
    memcpy(words, fixture->packet, fixture->count * sizeof(*words));
    if (fixture->echo_current)
        words[1] = fixture->command;
    *count = fixture->count;
    return 0;
}

static void delay(void *context, uint32_t delay_us)
{
    (void)context;
    EXPECT(delay_us == 100);
}

static void check(const char *label, Fixture fixture, A650EngineStartResult expected)
{
    A650HardwarePort port = {
        .context = &fixture, .read_gmu = read_gmu, .prepare_hfi = prepare,
        .send_hfi = send, .receive_hfi = receive, .delay_us = delay,
    };
    const A650EngineStartResult actual = start_hfi_v2(&port);
    printf("%s: status=%d polls=%u command=%08x ack=%08x echo=%08x\n", label,
           (int)actual, fixture.polls, fixture.command, fixture.packet[0],
           fixture.echo_current ? fixture.command : fixture.packet[1]);
    EXPECT(actual == expected && fixture.command == 0x1300010a);
}

int main(int argc, char **argv)
{
    EXPECT(argc == 1 || (argc == 2 && strcmp(argv[1], "--fixed") == 0));
    const A650EngineStartResult matching_type_one = argc == 2 ? A650_START_OK : A650_START_HFI_ACK_TIMEOUT;
    const Fixture retained = {{0x0041030a, 0x1300020a, 0, 0}, 3, 0, 0, 0};
    check("FWT4B exact response (stale for Linux-size request)", retained, A650_START_HFI_ACK_TIMEOUT);

    Fixture matched = retained;
    matched.echo_current = 1;
    check("FWT4B outer ACK with exact current echo", matched, matching_type_one);

    Fixture control = matched;
    control.packet[0] = 0x0041037e;
    check("Only outer ID changed to mock's 126", control, A650_START_OK);

    Fixture variant = matched;
    variant.packet[0] = 0x0041040a;
    variant.count = 4;
    check("Same ACK type and echo with optional fourth word", variant, matching_type_one);
    variant.packet[0] = 0x0041047e;
    check("Four-word ACK with outer ID 126", variant, A650_START_OK);
    return 0;
}
