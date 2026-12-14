/*
 * elishpep_ppm.c — PoFx/PPM/DPM callback module for elishpep
 * (Xiaomi Pad 5 Pro / elish, Qualcomm SM8250-AC, ARM64).
 *
 * IRQL discipline:
 *   - AcceptProcessorNotification can execute up to HIGH_LEVEL.
 *   - Hot PPM paths (FEEDBACK_READ, PERF_SET, PERF_SET_STATE,
 *     PERF_CHECK_COMPLETE, PERF_CONSTRAINTS) NEVER allocate memory,
 *     call DbgPrint, touch the registry, or acquire DISPATCH-level spinlocks.
 *   - Feedback integration uses a bounded try-lock (InterlockedCompareExchange
 *     with max 64 YieldProcessor spins) and committed snapshots so HIGH_LEVEL
 *     preempting the same CPU can never deadlock.
 */
#include "elishpep.h"

C_ASSERT(sizeof(PEP_INFORMATION) == 0x20);
C_ASSERT(sizeof(PEP_KERNEL_INFORMATION) == 0x60);

/* --------------------------------------------------------------------------
 * Public NonPaged global state (matches extern declarations in elishpep.h)
 * -------------------------------------------------------------------------- */
/* Non-zero initialized anchor ensures .data has valid PointerToRawData/RawDataSize for winload.efi */
volatile ULONG         g_ElishPepDataAnchor = ELISHPEP_SIGNATURE;
ELISHPEP_CONFIG        g_ElishPepConfig;
ELISHPEP_COUNTERS      g_ElishPepCounters;
ELISHPEP_DOMAIN        g_ElishPepDomains[ELISHPEP_DOMAIN_COUNT];
ELISHPEP_CPU           g_ElishPepCpus[ELISHPEP_MAX_CPUS];
ELISHPEP_TSENS         g_ElishPepTsens;
POHANDLE               g_ElishPepPluginHandle;
PEP_KERNEL_INFORMATION g_ElishPepKernelInfo;

#define ELISHPEP_MAX_SAMPLES 36u
#define ELISHPEP_SAMPLE_LEN  64u
static WCHAR           g_SampleIds[ELISHPEP_MAX_SAMPLES][ELISHPEP_SAMPLE_LEN];
static volatile LONG   g_SampleCount;

static VOID
ElishPepRecordSampleId(_In_ WCHAR Prefix, _In_opt_ PCUNICODE_STRING Id)
{
    LONG idx;
    USHORT chars, copy, i;

    if ((Id == NULL) || (Id->Buffer == NULL) || (Id->Length == 0u)) {
        return;
    }

    idx = InterlockedIncrement(&g_SampleCount) - 1;
    if ((idx < 0) || ((ULONG)idx >= ELISHPEP_MAX_SAMPLES)) {
        return;
    }

    chars = (USHORT)(Id->Length / sizeof(WCHAR));
    copy = (chars < (ELISHPEP_SAMPLE_LEN - 3u)) ? chars : (ELISHPEP_SAMPLE_LEN - 3u);
    g_SampleIds[idx][0] = Prefix;
    g_SampleIds[idx][1] = L':';
    for (i = 0u; i < copy; i++) {
        WCHAR ch = Id->Buffer[i];
        g_SampleIds[idx][2u + i] = (ch == L'\0') ? L'?' : ch;
    }
    g_SampleIds[idx][2u + copy] = L'\0';
}

ULONG
ElishPepFormatSampleIds(
    _Out_writes_bytes_(MaxBytes) PWCHAR OutBuf,
    _In_ ULONG MaxBytes
    )
{
    ULONG maxChars = MaxBytes / sizeof(WCHAR);
    ULONG pos = 0u;
    LONG total = InterlockedCompareExchange(&g_SampleCount, 0, 0);
    ULONG n = (total > (LONG)ELISHPEP_MAX_SAMPLES) ? ELISHPEP_MAX_SAMPLES : (ULONG)((total > 0) ? total : 0);
    ULONG i, j;

    if ((OutBuf == NULL) || (maxChars < 2u)) {
        return 0u;
    }

    for (i = 0u; i < n; i++) {
        for (j = 0u; (j < ELISHPEP_SAMPLE_LEN) && (g_SampleIds[i][j] != L'\0'); j++) {
            if ((pos + 2u) >= maxChars) {
                break;
            }
            OutBuf[pos++] = g_SampleIds[i][j];
        }
        if ((pos + 1u) < maxChars) {
            OutBuf[pos++] = L'\0';
        }
    }
    if (pos == 0u) {
        OutBuf[pos++] = L'\0';
    }
    OutBuf[pos++] = L'\0';
    return pos * sizeof(WCHAR);
}

/* --------------------------------------------------------------------------
 * Internal helpers
 * -------------------------------------------------------------------------- */
static
PELISHPEP_CPU
ElishPepResolveCpuHandle(
    _In_opt_ PEPHANDLE Handle
    )
{
    ULONG_PTR Base = (ULONG_PTR)&g_ElishPepCpus[0];
    ULONG_PTR End  = (ULONG_PTR)&g_ElishPepCpus[ELISHPEP_MAX_CPUS];
    ULONG_PTR Addr = (ULONG_PTR)Handle;

    if ((Addr < Base) || (Addr >= End)) {
        return NULL;
    }

    if (((Addr - Base) % sizeof(ELISHPEP_CPU)) != 0) {
        return NULL;
    }

    return (PELISHPEP_CPU)Handle;
}

