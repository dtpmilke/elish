/*
 * elishpep_hw.c — Hardware module for elishpep (Xiaomi Pad 5 Pro / SM8250-AC).
 *
 * Manages:
 *   - EPSS MMIO mapping, LUT probing, and IRQL-safe perf state programming
 *     (Silver 0x18591000, Gold 0x18592000, Prime 0x18593000)
 *   - Read-only TSENS v2.4 polling (TSENS0 SROT 0xC222000, TM 0xC263000)
 *   - Cluster thermal hysteresis and ceiling enforcement (thermal-ctl3 model)
 */
#include "elishpep.h"

/* Global hardware state (g_ElishPepDomains, g_ElishPepTsens) is defined in elishpep_ppm.c. */

/* --------------------------------------------------------------------------
 * Static fallback OPP tables (SM8250-AC / elish) used only if EPSS MMIO
 * is unavailable, disabled, or yields fewer than 2 LUT entries.
 * -------------------------------------------------------------------------- */
static const ULONG g_FallbackSilverMhz[] = {
    300u, 403u, 499u, 595u, 691u, 806u, 902u, 998u,
    1094u, 1209u, 1305u, 1401u, 1497u, 1612u, 1708u, 1805u
};

static const ULONG g_FallbackGoldMhz[] = {
    710u, 825u, 940u, 1056u, 1171u, 1286u, 1401u, 1497u,
    1612u, 1708u, 1805u, 1920u, 2016u, 2131u, 2227u, 2323u, 2419u
};

static const ULONG g_FallbackPrimeMhz[] = {
    844u, 960u, 1075u, 1190u, 1305u, 1420u, 1536u, 1651u,
    1766u, 1881u, 1996u, 2112u, 2227u, 2342u, 2419u, 2553u,
    2649u, 2745u, 2841u, 2956u, 3072u, 3187u
};

/* --------------------------------------------------------------------------
 * Internal helpers
 * -------------------------------------------------------------------------- */
static ULONG
ElishPepHwGetPerfScalePct(_In_ ULONG DomainId)
{
    if (DomainId == ELISHPEP_DOMAIN_SILVER) {
        ULONG pct = g_ElishPepConfig.SilverPerfScalePct;
        if (pct == 0u) {
            return 100u;
        }
        if (pct < 10u) {
            return 10u;
        }
        if (pct > 1000u) {
            return 1000u;
        }
        return pct;
    }
    return 100u;
}

static ULONG
ElishPepHwGetRegMaxConfig(_In_ ULONG DomainId)
{
    switch (DomainId) {
    case ELISHPEP_DOMAIN_SILVER: return g_ElishPepConfig.MaxLevelSilver;
    case ELISHPEP_DOMAIN_GOLD:   return g_ElishPepConfig.MaxLevelGold;
    case ELISHPEP_DOMAIN_PRIME:  return g_ElishPepConfig.MaxLevelPrime;
    default:                     return 0xFFFFFFFFu;
    }
}

