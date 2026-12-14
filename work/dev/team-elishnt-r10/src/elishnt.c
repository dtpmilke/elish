/*
 * elishnt r7 — READ-ONLY observer of unexported ntoskrnl PPM/PDC/deep-sleep
 * globals and of the loaded qcpep8250.sys PEP context on Xiaomi Pad 5 Pro
 * (elish), Windows ARM64 26100.4343 / 26100.4349.
 *
 * WDM, root-enumerated ROOT\ELISHNT, demand-start.
 *
 * What it does
 * ------------
 *   - A system thread samples every Parameters\IntervalMs (default 500 ms)
 *     while the display is known to be on; while the display state is
 *     unknown (DisplayKnown=FALSE) or if the display callback could not be
 *     registered, it polls no faster than once per 5 s:
 *       nt!PpmDripsStateIndex                 (DWORD)
 *       nt!PopDeepSleepDisengageReasonMask    (DWORD)
 *       nt!PopPdcIdleResiliency               (BYTE)
 *       nt!PopDeepSleepIsEngaged              (BYTE)
 *       nt!PopDeepSleepIsEnabled              (BYTE)
 *       nt!PopPlatformAoAc                    (BYTE)
 *       (*nt!PpmPlatformStates).StateCount    (DWORD, +0)
 *       (*nt!PpmPlatformStates).State[i].RefCount
 *                                             (volatile LONG, +0x80+ i*0x200+0x180)
 *     and, at most once per 5 s (once per 30 s sleep tick while the display
 *     is off), one separate read-only "Q=" line with qcpep8250.sys state:
 *       ctx = qcpep_base + 0x1C7780
 *       [ctx+0x630]                            coordinated-state count (3)
 *       [ctx+0x628] -> st[i] -> [st+0x10]/[st+0x14] (mode table index)
 *       [ctx+0x618] -> mode entry [mi]; [entry+0x28]+si*0xA8 ->
 *                                             [mode+0x40]/[+0x48]/[+0x50]
 *                                             enter/exit/complete callbacks
 *       [ctx+0x98] sleep-AMC set count; [ctx+0xA0]+i*0x158+0x38
 *                                             -> 0x28-byte AMC descriptor
 *                                             (type + first 16 bytes)
 *       [ctx+0x8F0]+cpu*0x38 -> per-CPU 0x38-byte statistics ring
 *                                             (total records, mode hash, #mode==1)
 *     The Q= lines are kept in a separate 512-entry in-memory text ring while
 *     the display is off and are drained on display-on/Stop, exactly like the
 *     sample records.  No file I/O happens while the display is off.
 *     Every changed value produces a record in a 4096-entry in-memory ring
 *     (KeQuerySystemTime + KeQueryPerformanceCounter).
 *   - While the display is OFF (GUID_CONSOLE_DISPLAY_STATE == 0) the thread
 *     does not poll periodically: it waits for display/epoch/stop events
 *     with a 30 s timeout.  On such a timeout it performs one read-only
 *     ReadValues() and appends a "src=sleeptick" record only when a value
 *     differs from the newest ring record.  While the display is off the
 *     driver performs NO file-system and NO registry I/O at all: records
 *     stay in the in-memory ring and diagnostic text stays in a small
 *     in-memory deferred buffer.  Parameters\SleepFlush=1 restores the old
 *     behaviour (each sleep record written with FILE_WRITE_THROUGH +
 *     ZwFlushBuffersFile).  If the timeout read fails, exactly one
 *     "# elishnt sleeptick read fail" line is buffered in memory and no
 *     further reads are attempted until the display turns on again.  A
 *     display change is sampled immediately and, after the display turns on,
 *     once more 2 s later; after display-on all journal writes are deferred
 *     until +3 s, then one UnifiedFlush drains the whole buffered journal
 *     (records and deferred text first, then the Q= lines).  No epoch
 *     callback is registered in r8e, so no epoch event records are produced.
 *     The periodic flush interval is 30 s while the display is off (5 s
 *     while it is on), but it performs no I/O while the display is off.
 *   - The oldest unflushed records (at most Parameters\LogLines per ordinary
 *     flush, default 64) are appended to \SystemRoot\elishnt.log with
 *     ZwWriteFile at PASSIVE_LEVEL; the +3 s wake UnifiedFlush or Stop keeps
 *     writing batches until the ring is empty.  The file is opened with
 *     FILE_WRITE_THROUGH; event writes (display / epoch / start / stop /
 *     errors) additionally call ZwFlushBuffersFile.  Periodic ticks rely on
 *     FILE_WRITE_THROUGH and do not force an extra cache flush.  Records
 *     overwritten in the ring before they reach the file are reported by
 *     "# ring overflow: dropped N oldest records" at the start of the next
 *     block.
 *   - PoRegisterPowerSettingCallback on GUID_CONSOLE_DISPLAY_STATE only, once,
 *     from Start; a callback only signals the system thread, which takes a
 *     fresh sample and writes an event record.  GUID_LOW_POWER_EPOCH is read
 *     from ntoskrnl .rdata at RVA 0x147C0 only after the UBR/version gate and
 *     is used solely for the journal header epoch_guid= field; no epoch
 *     callback is registered (r8e deviation: callbacks may only be registered
 *     from Start, which must not read the gated epoch GUID).
 *
 * Safety
 * ------
 *   - Nothing is ever written to ntoskrnl, to any MMIO or to any unknown
 *     address.  Only reads of already validated kernel data are performed.
 *   - The build is gated on RtlGetVersion().dwBuildNumber == 26100 and
 *     HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\UBR in {4343, 4349}
 *     (0x10F7, 0x10FD).  On a mismatch nothing is read; "version mismatch"
 *     is written to the log.
 *   - Independent of UBR, every cycle sanity-checks the PPM pointer: it must
 *     be a kernel VA, 8-byte aligned, MmIsAddressValid(), and
 *     (*PpmPlatformStates).StateCount must be in 1..8.  Otherwise the driver
 *     writes "sanity fail" and stops without continuing to read.
 *   - The ntoskrnl base comes from ZwQuerySystemInformation(
 *     SystemModuleInformation), cross-checked with
 *     MmGetSystemRoutineAddress(L"PsInitialSystemProcess") - RVA.  The PE
 *     headers are validated (MZ/PE/ARM64/PE32+), and every target RVA is
 *     checked to fall inside a non-discardable image section before the first
 *     read.
 *   - Every read is MmIsAddressValid()-checked at both ends and wrapped in
 *     __try/__except.
 *   - qcpep8250 is located through SystemModuleInformation like ntoskrnl.
 *     Its PE headers are validated (MZ/PE/ARM64/PE32+) and the whole
 *     context RVA range 0x1C7780..0x1C8088 must fall inside a non-discardable
 *     image section (SizeOfImage is 0x240000 for the shipped driver).  Every
 *     qcpep pointer is checked to be a canonical kernel VA, 8-byte aligned for
 *     structs, MmIsAddressValid(), and every read again uses __try/__except.
 *     The driver never writes to qcpep memory and never touches MMIO.
 *   - Guard (Parameters\Guard, DWORD): if nonzero at start, the driver does
 *     not read anything (Code 10 / STATUS_DEVICE_CONFIGURATION_ERROR).  If
 *     zero, the driver writes Guard=1 + ZwFlushKey BEFORE the first kernel
 *     read, and clears it to 0 + flush only after the first complete
 *     successful cycle.  A bugcheck during that first cycle therefore leaves
 *     Guard=1 and blocks the next boot until the operator resets it.
 *
 * Build: clang-cl + lld-link, WDK 10.0.28000.2526, see ../build-elishnt.ps1.
 * r7 adds only read-only qcpep observations; all r6 ntoskrnl fields, the
 * registry parameter set, the Guard protocol, the sleep-no-I/O rule and the
 * on-disk record format are unchanged.
 */

#include <ntddk.h>
#include <ntimage.h>

#define ELISHNT_TAG 0x746E6C65UL          /* 'elnt' */

/* ------------------------------------------------------------------ */
/* RVAs, computed from ntkrnlmp.pdb (GUID 7AE893B7-9C19-48E2-0E2B-     */
/* F34293720B52), converted section:offset -> RVA with the PDB section  */
/* headers.  All values are verified against C:\kd\out-20261106-1844.log */
/* (Kernel base 0xfffff801`16400000).  See REPORT.md.                  */
/* ------------------------------------------------------------------ */
#define RVA_PPM_DRIPS_STATE_INDEX       0x00C091B0UL
#define RVA_POP_DEEP_SLEEP_REASON_MASK  0x00D7B1E0UL
#define RVA_POP_PDC_IDLE_RESILIENCY     0x00D7ECD0UL
#define RVA_POP_DEEP_SLEEP_IS_ENGAGED   0x00D7B1B9UL
#define RVA_POP_DEEP_SLEEP_IS_ENABLED   0x00D7B1B8UL
#define RVA_POP_PLATFORM_AOAC           0x00C57294UL
#define RVA_PPM_PLATFORM_STATES         0x00E08AD0UL
#define RVA_PS_INITIAL_SYSTEM_PROCESS   0x00E08AA8UL  /* cross-check only */
#define RVA_GUID_LOW_POWER_EPOCH        0x000147C0UL  /* optional callback */
#define RVA_PPM_IDLE_VETO_BIAS          0x00C091B8UL  /* round 5: BYTE */

/* ------------------------------------------------------------------ */
/* qcpep8250.sys (Qualcomm PEP, SM8250).  The decompilation in          */
/* C:\elish-pc\data\xe\elish-gpu\work\qcpep8250.c uses image base      */
/* 0x140000000, so a live RVA = (decompiled address - 0x140000000).    */
/* Facts:                                                              */
/*   :12384-12388  FUN_14001cd88() returns &DAT_1401c7780 = ctx.       */
/*   :44914        ctx+0x628 = pointer to the coordinated-state array.  */
/*   :45009-45015  st = [[ctx+0x628] + id*8]; mode =                     */
/*                   [[ctx+0x618] + mi*0xC0 + 0x28] + si*0xA8, with     */
/*                   mi=[st+0x10], si=[st+0x14].                        */
/*   :15571-15629  0x26A88 reads [mode+0x40]/[+0x48]/[+0x50] and calls  */
/*                   them for op 1/2/3 (pre/exit/complete).            */
/*   :18666-18703  0x30B10 walks [ctx+0x98] sleep sets, stride 0x158,   */
/*                   descriptor pointer at [ctx+0xA0]+i*0x158+0x38      */
/*                   (0x28-byte AMC entry).                             */
/*   :15575-15589  0x26A88 indexes [ctx+0x8F0]+cpu*0x38; the per-CPU    */
/*                   entry stores total/records and 0x18-byte records,  */
/*                   mode at record+8 (FUN_1400264f8, :15353-15374).    */
/* None of these reads is a write or an MMIO access.                    */
/* ------------------------------------------------------------------ */
#define QCPEP_CTX_RVA                   0x001C7780UL
#define QCPEP_CTX_BYTES                 0x00000908UL  /* through ctx+0x8F8+4 */
#define QCPEP_CTX_STATES                0x00000628UL  /* ptr -> state ptr[] */
#define QCPEP_CTX_STATE_COUNT           0x00000630UL  /* ULONG, expected 3 */
#define QCPEP_CTX_MODES                 0x00000618UL  /* ptr -> 0xC0 entries */
#define QCPEP_CTX_MODE_COUNT            0x00000620UL  /* ULONG */
#define QCPEP_SOBJ_RVA                  0x001C8AD0UL  /* sleep-set object (&DAT_1401c8ad0), NOT ctx */
#define QCPEP_SOBJ_BYTES                0x000000A8UL  /* through +0xA0 + 8 */
#define QCPEP_SOBJ_SLEEP_COUNT          0x00000098UL  /* ULONG, relative to QCPEP_SOBJ_RVA */
#define QCPEP_SOBJ_SLEEP_ARRAY          0x000000A0UL  /* ptr -> 0x158 records */
#define QCPEP_SLEEP_STRIDE              0x00000158UL
#define QCPEP_SLEEP_DESC_OFF            0x00000038UL
#define QCPEP_SLEEP_DESC_SIZE           0x00000028UL
#define QCPEP_CTX_STAT_PTR              0x000008F0UL  /* per-CPU ring array */
#define QCPEP_CTX_STAT_CPUS             0x000008F8UL  /* ULONG */
#define QCPEP_STAT_STRIDE               0x00000038UL
#define QCPEP_STAT_REC_PTR              0x00000020UL
#define QCPEP_STAT_REC_CAP              0x00000028UL  /* ULONG slots */
#define QCPEP_STAT_REC_HEAD             0x0000002CUL
#define QCPEP_STAT_REC_TOTAL            0x00000030UL  /* cumulative ULONG */
#define QCPEP_STAT_REC_STRIDE           0x00000018UL
#define QCPEP_STAT_REC_MODE             0x00000008UL
#define QCPEP_MODE_ENTRY                0x000000C0UL
#define QCPEP_MODE_TABLE_PTR            0x00000028UL
#define QCPEP_MODE_STRIDE               0x000000A8UL
#define QCPEP_MODE_ENTER                0x00000040UL
#define QCPEP_MODE_EXIT                 0x00000048UL
#define QCPEP_MODE_COMPLETE             0x00000050UL
#define QCPEP_MAX_STATES                4UL
#define QCPEP_MAX_SLEEPS                3UL
#define QCPEP_MAX_CPUS                  16UL
#define QCPEP_MAX_SCAN_RECORDS          256UL

/* One Q= line.  The Q ring is separate from the sample ring so the existing
   journal record format is untouched.  512 * 5 s lines = 42 min of continuous
   display-on output; while the display is off only one line per 30 s sleep
   tick is produced, so a 1 h sleep uses 120 slots. */
#define QLINE_SIZE                      2048UL
#define QLINE_RECORDS                   256UL
#define Q_CADENCE_100NS                 (5LL * 10000000LL)
#define Q_RETRY_100NS                   (60LL * 10000000LL)


/* nt!PopFxSystemLatencyHint is deliberately NOT read in round 5.  The matching
   PDB has no public or global record of that name, a raw string search of the
   PDB finds nothing, and the only kd command that mentions it
   (C:\kd\out-20261106-1844.log:142) dies on "Bad register error" before it is
   evaluated.  There is therefore no PDB RVA and no live kd address/value to
   prove.  Records print hint=na; no RVA is invented.  See REPORT.md §11. */

/* _PPM_IDLE_STATES, reached as *(prcb + 0x1400): _KPRCB.PowerState is an
   embedded _PROCESSOR_POWER_STATE at 0x1400 whose first member IdleStates is
   the _PPM_IDLE_STATES* that ppm.c calls PState.  Here "prcb" is the ADDRESS
   of the current _KPRCB, i.e. _KPCR + 0x980: _KPCR.Prcb is an embedded
   _KPRCB structure, not a pointer (round 6; PDB member type 0x1335 is the
   _KPRCB struct at pdb-types.txt:11541).  This is exactly kd's @$prcb.
   Offsets below are from the PDB type stream (lines cited in REPORT.md §11). */
#define KPCR_PRCB_OFF                   0x00000980UL  /* _KPCR.Prcb: embedded _KPRCB at KPCR+0x980 */
#define PRCB_POWER_STATE_OFF            0x00001400UL  /* _KPRCB.PowerState */
#define PRCB_NUMBER_OFF                 0x00000024UL  /* _KPRCB.Number */
#define PPM_IDLE_STRICT_VETO_BIAS_OFF   0x00000010UL  /* PState+0x10, BYTE */
#define PPM_IDLE_EXPECTED_IDLE_OFF      0x000002B0UL  /* PState+0x2B0, QWORD */
#define PPM_IDLE_INTERRUPTIBLE_OFF      0x000002CBUL  /* PState+0x2CB, BYTE */
#define PPM_IDLE_PLATFORM_IDLE_OFF      0x000002CCUL  /* PState+0x2CC, BYTE */
#define PPM_IDLE_MENU_OFF               0x000003F8UL  /* Count (DWORD) */
#define PPM_IDLE_MENU_ENTRIES_OFF       0x00000400UL  /* Entries (pointer) */
#define PPM_MENU_ENTRY_STRIDE           0x00000018UL  /* sizeof entry = 24 */
#define PPM_MENU_MAX                    16UL

#define PPM_STATE_ARRAY_OFF             0x00000080UL  /* _PPM_PLATFORM_STATES.State */
#define PPM_STATE_STRIDE                0x00000200UL
#define PPM_STATE_REFCOUNT_OFF          0x00000180UL  /* _PPM_PLATFORM_STATE.RefCount */
#define PPM_STATE_LATENCY_OFF           0x00000008UL  /* DWORD */
#define PPM_STATE_BREAKEVEN_OFF         0x0000000CUL  /* DWORD */
#define PPM_STATE_PLATFORM_OFF          0x00000039UL  /* BYTE */
#define PPM_STATE_ENABLED_OFF           0x0000003AUL  /* BYTE */
#define PPM_STATE_N                     3

/* _PPM_PLATFORM_STATES.Accounting -> _PLATFORM_IDLE_ACCOUNTING.
   Accounting->State[i] is at +0x28 + i*0x400; the selection statistics block
   inside it is at +0x30, hence the ppm.c address +i*0x400+0x58. */
#define PPM_ACCOUNTING_OFF              0x00000030UL  /* QWORD pointer */
#define PPM_ACCOUNTING_STATE_OFF        0x00000028UL
#define PPM_ACCOUNTING_STRIDE           0x00000400UL
#define PPM_ACCOUNTING_SELSTATS_OFF     (PPM_ACCOUNTING_STATE_OFF + 0x00000030UL)
#define PPM_ACCOUNTING_BYTES            0x00000040UL

#define EXPECTED_BUILD                  26100UL
/* The tablet was independently reported as 26100.4349 (UBR 0x10FD); the
   original project doc named 4343 (0x10F7).  Both kernels have the same
   PPM/PDC layout (the PDB symbols were verified against live kd on the
   4349 kernel), so accept exactly these two UBRs.  Everything else is
   refused before the first kernel read. */
static const ULONG gAllowedUbr[] = { 4343UL, 4349UL };

#define SANE_STATE_COUNT_MIN            1UL
#define SANE_STATE_COUNT_MAX            8UL

/* 4096 records cover 34 h of sleep at one sleeptick per 30 s, far more than
   the required 1 h (120 records).  One hour of records is ~25 KB, so the
   96 KB text buffer drains it in a single write. */
#define RING_RECORDS                    4096UL
#define LOG_BUF_SIZE                    (96UL * 1024UL)
/* Text produced while sleep I/O is suppressed (diagnostics only; sample data
   is in the ring).  One sleep produces at most a couple of short lines; 2 KiB
   also fits the one-time "# read fail" lines for all round-5 fields. */
#define DEFER_BUF_SIZE                  2048UL
#define LOG_DEFAULT_LINES               64UL
#define LOG_MAX_LINES                   256UL
#define DEFAULT_INTERVAL_MS             500UL
#define MIN_INTERVAL_MS                 100UL
#define MAX_INTERVAL_MS                 60000UL

#define FLUSH_PERIOD_ON_100NS           (5LL * 10000000LL)
/* The periodic flush timer keeps running while the display is off, but the
   flush itself is a no-op then (no file-system I/O while asleep). */