static
VOID
ElishPepIntegrateCpuFeedback(
    _Inout_ PELISHPEP_CPU Cpu
    )
{
    ULONG Spins = 0;
    ULONG DomainId;
    PELISHPEP_DOMAIN Dom;
    ULONG64 Now;
    ULONG64 Dt;
    ULONG AppliedIdx;
    ULONG NominalFreq;
    ULONG CurrentFreq;
    ULONG NominalPerf;
    ULONG CurrentPerf;

    if (Cpu == NULL) {
        return;
    }

    DomainId = Cpu->DomainId;
    if (DomainId >= ELISHPEP_DOMAIN_COUNT) {
        return;
    }

    /*
     * Bounded try-lock: safe from PASSIVE_LEVEL up to HIGH_LEVEL.
     * If HIGH_LEVEL interrupts the same CPU mid-integration, we bail after
     * 64 spins and leave the previously committed snapshots intact.
     */
    while (InterlockedCompareExchange(&Cpu->FbLock, 1, 0) != 0) {
        if (++Spins >= 64u) {
            return;
        }
        YieldProcessor();
    }

    Dom = &g_ElishPepDomains[DomainId];
    Now = (ULONG64)KeQueryPerformanceCounter(NULL).QuadPart;

    if (Cpu->LastQpc == 0ull) {
        Cpu->LastQpc = Now;
        Dt = 0ull;
    } else if (Now >= Cpu->LastQpc) {
        Dt = Now - Cpu->LastQpc;
        Cpu->LastQpc = Now;
    } else {
        /* Defensive: guard against non-monotonic timestamp */
        Dt = 0ull;
        Cpu->LastQpc = Now;
    }

    if ((Dt > 0ull) && (Dom->StateCount > 0u)) {
        AppliedIdx = (ULONG)ReadNoFence(&Dom->AppliedStateIdx);
        if (AppliedIdx >= Dom->StateCount) {
            AppliedIdx = Dom->StateCount - 1u;
        }

        NominalFreq = Dom->NominalFreqMhz;
        CurrentFreq = Dom->States[AppliedIdx].FrequencyMhz;
        NominalPerf = Dom->NominalPerf;
        CurrentPerf = Dom->States[AppliedIdx].Performance;

        if (NominalFreq > 0u) {
            ULONG64 Q = Dt / (ULONG64)NominalFreq;
            ULONG64 R = Dt % (ULONG64)NominalFreq;
            ULONG64 Rem = Cpu->FreqRemAcc + R * (ULONG64)CurrentFreq;
            ULONG64 ActualDelta = Q * (ULONG64)CurrentFreq + Rem / (ULONG64)NominalFreq;

            Cpu->FreqRemAcc = Rem % (ULONG64)NominalFreq;
            Cpu->FreqNominalAcc += Dt;
            Cpu->FreqActualAcc += ActualDelta;
        }

        if (NominalPerf > 0u) {
            ULONG64 Q = Dt / (ULONG64)NominalPerf;
            ULONG64 R = Dt % (ULONG64)NominalPerf;
            ULONG64 Rem = Cpu->PerfRemAcc + R * (ULONG64)CurrentPerf;
            ULONG64 ActualDelta = Q * (ULONG64)CurrentPerf + Rem / (ULONG64)NominalPerf;

            Cpu->PerfRemAcc = Rem % (ULONG64)NominalPerf;
            Cpu->PerfNominalAcc += Dt;
            Cpu->PerfActualAcc += ActualDelta;
        }
    }

    Cpu->SnapFreqNominal = Cpu->FreqNominalAcc;
    Cpu->SnapFreqActual  = Cpu->FreqActualAcc;
    Cpu->SnapPerfNominal = Cpu->PerfNominalAcc;
    Cpu->SnapPerfActual  = Cpu->PerfActualAcc;

    InterlockedExchange(&Cpu->FbLock, 0);
}

/* --------------------------------------------------------------------------
 * Public helper: parse ACPI processor DeviceId ending in \CPU0..7 or .CPU0..7
 * -------------------------------------------------------------------------- */