static VOID
ElishPepHwFinalizeDomainMetrics(_Inout_ PELISHPEP_DOMAIN Dom)
{
    ULONG i;
    ULONG scalePct;
    ULONG maxIdx;
    ULONG regMax;
    ULONG nlIdx;

    if (Dom->StateCount == 0u) {
        return;
    }

    scalePct = ElishPepHwGetPerfScalePct(Dom->DomainId);

    for (i = 0u; i < Dom->StateCount; i++) {
        ULONG freq = Dom->States[i].FrequencyMhz;
        ULONG64 perf64 = ((ULONG64)freq * (ULONG64)scalePct) / 100ull;
        ULONG perf;
        if (perf64 == 0ull) {
            perf = 1u;
        } else if (perf64 > 0xFFFFFFFFull) {
            perf = 0xFFFFFFFFu;
        } else {
            perf = (ULONG)perf64;
        }
        if ((i > 0u) && (perf <= Dom->States[i - 1u].Performance)) {
            perf = Dom->States[i - 1u].Performance + 1u;
        }
        Dom->States[i].Performance = perf;
    }

    maxIdx = Dom->StateCount - 1u;
    nlIdx = Dom->StateCount / 4u;
    if (nlIdx > maxIdx) {
        nlIdx = maxIdx;
    }

    Dom->LowestPerf          = Dom->States[0].Performance;
    Dom->LowestNonlinearPerf = Dom->States[nlIdx].Performance;
    Dom->HighestPerf         = Dom->States[maxIdx].Performance;
    Dom->NominalPerf         = Dom->HighestPerf;
    Dom->NominalFreqMhz      = Dom->States[maxIdx].FrequencyMhz;

    regMax = ElishPepHwGetRegMaxConfig(Dom->DomainId);
    if (regMax > maxIdx) {
        regMax = maxIdx;
    }
    Dom->RegMaxIdx = regMax;

    InterlockedExchange(&Dom->ThermalCapIdx, (LONG)maxIdx);
    InterlockedExchange(&Dom->ThermalStage, 0L);
    Dom->ThermalUpPend = 0u;
    InterlockedExchange(&Dom->LastTempMc, 0L);
    InterlockedExchange(&Dom->TempValid, 0L);

    InterlockedExchange(&Dom->RequestedStateIdx, (LONG)regMax);
    InterlockedExchange(&Dom->AppliedStateIdx, (LONG)regMax);
    InterlockedExchange(&Dom->AppliedLutIdx, (LONG)Dom->States[regMax].HwLutIndex);
}

static VOID
ElishPepHwPopulateFallback(
    _Inout_ PELISHPEP_DOMAIN Dom,
    _In_reads_(Count) const ULONG *FreqsMhz,
    _In_ ULONG Count)
{
    ULONG i;

    if (Count > ELISHPEP_MAX_PERF_STATES) {
        Count = ELISHPEP_MAX_PERF_STATES;
    }

    RtlZeroMemory(Dom->States, sizeof(Dom->States));
    for (i = 0u; i < Count; i++) {
        Dom->States[i].FrequencyMhz = FreqsMhz[i];
        Dom->States[i].Performance  = FreqsMhz[i];
        Dom->States[i].HwLutIndex   = i;
        Dom->States[i].LVal         = (FreqsMhz[i] * 10u + 96u) / 192u;
    }

    Dom->StateCount    = Count;
    Dom->HwEnabled     = FALSE;
    Dom->UsingFallback = TRUE;

    ElishPepHwFinalizeDomainMetrics(Dom);
}

static LONG
ElishPepTsensCodeToMilli(_In_ ULONG Code)
{
    LONG c = (LONG)(Code & ELISHPEP_TSENS_SN_CODE_MASK);
    if (c & (LONG)ELISHPEP_TSENS_SN_SIGN_BIT) {
        c |= ~(LONG)ELISHPEP_TSENS_SN_CODE_MASK;
    }
    return c * 100L;
}

static ULONG
ElishPepStageRaw(_In_ LONG TempMc, _In_ LONG T1, _In_ LONG T2)
{
    if (TempMc >= ELISHPEP_T_MINFREQ_MC) {
        return 3u;
    }
    if (TempMc >= T2) {
        return 2u;
    }
    if (TempMc >= T1) {
        return 1u;
    }
    return 0u;
}

/*
 * Thermal stage hysteresis matching thermal-ctl3 (including case 0 fix):
 *   Stage 0 = no cap (maxIdx)
 *   Stage 1 = 2/3 of maxIdx (2-poll confirmation on entry from 0)
 *   Stage 2 = 1/2 of maxIdx (immediate jump on rapid heating >= T2)
 *   Stage 3 = 0 (minimum frequency, >= 110 C)
 * Step down by 1 stage when TempMc < threshold - ELISHPEP_T_HYST_MC.
 */
static VOID
ElishPepStageUpdate(
    _Inout_ ULONG *Stage,
    _Inout_ ULONG *UpPend,
    _In_ LONG TempMc,
    _In_ LONG T1,
    _In_ LONG T2)
{
    ULONG raw = ElishPepStageRaw(TempMc, T1, T2);

    if (raw > *Stage) {
        if (raw >= 2u) {
            *Stage  = raw;
            *UpPend = 0u;
        } else if (*UpPend == 1u) {
            *Stage  = 1u;
            *UpPend = 0u;
        } else {
            *UpPend = 1u;
        }
        return;
    }

    *UpPend = 0u;

    switch (*Stage) {
    case 0u:
        break;
    case 1u:
        if (TempMc < T1 - ELISHPEP_T_HYST_MC) {
            *Stage = 0u;
        }
        break;
    case 2u:
        if (TempMc < T2 - ELISHPEP_T_HYST_MC) {
            *Stage = 1u;
        }
        break;
    case 3u:
        if (TempMc < ELISHPEP_T_MINFREQ_MC - ELISHPEP_T_HYST_MC) {
            *Stage = 2u;
        }
        break;
    default:
        break;
    }
}

