/*
 * elishpep_lpi.c — обработчики PEP_NOTIFY_PPM_LPI_* (0x22..0x28).
 *
 * Никаких MMIO, TCS, PDC, RPMh, ACPI/DPM. Только:
 *   - регистрация PEP_INFORMATION (эксперимент: может ли второй PEP жить
 *     рядом с qcpep; см. REPORT.md — для PPM/LPI это не поддерживается);
 *   - валидация и снимок списков, которые PoFx передал в 0x23/0x24;
 *   - счётчики и метки времени в непагируемых глобалах для kd;
 *   - 0x25/0x26: фиксация попытки и успех (настраиваемый статус);
 *   - 0x27/0x28: только фиксация TargetState.
 *
 * ВАЖНО: 0x25 возвращает успех, но не программирует RPMh/PDC. Это значит,
 * что реальный DRIPS с этим драйвом не наступит; для lab это допустимо,
 * для боевого PEP — нет.
 */
#include "elishpep_lpi.h"

C_ASSERT(sizeof(PEP_INFORMATION) == 0x20);
C_ASSERT(sizeof(PEP_KERNEL_INFORMATION) == 0x60);

ELISH_PEP_LPI_COUNTERS g_ElishPepLpiCounters;
ELISH_PEP_LPI_STATE    g_ElishPepLpiState;
ELISH_PEP_LPI_CONFIG   g_ElishPepLpiConfig;
POHANDLE               g_ElishPepLpiPlugin;

static ELISH_PEP_LPI_LOG_CALLBACK g_ElishPepLpiLogCallback;

static
ULONG
ElishPepLpiMin(
    _In_ ULONG A,
    _In_ ULONG B
    )
{
    return (A < B) ? A : B;
}

static
VOID
ElishPepLpiSaveTimestamp(
    _In_ ULONG Index
    )
{
    LARGE_INTEGER qpc;

    qpc = KeQueryPerformanceCounter(NULL);
    g_ElishPepLpiCounters.LastQpc[Index] = qpc.QuadPart;
}

static
VOID
ElishPepLpiMaybeLog(VOID)
{
    if ((g_ElishPepLpiConfig.RegistrySnapshot != 0) &&
        (g_ElishPepLpiLogCallback != NULL)) {
        g_ElishPepLpiLogCallback();
    }
}

static
NTSTATUS
ElishPepLpiCaptureProcessorStates(
    _In_opt_ PPEP_PPM_LPI_PROCESSOR_STATES Data
    )
{
    ULONG Count;
    ULONG CopyCount;
    ULONG Index;
    KIRQL OldIrql;

    if (Data == NULL) {
        InterlockedIncrement(&g_ElishPepLpiCounters.ValidationErrors);
        return STATUS_INVALID_PARAMETER;
    }

    Count = Data->Count;
    CopyCount = ElishPepLpiMin(Count, ELISH_PEP_LPI_MAX_PROCESSOR_STATES);
    if (Count > ELISH_PEP_LPI_MAX_PROCESSOR_STATES) {
        InterlockedIncrement(&g_ElishPepLpiCounters.ValidationErrors);
    }

    KeAcquireSpinLock(&g_ElishPepLpiState.Lock, &OldIrql);
    g_ElishPepLpiState.ProcessorStateCount = CopyCount;
    for (Index = 0; Index < CopyCount; Index++) {
        PPEP_PPM_PROCESSOR_LPI_STATE State = &Data->LpiStates[Index];
        PELISH_PEP_LPI_PROCESSOR_SNAPSHOT Out =
            &g_ElishPepLpiState.ProcessorStates[Index];

        RtlZeroMemory(Out, sizeof(*Out));
        Out->Index = Index;
        Out->MinResidency = State->MinResidency;
        Out->WakeupLatency = State->WakeupLatency;
        Out->Flags = State->Flags.AsUlong;
        Out->ArchContextFlags = State->ArchContextFlags.AsUlong;
        Out->ResidencyCounterFrequency = State->ResidencyCounterFrequency;
        Out->Enabled = (State->Flags.Enabled != 0);
        Out->HasEntryMethod = TRUE;
        Out->EntryAddressSpace = State->EntryMethod.AddressSpaceID;
        Out->EntryBitWidth = State->EntryMethod.BitWidth;
        Out->EntryBitOffset = State->EntryMethod.BitOffset;
        Out->EntryAccessSize = State->EntryMethod.AccessSize;
        Out->EntryAddress = State->EntryMethod.Address.QuadPart;
        Out->StateName = (ULONG64)(ULONG_PTR)State->StateName;

        if ((State->MinResidency == 0) && (State->WakeupLatency == 0) &&
            (State->Flags.Enabled == 0)) {
            InterlockedIncrement(&g_ElishPepLpiCounters.ValidationErrors);
        }
    }
    KeReleaseSpinLock(&g_ElishPepLpiState.Lock, OldIrql);

    InterlockedExchange(&g_ElishPepLpiCounters.ProcessorStateCount, (LONG)Count);
    return STATUS_SUCCESS;
}

