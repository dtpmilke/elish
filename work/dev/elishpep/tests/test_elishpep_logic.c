/*
 * test_elishpep_logic.c — Offline host unit test suite for elishpep core logic.
 *
 * Compiles natively on Windows x64 with clang.exe:
 *   clang -Wall -Wextra -Werror -O2 test_elishpep_logic.c -o test_elishpep_logic.exe
 *
 * Tests:
 *   1. ACPI CPU DeviceId parser (\_SB.SYSM.CLUS.CPU0..CPU7, case-insensitivity, rejections)
 *   2. EPSS LUT parser, deduplication, frequency rounding, and MaxLevel clamping
 *   3. PERF_SET (continuous target) and PERF_SET_STATE (discrete + autonomous 0xFF + clamps)
 *   4. TSENS v2.4 CodeToMilli (12-bit signed) and StageUpdate hysteresis (incl. case 0 regression)
 *   5. Overflow-free monotonic feedback counter integration (exact ratios, mid-interval,
 *      huge DeltaQpc = 1ULL << 55, and 10,000 random transitions vs 128-bit oracle)
 */

#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

/* --------------------------------------------------------------------------
 * Constants mirrored from src/elishpep.h
 * -------------------------------------------------------------------------- */
#define ELISHPEP_MAX_CPUS               8u
#define ELISHPEP_DOMAIN_COUNT           3u
#define ELISHPEP_MAX_PERF_STATES        40u
#define ELISHPEP_EPSS_LUT_MAX           40u

#define ELISHPEP_DOMAIN_SILVER          0u
#define ELISHPEP_DOMAIN_GOLD            1u
#define ELISHPEP_DOMAIN_PRIME           2u

#define ELISHPEP_TSENS_SN_CODE_MASK     0xFFFu
#define ELISHPEP_TSENS_SN_SIGN_BIT      0x800u

#define ELISHPEP_T1_SILVER_MC           85000
#define ELISHPEP_T2_SILVER_MC           95000
#define ELISHPEP_T1_BIG_MC              75000
#define ELISHPEP_T2_BIG_MC              95000
#define ELISHPEP_T_MINFREQ_MC           110000
#define ELISHPEP_T_HYST_MC              5000

#define ELISHPEP_PERF_STATE_AUTONOMOUS  0xFFu

/* --------------------------------------------------------------------------
 * Minimal host-compatible types mirroring src/elishpep.h
 * -------------------------------------------------------------------------- */
typedef struct _TEST_UNICODE_STRING {
    uint16_t Length;        /* Length in bytes (not including NUL) */
    uint16_t MaximumLength;
    const wchar_t *Buffer;
} TEST_UNICODE_STRING;

typedef struct _TEST_STATE_ENTRY {
    uint32_t FrequencyMhz;
    uint32_t Performance;
    uint32_t HwLutIndex;
    uint32_t LVal;
} TEST_STATE_ENTRY;

typedef struct _TEST_DOMAIN {
    uint32_t DomainId;
    uint32_t StateCount;
    uint32_t LowestPerf;
    uint32_t LowestNonlinearPerf;
    uint32_t NominalPerf;
    uint32_t HighestPerf;
    uint32_t NominalFreqMhz;
    uint32_t RegMaxIdx;
    uint32_t ThermalCapIdx;
    uint32_t ThermalStage;
    uint32_t ThermalUpPend;
    uint32_t RequestedStateIdx;
    uint32_t AppliedStateIdx;
    uint32_t AppliedLutIdx;
    TEST_STATE_ENTRY States[ELISHPEP_MAX_PERF_STATES];
} TEST_DOMAIN;

typedef struct _TEST_CPU_FB {
    uint64_t LastQpc;
    uint64_t FreqNominalAcc;
    uint64_t FreqActualAcc;
    uint64_t FreqRemAcc;
    uint64_t PerfNominalAcc;
    uint64_t PerfActualAcc;
    uint64_t PerfRemAcc;
} TEST_CPU_FB;

/* --------------------------------------------------------------------------
 * Test harness macros
 * -------------------------------------------------------------------------- */
static int g_TestsRun = 0;
static int g_TestsFailed = 0;

#define EXPECT_TRUE(cond) do { \
    g_TestsRun++; \
    if (!(cond)) { \
        g_TestsFailed++; \
        fprintf(stderr, "FAIL [%s:%d]: expected TRUE: %s\n", __FILE__, __LINE__, #cond); \
    } \
} while (0)

#define EXPECT_FALSE(cond) do { \
    g_TestsRun++; \
    if (cond) { \
        g_TestsFailed++; \
        fprintf(stderr, "FAIL [%s:%d]: expected FALSE: %s\n", __FILE__, __LINE__, #cond); \
    } \
} while (0)

#define EXPECT_EQ_U32(actual, expected) do { \
    uint32_t _a = (uint32_t)(actual); \
    uint32_t _e = (uint32_t)(expected); \
    g_TestsRun++; \
    if (_a != _e) { \
        g_TestsFailed++; \
        fprintf(stderr, "FAIL [%s:%d]: %s == %u, expected %u\n", \
                __FILE__, __LINE__, #actual, _a, _e); \
    } \
} while (0)

#define EXPECT_EQ_I32(actual, expected) do { \
    int32_t _a = (int32_t)(actual); \
    int32_t _e = (int32_t)(expected); \
    g_TestsRun++; \
    if (_a != _e) { \
        g_TestsFailed++; \
        fprintf(stderr, "FAIL [%s:%d]: %s == %d, expected %d\n", \
                __FILE__, __LINE__, #actual, _a, _e); \
    } \
} while (0)

#define EXPECT_EQ_U64(actual, expected) do { \
    uint64_t _a = (uint64_t)(actual); \
    uint64_t _e = (uint64_t)(expected); \
    g_TestsRun++; \
    if (_a != _e) { \
        g_TestsFailed++; \
        fprintf(stderr, "FAIL [%s:%d]: %s == %llu, expected %llu\n", \
                __FILE__, __LINE__, #actual, \
                (unsigned long long)_a, (unsigned long long)_e); \
    } \
} while (0)

/* --------------------------------------------------------------------------
 * 1. Core algorithm: CPU DeviceId parser
 * -------------------------------------------------------------------------- */
static wchar_t ToUpperAscii(wchar_t ch)
{
    if (ch >= L'a' && ch <= L'z') {
        return (wchar_t)(ch - (L'a' - L'A'));
    }
    return ch;
}