static ULONG
ElishPepCapIndexForStage(_In_ ULONG Stage, _In_ ULONG MaxIdx)
{
    switch (Stage) {
    case 1u: return MaxIdx - (MaxIdx / 3u);
    case 2u: return MaxIdx / 2u;
    case 3u: return 0u;
    default: return MaxIdx;
    }
}

/* --------------------------------------------------------------------------
 * Public Hardware Module API
 * -------------------------------------------------------------------------- */
VOID
ElishPepHwInitDefaults(VOID)
{
    RtlZeroMemory(g_ElishPepDomains, sizeof(g_ElishPepDomains));
    RtlZeroMemory(&g_ElishPepTsens, sizeof(g_ElishPepTsens));

    /* Domain 0: Silver (Cortex-A55, CPU 0..3) */
    g_ElishPepDomains[ELISHPEP_DOMAIN_SILVER].DomainId = ELISHPEP_DOMAIN_SILVER;
    g_ElishPepDomains[ELISHPEP_DOMAIN_SILVER].FirstCpu = 0u;
    g_ElishPepDomains[ELISHPEP_DOMAIN_SILVER].CpuCount = 4u;
    g_ElishPepDomains[ELISHPEP_DOMAIN_SILVER].EpssPhys = ELISHPEP_EPSS_SILVER_PA;
    ElishPepHwPopulateFallback(
        &g_ElishPepDomains[ELISHPEP_DOMAIN_SILVER],
        g_FallbackSilverMhz,
        RTL_NUMBER_OF(g_FallbackSilverMhz));

    /* Domain 1: Gold (Cortex-A77, CPU 4..6) */
    g_ElishPepDomains[ELISHPEP_DOMAIN_GOLD].DomainId = ELISHPEP_DOMAIN_GOLD;
    g_ElishPepDomains[ELISHPEP_DOMAIN_GOLD].FirstCpu = 4u;
    g_ElishPepDomains[ELISHPEP_DOMAIN_GOLD].CpuCount = 3u;
    g_ElishPepDomains[ELISHPEP_DOMAIN_GOLD].EpssPhys = ELISHPEP_EPSS_GOLD_PA;
    ElishPepHwPopulateFallback(
        &g_ElishPepDomains[ELISHPEP_DOMAIN_GOLD],
        g_FallbackGoldMhz,
        RTL_NUMBER_OF(g_FallbackGoldMhz));

    /* Domain 2: Prime (Cortex-A77, CPU 7) */
    g_ElishPepDomains[ELISHPEP_DOMAIN_PRIME].DomainId = ELISHPEP_DOMAIN_PRIME;
    g_ElishPepDomains[ELISHPEP_DOMAIN_PRIME].FirstCpu = 7u;
    g_ElishPepDomains[ELISHPEP_DOMAIN_PRIME].CpuCount = 1u;
    g_ElishPepDomains[ELISHPEP_DOMAIN_PRIME].EpssPhys = ELISHPEP_EPSS_PRIME_PA;
    ElishPepHwPopulateFallback(
        &g_ElishPepDomains[ELISHPEP_DOMAIN_PRIME],
        g_FallbackPrimeMhz,
        RTL_NUMBER_OF(g_FallbackPrimeMhz));
}

