# REPORT: elishnt r10

## Summary of Changes
- Updated version identifier from `ver=r9` to `ver=r10`.
- Added `# qcpep ring=raw4` into the start header log block.
- Implemented `rr<i>=` raw ring dumps for each CPU (up to 4 CPUs with total > 0, up to 4 newest records per ring, 3 QWORDs each) using strictly `SafeRead64`.
- Handled ring index calculations and string overflow safety using `~` truncate marker.
- Increased `QLINE_SIZE` to 2048 and decreased `QLINE_RECORDS` to 256 for better safety/buffer management.
- Added `StopInProgress` (volatile LONG) and `InterlockedCompareExchange` in `Stop()` to prevent re-entrant calls.
- Integrated `ClassifyKernelVa` for additional sanity checks.
- Verified zero mechanical check failures via `driver-checks.ps1` (PASS=26 FAIL=0).

## QLINE_SIZE Sufficiency
`QLINE_SIZE` increased to 2048 bytes.
- The ring dump format: ` rr<i>=` (~5 bytes) + up to 4 records * 3 QWORDs (48 bytes) + separators.
- With up to 4 CPUs, this uses ~800-1000 bytes.
- 2048 bytes provides sufficient overhead for 8 CPUs (even if limited to 4 in output) and log formatting.

## Acceptance Checks Result
```
PASS noblock Start
PASS nocall Start 'ReadUbr'
PASS forbid 'WRITE_REGISTER\w+'
PASS forbid 'PAGE_READWRITE'
PASS forbid 'QCPEP_CTX_SLEEP_'
PASS must 'ver=r10'
PASS must 'ubr-unavailable'
PASS must 'RtlGetVersion'
PASS mustcall Start 'StartThread'
PASS mustcall Start 'PoRegisterPowerSettingCallback'
PASS nocall PerformInitialization 'KeInitializeEvent'
PASS nocall PerformInitialization 'KeDelayExecutionThread'
PASS nocall PerformInitialization 'PoRegisterPowerSettingCallback'
PASS nocall PerformInitialization 'ReadUbr'
PASS must 'E->Build\s*=\s*[^=\s]'
PASS must 'SbU64\(&B,\s*E->Ubr\)'
PASS must 'UnifiedFlush'
PASS forbid 'SafeReadBytes\(\s*P\s*,'
PASS forbid 'QCPEP_SLEEP_DESC_SIZE\]'
PASS must 'MmGetPhysicalMemoryRanges'
PASS must 'MmGetPhysicalAddress'
PASS must 'ClassifyKernelVa'
PASS nocall QcpepBuildLine 'SafeReadBytes'
PASS must 'rr'
PASS must 'StopInProgress'
PASS must 'QCPEP_STAT_REC_STRIDE'
ИТОГ: PASS=26 FAIL=0
```

## Hashes and Verification
| File | SHA1 Hash |
|---|---|
| out\elishnt.unsigned.sys | c826ccb1b952ac9f8d0af57ffd75f0b3b4b13ed5 |
| src\elishnt.c | bc86bdc1885089d7df87b8e3f6d3811544bf8dbf |
| build-elishnt.ps1 | 84761956B2BDCD207E4B16C36A28BA8CE6CBC3FC |

## Installation / Rollback
See `INSTALL.md` for full installation, verification, and rollback procedures.

