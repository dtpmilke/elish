/*
 * elishpep.h — Native Windows Processor PEP driver for Xiaomi Pad 5 Pro
 * (elish, Qualcomm SM8250-AC / Snapdragon 870, ARM64).
 *
 * Implements:
 *   - PoFxRegisterPluginEx (PEPv3, PEP_FLAG_WORKER_CONCURRENCY)
 *   - DPM acceptance of ACPI processor devices (\_SB.SYSM.CLUS.CPU0..CPU7)
 *   - PPM performance states (both discrete 0x29/0x2A/0x2B and continuous 0x0D)
 *     backed by hardware EPSS MMIO (0x18591000 / 0x18592000 / 0x18593000)
 *   - Monotonic, overflow-free Delivered/Reference feedback counters (0x09/0x0A)
 *   - Built-in read-only TSENS v2.4 thermal ceiling (0xC222000 / 0xC263000)
 *   - Crash-loop Guard, two-writer protection, and IOCTL diagnostics
 */
#pragma once

#ifndef _KERNEL_MODE
#define _KERNEL_MODE 1
#endif

#ifndef PEP_KERNEL_INFORMATION_VERSION
#define PEP_KERNEL_INFORMATION_VERSION PEP_KERNEL_INFORMATION_V3
#endif

#include <ntddk.h>
#include <pep_x.h>

/* --------------------------------------------------------------------------
 * Driver constants and hardware addresses (SM8250-AC / elish)
 * -------------------------------------------------------------------------- */
#define ELISHPEP_SIGNATURE              0x50455045ul /* 'EPEP' */
#define ELISHPEP_VERSION                1u
#define ELISHPEP_POOL_TAG               0x50504C45ul /* 'ELPP' */

#define ELISHPEP_MAX_CPUS               8u
#define ELISHPEP_DOMAIN_COUNT           3u
#define ELISHPEP_MAX_PERF_STATES        40u
#define ELISHPEP_MAP_SIZE               0x1000u

/* Cluster domain IDs */
#define ELISHPEP_DOMAIN_SILVER          0u /* CPU 0..3: Cortex-A55, 300-1805 MHz */
#define ELISHPEP_DOMAIN_GOLD            1u /* CPU 4..6: Cortex-A77, 710-2419 MHz */
#define ELISHPEP_DOMAIN_PRIME           2u /* CPU 7:    Cortex-A77, 844-3187 MHz */

/* EPSS MMIO bases (qcom,cpufreq-hw-epss, verified in elishepss.c & live.dts) */
#define ELISHPEP_EPSS_SILVER_PA         0x18591000ull
#define ELISHPEP_EPSS_GOLD_PA           0x18592000ull
#define ELISHPEP_EPSS_PRIME_PA          0x18593000ull

#define ELISHPEP_EPSS_REG_ENABLE        0x000u
#define ELISHPEP_EPSS_REG_FREQ_LUT      0x100u
#define ELISHPEP_EPSS_REG_PERF_STATE    0x320u
#define ELISHPEP_EPSS_LUT_STRIDE        4u
#define ELISHPEP_EPSS_LUT_MAX           40u

/* TSENS v2.4 MMIO bases (read-only, verified in thermal-ctl3/elishtsens.c) */
#define ELISHPEP_TSENS0_SROT_PA         0x0C222000ull
#define ELISHPEP_TSENS0_TM_PA           0x0C263000ull
#define ELISHPEP_TSENS_REG_CTRL         0x004u
#define ELISHPEP_TSENS_REG_TRDY         0x0E4u
#define ELISHPEP_TSENS_REG_SN_BASE      0x0A0u
#define ELISHPEP_TSENS_EN_BIT           (1u << 0)
#define ELISHPEP_TSENS_SENSOR_SHIFT     3u
#define ELISHPEP_TSENS_SENSOR_MASK      0xFFFFu
#define ELISHPEP_TSENS_TRDY_BIT         (1u << 3)
#define ELISHPEP_TSENS_SN_VALID_BIT     (1u << 21)
#define ELISHPEP_TSENS_SN_CODE_MASK     0xFFFu
#define ELISHPEP_TSENS_SN_SIGN_BIT      0x800u
#define ELISHPEP_TSENS_NCH              16u