NTSTATUS
ElishPepHwMapAndProbe(VOID)
{
    ULONG d;
    PHYSICAL_ADDRESS pa;

    /* 1. Map and probe EPSS MMIO for each CPU cluster domain */
    for (d = 0u; d < ELISHPEP_DOMAIN_COUNT; d++) {
        PELISHPEP_DOMAIN dom = &g_ElishPepDomains[d];
        ULONG enableReg;
        ULONG i;
        ULONG prevLval = 0u;
        ULONG count = 0u;
        ELISHPEP_STATE_ENTRY probed[ELISHPEP_MAX_PERF_STATES];

        pa.QuadPart = (LONGLONG)dom->EpssPhys;
        dom->EpssVa = (PUCHAR)MmMapIoSpaceEx(
            pa,
            ELISHPEP_MAP_SIZE,
            PAGE_READWRITE | PAGE_NOCACHE);

        if (dom->EpssVa == NULL) {
            dom->HwEnabled     = FALSE;
            dom->UsingFallback = TRUE;
            ElishPepHwFinalizeDomainMetrics(dom);
            continue;
        }

        enableReg = READ_REGISTER_ULONG((PULONG)(dom->EpssVa + ELISHPEP_EPSS_REG_ENABLE));
        if ((enableReg & 1u) == 0u) {
            MmUnmapIoSpace(dom->EpssVa, ELISHPEP_MAP_SIZE);
            dom->EpssVa        = NULL;
            dom->HwEnabled     = FALSE;
            dom->UsingFallback = TRUE;
            ElishPepHwFinalizeDomainMetrics(dom);
            continue;
        }

        RtlZeroMemory(probed, sizeof(probed));
        for (i = 0u; i < ELISHPEP_EPSS_LUT_MAX; i++) {
            ULONG raw = READ_REGISTER_ULONG(
                (PULONG)(dom->EpssVa + ELISHPEP_EPSS_REG_FREQ_LUT + ELISHPEP_EPSS_LUT_STRIDE * i));
            ULONG lval = raw & 0xFFu;

            if (lval == 0u || (i > 0u && lval == prevLval)) {
                break;
            }
            prevLval = lval;

            /* Deduplicate strictly ascending L_VAL entries */
            if (count > 0u && lval <= probed[count - 1u].LVal) {
                continue;
            }

            {
                ULONG freqMhz = (lval * 192u + 5u) / 10u;
                if (freqMhz == 0u) {
                    freqMhz = 1u;
                }
                probed[count].FrequencyMhz = freqMhz;
                probed[count].Performance  = freqMhz;
                probed[count].HwLutIndex   = i;
                probed[count].LVal         = lval;
                count++;
                if (count >= ELISHPEP_MAX_PERF_STATES) {
                    break;
                }
            }
        }

        if (count >= 2u) {
            ULONG curLut;
            ULONG matchedIdx = 0u;
            BOOLEAN found = FALSE;

            RtlCopyMemory(dom->States, probed, sizeof(probed));
            dom->StateCount    = count;
            dom->HwEnabled     = TRUE;
            dom->UsingFallback = FALSE;
            ElishPepHwFinalizeDomainMetrics(dom);

            /* Synchronize initial AppliedStateIdx/AppliedLutIdx with live hardware */
            curLut = READ_REGISTER_ULONG((PULONG)(dom->EpssVa + ELISHPEP_EPSS_REG_PERF_STATE));
            for (i = 0u; i < dom->StateCount; i++) {
                if (dom->States[i].HwLutIndex == curLut) {
                    matchedIdx = i;
                    found = TRUE;
                    break;
                }
            }
            if (found) {
                InterlockedExchange(&dom->AppliedStateIdx, (LONG)matchedIdx);
                InterlockedExchange(&dom->AppliedLutIdx, (LONG)curLut);
            }
        } else {
            MmUnmapIoSpace(dom->EpssVa, ELISHPEP_MAP_SIZE);
            dom->EpssVa        = NULL;
            dom->HwEnabled     = FALSE;
            dom->UsingFallback = TRUE;
            ElishPepHwFinalizeDomainMetrics(dom);
        }

        if (g_ElishPepConfig.VerboseDebug && KeGetCurrentIrql() == PASSIVE_LEVEL) {
            DbgPrintEx(
                DPFLTR_IHVDRIVER_ID,
                DPFLTR_INFO_LEVEL,
                "elishpep: dom%u hw=%u fb=%u states=%u freq=%u..%u MHz perf=%u..%u regMax=%u\n",
                dom->DomainId,
                (ULONG)dom->HwEnabled,
                (ULONG)dom->UsingFallback,
                dom->StateCount,
                dom->States[0].FrequencyMhz,
                dom->States[dom->StateCount - 1u].FrequencyMhz,
                dom->LowestPerf,
                dom->HighestPerf,
                dom->RegMaxIdx);
        }
    }

    return STATUS_SUCCESS;
}