#define FLUSH_PERIOD_OFF_100NS          (30LL * 10000000LL)
/* Sleep (display off) wait.  On a timeout the thread takes one read-only
   sample and logs a "sleeptick" record only if something changed, so this
   is also the worst-case latency of the sleep journal. */
#define DISPLAY_OFF_WAIT_100NS          (30LL * 10000000LL)
/* While the display state is unknown (callback missing or not yet fired)
   the screen may already be off; poll no faster than this. */
#define DISPLAY_UNKNOWN_WAIT_100NS      (5LL * 10000000LL)
#define POST_ON_SAMPLE_100NS            (2LL * 10000000LL)
/* r8e STEP3: after display-on the whole wake journal write is deferred until
   this deadline; one UnifiedFlush then drains records and Q= lines. */
#define WAKE_FLUSH_DELAY_100NS          (3LL * 10000000LL)

#define KERNEL_VA_MIN                   0xFFFF800000000000ULL

/* GUID_CONSOLE_DISPLAY_STATE from WDK wdm.h (the header only declares it
   extern for kernel builds, so define the local copy explicitly). */
static const GUID gDisplayStateGuid = {
    0x6fe69556, 0x704a, 0x47a0,
    { 0x8f, 0x24, 0xc2, 0x8d, 0x93, 0x6f, 0xda, 0x47 }
};

/* ------------------------------------------------------------------ */
/* types                                                               */
/* ------------------------------------------------------------------ */

/* Round-5 observations.  Fields that are absent/failed are simply not set in
   Fields; FormatRecord prints "na" for them and the failure is logged once. */
#define OBS_VB      0x00000001UL
#define OBS_SVB     0x00000002UL
#define OBS_PIDLE   0x00000004UL
#define OBS_EXP     0x00000008UL
#define OBS_MENU    0x00000010UL
#define OBS_ENT     0x00000020UL
#define OBS_ACCT    0x00000040UL
#define OBS_NEIGH   0x00000080UL
#define OBS_CPU     0x00000100UL

typedef struct _OBS {
    ULONG Fields;                  /* OBS_* bits for values read this cycle */
    ULONG Cpu;                     /* _KPRCB.Number of the PState CPU */
    ULONG MenuCount;               /* CoordinatedMenu.Count, raw */
    UCHAR Vb;                      /* nt!PpmIdleVetoBias */
    UCHAR Svb;                     /* PState+0x10 */
    UCHAR Pidle;                   /* PState+0x2CC */
    UCHAR Intr;                    /* PState+0x2CB (Interruptible) */
    UCHAR MenuN;                   /* entries captured, <= PPM_MENU_MAX */
    UCHAR AcctN;                   /* accounting blocks captured */
    UCHAR Reserved[2];
    ULONG64 Exp;                   /* PState+0x2B0, 100 ns units */
    UCHAR MenuValid[PPM_MENU_MAX];
    ULONG MenuState[PPM_MENU_MAX];
    UCHAR Acct[PPM_STATE_N][PPM_ACCOUNTING_BYTES];
} OBS, *POBS;

typedef struct _VALUES {
    ULONG Idx;
    ULONG Mask;
    ULONG StateCount;
    ULONG Ref[PPM_STATE_N];
    UCHAR Pdc;
    UCHAR Engaged;
    UCHAR Enabled;
    UCHAR Aoac;
    UCHAR ValidRefs;
    UCHAR Reserved[3];
    OBS O;
} VALUES, *PVALUES;

#define SRC_START   1
#define SRC_SAMPLE  2
#define SRC_DISPLAY 3
#define SRC_EPOCH   4
#define SRC_DISPLAY2 5
#define SRC_SLEEPTICK 6

/* Round 6: DiffValues() modes.  While the display is on,
   Constraints.ExpectedIdleDuration and the selection-accounting block change
   on almost every 500 ms sample, so they are not allowed to create records of
   their own (DIFF_STABLE).  Their current values are still copied into every
   record that is written for another reason.  A sleep tick is rare (one read
   per 30 s) and is the only thing journaled then, so it compares every field,
   accounting included (DIFF_ALL). */
#define DIFF_STABLE     0
#define DIFF_ALL        1

typedef struct _SAMPLE_REC {
    LARGE_INTEGER Time;
    LARGE_INTEGER Qpc;
    ULONG Idx;
    ULONG Mask;
    ULONG StateCount;
    ULONG Ref[PPM_STATE_N];
    UCHAR Pdc;
    UCHAR Engaged;
    UCHAR Enabled;
    UCHAR Aoac;
    UCHAR Src;
    UCHAR Valid;
    UCHAR Reserved[2];
    ULONG Aux;                 /* display state / low-power-epoch counter */
    OBS O;                     /* round-5 optional observations */
} SAMPLE_REC, *PSAMPLE_REC;

/* Optional round-5 fields.  A failure is latched in Ext->OptDisabled, so the
   field is never read again; Ext->OptFailNew makes the one-line diagnostic
   emitted exactly once, at a PASSIVE_LEVEL/display-safe point. */
#define OPT_IDX_VB       0
#define OPT_IDX_PSTATE   1
#define OPT_IDX_SVB      2
#define OPT_IDX_PIDLE    3
#define OPT_IDX_INTR     4
#define OPT_IDX_EXP      5
#define OPT_IDX_MENU     6
#define OPT_IDX_ENT      7
#define OPT_IDX_ACCT     8
#define OPT_IDX_STATIC   9
#define OPT_COUNT        10

typedef struct _PLAT_STATIC {
    ULONG Latency;
    ULONG BreakEven;
    UCHAR Platform;
    UCHAR Enabled;
    UCHAR Have;                /* bit 1 latency, 2 breakeven, 4 platform, 8 enabled */
} PLAT_STATIC;

/* r7: one buffered "Q=" diagnostic line.  Kept separate from SAMPLE_REC so no
   existing journal field changes. */
typedef struct _QLINE {
    LARGE_INTEGER Time;
    ULONG Len;
    char Text[QLINE_SIZE];
} QLINE, *PQLINE;

/* qcpep discovery/unavailable reason.  Values are stable for the Q= text. */
#define QREASON_NONE       0
#define QREASON_MISSING    1
#define QREASON_IMAGE      2
#define QREASON_CTX_RVA    3
#define QREASON_CTX_COUNT  4

typedef struct _EXT {
    PDEVICE_OBJECT Self;
    PDEVICE_OBJECT Lower;
    PDEVICE_OBJECT Pdo;

    HANDLE ParamsKey;
    ULONG IntervalMs;
    ULONG LogLines;
    ULONG SleepFlush;              /* Parameters\SleepFlush == 1: old on-disk sleep log */
    ULONG ParamGuard;              /* Parameters\Guard, read by Start, used in thread */

    PHYSICAL_MEMORY_RANGE RamRanges[32];
    ULONG RamRangeCount;

    ULONG64 NtBase;
    ULONG NtSize;
    ULONG NtTimeStamp;
    ULONG Build;
    ULONG Ubr;

    GUID EpochGuid;
    BOOLEAN HaveEpochGuid;

    BOOLEAN ImageOk;
    BOOLEAN GuardArmed;
    BOOLEAN FirstCycleOk;
    BOOLEAN Started;
    BOOLEAN Stopping;              /* Stop(): final flush allowed even with display off */
    volatile LONG StopInProgress;  /* 1 if Stop() is in progress */

    KEVENT StopEvent;
    KEVENT WakeEvent;
    PETHREAD Thread;

    SAMPLE_REC *Ring;
    ULONG64 WriteSeq;
    ULONG64 FlushedSeq;

    VALUES Prev;
    BOOLEAN HavePrev;

    ULONG OptDisabled;         /* 1 << OPT_IDX_* latched failures */
    ULONG OptLogged;           /* failures already written once */
    ULONG OptFailNew;          /* failures not yet written */
    ULONG64 OptAddr[OPT_COUNT];
    BOOLEAN StaticTried;
    UCHAR StaticN;
    PLAT_STATIC Static[PPM_STATE_N];

    char *LogBuf;
    ULONG LogBufSize;
    char DeferBuf[DEFER_BUF_SIZE];  /* text buffered while sleep I/O is suppressed */
    ULONG DeferLen;

    volatile LONG PendingDisplay;
    volatile LONG PendingEpoch;
    volatile LONG DisplayValue;
    volatile LONG EpochValue;
    volatile BOOLEAN DisplayKnown; /* at least one display callback seen */
    BOOLEAN PostOnPending;         /* need a +2 s sample after display on */
    LARGE_INTEGER PostOnAt;        /* absolute KeQuerySystemTime deadline */
    BOOLEAN SleepReadFailed;       /* sleeptick read failed: no reads this sleep */
    BOOLEAN WakeFlushPending;      /* display-on flush deferred to WakeFlushAt */
    LARGE_INTEGER WakeFlushAt;     /* absolute KeQuerySystemTime deadline */
    BOOLEAN UbrUnavailableLogged;  /* one-line "# ubr-unavailable" written */
    BOOLEAN DisplayCbFailed;       /* display callback registration failed */

    PVOID DisplayHandle;
    PVOID EpochHandle;

    /* r7: qcpep8250 observer state (read-only). */
    BOOLEAN QcpepTried;
    BOOLEAN QcpepFound;
    ULONG QcpepReason;             /* QREASON_* */
    ULONG64 QcpepBase;
    ULONG QcpepSize;
    ULONG QcpepTimeStamp;
    LARGE_INTEGER QcpepRetryAt;    /* absolute time of next discovery retry */
    LARGE_INTEGER QcpepLastLog;    /* last Q= sample time */
    QLINE *QRing;
    ULONG64 QWriteSeq;
    ULONG64 QFlushedSeq;

    LARGE_INTEGER LastFlush;
} EXT, *PEXT;

/* ------------------------------------------------------------------ */
/* tiny ASCII string builder (no CRT)                                  */
/* ------------------------------------------------------------------ */

typedef struct _SB {
    char *Buf;
    ULONG Cap;
    ULONG Len;
    BOOLEAN Ovf;
} SB, *PSB;

static VOID SbInit(PSB B, char *Buf, ULONG Cap)
{
    B->Buf = Buf;
    B->Cap = Cap;
    B->Len = 0;
    B->Ovf = FALSE;
    if (Cap) Buf[0] = 0;
}

static VOID SbCh(PSB B, char C)
{
    if (B->Len + 1 >= B->Cap) {
        B->Ovf = TRUE;
        return;
    }
    B->Buf[B->Len++] = C;
    B->Buf[B->Len] = 0;
}

static VOID SbStr(PSB B, const char *S)
{
    while (S && *S) SbCh(B, *S++);
}

static VOID SbU64(PSB B, ULONG64 V)
{
    char Tmp[24];
    ULONG N = 0;

    if (V == 0) {
        SbCh(B, '0');
        return;
    }
    while (V && N < sizeof(Tmp)) {
        Tmp[N++] = (char)('0' + (V % 10));
        V /= 10;
    }
    while (N) SbCh(B, Tmp[--N]);
}

static VOID SbS32(PSB B, LONG V)
{
    if (V < 0) {
        SbCh(B, '-');
        SbU64(B, (ULONG)(0UL - (ULONG)V));
    } else {
        SbU64(B, (ULONG)V);
    }
}

static VOID SbHex(PSB B, ULONG64 V, ULONG Digits)
{
    LONG i;

    for (i = (LONG)Digits - 1; i >= 0; --i) {
        ULONG D = (ULONG)((V >> ((ULONG)i * 4)) & 0xF);
        SbCh(B, (char)(D < 10 ? ('0' + D) : ('a' + D - 10)));
    }
}

static VOID SbPad(PSB B, ULONG V, ULONG Width)
{
    char Tmp[16];
    ULONG N = 0;

    do {
        Tmp[N++] = (char)('0' + (V % 10));
        V /= 10;
    } while (V && N < sizeof(Tmp));
    while (N < Width) Tmp[N++] = '0';
    while (N) SbCh(B, Tmp[--N]);
}

static VOID SbTime(PSB B, const LARGE_INTEGER *Time)
{
    TIME_FIELDS Tf;
    LARGE_INTEGER Li = *Time;

    RtlZeroMemory(&Tf, sizeof(Tf));
    RtlTimeToTimeFields(&Li, &Tf);
    SbPad(B, Tf.Year, 4);
    SbCh(B, '-');
    SbPad(B, Tf.Month, 2);
    SbCh(B, '-');
    SbPad(B, Tf.Day, 2);
    SbCh(B, 'T');
    SbPad(B, Tf.Hour, 2);
    SbCh(B, ':');
    SbPad(B, Tf.Minute, 2);
    SbCh(B, ':');
    SbPad(B, Tf.Second, 2);
    SbCh(B, '.');
    SbPad(B, Tf.Milliseconds, 3);
    SbCh(B, 'Z');
}

/* ------------------------------------------------------------------ */
/* registry helpers                                                    */
/* ------------------------------------------------------------------ */

static UNICODE_STRING gRegPath;

static NTSTATUS RegGetDword(HANDLE Key, PCWSTR Name, PULONG Out)
{
    UNICODE_STRING N;
    __declspec(align(8)) UCHAR Buf[sizeof(KEY_VALUE_PARTIAL_INFORMATION) +
                                      sizeof(ULONG) + 8];
    ULONG Len = 0;
    NTSTATUS St;
    PKEY_VALUE_PARTIAL_INFORMATION Kv;

    RtlInitUnicodeString(&N, Name);
    St = ZwQueryValueKey(Key, &N, KeyValuePartialInformation,
                         Buf, sizeof(Buf), &Len);
    if (!NT_SUCCESS(St)) return St;
    Kv = (PKEY_VALUE_PARTIAL_INFORMATION)Buf;
    if (Kv->Type != REG_DWORD || Kv->DataLength < sizeof(ULONG))
        return STATUS_OBJECT_TYPE_MISMATCH;
    RtlCopyMemory(Out, Kv->Data, sizeof(ULONG));
    return STATUS_SUCCESS;
}

static NTSTATUS RegSetDword(HANDLE Key, PCWSTR Name, ULONG Value)
{
    UNICODE_STRING N;

    RtlInitUnicodeString(&N, Name);
    return ZwSetValueKey(Key, &N, 0, REG_DWORD, &Value, sizeof(Value));
}

static BOOLEAN LogWrite(PEXT E, const char *Text, ULONG Len, BOOLEAN Flush);

/* One gate for every file-system write.  While the display is known to be
   off, journal data stays in memory; only Parameters\SleepFlush=1 (old
   behaviour) or the explicit final Stop flush bypass the gate. */
static BOOLEAN SleepIoSuppressed(PEXT E)
{
    if (E->SleepFlush) return FALSE;
    if (E->Stopping) return FALSE;
    return (BOOLEAN)(E->DisplayKnown && E->DisplayValue == 0);
}

/* Diagnostic text produced while sleep I/O is suppressed.  Sample data lives
   in the ring; this only keeps short "# ..." lines (e.g. a failed sleeptick
   read) so they reach the file on the next allowed flush. */
static VOID DeferAppend(PEXT E, const char *Text, ULONG Len)
{
    ULONG Room;
    BOOLEAN Truncated = FALSE;

    if (!Text || Len == 0) return;
    if (E->DeferLen >= DEFER_BUF_SIZE - 1) return;
    Room = DEFER_BUF_SIZE - 1 - E->DeferLen;
    if (Len > Room) {
        Len = Room;
        Truncated = TRUE;
    }
    RtlCopyMemory(E->DeferBuf + E->DeferLen, Text, Len);
    E->DeferLen += Len;
    /* If truncated, terminate the last line instead of gluing it to the
       next deferred line. */
    if (Truncated && Len && E->DeferBuf[E->DeferLen - 1] != '\n')
        E->DeferBuf[E->DeferLen - 1] = '\n';
    E->DeferBuf[E->DeferLen] = 0;
}

static VOID LogString(PEXT E, const char *Text)
{
    SB B;

    if (!E->LogBuf) return;
    SbInit(&B, E->LogBuf, E->LogBufSize);
    SbStr(&B, Text);
    SbCh(&B, '\n');
    if (B.Len) LogWrite(E, B.Buf, B.Len, TRUE);
}

/* Build "<gRegPath>\Parameters" in Caller's buffer. */
static NTSTATUS BuildParamsPath(PWSTR Buf, ULONG CapChars, PUNICODE_STRING Out)
{
    static const WCHAR Suffix[] = L"\\Parameters";
    ULONG Len, SuffixLen = (sizeof(Suffix) / sizeof(WCHAR)) - 1;

    if (!gRegPath.Buffer || !Out || !Buf) return STATUS_INVALID_PARAMETER;
    Len = gRegPath.Length / sizeof(WCHAR);
    if (Len + SuffixLen + 1 > CapChars) return STATUS_BUFFER_OVERFLOW;
    RtlCopyMemory(Buf, gRegPath.Buffer, gRegPath.Length);
    RtlCopyMemory(Buf + Len, Suffix, (SuffixLen + 1) * sizeof(WCHAR));
    Out->Buffer = Buf;
    Out->Length = (USHORT)((Len + SuffixLen) * sizeof(WCHAR));
    Out->MaximumLength = (USHORT)((Len + SuffixLen + 1) * sizeof(WCHAR));
    return STATUS_SUCCESS;
}

static NTSTATUS OpenParams(PEXT E, PULONG Guard, PULONG Interval, PULONG Lines,
                           PULONG SleepFlush)
{
    WCHAR PathBuf[512];
    UNICODE_STRING Path;
    OBJECT_ATTRIBUTES Oa;
    ULONG Disposition = 0;
    NTSTATUS St;
    ULONG V;

    *Guard = 1;                 /* fail-safe default: no reads */
    *Interval = DEFAULT_INTERVAL_MS;
    *Lines = LOG_DEFAULT_LINES;
    *SleepFlush = 0;            /* default: no I/O while the display is off */

    St = BuildParamsPath(PathBuf, 512, &Path);
    if (!NT_SUCCESS(St)) return St;
    InitializeObjectAttributes(&Oa, &Path,
                               OBJ_CASE_INSENSITIVE | OBJ_KERNEL_HANDLE,
                               NULL, NULL);
    St = ZwCreateKey(&E->ParamsKey, KEY_READ | KEY_WRITE, &Oa, 0, NULL,
                     REG_OPTION_NON_VOLATILE, &Disposition);
    if (!NT_SUCCESS(St)) {
        E->ParamsKey = NULL;
        return St;
    }

    if (NT_SUCCESS(RegGetDword(E->ParamsKey, L"Guard", &V))) *Guard = V;
    if (NT_SUCCESS(RegGetDword(E->ParamsKey, L"IntervalMs", &V))) *Interval = V;
    if (NT_SUCCESS(RegGetDword(E->ParamsKey, L"LogLines", &V))) *Lines = V;
    if (NT_SUCCESS(RegGetDword(E->ParamsKey, L"SleepFlush", &V))) *SleepFlush = V;

    if (*Interval < MIN_INTERVAL_MS || *Interval > MAX_INTERVAL_MS)
        *Interval = DEFAULT_INTERVAL_MS;
    if (*Lines < 1) *Lines = 1;
    if (*Lines > LOG_MAX_LINES) *Lines = LOG_MAX_LINES;
    return STATUS_SUCCESS;
}