BOOLEAN
ElishPepParseCpuIndex(
    _In_opt_ PCUNICODE_STRING DeviceId,
    _Out_ PULONG OutCpuIndex
    )
{
    USHORT CharCount;
    PCWSTR Buf;
    WCHAR Sep;
    WCHAR C0;
    WCHAR C1;
    WCHAR C2;
    WCHAR Digit;

    if (OutCpuIndex == NULL) {
        return FALSE;
    }

    *OutCpuIndex = 0;

    if ((DeviceId == NULL) || (DeviceId->Buffer == NULL)) {
        return FALSE;
    }

    if ((DeviceId->Length < (5u * sizeof(WCHAR))) ||
        ((DeviceId->Length % sizeof(WCHAR)) != 0u)) {
        return FALSE;
    }

    CharCount = (USHORT)(DeviceId->Length / sizeof(WCHAR));
    Buf = DeviceId->Buffer;

    while ((CharCount > 0u) && (Buf[CharCount - 1u] == L'\0')) {
        CharCount--;
    }

    if (CharCount < 5u) {
        return FALSE;
    }

    /* Format 1: ACPI namespace path ending in ".CPU0"..".CPU7" or "\CPU0".."\CPU7" */
    Sep   = Buf[CharCount - 5u];
    C0    = Buf[CharCount - 4u];
    C1    = Buf[CharCount - 3u];
    C2    = Buf[CharCount - 2u];
    Digit = Buf[CharCount - 1u];

    if (((Sep == L'\\') || (Sep == L'.')) &&
        ((C0 == L'C') || (C0 == L'c')) &&
        ((C1 == L'P') || (C1 == L'p')) &&
        ((C2 == L'U') || (C2 == L'u')) &&
        (Digit >= L'0') && (Digit <= L'7')) {
        *OutCpuIndex = (ULONG)(Digit - L'0');
        return TRUE;
    }

    /* Format 2: PnP Processor Instance ID (e.g. "ACPI\QUALCOMM_-_ARMV8_...\0".."7"
     * or "ACPI\ACPI0007\0".."7"). Must start with "ACPI\", end with "\0".."\7",
     * and contain "ARMV8" or "ACPI0007". */
    if ((CharCount >= 12u) &&
        ((Buf[0] == L'A') || (Buf[0] == L'a')) &&
        ((Buf[1] == L'C') || (Buf[1] == L'c')) &&
        ((Buf[2] == L'P') || (Buf[2] == L'p')) &&
        ((Buf[3] == L'I') || (Buf[3] == L'i')) &&
        (Buf[4] == L'\\') &&
        (Buf[CharCount - 2u] == L'\\') &&
        (Digit >= L'0') && (Digit <= L'7')) {
        USHORT i;
        for (i = 5u; (i + 5u) <= (CharCount - 2u); i++) {
            WCHAR a0 = Buf[i], a1 = Buf[i + 1u], a2 = Buf[i + 2u],
                  a3 = Buf[i + 3u], a4 = Buf[i + 4u];
            if (((a0 == L'A') || (a0 == L'a')) &&
                ((a1 == L'R') || (a1 == L'r')) &&
                ((a2 == L'M') || (a2 == L'm')) &&
                ((a3 == L'V') || (a3 == L'v')) &&
                (a4 == L'8')) {
                *OutCpuIndex = (ULONG)(Digit - L'0');
                return TRUE;
            }
            if (((i + 8u) <= (CharCount - 2u)) &&
                ((a0 == L'A') || (a0 == L'a')) &&
                ((a1 == L'C') || (a1 == L'c')) &&
                ((a2 == L'P') || (a2 == L'p')) &&
                ((a3 == L'I') || (a3 == L'i')) &&
                (a4 == L'0') && (Buf[i + 5u] == L'0') &&
                (Buf[i + 6u] == L'0') && (Buf[i + 7u] == L'7')) {
                *OutCpuIndex = (ULONG)(Digit - L'0');
                return TRUE;
            }
        }
    }

    return FALSE;
}

/* --------------------------------------------------------------------------
 * Public helper: integrate feedback for all CPUs in a cluster domain
 * -------------------------------------------------------------------------- */
VOID
ElishPepIntegrateDomainFeedback(
    _In_ ULONG DomainId
    )
{
    PELISHPEP_DOMAIN Dom;
    ULONG EndCpu;
    ULONG CpuIdx;

    if (DomainId >= ELISHPEP_DOMAIN_COUNT) {
        return;
    }

    Dom = &g_ElishPepDomains[DomainId];
    EndCpu = Dom->FirstCpu + Dom->CpuCount;
    if (EndCpu > ELISHPEP_MAX_CPUS) {
        EndCpu = ELISHPEP_MAX_CPUS;
    }

    for (CpuIdx = Dom->FirstCpu; CpuIdx < EndCpu; CpuIdx++) {
        ElishPepIntegrateCpuFeedback(&g_ElishPepCpus[CpuIdx]);
    }
}

/* --------------------------------------------------------------------------
 * PoFx DPM callback (DISPATCH_LEVEL max)
 * -------------------------------------------------------------------------- */
