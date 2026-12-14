#ifndef ELISH_RUNTIME_PUBLISHER_H
#define ELISH_RUNTIME_PUBLISHER_H
#include "a650_render_platform.h"
/* Embed in nonpaged lower device extension, initialize before exposing
   the stack. PnP owner serializes removal against in-flight dispatch.
   Profile storage and all referenced code live through withdrawal.
   One publication per PDO lifetime, never reinitialize to bypass rundown. */
typedef struct ElishRuntimePublisher {
    volatile LONG references; /* 0 available, -1 permanently withdrawn */
    const ElishRuntimeProfile *profile;
} ElishRuntimePublisher;
NTSTATUS ElishAnswerRuntime(ElishRuntimePublisher *publisher, PDEVICE_OBJECT pdo,
                            const IO_STACK_LOCATION *stack);
NTSTATUS ElishWithdrawRuntime(ElishRuntimePublisher *publisher);
#endif