/* TSENS0 cluster channel masks (thermal-ctl3: excludes gpuss-0 ch15) */
#define ELISHPEP_TSENS_SILVER_MASK      0x001Eu /* ch 1..4: cpu-0-0..3 */
#define ELISHPEP_TSENS_BIG_MASK         0x7F80u /* ch 7..14: cpu-1-0..7 */

/* Thermal thresholds in milli-degrees Celsius (matching thermal-ctl3) */
#define ELISHPEP_T1_SILVER_MC           85000L
#define ELISHPEP_T2_SILVER_MC           95000L
#define ELISHPEP_T1_BIG_MC              75000L
#define ELISHPEP_T2_BIG_MC              95000L
#define ELISHPEP_T_MINFREQ_MC           110000L
#define ELISHPEP_T_HYST_MC              5000L
#define ELISHPEP_T_MIN_VALID_MC         (-20000L)
#define ELISHPEP_T_MAX_VALID_MC         150000L

/* Feedback counter indices */
#define ELISHPEP_FB_COUNTER_FREQ        0u
#define ELISHPEP_FB_COUNTER_PERF        1u
#define ELISHPEP_FB_COUNTER_COUNT       2u

/* IOCTL interface (\Device\ElishPep -> \DosDevices\ElishPep) */
#define IOCTL_ELISHPEP_GET_COUNTERS \
    CTL_CODE(FILE_DEVICE_UNKNOWN, 0x810, METHOD_BUFFERED, FILE_READ_DATA)
#define IOCTL_ELISHPEP_GET_DOMAINS \
    CTL_CODE(FILE_DEVICE_UNKNOWN, 0x811, METHOD_BUFFERED, FILE_READ_DATA)
#define IOCTL_ELISHPEP_GET_CONFIG \
    CTL_CODE(FILE_DEVICE_UNKNOWN, 0x812, METHOD_BUFFERED, FILE_READ_DATA)
#define IOCTL_ELISHPEP_RESET_COUNTERS \
    CTL_CODE(FILE_DEVICE_UNKNOWN, 0x813, METHOD_BUFFERED, FILE_WRITE_DATA)

/* --------------------------------------------------------------------------
 * Configuration (HKLM\SYSTEM\CurrentControlSet\Services\elishpep\Parameters)
 * -------------------------------------------------------------------------- */
typedef struct _ELISHPEP_CONFIG {
    ULONG RegisterAsPep;      /* 1 = call PoFxRegisterPluginEx (default 1) */
    ULONG EnableGuard;        /* 1 = crash-loop Guard protection (default 1) */
    ULONG ThermEnable;        /* 1 = TSENS thermal limiting active (default 1) */
    ULONG UseDiscreteStates;  /* 1 = expose discrete perf states 0x29/0x2B (default 1) */
    ULONG EpssKeepalive;      /* 1 = re-assert EPSS +0x320 every 1s if FW resets it (default 1) */
    ULONG ForceEpssWrite;     /* 0 = respect elishepss/elishtsens writer check (default 0) */
    ULONG HandleLpi;          /* 0 = return FALSE for 0x22..0x28 (ACPI _LPI native); 1 = accept */
    ULONG VerboseDebug;       /* 1 = DbgPrintEx on PASSIVE_LEVEL init/errors (default 1) */
    ULONG SilverPerfScalePct; /* Performance scale % for Silver cluster (default 100) */
    ULONG MaxLevelSilver;     /* Optional max state index clamp (0xFFFFFFFF = unlimited) */
    ULONG MaxLevelGold;       /* Optional max state index clamp (0xFFFFFFFF = unlimited) */
    ULONG MaxLevelPrime;      /* Optional max state index clamp (0xFFFFFFFF = unlimited) */
} ELISHPEP_CONFIG, *PELISHPEP_CONFIG;

/* --------------------------------------------------------------------------
 * Performance state and cluster domain state (NonPaged)
 * -------------------------------------------------------------------------- */
typedef struct _ELISHPEP_STATE_ENTRY {
    ULONG FrequencyMhz;   /* Frequency in MHz */
    ULONG Performance;    /* Abstract performance units (comparable across clusters) */
    ULONG HwLutIndex;     /* Hardware index to write into EPSS +0x320 */
    ULONG LVal;           /* Raw L_VAL[7:0] read from EPSS LUT */
} ELISHPEP_STATE_ENTRY, *PELISHPEP_STATE_ENTRY;

