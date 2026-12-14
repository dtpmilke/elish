/*
 * elishpep_cli.c — User-mode ARM64 diagnostic CLI for \\.\ElishPep.
 *
 * Pure Win32, zero-CRT (/NODEFAULTLIB, /ENTRY:mainCRTStartup, KERNEL32.dll only).
 * Matches IOCTL codes and structures in ..\src\elishpep.h.
 */
#define WIN32_LEAN_AND_MEAN
#include <Windows.h>
#include <winioctl.h>

/* --------------------------------------------------------------------------
 * Contract matching ..\src\elishpep.h
 * -------------------------------------------------------------------------- */
#define ELISHPEP_SIGNATURE              0x50455045ul /* 'EPEP' */
#define ELISHPEP_DOMAIN_COUNT           3u
#define ELISHPEP_T_MIN_VALID_MC         (-20000L)
#define ELISHPEP_T_MAX_VALID_MC         150000L

#define IOCTL_ELISHPEP_GET_COUNTERS \
    CTL_CODE(FILE_DEVICE_UNKNOWN, 0x810, METHOD_BUFFERED, FILE_READ_DATA)
#define IOCTL_ELISHPEP_GET_DOMAINS \
    CTL_CODE(FILE_DEVICE_UNKNOWN, 0x811, METHOD_BUFFERED, FILE_READ_DATA)
#define IOCTL_ELISHPEP_GET_CONFIG \
    CTL_CODE(FILE_DEVICE_UNKNOWN, 0x812, METHOD_BUFFERED, FILE_READ_DATA)
#define IOCTL_ELISHPEP_RESET_COUNTERS \
    CTL_CODE(FILE_DEVICE_UNKNOWN, 0x813, METHOD_BUFFERED, FILE_WRITE_DATA)

typedef struct _ELISHPEP_CONFIG {
    ULONG RegisterAsPep;
    ULONG EnableGuard;
    ULONG ThermEnable;
    ULONG UseDiscreteStates;
    ULONG EpssKeepalive;
    ULONG ForceEpssWrite;
    ULONG HandleLpi;
    ULONG VerboseDebug;
    ULONG SilverPerfScalePct;
    ULONG MaxLevelSilver;
    ULONG MaxLevelGold;
    ULONG MaxLevelPrime;
} ELISHPEP_CONFIG;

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
} ELISHPEP_COUNTERS;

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
} ELISHPEP_DOMAIN_SNAPSHOT;

typedef struct _ELISHPEP_DOMAINS_OUT {
    ULONG Signature;
    ULONG Count;
    ELISHPEP_DOMAIN_SNAPSHOT Domains[ELISHPEP_DOMAIN_COUNT];
} ELISHPEP_DOMAINS_OUT;

C_ASSERT(sizeof(ELISHPEP_CONFIG) == 48);
C_ASSERT(sizeof(ELISHPEP_COUNTERS) == 176);
C_ASSERT(FIELD_OFFSET(ELISHPEP_COUNTERS, PpmQueryCapabilities) == 0x38);
C_ASSERT(FIELD_OFFSET(ELISHPEP_COUNTERS, LastPerfCheckTime) == 0x98);
C_ASSERT(sizeof(ELISHPEP_DOMAIN_SNAPSHOT) == 64);
C_ASSERT(sizeof(ELISHPEP_DOMAINS_OUT) == 200);

/* --------------------------------------------------------------------------
 * Minimal zero-CRT helpers
 * -------------------------------------------------------------------------- */
static void ZeroBuf(void *Ptr, SIZE_T Len)
{
    volatile UCHAR *p = (volatile UCHAR *)Ptr;
    while (Len-- > 0) {
        *p++ = 0;
    }
}

typedef struct _OUT_STREAM {
    HANDLE Handle;
    DWORD  Pos;
    CHAR   Buf[4096];
} OUT_STREAM;

static void OutInit(OUT_STREAM *s, DWORD StdHandleId)
{
    s->Handle = GetStdHandle(StdHandleId);
    s->Pos = 0;
}