static NTSTATUS ReadUbr(PULONG Ubr)
{
    UNICODE_STRING Path, Name;
    OBJECT_ATTRIBUTES Oa;
    HANDLE Key = NULL;
    NTSTATUS St;
    __declspec(align(8)) UCHAR Buf[sizeof(KEY_VALUE_PARTIAL_INFORMATION) +
                                      sizeof(ULONG) + 8];
    ULONG Len = 0;
    PKEY_VALUE_PARTIAL_INFORMATION Kv;

    RtlInitUnicodeString(&Path,
        L"\\Registry\\Machine\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion");
    InitializeObjectAttributes(&Oa, &Path,
                               OBJ_CASE_INSENSITIVE | OBJ_KERNEL_HANDLE,
                               NULL, NULL);
    St = ZwOpenKey(&Key, KEY_READ, &Oa);
    if (!NT_SUCCESS(St)) return St;
    RtlInitUnicodeString(&Name, L"UBR");
    St = ZwQueryValueKey(Key, &Name, KeyValuePartialInformation,
                         Buf, sizeof(Buf), &Len);
    ZwClose(Key);
    if (!NT_SUCCESS(St)) return St;
    Kv = (PKEY_VALUE_PARTIAL_INFORMATION)Buf;
    if (Kv->Type != REG_DWORD || Kv->DataLength < sizeof(ULONG))
        return STATUS_OBJECT_TYPE_MISMATCH;
    RtlCopyMemory(Ubr, Kv->Data, sizeof(ULONG));
    return STATUS_SUCCESS;
}

/* ------------------------------------------------------------------ */
/* safe reads                                                          */
/* ------------------------------------------------------------------ */

static BOOLEAN IsKernelVa(ULONG64 A)
{
    return A >= KERNEL_VA_MIN;
}

static BOOLEAN SafeRead8(ULONG64 A, PUCHAR Out)
{
    if (!IsKernelVa(A) || !MmIsAddressValid((PVOID)A)) return FALSE;
    __try {
        *Out = *(volatile UCHAR *)A;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return FALSE;
    }
    return TRUE;
}

static BOOLEAN SafeRead32(ULONG64 A, PULONG Out)
{
    if (A > 0xFFFFFFFFFFFFFFFBULL) return FALSE;
    if (!IsKernelVa(A)) return FALSE;
    if (!MmIsAddressValid((PVOID)A)) return FALSE;
    if (!MmIsAddressValid((PVOID)(A + 3))) return FALSE;
    __try {
        *Out = *(volatile ULONG *)A;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return FALSE;
    }
    return TRUE;
}

static BOOLEAN SafeRead64(ULONG64 A, PULONG64 Out)
{
    if (A > 0xFFFFFFFFFFFFFFF7ULL) return FALSE;
    if (!IsKernelVa(A)) return FALSE;
    if (!MmIsAddressValid((PVOID)A)) return FALSE;
    if (!MmIsAddressValid((PVOID)(A + 7))) return FALSE;
    __try {
        *Out = *(volatile ULONG64 *)A;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return FALSE;
    }
    return TRUE;
}

static BOOLEAN SafeReadBytes(ULONG64 A, PVOID Out, ULONG Len)
{
    ULONG i;
    PUCHAR D = (PUCHAR)Out;

    if (Len == 0) return TRUE;
    if (A > 0xFFFFFFFFFFFFFFFFULL - (Len - 1)) return FALSE;
    if (!IsKernelVa(A) || !IsKernelVa(A + Len - 1)) return FALSE;
    if (!MmIsAddressValid((PVOID)A) ||
        !MmIsAddressValid((PVOID)(A + Len - 1))) return FALSE;
    __try {
        for (i = 0; i < Len; i++) D[i] = *(volatile UCHAR *)(A + i);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return FALSE;
    }
    return TRUE;
}

/* ------------------------------------------------------------------ */
/* ntoskrnl base / image validation                                    */
/* ------------------------------------------------------------------ */

typedef struct _MODULE_ENTRY {
    HANDLE Section;
    PVOID MappedBase;
    PVOID ImageBase;
    ULONG ImageSize;
    ULONG Flags;
    USHORT LoadOrderIndex;
    USHORT InitOrderIndex;
    USHORT LoadCount;
    USHORT OffsetToFileName;
    UCHAR FullPathName[256];
} MODULE_ENTRY, *PMODULE_ENTRY;

typedef struct _MODULE_LIST {
    ULONG NumberOfModules;
    MODULE_ENTRY Modules[1];
} MODULE_LIST, *PMODULE_LIST;

C_ASSERT(sizeof(MODULE_ENTRY) == 0x128);

NTSYSAPI NTSTATUS NTAPI ZwQuerySystemInformation(
    ULONG SystemInformationClass,
    PVOID SystemInformation,
    ULONG SystemInformationLength,
    PULONG ReturnLength);

NTSYSAPI NTSTATUS NTAPI ZwWaitForSingleObject(
    HANDLE Handle,
    BOOLEAN Alertable,
    PLARGE_INTEGER Timeout);

/* Declared in ntifs.h; ntddk.h does not pull that header in.  The import is
   present in ntoskrnl.lib (verified with llvm-nm before the build). */
NTSYSAPI NTSTATUS NTAPI ZwFlushBuffersFile(
    HANDLE FileHandle,
    PIO_STATUS_BLOCK IoStatusBlock);

#define SYSTEM_MODULE_INFORMATION_CLASS 11UL

static BOOLEAN AsciiHasI(const char *S, const char *Needle)
{
    const char *A, *B;

    if (!S || !Needle || !*Needle) return FALSE;
    for (; *S; ++S) {
        A = S;
        B = Needle;
        while (*A && *B) {
            char Ca = *A, Cb = *B;
            if (Ca >= 'A' && Ca <= 'Z') Ca = (char)(Ca + 32);
            if (Cb >= 'A' && Cb <= 'Z') Cb = (char)(Cb + 32);
            if (Ca != Cb) break;
            ++A;
            ++B;
        }
        if (!*B) return TRUE;
    }
    return FALSE;
}

static NTSTATUS QueryModuleBase(const char *Needle, PULONG64 Base, PULONG Size)
{
    ULONG Cap = 64UL * 1024UL;
    ULONG Len = 0;
    NTSTATUS St;
    PVOID Buf;
    PMODULE_LIST List;
    ULONG I, MaxEntries;

    Buf = ExAllocatePool2(POOL_FLAG_NON_PAGED, Cap, ELISHNT_TAG);
    if (!Buf) return STATUS_INSUFFICIENT_RESOURCES;
    St = ZwQuerySystemInformation(SYSTEM_MODULE_INFORMATION_CLASS,
                                  Buf, Cap, &Len);
    if (St == STATUS_INFO_LENGTH_MISMATCH) {
        ExFreePoolWithTag(Buf, ELISHNT_TAG);
        if (Len < Cap) Len = Cap;
        Cap = Len + 0x2000;
        Buf = ExAllocatePool2(POOL_FLAG_NON_PAGED, Cap, ELISHNT_TAG);
        if (!Buf) return STATUS_INSUFFICIENT_RESOURCES;
        St = ZwQuerySystemInformation(SYSTEM_MODULE_INFORMATION_CLASS,
                                      Buf, Cap, &Len);
    }
    if (!NT_SUCCESS(St)) {
        ExFreePoolWithTag(Buf, ELISHNT_TAG);
        return St;
    }

    List = (PMODULE_LIST)Buf;
    if (List->NumberOfModules == 0) {
        ExFreePoolWithTag(Buf, ELISHNT_TAG);
        return STATUS_NOT_FOUND;
    }

    MaxEntries = 0;
    if (Cap > FIELD_OFFSET(MODULE_LIST, Modules)) {
        MaxEntries = (Cap - FIELD_OFFSET(MODULE_LIST, Modules)) /
                     sizeof(MODULE_ENTRY);
    }
    St = STATUS_NOT_FOUND;
    for (I = 0; I < List->NumberOfModules && I < MaxEntries; ++I) {
        PMODULE_ENTRY M = &List->Modules[I];
        char Name[257];

        RtlCopyMemory(Name, M->FullPathName, 256);
        Name[256] = 0;
        if (AsciiHasI(Name, Needle)) {
            *Base = (ULONG64)(ULONG_PTR)M->ImageBase;
            *Size = M->ImageSize;
            St = STATUS_SUCCESS;
            break;
        }
    }
    ExFreePoolWithTag(Buf, ELISHNT_TAG);
    return St;
}

static NTSTATUS QueryNtBase(PULONG64 Base, PULONG Size)
{
    return QueryModuleBase("ntoskrnl", Base, Size);
}

static ULONG64 ExportNtBase(VOID)
{
    UNICODE_STRING N;
    PVOID P;

    RtlInitUnicodeString(&N, L"PsInitialSystemProcess");
    P = MmGetSystemRoutineAddress(&N);
    if (!P) return 0;
    if ((ULONG64)(ULONG_PTR)P <= (ULONG64)RVA_PS_INITIAL_SYSTEM_PROCESS)
        return 0;
    return (ULONG64)(ULONG_PTR)P - (ULONG64)RVA_PS_INITIAL_SYSTEM_PROCESS;
}

static BOOLEAN ValidateImage(PVOID Base, PULONG Size, PULONG TimeStamp)
{
    __try {
        PIMAGE_DOS_HEADER Dos = (PIMAGE_DOS_HEADER)Base;
        PIMAGE_NT_HEADERS Nt;
        LONG Lfanew;
        ULONG Sz;

        if (!Base || !IsKernelVa((ULONG64)(ULONG_PTR)Base)) return FALSE;
        if (!MmIsAddressValid(Base)) return FALSE;
        if (Dos->e_magic != IMAGE_DOS_SIGNATURE) return FALSE;
        Lfanew = Dos->e_lfanew;
        if (Lfanew < 0 || Lfanew > 0x10000) return FALSE;
        Nt = (PIMAGE_NT_HEADERS)((PUCHAR)Base + Lfanew);
        if (!MmIsAddressValid(Nt)) return FALSE;
        if (!MmIsAddressValid((PUCHAR)Nt + sizeof(IMAGE_NT_HEADERS) - 1))
            return FALSE;
        if (Nt->Signature != IMAGE_NT_SIGNATURE) return FALSE;
        if (Nt->FileHeader.Machine != IMAGE_FILE_MACHINE_ARM64) return FALSE;
        if (Nt->OptionalHeader.Magic != IMAGE_NT_OPTIONAL_HDR64_MAGIC)
            return FALSE;
        Sz = Nt->OptionalHeader.SizeOfImage;
        if (Sz < 0x00100000UL || Sz > 0x10000000UL) return FALSE;
        *Size = Sz;
        *TimeStamp = Nt->FileHeader.TimeDateStamp;
        return TRUE;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return FALSE;
    }
}