static
BOOLEAN
ElishPepAcceptDevice(
    _In_ ULONG Notification,
    _In_ PVOID Data
    )
{
    ULONG CpuIdx = 0;

    switch (Notification) {
    case PEP_DPM_PREPARE_DEVICE:
    {
        PPEP_PREPARE_DEVICE Prep = (PPEP_PREPARE_DEVICE)Data;

        InterlockedIncrement(&g_ElishPepCounters.DpmPrepareCalls);
        if (Prep == NULL) {
            return FALSE;
        }

        if (ElishPepParseCpuIndex(Prep->DeviceId, &CpuIdx) &&
            (CpuIdx < ELISHPEP_MAX_CPUS)) {
            PELISHPEP_CPU Cpu = &g_ElishPepCpus[CpuIdx];

            Prep->DeviceAccepted = TRUE;
            if (!Cpu->Prepared) {
                Cpu->Prepared = TRUE;
                InterlockedIncrement(&g_ElishPepCounters.CpusPrepared);
            }
            return TRUE;
        }

        /* Mandatory DPM notification: declining a device MUST return TRUE
         * with DeviceAccepted = FALSE (returning FALSE causes BugCheck 0xA0/0x605). */
        Prep->DeviceAccepted = FALSE;
        return TRUE;
    }

    case PEP_DPM_ABANDON_DEVICE:
    {
        PPEP_ABANDON_DEVICE Abandon = (PPEP_ABANDON_DEVICE)Data;

        if (Abandon == NULL) {
            return TRUE;
        }

        if (ElishPepParseCpuIndex(Abandon->DeviceId, &CpuIdx) &&
            (CpuIdx < ELISHPEP_MAX_CPUS)) {
            PELISHPEP_CPU Cpu = &g_ElishPepCpus[CpuIdx];

            Abandon->DeviceAccepted = TRUE;
            if (Cpu->Prepared) {
                Cpu->Prepared = FALSE;
                InterlockedDecrement(&g_ElishPepCounters.CpusPrepared);
            }
            return TRUE;
        }

        Abandon->DeviceAccepted = FALSE;
        return TRUE;
    }

    case PEP_DPM_REGISTER_DEVICE:
    {
        PPEP_REGISTER_DEVICE_V2 Reg = (PPEP_REGISTER_DEVICE_V2)Data;

        InterlockedIncrement(&g_ElishPepCounters.DpmRegisterCalls);
        if (Reg == NULL) {
            return TRUE;
        }
        ElishPepRecordSampleId(L'R', Reg->DeviceId);

        if (ElishPepParseCpuIndex(Reg->DeviceId, &CpuIdx) &&
            (CpuIdx < ELISHPEP_MAX_CPUS)) {
            PELISHPEP_CPU Cpu = &g_ElishPepCpus[CpuIdx];

            Cpu->KernelHandle = Reg->KernelHandle;
            Cpu->LastQpc = (ULONG64)KeQueryPerformanceCounter(NULL).QuadPart;
            if (!Cpu->Registered) {
                Cpu->Registered = TRUE;
                InterlockedIncrement(&g_ElishPepCounters.CpusRegistered);
            }

            Reg->DeviceHandle = (PEPHANDLE)Cpu;
            Reg->DeviceAccepted = PepDeviceAccepted;
            return TRUE;
        }

        /* Mandatory DPM notification: declining MUST return TRUE + PepDeviceNotAccepted. */
        Reg->DeviceAccepted = PepDeviceNotAccepted;
        return TRUE;
    }

    case PEP_DPM_UNREGISTER_DEVICE:
    {
        PPEP_UNREGISTER_DEVICE Unreg = (PPEP_UNREGISTER_DEVICE)Data;
        PELISHPEP_CPU Cpu;

        if (Unreg == NULL) {
            return TRUE;
        }

        Cpu = ElishPepResolveCpuHandle(Unreg->DeviceHandle);
        if (Cpu == NULL) {
            return TRUE;
        }

        if (Cpu->Registered) {
            Cpu->Registered = FALSE;
            InterlockedDecrement(&g_ElishPepCounters.CpusRegistered);
        }
        Cpu->KernelHandle = NULL;
        return TRUE;
    }

    default:
        InterlockedIncrement(&g_ElishPepCounters.DpmOtherCalls);
        return FALSE;
    }
}

/* --------------------------------------------------------------------------
 * PoFx PPM callback (up to HIGH_LEVEL — NO allocations, DbgPrint, or spinlocks)
 * -------------------------------------------------------------------------- */
