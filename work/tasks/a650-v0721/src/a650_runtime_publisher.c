#include "a650_runtime_publisher.h"

static VOID RuntimeReference(PVOID context)
{
    ElishRuntimePublisher *pub = context;
    /* INTERFACE callers already hold a live reference. */
    InterlockedIncrement(&pub->references);
}

static VOID RuntimeDereference(PVOID context)
{
    ElishRuntimePublisher *pub = context;
    InterlockedDecrement(&pub->references);
}

NTSTATUS ElishWithdrawRuntime(ElishRuntimePublisher *pub)
{
    if (!pub) return STATUS_INVALID_PARAMETER;
    return InterlockedCompareExchange(&pub->references, -1, 0) > 0 ?
        STATUS_DEVICE_BUSY : STATUS_SUCCESS;
}

/* Lower driver passes unrelated or unsupported queries down unchanged.
   On success it completes the IRP locally. This does not claim hardware. */
NTSTATUS ElishAnswerRuntime(ElishRuntimePublisher *pub, PDEVICE_OBJECT pdo,
                            const IO_STACK_LOCATION *stack)
{
    if (!pub || !pdo || !stack) return STATUS_INVALID_PARAMETER;
    if (stack->MajorFunction != IRP_MJ_PNP || stack->MinorFunction != IRP_MN_QUERY_INTERFACE ||
        !stack->Parameters.QueryInterface.InterfaceType ||
        memcmp(stack->Parameters.QueryInterface.InterfaceType, &ElishRuntimeGuid, sizeof(GUID)) ||
        stack->Parameters.QueryInterface.Version != 1 ||
        stack->Parameters.QueryInterface.Size != sizeof(ElishRuntimeInterface))
        return STATUS_NOT_SUPPORTED;
    if (!stack->Parameters.QueryInterface.Interface || stack->Parameters.QueryInterface.InterfaceSpecificData)
        return STATUS_INVALID_PARAMETER;
    LONG prior = InterlockedCompareExchange(&pub->references, 1, 0);
    if (prior) return prior < 0 ? STATUS_NO_SUCH_DEVICE : STATUS_DEVICE_BUSY;
    const ElishRuntimeProfile *profile = pub->profile;
    if (!profile || profile->pdo != pdo || !profile->native_port) {
        RuntimeDereference(pub);
        return STATUS_INVALID_PARAMETER;
    }
    ElishRuntimeInterface result = {
        {(USHORT)sizeof(result), 1, pub, RuntimeReference, RuntimeDereference}, profile
    };
    RtlCopyMemory(stack->Parameters.QueryInterface.Interface, &result, sizeof(result));
    return STATUS_SUCCESS;
}