static BOOLEAN RvaInImage(PVOID Base, ULONG Rva, ULONG Len)
{
    PIMAGE_NT_HEADERS Nt;
    PIMAGE_SECTION_HEADER Sec;
    ULONG I, Count;

    if (!Base || Len == 0) return FALSE;
    if (Rva > 0xFFFFFFFFUL - Len) return FALSE;
    __try {
        PIMAGE_DOS_HEADER Dos = (PIMAGE_DOS_HEADER)Base;
        if (!IsKernelVa((ULONG64)(ULONG_PTR)Base)) return FALSE;
        if (!MmIsAddressValid(Dos)) return FALSE;
        if (Dos->e_magic != IMAGE_DOS_SIGNATURE) return FALSE;
        Nt = (PIMAGE_NT_HEADERS)((PUCHAR)Base + Dos->e_lfanew);
        if (!MmIsAddressValid(Nt)) return FALSE;
        if (!MmIsAddressValid((PUCHAR)Nt + sizeof(IMAGE_NT_HEADERS) - 1))
            return FALSE;
        if (Nt->Signature != IMAGE_NT_SIGNATURE) return FALSE;
        Count = Nt->FileHeader.NumberOfSections;
        if (Count > 96) Count = 96;
        Sec = IMAGE_FIRST_SECTION(Nt);
        if (Count != 0) {
            if (!MmIsAddressValid(Sec)) return FALSE;
            if (!MmIsAddressValid((PUCHAR)Sec +
                                  Count * sizeof(IMAGE_SECTION_HEADER) - 1))
                return FALSE;
        }
        for (I = 0; I < Count; ++I) {
            ULONG Va = Sec[I].VirtualAddress;
            ULONG Span = Sec[I].Misc.VirtualSize;
            if (Span < Sec[I].SizeOfRawData) Span = Sec[I].SizeOfRawData;
            if (Span == 0) continue;
            if (Sec[I].Characteristics & IMAGE_SCN_MEM_DISCARDABLE) continue;
            if (Va > 0xFFFFFFFFUL - Span) continue;
            if (Rva >= Va && Rva + Len <= Va + Span) return TRUE;
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return FALSE;
    }
    return FALSE;
}

typedef struct _RVA_CHECK {
    ULONG Rva;
    ULONG Len;
    const char *Name;
} RVA_CHECK;

static const RVA_CHECK gRvaChecks[] = {
    { RVA_PPM_DRIPS_STATE_INDEX,      sizeof(ULONG),  "PpmDripsStateIndex" },
    { RVA_POP_DEEP_SLEEP_REASON_MASK, sizeof(ULONG),  "PopDeepSleepDisengageReasonMask" },
    { RVA_POP_PDC_IDLE_RESILIENCY,    sizeof(UCHAR),  "PopPdcIdleResiliency" },
    { RVA_POP_DEEP_SLEEP_IS_ENGAGED,  sizeof(UCHAR),  "PopDeepSleepIsEngaged" },
    { RVA_POP_DEEP_SLEEP_IS_ENABLED,  sizeof(UCHAR),  "PopDeepSleepIsEnabled" },
    { RVA_POP_PLATFORM_AOAC,          sizeof(UCHAR),  "PopPlatformAoAc" },
    { RVA_PPM_PLATFORM_STATES,        sizeof(ULONG64),"PpmPlatformStates" },
    { RVA_PPM_IDLE_VETO_BIAS,         sizeof(UCHAR),  "PpmIdleVetoBias" },
    /* PsInitialSystemProcess and GUID_LOW_POWER_EPOCH are optional
       (cross-check / optional callback); their own readers validate them. */
};

static BOOLEAN CheckRvas(PEXT E, PULONG BadRva, const char **BadName)
{
    ULONG I;

    for (I = 0; I < RTL_NUMBER_OF(gRvaChecks); ++I) {
        if (!RvaInImage((PVOID)E->NtBase, gRvaChecks[I].Rva,
                        gRvaChecks[I].Len)) {
            *BadRva = gRvaChecks[I].Rva;
            *BadName = gRvaChecks[I].Name;
            return FALSE;
        }
    }
    return TRUE;
}

/* ------------------------------------------------------------------ */
/* qcpep8250 read-only observer (r7)                                   */
/* ------------------------------------------------------------------ */
/* All reads below are observations only.  Nothing is written to qcpep,
   no lock is taken, no MMIO is touched, and every dereference is guarded by
   IsKernelVa + MmIsAddressValid + __try/__except through SafeRead*.  The
   observer is best-effort: a failed sub-read prints "na"/"raw:0x..." or an
   entire "Q=unavailable reason=..." line, and never fails the driver. */

static const char *QcpepReasonName(ULONG Reason)
{
    switch (Reason) {
    case QREASON_MISSING:   return "missing";
    case QREASON_IMAGE:     return "bad-image";
    case QREASON_CTX_RVA:   return "ctx-rva";
    case QREASON_CTX_COUNT: return "ctx-count";
    default:                return "none";
    }
}

/* Locate qcpep8250.sys once (and retry every 60 s while it is absent),
   validate its PE image and the context RVA range, then cache the base.
   Called at PASSIVE_LEVEL only.  On failure QcpepFound stays FALSE and
   QcpepReason explains why the Q= line says "unavailable". */
static VOID QcpepInit(PEXT E, BOOLEAN Force, const LARGE_INTEGER *Now)
{
    ULONG64 Base = 0;
    ULONG Size = 0, TimeStamp = 0;
    ULONG Count = 0;
    NTSTATUS St;

    if (E->QcpepFound) return;
    if (!Force && E->QcpepTried && E->QcpepRetryAt.QuadPart &&
        Now->QuadPart < E->QcpepRetryAt.QuadPart) {
        return;
    }
    E->QcpepTried = TRUE;
    E->QcpepRetryAt.QuadPart = Now->QuadPart + Q_RETRY_100NS;

    St = QueryModuleBase("qcpep", &Base, &Size);
    if (!NT_SUCCESS(St) || !Base) {
        E->QcpepReason = QREASON_MISSING;
        return;
    }
    if (!ValidateImage((PVOID)Base, &Size, &TimeStamp)) {
        E->QcpepReason = QREASON_IMAGE;
        return;
    }
    /* The complete context (through ctx+0x8F8+4) must be inside a mapped,
       non-discardable image section.  Shipped SizeOfImage is 0x240000 and
       .data covers 0x183000..0x1D5BE8, so 0x1C7780..0x1C8088 is covered. */
    if (!RvaInImage((PVOID)Base, QCPEP_CTX_RVA, QCPEP_CTX_BYTES)) {
        E->QcpepReason = QREASON_CTX_RVA;
        return;
    }
    if (!SafeRead32(Base + QCPEP_CTX_RVA + QCPEP_CTX_STATE_COUNT, &Count) ||
        Count > 64) {
        E->QcpepReason = QREASON_CTX_COUNT;
        return;
    }

    E->QcpepBase = Base;
    E->QcpepSize = Size;
    E->QcpepTimeStamp = TimeStamp;
    E->QcpepReason = QREASON_NONE;
    E->QcpepRetryAt.QuadPart = 0;
    E->QcpepFound = TRUE;
}

static const char* ClassifyKernelVa(PEXT E, ULONG64 Va)
{
    PHYSICAL_ADDRESS Pa;

    if (Va == 0 || !IsKernelVa(Va)) return "na";

    Pa = MmGetPhysicalAddress((PVOID)Va);
    if (Pa.QuadPart == 0 || E->RamRangeCount == 0) return "na";

    for (ULONG i = 0; i < E->RamRangeCount; ++i) {
        if (Pa.QuadPart >= E->RamRanges[i].BaseAddress.QuadPart &&
            Pa.QuadPart < E->RamRanges[i].BaseAddress.QuadPart + E->RamRanges[i].NumberOfBytes.QuadPart) {
            return "ram";
        }
    }
    return "mmio";
}

/* Print a callback pointer as an RVA when it points into the qcpep image,
   otherwise as the raw value (requirement: RVA inside the image, raw outside). */
static VOID SbQcpepPtr(PSB B, PEXT E, ULONG64 V)
{
    if (V == 0) {
        SbCh(B, '0');
        return;
    }
    if (E->QcpepBase && V >= E->QcpepBase &&
        V - E->QcpepBase < (ULONG64)E->QcpepSize) {
        SbStr(B, "0x");
        SbHex(B, V - E->QcpepBase, 8);
    } else {
        SbStr(B, "raw:0x");
        SbHex(B, V, 16);
    }
}

/* Build exactly one "Q=" line.  Returns the length (including '\n').
   Partial failures are rendered as na and counted in qbad; only an
   unreadable context/count turns the whole line into Q=unavailable. */
static ULONG QcpepBuildLine(PEXT E, const LARGE_INTEGER *Now,
                            char *Out, ULONG Cap)
{
    SB B;
    ULONG64 Ctx, Stats;
    ULONG Sc = 0, N, I, Bad = 0;

    SbInit(&B, Out, Cap);

    if (!E->QcpepFound) {
        SbStr(&B, "Q=unavailable reason=");
        SbStr(&B, QcpepReasonName(E->QcpepReason));
        SbStr(&B, " T=");
        SbTime(&B, Now);
        SbCh(&B, '\n');
        return B.Len;
    }

    Ctx = E->QcpepBase + QCPEP_CTX_RVA;
    if (!SafeRead32(Ctx + QCPEP_CTX_STATE_COUNT, &Sc) || Sc > 64) {
        SbStr(&B, "Q=unavailable reason=ctx-count T=");
        SbTime(&B, Now);
        SbCh(&B, '\n');
        return B.Len;
    }

    SbStr(&B, "Q=T=");
    SbTime(&B, Now);
    SbStr(&B, " qcpep=ok base=0x");
    SbHex(&B, E->QcpepBase, 16);
    SbStr(&B, " sz=0x");
    SbHex(&B, E->QcpepSize, 8);
    SbStr(&B, " ts=0x");
    SbHex(&B, E->QcpepTimeStamp, 8);
    SbStr(&B, " ctx=0x");
    SbHex(&B, Ctx, 16);
    SbStr(&B, " st=");
    SbU64(&B, Sc);

    /* 1) coordinated states -> mode table -> enter/exit/complete callbacks */
    N = Sc;
    if (N > QCPEP_MAX_STATES) N = QCPEP_MAX_STATES;
    for (I = 0; I < N; ++I) {
        ULONG64 StArr = 0, St = 0, ModesBase = 0, ModeEntry = 0;
        ULONG64 Table = 0, Mode;
        ULONG Mi = 0, Si = 0, Mc = 0, Ec = 0;
        BOOLEAN McOk, EcOk;
        ULONG64 En = 0, Ex = 0, Cm = 0;

        SbStr(&B, " s");
        SbU64(&B, I);
        SbCh(&B, '=');

        /* ctx+0x628 is a POINTER to the coordinated-state array
           (qcpep8250.c:44914 stores coordinatedModesArray there), not an
           inline array.  st = *(StArr + i*8). */
        if (!SafeRead64(Ctx + QCPEP_CTX_STATES, &StArr) ||
            !StArr || !IsKernelVa(StArr) || (StArr & 7) != 0 ||
            !MmIsAddressValid((PVOID)StArr) ||
            !SafeRead64(StArr + (ULONG64)I * 8, &St) ||
            !St || !IsKernelVa(St) || (St & 7) != 0 ||
            !MmIsAddressValid((PVOID)St) ||
            !SafeRead32(St + 0x10, &Mi) ||
            !SafeRead32(St + 0x14, &Si) ||
            Mi > 64 || Si > 64) {
            SbStr(&B, "na");
            ++Bad;
            continue;
        }
        /* 0x26A88 also bounds the mode-table index by [ctx+0x620]
           (qcpep8250.c:15460); use it when readable. */
        McOk = SafeRead32(Ctx + QCPEP_CTX_MODE_COUNT, &Mc);
        if (McOk && (Mc == 0 || Mc > 256 || Mi >= Mc)) {
            SbStr(&B, "na");
            ++Bad;
            continue;
        }
        /* mode entry = [ctx+0x618] + mi*0xC0; table = *(entry+0x28)
           (qcpep8250.c:45013-45015 has the same extra dereference). */
        if (!SafeRead64(Ctx + QCPEP_CTX_MODES, &ModesBase) ||
            !ModesBase || !IsKernelVa(ModesBase) ||
            (ModesBase & 7) != 0 ||
            !MmIsAddressValid((PVOID)ModesBase)) {
            SbStr(&B, "na");
            ++Bad;
            continue;
        }
        ModeEntry = ModesBase + (ULONG64)Mi * QCPEP_MODE_ENTRY;
        if (!IsKernelVa(ModeEntry) || !MmIsAddressValid((PVOID)ModeEntry)) {
            SbStr(&B, "na");
            ++Bad;
            continue;
        }
        /* The mode entry's own count at +0x20 bounds si
           (qcpep8250.c:15460-15463). */
        EcOk = SafeRead32(ModeEntry + 0x20, &Ec);
        if (EcOk && (Ec == 0 || Ec > 256 || Si >= Ec)) {
            SbStr(&B, "na");
            ++Bad;
            continue;
        }
        if (!SafeRead64(ModeEntry + QCPEP_MODE_TABLE_PTR, &Table) ||
            !Table || !IsKernelVa(Table) || (Table & 7) != 0 ||
            !MmIsAddressValid((PVOID)Table)) {
            SbStr(&B, "na");
            ++Bad;
            continue;
        }
        Mode = Table + (ULONG64)Si * QCPEP_MODE_STRIDE;
        if (!IsKernelVa(Mode) || !MmIsAddressValid((PVOID)Mode) ||
            !SafeRead64(Mode + QCPEP_MODE_ENTER, &En) ||
            !SafeRead64(Mode + QCPEP_MODE_EXIT, &Ex) ||
            !SafeRead64(Mode + QCPEP_MODE_COMPLETE, &Cm)) {
            SbStr(&B, "na");
            ++Bad;
            continue;
        }
        SbStr(&B, "mi=");
        SbU64(&B, Mi);
        SbStr(&B, ",si=");
        SbU64(&B, Si);
        SbStr(&B, ",en=");
        SbQcpepPtr(&B, E, En);
        SbStr(&B, ",ex=");
        SbQcpepPtr(&B, E, Ex);
        SbStr(&B, ",cm=");
        SbQcpepPtr(&B, E, Cm);
    }

    /* 2) sleep-AMC set count and the first 3 0x28-byte descriptors */
    {
        ULONG Sn = 0;
        ULONG64 SleepArr = 0;
        BOOLEAN ArrOk;

        /* ctx+0xA0 is a POINTER to the sleep-set array
           (qcpep8250.c:18687-18702 dereferences it before adding i*0x158). */
        /* r7 fix (independent check 2026-11-07): the +0x98/+0xA0 fields belong
           to the object returned by FUN_140035338 = &DAT_1401c8ad0
           (qcpep8250.c:19921, used by 0x30B10), NOT to ctx 0x1C7780. */
        ArrOk = RvaInImage((PVOID)E->QcpepBase, QCPEP_SOBJ_RVA, QCPEP_SOBJ_BYTES) &&
                SafeRead64(E->QcpepBase + QCPEP_SOBJ_RVA + QCPEP_SOBJ_SLEEP_ARRAY, &SleepArr) &&
                SleepArr && IsKernelVa(SleepArr) && (SleepArr & 7) == 0 &&
                MmIsAddressValid((PVOID)SleepArr);
        if (!RvaInImage((PVOID)E->QcpepBase, QCPEP_SOBJ_RVA, QCPEP_SOBJ_BYTES) ||
            !SafeRead32(E->QcpepBase + QCPEP_SOBJ_RVA + QCPEP_SOBJ_SLEEP_COUNT, &Sn)) {
            SbStr(&B, " sl=na");
            ++Bad;
        } else {
            SbStr(&B, " sl=");
            SbU64(&B, Sn);
            N = Sn;
            if (N > QCPEP_MAX_SLEEPS) N = QCPEP_MAX_SLEEPS;
            for (I = 0; I < N; ++I) {
                ULONG64 P = 0;

                SbStr(&B, " a");
                SbU64(&B, I);
                SbCh(&B, '=');
                if (!ArrOk ||
                    !SafeRead64(SleepArr +
                                    (ULONG64)I * QCPEP_SLEEP_STRIDE +
                                    QCPEP_SLEEP_DESC_OFF, &P) ||
                    !P || !IsKernelVa(P)) {
                    SbStr(&B, "p:0000000000000000,c:na");
                    ++Bad;
                    continue;
                }
                SbStr(&B, "p:");
                SbHex(&B, P, 16);
                SbCh(&B, ',');
                SbStr(&B, "c:");
                SbStr(&B, ClassifyKernelVa(E, P));
            }
        }
    }

    /* 3) per-CPU statistics ring: total, hash of record mode values, #mode==1 */
    if (!SafeRead64(Ctx + QCPEP_CTX_STAT_PTR, &Stats) ||
        !Stats || !IsKernelVa(Stats) || (Stats & 7) != 0 ||
        !MmIsAddressValid((PVOID)Stats)) {
        SbStr(&B, " cp=na");
        ++Bad;
    } else {
        ULONG Cpus = 0;

        if (!SafeRead32(Ctx + QCPEP_CTX_STAT_CPUS, &Cpus)) {
            SbStr(&B, " cp=na");
            ++Bad;
        } else {
            if (Cpus > QCPEP_MAX_CPUS) Cpus = QCPEP_MAX_CPUS;
            SbStr(&B, " cpus=");
            SbU64(&B, Cpus);
            for (I = 0; I < Cpus; ++I) {
                ULONG64 Ent = Stats + (ULONG64)I * QCPEP_STAT_STRIDE;
                ULONG64 Rec = 0;
                ULONG Cap = 0, Head = 0, Total = 0, J;
                ULONG Hash = 2166136261UL, N1 = 0;
                BOOLEAN Fail = FALSE;

                if (!IsKernelVa(Ent) || !MmIsAddressValid((PVOID)Ent) ||
                    !SafeRead64(Ent + QCPEP_STAT_REC_PTR, &Rec) ||
                    !SafeRead32(Ent + QCPEP_STAT_REC_CAP, &Cap) ||
                    !SafeRead32(Ent + QCPEP_STAT_REC_HEAD, &Head) ||
                    !SafeRead32(Ent + QCPEP_STAT_REC_TOTAL, &Total) ||
                    !Rec || !IsKernelVa(Rec) || Cap == 0) {
                    Fail = TRUE;
                }
                if (!Fail) {
                    if (Cap > QCPEP_MAX_SCAN_RECORDS)
                        Cap = QCPEP_MAX_SCAN_RECORDS;
                    for (J = 0; J < Cap; ++J) {
                        ULONG M = 0;

                        if (!SafeRead32(Rec + (ULONG64)J * QCPEP_STAT_REC_STRIDE +
                                            QCPEP_STAT_REC_MODE, &M)) {
                            Fail = TRUE;
                            break;
                        }
                        Hash = (Hash ^ M) * 16777619UL;
                        if (M == 1) ++N1;
                    }
                }
                SbStr(&B, " c");
                SbU64(&B, I);
                SbCh(&B, '=');
                if (Fail) {
                    SbStr(&B, "na");
                    ++Bad;
                } else {
                    /* total:hash:n1:scanned(cap), head is shown for context */
                    SbU64(&B, Total);
                    SbCh(&B, ':');
                    SbHex(&B, Hash, 8);
                    SbCh(&B, ':');
                    SbU64(&B, N1);
                    SbCh(&B, ':');
                    SbU64(&B, Cap);
                    SbCh(&B, ':');
                    SbU64(&B, Head);
                }
            }

            ULONG CpusWithTotal = 0;
            for (I = 0; I < Cpus; ++I) {
                ULONG64 Ent = Stats + (ULONG64)I * QCPEP_STAT_STRIDE;
                ULONG Total = 0;
                if (SafeRead32(Ent + QCPEP_STAT_REC_TOTAL, &Total) && Total > 0) {
                    CpusWithTotal++;
                    SbStr(&B, " rr");
                    SbU64(&B, I);
                    SbCh(&B, '=');
                    ULONG64 Rec = 0;
                    if (!SafeRead64(Ent + QCPEP_STAT_REC_PTR, &Rec)) {
                        SbStr(&B, "na");
                    } else {
                        const char *Cls = ClassifyKernelVa(E, Rec);
                        if (!Cls || Cls[0] != 'r' || Cls[1] != 'a' || Cls[2] != 'm' || Cls[3] != 0) {
                            SbStr(&B, "skip");
                        } else if (CpusWithTotal > 4) {
                            SbStr(&B, "skip");
                        } else {
                            ULONG Cap = 0, Head = 0;
                            if (SafeRead32(Ent + QCPEP_STAT_REC_CAP, &Cap) &&
                                SafeRead32(Ent + QCPEP_STAT_REC_HEAD, &Head) &&
                                Rec && IsKernelVa(Rec) && Cap >= 4 && Cap <= QCPEP_MAX_SCAN_RECORDS && Head < Cap) {
                                ULONG NumToRead = (Total < 4) ? Total : 4;
                                for (ULONG RIdx = 0; RIdx < NumToRead; ++RIdx) {
                                    ULONG Idx = (Head >= (RIdx + 1)) ? (Head - (RIdx + 1)) : (Cap - ((RIdx + 1) - Head));
                                    if (Idx >= Cap) {
                                        SbStr(&B, "na");
                                        continue;
                                    }
                                    ULONG64 A = Rec + (ULONG64)Idx * QCPEP_STAT_REC_STRIDE;
                                    ULONG64 Q0 = 0, Q1 = 0, Q2 = 0;
                                    if (RIdx > 0) SbCh(&B, ',');
                                    if (SafeRead64(A, &Q0) && SafeRead64(A + 8, &Q1) && SafeRead64(A + 16, &Q2)) {
                                        SbHex(&B, Q0, 16);
                                        SbCh(&B, ',');
                                        SbHex(&B, Q1, 16);
                                        SbCh(&B, ',');
                                        SbHex(&B, Q2, 16);
                                    } else {
                                        SbStr(&B, "na");
                                    }
                                }
                            } else {
                                SbStr(&B, "na");
                            }
                        }
                    }
                }
            }
        }
    }

    if (Bad) {
        SbStr(&B, " qbad=");
        SbU64(&B, Bad);
    }
    SbCh(&B, '\n');

    if (B.Ovf && B.Cap > 16) {
        B.Buf[B.Cap - 3] = '~';
        B.Buf[B.Cap - 2] = '\n';
        B.Buf[B.Cap - 1] = 0;
        B.Len = B.Cap - 2;
    }
    return B.Len;
}

/* Store one Q= line in the separate in-memory ring.  With no ring, write it
   directly only when file I/O is currently allowed. */
static VOID QAppend(PEXT E, const char *Text, ULONG Len,
                    const LARGE_INTEGER *Now)
{
    QLINE *L;
    ULONG64 Seq;

    if (!Text || Len == 0) return;
    if (!E->QRing) {
        if (!SleepIoSuppressed(E)) LogWrite(E, Text, Len, TRUE);
        return;
    }
    Seq = ++E->QWriteSeq;
    L = &E->QRing[(Seq - 1) % QLINE_RECORDS];
    if (Len >= QLINE_SIZE) Len = QLINE_SIZE - 1;
    L->Time = *Now;
    L->Len = Len;
    RtlCopyMemory(L->Text, Text, Len);
    L->Text[Len] = 0;
}

/* Drain buffered Q= lines.  Honours the same no-I/O-while-display-off gate as
   the sample ring; DrainAll is used on display-on and Stop. */
static VOID QFlush(PEXT E, BOOLEAN DrainAll)
{
    SB B;
    ULONG64 First, Lost, S, LastGood;

    if (!E->QRing || !E->LogBuf) return;
    if (E->WakeFlushPending && !E->Stopping) return;
    if (SleepIoSuppressed(E)) return;

    for (;;) {
        if (E->QWriteSeq == E->QFlushedSeq) return;

        First = E->QFlushedSeq + 1;
        Lost = 0;
        if (E->QWriteSeq - First + 1 > QLINE_RECORDS) {
            ULONG64 NewFirst = E->QWriteSeq - QLINE_RECORDS + 1;
            Lost = NewFirst - First;
            First = NewFirst;
        }

        SbInit(&B, E->LogBuf, E->LogBufSize);
        if (Lost) {
            SbStr(&B, "# q ring overflow: dropped ");
            SbU64(&B, Lost);
            SbStr(&B, " oldest Q lines\n");
        }
        LastGood = First - 1;
        for (S = First; S <= E->QWriteSeq; ++S) {
            PQLINE L = &E->QRing[(S - 1) % QLINE_RECORDS];

            if (B.Len + L->Len + 1 >= B.Cap) break;
            RtlCopyMemory(B.Buf + B.Len, L->Text, L->Len);
            B.Len += L->Len;
            B.Buf[B.Len] = 0;
            LastGood = S;
        }
        if (LastGood < First) return;
        /* DrainAll (display-on/Stop) forces a cache flush; the ordinary 5 s
           Q line relies on FILE_WRITE_THROUGH like the periodic sample flush. */
        if (!B.Len || !LogWrite(E, B.Buf, B.Len, DrainAll)) return;
        E->QFlushedSeq = LastGood;
        if (!DrainAll) return;
    }
}

/* Cadence gate: at most one Q= sample per 5 s.  The thread only runs this at
   the display-off sleep tick (30 s) while the panel is off, so the sleep
   journal is not disturbed; the lines are buffered and drained on wake. */
static VOID QcpepTick(PEXT E, const LARGE_INTEGER *Now, BOOLEAN Force)
{
    char Line[QLINE_SIZE];
    ULONG Len;

    if (!Force && E->QcpepLastLog.QuadPart != 0 &&
        Now->QuadPart - E->QcpepLastLog.QuadPart < Q_CADENCE_100NS) {
        return;
    }
    /* Do not run a module-list query while the panel is off: if the driver was
       missing at Start, the already-cached reason is reported and discovery is
       retried after wake.  Found drivers need no query at all. */
    if (!(E->QcpepTried && !E->QcpepFound &&
          E->DisplayKnown && E->DisplayValue == 0)) {
        QcpepInit(E, FALSE, Now);
    }
    E->QcpepLastLog = *Now;
    Len = QcpepBuildLine(E, Now, Line, sizeof(Line));
    if (Len == 0) return;
    QAppend(E, Line, Len, Now);
    QFlush(E, FALSE);
}

/* ------------------------------------------------------------------ */
/* value sampling                                                      */
/* ------------------------------------------------------------------ */

static const char * const gOptNames[OPT_COUNT] = {
    "PpmIdleVetoBias",          /* OPT_IDX_VB */
    "PState",                   /* OPT_IDX_PSTATE (prcb/PowerState.IdleStates) */
    "StrictVetoBias",           /* OPT_IDX_SVB */
    "PlatformIdle",             /* OPT_IDX_PIDLE */
    "Interruptible",            /* OPT_IDX_INTR */
    "ExpectedIdleDuration",     /* OPT_IDX_EXP */
    "CoordinatedMenu.Count",    /* OPT_IDX_MENU */
    "CoordinatedMenu.Entries",  /* OPT_IDX_ENT */
    "SelectionAccounting",      /* OPT_IDX_ACCT */
    "PlatformStatics"           /* OPT_IDX_STATIC */
};

static VOID OptFail(PEXT E, ULONG Idx, ULONG64 Addr)
{
    ULONG Bit;

    if (Idx >= OPT_COUNT) return;
    Bit = 1UL << Idx;
    if (E->OptDisabled & Bit) return;
    E->OptDisabled |= Bit;
    E->OptAddr[Idx] = Addr;
    E->OptFailNew |= Bit;
}

#define FAIL_IDX      1
#define FAIL_MASK     2
#define FAIL_PDC      3
#define FAIL_ENGAGED  4
#define FAIL_ENABLED  5
#define FAIL_AOAC     6
#define FAIL_STATES   7
#define FAIL_COUNT    8
#define FAIL_SANITY   9
#define FAIL_REF_BASE 100

/* Per-CPU _PPM_IDLE_STATES: *(prcb+0x1400) is
   _PROCESSOR_POWER_STATE.IdleStates.  "prcb" is KPCR+0x980, the address of
   the embedded _KPRCB (not a pointer fetched from PCR+0x980).  IRQL is raised
   to DISPATCH_LEVEL for the PRCB/PState/field reads so the thread cannot
   migrate between them; all reads are short and no blocking call is made at
   raised IRQL.  Diagnostics are only latched here and written later by
   LogOptFails() at PASSIVE_LEVEL. */
static BOOLEAN ReadPState(PEXT E, PVALUES V, PULONG64 PStateOut)
{
    KIRQL OldIrql, SavedIrql;
    BOOLEAN Raised = FALSE;
    ULONG64 Pcr = 0, Prcb = 0, PState = 0;
    BOOLEAN PtrOk = FALSE;
    UCHAR Svb = 0, Pidle = 0, Intr = 0;
    ULONG Cpu = 0, Count = 0;
    ULONG64 Exp = 0;
    BOOLEAN SvbOk = FALSE, PidleOk = FALSE, IntrOk = FALSE;
    BOOLEAN ExpOk = FALSE, CountOk = FALSE, CpuOk = FALSE;
    ULONG Bit;

    *PStateOut = 0;
    if (E->OptDisabled & (1UL << OPT_IDX_PSTATE)) return FALSE;

    OldIrql = KeGetCurrentIrql();
    if (OldIrql < DISPATCH_LEVEL) {
        KeRaiseIrql(DISPATCH_LEVEL, &SavedIrql);
        Raised = TRUE;
    }

    Pcr = (ULONG64)(ULONG_PTR)KeGetPcr();
    if (Pcr && IsKernelVa(Pcr) && (Pcr & 7) == 0) {
        /* _KPCR.Prcb (+0x980) is an embedded _KPRCB, not a pointer, so the
           PRCB address is KPCR+0x980 itself; do NOT dereference PCR+0x980.
           kd's @$prcb yields this same address. */
        Prcb = Pcr + KPCR_PRCB_OFF;
        if (IsKernelVa(Prcb) && (Prcb & 7) == 0 &&
            MmIsAddressValid((PVOID)Prcb) &&
            SafeRead64(Prcb + PRCB_POWER_STATE_OFF, &PState) &&
            PState && IsKernelVa(PState) && (PState & 7) == 0 &&
            MmIsAddressValid((PVOID)PState)) {
            PtrOk = TRUE;
            *PStateOut = PState;

            CpuOk = SafeRead32(Prcb + PRCB_NUMBER_OFF, &Cpu);

            if (!(E->OptDisabled & (1UL << OPT_IDX_SVB))) {
                SvbOk = SafeRead8(PState + PPM_IDLE_STRICT_VETO_BIAS_OFF, &Svb);
            }
            if (!(E->OptDisabled & (1UL << OPT_IDX_PIDLE))) {
                PidleOk = SafeRead8(PState + PPM_IDLE_PLATFORM_IDLE_OFF, &Pidle);
            }
            if (!(E->OptDisabled & (1UL << OPT_IDX_INTR))) {
                IntrOk = SafeRead8(PState + PPM_IDLE_INTERRUPTIBLE_OFF, &Intr);
            }
            if (!(E->OptDisabled & (1UL << OPT_IDX_EXP))) {
                ExpOk = SafeRead64(PState + PPM_IDLE_EXPECTED_IDLE_OFF, &Exp);
            }
            if (!(E->OptDisabled & (1UL << OPT_IDX_MENU))) {
                CountOk = SafeRead32(PState + PPM_IDLE_MENU_OFF, &Count);
            }
        }
    }
    if (Raised) KeLowerIrql(SavedIrql);

    if (!PtrOk) {
        OptFail(E, OPT_IDX_PSTATE, Prcb ? (Prcb + PRCB_POWER_STATE_OFF) : 0);
        return FALSE;
    }

    if (CpuOk) {
        V->O.Cpu = Cpu;
        V->O.Fields |= OBS_CPU;
    }
    if (SvbOk) {
        V->O.Svb = Svb;
        V->O.Fields |= OBS_SVB;
    } else {
        Bit = 1UL << OPT_IDX_SVB;
        if (!(E->OptDisabled & Bit))
            OptFail(E, OPT_IDX_SVB, PState + PPM_IDLE_STRICT_VETO_BIAS_OFF);
    }
    if (PidleOk) {
        V->O.Pidle = Pidle;
        V->O.Fields |= OBS_PIDLE;
    } else {
        Bit = 1UL << OPT_IDX_PIDLE;
        if (!(E->OptDisabled & Bit))
            OptFail(E, OPT_IDX_PIDLE, PState + PPM_IDLE_PLATFORM_IDLE_OFF);
    }
    if (IntrOk) {
        V->O.Intr = Intr;
        V->O.Fields |= OBS_NEIGH;
    } else {
        Bit = 1UL << OPT_IDX_INTR;
        if (!(E->OptDisabled & Bit))
            OptFail(E, OPT_IDX_INTR, PState + PPM_IDLE_INTERRUPTIBLE_OFF);
    }
    if (ExpOk) {
        V->O.Exp = Exp;
        V->O.Fields |= OBS_EXP;
    } else {
        Bit = 1UL << OPT_IDX_EXP;
        if (!(E->OptDisabled & Bit))
            OptFail(E, OPT_IDX_EXP, PState + PPM_IDLE_EXPECTED_IDLE_OFF);
    }
    if (CountOk) {
        V->O.MenuCount = Count;
        V->O.Fields |= OBS_MENU;
    } else {
        Bit = 1UL << OPT_IDX_MENU;
        if (!(E->OptDisabled & Bit))
            OptFail(E, OPT_IDX_MENU, PState + PPM_IDLE_MENU_OFF);
    }
    return TRUE;
}

static VOID ReadMenu(PEXT E, PVALUES V, ULONG64 PState)
{
    ULONG Count = 0, N, I;
    ULONG64 Entries = 0;
    UCHAR Valid;
    ULONG State;

    if (V->O.Fields & OBS_MENU) {
        Count = V->O.MenuCount;
    } else {
        if (E->OptDisabled & (1UL << OPT_IDX_MENU)) return;
        if (!SafeRead32(PState + PPM_IDLE_MENU_OFF, &Count)) {
            OptFail(E, OPT_IDX_MENU, PState + PPM_IDLE_MENU_OFF);
            return;
        }
        V->O.MenuCount = Count;
        V->O.Fields |= OBS_MENU;
    }

    if (E->OptDisabled & (1UL << OPT_IDX_ENT)) return;
    N = Count;
    if (N > PPM_MENU_MAX) N = PPM_MENU_MAX;
    if (N == 0) {
        V->O.MenuN = 0;
        V->O.Fields |= OBS_ENT;
        return;
    }
    if (!SafeRead64(PState + PPM_IDLE_MENU_ENTRIES_OFF, &Entries) ||
        !Entries || !IsKernelVa(Entries) || (Entries & 7) != 0) {
        OptFail(E, OPT_IDX_ENT, PState + PPM_IDLE_MENU_ENTRIES_OFF);
        return;
    }
    for (I = 0; I < N; ++I) {
        ULONG64 A = Entries + (ULONG64)I * PPM_MENU_ENTRY_STRIDE;

        if (!SafeRead8(A + 1, &Valid) || !SafeRead32(A + 4, &State)) {
            V->O.MenuN = 0;
            OptFail(E, OPT_IDX_ENT, A);
            return;
        }
        V->O.MenuValid[I] = (UCHAR)(Valid ? 1 : 0);
        V->O.MenuState[I] = State;
    }
    V->O.MenuN = (UCHAR)N;
    V->O.Fields |= OBS_ENT;
}

static VOID ReadAccounting(PEXT E, PVALUES V, ULONG64 P)
{
    ULONG64 Acct = 0, A;
    ULONG N, I;

    if (E->OptDisabled & (1UL << OPT_IDX_ACCT)) return;
    if (!SafeRead64(P + PPM_ACCOUNTING_OFF, &Acct) ||
        !Acct || !IsKernelVa(Acct) || (Acct & 7) != 0) {
        OptFail(E, OPT_IDX_ACCT, P + PPM_ACCOUNTING_OFF);
        return;
    }
    N = V->StateCount;
    if (N > PPM_STATE_N) N = PPM_STATE_N;
    for (I = 0; I < N; ++I) {
        A = Acct + (ULONG64)I * PPM_ACCOUNTING_STRIDE +
            PPM_ACCOUNTING_SELSTATS_OFF;
        if (!SafeReadBytes(A, V->O.Acct[I], PPM_ACCOUNTING_BYTES)) {
            RtlZeroMemory(V->O.Acct, sizeof(V->O.Acct));
            OptFail(E, OPT_IDX_ACCT, A);
            return;
        }
    }
    V->O.AcctN = (UCHAR)N;
    V->O.Fields |= OBS_ACCT;
}

static VOID ReadOptionals(PEXT E, PVALUES V, ULONG64 P)
{
    ULONG64 PState = 0;

    if (!(E->OptDisabled & (1UL << OPT_IDX_VB))) {
        if (SafeRead8(E->NtBase + RVA_PPM_IDLE_VETO_BIAS, &V->O.Vb)) {
            V->O.Fields |= OBS_VB;
        } else {
            OptFail(E, OPT_IDX_VB, E->NtBase + RVA_PPM_IDLE_VETO_BIAS);
        }
    }
    if (ReadPState(E, V, &PState)) ReadMenu(E, V, PState);
    ReadAccounting(E, V, P);
}

static BOOLEAN ReadValues(PEXT E, PVALUES V, PULONG FailId, PULONG64 FailAddr)
{
    ULONG64 Base = E->NtBase;
    ULONG64 P = 0;
    ULONG I;

    RtlZeroMemory(V, sizeof(*V));
    *FailId = 0;
    *FailAddr = 0;

    if (!E->ImageOk || !E->NtBase) return FALSE;

    /* UBR-independent sanity gate, deliberately first: verify the PPM pointer
       and StateCount before any other target is trusted. */
    if (!SafeRead64(Base + RVA_PPM_PLATFORM_STATES, &P)) {
        *FailId = FAIL_STATES; *FailAddr = Base + RVA_PPM_PLATFORM_STATES;
        return FALSE;
    }
    /* Pointer must be canonical, aligned, mapped; implausible -> sanity fail. */
    if (!IsKernelVa(P) || (P & 7) != 0 || !MmIsAddressValid((PVOID)P)) {
        *FailId = FAIL_SANITY; *FailAddr = P;
        return FALSE;
    }
    if (!SafeRead32(P, &V->StateCount)) {
        *FailId = FAIL_COUNT; *FailAddr = P;
        return FALSE;
    }
    /* Plausibility of the pointed-to structure itself.  A wrong-but-valid
       pointer (e.g. a different kernel build) is far more likely to produce
       a count outside 1..8 than a valid one.  On failure: "sanity fail",
       nothing else is read and observation does not continue. */
    if (V->StateCount < SANE_STATE_COUNT_MIN ||
        V->StateCount > SANE_STATE_COUNT_MAX) {
        *FailId = FAIL_SANITY; *FailAddr = P;
        return FALSE;
    }

    if (!SafeRead32(Base + RVA_PPM_DRIPS_STATE_INDEX, &V->Idx)) {
        *FailId = FAIL_IDX; *FailAddr = Base + RVA_PPM_DRIPS_STATE_INDEX;
        return FALSE;
    }
    if (!SafeRead32(Base + RVA_POP_DEEP_SLEEP_REASON_MASK, &V->Mask)) {
        *FailId = FAIL_MASK; *FailAddr = Base + RVA_POP_DEEP_SLEEP_REASON_MASK;
        return FALSE;
    }
    if (!SafeRead8(Base + RVA_POP_PDC_IDLE_RESILIENCY, &V->Pdc)) {
        *FailId = FAIL_PDC; *FailAddr = Base + RVA_POP_PDC_IDLE_RESILIENCY;
        return FALSE;
    }
    if (!SafeRead8(Base + RVA_POP_DEEP_SLEEP_IS_ENGAGED, &V->Engaged)) {
        *FailId = FAIL_ENGAGED; *FailAddr = Base + RVA_POP_DEEP_SLEEP_IS_ENGAGED;
        return FALSE;
    }
    if (!SafeRead8(Base + RVA_POP_DEEP_SLEEP_IS_ENABLED, &V->Enabled)) {
        *FailId = FAIL_ENABLED; *FailAddr = Base + RVA_POP_DEEP_SLEEP_IS_ENABLED;
        return FALSE;
    }
    if (!SafeRead8(Base + RVA_POP_PLATFORM_AOAC, &V->Aoac)) {
        *FailId = FAIL_AOAC; *FailAddr = Base + RVA_POP_PLATFORM_AOAC;
        return FALSE;
    }

    for (I = 0; I < PPM_STATE_N; ++I) {
        ULONG64 A;
        if (I >= V->StateCount) continue;
        A = P + PPM_STATE_ARRAY_OFF + (ULONG64)I * PPM_STATE_STRIDE +
            PPM_STATE_REFCOUNT_OFF;
        if (A < P) {
            *FailId = FAIL_REF_BASE + I; *FailAddr = A;
            return FALSE;
        }
        if (!SafeRead32(A, &V->Ref[I])) {
            *FailId = FAIL_REF_BASE + I; *FailAddr = A;
            return FALSE;
        }
        V->ValidRefs |= (UCHAR)(1U << I);
    }

    /* Round 5: best-effort, read-only extras.  A failure here is latched and
       never makes ReadValues() fail; the established mandatory contract is
       unchanged. */
    ReadOptionals(E, V, P);
    return TRUE;
}

/* Compare two samples.  CompareVolatile selects whether the live counters
   ExpectedIdleDuration and the accounting block take part.  They always do
   for a sleep tick (DIFF_ALL); for an ordinary display-on sample
   (DIFF_STABLE) they do not, because they move on almost every 500 ms tick.
   AcctN stays compared in both modes: it only changes when a block read
   fails, which is a real event. */
static ULONG DiffValues(const VALUES *A, const VALUES *B, BOOLEAN CompareVolatile)
{
    ULONG M = 0;
    ULONG I;

    if (A->Idx != B->Idx) M |= 0x00000001UL;
    if (A->Mask != B->Mask) M |= 0x00000002UL;
    if (A->Pdc != B->Pdc) M |= 0x00000004UL;
    if (A->Engaged != B->Engaged) M |= 0x00000008UL;
    if (A->Enabled != B->Enabled) M |= 0x00000010UL;
    if (A->Aoac != B->Aoac) M |= 0x00000020UL;
    if (A->StateCount != B->StateCount) M |= 0x00000040UL;
    for (I = 0; I < PPM_STATE_N; ++I) {
        if (A->Ref[I] != B->Ref[I]) M |= (0x00000100UL << I);
    }

    if (A->O.Vb != B->O.Vb) M |= 0x00010000UL;
    if (A->O.Svb != B->O.Svb) M |= 0x00020000UL;
    if (A->O.Pidle != B->O.Pidle) M |= 0x00040000UL;
    if (A->O.Intr != B->O.Intr) M |= 0x00080000UL;
    if (CompareVolatile && A->O.Exp != B->O.Exp) M |= 0x00100000UL;
    if (A->O.MenuCount != B->O.MenuCount) M |= 0x00200000UL;
    if (A->O.MenuN != B->O.MenuN) M |= 0x00400000UL;
    if (A->O.AcctN != B->O.AcctN) M |= 0x00800000UL;
    if (RtlCompareMemory(A->O.MenuValid, B->O.MenuValid,
                         sizeof(A->O.MenuValid)) != sizeof(A->O.MenuValid))
        M |= 0x01000000UL;
    if (RtlCompareMemory(A->O.MenuState, B->O.MenuState,
                         sizeof(A->O.MenuState)) != sizeof(A->O.MenuState))
        M |= 0x02000000UL;
    if (CompareVolatile &&
        RtlCompareMemory(A->O.Acct, B->O.Acct,
                         sizeof(A->O.Acct)) != sizeof(A->O.Acct))
        M |= 0x04000000UL;
    return M;
}

static VOID AppendRecord(PEXT E, const VALUES *V, UCHAR Src, ULONG Aux,
                         ULONG Changed, const LARGE_INTEGER *Time,
                         const LARGE_INTEGER *Qpc)
{
    SAMPLE_REC *R;
    ULONG64 Seq;

    Seq = ++E->WriteSeq;
    R = &E->Ring[(Seq - 1) % RING_RECORDS];
    RtlZeroMemory(R, sizeof(*R));
    R->Time = *Time;
    R->Qpc = *Qpc;
    R->Idx = V->Idx;
    R->Mask = V->Mask;
    R->StateCount = V->StateCount;
    R->Ref[0] = V->Ref[0];
    R->Ref[1] = V->Ref[1];
    R->Ref[2] = V->Ref[2];
    R->Pdc = V->Pdc;
    R->Engaged = V->Engaged;
    R->Enabled = V->Enabled;
    R->Aoac = V->Aoac;
    R->Src = Src;
    R->Valid = (UCHAR)(V->ValidRefs == 0x7 ? 1 : 0);
    R->Aux = Aux;
    R->O = V->O;
}

/* Snapshot of the fields DiffValues() compares from the newest ring record.
   Used by the sleep tick so a new record is appended only when the values
   differ from what is already written to the journal. */
static BOOLEAN LastRecordValues(PEXT E, PVALUES V)
{
    const SAMPLE_REC *R;
    ULONG I;

    if (!E->Ring || E->WriteSeq == 0) return FALSE;
    R = &E->Ring[(E->WriteSeq - 1) % RING_RECORDS];
    RtlZeroMemory(V, sizeof(*V));
    V->Idx = R->Idx;
    V->Mask = R->Mask;
    V->StateCount = R->StateCount;
    for (I = 0; I < PPM_STATE_N; ++I) V->Ref[I] = R->Ref[I];
    V->Pdc = R->Pdc;
    V->Engaged = R->Engaged;
    V->Enabled = R->Enabled;
    V->Aoac = R->Aoac;
    V->O = R->O;
    return TRUE;
}

/* ------------------------------------------------------------------ */
/* log file                                                            */
/* ------------------------------------------------------------------ */

static BOOLEAN LogWrite(PEXT E, const char *Text, ULONG Len, BOOLEAN Flush)
{
    UNICODE_STRING Path;
    OBJECT_ATTRIBUTES Oa;
    IO_STATUS_BLOCK Iosb;
    HANDLE File = NULL;
    LARGE_INTEGER Offset;
    NTSTATUS St;

    if (!Text || Len == 0) return FALSE;

    /* Never touch the file system while the display is off or while a wake
       flush is deferred: buffer the text in memory and let the next allowed
       flush write it. */
    if (SleepIoSuppressed(E) || (E->WakeFlushPending && !E->Stopping)) {
        DeferAppend(E, Text, Len);
        return FALSE;
    }

    RtlInitUnicodeString(&Path, L"\\SystemRoot\\elishnt.log");
    InitializeObjectAttributes(&Oa, &Path,
                               OBJ_CASE_INSENSITIVE | OBJ_KERNEL_HANDLE,
                               NULL, NULL);
    RtlZeroMemory(&Iosb, sizeof(Iosb));
    St = ZwCreateFile(&File,
                      FILE_APPEND_DATA | FILE_WRITE_DATA | SYNCHRONIZE,
                      &Oa, &Iosb, NULL, FILE_ATTRIBUTE_NORMAL,
                      FILE_SHARE_READ | FILE_SHARE_WRITE,
                      FILE_OPEN_IF,
                      FILE_SYNCHRONOUS_IO_NONALERT | FILE_NON_DIRECTORY_FILE |
                          FILE_WRITE_THROUGH,
                      NULL, 0);
    if (!NT_SUCCESS(St)) {
        DbgPrint("elishnt: ZwCreateFile(log) 0x%08X\n", St);
        return FALSE;
    }
    /* FILE_WRITE_TO_END_OF_FILE (LowPart=0xFFFFFFFF, HighPart=-1): append
       explicitly.  With FILE_APPEND_DATA|FILE_WRITE_DATA and ByteOffset=NULL
       the write would use the current file position (0 after open) and
       overwrite the head of elishnt.log.  FILE_WRITE_DATA must stay for
       ZwFlushBuffersFile. */
    Offset.LowPart = FILE_WRITE_TO_END_OF_FILE;
    Offset.HighPart = -1;
    RtlZeroMemory(&Iosb, sizeof(Iosb));
    St = ZwWriteFile(File, NULL, NULL, NULL, &Iosb,
                     (PVOID)Text, Len, &Offset, NULL);
    if (!NT_SUCCESS(St)) {
        DbgPrint("elishnt: ZwWriteFile(log) 0x%08X\n", St);
        ZwClose(File);
        return FALSE;
    }
    if (Flush) {
        /* Force the cache to disk for event records (display/epoch) and
           control lines.  Periodic ticks are covered by FILE_WRITE_THROUGH
           and skip this extra flush. */
        RtlZeroMemory(&Iosb, sizeof(Iosb));
        St = ZwFlushBuffersFile(File, &Iosb);
        if (!NT_SUCCESS(St)) {
            DbgPrint("elishnt: ZwFlushBuffersFile(log) 0x%08X\n", St);
            /* The write itself succeeded; do not make the caller re-append
               the same block just because the flush failed. */
        }
    }
    ZwClose(File);
    return TRUE;
}

static VOID FormatRecord(PSB B, const SAMPLE_REC *R)
{
    ULONG I, J;

    SbStr(B, "T=");
    SbTime(B, &R->Time);
    SbStr(B, " idx=");
    SbS32(B, (LONG)R->Idx);
    SbStr(B, " mask=0x");
    SbHex(B, R->Mask, 8);
    SbStr(B, " pdc=");
    SbU64(B, R->Pdc);
    SbStr(B, " engaged=");
    SbU64(B, R->Engaged);
    SbStr(B, " enabled=");
    SbU64(B, R->Enabled);
    SbStr(B, " aoac=");
    SbU64(B, R->Aoac);
    SbStr(B, " cnt=");
    SbU64(B, R->StateCount);
    SbStr(B, " ref0=0x");
    SbHex(B, R->Ref[0], 8);
    SbStr(B, " ref1=0x");
    SbHex(B, R->Ref[1], 8);
    SbStr(B, " ref2=0x");
    SbHex(B, R->Ref[2], 8);

    SbStr(B, " vb=");
    if (R->O.Fields & OBS_VB) SbU64(B, R->O.Vb); else SbStr(B, "na");
    SbStr(B, " svb=");
    if (R->O.Fields & OBS_SVB) SbU64(B, R->O.Svb); else SbStr(B, "na");
    SbStr(B, " pidle=");
    if (R->O.Fields & OBS_PIDLE) SbU64(B, R->O.Pidle); else SbStr(B, "na");
    SbStr(B, " intr=");
    if (R->O.Fields & OBS_NEIGH) SbU64(B, R->O.Intr); else SbStr(B, "na");
    SbStr(B, " exp=");
    if (R->O.Fields & OBS_EXP) {
        SbStr(B, "0x");
        SbHex(B, R->O.Exp, 16);
    } else {
        SbStr(B, "na");
    }
    /* nt!PopFxSystemLatencyHint has no PDB record and no live kd value; see
       the RVA block above.  Never read an unproven address. */
    SbStr(B, " hint=na");
    SbStr(B, " menu=");
    if (R->O.Fields & OBS_MENU) SbU64(B, R->O.MenuCount); else SbStr(B, "na");
    SbStr(B, " ent=[");
    if (R->O.Fields & OBS_ENT) {
        for (I = 0; I < R->O.MenuN; ++I) {
            if (I) SbCh(B, ',');
            SbU64(B, R->O.MenuState[I]);
            SbCh(B, ':');
            SbU64(B, R->O.MenuValid[I] ? 1 : 0);
        }
    } else {
        SbStr(B, "na");
    }
    SbCh(B, ']');
    SbStr(B, " cpu=");
    if (R->O.Fields & OBS_CPU) SbU64(B, R->O.Cpu); else SbStr(B, "na");
    if (R->O.Fields & OBS_ACCT) {
        for (I = 0; I < R->O.AcctN; ++I) {
            SbStr(B, " acct");
            SbU64(B, I);
            SbStr(B, "=[");
            for (J = 0; J < PPM_ACCOUNTING_BYTES / 4; ++J) {
                ULONG W;
                RtlCopyMemory(&W, &R->O.Acct[I][J * 4], sizeof(W));
                if (J) SbCh(B, ' ');
                SbHex(B, W, 8);
            }
            SbCh(B, ']');
        }
    }

    SbStr(B, " qpc=0x");
    SbHex(B, (ULONG64)R->Qpc.QuadPart, 16);
    if (R->Src == SRC_START) {
        SbStr(B, " src=start");
    } else if (R->Src == SRC_DISPLAY) {
        SbStr(B, " src=display display=");
        SbU64(B, R->Aux);
    } else if (R->Src == SRC_DISPLAY2) {
        SbStr(B, " src=display2 display=");
        SbU64(B, R->Aux);
    } else if (R->Src == SRC_SLEEPTICK) {
        SbStr(B, " src=sleeptick");
    } else if (R->Src == SRC_EPOCH) {
        SbStr(B, " src=epoch epoch=");
        SbU64(B, R->Aux);
    } else {
        SbStr(B, " src=sample");
    }
    if (!R->Valid) SbStr(B, " refs_valid=0");
    SbCh(B, '\n');
}

/* Write deferred "# ..." text first; called only when I/O is allowed. */
static BOOLEAN FlushDeferred(PEXT E)
{
    if (E->DeferLen == 0) return TRUE;
    if (SleepIoSuppressed(E)) return FALSE;
    if (!LogWrite(E, E->DeferBuf, E->DeferLen, TRUE)) return FALSE;
    E->DeferLen = 0;
    E->DeferBuf[0] = 0;
    return TRUE;
}

/* Flush the oldest pending records.  An ordinary call writes at most
   LogLines records; DrainAll keeps writing batches until the ring is empty
   (display-on wake, Stop), so a whole sleep journal reaches the file at
   once.  Records overwritten by the ring before they could be written are
   reported as "# ring overflow". */
static VOID FlushLogEx(PEXT E, BOOLEAN Flush, BOOLEAN DrainAll)
{
    SB B;
    ULONG64 Head, First, S, LastGood, Lost, Batch, Pending;

    if (!E->LogBuf) return;
    if (E->WakeFlushPending && !E->Stopping) return;
    /* No file-system access while the display is off, unless the old
       behaviour was requested (SleepFlush=1) or this is the Stop flush. */
    if (SleepIoSuppressed(E)) return;
    if (!FlushDeferred(E)) return;

    for (;;) {
        if (E->WriteSeq == E->FlushedSeq) return;

        Head = E->WriteSeq;
        First = E->FlushedSeq + 1;
        Lost = 0;
        Pending = Head - First + 1;
        if (Pending > RING_RECORDS) {
            /* The ring wrapped over records that were never written. */
            ULONG64 NewFirst = Head - RING_RECORDS + 1;
            Lost = NewFirst - First;
            First = NewFirst;
            Pending = Head - First + 1;
        }
        if (!DrainAll) {
            Batch = E->LogLines ? E->LogLines : 1;
            if (Pending > Batch) {
                Head = First + Batch - 1;
                Pending = Batch;
            }
        }

        SbInit(&B, E->LogBuf, E->LogBufSize);
        if (Lost) {
            SbStr(&B, "# ring overflow: dropped ");
            SbU64(&B, Lost);
            SbStr(&B, " oldest records\n");
        }
        /* Only advance FlushedSeq past records that were formatted
           completely: a partially built record is rolled back and retried
           on the next flush, so no block is ever written twice. */
        LastGood = First - 1;
        for (S = First; S <= Head; ++S) {
            PSAMPLE_REC R = &E->Ring[(S - 1) % RING_RECORDS];
            ULONG LenBefore = B.Len;

            FormatRecord(&B, R);
            if (B.Ovf) {
                B.Len = LenBefore;
                if (B.Cap) B.Buf[B.Len] = 0;
                B.Ovf = FALSE;
                SbStr(&B, "# log buffer overflow, truncated\n");
                break;
            }
            LastGood = S;
        }
        /* A single record is far smaller than LOG_BUF_SIZE, so this only
           guards against a pathological build; without it DrainAll could
           spin forever. */
        if (LastGood < First) return;
        if (!B.Len || !LogWrite(E, B.Buf, B.Len, Flush)) return;
        E->FlushedSeq = LastGood;
        if (!DrainAll) return;
    }
}

static VOID FlushLog(PEXT E, BOOLEAN Flush)
{
    FlushLogEx(E, Flush, FALSE);
}

/* r8e STEP3: one deferred wake flush.  Every journal/disk write for a
   display-on wake is postponed until WakeFlushAt (display on + 3 s); this
   drains the deferred diagnostic text and the records first, then the Q=
   lines.  Runs only from the worker thread, only after the deadline; it
   clears the gate before flushing so the file paths proceed. */
static VOID UnifiedFlush(PEXT E)
{
    E->WakeFlushPending = FALSE;
    FlushLogEx(E, TRUE, TRUE);
    QFlush(E, TRUE);
}

/* ------------------------------------------------------------------ */
/* power setting callbacks                                             */
/* ------------------------------------------------------------------ */

static NTSTATUS DisplayCallback(LPCGUID SettingGuid, PVOID Value,
                                ULONG ValueLength, PVOID Context)
{
    PEXT E = (PEXT)Context;
    ULONG V = 0;

    UNREFERENCED_PARAMETER(SettingGuid);
    if (!E) return STATUS_SUCCESS;
    if (Value && ValueLength >= sizeof(ULONG)) {
        RtlCopyMemory(&V, Value, sizeof(V));
        E->DisplayValue = (LONG)V;
        E->DisplayKnown = TRUE;
        InterlockedIncrement(&E->PendingDisplay);
        KeSetEvent(&E->WakeEvent, IO_NO_INCREMENT, FALSE);
    }
    return STATUS_SUCCESS;
}

/* r8e: the epoch power callback is intentionally NOT registered.  Its GUID is
   a gated ntoskrnl .rdata read (ReadEpochGuid), and callbacks may only be
   registered from Start, before the version gate has run.  The epoch_guid=
   header field and SRC_EPOCH record path are kept for journal compatibility. */

/* ------------------------------------------------------------------ */
/* system thread                                                       */
/* ------------------------------------------------------------------ */

static VOID LogReadError(PEXT E, ULONG FailId, ULONG64 FailAddr,
                         const LARGE_INTEGER *Time)
{
    SB B;

    if (!E->LogBuf) return;
    SbInit(&B, E->LogBuf, E->LogBufSize);
    if (FailId == FAIL_SANITY) {
        SbStr(&B, "# elishnt sanity fail: PpmPlatformStates=0x");
        SbHex(&B, FailAddr, 16);
        SbStr(&B, " pointer/StateCount implausible; no further reads at T=");
        SbTime(&B, Time);
        SbCh(&B, '\n');
    } else {
        SbStr(&B, "# elishnt read-error fail=");
        SbU64(&B, FailId);
        SbStr(&B, " addr=0x");
        SbHex(&B, FailAddr, 16);
        SbStr(&B, " at T=");
        SbTime(&B, Time);
        SbCh(&B, '\n');
    }
    LogWrite(E, B.Buf, B.Len, TRUE);
}

/* Display-off timeout read failed.  Written once per sleep; the caller sets
   SleepReadFailed so no further reads are attempted during this sleep. */
static VOID LogSleepReadFail(PEXT E, ULONG FailId, ULONG64 FailAddr,
                             const LARGE_INTEGER *Time)
{
    SB B;

    if (!E->LogBuf) return;
    SbInit(&B, E->LogBuf, E->LogBufSize);
    SbStr(&B, "# elishnt sleeptick read fail=");
    SbU64(&B, FailId);
    SbStr(&B, " addr=0x");
    SbHex(&B, FailAddr, 16);
    SbStr(&B, " at T=");
    SbTime(&B, Time);
    SbCh(&B, '\n');
    LogWrite(E, B.Buf, B.Len, TRUE);
}

/* Emit one line for every optional read that failed for the first time.
   Called at PASSIVE_LEVEL only, after ReadPState() has lowered IRQL.  While
   the display is off LogWrite() defers the line in memory, so this preserves
   the no-file-IO sleep contract. */
static VOID LogOptFails(PEXT E, const LARGE_INTEGER *Now)
{
    ULONG I, Pending;

    Pending = E->OptFailNew & ~E->OptLogged;
    for (I = 0; I < OPT_COUNT; ++I) {
        ULONG Bit = 1UL << I;
        SB B;

        if (!(Pending & Bit)) continue;
        if (!E->LogBuf) break;
        SbInit(&B, E->LogBuf, E->LogBufSize);
        SbStr(&B, "# elishnt read fail ");
        SbStr(&B, gOptNames[I]);
        SbStr(&B, " addr=0x");
        SbHex(&B, E->OptAddr[I], 16);
        SbStr(&B, " at T=");
        SbTime(&B, Now);
        SbCh(&B, '\n');
        LogWrite(E, B.Buf, B.Len, TRUE);
        E->OptLogged |= Bit;
    }
    E->OptFailNew = 0;
}

/* Read all values; on any failure (including the UBR-independent sanity
   check) write the diagnostic, force it to disk and tell the caller to
   stop. */
static BOOLEAN ReadOrLog(PEXT E, PVALUES V, const LARGE_INTEGER *Now)
{
    ULONG FailId = 0;
    ULONG64 FailAddr = 0;

    if (ReadValues(E, V, &FailId, &FailAddr)) {
        LogOptFails(E, Now);
        return TRUE;
    }
    LogOptFails(E, Now);
    LogReadError(E, FailId, FailAddr, Now);
    FlushLog(E, TRUE);
    E->LastFlush = *Now;
    return FALSE;
}

/* r8e: run by the worker thread after the UBR/version gate passes.  Defined
   after UbrAllowed(); declared here for ThreadProc. */
static BOOLEAN UbrAllowed(ULONG Ubr);
static NTSTATUS PerformInitialization(PEXT E);

static VOID ThreadProc(PVOID Context)
{
    PEXT E = (PEXT)Context;
    BOOLEAN InitDone = FALSE;
    BOOLEAN SawMismatch = FALSE;
    ULONG Attempts = 0;

    /* r8e: the UBR read and the whole version gate live here, not in Start.
       Every wait is interruptible by StopEvent and there is no
       KeDelayExecutionThread.  Nothing is read before the gate passes. */
    while (!InitDone) {
        PVOID Obj[1];
        KWAIT_BLOCK Wb[1];
        LARGE_INTEGER T;
        NTSTATUS Wst;
        NTSTATUS Ust;
        SB B;

        Obj[0] = &E->StopEvent;
        T.QuadPart = -50000000LL;              /* 5 s, interruptible by Stop */
        Wst = KeWaitForMultipleObjects(1, Obj, WaitAny, Executive, KernelMode,
                                       FALSE, &T, Wb);
        if (Wst == STATUS_WAIT_0) goto ThreadExit;   /* Stop: no reads */
        ++Attempts;

        Ust = ReadUbr(&E->Ubr);
        if (NT_SUCCESS(Ust) && E->Build == EXPECTED_BUILD &&
            UbrAllowed(E->Ubr)) {
            InitDone = TRUE;
        } else if (NT_SUCCESS(Ust)) {
            /* Per spec a version mismatch is not terminal by itself: remember
               it, keep retrying, and decide after the full 120 x 5 s window. */
            SawMismatch = TRUE;
        }

        if (!InitDone) {
            if (Attempts >= 120) {
                /* Terminal right after the 120th failed attempt (no extra
                   wait): exactly one line, once, then no reads at all. */
                if (!E->UbrUnavailableLogged) {
                    if (E->LogBuf) {
                        SbInit(&B, E->LogBuf, E->LogBufSize);
                        if (SawMismatch) {
                            /* r7 text, verbatim. */
                            SbStr(&B, "# elishnt version mismatch: build=");
                            SbU64(&B, E->Build);
                            SbStr(&B, " ubr=");
                            SbU64(&B, E->Ubr);
                            SbStr(&B, " (0x");
                            SbHex(&B, E->Ubr, 8);
                            SbStr(&B, ") expected=");
                            SbU64(&B, EXPECTED_BUILD);
                            SbStr(&B, ".4343|");
                            SbU64(&B, EXPECTED_BUILD);
                            SbStr(&B, ".4349; no reads\n");
                        } else {
                            SbStr(&B, "# elishnt ubr-unavailable: build=");
                            SbU64(&B, E->Build);
                            SbStr(&B, " ubr=");
                            SbU64(&B, E->Ubr);
                            SbStr(&B, " (0x");
                            SbHex(&B, E->Ubr, 8);
                            SbStr(&B, ") no reads\n");
                        }
                        LogWrite(E, B.Buf, B.Len, TRUE);
                    }
                    E->UbrUnavailableLogged = TRUE;
                }
                KeWaitForSingleObject(&E->StopEvent, Executive, KernelMode,
                                      FALSE, NULL);
                goto ThreadExit;
            }
            continue;
        }

        Wst = PerformInitialization(E);
        if (!NT_SUCCESS(Wst)) {
            /* PerformInitialization already wrote the reason.  Never read
               further, never free resources and never terminate here:
               Stop() owns the cleanup. */
            KeWaitForSingleObject(&E->StopEvent, Executive, KernelMode,
                                  FALSE, NULL);
            goto ThreadExit;
        }
        if (E->DisplayCbFailed)
            LogString(E, "# elishnt display callback registration failed");
    }

    for (;;) {
        KWAIT_BLOCK Wb[2];
        PVOID Objects[2];
        LARGE_INTEGER Timeout;
        LARGE_INTEGER Now, Qpc;
        VALUES V;
        ULONG Changed;
        LONG PendingDisplay, PendingEpoch;
        LONGLONG Wait100ns;
        BOOLEAN DisplayOff, HaveV, DidPostOn, DidDisplay, DidEpoch, TimedOut;
        NTSTATUS St;

        Objects[0] = &E->StopEvent;
        Objects[1] = &E->WakeEvent;

        DisplayOff = E->DisplayKnown && E->DisplayValue == 0;
        if (DisplayOff) {
            /* Screen off: no periodic 500 ms polling.  Wake for a
               display/epoch callback (or Stop), and once per 30 s take one
               read-only sleep tick.  A missed event therefore cannot stall
               the thread or the journal for longer than 30 s. */
            Wait100ns = DISPLAY_OFF_WAIT_100NS;
        } else {
            Wait100ns = (LONGLONG)E->IntervalMs * 10000LL;
            /* No display callback or no value from it yet: the screen may
               already be off, so do not poll faster than once per 5 s. */
            if ((!E->DisplayHandle || !E->DisplayKnown) &&
                Wait100ns < DISPLAY_UNKNOWN_WAIT_100NS) {
                Wait100ns = DISPLAY_UNKNOWN_WAIT_100NS;
            }
        }
        /* A pending +2 s post-display-on sample shortens the wait. */
        if (!DisplayOff && E->PostOnPending) {
            LARGE_INTEGER Clock;
            LONGLONG Rem;
            KeQuerySystemTime(&Clock);
            Rem = E->PostOnAt.QuadPart - Clock.QuadPart;
            if (Rem < Wait100ns) Wait100ns = Rem;
        }
        /* A deferred wake flush shortens the wait to its deadline as well. */
        if (!DisplayOff && E->WakeFlushPending) {
            LARGE_INTEGER Clock;
            LONGLONG Rem;
            KeQuerySystemTime(&Clock);
            Rem = E->WakeFlushAt.QuadPart - Clock.QuadPart;
            if (Rem < Wait100ns) Wait100ns = Rem;
        }
        if (Wait100ns < 10000LL) Wait100ns = 10000LL;   /* never busy-spin */
        Timeout.QuadPart = -Wait100ns;

        St = KeWaitForMultipleObjects(2, Objects, WaitAny, Executive,
                                      KernelMode, FALSE, &Timeout, Wb);
        if (St == STATUS_WAIT_0) break;
        TimedOut = (BOOLEAN)(St == STATUS_TIMEOUT);
        if (St == STATUS_WAIT_1) {
            KeResetEvent(&E->WakeEvent);
        } else if (St != STATUS_TIMEOUT) {
            /* unexpected wait status: fall through to a normal sample */
        }

        KeQuerySystemTime(&Now);
        Qpc = KeQueryPerformanceCounter(NULL);

        PendingDisplay = InterlockedExchange(&E->PendingDisplay, 0);
        PendingEpoch = InterlockedExchange(&E->PendingEpoch, 0);

        DisplayOff = E->DisplayKnown && E->DisplayValue == 0;
        HaveV = FALSE;
        DidPostOn = FALSE;

        /* Display and epoch events are always sampled, even with the screen
           off: they are the whole point of the wake. */
        if ((PendingDisplay || PendingEpoch) &&
            !ReadOrLog(E, &V, &Now)) {
            break;
        }
        HaveV = (PendingDisplay || PendingEpoch) ? TRUE : FALSE;

        DidDisplay = (PendingDisplay != 0);
        if (DidDisplay) {
            AppendRecord(E, &V, SRC_DISPLAY, (ULONG)E->DisplayValue,
                         0, &Now, &Qpc);
            if (E->DisplayValue != 0) {
                E->PostOnAt.QuadPart = Now.QuadPart + POST_ON_SAMPLE_100NS;
                E->PostOnPending = TRUE;
                /* New wake period: allow one sleep-tick attempt again. */
                E->SleepReadFailed = FALSE;
                /* r8e STEP3: defer every journal/disk write of this wake
                   (records, deferred diagnostics and Q= lines) until the
                   +3 s deadline; one UnifiedFlush then drains it all. */
                E->WakeFlushAt.QuadPart = Now.QuadPart +
                                          WAKE_FLUSH_DELAY_100NS;
                E->WakeFlushPending = TRUE;
            } else {
                E->PostOnPending = FALSE;
                E->WakeFlushPending = FALSE;
                E->WakeFlushAt.QuadPart = 0;
                /* Suppressed while the display is off (no-op unless
                   SleepFlush=1). */
                FlushLog(E, TRUE);
            }
            E->LastFlush = Now;
        }

        DidEpoch = (PendingEpoch != 0);
        if (DidEpoch) {
            AppendRecord(E, &V, SRC_EPOCH, (ULONG)E->EpochValue,
                         0, &Now, &Qpc);
            if (!E->WakeFlushPending) {
                FlushLog(E, TRUE);
                E->LastFlush = Now;
            }
        }

        /* Display off, plain timeout: one read-only sample, appended to the
           ring only if it differs from the newest record.  Nothing is
           written to disk while the display is off: the record is drained
           when the display comes back on (or at Stop).  SleepFlush=1
           restores the old write-through behaviour.  A failed read is
           reported exactly once per sleep and disables further sleep reads
           until the display turns on; it never stops the thread. */
        if (DisplayOff && TimedOut && !DidDisplay && !DidEpoch &&
            !E->SleepReadFailed) {
            ULONG FailId = 0;
            ULONG64 FailAddr = 0;
            VALUES Last;
            BOOLEAN ReadOk;

            ReadOk = ReadValues(E, &V, &FailId, &FailAddr);
            LogOptFails(E, &Now);
            if (!ReadOk) {
                E->SleepReadFailed = TRUE;
                LogSleepReadFail(E, FailId, FailAddr, &Now);
            } else {
                Changed = LastRecordValues(E, &Last)
                              ? DiffValues(&Last, &V, DIFF_ALL)
                              : 0xFFFFFFFFUL;
                if (Changed != 0) {
                    AppendRecord(E, &V, SRC_SLEEPTICK, 0, Changed,
                                 &Now, &Qpc);
                    E->Prev = V;
                    E->HavePrev = TRUE;
                    if (!SleepIoSuppressed(E)) {
                        FlushLog(E, TRUE);
                        E->LastFlush = Now;
                    }
                }
            }
        }

        /* Second sample 2 s after the display turned on. */
        if (!DisplayOff && !DidDisplay && E->PostOnPending &&
            Now.QuadPart >= E->PostOnAt.QuadPart) {
            if (!HaveV && !ReadOrLog(E, &V, &Now)) break;
            HaveV = TRUE;
            AppendRecord(E, &V, SRC_DISPLAY2, (ULONG)E->DisplayValue,
                         0, &Now, &Qpc);
            E->Prev = V;
            E->HavePrev = TRUE;
            E->PostOnPending = FALSE;
            DidPostOn = TRUE;
            if (!E->WakeFlushPending) {
                FlushLog(E, TRUE);
                E->LastFlush = Now;
            }
        }

        /* Regular polling only while the display is on (or before the first
           display callback, i.e. when the state is still unknown). */
        if (!DisplayOff && !DidDisplay && !DidEpoch && !DidPostOn) {
            if (!HaveV && !ReadOrLog(E, &V, &Now)) break;
            Changed = E->HavePrev ? DiffValues(&E->Prev, &V, DIFF_STABLE)
                                  : 0xFFFFFFFFUL;
            if (!E->HavePrev || Changed != 0) {
                AppendRecord(E, &V, SRC_SAMPLE, 0, Changed, &Now, &Qpc);
                E->Prev = V;
                E->HavePrev = TRUE;
            }
        }

        /* r7: read-only qcpep observation, at most once per 5 s.  While the
           display is off this is reached once per 30 s sleep tick and the line
           is buffered, so no I/O and no extra wakeups are added. */
        QcpepTick(E, &Now, FALSE);

        /* r8e STEP3: the single deferred wake flush, only after its deadline
           (deferred text + records first, then the Q= lines). */
        if (E->WakeFlushPending && Now.QuadPart >= E->WakeFlushAt.QuadPart) {
            UnifiedFlush(E);
            E->LastFlush = Now;
        }

        if (!SleepIoSuppressed(E) && !E->WakeFlushPending) {
            LONGLONG Period = DisplayOff ? FLUSH_PERIOD_OFF_100NS
                                         : FLUSH_PERIOD_ON_100NS;
            if (Now.QuadPart - E->LastFlush.QuadPart >= Period) {
                FlushLog(E, FALSE);
                E->LastFlush = Now;
            }
        }
    }

ThreadExit:
    /* Drain whatever is left before the thread exits; suppressed while the
       display is off unless Stop is already in progress. */
    FlushLogEx(E, TRUE, TRUE);
    QFlush(E, TRUE);
    PsTerminateSystemThread(STATUS_SUCCESS);
}

static NTSTATUS StartThread(PEXT E)
{
    HANDLE ThreadHandle = NULL;
    OBJECT_ATTRIBUTES Oa;
    NTSTATUS St;
    PVOID Object = NULL;

    InitializeObjectAttributes(&Oa, NULL, OBJ_KERNEL_HANDLE, NULL, NULL);
    St = PsCreateSystemThread(&ThreadHandle, THREAD_ALL_ACCESS, &Oa,
                              NULL, NULL, ThreadProc, E);
    if (!NT_SUCCESS(St)) return St;

    St = ObReferenceObjectByHandle(ThreadHandle, THREAD_ALL_ACCESS,
                                   *PsThreadType, KernelMode,
                                   &Object, NULL);
    if (!NT_SUCCESS(St)) {
        KeSetEvent(&E->StopEvent, IO_NO_INCREMENT, FALSE);
        ZwWaitForSingleObject(ThreadHandle, FALSE, NULL);
        ZwClose(ThreadHandle);
        return St;
    }
    E->Thread = (PETHREAD)Object;
    ZwClose(ThreadHandle);
    return STATUS_SUCCESS;
}

/* ------------------------------------------------------------------ */
/* resources / start / stop                                            */
/* ------------------------------------------------------------------ */

static NTSTATUS AllocResources(PEXT E)
{
    if (!E->Ring) {
        E->Ring = (SAMPLE_REC *)ExAllocatePool2(
            POOL_FLAG_NON_PAGED,
            RING_RECORDS * sizeof(SAMPLE_REC), ELISHNT_TAG);
    }
    if (!E->LogBuf) {
        E->LogBuf = (char *)ExAllocatePool2(POOL_FLAG_NON_PAGED,
                                            LOG_BUF_SIZE, ELISHNT_TAG);
        E->LogBufSize = LOG_BUF_SIZE;
    }
    /* Optional: if this allocation fails the driver still starts, but Q= lines
       are then only written while file I/O is allowed (never during sleep). */
    if (!E->QRing) {
        E->QRing = (QLINE *)ExAllocatePool2(POOL_FLAG_NON_PAGED,
                                            QLINE_RECORDS * sizeof(QLINE),
                                            ELISHNT_TAG);
    }
    if (!E->Ring || !E->LogBuf) return STATUS_INSUFFICIENT_RESOURCES;
    RtlZeroMemory(E->Ring, RING_RECORDS * sizeof(SAMPLE_REC));
    RtlZeroMemory(E->LogBuf, LOG_BUF_SIZE);
    if (E->QRing) RtlZeroMemory(E->QRing, QLINE_RECORDS * sizeof(QLINE));
    E->WriteSeq = 0;
    E->FlushedSeq = 0;
    E->QWriteSeq = 0;
    E->QFlushedSeq = 0;
    return STATUS_SUCCESS;
}

static VOID ReleaseResources(PEXT E)
{
    if (E->ParamsKey) {
        ZwClose(E->ParamsKey);
        E->ParamsKey = NULL;
    }
    if (E->Ring) {
        ExFreePoolWithTag(E->Ring, ELISHNT_TAG);
        E->Ring = NULL;
    }
    if (E->LogBuf) {
        ExFreePoolWithTag(E->LogBuf, ELISHNT_TAG);
        E->LogBuf = NULL;
    }
    if (E->QRing) {
        ExFreePoolWithTag(E->QRing, ELISHNT_TAG);
        E->QRing = NULL;
    }
    E->WriteSeq = 0;
    E->FlushedSeq = 0;
    E->QWriteSeq = 0;
    E->QFlushedSeq = 0;
    E->HavePrev = FALSE;
    E->DeferLen = 0;
    E->DeferBuf[0] = 0;
}

/* Platform-state Latency/BreakEven/Platform/Enabled are static after boot:
   read once in Start() and print a separate "# static ..." line. */
static VOID ReadPlatformStatics(PEXT E, ULONG StateCount)
{
    ULONG64 P = 0;
    ULONG N, I;

    if (E->StaticTried) return;
    E->StaticTried = TRUE;
    E->StaticN = 0;
    if (!SafeRead64(E->NtBase + RVA_PPM_PLATFORM_STATES, &P) ||
        !P || !IsKernelVa(P) || (P & 7) != 0 ||
        !MmIsAddressValid((PVOID)P)) {
        OptFail(E, OPT_IDX_STATIC, E->NtBase + RVA_PPM_PLATFORM_STATES);
        return;
    }
    N = StateCount;
    if (N > PPM_STATE_N) N = PPM_STATE_N;
    E->StaticN = (UCHAR)N;
    for (I = 0; I < N; ++I) {
        ULONG64 A = P + PPM_STATE_ARRAY_OFF +
                    (ULONG64)I * PPM_STATE_STRIDE;

        if (SafeRead32(A + PPM_STATE_LATENCY_OFF,
                       &E->Static[I].Latency))
            E->Static[I].Have |= 0x1;
        else
            OptFail(E, OPT_IDX_STATIC, A + PPM_STATE_LATENCY_OFF);
        if (SafeRead32(A + PPM_STATE_BREAKEVEN_OFF,
                       &E->Static[I].BreakEven))
            E->Static[I].Have |= 0x2;
        else
            OptFail(E, OPT_IDX_STATIC, A + PPM_STATE_BREAKEVEN_OFF);
        if (SafeRead8(A + PPM_STATE_PLATFORM_OFF,
                      &E->Static[I].Platform))
            E->Static[I].Have |= 0x4;
        else
            OptFail(E, OPT_IDX_STATIC, A + PPM_STATE_PLATFORM_OFF);
        if (SafeRead8(A + PPM_STATE_ENABLED_OFF,
                      &E->Static[I].Enabled))
            E->Static[I].Have |= 0x8;
        else
            OptFail(E, OPT_IDX_STATIC, A + PPM_STATE_ENABLED_OFF);
    }
}

static VOID LogStaticLine(PEXT E)
{
    SB B;
    ULONG I;

    if (!E->LogBuf) return;
    SbInit(&B, E->LogBuf, E->LogBufSize);
    SbStr(&B, "# static cnt=");
    SbU64(&B, E->StaticN);
    for (I = 0; I < PPM_STATE_N; ++I) {
        SbStr(&B, " lat");
        SbU64(&B, I);
        SbCh(&B, '=');
        if (E->Static[I].Have & 0x1) {
            SbStr(&B, "0x");
            SbHex(&B, E->Static[I].Latency, 8);
        } else {
            SbStr(&B, "na");
        }
        SbStr(&B, " be");
        SbU64(&B, I);
        SbCh(&B, '=');
        if (E->Static[I].Have & 0x2) {
            SbStr(&B, "0x");
            SbHex(&B, E->Static[I].BreakEven, 8);
        } else {
            SbStr(&B, "na");
        }
        SbStr(&B, " pl");
        SbU64(&B, I);
        SbCh(&B, '=');
        if (E->Static[I].Have & 0x4)
            SbU64(&B, E->Static[I].Platform);
        else
            SbStr(&B, "na");
        SbStr(&B, " en");
        SbU64(&B, I);
        SbCh(&B, '=');
        if (E->Static[I].Have & 0x8)
            SbU64(&B, E->Static[I].Enabled);
        else
            SbStr(&B, "na");
    }
    SbCh(&B, '\n');
    LogWrite(E, B.Buf, B.Len, TRUE);
}

static VOID LogStartHeader(PEXT E)
{
    SB B;

    if (!E->LogBuf) return;
    SbInit(&B, E->LogBuf, E->LogBufSize);
    SbStr(&B, "# elishnt start build=");
    SbU64(&B, E->Build);
    SbStr(&B, " ver=r10 ubr=");
    SbU64(&B, E->Ubr);
    SbStr(&B, " ubr_hex=0x");
    SbHex(&B, E->Ubr, 8);
    SbStr(&B, " ntsize=0x");
    SbHex(&B, E->NtSize, 8);
    SbStr(&B, " timestamp=0x");
    SbHex(&B, E->NtTimeStamp, 8);
    SbStr(&B, " interval=");
    SbU64(&B, E->IntervalMs);
    SbStr(&B, " loglines=");
    SbU64(&B, E->LogLines);
    SbStr(&B, " sleepflush=");
    SbU64(&B, E->SleepFlush ? 1 : 0);
    SbStr(&B, " qcpep=");
    SbStr(&B, E->QcpepFound ? "ok" : "missing");
    SbCh(&B, '\n');
    SbStr(&B, "# qcpep sleepdesc=ptr-only\n");
    SbStr(&B, "# qcpep ring=raw4\n");
    SbStr(&B, "# ntbase=0x");
    SbHex(&B, E->NtBase, 16);
    SbStr(&B, " epoch_guid=");
    SbStr(&B, E->HaveEpochGuid ? "yes" : "no");
    SbCh(&B, '\n');
    SbStr(&B, "# qcpep base=0x");
    SbHex(&B, E->QcpepBase, 16);
    SbStr(&B, " size=0x");
    SbHex(&B, E->QcpepSize, 8);
    SbStr(&B, " ts=0x");
    SbHex(&B, E->QcpepTimeStamp, 8);
    SbStr(&B, " ctx_rva=0x");
    SbHex(&B, QCPEP_CTX_RVA, 8);
    SbStr(&B, " reason=");
    SbStr(&B, QcpepReasonName(E->QcpepReason));
    SbCh(&B, '\n');
    SbStr(&B, "# rva idx=0x");
    SbHex(&B, RVA_PPM_DRIPS_STATE_INDEX, 8);
    SbStr(&B, " mask=0x");
    SbHex(&B, RVA_POP_DEEP_SLEEP_REASON_MASK, 8);
    SbStr(&B, " pdc=0x");
    SbHex(&B, RVA_POP_PDC_IDLE_RESILIENCY, 8);
    SbStr(&B, " engaged=0x");
    SbHex(&B, RVA_POP_DEEP_SLEEP_IS_ENGAGED, 8);
    SbStr(&B, " enabled=0x");
    SbHex(&B, RVA_POP_DEEP_SLEEP_IS_ENABLED, 8);
    SbStr(&B, " aoac=0x");
    SbHex(&B, RVA_POP_PLATFORM_AOAC, 8);
    SbStr(&B, " states=0x");
    SbHex(&B, RVA_PPM_PLATFORM_STATES, 8);
    SbStr(&B, " veto=0x");
    SbHex(&B, RVA_PPM_IDLE_VETO_BIAS, 8);
    SbStr(&B, " hint=na");
    SbCh(&B, '\n');
    LogWrite(E, B.Buf, B.Len, TRUE);
}

static BOOLEAN GuidLooksSane(const GUID *G)
{
    ULONG64 Q;

    if (!G) return FALSE;
    RtlCopyMemory(&Q, G, sizeof(Q));
    if (Q >= KERNEL_VA_MIN && (Q & 7) == 0) return FALSE;
    if (G->Data1 == 0 && G->Data2 == 0 && G->Data3 == 0) return FALSE;
    return TRUE;
}

static BOOLEAN ReadEpochGuid(PEXT E)
{
    GUID G;
    ULONG64 Q;

    if (!RvaInImage((PVOID)E->NtBase, RVA_GUID_LOW_POWER_EPOCH, sizeof(G)))
        return FALSE;
    if (!SafeReadBytes(E->NtBase + RVA_GUID_LOW_POWER_EPOCH,
                       &G, sizeof(G)))
        return FALSE;
    RtlCopyMemory(&Q, &G, sizeof(Q));
    if (Q >= KERNEL_VA_MIN && (Q & 7) == 0) {
        GUID G2;
        if (!SafeReadBytes(Q, &G2, sizeof(G2))) return FALSE;
        G = G2;
    }
    if (!GuidLooksSane(&G)) return FALSE;
    E->EpochGuid = G;
    E->HaveEpochGuid = TRUE;
    return TRUE;
}

static BOOLEAN UbrAllowed(ULONG Ubr)
{
    ULONG I;

    for (I = 0; I < RTL_NUMBER_OF(gAllowedUbr); ++I) {
        if (gAllowedUbr[I] == Ubr) return TRUE;
    }
    return FALSE;
}

/* r8e: every kernel-memory read and the first-cycle journal happen here, in
   the worker thread, AFTER the UBR/version gate in ThreadProc.  Start() stays
   non-blocking.  This function must NOT call KeInitializeEvent,
   PoRegisterPowerSettingCallback, ReadUbr or KeDelayExecutionThread, and must
   NOT call ReleaseResources on any error path: it only logs the reason and
   returns; Stop() frees the resources later. */
static NTSTATUS PerformInitialization(PEXT E)
{
    NTSTATUS St;
    ULONG64 Base1 = 0, Base2;
    ULONG Size = 0, TimeStamp = 0;
    VALUES V;
    ULONG FailId = 0;
    ULONG64 FailAddr = 0;
    LARGE_INTEGER Now, Qpc;
    ULONG BadRva = 0;
    const char *BadName = NULL;

    /* ---- Guard: nonzero means "the previous first cycle died" ---- */
    if (E->ParamGuard != 0) {
        SB B;
        if (E->LogBuf) {
            SbInit(&B, E->LogBuf, E->LogBufSize);
            SbStr(&B, "# elishnt guard=1 blocked: no reads "
                      "(set Parameters\\Guard=0 to arm one cycle)\n");
            LogWrite(E, B.Buf, B.Len, TRUE);
        }
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    }

    /* ---- RAM range tracking ---- */
    {
        PPHYSICAL_MEMORY_RANGE Ranges = MmGetPhysicalMemoryRanges();
        E->RamRangeCount = 0;
        if (Ranges) {
            for (ULONG i = 0; i < 32; ++i) {
                if (Ranges[i].BaseAddress.QuadPart == 0 && Ranges[i].NumberOfBytes.QuadPart == 0)
                    break;
                E->RamRanges[i] = Ranges[i];
                E->RamRangeCount++;
            }
            ExFreePool(Ranges);
        }
    }

    /* Arm before the first kernel-memory read. */
    St = RegSetDword(E->ParamsKey, L"Guard", 1);
    if (NT_SUCCESS(St)) St = ZwFlushKey(E->ParamsKey);
    if (!NT_SUCCESS(St)) {
        LogString(E, "# elishnt cannot arm Guard=1, no reads");
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    }
    E->GuardArmed = TRUE;

    /* ---- ntoskrnl base ---- */
    Base2 = ExportNtBase();
    St = QueryNtBase(&Base1, &Size);
    if (!NT_SUCCESS(St)) {
        if (Base2) {
            Base1 = Base2;
            Size = 0;
            LogString(E, "# elishnt SystemModuleInformation failed, "
                         "using PsInitialSystemProcess export");
        } else {
            LogString(E, "# elishnt cannot locate ntoskrnl, no reads "
                         "(Guard stays 1)");
            return STATUS_NOT_FOUND;
        }
    }
    if (!Base1 || !ValidateImage((PVOID)Base1, &Size, &TimeStamp)) {
        LogString(E, "# elishnt ntoskrnl PE validation failed, no reads "
                     "(Guard stays 1)");
        return STATUS_INVALID_IMAGE_FORMAT;
    }
    E->NtBase = Base1;
    E->NtSize = Size;
    E->NtTimeStamp = TimeStamp;
    if (Base2 && Base1 != Base2) {
        LogString(E, "# elishnt WARNING base mismatch: module-list != export");
    }

    if (!CheckRvas(E, &BadRva, &BadName)) {
        SB B;
        if (E->LogBuf) {
            SbInit(&B, E->LogBuf, E->LogBufSize);
            SbStr(&B, "# elishnt RVA outside image: ");
            SbStr(&B, BadName ? BadName : "?");
            SbStr(&B, " 0x");
            SbHex(&B, BadRva, 8);
            SbStr(&B, " (Guard stays 1)\n");
            LogWrite(E, B.Buf, B.Len, TRUE);
        }
        return STATUS_INVALID_IMAGE_FORMAT;
    }
    E->ImageOk = TRUE;

    (void)ReadEpochGuid(E);     /* optional; failure only disables epoch */

    /* ---- first complete cycle ---- */
    KeQuerySystemTime(&Now);
    Qpc = KeQueryPerformanceCounter(NULL);
    if (!ReadValues(E, &V, &FailId, &FailAddr)) {
        LogReadError(E, FailId, FailAddr, &Now);
        LogString(E, "# elishnt first cycle failed, Guard stays 1");
        return STATUS_IO_DEVICE_ERROR;
    }
    AppendRecord(E, &V, SRC_START, 0, 0xFFFFFFFFUL, &Now, &Qpc);
    E->Prev = V;
    E->HavePrev = TRUE;

    /* Static platform-state fields: one read here, one "# static" line. */
    ReadPlatformStatics(E, V.StateCount);

    /* r7: qcpep discovery/validation is still under the armed Guard, so a
       bugcheck in these first reads leaves Guard=1 for the next boot. */
    QcpepInit(E, TRUE, &Now);

    /* The first cycle completed: it is now safe to disarm the guard. */
    St = RegSetDword(E->ParamsKey, L"Guard", 0);
    if (NT_SUCCESS(St)) St = ZwFlushKey(E->ParamsKey);
    if (NT_SUCCESS(St)) {
        E->GuardArmed = FALSE;
    } else {
        LogString(E, "# elishnt WARNING: failed to clear Guard=0; "
                      "next boot will block");
    }
    E->FirstCycleOk = TRUE;

    /* Header and the first record go to disk before the thread can add
       anything, so the journal always starts with the start block. */
    LogStartHeader(E);
    LogStaticLine(E);
    LogOptFails(E, &Now);
    FlushLog(E, TRUE);
    /* First Q= line after the start block; then at most one per 5 s. */
    QcpepTick(E, &Now, TRUE);
    E->LastFlush = Now;

    return STATUS_SUCCESS;
}

/* r8e: Start() is non-blocking.  It owns only the non-blocking setup: state
   reset, buffers/key, parameters, RtlGetVersion->Build, the events and the
   display power callback (initialized/registered exactly once, here), then the
   worker thread.  The UBR read, the version gate, every kernel read and the
   first cycle run in ThreadProc/PerformInitialization, so Start never waits,
   never reads the UBR and never returns STATUS_REVISION_MISMATCH. */
static NTSTATUS Start(PEXT E)
{
    NTSTATUS St;
    ULONG Guard = 1, Interval = DEFAULT_INTERVAL_MS, Lines = LOG_DEFAULT_LINES;
    ULONG SleepFlush = 0;
    ULONG Build = 0;
    RTL_OSVERSIONINFOW Vi;

    if (E->Started) return STATUS_SUCCESS;

    E->WriteSeq = 0;
    E->FlushedSeq = 0;
    E->HavePrev = FALSE;
    E->OptDisabled = 0;
    E->OptLogged = 0;
    E->OptFailNew = 0;
    RtlZeroMemory(E->OptAddr, sizeof(E->OptAddr));
    E->StaticTried = FALSE;
    E->StaticN = 0;
    RtlZeroMemory(E->Static, sizeof(E->Static));
    E->GuardArmed = FALSE;
    E->FirstCycleOk = FALSE;
    E->ImageOk = FALSE;
    E->HaveEpochGuid = FALSE;
    E->PendingDisplay = 0;
    E->PendingEpoch = 0;
    E->DisplayValue = 0;
    E->DisplayKnown = FALSE;
    E->EpochValue = 0;
    E->PostOnPending = FALSE;
    E->PostOnAt.QuadPart = 0;
    E->SleepReadFailed = FALSE;
    E->Stopping = FALSE;
    E->StopInProgress = 0;
    E->SleepFlush = FALSE;
    E->DeferLen = 0;
    E->DeferBuf[0] = 0;
    E->QcpepTried = FALSE;
    E->QcpepFound = FALSE;
    E->QcpepReason = QREASON_NONE;
    E->QcpepBase = 0;
    E->QcpepSize = 0;
    E->QcpepTimeStamp = 0;
    E->QcpepRetryAt.QuadPart = 0;
    E->QcpepLastLog.QuadPart = 0;
    E->QWriteSeq = 0;
    E->QFlushedSeq = 0;
    E->Build = 0;
    E->Ubr = 0xFFFFFFFFUL;
    E->WakeFlushPending = FALSE;
    E->WakeFlushAt.QuadPart = 0;
    E->UbrUnavailableLogged = FALSE;
    E->DisplayCbFailed = FALSE;
    E->ParamGuard = 0;
    E->RamRangeCount = 0;
    RtlZeroMemory(E->RamRanges, sizeof(E->RamRanges));
    E->EpochHandle = NULL;
    E->DisplayHandle = NULL;
    E->Thread = NULL;

    St = AllocResources(E);
    if (!NT_SUCCESS(St)) {
        ReleaseResources(E);          /* single cleanup on a partial alloc */
        return St;
    }

    St = OpenParams(E, &Guard, &Interval, &Lines, &SleepFlush);
    if (!NT_SUCCESS(St)) {
        SB B;
        if (E->LogBuf) {
            SbInit(&B, E->LogBuf, E->LogBufSize);
            SbStr(&B, "# elishnt cannot open Parameters (0x");
            SbHex(&B, (ULONG)St, 8);
            SbStr(&B, "), no reads\n");
            LogWrite(E, B.Buf, B.Len, TRUE);
        }
        ReleaseResources(E);
        return St;
    }
    E->IntervalMs = Interval;
    E->LogLines = Lines;
    /* Literal parameter contract: exactly 1 restores the old on-disk sleep
       log; the default 0 (and any other value) keeps sleep I/O suppressed. */
    E->SleepFlush = (SleepFlush == 1) ? TRUE : FALSE;
    E->ParamGuard = Guard;

    /* Build only; the UBR read and the version gate are done by the thread. */
    RtlZeroMemory(&Vi, sizeof(Vi));
    Vi.dwOSVersionInfoSize = sizeof(Vi);
    St = RtlGetVersion(&Vi);
    if (NT_SUCCESS(St)) Build = Vi.dwBuildNumber;
    E->Build = Build;

    /* Dispatcher objects are initialized here, exactly once, before the
       thread is created; PerformInitialization never touches them. */
    KeInitializeEvent(&E->StopEvent, NotificationEvent, FALSE);
    KeInitializeEvent(&E->WakeEvent, NotificationEvent, FALSE);

    St = PoRegisterPowerSettingCallback(E->Self, &gDisplayStateGuid,
                                        DisplayCallback, E,
                                        &E->DisplayHandle);
    if (!NT_SUCCESS(St)) {
        E->DisplayHandle = NULL;
        E->DisplayCbFailed = TRUE;
    }

    St = StartThread(E);
    if (!NT_SUCCESS(St)) {
        if (E->DisplayHandle) {
            PoUnregisterPowerSettingCallback(E->DisplayHandle);
            E->DisplayHandle = NULL;
        }
        ReleaseResources(E);
        return St;
    }

    E->Started = TRUE;
    return STATUS_SUCCESS;
}

static VOID Stop(PEXT E)
{
    if (InterlockedCompareExchange(&E->StopInProgress, 1, 0) != 0) return;

    /* The task requires the accumulated sleep journal to be written at Stop,
       even if the display is still off.  This is the only exception to the
       "no I/O while display off" rule (besides SleepFlush=1). */
    E->Stopping = TRUE;

    if (E->DisplayHandle) {
        PoUnregisterPowerSettingCallback(E->DisplayHandle);
        E->DisplayHandle = NULL;
    }

    if (E->Thread) {
        KeSetEvent(&E->StopEvent, IO_NO_INCREMENT, FALSE);
        KeWaitForSingleObject(E->Thread, Executive, KernelMode, FALSE, NULL);
        ObDereferenceObject(E->Thread);
        E->Thread = NULL;
    }

    if (E->LogBuf) {
        FlushLogEx(E, TRUE, TRUE);
        QFlush(E, TRUE);
        LogString(E, "# elishnt stop");
    }
    E->Started = FALSE;
    E->Stopping = FALSE;
    E->StopInProgress = 0;
    ReleaseResources(E);
}

/* ------------------------------------------------------------------ */
/* WDM plumbing                                                        */
/* ------------------------------------------------------------------ */

static DRIVER_ADD_DEVICE AddDevice;
static DRIVER_UNLOAD Unload;
static DRIVER_DISPATCH DispPnp, DispPower, DispIoctl, DispCreateClose;
static DRIVER_DISPATCH DispPass;

static NTSTATUS AddDevice(PDRIVER_OBJECT Drv, PDEVICE_OBJECT Pdo)
{
    PDEVICE_OBJECT Dev;
    PEXT E;
    NTSTATUS St;

    St = IoCreateDevice(Drv, (ULONG)sizeof(EXT), NULL, FILE_DEVICE_UNKNOWN,
                        FILE_DEVICE_SECURE_OPEN, FALSE, &Dev);
    if (!NT_SUCCESS(St)) return St;

    E = (PEXT)Dev->DeviceExtension;
    RtlZeroMemory(E, sizeof(*E));
    E->Self = Dev;
    E->Pdo = Pdo;

    E->Lower = IoAttachDeviceToDeviceStack(Dev, Pdo);
    if (!E->Lower) {
        IoDeleteDevice(Dev);
        return STATUS_NO_SUCH_DEVICE;
    }

    Dev->Flags |= DO_BUFFERED_IO | DO_POWER_PAGABLE;
    Dev->Flags &= ~DO_DEVICE_INITIALIZING;
    return STATUS_SUCCESS;
}

static NTSTATUS Complete(PIRP Irp, NTSTATUS St)
{
    Irp->IoStatus.Status = St;
    IoCompleteRequest(Irp, IO_NO_INCREMENT);
    return St;
}

static NTSTATUS DispPnp(PDEVICE_OBJECT Dev, PIRP Irp)
{
    PEXT E = (PEXT)Dev->DeviceExtension;
    PIO_STACK_LOCATION Sp = IoGetCurrentIrpStackLocation(Irp);
    NTSTATUS St;

    switch (Sp->MinorFunction) {
    case IRP_MN_START_DEVICE:
        St = IoForwardIrpSynchronously(E->Lower, Irp) ?
             Irp->IoStatus.Status : STATUS_UNSUCCESSFUL;
        if (NT_SUCCESS(St)) St = Start(E);
        return Complete(Irp, St);

    case IRP_MN_SURPRISE_REMOVAL:
    case IRP_MN_STOP_DEVICE:
        Stop(E);
        Irp->IoStatus.Status = STATUS_SUCCESS;
        break;

    case IRP_MN_REMOVE_DEVICE:
        Stop(E);
        Irp->IoStatus.Status = STATUS_SUCCESS;
        IoSkipCurrentIrpStackLocation(Irp);
        St = IoCallDriver(E->Lower, Irp);
        IoDetachDevice(E->Lower);
        IoDeleteDevice(Dev);
        return St;

    case IRP_MN_QUERY_STOP_DEVICE:
    case IRP_MN_QUERY_REMOVE_DEVICE:
    case IRP_MN_CANCEL_STOP_DEVICE:
    case IRP_MN_CANCEL_REMOVE_DEVICE:
        Irp->IoStatus.Status = STATUS_SUCCESS;
        break;

    default:
        break;
    }

    IoSkipCurrentIrpStackLocation(Irp);
    return IoCallDriver(E->Lower, Irp);
}

static NTSTATUS DispPower(PDEVICE_OBJECT Dev, PIRP Irp)
{
    PEXT E = (PEXT)Dev->DeviceExtension;
    UNREFERENCED_PARAMETER(Dev);
    PoStartNextPowerIrp(Irp);
    IoSkipCurrentIrpStackLocation(Irp);
    return PoCallDriver(E->Lower, Irp);
}

static NTSTATUS DispPass(PDEVICE_OBJECT Dev, PIRP Irp)
{
    PEXT E = (PEXT)Dev->DeviceExtension;
    UNREFERENCED_PARAMETER(Dev);
    IoSkipCurrentIrpStackLocation(Irp);
    return IoCallDriver(E->Lower, Irp);
}

static NTSTATUS DispIoctl(PDEVICE_OBJECT Dev, PIRP Irp)
{
    UNREFERENCED_PARAMETER(Dev);
    return Complete(Irp, STATUS_INVALID_DEVICE_REQUEST);
}

static NTSTATUS DispCreateClose(PDEVICE_OBJECT Dev, PIRP Irp)
{
    UNREFERENCED_PARAMETER(Dev);
    Irp->IoStatus.Information = 0;
    return Complete(Irp, STATUS_SUCCESS);
}

static VOID Unload(PDRIVER_OBJECT Drv)
{
    UNREFERENCED_PARAMETER(Drv);
    if (gRegPath.Buffer) {
        ExFreePoolWithTag(gRegPath.Buffer, ELISHNT_TAG);
        gRegPath.Buffer = NULL;
    }
    gRegPath.Length = 0;
    gRegPath.MaximumLength = 0;
}

NTSTATUS DriverEntry(PDRIVER_OBJECT Drv, PUNICODE_STRING Reg)
{
    if (!Reg || !Reg->Buffer) return STATUS_INVALID_PARAMETER;

    gRegPath.MaximumLength = (USHORT)(Reg->Length + sizeof(WCHAR));
    gRegPath.Buffer = (PWCH)ExAllocatePool2(POOL_FLAG_PAGED,
                                            gRegPath.MaximumLength,
                                            ELISHNT_TAG);
    if (!gRegPath.Buffer) return STATUS_INSUFFICIENT_RESOURCES;
    RtlCopyMemory(gRegPath.Buffer, Reg->Buffer, Reg->Length);
    gRegPath.Length = Reg->Length;
    gRegPath.Buffer[Reg->Length / sizeof(WCHAR)] = 0;

    Drv->DriverExtension->AddDevice = AddDevice;
    Drv->DriverUnload = Unload;
    Drv->MajorFunction[IRP_MJ_PNP] = DispPnp;
    Drv->MajorFunction[IRP_MJ_POWER] = DispPower;
    Drv->MajorFunction[IRP_MJ_DEVICE_CONTROL] = DispIoctl;
    Drv->MajorFunction[IRP_MJ_SYSTEM_CONTROL] = DispPass;
    Drv->MajorFunction[IRP_MJ_CREATE] = DispCreateClose;
    Drv->MajorFunction[IRP_MJ_CLOSE] = DispCreateClose;
    return STATUS_SUCCESS;
}