static
BOOLEAN
ElishPepAcceptProcessor(
    _In_ PEPHANDLE Handle,
    _In_ ULONG Notification,
    _Inout_opt_ PVOID Data
    )
{
    PELISHPEP_CPU Cpu;
    PELISHPEP_DOMAIN Dom;

    /*
     * Notifications that may arrive with Handle == NULL (platform-wide, domain, or LPI).
     */
    if (Notification == PEP_NOTIFY_PPM_PERF_CHECK_COMPLETE) {
        InterlockedIncrement64(&g_ElishPepCounters.PpmPerfCheckComplete);
        if (Data != NULL) {
            PPEP_PPM_PERF_CHECK_COMPLETE Complete =
                (PPEP_PPM_PERF_CHECK_COMPLETE)Data;
            g_ElishPepCounters.LastPerfCheckTime = Complete->EvaluationTime;
        }
        return TRUE;
    }

    if (Notification == PEP_NOTIFY_PPM_QUERY_DOMAIN_INFO) {
        PPEP_PPM_QUERY_DOMAIN_INFO Info = (PPEP_PPM_QUERY_DOMAIN_INFO)Data;
        ULONG DomId;

        InterlockedIncrement64(&g_ElishPepCounters.PpmQueryDomainInfo);
        if (Info == NULL) {
            return FALSE;
        }

        /* Per-processor notification (qcpep 0x1400edbe0): DomainId is _Out_!
         * Resolve Handle -> Cpu -> DomainId when Handle is valid; fall back to
         * Info->DomainId only if Handle == NULL. */
        Cpu = ElishPepResolveCpuHandle(Handle);
        if (Cpu != NULL) {
            DomId = Cpu->DomainId;
        } else if (Info->DomainId < ELISHPEP_DOMAIN_COUNT) {
            DomId = Info->DomainId;
        } else {
            return FALSE;
        }

        Dom = &g_ElishPepDomains[DomId];
        Info->DomainId                              = Dom->DomainId;
        Info->CoordinationType                      = PROCESSOR_DOMAIN_COORDINATION_SW_ANY;
        Info->IdleProcessorsDiscounted              = FALSE;
        Info->SchedulerDirectedTransitionsSupported = FALSE;
        Info->AffinitizePerfSet                     = FALSE;
        Info->WorstCaseTransitionLatency =
            (Dom->DomainId == ELISHPEP_DOMAIN_SILVER) ? 1300u : 1500u;
        Info->WorstCaseTransitionOverhead =
            (Dom->DomainId == ELISHPEP_DOMAIN_SILVER) ? 250u : 150u;
        return TRUE;
    }

    if ((Notification >= PEP_NOTIFY_PPM_LPI_SUPPORTED) &&
        (Notification <= PEP_NOTIFY_PPM_RESUME_FROM_SYSTEM_STATE)) {
        InterlockedIncrement64(&g_ElishPepCounters.PpmLpiCalls);
        if (g_ElishPepConfig.HandleLpi == 0u) {
            return FALSE;
        }

        switch (Notification) {
        case PEP_NOTIFY_PPM_LPI_SUPPORTED:
            if (Data == NULL) {
                return FALSE;
            }
            ((PPEP_PPM_LPI_SUPPORTED)Data)->OverrideLpiStates = FALSE;
            return TRUE;

        case PEP_NOTIFY_PPM_LPI_PRE_EXECUTE:
            if (Data == NULL) {
                return FALSE;
            }
            ((PPEP_PPM_LPI_PRE_EXECUTE)Data)->Status = STATUS_SUCCESS;
            return TRUE;

        case PEP_NOTIFY_PPM_LPI_PROCESSOR_STATES:
        case PEP_NOTIFY_PPM_LPI_COORDINATED_STATES:
        case PEP_NOTIFY_PPM_LPI_COMPLETE:
        case PEP_NOTIFY_PPM_ENTER_SYSTEM_STATE:
        case PEP_NOTIFY_PPM_RESUME_FROM_SYSTEM_STATE:
            return TRUE;

        default:
            return FALSE;
        }
    }

    /*
     * Per-processor notifications require a valid handle into g_ElishPepCpus[0..7].
     */
    Cpu = ElishPepResolveCpuHandle(Handle);
    if ((Cpu == NULL) || (Cpu->DomainId >= ELISHPEP_DOMAIN_COUNT)) {
        InterlockedIncrement64(&g_ElishPepCounters.PpmOtherCalls);
        return FALSE;
    }

    Dom = &g_ElishPepDomains[Cpu->DomainId];

    switch (Notification) {
    case PEP_NOTIFY_PPM_QUERY_CAPABILITIES:
    {
        PPEP_PPM_QUERY_CAPABILITIES Cap = (PPEP_PPM_QUERY_CAPABILITIES)Data;

        InterlockedIncrement64(&g_ElishPepCounters.PpmQueryCapabilities);
        if (Cap == NULL) {
            return FALSE;
        }

        Cap->FeedbackCounterCount = ELISHPEP_FB_COUNTER_COUNT;
        Cap->IdleStateCount = 0u;
        Cap->PerformanceStatesSupported = TRUE;
        Cap->ParkingSupported = FALSE;
        Cap->DiscretePerformanceStateCount =
            (g_ElishPepConfig.UseDiscreteStates != 0u) ? (UCHAR)Dom->StateCount : 0u;
        Cap->Reserved = 0u;
        return TRUE;
    }

    case PEP_NOTIFY_PPM_QUERY_FEEDBACK_COUNTERS:
    {
        PPEP_PPM_QUERY_FEEDBACK_COUNTERS Fb =
            (PPEP_PPM_QUERY_FEEDBACK_COUNTERS)Data;
        PPEP_PROCESSOR_FEEDBACK_COUNTER Ctrs;

        InterlockedIncrement64(&g_ElishPepCounters.PpmQueryFeedbackCounters);
        if (Fb == NULL) {
            return FALSE;
        }

        if (Fb->Count < ELISHPEP_FB_COUNTER_COUNT) {
            Fb->Count = ELISHPEP_FB_COUNTER_COUNT;
            return FALSE;
        }

        Ctrs = &Fb->Counters[0];
        RtlZeroMemory(Ctrs,
                      sizeof(PEP_PROCESSOR_FEEDBACK_COUNTER) * ELISHPEP_FB_COUNTER_COUNT);

        Ctrs[ELISHPEP_FB_COUNTER_FREQ].Affinitized  = 0u;
        Ctrs[ELISHPEP_FB_COUNTER_FREQ].Type         = PROCESSOR_FEEDBACK_TYPE_RELATIVE;
        Ctrs[ELISHPEP_FB_COUNTER_FREQ].Counter      = PROCESSOR_FEEDBACK_COUNTER_FREQUENCY;
        Ctrs[ELISHPEP_FB_COUNTER_FREQ].DiscountIdle = 0u;
        Ctrs[ELISHPEP_FB_COUNTER_FREQ].NominalRate  = Dom->NominalFreqMhz;

        Ctrs[ELISHPEP_FB_COUNTER_PERF].Affinitized  = 0u;
        Ctrs[ELISHPEP_FB_COUNTER_PERF].Type         = PROCESSOR_FEEDBACK_TYPE_RELATIVE;
        Ctrs[ELISHPEP_FB_COUNTER_PERF].Counter      = PROCESSOR_FEEDBACK_COUNTER_PERFORMANCE;
        Ctrs[ELISHPEP_FB_COUNTER_PERF].DiscountIdle = 0u;
        Ctrs[ELISHPEP_FB_COUNTER_PERF].NominalRate  = Dom->NominalPerf;

        Fb->Count = ELISHPEP_FB_COUNTER_COUNT;
        return TRUE;
    }

    case PEP_NOTIFY_PPM_FEEDBACK_READ:
    {
        PPEP_PPM_FEEDBACK_READ Read = (PPEP_PPM_FEEDBACK_READ)Data;

        InterlockedIncrement64(&g_ElishPepCounters.PpmFeedbackRead);
        if (Read == NULL) {
            return FALSE;
        }

        ElishPepIntegrateCpuFeedback(Cpu);

        if (Read->CounterIndex == ELISHPEP_FB_COUNTER_FREQ) {
            Read->NominalCount = Cpu->SnapFreqNominal;
            Read->ActualCount  = Cpu->SnapFreqActual;
            return TRUE;
        }

        if (Read->CounterIndex == ELISHPEP_FB_COUNTER_PERF) {
            Read->NominalCount = Cpu->SnapPerfNominal;
            Read->ActualCount  = Cpu->SnapPerfActual;
            return TRUE;
        }

        return FALSE;
    }

    case PEP_NOTIFY_PPM_QUERY_PERF_CAPABILITIES:
    {
        PPEP_PPM_QUERY_PERF_CAPABILITIES PerfCap =
            (PPEP_PPM_QUERY_PERF_CAPABILITIES)Data;

        InterlockedIncrement64(&g_ElishPepCounters.PpmQueryPerfCapabilities);
        if (PerfCap == NULL) {
            return FALSE;
        }

        PerfCap->HighestPerformance         = Dom->HighestPerf;
        PerfCap->NominalPerformance         = Dom->NominalPerf;
        PerfCap->LowestNonlinearPerformance = Dom->LowestNonlinearPerf;
        PerfCap->LowestPerformance          = Dom->LowestPerf;
        PerfCap->DomainId                   = Dom->DomainId;
        PerfCap->DomainMembers              = Dom->CpuCount;
        return TRUE;
    }

    case PEP_NOTIFY_PPM_PERF_CONSTRAINTS:
    {
        PPEP_PPM_PERF_CONSTRAINTS Con = (PPEP_PPM_PERF_CONSTRAINTS)Data;
        LONG CapIdxSigned;
        ULONG CapIdx;
        LONG Stage;

        InterlockedIncrement64(&g_ElishPepCounters.PpmPerfConstraints);
        if (Con == NULL) {
            return FALSE;
        }

        CapIdxSigned = ReadNoFence(&Dom->ThermalCapIdx);
        CapIdx = (CapIdxSigned > 0) ? (ULONG)CapIdxSigned : 0u;

        if (Dom->StateCount > 0u) {
            if (CapIdx >= Dom->StateCount) {
                CapIdx = Dom->StateCount - 1u;
            }
            if (CapIdx > Dom->RegMaxIdx) {
                CapIdx = Dom->RegMaxIdx;
            }
            Con->GuaranteedPerformanceLimit = Dom->States[CapIdx].Performance;
        } else {
            Con->GuaranteedPerformanceLimit = Dom->HighestPerf;
        }

        Stage = ReadNoFence(&Dom->ThermalStage);
        Con->LimitReasons = (Stage > 0) ? PERFORMANCE_LIMIT_THERMAL : 0u;
        return TRUE;
    }

    case PEP_NOTIFY_PPM_PERF_SET:
    {
        PPEP_PPM_PERF_SET Set = (PPEP_PPM_PERF_SET)Data;
        ULONG Target;
        ULONG Idx;

        InterlockedIncrement64(&g_ElishPepCounters.PpmPerfSet);
        if (Set == NULL) {
            return FALSE;
        }

        Target = Set->DesiredPerformance;
        if (Target < Set->MinimumPerformance) {
            Target = Set->MinimumPerformance;
        }
        if ((Set->MaximumPerformance > 0u) && (Target > Set->MaximumPerformance)) {
            Target = Set->MaximumPerformance;
        }

        Idx = ElishPepHwFindStateForPerf(Dom, Target);
        ElishPepHwApplyDomainState(Dom->DomainId, Idx, FALSE);
        return TRUE;
    }

    case PEP_NOTIFY_PPM_QUERY_DISCRETE_PERF_STATES:
    {
        PPEP_PPM_QUERY_DISCRETE_PERF_STATES Disc =
            (PPEP_PPM_QUERY_DISCRETE_PERF_STATES)Data;
        ULONG Index;

        InterlockedIncrement64(&g_ElishPepCounters.PpmQueryDiscreteStates);
        if (Disc == NULL) {
            return FALSE;
        }

        if ((Disc->States == NULL) || (Disc->Count < Dom->StateCount)) {
            return FALSE;
        }

        /*
         * Microsoft PPM requires discrete states ordered DESCENDING
         * (index 0 = HighestPerf, index StateCount-1 = LowestPerf).
         */
        for (Index = 0u; Index < Dom->StateCount; Index++) {
            ULONG SrcIdx = (Dom->StateCount - 1u) - Index;

            Disc->States[Index].Performance = Dom->States[SrcIdx].Performance;
            Disc->States[Index].Frequency   = Dom->States[SrcIdx].FrequencyMhz;
            Disc->States[Index].Reserved[0] = 0u;
            Disc->States[Index].Reserved[1] = 0u;
            Disc->States[Index].Reserved[2] = 0u;
            Disc->States[Index].Reserved[3] = 0u;
        }

        return TRUE;
    }

    case PEP_NOTIFY_PPM_PERF_SET_STATE:
    {
        PPEP_PPM_PERF_SET_STATE SetState = (PPEP_PPM_PERF_SET_STATE)Data;
        ULONG MaxState;
        ULONG MinState;
        ULONG PepIdx;
        ULONG HwIdx;

        InterlockedIncrement64(&g_ElishPepCounters.PpmPerfSetState);
        if ((SetState == NULL) || (Dom->StateCount == 0u)) {
            return FALSE;
        }

        /*
         * Discrete P-states are ordered descending (0 = fastest, StateCount-1 = slowest),
         * so MaximumPerformanceState <= DesiredPerformanceState <= MinimumPerformanceState.
         */
        MaxState = SetState->MaximumPerformanceState;
        MinState = SetState->MinimumPerformanceState;
        if (MaxState >= Dom->StateCount) {
            MaxState = Dom->StateCount - 1u;
        }
        if (MinState >= Dom->StateCount) {
            MinState = Dom->StateCount - 1u;
        }
        if (MaxState > MinState) {
            ULONG Tmp = MaxState;
            MaxState = MinState;
            MinState = Tmp;
        }

        PepIdx = SetState->DesiredPerformanceState;
        if (PepIdx == PEP_SET_STATE_AUTONOMOUS_MODE) {
            PepIdx = MaxState;
        }
        if (PepIdx < MaxState) {
            PepIdx = MaxState;
        }
        if (PepIdx > MinState) {
            PepIdx = MinState;
        }

        HwIdx = (Dom->StateCount - 1u) - PepIdx;
        ElishPepHwApplyDomainState(Dom->DomainId, HwIdx, FALSE);
        return TRUE;
    }

    case PEP_NOTIFY_PPM_QUERY_PERF_EPP_SUPPORT:
    {
        PPEP_PPM_QUERY_PERF_EPP_SUPPORT Epp =
            (PPEP_PPM_QUERY_PERF_EPP_SUPPORT)Data;

        if (Epp == NULL) {
            return FALSE;
        }

        Epp->EnergyPerformancePreferenceSupported = FALSE;
        return TRUE;
    }

    case PEP_NOTIFY_PPM_QUERY_AUTONOMOUS_SUPPORT:
    {
        PPEP_PPM_QUERY_PERF_AUTONOMOUS_SUPPORT Auto =
            (PPEP_PPM_QUERY_PERF_AUTONOMOUS_SUPPORT)Data;

        if (Auto == NULL) {
            return FALSE;
        }

        Auto->AutonomousCapability = PROCESSOR_AUTONOMOUS_CAPABILITY_UNSUPPORTED;
        return TRUE;
    }

    default:
        InterlockedIncrement64(&g_ElishPepCounters.PpmOtherCalls);
        return FALSE;
    }
}