/*
 * Deferred TSENS0 probe (read-only). Called from IoRegisterBootDriverReinitialization
 * after ACPI/qcpep clocks are up — never during Start=0 DriverEntry.
 * Idempotent: returns immediately if already mapped.
 */
VOID
ElishPepHwProbeTsens(VOID)
{
    PHYSICAL_ADDRESS pa;

    if (g_ElishPepTsens.SrotVa != NULL || g_ElishPepTsens.TmVa != NULL) {
        return;
    }

    pa.QuadPart = (LONGLONG)ELISHPEP_TSENS0_SROT_PA;
    g_ElishPepTsens.SrotVa = (PUCHAR)MmMapIoSpaceEx(
        pa,
        ELISHPEP_MAP_SIZE,
        PAGE_READONLY | PAGE_NOCACHE);

    pa.QuadPart = (LONGLONG)ELISHPEP_TSENS0_TM_PA;
    g_ElishPepTsens.TmVa = (PUCHAR)MmMapIoSpaceEx(
        pa,
        ELISHPEP_MAP_SIZE,
        PAGE_READONLY | PAGE_NOCACHE);

    if (g_ElishPepTsens.SrotVa != NULL && g_ElishPepTsens.TmVa != NULL) {
        ULONG ctrl = READ_REGISTER_ULONG(
            (PULONG)(g_ElishPepTsens.SrotVa + ELISHPEP_TSENS_REG_CTRL));

        g_ElishPepTsens.Online = ((ctrl & ELISHPEP_TSENS_EN_BIT) != 0u) ? TRUE : FALSE;
        g_ElishPepTsens.SensorMask =
            (ctrl >> ELISHPEP_TSENS_SENSOR_SHIFT) & ELISHPEP_TSENS_SENSOR_MASK;

        if (g_ElishPepTsens.Online) {
            ULONG trdy = READ_REGISTER_ULONG(
                (PULONG)(g_ElishPepTsens.TmVa + ELISHPEP_TSENS_REG_TRDY));
            g_ElishPepTsens.Ready = ((trdy & ELISHPEP_TSENS_TRDY_BIT) != 0u) ? TRUE : FALSE;
        } else {
            g_ElishPepTsens.Ready = FALSE;
        }
    } else {
        if (g_ElishPepTsens.SrotVa != NULL) {
            MmUnmapIoSpace(g_ElishPepTsens.SrotVa, ELISHPEP_MAP_SIZE);
            g_ElishPepTsens.SrotVa = NULL;
        }
        if (g_ElishPepTsens.TmVa != NULL) {
            MmUnmapIoSpace(g_ElishPepTsens.TmVa, ELISHPEP_MAP_SIZE);
            g_ElishPepTsens.TmVa = NULL;
        }
        g_ElishPepTsens.Online     = FALSE;
        g_ElishPepTsens.Ready      = FALSE;
        g_ElishPepTsens.SensorMask = 0u;
    }

    InterlockedExchange(&g_ElishPepCounters.TsensOnline, g_ElishPepTsens.Online ? 1L : 0L);

    if (g_ElishPepConfig.VerboseDebug && KeGetCurrentIrql() == PASSIVE_LEVEL) {
        DbgPrintEx(
            DPFLTR_IHVDRIVER_ID,
            DPFLTR_INFO_LEVEL,
            "elishpep: tsens0 online=%u ready=%u mask=0x%04X\n",
            (ULONG)g_ElishPepTsens.Online,
            (ULONG)g_ElishPepTsens.Ready,
            g_ElishPepTsens.SensorMask);
    }
}