static void OutFlush(OUT_STREAM *s)
{
    if ((s->Pos > 0) && (s->Handle != NULL) && (s->Handle != INVALID_HANDLE_VALUE)) {
        DWORD written = 0;
        WriteFile(s->Handle, s->Buf, s->Pos, &written, NULL);
    }
    s->Pos = 0;
}

static void OutChar(OUT_STREAM *s, CHAR c)
{
    if (s->Pos >= sizeof(s->Buf)) {
        OutFlush(s);
    }
    s->Buf[s->Pos++] = c;
}

static void OutStr(OUT_STREAM *s, const CHAR *str)
{
    while (*str != '\0') {
        OutChar(s, *str++);
    }
}

static void OutU64(OUT_STREAM *s, ULONG64 val)
{
    CHAR tmp[24];
    int n = 0;
    if (val == 0) {
        OutChar(s, '0');
        return;
    }
    while (val > 0) {
        tmp[n++] = (CHAR)('0' + (val % 10u));
        val /= 10u;
    }
    while (n > 0) {
        OutChar(s, tmp[--n]);
    }
}

static void OutI64(OUT_STREAM *s, LONG64 val)
{
    if (val < 0) {
        OutChar(s, '-');
        OutU64(s, (ULONG64)(-(val + 1)) + 1u);
    } else {
        OutU64(s, (ULONG64)val);
    }
}

static void OutHex32(OUT_STREAM *s, ULONG val)
{
    static const CHAR hex[] = "0123456789ABCDEF";
    int i;
    OutStr(s, "0x");
    for (i = 28; i >= 0; i -= 4) {
        OutChar(s, hex[(val >> i) & 0xFu]);
    }
}

static void OutTempMc(OUT_STREAM *s, LONG mc)
{
    ULONG absMc;
    ULONG whole;
    ULONG tenth;

    if ((mc < ELISHPEP_T_MIN_VALID_MC) || (mc > ELISHPEP_T_MAX_VALID_MC)) {
        OutStr(s, "N/A");
        return;
    }
    if (mc < 0) {
        OutChar(s, '-');
        absMc = (ULONG)(-mc);
    } else {
        absMc = (ULONG)mc;
    }
    whole = absMc / 1000u;
    tenth = (absMc % 1000u) / 100u;
    OutU64(s, whole);
    OutChar(s, '.');
    OutU64(s, tenth);
    OutStr(s, " C");
}

static void OutMaxLevel(OUT_STREAM *s, ULONG val)
{
    if (val == 0xFFFFFFFFu) {
        OutStr(s, "unlimited (0xFFFFFFFF)");
    } else {
        OutU64(s, val);
    }
}

static void OutKVU64(OUT_STREAM *s, const CHAR *key, ULONG64 val)
{
    OutStr(s, "  ");
    OutStr(s, key);
    OutU64(s, val);
    OutStr(s, "\r\n");
}

static void OutKVI64(OUT_STREAM *s, const CHAR *key, LONG64 val)
{
    OutStr(s, "  ");
    OutStr(s, key);
    OutI64(s, val);
    OutStr(s, "\r\n");
}

static void OutKVHex32(OUT_STREAM *s, const CHAR *key, ULONG val)
{
    OutStr(s, "  ");
    OutStr(s, key);
    OutHex32(s, val);
    OutStr(s, "\r\n");
}

/* --------------------------------------------------------------------------
 * Wide string comparison (ASCII case-insensitive) and command line tokenizer
 * -------------------------------------------------------------------------- */
static WCHAR AsciiLowerW(WCHAR c)
{
    if ((c >= L'A') && (c <= L'Z')) {
        return (WCHAR)(c + (L'a' - L'A'));
    }
    return c;
}

static BOOL StrEqI_W(const WCHAR *a, const WCHAR *b)
{
    while ((*a != L'\0') && (*b != L'\0')) {
        if (AsciiLowerW(*a) != AsciiLowerW(*b)) {
            return FALSE;
        }
        a++;
        b++;
    }
    return (*a == L'\0') && (*b == L'\0');
}