static
NTSTATUS
ElishPepLpiCaptureCoordinatedStates(
    _In_opt_ PPEP_PPM_LPI_COORDINATED_STATES Data
    )
{
    ULONG Count;
    ULONG CopyCount;
    ULONG Index;
    ULONG DepIndex;
    KIRQL OldIrql;

    if (Data == NULL) {
        InterlockedIncrement(&g_ElishPepLpiCounters.ValidationErrors);
        return STATUS_INVALID_PARAMETER;
    }

    Count = Data->Count;
    CopyCount = ElishPepLpiMin(Count, ELISH_PEP_LPI_MAX_COORDINATED_STATES);
    if (Count > ELISH_PEP_LPI_MAX_COORDINATED_STATES) {
        InterlockedIncrement(&g_ElishPepLpiCounters.ValidationErrors);
    }

    KeAcquireSpinLock(&g_ElishPepLpiState.Lock, &OldIrql);
    g_ElishPepLpiState.CoordinatedStateCount = CopyCount;
    for (Index = 0; Index < CopyCount; Index++) {
        PPEP_PPM_COORDINATED_LPI_STATE State = &Data->LpiStates[Index];
        PELISH_PEP_LPI_COORDINATED_SNAPSHOT Out =
            &g_ElishPepLpiState.CoordinatedStates[Index];
        ULONG Deps;

        RtlZeroMemory(Out, sizeof(*Out));
        Out->Index = Index;
        Out->MinResidency = State->MinResidency;
        Out->WakeupLatency = State->WakeupLatency;
        Out->Flags = State->Flags.AsUlong;
        Out->ArchContextFlags = State->ArchContextFlags.AsUlong;
        Out->ResidencyCounterFrequency = State->ResidencyCounterFrequency;
        Out->IntegerEntryMethod = State->IntegerEntryMethod;
        Out->EntryInteger = State->EntryMethod.AsInteger;
        Out->DependencyCount = State->DependencyCount;
        Out->StateName = (ULONG64)(ULONG_PTR)State->StateName;

        Deps = ElishPepLpiMin(State->DependencyCount,
                              ELISH_PEP_LPI_MAX_DEPENDENCIES);
        Out->DependenciesCopied = Deps;
        if (State->DependencyCount > ELISH_PEP_LPI_MAX_DEPENDENCIES) {
            InterlockedIncrement(&g_ElishPepLpiCounters.ValidationErrors);
        }
        if ((State->DependencyCount != 0) && (State->Dependencies == NULL)) {
            Out->DependenciesCopied = 0;
            InterlockedIncrement(&g_ElishPepLpiCounters.ValidationErrors);
            Deps = 0;
        }

        for (DepIndex = 0; DepIndex < Deps; DepIndex++) {
            PPEP_PPM_LPI_COORDINATED_DEPENDENCY Dep =
                &State->Dependencies[DepIndex];
            PELISH_PEP_LPI_DEPENDENCY_SNAPSHOT DepOut =
                &Out->Dependencies[DepIndex];

            DepOut->Index = DepIndex;
            DepOut->OptionCount = Dep->OptionCount;
            DepOut->HasOptions = (Dep->Options != NULL);
            DepOut->KernelContext = (ULONG64)(ULONG_PTR)Dep->KernelContext;
            DepOut->Options = (ULONG64)(ULONG_PTR)Dep->Options;
            /*
             * Options[0] намеренно не читаем: указатель приходит от PoFx,
             * но лишнее разыменование в отладочном драйвере не нужно.
             */
            DepOut->FirstOption = 0;
        }
    }
    KeReleaseSpinLock(&g_ElishPepLpiState.Lock, OldIrql);

    InterlockedExchange(&g_ElishPepLpiCounters.CoordinatedStateCount, (LONG)Count);
    return STATUS_SUCCESS;
}