VOID
ElishPepHwUnmap(VOID)
{
    ULONG d;

    for (d = 0u; d < ELISHPEP_DOMAIN_COUNT; d++) {
        PELISHPEP_DOMAIN dom = &g_ElishPepDomains[d];
        dom->HwEnabled = FALSE;
        if (dom->EpssVa != NULL) {
            MmUnmapIoSpace(dom->EpssVa, ELISHPEP_MAP_SIZE);
            dom->EpssVa = NULL;
        }
    }

    g_ElishPepTsens.Online = FALSE;
    g_ElishPepTsens.Ready  = FALSE;
    if (g_ElishPepTsens.SrotVa != NULL) {
        MmUnmapIoSpace(g_ElishPepTsens.SrotVa, ELISHPEP_MAP_SIZE);
        g_ElishPepTsens.SrotVa = NULL;
    }
    if (g_ElishPepTsens.TmVa != NULL) {
        MmUnmapIoSpace(g_ElishPepTsens.TmVa, ELISHPEP_MAP_SIZE);
        g_ElishPepTsens.TmVa = NULL;
    }

    InterlockedExchange(&g_ElishPepCounters.TsensOnline, 0L);
}

/*
 * IRQL-safe (PASSIVE_LEVEL .. HIGH_LEVEL).
 * Must NOT call DbgPrint, Zw*, allocate memory, or acquire DISPATCH-only locks.
 */
VOID
ElishPepHwApplyDomainState(
    _In_ ULONG DomainId,
    _In_ ULONG RequestedIdx,
    _In_ BOOLEAN ForceWrite)
{
    PELISHPEP_DOMAIN dom;
    ULONG maxIdx;
    ULONG clampedReq;
    ULONG targetIdx;
    LONG thermCap;
    LONG prevApplied;
    ULONG targetLutIdx;
    LONG prevLutIdx;
    LONG prevWrites;
    LONG blocked;

    if (DomainId >= ELISHPEP_DOMAIN_COUNT) {
        return;
    }

    dom = &g_ElishPepDomains[DomainId];
    if (dom->StateCount == 0u) {
        return;
    }

    maxIdx = dom->StateCount - 1u;
    clampedReq = (RequestedIdx > maxIdx) ? maxIdx : RequestedIdx;
    InterlockedExchange(&dom->RequestedStateIdx, (LONG)clampedReq);

    targetIdx = clampedReq;

    thermCap = InterlockedCompareExchange(&dom->ThermalCapIdx, 0L, 0L);
    if (thermCap < 0L) {
        thermCap = 0L;
    }
    if ((ULONG)thermCap < targetIdx) {
        targetIdx = (ULONG)thermCap;
    }
    if (dom->RegMaxIdx < targetIdx) {
        targetIdx = dom->RegMaxIdx;
    }
    if (targetIdx > maxIdx) {
        targetIdx = maxIdx;
    }

    prevApplied = InterlockedCompareExchange(&dom->AppliedStateIdx, 0L, 0L);
    if ((LONG)targetIdx != prevApplied) {
        /* Integrate feedback using the outgoing state BEFORE switching AppliedStateIdx */
        ElishPepIntegrateDomainFeedback(DomainId);
        InterlockedExchange(&dom->AppliedStateIdx, (LONG)targetIdx);
    }

    targetLutIdx = dom->States[targetIdx].HwLutIndex;
    prevLutIdx   = InterlockedCompareExchange(&dom->AppliedLutIdx, 0L, 0L);
    prevWrites   = InterlockedCompareExchange(&dom->EpssWriteCount, 0L, 0L);
    blocked      = InterlockedCompareExchange(&g_ElishPepCounters.EpssWriterBlocked, 0L, 0L);

    if (dom->HwEnabled && blocked == 0L && dom->EpssVa != NULL) {
        ULONG cur = READ_REGISTER_ULONG((PULONG)(dom->EpssVa + ELISHPEP_EPSS_REG_PERF_STATE));
        if (prevWrites > 0L && cur != (ULONG)prevLutIdx) {
            InterlockedIncrement(&dom->EpssMismatchCount);
        }
        if (ForceWrite || cur != targetLutIdx) {
            InterlockedIncrement(&dom->EpssWriteCount);
            InterlockedExchange(&dom->AppliedLutIdx, (LONG)targetLutIdx);
            WRITE_REGISTER_ULONG((PULONG)(dom->EpssVa + ELISHPEP_EPSS_REG_PERF_STATE), targetLutIdx);
        } else {
            InterlockedExchange(&dom->AppliedLutIdx, (LONG)targetLutIdx);
        }
    } else {
        InterlockedExchange(&dom->AppliedLutIdx, (LONG)targetLutIdx);
    }
}