/*
 * Parses an ACPI processor DeviceId (e.g. \_SB.SYSM.CLUS.CPU0 .. CPU7, \_SB.CPU3)
 * into a 0-based CPU index [0..7].
 * Accepts final dot-delimited (or whole-string) segment matching [Cc][Pp][Uu][0-7].
 */
static bool ParseCpuIndex(const TEST_UNICODE_STRING *DeviceId, uint32_t *OutCpuIndex)
{
    uint32_t chars;
    uint32_t segStart;
    uint32_t segLen;
    uint32_t i;
    wchar_t c0, c1, c2, c3;

    if (OutCpuIndex == NULL) {
        return false;
    }
    *OutCpuIndex = 0;

    if (DeviceId == NULL || DeviceId->Buffer == NULL || DeviceId->Length == 0) {
        return false;
    }
    if ((DeviceId->Length & 1u) != 0) {
        return false;
    }

    chars = (uint32_t)(DeviceId->Length / sizeof(wchar_t));
    if (chars < 4u) {
        return false;
    }

    /* Locate last '.' or '\\' separator; segment must be exact "CPU[0-7]". */
    segStart = 0;
    for (i = 0; i < chars; i++) {
        if (DeviceId->Buffer[i] == L'.' || DeviceId->Buffer[i] == L'\\') {
            segStart = i + 1u;
        }
    }

    segLen = chars - segStart;
    if (segLen != 4u) {
        return false;
    }

    c0 = ToUpperAscii(DeviceId->Buffer[segStart + 0u]);
    c1 = ToUpperAscii(DeviceId->Buffer[segStart + 1u]);
    c2 = ToUpperAscii(DeviceId->Buffer[segStart + 2u]);
    c3 = DeviceId->Buffer[segStart + 3u];

    if (c0 != L'C' || c1 != L'P' || c2 != L'U') {
        return false;
    }
    if (c3 < L'0' || c3 > (wchar_t)(L'0' + (ELISHPEP_MAX_CPUS - 1u))) {
        return false;
    }

    *OutCpuIndex = (uint32_t)(c3 - L'0');
    return true;
}

static TEST_UNICODE_STRING MakeUstr(const wchar_t *s)
{
    TEST_UNICODE_STRING u;
    size_t len = wcslen(s);
    u.Length = (uint16_t)(len * sizeof(wchar_t));
    u.MaximumLength = (uint16_t)((len + 1u) * sizeof(wchar_t));
    u.Buffer = s;
    return u;
}

/* --------------------------------------------------------------------------
 * 2. Core algorithm: EPSS LUT parser & deduplication
 * -------------------------------------------------------------------------- */
static uint32_t EpssLValToMhz(uint32_t lval)
{
    return (lval * 192u + 5u) / 10u;
}

static void ParseEpssLut(
    TEST_DOMAIN *Dom,
    const uint32_t *RawLut,
    uint32_t RawCount,
    uint32_t PerfScalePct,
    uint32_t MaxLevel)
{
    uint32_t i;
    uint32_t count = 0;
    uint32_t prevLval = 0;
    uint32_t limit = RawCount;

    if (limit > ELISHPEP_EPSS_LUT_MAX) {
        limit = ELISHPEP_EPSS_LUT_MAX;
    }
    if (PerfScalePct == 0) {
        PerfScalePct = 100u;
    }

    memset(Dom->States, 0, sizeof(Dom->States));

    for (i = 0; i < limit; i++) {
        uint32_t lval = RawLut[i] & 0xFFu;
        uint32_t freq;
        uint32_t perf;

        if (lval == 0u) {
            break;
        }
        if (count > 0 && lval == prevLval) {
            break;
        }

        freq = EpssLValToMhz(lval);
        perf = (freq * PerfScalePct + 50u) / 100u;
        if (perf == 0) {
            perf = 1u;
        }

        Dom->States[count].FrequencyMhz = freq;
        Dom->States[count].Performance = perf;
        Dom->States[count].HwLutIndex = i;
        Dom->States[count].LVal = lval;
        prevLval = lval;
        count++;
    }

    Dom->StateCount = count;
    if (count > 0) {
        Dom->LowestPerf = Dom->States[0].Performance;
        Dom->LowestNonlinearPerf = Dom->States[0].Performance;
        Dom->NominalPerf = Dom->States[count - 1u].Performance;
        Dom->HighestPerf = Dom->States[count - 1u].Performance;
        Dom->NominalFreqMhz = Dom->States[count - 1u].FrequencyMhz;

        Dom->RegMaxIdx = count - 1u;
        if (MaxLevel < Dom->RegMaxIdx) {
            Dom->RegMaxIdx = MaxLevel;
        }
        Dom->ThermalCapIdx = count - 1u;
    } else {
        Dom->RegMaxIdx = 0;
        Dom->ThermalCapIdx = 0;
    }
}

/* --------------------------------------------------------------------------
 * 3. Core algorithm: PERF_SET and PERF_SET_STATE
 * -------------------------------------------------------------------------- */
static uint32_t FindStateForPerf(const TEST_DOMAIN *Dom, uint32_t TargetPerf)
{
    uint32_t i;
    if (Dom->StateCount == 0) {
        return 0;
    }
    for (i = 0; i < Dom->StateCount; i++) {
        if (Dom->States[i].Performance >= TargetPerf) {
            return i;
        }
    }
    return Dom->StateCount - 1u;
}

static uint32_t ClampEffectiveState(const TEST_DOMAIN *Dom, uint32_t RequestedIdx)
{
    uint32_t eff = RequestedIdx;
    uint32_t maxValid;

    if (Dom->StateCount == 0) {
        return 0;
    }
    maxValid = Dom->StateCount - 1u;
    if (eff > maxValid) {
        eff = maxValid;
    }
    if (eff > Dom->RegMaxIdx) {
        eff = Dom->RegMaxIdx;
    }
    if (eff > Dom->ThermalCapIdx) {
        eff = Dom->ThermalCapIdx;
    }
    return eff;
}