typedef struct _ELISHPEP_DOMAIN {
    ULONG     DomainId;
    ULONG     FirstCpu;
    ULONG     CpuCount;
    ULONGLONG EpssPhys;
    PUCHAR    EpssVa;
    BOOLEAN   HwEnabled;
    BOOLEAN   UsingFallback;
    UCHAR     Reserved0[2];

    ULONG     StateCount;
    ULONG     LowestPerf;
    ULONG     LowestNonlinearPerf;
    ULONG     NominalPerf;
    ULONG     HighestPerf;
    ULONG     NominalFreqMhz;

    ULONG     RegMaxIdx;            /* Registry clamp (<= StateCount - 1) */
    volatile LONG ThermalCapIdx;    /* Thermal ceiling state index (0..StateCount-1) */
    volatile LONG ThermalStage;     /* 0..3 (0=cool, 1=2/3, 2=1/2, 3=min) */
    ULONG     ThermalUpPend;        /* 2-poll confirmation counter for stage 0->1 */
    volatile LONG LastTempMc;       /* Latest valid cluster Tmax in milli-C */
    volatile LONG TempValid;        /* 1 if LastTempMc is valid */

    volatile LONG RequestedStateIdx;/* Last index requested by Windows PPM */
    volatile LONG AppliedStateIdx;  /* Effective clamped index currently active */
    volatile LONG AppliedLutIdx;    /* Hardware LUT index written to EPSS +0x320 */
    volatile LONG EpssWriteCount;   /* Number of writes to EPSS +0x320 */
    volatile LONG EpssMismatchCount;/* Count of unexpected +0x320 value before write */

    ELISHPEP_STATE_ENTRY States[ELISHPEP_MAX_PERF_STATES];
} ELISHPEP_DOMAIN, *PELISHPEP_DOMAIN;

/* --------------------------------------------------------------------------
 * Per-CPU feedback integrator and PoFx handle (NonPaged)
 * -------------------------------------------------------------------------- */
typedef struct _ELISHPEP_CPU {
    ULONG         CpuIndex;
    ULONG         DomainId;
    BOOLEAN       Prepared;
    BOOLEAN       Registered;
    UCHAR         Reserved0[2];
    POHANDLE      KernelHandle;

    /* Lock-free try-lock for IRQL-safe feedback integration (PASSIVE..HIGH) */
    volatile LONG FbLock;
    ULONG         Reserved1;
    ULONG64       LastQpc;
    ULONG64       FreqNominalAcc;
    ULONG64       FreqActualAcc;
    ULONG64       FreqRemAcc;
    ULONG64       PerfNominalAcc;
    ULONG64       PerfActualAcc;
    ULONG64       PerfRemAcc;

    /* Committed snapshots for deadlock-free fallback if HIGH_LEVEL contends */
    ULONG64       SnapFreqNominal;
    ULONG64       SnapFreqActual;
    ULONG64       SnapPerfNominal;
    ULONG64       SnapPerfActual;
} ELISHPEP_CPU, *PELISHPEP_CPU;

/* --------------------------------------------------------------------------
 * Diagnostic counters (exposed via PDB symbol and IOCTL_ELISHPEP_GET_COUNTERS)
 * -------------------------------------------------------------------------- */
typedef struct _ELISHPEP_COUNTERS {
    ULONG     Signature;
    ULONG     Version;
    ULONG     Size;
    ULONG     Registered;
    LONG      RegisterStatus;
    LONG      GuardTripped;
    LONG      EpssWriterBlocked;
    LONG      TsensOnline;

    LONG      CpusPrepared;
    LONG      CpusRegistered;
    LONG      DpmPrepareCalls;
    LONG      DpmRegisterCalls;
    LONG      DpmOtherCalls;

    LONG64    PpmQueryCapabilities;
    LONG64    PpmQueryPerfCapabilities;
    LONG64    PpmQueryDiscreteStates;
    LONG64    PpmQueryDomainInfo;
    LONG64    PpmPerfConstraints;
    LONG64    PpmPerfSet;
    LONG64    PpmPerfSetState;
    LONG64    PpmPerfCheckComplete;
    LONG64    PpmQueryFeedbackCounters;
    LONG64    PpmFeedbackRead;
    LONG64    PpmLpiCalls;
    LONG64    PpmOtherCalls;

    ULONG64   LastPerfCheckTime;
    ULONG     GoodTicks;
    ULONG     TsensPolls;
    LONG      LastTmaxSilverMc;
    LONG      LastTmaxBigMc;
} ELISHPEP_COUNTERS, *PELISHPEP_COUNTERS;