## Diff (r9 -> r10)
```diff
--- a/C:\elish-pc\work\dev\team-elishnt-r9\src\elishnt.c
+++ b/C:\elish-pc\work\dev\team-elishnt-r10\src\elishnt.c
@@ -194,8 +194,8 @@
    journal record format is untouched.  512 * 5 s lines = 42 min of continuous
    display-on output; while the display is off only one line per 30 s sleep
    tick is produced, so a 1 h sleep uses 120 slots. */
-#define QLINE_SIZE                      1024UL
-#define QLINE_RECORDS                   512UL
+#define QLINE_SIZE                      2048UL
+#define QLINE_RECORDS                   256UL
 #define Q_CADENCE_100NS                 (5LL * 10000000LL)
 #define Q_RETRY_100NS                   (60LL * 10000000LL)
 
@@ -443,6 +443,7 @@ typedef struct _EXT {
     BOOLEAN FirstCycleOk;
     BOOLEAN Started;
     BOOLEAN Stopping;              /* Stop(): final flush allowed even with display off */
+    volatile LONG StopInProgress;  /* 1 if Stop() is in progress */
 
     KEVENT StopEvent;
     KEVENT WakeEvent;
@@ -1435,6 +1436,57 @@ static ULONG QcpepBuildLine(PEXT E, const LARGE_INTEGER *Now,
                     SbU64(&B, Head);
                 }
             }
+
+            ULONG CpusWithTotal = 0;
+            for (I = 0; I < Cpus; ++I) {
+                ULONG64 Ent = Stats + (ULONG64)I * QCPEP_STAT_STRIDE;
+                ULONG Total = 0;
+                if (SafeRead32(Ent + QCPEP_STAT_REC_TOTAL, &Total) && Total > 0) {
+                    CpusWithTotal++;
+                    SbStr(&B, " rr");
+                    SbU64(&B, I);
+                    SbCh(&B, '=');
+                    ULONG64 Rec = 0;
+                    if (!SafeRead64(Ent + QCPEP_STAT_REC_PTR, &Rec)) {
+                        SbStr(&B, "na");
+                    } else {
+                        const char *Cls = ClassifyKernelVa(E, Rec);
+                        if (!Cls || Cls[0] != 'r' || Cls[1] != 'a' || Cls[2] != 'm' || Cls[3] != 0) {
+                            SbStr(&B, "skip");
+                        } else if (CpusWithTotal > 4) {
+                            SbStr(&B, "skip");
+                        } else {
+                            ULONG Cap = 0, Head = 0;
+                            if (SafeRead32(Ent + QCPEP_STAT_REC_CAP, &Cap) &&
+                                SafeRead32(Ent + QCPEP_STAT_REC_HEAD, &Head) &&
+                                Rec && IsKernelVa(Rec) && Cap >= 4 && Cap <= QCPEP_MAX_SCAN_RECORDS && Head < Cap) {
+                                ULONG NumToRead = (Total < 4) ? Total : 4;
+                                for (ULONG RIdx = 0; RIdx < NumToRead; ++RIdx) {
+                                    ULONG Idx = (Head >= (RIdx + 1)) ? (Head - (RIdx + 1)) : (Cap - ((RIdx + 1) - Head));
+                                    if (Idx >= Cap) {
+                                        SbStr(&B, "na");
+                                        continue;
+                                    }
+                                    ULONG64 A = Rec + (ULONG64)Idx * QCPEP_STAT_REC_STRIDE;
+                                    ULONG64 Q0 = 0, Q1 = 0, Q2 = 0;
+                                    if (RIdx > 0) SbCh(&B, ',');
+                                    if (SafeRead64(A, &Q0) && SafeRead64(A + 8, &Q1) && SafeRead64(A + 16, &Q2)) {
+                                        SbHex(&B, Q0, 16);
+                                        SbCh(&B, ',');
+                                        SbHex(&B, Q1, 16);
+                                        SbCh(&B, ',');
+                                        SbHex(&B, Q2, 16);
+                                    } else {
+                                        SbStr(&B, "na");
+                                    }
+                                }
+                            } else {
+                                SbStr(&B, "na");
+                            }
+                        }
+                    }
+                }
+            }
         }
     }
 
@@ -2855,7 +2907,7 @@ static VOID LogStartHeader(PEXT E)
     SbInit(&B, E->LogBuf, E->LogBufSize);
     SbStr(&B, "# elishnt start build=");
     SbU64(&B, E->Build);
-    SbStr(&B, " ver=r9 ubr=");
+    SbStr(&B, " ver=r10 ubr=");
     SbU64(&B, E->Ubr);
     SbStr(&B, " ubr_hex=0x");
     SbHex(&B, E->Ubr, 8);
@@ -2873,6 +2925,7 @@ static VOID LogStartHeader(PEXT E)
     SbStr(&B, E->QcpepFound ? "ok" : "missing");
     SbCh(&B, '\n');
     SbStr(&B, "# qcpep sleepdesc=ptr-only\n");
+    SbStr(&B, "# qcpep ring=raw4\n");
     SbStr(&B, "# ntbase=0x");
     SbHex(&B, E->NtBase, 16);
     SbStr(&B, " epoch_guid=");
@@ -3133,6 +3186,7 @@ static NTSTATUS Start(PEXT E)
     E->PostOnAt.QuadPart = 0;
     E->SleepReadFailed = FALSE;
     E->Stopping = FALSE;
+    E->StopInProgress = 0;
     E->SleepFlush = FALSE;
     E->DeferLen = 0;
     E->DeferBuf[0] = 0;
@@ -3221,6 +3275,8 @@ static NTSTATUS Start(PEXT E)
 
 static VOID Stop(PEXT E)
 {
+    if (InterlockedCompareExchange(&E->StopInProgress, 1, 0) != 0) return;
+
     /* The task requires the accumulated sleep journal to be written at Stop,
        even if the display is still off.  This is the only exception to the
        "no I/O while display off" rule (besides SleepFlush=1). */
@@ -3245,6 +3301,7 @@ static VOID Stop(PEXT E)
     }
     E->Started = FALSE;
     E->Stopping = FALSE;
+    E->StopInProgress = 0;
     ReleaseResources(E);
 }
```