static void ApplyPerfSetState(
    TEST_DOMAIN *Dom,
    uint32_t DiscreteState,
    uint32_t ConstraintMinIdx,
    uint32_t ConstraintMaxIdx)
{
    uint32_t maxValid;
    uint32_t req;
    uint32_t eff;

    if (Dom->StateCount == 0) {
        return;
    }
    maxValid = Dom->StateCount - 1u;

    if (ConstraintMaxIdx > maxValid) {
        ConstraintMaxIdx = maxValid;
    }
    if (ConstraintMinIdx > ConstraintMaxIdx) {
        ConstraintMinIdx = ConstraintMaxIdx;
    }

    if (DiscreteState == ELISHPEP_PERF_STATE_AUTONOMOUS) {
        req = ConstraintMaxIdx;
    } else {
        req = DiscreteState;
        if (req < ConstraintMinIdx) {
            req = ConstraintMinIdx;
        }
        if (req > ConstraintMaxIdx) {
            req = ConstraintMaxIdx;
        }
    }

    Dom->RequestedStateIdx = req;
    eff = ClampEffectiveState(Dom, req);
    Dom->AppliedStateIdx = eff;
    Dom->AppliedLutIdx = Dom->States[eff].HwLutIndex;
}

/* --------------------------------------------------------------------------
 * 4. Core algorithm: TSENS CodeToMilli & StageUpdate hysteresis
 *    (exact match to thermal-ctl3/src/elishtsens.c lines 247-324)
 * -------------------------------------------------------------------------- */
static int32_t TsensCodeToMilli(uint32_t Code)
{
    int32_t c = (int32_t)(Code & ELISHPEP_TSENS_SN_CODE_MASK);
    if (c & (int32_t)ELISHPEP_TSENS_SN_SIGN_BIT) {
        c |= ~(int32_t)ELISHPEP_TSENS_SN_CODE_MASK;
    }
    return c * 100;
}

static uint32_t TsensStageRaw(int32_t T, int32_t T1, int32_t T2)
{
    if (T >= ELISHPEP_T_MINFREQ_MC) return 3u;
    if (T >= T2) return 2u;
    if (T >= T1) return 1u;
    return 0u;
}

static uint32_t TsensStageUpdate(
    uint32_t *St,
    uint32_t *Pend,
    int32_t T,
    int32_t T1,
    int32_t T2)
{
    uint32_t raw = TsensStageRaw(T, T1, T2);
    if (raw > *St) {
        if (raw >= 2u) {
            *St = raw;
            *Pend = 0u;
        } else if (*Pend == 1u) {
            *St = 1u;
            *Pend = 0u;
        } else {
            *Pend = 1u;
        }
        return raw;
    }

    *Pend = 0u;
    switch (*St) {
    case 0u:
        break;
    case 1u:
        if (T < T1 - ELISHPEP_T_HYST_MC) {
            *St = 0u;
        }
        break;
    case 2u:
        if (T < T2 - ELISHPEP_T_HYST_MC) {
            *St = 1u;
        }
        break;
    case 3u:
        if (T < ELISHPEP_T_MINFREQ_MC - ELISHPEP_T_HYST_MC) {
            *St = 2u;
        }
        break;
    default:
        break;
    }
    return raw;
}

static uint32_t TsensCapIndex(uint32_t Stage, uint32_t Base)
{
    switch (Stage) {
    case 1u: return Base - Base / 3u;
    case 2u: return Base / 2u;
    case 3u: return 0u;
    default: return Base;
    }
}

/* --------------------------------------------------------------------------
 * 5. Core algorithm: Overflow-free monotonic feedback counter integration
 * -------------------------------------------------------------------------- */
static void IntegrateCounterStep(
    uint64_t DeltaQpc,
    uint32_t CurrentVal,
    uint32_t NominalVal,
    uint64_t *NominalAcc,
    uint64_t *ActualAcc,
    uint64_t *RemAcc)
{
    uint64_t q;
    uint64_t r;
    uint64_t num;
    uint64_t inc;

    if (DeltaQpc == 0u || NominalVal == 0u) {
        return;
    }

    *NominalAcc += DeltaQpc;

    /*
     * Exact overflow-free integer scaling:
     *   DeltaQpc = q * NominalVal + r, with 0 <= r < NominalVal.
     *   (DeltaQpc * CurrentVal + RemAcc) / NominalVal
     *     = q * CurrentVal + (r * CurrentVal + RemAcc) / NominalVal
     *   Since r < NominalVal and RemAcc < NominalVal, r * CurrentVal + RemAcc
     *   is bounded by NominalVal * (CurrentVal + 1) << 2^32, so no 64-bit
     *   intermediate can ever overflow even for DeltaQpc = 1ULL << 55.
     */
    q = DeltaQpc / (uint64_t)NominalVal;
    r = DeltaQpc % (uint64_t)NominalVal;
    num = r * (uint64_t)CurrentVal + *RemAcc;
    inc = q * (uint64_t)CurrentVal + (num / (uint64_t)NominalVal);
    *RemAcc = num % (uint64_t)NominalVal;
    *ActualAcc += inc;
}

static void IntegrateCpuFeedback(
    TEST_CPU_FB *Cpu,
    uint64_t NowQpc,
    uint32_t CurFreqMhz,
    uint32_t NomFreqMhz,
    uint32_t CurPerf,
    uint32_t NomPerf)
{
    uint64_t delta;

    if (Cpu->LastQpc == 0u) {
        Cpu->LastQpc = NowQpc;
        return;
    }
    if (NowQpc <= Cpu->LastQpc) {
        return;
    }

    delta = NowQpc - Cpu->LastQpc;
    Cpu->LastQpc = NowQpc;

    IntegrateCounterStep(
        delta, CurFreqMhz, NomFreqMhz,
        &Cpu->FreqNominalAcc, &Cpu->FreqActualAcc, &Cpu->FreqRemAcc);
    IntegrateCounterStep(
        delta, CurPerf, NomPerf,
        &Cpu->PerfNominalAcc, &Cpu->PerfActualAcc, &Cpu->PerfRemAcc);
}

/* ==========================================================================
 * TEST SUITE 1: CPU DeviceId Parser
 * ========================================================================== */