/* --------------------------------------------------------------------------
 * Initialization and PoFx registration (PASSIVE_LEVEL)
 * -------------------------------------------------------------------------- */
VOID
ElishPepPpmInit(VOID)
{
    ULONG CpuIdx;
    ULONG64 Now;

    g_ElishPepCounters.Signature = ELISHPEP_SIGNATURE;
    g_ElishPepCounters.Version   = ELISHPEP_VERSION;
    g_ElishPepCounters.Size      = sizeof(ELISHPEP_COUNTERS);

    g_ElishPepPluginHandle = NULL;
    RtlZeroMemory(&g_ElishPepKernelInfo, sizeof(g_ElishPepKernelInfo));
    RtlZeroMemory(g_ElishPepCpus, sizeof(g_ElishPepCpus));

    Now = (ULONG64)KeQueryPerformanceCounter(NULL).QuadPart;
    for (CpuIdx = 0u; CpuIdx < ELISHPEP_MAX_CPUS; CpuIdx++) {
        g_ElishPepCpus[CpuIdx].CpuIndex = CpuIdx;
        if (CpuIdx < 4u) {
            g_ElishPepCpus[CpuIdx].DomainId = ELISHPEP_DOMAIN_SILVER;
        } else if (CpuIdx < 7u) {
            g_ElishPepCpus[CpuIdx].DomainId = ELISHPEP_DOMAIN_GOLD;
        } else {
            g_ElishPepCpus[CpuIdx].DomainId = ELISHPEP_DOMAIN_PRIME;
        }
        g_ElishPepCpus[CpuIdx].LastQpc = Now;
    }
}