static
NTSTATUS
ElishPepLpiCapturePreExecute(
    _In_opt_ PPEP_PPM_LPI_PRE_EXECUTE Data
    )
{
    ULONG Count;
    ULONG CopyCount;
    ULONG Index;
    NTSTATUS Status;

    if (Data == NULL) {
        InterlockedIncrement(&g_ElishPepLpiCounters.ValidationErrors);
        return STATUS_INVALID_PARAMETER;
    }

    Count = Data->CoordinatedStateCount;
    CopyCount = ElishPepLpiMin(Count, ELISH_PEP_LPI_MAX_PRE_EXECUTE_STATES);
    if (Count > ELISH_PEP_LPI_MAX_PRE_EXECUTE_STATES) {
        InterlockedIncrement(&g_ElishPepLpiCounters.ValidationErrors);
    }

    InterlockedExchange(&g_ElishPepLpiState.LastPreExecuteCount, (LONG)Count);
    for (Index = 0; Index < CopyCount; Index++) {
        ULONG State = 0;

        if (Data->CoordinatedStates != NULL) {
            State = Data->CoordinatedStates[Index];
        } else {
            InterlockedIncrement(&g_ElishPepLpiCounters.ValidationErrors);
        }
        g_ElishPepLpiState.LastPreExecuteStates[Index] = State;
    }

    Status = (NTSTATUS)g_ElishPepLpiConfig.PreExecuteStatus;
    Data->Status = Status;

    InterlockedIncrement(&g_ElishPepLpiCounters.PreExecuteCount);
    InterlockedExchange(&g_ElishPepLpiCounters.LastPreExecuteCount, (LONG)Count);
    g_ElishPepLpiCounters.LastPreExecuteQpc = KeQueryPerformanceCounter(NULL).QuadPart;
    if (!NT_SUCCESS(Status)) {
        InterlockedIncrement(&g_ElishPepLpiCounters.PreExecuteFailures);
    }

    return STATUS_SUCCESS;
}

static
NTSTATUS
ElishPepLpiCaptureComplete(
    _In_opt_ PPEP_PPM_LPI_COMPLETE Data
    )
{
    ULONG Count;
    ULONG CopyCount;
    ULONG Index;

    if (Data == NULL) {
        InterlockedIncrement(&g_ElishPepLpiCounters.ValidationErrors);
        return STATUS_INVALID_PARAMETER;
    }

    Count = Data->CoordinatedStateCount;
    CopyCount = ElishPepLpiMin(Count, ELISH_PEP_LPI_MAX_PRE_EXECUTE_STATES);
    if (Count > ELISH_PEP_LPI_MAX_PRE_EXECUTE_STATES) {
        InterlockedIncrement(&g_ElishPepLpiCounters.ValidationErrors);
    }

    InterlockedExchange(&g_ElishPepLpiState.LastCompleteCount, (LONG)Count);
    for (Index = 0; Index < CopyCount; Index++) {
        ULONG State = 0;

        if (Data->CoordinatedStates != NULL) {
            State = Data->CoordinatedStates[Index];
        } else {
            InterlockedIncrement(&g_ElishPepLpiCounters.ValidationErrors);
        }
        g_ElishPepLpiState.LastCompleteStates[Index] = State;
    }

    InterlockedIncrement(&g_ElishPepLpiCounters.CompleteCount);
    InterlockedExchange(&g_ElishPepLpiCounters.LastCompleteCount, (LONG)Count);
    g_ElishPepLpiCounters.LastCompleteQpc = KeQueryPerformanceCounter(NULL).QuadPart;

    return STATUS_SUCCESS;
}