static void TestCpuDeviceIdParser(void)
{
    uint32_t idx = 99;
    TEST_UNICODE_STRING u;
    wchar_t buf[64];
    uint32_t cpu;

    /* Valid \_SB.SYSM.CLUS.CPU0 .. CPU7 */
    for (cpu = 0; cpu < ELISHPEP_MAX_CPUS; cpu++) {
        swprintf(buf, 64, L"\\_SB.SYSM.CLUS.CPU%u", cpu);
        u = MakeUstr(buf);
        idx = 99;
        EXPECT_TRUE(ParseCpuIndex(&u, &idx));
        EXPECT_EQ_U32(idx, cpu);
    }

    /* Lowercase and mixed-case variants */
    u = MakeUstr(L"\\_sb.sysm.clus.cpu7");
    EXPECT_TRUE(ParseCpuIndex(&u, &idx));
    EXPECT_EQ_U32(idx, 7u);

    u = MakeUstr(L"\\_Sb.SySm.ClUs.CpU2");
    EXPECT_TRUE(ParseCpuIndex(&u, &idx));
    EXPECT_EQ_U32(idx, 2u);

    /* Short path \_SB.CPU3 */
    u = MakeUstr(L"\\_SB.CPU3");
    EXPECT_TRUE(ParseCpuIndex(&u, &idx));
    EXPECT_EQ_U32(idx, 3u);

    /* Non-NUL-terminated UNICODE_STRING (respects Length in bytes) */
    {
        const wchar_t raw[] = L"\\_SB.SYSM.CLUS.CPU5_TRAILING_GARBAGE";
        u.Buffer = raw;
        u.Length = (uint16_t)(19u * sizeof(wchar_t)); /* "\\_SB.SYSM.CLUS.CPU5" */
        u.MaximumLength = u.Length;
        EXPECT_TRUE(ParseCpuIndex(&u, &idx));
        EXPECT_EQ_U32(idx, 5u);
    }

    /* Rejections */
    {
        const wchar_t *invalid[] = {
            L"\\_SB.PEP0",
            L"\\_SB.SYSM.CLUS.CPU8",
            L"\\_SB.SYSM.CLUS.CPU9",
            L"\\_SB.SYSM.CLUS.CPU10",
            L"\\_SB.SYSM.CLUS.CPU00",
            L"\\_SB.SYSM.CLUS",
            L"\\_SB.GPU0",
            L"\\_SB.CPU0.",
            L"\\_SB.CPU",
            L"\\_SB.XCPU0",
            L""
        };
        size_t n = sizeof(invalid) / sizeof(invalid[0]);
        size_t i;
        for (i = 0; i < n; i++) {
            u = MakeUstr(invalid[i]);
            idx = 99;
            EXPECT_FALSE(ParseCpuIndex(&u, &idx));
        }
    }

    /* NULL / empty / odd-byte-length rejections */
    EXPECT_FALSE(ParseCpuIndex(NULL, &idx));
    u = MakeUstr(L"\\_SB.SYSM.CLUS.CPU0");
    EXPECT_FALSE(ParseCpuIndex(&u, NULL));
    u.Buffer = NULL;
    EXPECT_FALSE(ParseCpuIndex(&u, &idx));
    u = MakeUstr(L"\\_SB.SYSM.CLUS.CPU0");
    u.Length = 0;
    EXPECT_FALSE(ParseCpuIndex(&u, &idx));
    u = MakeUstr(L"\\_SB.SYSM.CLUS.CPU0");
    u.Length = 7; /* odd byte length */
    EXPECT_FALSE(ParseCpuIndex(&u, &idx));
}

/* ==========================================================================
 * TEST SUITE 2: EPSS LUT Parser & Deduplication
 * ========================================================================== */
static void TestEpssLutParser(void)
{
    TEST_DOMAIN dom;

    /* Verify L_VAL * 19.2 MHz rounded formula: (lval * 192 + 5) / 10 */
    EXPECT_EQ_U32(EpssLValToMhz(16u), 307u);   /* 16 * 19.2 = 307.2 */
    EXPECT_EQ_U32(EpssLValToMhz(94u), 1805u);  /* 94 * 19.2 = 1804.8 -> 1805 (Silver max) */
    EXPECT_EQ_U32(EpssLValToMhz(37u), 710u);   /* 37 * 19.2 = 710.4  -> 710  (Gold min) */
    EXPECT_EQ_U32(EpssLValToMhz(126u), 2419u); /* 126 * 19.2 = 2419.2 -> 2419 (Gold max) */
    EXPECT_EQ_U32(EpssLValToMhz(44u), 845u);   /* 44 * 19.2 = 844.8  -> 845  (Prime min) */
    EXPECT_EQ_U32(EpssLValToMhz(166u), 3187u); /* 166 * 19.2 = 3187.2 -> 3187 (Prime max) */

    /* Silver LUT: stops on repeated L_VAL (94, 94) with upper metadata bits set */
    {
        const uint32_t silverRaw[] = {
            0x00040010u, /* lval=16 -> 307 MHz (near 300) */
            0x00040020u, /* lval=32 -> 614 MHz */
            0x0004003Du, /* lval=61 -> 1171 MHz */
            0x0004004Du, /* lval=77 -> 1478 MHz */
            0x0004005Eu, /* lval=94 -> 1805 MHz */
            0x0004005Eu, /* repeated L_VAL -> STOP */
            0x00040060u  /* must be ignored */
        };
        memset(&dom, 0, sizeof(dom));
        ParseEpssLut(&dom, silverRaw, 7u, 100u, 0xFFFFFFFFu);
        EXPECT_EQ_U32(dom.StateCount, 5u);
        EXPECT_EQ_U32(dom.States[0].FrequencyMhz, 307u);
        EXPECT_EQ_U32(dom.States[0].LVal, 16u);
        EXPECT_EQ_U32(dom.States[0].HwLutIndex, 0u);
        EXPECT_EQ_U32(dom.States[4].FrequencyMhz, 1805u);
        EXPECT_EQ_U32(dom.States[4].HwLutIndex, 4u);
        EXPECT_EQ_U32(dom.NominalFreqMhz, 1805u);
        EXPECT_EQ_U32(dom.RegMaxIdx, 4u);
        EXPECT_EQ_U32(dom.ThermalCapIdx, 4u);
    }

    /* Gold LUT: stops on L_VAL == 0, verifies 710..2419 MHz and MaxLevel clamping */
    {
        const uint32_t goldRaw[] = {
            37u,  /* 710 MHz */
            55u,  /* 1056 MHz */
            80u,  /* 1536 MHz */
            105u, /* 2016 MHz */
            126u, /* 2419 MHz */
            0u,   /* zero -> STOP */
            130u  /* must be ignored */
        };
        memset(&dom, 0, sizeof(dom));
        ParseEpssLut(&dom, goldRaw, 7u, 100u, 2u);
        EXPECT_EQ_U32(dom.StateCount, 5u);
        EXPECT_EQ_U32(dom.States[0].FrequencyMhz, 710u);
        EXPECT_EQ_U32(dom.States[4].FrequencyMhz, 2419u);
        EXPECT_EQ_U32(dom.RegMaxIdx, 2u); /* clamped by MaxLevel=2 */
    }

    /* Prime LUT: 845..3187 MHz and PerfScalePct = 50% */
    {
        const uint32_t primeRaw[] = {
            44u,  /* 845 MHz */
            90u,  /* 1728 MHz */
            135u, /* 2592 MHz */
            166u  /* 3187 MHz */
        };
        memset(&dom, 0, sizeof(dom));
        ParseEpssLut(&dom, primeRaw, 4u, 50u, 0u);
        EXPECT_EQ_U32(dom.StateCount, 4u);
        EXPECT_EQ_U32(dom.States[0].FrequencyMhz, 845u);
        EXPECT_EQ_U32(dom.States[3].FrequencyMhz, 3187u);
        EXPECT_EQ_U32(dom.States[3].Performance, 1594u); /* (3187 * 50 + 50) / 100 */
        EXPECT_EQ_U32(dom.RegMaxIdx, 0u); /* clamped to 0 */
    }

    /* MaxLevel > StateCount - 1 clamps safely to StateCount - 1 */
    {
        const uint32_t raw[] = { 16u, 50u, 94u };
        memset(&dom, 0, sizeof(dom));
        ParseEpssLut(&dom, raw, 3u, 100u, 99u);
        EXPECT_EQ_U32(dom.RegMaxIdx, 2u);
    }

    /* LUT exceeding ELISHPEP_EPSS_LUT_MAX (40) caps cleanly at 40 */
    {
        uint32_t hugeRaw[50];
        uint32_t i;
        for (i = 0; i < 50u; i++) {
            hugeRaw[i] = 16u + i;
        }
        memset(&dom, 0, sizeof(dom));
        ParseEpssLut(&dom, hugeRaw, 50u, 100u, 0xFFFFFFFFu);
        EXPECT_EQ_U32(dom.StateCount, ELISHPEP_EPSS_LUT_MAX);
        EXPECT_EQ_U32(dom.RegMaxIdx, ELISHPEP_EPSS_LUT_MAX - 1u);
    }
}