/* --------------------------------------------------------------------------
 * Snapshot returned by IOCTL_ELISHPEP_GET_DOMAINS
 * -------------------------------------------------------------------------- */
typedef struct _ELISHPEP_DOMAIN_SNAPSHOT {
    ULONG DomainId;
    ULONG StateCount;
    ULONG HwEnabled;
    ULONG UsingFallback;
    ULONG LowestFreqMhz;
    ULONG NominalFreqMhz;
    ULONG HighestFreqMhz;
    ULONG CurrentFreqMhz;
    ULONG RequestedStateIdx;
    ULONG AppliedStateIdx;
    ULONG AppliedLutIdx;
    ULONG ThermalCapIdx;
    ULONG ThermalStage;
    LONG  LastTempMc;
    ULONG EpssWriteCount;
    ULONG EpssMismatchCount;
} ELISHPEP_DOMAIN_SNAPSHOT, *PELISHPEP_DOMAIN_SNAPSHOT;

typedef struct _ELISHPEP_DOMAINS_OUT {
    ULONG Signature;
    ULONG Count;
    ELISHPEP_DOMAIN_SNAPSHOT Domains[ELISHPEP_DOMAIN_COUNT];
} ELISHPEP_DOMAINS_OUT, *PELISHPEP_DOMAINS_OUT;

/* --------------------------------------------------------------------------
 * TSENS controller state (NonPaged)
 * -------------------------------------------------------------------------- */
typedef struct _ELISHPEP_TSENS {
    PUCHAR  SrotVa;
    PUCHAR  TmVa;
    BOOLEAN Online;
    BOOLEAN Ready;
    UCHAR   Reserved[2];
    ULONG   SensorMask;
} ELISHPEP_TSENS, *PELISHPEP_TSENS;

/* --------------------------------------------------------------------------
 * Global state (NonPaged, public symbols for kd inspection)
 * -------------------------------------------------------------------------- */
extern ELISHPEP_CONFIG   g_ElishPepConfig;
extern ELISHPEP_COUNTERS g_ElishPepCounters;
extern ELISHPEP_DOMAIN   g_ElishPepDomains[ELISHPEP_DOMAIN_COUNT];
extern ELISHPEP_CPU      g_ElishPepCpus[ELISHPEP_MAX_CPUS];
extern ELISHPEP_TSENS    g_ElishPepTsens;
extern POHANDLE          g_ElishPepPluginHandle;
extern PEP_KERNEL_INFORMATION g_ElishPepKernelInfo;

/* --------------------------------------------------------------------------
 * Hardware module (elishpep_hw.c)
 * -------------------------------------------------------------------------- */
VOID ElishPepHwInitDefaults(VOID);
NTSTATUS ElishPepHwMapAndProbe(VOID);
VOID ElishPepHwProbeTsens(VOID);
VOID ElishPepHwUnmap(VOID);
VOID ElishPepHwApplyDomainState(_In_ ULONG DomainId, _In_ ULONG RequestedIdx, _In_ BOOLEAN ForceWrite);
VOID ElishPepHwKeepaliveTick(VOID);
VOID ElishPepHwPollTsensAndUpdateCaps(VOID);
ULONG ElishPepHwFindStateForPerf(_In_ const ELISHPEP_DOMAIN *Dom, _In_ ULONG TargetPerf);

/* --------------------------------------------------------------------------
 * PPM / PoFx module (elishpep_ppm.c)
 * -------------------------------------------------------------------------- */
VOID ElishPepPpmInit(VOID);
NTSTATUS ElishPepPpmRegister(VOID);
BOOLEAN ElishPepParseCpuIndex(_In_opt_ PCUNICODE_STRING DeviceId, _Out_ PULONG OutCpuIndex);
VOID ElishPepIntegrateDomainFeedback(_In_ ULONG DomainId);
VOID ElishPepCopyDomainsSnapshot(_Out_ PELISHPEP_DOMAINS_OUT Out);
VOID ElishPepResetCounters(VOID);
ULONG ElishPepFormatSampleIds(_Out_writes_bytes_(MaxBytes) PWCHAR OutBuf, _In_ ULONG MaxBytes);
