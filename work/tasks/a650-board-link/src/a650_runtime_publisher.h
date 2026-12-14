#ifndef ELISH_RUNTIME_PUBLISHER_H
#define ELISH_RUNTIME_PUBLISHER_H
#include "a650_render_platform.h"
/* Embed in nonpaged lower device extension, initialize before exposing
   the stack. PnP owner serializes removal against in-flight dispatch.
   Profile storage and all referenced code live through withdrawal.
   One publication per PDO lifetime, never reinitialize to bypass rundown. */
typedef struct ElishRuntimePublisher {
    volatile LONG references; /* 0 free, -1 withdrawn, bit 31 arms the last drop */
    const ElishRuntimeProfile *profile;
    VOID (*last_release)(PVOID);
    PVOID release_context;
} ElishRuntimePublisher;
/* Only the serialized REMOVE owner may arm this after stopping queries. */
BOOLEAN ElishArmLastRelease(ElishRuntimePublisher *,VOID (*)(PVOID),PVOID);
NTSTATUS ElishAnswerRuntime(ElishRuntimePublisher *publisher, PDEVICE_OBJECT pdo,
                            const IO_STACK_LOCATION *stack);
NTSTATUS ElishWithdrawRuntime(ElishRuntimePublisher *publisher);
#endif