/* ==========================================================================
 * TEST SUITE 3: PERF_SET and PERF_SET_STATE
 * ========================================================================== */
static void TestPerfSetAndState(void)
{
    TEST_DOMAIN dom;
    const uint32_t freqs[] = { 300u, 614u, 1171u, 1478u, 1805u };
    uint32_t i;

    memset(&dom, 0, sizeof(dom));
    dom.DomainId = ELISHPEP_DOMAIN_SILVER;
    dom.StateCount = 5u;
    for (i = 0; i < 5u; i++) {
        dom.States[i].FrequencyMhz = freqs[i];
        dom.States[i].Performance = freqs[i];
        dom.States[i].HwLutIndex = i;
    }
    dom.RegMaxIdx = 4u;
    dom.ThermalCapIdx = 4u;

    /* PERF_SET: continuous target -> lowest state >= target */
    EXPECT_EQ_U32(FindStateForPerf(&dom, 0u), 0u);
    EXPECT_EQ_U32(FindStateForPerf(&dom, 299u), 0u);
    EXPECT_EQ_U32(FindStateForPerf(&dom, 300u), 0u);
    EXPECT_EQ_U32(FindStateForPerf(&dom, 301u), 1u);
    EXPECT_EQ_U32(FindStateForPerf(&dom, 614u), 1u);
    EXPECT_EQ_U32(FindStateForPerf(&dom, 615u), 2u);
    EXPECT_EQ_U32(FindStateForPerf(&dom, 1804u), 4u);
    EXPECT_EQ_U32(FindStateForPerf(&dom, 1805u), 4u);
    EXPECT_EQ_U32(FindStateForPerf(&dom, 9999u), 4u);

    /* PERF_SET_STATE: normal discrete selection */
    ApplyPerfSetState(&dom, 3u, 0u, 4u);
    EXPECT_EQ_U32(dom.RequestedStateIdx, 3u);
    EXPECT_EQ_U32(dom.AppliedStateIdx, 3u);
    EXPECT_EQ_U32(dom.AppliedLutIdx, 3u);

    /* Constraint [min, max] clamping */
    ApplyPerfSetState(&dom, 0u, 1u, 3u);
    EXPECT_EQ_U32(dom.RequestedStateIdx, 1u);
    EXPECT_EQ_U32(dom.AppliedStateIdx, 1u);

    ApplyPerfSetState(&dom, 4u, 1u, 3u);
    EXPECT_EQ_U32(dom.RequestedStateIdx, 3u);
    EXPECT_EQ_U32(dom.AppliedStateIdx, 3u);

    /* Autonomous 0xFF selects ConstraintMaxIdx */
    ApplyPerfSetState(&dom, ELISHPEP_PERF_STATE_AUTONOMOUS, 0u, 4u);
    EXPECT_EQ_U32(dom.RequestedStateIdx, 4u);
    EXPECT_EQ_U32(dom.AppliedStateIdx, 4u);

    ApplyPerfSetState(&dom, ELISHPEP_PERF_STATE_AUTONOMOUS, 0u, 2u);
    EXPECT_EQ_U32(dom.RequestedStateIdx, 2u);
    EXPECT_EQ_U32(dom.AppliedStateIdx, 2u);

    /* ThermalCapIdx clamping (preserves RequestedStateIdx) */
    dom.ThermalCapIdx = 2u;
    ApplyPerfSetState(&dom, 4u, 0u, 4u);
    EXPECT_EQ_U32(dom.RequestedStateIdx, 4u);
    EXPECT_EQ_U32(dom.AppliedStateIdx, 2u);
    EXPECT_EQ_U32(dom.AppliedLutIdx, 2u);

    /* RegMaxIdx clamping takes precedence when stricter than ThermalCapIdx */
    dom.RegMaxIdx = 1u;
    ApplyPerfSetState(&dom, ELISHPEP_PERF_STATE_AUTONOMOUS, 0u, 4u);
    EXPECT_EQ_U32(dom.RequestedStateIdx, 4u);
    EXPECT_EQ_U32(dom.AppliedStateIdx, 1u);
    EXPECT_EQ_U32(dom.AppliedLutIdx, 1u);

    /* Thermal recovery while RegMaxIdx restored */
    dom.RegMaxIdx = 4u;
    dom.ThermalCapIdx = 4u;
    EXPECT_EQ_U32(ClampEffectiveState(&dom, dom.RequestedStateIdx), 4u);
}