/* Extracts up to MaxArgs arguments (excluding argv[0]) from GetCommandLineW(). */
static int ParseArgs(WCHAR *ArgsBuf, SIZE_T BufChars, const WCHAR **OutArgs, int MaxArgs)
{
    const WCHAR *p = GetCommandLineW();
    SIZE_T pos = 0;
    int count = 0;
    BOOL first = TRUE;

    if (p == NULL) {
        return 0;
    }

    while (*p != L'\0') {
        BOOL inQuotes = FALSE;
        SIZE_T start;

        while ((*p == L' ') || (*p == L'\t')) {
            p++;
        }
        if (*p == L'\0') {
            break;
        }

        start = pos;
        while (*p != L'\0') {
            if (*p == L'"') {
                inQuotes = !inQuotes;
                p++;
                continue;
            }
            if (!inQuotes && ((*p == L' ') || (*p == L'\t'))) {
                break;
            }
            if (!first && (pos + 1 < BufChars)) {
                ArgsBuf[pos++] = *p;
            }
            p++;
        }

        if (first) {
            first = FALSE;
        } else {
            if (pos < BufChars) {
                ArgsBuf[pos++] = L'\0';
            }
            if (count < MaxArgs) {
                OutArgs[count++] = &ArgsBuf[start];
            }
        }
    }

    return count;
}

/* --------------------------------------------------------------------------
 * Printing routines
 * -------------------------------------------------------------------------- */
static const CHAR *DomainName(ULONG DomainId)
{
    switch (DomainId) {
    case 0u: return "Silver";
    case 1u: return "Gold";
    case 2u: return "Prime";
    default: return "Unknown";
    }
}

static void PrintUsage(OUT_STREAM *s)
{
    OutStr(s, "Usage: elishpep-cli.exe [--all | --config | --reset | --help]\r\n");
    OutStr(s, "  (no args) / --all   Show cluster domains and PPM/DPM counters\r\n");
    OutStr(s, "  --config            Show ELISHPEP_CONFIG parameters\r\n");
    OutStr(s, "  --reset             Reset diagnostic counters\r\n");
    OutStr(s, "  --help              Show this help\r\n");
}

static void PrintOpenError(OUT_STREAM *err, DWORD code)
{
    if (code == ERROR_ACCESS_DENIED) {
        OutStr(err, "Error: Access denied opening \\\\.\\ElishPep (error 5). Run as Administrator.\r\n");
    } else if ((code == ERROR_FILE_NOT_FOUND) || (code == ERROR_PATH_NOT_FOUND)) {
        OutStr(err, "Error: Device \\\\.\\ElishPep not found (error ");
        OutU64(err, code);
        OutStr(err, "). Is the elishpep driver loaded?\r\n");
    } else {
        OutStr(err, "Error: Failed to open \\\\.\\ElishPep (Win32 error ");
        OutU64(err, code);
        OutStr(err, ").\r\n");
    }
}

static void PrintIoctlError(OUT_STREAM *err, const CHAR *name, DWORD code)
{
    OutStr(err, "Error: DeviceIoControl(");
    OutStr(err, name);
    OutStr(err, ") failed (Win32 error ");
    OutU64(err, code);
    OutStr(err, ").\r\n");
}