BOOLEAN
ElishPepLpiNotify(
    _In_ ULONG Notification,
    _Inout_opt_ PVOID Data
    )
{
    ULONG Index;
    NTSTATUS Status = STATUS_SUCCESS;
    BOOLEAN Handled = FALSE;

    if ((Notification < ELISH_PEP_LPI_NOTIFY_FIRST) ||
        (Notification > ELISH_PEP_LPI_NOTIFY_LAST)) {
        return FALSE;
    }

    Index = Notification - ELISH_PEP_LPI_NOTIFY_FIRST;
    InterlockedIncrement64(&g_ElishPepLpiCounters.Calls[Index]);
    InterlockedExchange(&g_ElishPepLpiCounters.LastNotification, (LONG)Notification);
    ElishPepLpiSaveTimestamp(Index);

    switch (Notification) {
    case PEP_NOTIFY_PPM_LPI_SUPPORTED:
        if (Data != NULL) {
            PPEP_PPM_LPI_SUPPORTED Supported = (PPEP_PPM_LPI_SUPPORTED)Data;

            Supported->OverrideLpiStates =
                (g_ElishPepLpiConfig.OverrideLpiStates != 0) ? TRUE : FALSE;
            Handled = TRUE;
        } else {
            Status = STATUS_INVALID_PARAMETER;
            InterlockedExchange(&g_ElishPepLpiCounters.LastRejectReason, 1);
        }
        break;

    case PEP_NOTIFY_PPM_LPI_PROCESSOR_STATES:
        Status = ElishPepLpiCaptureProcessorStates(
            (PPEP_PPM_LPI_PROCESSOR_STATES)Data);
        Handled = NT_SUCCESS(Status);
        break;

    case PEP_NOTIFY_PPM_LPI_COORDINATED_STATES:
        Status = ElishPepLpiCaptureCoordinatedStates(
            (PPEP_PPM_LPI_COORDINATED_STATES)Data);
        Handled = NT_SUCCESS(Status);
        break;

    case PEP_NOTIFY_PPM_LPI_PRE_EXECUTE:
        Status = ElishPepLpiCapturePreExecute(
            (PPEP_PPM_LPI_PRE_EXECUTE)Data);
        Handled = NT_SUCCESS(Status);
        if (Handled) {
            /*
             * Capture всегда успешен, если структура на месте; в LastStatus
             * сохраняем именно тот статус, который увидит ОС.
             */
            Status = (NTSTATUS)g_ElishPepLpiConfig.PreExecuteStatus;
        }
        break;

    case PEP_NOTIFY_PPM_LPI_COMPLETE:
        Status = ElishPepLpiCaptureComplete(
            (PPEP_PPM_LPI_COMPLETE)Data);
        Handled = NT_SUCCESS(Status);
        break;

    case PEP_NOTIFY_PPM_ENTER_SYSTEM_STATE:
        if (Data != NULL) {
            PPEP_PPM_ENTER_SYSTEM_STATE Enter = (PPEP_PPM_ENTER_SYSTEM_STATE)Data;

            g_ElishPepLpiState.LastTargetState = (ULONG)Enter->TargetState;
            InterlockedExchange(&g_ElishPepLpiCounters.LastTargetState,
                                (LONG)Enter->TargetState);
            InterlockedIncrement(&g_ElishPepLpiCounters.EnterSystemStateCount);
            Handled = TRUE;
        } else {
            Status = STATUS_INVALID_PARAMETER;
            InterlockedExchange(&g_ElishPepLpiCounters.LastRejectReason, 1);
        }
        break;

    case PEP_NOTIFY_PPM_RESUME_FROM_SYSTEM_STATE:
        if (Data != NULL) {
            PPEP_PPM_RESUME_FROM_SYSTEM_STATE Resume =
                (PPEP_PPM_RESUME_FROM_SYSTEM_STATE)Data;

            g_ElishPepLpiState.LastTargetState = (ULONG)Resume->TargetState;
            InterlockedExchange(&g_ElishPepLpiCounters.LastTargetState,
                                (LONG)Resume->TargetState);
            InterlockedIncrement(&g_ElishPepLpiCounters.ResumeCount);
            Handled = TRUE;
        } else {
            Status = STATUS_INVALID_PARAMETER;
            InterlockedExchange(&g_ElishPepLpiCounters.LastRejectReason, 1);
        }
        break;

    default:
        return FALSE;
    }

    InterlockedExchange(&g_ElishPepLpiCounters.LastStatus, (LONG)Status);
    if (Handled) {
        InterlockedIncrement64(&g_ElishPepLpiCounters.Handled[Index]);
    } else {
        InterlockedIncrement64(&g_ElishPepLpiCounters.Failed[Index]);
    }

    if ((g_ElishPepLpiConfig.VerboseDebug != 0) &&
        (KeGetCurrentIrql() == PASSIVE_LEVEL)) {
        DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_INFO_LEVEL,
                   "elishpep: lpi notify 0x%02x data=%p handled=%u status=0x%08x\n",
                   Notification, Data, (ULONG)Handled, (ULONG)Status);
    }

    if (Handled &&
        ((Notification == PEP_NOTIFY_PPM_LPI_SUPPORTED) ||
         (Notification == PEP_NOTIFY_PPM_LPI_PROCESSOR_STATES) ||
         (Notification == PEP_NOTIFY_PPM_LPI_COORDINATED_STATES))) {
        ElishPepLpiMaybeLog();
    }

    return Handled;
}