/* ==========================================================================
 * TEST SUITE 4: TSENS CodeToMilli & StageUpdate Hysteresis
 * ========================================================================== */
static void TestTsensAndHysteresis(void)
{
    uint32_t st = 0;
    uint32_t pend = 0;
    uint32_t raw;
    int i;

    /* 12-bit signed CodeToMilli */
    EXPECT_EQ_I32(TsensCodeToMilli(0x000u), 0);
    EXPECT_EQ_I32(TsensCodeToMilli(0x001u), 100);
    EXPECT_EQ_I32(TsensCodeToMilli(0x15Eu), 35000);       /* +35.0 C */
    EXPECT_EQ_I32(TsensCodeToMilli(0x352u), 85000);       /* +85.0 C */
    EXPECT_EQ_I32(TsensCodeToMilli(0x7FFu), 204700);      /* max positive 12-bit */
    EXPECT_EQ_I32(TsensCodeToMilli(0xFFFu), -100);        /* -0.1 C */
    EXPECT_EQ_I32(TsensCodeToMilli(0xFF6u), -1000);       /* -1.0 C */
    EXPECT_EQ_I32(TsensCodeToMilli(0x800u), -204800);     /* min negative 12-bit */
    /* Upper register bits (e.g., VALID bit 21) must be masked off */
    EXPECT_EQ_I32(TsensCodeToMilli(0x0020015Eu), 35000);
    EXPECT_EQ_I32(TsensCodeToMilli(0xFFE00FFFu), -100);

    /*
     * Regression test for thermal-ctl3 case 0 bug:
     * Cold CPU at Stage 0 MUST stay Stage 0 across repeated polls.
     */
    st = 0;
    pend = 0;
    for (i = 0; i < 20; i++) {
        raw = TsensStageUpdate(&st, &pend, 36000 + i * 500,
                               ELISHPEP_T1_BIG_MC, ELISHPEP_T2_BIG_MC);
        EXPECT_EQ_U32(raw, 0u);
        EXPECT_EQ_U32(st, 0u);
        EXPECT_EQ_U32(pend, 0u);
    }

    /* 2-poll confirmation for Stage 0 -> 1 (Big cluster: T1=75C, T2=95C) */
    st = 0;
    pend = 0;
    /* Poll 1 at T1: pending, still Stage 0 */
    raw = TsensStageUpdate(&st, &pend, 75000, ELISHPEP_T1_BIG_MC, ELISHPEP_T2_BIG_MC);
    EXPECT_EQ_U32(raw, 1u);
    EXPECT_EQ_U32(st, 0u);
    EXPECT_EQ_U32(pend, 1u);

    /* Drop below T1 resets pending chain */
    raw = TsensStageUpdate(&st, &pend, 74900, ELISHPEP_T1_BIG_MC, ELISHPEP_T2_BIG_MC);
    EXPECT_EQ_U32(raw, 0u);
    EXPECT_EQ_U32(st, 0u);
    EXPECT_EQ_U32(pend, 0u);

    /* Two consecutive polls >= T1 promote 0 -> 1 */
    TsensStageUpdate(&st, &pend, 75000, ELISHPEP_T1_BIG_MC, ELISHPEP_T2_BIG_MC);
    EXPECT_EQ_U32(st, 0u);
    EXPECT_EQ_U32(pend, 1u);
    TsensStageUpdate(&st, &pend, 80000, ELISHPEP_T1_BIG_MC, ELISHPEP_T2_BIG_MC);
    EXPECT_EQ_U32(st, 1u);
    EXPECT_EQ_U32(pend, 0u);

    /* Hysteresis step-down from Stage 1: stays at 70000 (T1 - 5C), drops at 69900 */
    TsensStageUpdate(&st, &pend, 70000, ELISHPEP_T1_BIG_MC, ELISHPEP_T2_BIG_MC);
    EXPECT_EQ_U32(st, 1u);
    TsensStageUpdate(&st, &pend, 69900, ELISHPEP_T1_BIG_MC, ELISHPEP_T2_BIG_MC);
    EXPECT_EQ_U32(st, 0u);

    /* Instant jump 0 -> 2 on T >= T2 (no 2-poll delay) */
    st = 0;
    pend = 0;
    TsensStageUpdate(&st, &pend, 95000, ELISHPEP_T1_SILVER_MC, ELISHPEP_T2_SILVER_MC);
    EXPECT_EQ_U32(st, 2u);
    EXPECT_EQ_U32(pend, 0u);

    /* Instant jump 0 -> 3 on T >= T_MINFREQ (110C) */
    st = 0;
    pend = 0;
    TsensStageUpdate(&st, &pend, 110000, ELISHPEP_T1_SILVER_MC, ELISHPEP_T2_SILVER_MC);
    EXPECT_EQ_U32(st, 3u);
    EXPECT_EQ_U32(pend, 0u);

    /* Step-down from Stage 3 happens one stage per poll with -5C hysteresis */
    /* At 105000 (110C - 5C): stays Stage 3 */
    TsensStageUpdate(&st, &pend, 105000, ELISHPEP_T1_SILVER_MC, ELISHPEP_T2_SILVER_MC);
    EXPECT_EQ_U32(st, 3u);
    /* Even if temp plunges to 40C, drops 3 -> 2 -> 1 -> 0 one step per poll */
    TsensStageUpdate(&st, &pend, 40000, ELISHPEP_T1_SILVER_MC, ELISHPEP_T2_SILVER_MC);
    EXPECT_EQ_U32(st, 2u);
    /* Check exact boundary at Stage 2: 90000 (95C - 5C) stays Stage 2, 89900 -> Stage 1 */
    TsensStageUpdate(&st, &pend, 90000, ELISHPEP_T1_SILVER_MC, ELISHPEP_T2_SILVER_MC);
    EXPECT_EQ_U32(st, 2u);
    TsensStageUpdate(&st, &pend, 89900, ELISHPEP_T1_SILVER_MC, ELISHPEP_T2_SILVER_MC);
    EXPECT_EQ_U32(st, 1u);
    /* Silver Stage 1 boundary: 80000 (85C - 5C) stays Stage 1, 79900 -> Stage 0 */
    TsensStageUpdate(&st, &pend, 80000, ELISHPEP_T1_SILVER_MC, ELISHPEP_T2_SILVER_MC);
    EXPECT_EQ_U32(st, 1u);
    TsensStageUpdate(&st, &pend, 79900, ELISHPEP_T1_SILVER_MC, ELISHPEP_T2_SILVER_MC);
    EXPECT_EQ_U32(st, 0u);

    /* CapIndex mapping */
    EXPECT_EQ_U32(TsensCapIndex(0u, 15u), 15u);
    EXPECT_EQ_U32(TsensCapIndex(1u, 15u), 10u); /* 15 - 15/3 */
    EXPECT_EQ_U32(TsensCapIndex(2u, 15u), 7u);  /* 15 / 2 */
    EXPECT_EQ_U32(TsensCapIndex(3u, 15u), 0u);
}