NTSTATUS
ElishPepPpmRegister(VOID)
{
    PEP_INFORMATION Info;
    NTSTATUS Status;

    RtlZeroMemory(&Info, sizeof(Info));
    Info.Version                     = PEP_INFORMATION_VERSION;
    Info.Size                        = sizeof(Info);
    Info.AcceptDeviceNotification    = ElishPepAcceptDevice;
    Info.AcceptProcessorNotification = ElishPepAcceptProcessor;
    Info.AcceptAcpiNotification      = NULL;

    RtlZeroMemory(&g_ElishPepKernelInfo, sizeof(g_ElishPepKernelInfo));
    g_ElishPepKernelInfo.Version = PEP_KERNEL_INFORMATION_V3;
    g_ElishPepKernelInfo.Size    = sizeof(g_ElishPepKernelInfo);

    /*
     * Bit 31 (0x80000000) advances PopFxPluginListInsertPosition so elishpep
     * stays permanently at the HEAD of PopFxPluginList ahead of qcpep (which
     * registers later with Flags=1). elishpep claims only CPU0..CPU7 and
     * declines all other devices so qcpep continues managing SoC peripherals.
     */
    Status = PoFxRegisterPluginEx(&Info,
                                  0x80000000ull,
                                  &g_ElishPepKernelInfo);
    InterlockedExchange(&g_ElishPepCounters.RegisterStatus, (LONG)Status);

    if (NT_SUCCESS(Status)) {
        g_ElishPepPluginHandle = g_ElishPepKernelInfo.Plugin;
        InterlockedExchange((volatile LONG *)&g_ElishPepCounters.Registered, 1);
        if (g_ElishPepConfig.VerboseDebug != 0u) {
            DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_INFO_LEVEL,
                       "elishpep: PoFxRegisterPluginEx OK plugin=%p\n",
                       g_ElishPepPluginHandle);
        }
    } else {
        DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_ERROR_LEVEL,
                   "elishpep: PoFxRegisterPluginEx failed 0x%08x\n",
                   (ULONG)Status);
    }

    return Status;
}