static
BOOLEAN
ElishPepLpiAcceptDevice(
    _In_ ULONG Notification,
    _In_ PVOID Data
    )
{
    UNREFERENCED_PARAMETER(Notification);
    UNREFERENCED_PARAMETER(Data);

    InterlockedIncrement(&g_ElishPepLpiCounters.DeviceNotifications);
    return FALSE;
}

static
BOOLEAN
ElishPepLpiAcceptProcessor(
    _In_ PEPHANDLE Handle,
    _In_ ULONG Notification,
    _Inout_opt_ PVOID Data
    )
{
    UNREFERENCED_PARAMETER(Handle);

    if ((Notification < ELISH_PEP_LPI_NOTIFY_FIRST) ||
        (Notification > ELISH_PEP_LPI_NOTIFY_LAST)) {
        InterlockedIncrement(&g_ElishPepLpiCounters.OtherPpmNotifications);
        return FALSE;
    }

    return ElishPepLpiNotify(Notification, Data);
}

static
BOOLEAN
ElishPepLpiAcceptAcpi(
    _In_ ULONG Notification,
    _Inout_opt_ PVOID Data
    )
{
    UNREFERENCED_PARAMETER(Notification);
    UNREFERENCED_PARAMETER(Data);

    InterlockedIncrement(&g_ElishPepLpiCounters.AcpiNotifications);
    return FALSE;
}

NTSTATUS
ElishPepLpiRegister(VOID)
{
    PEP_INFORMATION Information;
    PEP_KERNEL_INFORMATION KernelInformation;
    NTSTATUS Status;

    InterlockedIncrement(&g_ElishPepLpiCounters.RegisterAttempts);

    RtlZeroMemory(&Information, sizeof(Information));
    Information.Version = PEP_INFORMATION_VERSION;
    Information.Size = sizeof(Information);
    /*
     * AcceptDeviceNotification обязателен по документации PoFx, даже если
     * PEP не обслуживает DPM. Возвращаем FALSE для всех DPM-нотификаций.
     */
    Information.AcceptDeviceNotification = ElishPepLpiAcceptDevice;
    Information.AcceptProcessorNotification = ElishPepLpiAcceptProcessor;
    Information.AcceptAcpiNotification = ElishPepLpiAcceptAcpi;

    RtlZeroMemory(&KernelInformation, sizeof(KernelInformation));
    KernelInformation.Version = PEP_KERNEL_INFORMATION_V3;
    KernelInformation.Size = sizeof(KernelInformation);

    Status = PoFxRegisterPlugin(&Information, &KernelInformation);
    InterlockedExchange(&g_ElishPepLpiCounters.RegisterStatus, (LONG)Status);
    if (NT_SUCCESS(Status)) {
        g_ElishPepLpiPlugin = KernelInformation.Plugin;
        InterlockedExchange(&g_ElishPepLpiCounters.Registered, 1);
        DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_INFO_LEVEL,
                   "elishpep: PoFxRegisterPlugin OK plugin=%p (second PEP experiment)\n",
                   KernelInformation.Plugin);
    } else {
        DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_ERROR_LEVEL,
                   "elishpep: PoFxRegisterPlugin failed 0x%08x\n", (ULONG)Status);
    }

    return Status;
}