static void PrintDomains(OUT_STREAM *out, const ELISHPEP_DOMAINS_OUT *doms)
{
    ULONG i;
    ULONG count = doms->Count;
    if (count > ELISHPEP_DOMAIN_COUNT) {
        count = ELISHPEP_DOMAIN_COUNT;
    }

    OutStr(out, "=== Domains ===\r\n");
    for (i = 0; i < count; i++) {
        const ELISHPEP_DOMAIN_SNAPSHOT *d = &doms->Domains[i];

        OutStr(out, "  [");
        OutU64(out, d->DomainId);
        OutStr(out, "] ");
        OutStr(out, DomainName(d->DomainId));
        OutStr(out, " (HwEnabled=");
        OutU64(out, d->HwEnabled);
        OutStr(out, ", Fallback=");
        OutU64(out, d->UsingFallback);
        OutStr(out, ")\r\n");

        OutStr(out, "      Freq:    ");
        OutU64(out, d->CurrentFreqMhz);
        OutStr(out, " MHz (min ");
        OutU64(out, d->LowestFreqMhz);
        OutStr(out, ", nom ");
        OutU64(out, d->NominalFreqMhz);
        OutStr(out, ", max ");
        OutU64(out, d->HighestFreqMhz);
        OutStr(out, ")\r\n");

        OutStr(out, "      State:   ");
        OutU64(out, d->AppliedStateIdx);
        OutStr(out, "/");
        OutU64(out, d->StateCount);
        OutStr(out, " (req ");
        OutU64(out, d->RequestedStateIdx);
        OutStr(out, ", LUT ");
        OutU64(out, d->AppliedLutIdx);
        OutStr(out, ")\r\n");

        OutStr(out, "      Thermal: stage ");
        OutU64(out, d->ThermalStage);
        OutStr(out, ", cap ");
        OutU64(out, d->ThermalCapIdx);
        OutStr(out, ", temp ");
        OutTempMc(out, d->LastTempMc);
        OutStr(out, "\r\n");

        OutStr(out, "      EPSS:    writes=");
        OutU64(out, d->EpssWriteCount);
        OutStr(out, ", mismatches=");
        OutU64(out, d->EpssMismatchCount);
        OutStr(out, "\r\n");
    }
}

static void PrintCounters(OUT_STREAM *out, const ELISHPEP_COUNTERS *c)
{
    OutStr(out, "=== Counters ===\r\n");
    OutKVHex32(out, "Signature:                ", c->Signature);
    OutKVU64(out,   "Version:                  ", c->Version);
    OutKVU64(out,   "Size:                     ", c->Size);
    OutKVU64(out,   "Registered:               ", c->Registered);
    OutKVHex32(out, "RegisterStatus:           ", (ULONG)c->RegisterStatus);
    OutKVI64(out,   "GuardTripped:             ", c->GuardTripped);
    OutKVI64(out,   "EpssWriterBlocked:        ", c->EpssWriterBlocked);
    OutKVI64(out,   "TsensOnline:              ", c->TsensOnline);

    OutKVI64(out,   "CpusPrepared:             ", c->CpusPrepared);
    OutKVI64(out,   "CpusRegistered:           ", c->CpusRegistered);
    OutKVI64(out,   "DpmPrepareCalls:          ", c->DpmPrepareCalls);
    OutKVI64(out,   "DpmRegisterCalls:         ", c->DpmRegisterCalls);
    OutKVI64(out,   "DpmOtherCalls:            ", c->DpmOtherCalls);

    OutKVI64(out,   "PpmQueryCapabilities:     ", c->PpmQueryCapabilities);
    OutKVI64(out,   "PpmQueryPerfCapabilities: ", c->PpmQueryPerfCapabilities);
    OutKVI64(out,   "PpmQueryDiscreteStates:   ", c->PpmQueryDiscreteStates);
    OutKVI64(out,   "PpmQueryDomainInfo:       ", c->PpmQueryDomainInfo);
    OutKVI64(out,   "PpmPerfConstraints:       ", c->PpmPerfConstraints);
    OutKVI64(out,   "PpmPerfSet:               ", c->PpmPerfSet);
    OutKVI64(out,   "PpmPerfSetState:          ", c->PpmPerfSetState);
    OutKVI64(out,   "PpmPerfCheckComplete:     ", c->PpmPerfCheckComplete);
    OutKVI64(out,   "PpmQueryFeedbackCounters: ", c->PpmQueryFeedbackCounters);
    OutKVI64(out,   "PpmFeedbackRead:          ", c->PpmFeedbackRead);
    OutKVI64(out,   "PpmLpiCalls:              ", c->PpmLpiCalls);
    OutKVI64(out,   "PpmOtherCalls:            ", c->PpmOtherCalls);

    OutKVU64(out,   "LastPerfCheckTime:        ", c->LastPerfCheckTime);
    OutKVU64(out,   "GoodTicks:                ", c->GoodTicks);
    OutKVU64(out,   "TsensPolls:               ", c->TsensPolls);

    OutStr(out, "  LastTmaxSilver:           ");
    OutTempMc(out, c->LastTmaxSilverMc);
    OutStr(out, "\r\n");

    OutStr(out, "  LastTmaxBig:              ");
    OutTempMc(out, c->LastTmaxBigMc);
    OutStr(out, "\r\n");
}