/* --------------------------------------------------------------------------
 * Pure-C 128-bit unsigned oracle (portable across clang/MSVC, no __udivti3)
 * -------------------------------------------------------------------------- */
typedef struct _TEST_U128 {
    uint64_t hi;
    uint64_t lo;
} TEST_U128;

static TEST_U128 U128Mul64x32(uint64_t a, uint32_t b)
{
    uint64_t a_lo = a & 0xFFFFFFFFULL;
    uint64_t a_hi = a >> 32;
    uint64_t p0 = a_lo * (uint64_t)b;
    uint64_t p1 = a_hi * (uint64_t)b;
    uint64_t mid = (p0 >> 32) + (p1 & 0xFFFFFFFFULL);
    TEST_U128 r;
    r.lo = (p0 & 0xFFFFFFFFULL) | (mid << 32);
    r.hi = (p1 >> 32) + (mid >> 32);
    return r;
}

static TEST_U128 U128Add(TEST_U128 a, TEST_U128 b)
{
    TEST_U128 r;
    r.lo = a.lo + b.lo;
    r.hi = a.hi + b.hi + (r.lo < a.lo ? 1ULL : 0ULL);
    return r;
}

static uint64_t U128DivModU32(TEST_U128 num, uint32_t den, uint64_t *outRem)
{
    /*
     * Exact 128-by-32 bit division (result fits in uint64_t for all our tests).
     * Processes 32-bit limbs from most-significant to least-significant.
     */
    uint32_t limbs[4];
    uint64_t rem = 0;
    uint64_t quot = 0;
    int i;

    limbs[0] = (uint32_t)(num.hi >> 32);
    limbs[1] = (uint32_t)(num.hi & 0xFFFFFFFFULL);
    limbs[2] = (uint32_t)(num.lo >> 32);
    limbs[3] = (uint32_t)(num.lo & 0xFFFFFFFFULL);

    for (i = 0; i < 4; i++) {
        uint64_t cur = (rem << 32) | (uint64_t)limbs[i];
        uint64_t q = cur / (uint64_t)den;
        rem = cur % (uint64_t)den;
        quot = (quot << 32) | q;
    }

    if (outRem != NULL) {
        *outRem = rem;
    }
    return quot;
}

/* ==========================================================================
 * TEST SUITE 5: Overflow-Free Monotonic Feedback Counter Integration
 * ========================================================================== */