VOID
ElishPepLpiInitialize(VOID)
{
    RtlZeroMemory(&g_ElishPepLpiCounters, sizeof(g_ElishPepLpiCounters));
    RtlZeroMemory(&g_ElishPepLpiState, sizeof(g_ElishPepLpiState));
    RtlZeroMemory(&g_ElishPepLpiConfig, sizeof(g_ElishPepLpiConfig));

    g_ElishPepLpiCounters.Signature = ELISH_PEP_LPI_SIGNATURE;
    g_ElishPepLpiCounters.Version = 1;
    g_ElishPepLpiCounters.Size = sizeof(g_ElishPepLpiCounters);

    g_ElishPepLpiConfig.RegisterAsPep = 1;
    g_ElishPepLpiConfig.OverrideLpiStates = 0;
    g_ElishPepLpiConfig.PreExecuteStatus = 0;
    g_ElishPepLpiConfig.RegistrySnapshot = 1;
    g_ElishPepLpiConfig.VerboseDebug = 1;

    KeInitializeSpinLock(&g_ElishPepLpiState.Lock);
}

VOID
ElishPepLpiSetLogCallback(
    _In_opt_ ELISH_PEP_LPI_LOG_CALLBACK Callback
    )
{
    g_ElishPepLpiLogCallback = Callback;
}

VOID
ElishPepLpiCopyCounters(
    _Out_ PELISH_PEP_LPI_COUNTERS Out
    )
{
    if (Out == NULL) {
        return;
    }

    RtlCopyMemory((PVOID)Out, (const PVOID)&g_ElishPepLpiCounters,
                  sizeof(*Out));
}

VOID
ElishPepLpiCopyState(
    _Out_ PELISH_PEP_LPI_STATE Out
    )
{
    KIRQL OldIrql;

    if (Out == NULL) {
        return;
    }

    KeAcquireSpinLock(&g_ElishPepLpiState.Lock, &OldIrql);
    RtlCopyMemory((PVOID)Out, (const PVOID)&g_ElishPepLpiState,
                  sizeof(*Out));
    KeReleaseSpinLock(&g_ElishPepLpiState.Lock, OldIrql);

    Out->Lock = 0;
}

VOID
ElishPepLpiResetCounters(VOID)
{
    ULONG Index;

    for (Index = 0; Index < ELISH_PEP_LPI_NOTIFY_COUNT; Index++) {
        InterlockedExchange64(&g_ElishPepLpiCounters.Calls[Index], 0);
        InterlockedExchange64(&g_ElishPepLpiCounters.Handled[Index], 0);
        InterlockedExchange64(&g_ElishPepLpiCounters.Failed[Index], 0);
        InterlockedExchange64(&g_ElishPepLpiCounters.LastQpc[Index], 0);
    }

    InterlockedExchange(&g_ElishPepLpiCounters.ValidationErrors, 0);
    InterlockedExchange(&g_ElishPepLpiCounters.ProcessorStateCount, 0);
    InterlockedExchange(&g_ElishPepLpiCounters.CoordinatedStateCount, 0);
    InterlockedExchange(&g_ElishPepLpiCounters.PreExecuteCount, 0);
    InterlockedExchange(&g_ElishPepLpiCounters.PreExecuteFailures, 0);
    InterlockedExchange(&g_ElishPepLpiCounters.CompleteCount, 0);
    InterlockedExchange(&g_ElishPepLpiCounters.EnterSystemStateCount, 0);
    InterlockedExchange(&g_ElishPepLpiCounters.ResumeCount, 0);
    InterlockedExchange(&g_ElishPepLpiCounters.DeviceNotifications, 0);
    InterlockedExchange(&g_ElishPepLpiCounters.AcpiNotifications, 0);
    InterlockedExchange(&g_ElishPepLpiCounters.OtherPpmNotifications, 0);
    InterlockedExchange(&g_ElishPepLpiCounters.LastPreExecuteCount, 0);
    InterlockedExchange(&g_ElishPepLpiCounters.LastCompleteCount, 0);
    g_ElishPepLpiCounters.LastPreExecuteQpc = 0;
    g_ElishPepLpiCounters.LastCompleteQpc = 0;
}