static void PrintConfig(OUT_STREAM *out, const ELISHPEP_CONFIG *cfg)
{
    OutStr(out, "=== Config ===\r\n");
    OutKVU64(out, "RegisterAsPep:            ", cfg->RegisterAsPep);
    OutKVU64(out, "EnableGuard:              ", cfg->EnableGuard);
    OutKVU64(out, "ThermEnable:              ", cfg->ThermEnable);
    OutKVU64(out, "UseDiscreteStates:        ", cfg->UseDiscreteStates);
    OutKVU64(out, "EpssKeepalive:            ", cfg->EpssKeepalive);
    OutKVU64(out, "ForceEpssWrite:           ", cfg->ForceEpssWrite);
    OutKVU64(out, "HandleLpi:                ", cfg->HandleLpi);
    OutKVU64(out, "VerboseDebug:             ", cfg->VerboseDebug);
    OutKVU64(out, "SilverPerfScalePct:       ", cfg->SilverPerfScalePct);

    OutStr(out, "  MaxLevelSilver:           ");
    OutMaxLevel(out, cfg->MaxLevelSilver);
    OutStr(out, "\r\n");

    OutStr(out, "  MaxLevelGold:             ");
    OutMaxLevel(out, cfg->MaxLevelGold);
    OutStr(out, "\r\n");

    OutStr(out, "  MaxLevelPrime:            ");
    OutMaxLevel(out, cfg->MaxLevelPrime);
    OutStr(out, "\r\n");
}

/* --------------------------------------------------------------------------
 * Entry point (zero-CRT)
 * -------------------------------------------------------------------------- */
typedef enum _CLI_MODE {
    MODE_ALL = 0,
    MODE_CONFIG,
    MODE_RESET,
    MODE_HELP
} CLI_MODE;

volatile ULONG g_DataInitAnchor = ELISHPEP_SIGNATURE;
static OUT_STREAM     g_out;
static OUT_STREAM     g_err;
static WCHAR          g_argsBuf[512];