VOID
ElishPepHwKeepaliveTick(VOID)
{
    ULONG d;

    if (g_ElishPepConfig.EpssKeepalive == 0u) {
        return;
    }
    if (InterlockedCompareExchange(&g_ElishPepCounters.EpssWriterBlocked, 0L, 0L) != 0L) {
        return;
    }

    for (d = 0u; d < ELISHPEP_DOMAIN_COUNT; d++) {
        PELISHPEP_DOMAIN dom = &g_ElishPepDomains[d];
        LONG wrBefore;
        LONG expectedLut;
        ULONG cur;

        if (!dom->HwEnabled || dom->EpssVa == NULL || dom->StateCount == 0u) {
            continue;
        }

        wrBefore    = InterlockedCompareExchange(&dom->EpssWriteCount, 0L, 0L);
        expectedLut = InterlockedCompareExchange(&dom->AppliedLutIdx, 0L, 0L);
        cur = READ_REGISTER_ULONG((PULONG)(dom->EpssVa + ELISHPEP_EPSS_REG_PERF_STATE));
        if (cur != (ULONG)expectedLut) {
            if (InterlockedCompareExchange(&dom->EpssWriteCount, 0L, 0L) != wrBefore ||
                InterlockedCompareExchange(&dom->AppliedLutIdx, 0L, 0L) != expectedLut) {
                continue;
            }
            if (wrBefore > 0L) {
                InterlockedIncrement(&dom->EpssMismatchCount);
            }
            InterlockedIncrement(&dom->EpssWriteCount);
            WRITE_REGISTER_ULONG((PULONG)(dom->EpssVa + ELISHPEP_EPSS_REG_PERF_STATE), (ULONG)expectedLut);
        }
    }
}