/* --------------------------------------------------------------------------
 * Diagnostics snapshot and counter reset
 * -------------------------------------------------------------------------- */
VOID
ElishPepCopyDomainsSnapshot(
    _Out_ PELISHPEP_DOMAINS_OUT Out
    )
{
    ULONG DomIdx;

    if (Out == NULL) {
        return;
    }

    RtlZeroMemory(Out, sizeof(*Out));
    Out->Signature = ELISHPEP_SIGNATURE;
    Out->Count     = ELISHPEP_DOMAIN_COUNT;

    for (DomIdx = 0u; DomIdx < ELISHPEP_DOMAIN_COUNT; DomIdx++) {
        const ELISHPEP_DOMAIN *Dom = &g_ElishPepDomains[DomIdx];
        PELISHPEP_DOMAIN_SNAPSHOT Snap = &Out->Domains[DomIdx];
        ULONG AppliedIdx;

        Snap->DomainId      = Dom->DomainId;
        Snap->StateCount    = Dom->StateCount;
        Snap->HwEnabled     = Dom->HwEnabled ? 1u : 0u;
        Snap->UsingFallback = Dom->UsingFallback ? 1u : 0u;

        AppliedIdx = (ULONG)ReadNoFence(&Dom->AppliedStateIdx);
        if (Dom->StateCount > 0u) {
            Snap->LowestFreqMhz  = Dom->States[0].FrequencyMhz;
            Snap->NominalFreqMhz = Dom->NominalFreqMhz;
            Snap->HighestFreqMhz = Dom->States[Dom->StateCount - 1u].FrequencyMhz;
            if (AppliedIdx >= Dom->StateCount) {
                AppliedIdx = Dom->StateCount - 1u;
            }
            Snap->CurrentFreqMhz = Dom->States[AppliedIdx].FrequencyMhz;
        }

        Snap->RequestedStateIdx = (ULONG)ReadNoFence(&Dom->RequestedStateIdx);
        Snap->AppliedStateIdx   = (ULONG)ReadNoFence(&Dom->AppliedStateIdx);
        Snap->AppliedLutIdx     = (ULONG)ReadNoFence(&Dom->AppliedLutIdx);
        Snap->ThermalCapIdx     = (ULONG)ReadNoFence(&Dom->ThermalCapIdx);
        Snap->ThermalStage      = (ULONG)ReadNoFence(&Dom->ThermalStage);
        Snap->LastTempMc        = ReadNoFence(&Dom->LastTempMc);
        Snap->EpssWriteCount    = (ULONG)ReadNoFence(&Dom->EpssWriteCount);
        Snap->EpssMismatchCount = (ULONG)ReadNoFence(&Dom->EpssMismatchCount);
    }
}

VOID
ElishPepResetCounters(VOID)
{
    InterlockedExchange(&g_ElishPepCounters.DpmPrepareCalls, 0);
    InterlockedExchange(&g_ElishPepCounters.DpmRegisterCalls, 0);
    InterlockedExchange(&g_ElishPepCounters.DpmOtherCalls, 0);

    InterlockedExchange64(&g_ElishPepCounters.PpmQueryCapabilities, 0);
    InterlockedExchange64(&g_ElishPepCounters.PpmQueryPerfCapabilities, 0);
    InterlockedExchange64(&g_ElishPepCounters.PpmQueryDiscreteStates, 0);
    InterlockedExchange64(&g_ElishPepCounters.PpmQueryDomainInfo, 0);
    InterlockedExchange64(&g_ElishPepCounters.PpmPerfConstraints, 0);
    InterlockedExchange64(&g_ElishPepCounters.PpmPerfSet, 0);
    InterlockedExchange64(&g_ElishPepCounters.PpmPerfSetState, 0);
    InterlockedExchange64(&g_ElishPepCounters.PpmPerfCheckComplete, 0);
    InterlockedExchange64(&g_ElishPepCounters.PpmQueryFeedbackCounters, 0);
    InterlockedExchange64(&g_ElishPepCounters.PpmFeedbackRead, 0);
    InterlockedExchange64(&g_ElishPepCounters.PpmLpiCalls, 0);
    InterlockedExchange64(&g_ElishPepCounters.PpmOtherCalls, 0);

    g_ElishPepCounters.LastPerfCheckTime = 0ull;
    InterlockedExchange((volatile LONG *)&g_ElishPepCounters.GoodTicks, 0);
    InterlockedExchange((volatile LONG *)&g_ElishPepCounters.TsensPolls, 0);
}