void mainCRTStartup(void)
{
    const WCHAR *argv[8];
    int argc;
    CLI_MODE mode = MODE_ALL;
    DWORD access;
    HANDLE hDev;
    DWORD bytes = 0;
    UINT exitCode = 0;

    if (g_DataInitAnchor != ELISHPEP_SIGNATURE) {
        ExitProcess(99);
    }

    OutInit(&g_out, STD_OUTPUT_HANDLE);
    OutInit(&g_err, STD_ERROR_HANDLE);

    argc = ParseArgs(g_argsBuf, sizeof(g_argsBuf) / sizeof(g_argsBuf[0]), argv, 8);
    if (argc == 0) {
        mode = MODE_ALL;
    } else if (argc == 1) {
        if (StrEqI_W(argv[0], L"--all")) {
            mode = MODE_ALL;
        } else if (StrEqI_W(argv[0], L"--config")) {
            mode = MODE_CONFIG;
        } else if (StrEqI_W(argv[0], L"--reset")) {
            mode = MODE_RESET;
        } else if (StrEqI_W(argv[0], L"--help") ||
                   StrEqI_W(argv[0], L"-h") ||
                   StrEqI_W(argv[0], L"/?")) {
            mode = MODE_HELP;
        } else {
            OutStr(&g_err, "Error: Unknown argument.\r\n");
            PrintUsage(&g_err);
            OutFlush(&g_err);
            ExitProcess(1);
        }
    } else {
        OutStr(&g_err, "Error: Too many arguments.\r\n");
        PrintUsage(&g_err);
        OutFlush(&g_err);
        ExitProcess(1);
    }

    if (mode == MODE_HELP) {
        PrintUsage(&g_out);
        OutFlush(&g_out);
        ExitProcess(0);
    }

    access = (mode == MODE_RESET) ? (GENERIC_READ | GENERIC_WRITE) : GENERIC_READ;
    hDev = CreateFileW(L"\\\\.\\ElishPep",
                       access,
                       FILE_SHARE_READ | FILE_SHARE_WRITE,
                       NULL,
                       OPEN_EXISTING,
                       FILE_ATTRIBUTE_NORMAL,
                       NULL);
    if (hDev == INVALID_HANDLE_VALUE) {
        PrintOpenError(&g_err, GetLastError());
        OutFlush(&g_err);
        ExitProcess(2);
    }

    if (mode == MODE_ALL) {
        ELISHPEP_DOMAINS_OUT doms;
        ELISHPEP_COUNTERS cnts;

        ZeroBuf(&doms, sizeof(doms));
        ZeroBuf(&cnts, sizeof(cnts));

        if (!DeviceIoControl(hDev,
                             IOCTL_ELISHPEP_GET_DOMAINS,
                             NULL, 0,
                             &doms, sizeof(doms),
                             &bytes, NULL)) {
            PrintIoctlError(&g_err, "IOCTL_ELISHPEP_GET_DOMAINS", GetLastError());
            exitCode = 3;
        } else if (bytes < sizeof(doms) || doms.Signature != ELISHPEP_SIGNATURE) {
            OutStr(&g_err, "Error: Invalid domains response from driver.\r\n");
            exitCode = 3;
        } else {
            PrintDomains(&g_out, &doms);
        }

        if (exitCode == 0) {
            bytes = 0;
            if (!DeviceIoControl(hDev,
                                 IOCTL_ELISHPEP_GET_COUNTERS,
                                 NULL, 0,
                                 &cnts, sizeof(cnts),
                                 &bytes, NULL)) {
                PrintIoctlError(&g_err, "IOCTL_ELISHPEP_GET_COUNTERS", GetLastError());
                exitCode = 3;
            } else if (bytes < sizeof(cnts) || cnts.Signature != ELISHPEP_SIGNATURE) {
                OutStr(&g_err, "Error: Invalid counters response from driver.\r\n");
                exitCode = 3;
            } else {
                PrintCounters(&g_out, &cnts);
            }
        }
    } else if (mode == MODE_CONFIG) {
        ELISHPEP_CONFIG cfg;
        ZeroBuf(&cfg, sizeof(cfg));

        if (!DeviceIoControl(hDev,
                             IOCTL_ELISHPEP_GET_CONFIG,
                             NULL, 0,
                             &cfg, sizeof(cfg),
                             &bytes, NULL)) {
            PrintIoctlError(&g_err, "IOCTL_ELISHPEP_GET_CONFIG", GetLastError());
            exitCode = 3;
        } else if (bytes < sizeof(cfg)) {
            OutStr(&g_err, "Error: Short config response from driver.\r\n");
            exitCode = 3;
        } else {
            PrintConfig(&g_out, &cfg);
        }
    } else if (mode == MODE_RESET) {
        if (!DeviceIoControl(hDev,
                             IOCTL_ELISHPEP_RESET_COUNTERS,
                             NULL, 0,
                             NULL, 0,
                             &bytes, NULL)) {
            PrintIoctlError(&g_err, "IOCTL_ELISHPEP_RESET_COUNTERS", GetLastError());
            exitCode = 3;
        } else {
            OutStr(&g_out, "Counters reset.\r\n");
        }
    }

    CloseHandle(hDev);
    OutFlush(&g_out);
    OutFlush(&g_err);
    ExitProcess(exitCode);
}