static void TestFeedbackCounters(void)
{
    TEST_CPU_FB cpu;

    /* 5a. Exact ratio at nominal frequencies (bit-exact!) */
    {
        const uint32_t nomFreqs[] = { 1805u, 2419u, 3187u };
        const uint64_t delta = 19200000ULL; /* 1 second @ 19.2 MHz QPC */
        size_t i;

        for (i = 0; i < 3; i++) {
            memset(&cpu, 0, sizeof(cpu));
            IntegrateCpuFeedback(&cpu, 1000ULL, nomFreqs[i], nomFreqs[i], nomFreqs[i], nomFreqs[i]);
            IntegrateCpuFeedback(&cpu, 1000ULL + delta, nomFreqs[i], nomFreqs[i], nomFreqs[i], nomFreqs[i]);
            EXPECT_EQ_U64(cpu.FreqNominalAcc, delta);
            EXPECT_EQ_U64(cpu.FreqActualAcc, delta); /* bit-exact! */
            EXPECT_EQ_U64(cpu.FreqRemAcc, 0ULL);
            EXPECT_EQ_U64(cpu.PerfNominalAcc, delta);
            EXPECT_EQ_U64(cpu.PerfActualAcc, delta); /* bit-exact! */
            EXPECT_EQ_U64(cpu.PerfRemAcc, 0ULL);
        }
    }

    /* 5b. Exact ratio at 300 / 1805 MHz */
    {
        const uint64_t delta = 19200000ULL;
        uint64_t expectedActual;
        double ratio;
        double expectedRatio = 300.0 / 1805.0;

        memset(&cpu, 0, sizeof(cpu));
        IntegrateCpuFeedback(&cpu, 100ULL, 300u, 1805u, 300u, 1805u);
        IntegrateCpuFeedback(&cpu, 100ULL + delta, 300u, 1805u, 300u, 1805u);

        expectedActual = U128DivModU32(U128Mul64x32(delta, 300u), 1805u, NULL);
        EXPECT_EQ_U64(cpu.FreqNominalAcc, delta);
        EXPECT_EQ_U64(cpu.FreqActualAcc, expectedActual);
        ratio = (double)cpu.FreqActualAcc / (double)cpu.FreqNominalAcc;
        EXPECT_TRUE(ratio > expectedRatio - 1e-6 && ratio < expectedRatio + 1e-6);
    }

    /* 5c. Mid-interval transition: 500ms @ 1000 MHz + 500ms @ 2000 MHz => exact avg 1500 MHz */
    {
        const uint64_t halfSec = 9600000ULL;
        const uint32_t nom = 2419u;
        TEST_U128 totalNum;
        uint64_t expected;
        double avgFreq;

        memset(&cpu, 0, sizeof(cpu));
        IntegrateCpuFeedback(&cpu, 1000ULL, 1000u, nom, 1000u, nom);
        IntegrateCpuFeedback(&cpu, 1000ULL + halfSec, 1000u, nom, 1000u, nom);
        IntegrateCpuFeedback(&cpu, 1000ULL + 2ULL * halfSec, 2000u, nom, 2000u, nom);

        totalNum = U128Add(U128Mul64x32(halfSec, 1000u), U128Mul64x32(halfSec, 2000u));
        expected = U128DivModU32(totalNum, nom, NULL);
        EXPECT_EQ_U64(cpu.FreqNominalAcc, 2ULL * halfSec);
        EXPECT_EQ_U64(cpu.FreqActualAcc, expected);

        avgFreq = ((double)cpu.FreqActualAcc / (double)cpu.FreqNominalAcc) * (double)nom;
        EXPECT_TRUE(avgFreq > 1499.999 && avgFreq < 1500.001);
    }

    /* 5d. Huge DeltaQpc = 1ULL << 55 must NOT overflow 64-bit arithmetic */
    {
        const uint64_t hugeDelta = (1ULL << 55);
        const uint32_t cur = 3187u;
        const uint32_t nom = 1805u;
        uint64_t oracleRem = 0;
        uint64_t oracle = U128DivModU32(U128Mul64x32(hugeDelta, cur), nom, &oracleRem);

        memset(&cpu, 0, sizeof(cpu));
        IntegrateCpuFeedback(&cpu, 1ULL, cur, nom, cur, nom);
        IntegrateCpuFeedback(&cpu, 1ULL + hugeDelta, cur, nom, cur, nom);

        EXPECT_EQ_U64(cpu.FreqNominalAcc, hugeDelta);
        EXPECT_EQ_U64(cpu.FreqActualAcc, oracle);
        EXPECT_EQ_U64(cpu.FreqRemAcc, oracleRem);
    }

    /* 5e. Backward/zero QPC delta must not decrease counters */
    {
        uint64_t snapNom, snapAct;
        memset(&cpu, 0, sizeof(cpu));
        IntegrateCpuFeedback(&cpu, 5000ULL, 1805u, 1805u, 1805u, 1805u);
        IntegrateCpuFeedback(&cpu, 10000ULL, 1805u, 1805u, 1805u, 1805u);
        snapNom = cpu.FreqNominalAcc;
        snapAct = cpu.FreqActualAcc;
        IntegrateCpuFeedback(&cpu, 10000ULL, 1805u, 1805u, 1805u, 1805u);
        IntegrateCpuFeedback(&cpu, 9000ULL, 1805u, 1805u, 1805u, 1805u);
        EXPECT_EQ_U64(cpu.FreqNominalAcc, snapNom);
        EXPECT_EQ_U64(cpu.FreqActualAcc, snapAct);
    }

    /* 5f. Strict monotonicity & 128-bit exactness across 10,000 random transitions */
    {
        const uint32_t freqs[] = { 300u, 614u, 845u, 1171u, 1478u, 1805u, 2016u, 2419u, 3187u };
        const uint32_t nomFreq = 2419u;
        uint64_t rng = 0x5EED1234CAFEBABEULL;
        uint64_t nowQpc = 100000ULL;
        TEST_U128 exactNum = { 0ULL, 0ULL };
        uint64_t totalNom = 0;
        uint64_t oracleRem = 0;
        uint64_t oracleQuot;
        int step;

        memset(&cpu, 0, sizeof(cpu));
        IntegrateCpuFeedback(&cpu, nowQpc, freqs[0], nomFreq, freqs[0], nomFreq);

        for (step = 0; step < 10000; step++) {
            uint64_t prevNom = cpu.FreqNominalAcc;
            uint64_t prevAct = cpu.FreqActualAcc;
            uint64_t delta;
            uint32_t curFreq;

            /* xorshift64* deterministic PRNG */
            rng ^= rng >> 12;
            rng ^= rng << 25;
            rng ^= rng >> 27;
            {
                uint64_t r = rng * 0x2545F4914F6CDD1DULL;
                delta = (r % 50000000ULL) + 1ULL; /* 1 .. 50M ticks */
                curFreq = freqs[(r >> 32) % (sizeof(freqs) / sizeof(freqs[0]))];
            }

            nowQpc += delta;
            totalNom += delta;
            exactNum = U128Add(exactNum, U128Mul64x32(delta, curFreq));

            IntegrateCpuFeedback(&cpu, nowQpc, curFreq, nomFreq, curFreq, nomFreq);

            /* Monotonicity */
            if (cpu.FreqNominalAcc <= prevNom || cpu.FreqActualAcc < prevAct) {
                g_TestsRun++;
                g_TestsFailed++;
                fprintf(stderr, "FAIL: non-monotonic at step %d\n", step);
                break;
            }
            if (cpu.FreqRemAcc >= nomFreq) {
                g_TestsRun++;
                g_TestsFailed++;
                fprintf(stderr, "FAIL: remainder >= nominal at step %d\n", step);
                break;
            }
        }

        oracleQuot = U128DivModU32(exactNum, nomFreq, &oracleRem);
        EXPECT_EQ_U64(cpu.FreqNominalAcc, totalNom);
        EXPECT_EQ_U64(cpu.FreqActualAcc, oracleQuot);
        EXPECT_EQ_U64(cpu.FreqRemAcc, oracleRem);
    }
}

/* ==========================================================================
 * Entry point
 * ========================================================================== */
int main(void)
{
    printf("elishpep offline logic unit tests\n");
    printf("=================================\n");

    TestCpuDeviceIdParser();
    printf("[1/5] CPU DeviceId parser:              done\n");

    TestEpssLutParser();
    printf("[2/5] EPSS LUT parser & deduplication:  done\n");

    TestPerfSetAndState();
    printf("[3/5] PERF_SET / PERF_SET_STATE:        done\n");

    TestTsensAndHysteresis();
    printf("[4/5] TSENS CodeToMilli & hysteresis:   done\n");

    TestFeedbackCounters();
    printf("[5/5] Monotonic feedback integration:   done\n");

    printf("=================================\n");
    printf("Total assertions: %d, Failed: %d\n", g_TestsRun, g_TestsFailed);

    if (g_TestsFailed != 0) {
        printf("RESULT: FAIL\n");
        return 1;
    }

    printf("RESULT: PASS\n");
    return 0;
}