VOID
ElishPepHwPollTsensAndUpdateCaps(VOID)
{
    ULONG ch;
    ULONG d;
    ULONG trdy;
    LONG tmaxSilver = -273000L;
    LONG tmaxBig    = -273000L;
    BOOLEAN validSilver = FALSE;
    BOOLEAN validBig    = FALSE;

    if (g_ElishPepConfig.ThermEnable == 0u) {
        for (d = 0u; d < ELISHPEP_DOMAIN_COUNT; d++) {
            PELISHPEP_DOMAIN dom = &g_ElishPepDomains[d];
            if (dom->StateCount > 0u) {
                InterlockedExchange(&dom->ThermalStage, 0L);
                InterlockedExchange(&dom->ThermalCapIdx, (LONG)(dom->StateCount - 1u));
            }
        }
        return;
    }

    if (!g_ElishPepTsens.Online || g_ElishPepTsens.TmVa == NULL) {
        return;
    }

    trdy = READ_REGISTER_ULONG((PULONG)(g_ElishPepTsens.TmVa + ELISHPEP_TSENS_REG_TRDY));
    g_ElishPepTsens.Ready = ((trdy & ELISHPEP_TSENS_TRDY_BIT) != 0u) ? TRUE : FALSE;
    if (!g_ElishPepTsens.Ready) {
        return;
    }

    for (ch = 0u; ch < ELISHPEP_TSENS_NCH; ch++) {
        ULONG bit = 1u << ch;
        ULONG retry;
        ULONG code = 0u;
        BOOLEAN valid = FALSE;
        LONG milli;

        if ((g_ElishPepTsens.SensorMask & bit) == 0u) {
            continue;
        }
        if (((ELISHPEP_TSENS_SILVER_MASK | ELISHPEP_TSENS_BIG_MASK) & bit) == 0u) {
            continue;
        }

        for (retry = 0u; retry < 3u; retry++) {
            code = READ_REGISTER_ULONG(
                (PULONG)(g_ElishPepTsens.TmVa + ELISHPEP_TSENS_REG_SN_BASE + 4u * ch));
            if ((code & ELISHPEP_TSENS_SN_VALID_BIT) != 0u) {
                valid = TRUE;
                break;
            }
        }
        if (!valid) {
            continue;
        }

        milli = ElishPepTsensCodeToMilli(code);
        if (milli < ELISHPEP_T_MIN_VALID_MC || milli > ELISHPEP_T_MAX_VALID_MC) {
            continue;
        }

        if ((ELISHPEP_TSENS_SILVER_MASK & bit) != 0u) {
            if (!validSilver || milli > tmaxSilver) {
                tmaxSilver = milli;
            }
            validSilver = TRUE;
        }
        if ((ELISHPEP_TSENS_BIG_MASK & bit) != 0u) {
            if (!validBig || milli > tmaxBig) {
                tmaxBig = milli;
            }
            validBig = TRUE;
        }
    }

    InterlockedIncrement((volatile LONG *)&g_ElishPepCounters.TsensPolls);

    if (validSilver) {
        PELISHPEP_DOMAIN domS = &g_ElishPepDomains[ELISHPEP_DOMAIN_SILVER];
        ULONG stageS = (ULONG)InterlockedCompareExchange(&domS->ThermalStage, 0L, 0L);

        InterlockedExchange(&g_ElishPepCounters.LastTmaxSilverMc, tmaxSilver);
        InterlockedExchange(&domS->LastTempMc, tmaxSilver);
        InterlockedExchange(&domS->TempValid, 1L);

        ElishPepStageUpdate(
            &stageS,
            &domS->ThermalUpPend,
            tmaxSilver,
            ELISHPEP_T1_SILVER_MC,
            ELISHPEP_T2_SILVER_MC);
        InterlockedExchange(&domS->ThermalStage, (LONG)stageS);
    }

    if (validBig) {
        PELISHPEP_DOMAIN domG = &g_ElishPepDomains[ELISHPEP_DOMAIN_GOLD];
        PELISHPEP_DOMAIN domP = &g_ElishPepDomains[ELISHPEP_DOMAIN_PRIME];
        ULONG stageB = (ULONG)InterlockedCompareExchange(&domG->ThermalStage, 0L, 0L);

        InterlockedExchange(&g_ElishPepCounters.LastTmaxBigMc, tmaxBig);
        InterlockedExchange(&domG->LastTempMc, tmaxBig);
        InterlockedExchange(&domG->TempValid, 1L);
        InterlockedExchange(&domP->LastTempMc, tmaxBig);
        InterlockedExchange(&domP->TempValid, 1L);

        ElishPepStageUpdate(
            &stageB,
            &domG->ThermalUpPend,
            tmaxBig,
            ELISHPEP_T1_BIG_MC,
            ELISHPEP_T2_BIG_MC);
        InterlockedExchange(&domG->ThermalStage, (LONG)stageB);
        InterlockedExchange(&domP->ThermalStage, (LONG)stageB);
    }

    for (d = 0u; d < ELISHPEP_DOMAIN_COUNT; d++) {
        PELISHPEP_DOMAIN dom = &g_ElishPepDomains[d];
        ULONG maxIdx;
        ULONG stage;
        ULONG newCap;
        LONG applied;

        if (dom->StateCount == 0u) {
            continue;
        }

        maxIdx = dom->StateCount - 1u;
        stage  = (ULONG)InterlockedCompareExchange(&dom->ThermalStage, 0L, 0L);
        newCap = ElishPepCapIndexForStage(stage, maxIdx);
        InterlockedExchange(&dom->ThermalCapIdx, (LONG)newCap);

        applied = InterlockedCompareExchange(&dom->AppliedStateIdx, 0L, 0L);
        if (applied > (LONG)newCap) {
            ULONG req = (ULONG)InterlockedCompareExchange(&dom->RequestedStateIdx, 0L, 0L);
            ElishPepHwApplyDomainState(d, req, TRUE);
        }
    }
}

ULONG
ElishPepHwFindStateForPerf(
    _In_ const ELISHPEP_DOMAIN *Dom,
    _In_ ULONG TargetPerf)
{
    ULONG i;

    if (Dom == NULL || Dom->StateCount == 0u) {
        return 0u;
    }

    for (i = 0u; i < Dom->StateCount; i++) {
        if (Dom->States[i].Performance >= TargetPerf) {
            return i;
        }
    }

    return Dom->StateCount - 1u;
}
