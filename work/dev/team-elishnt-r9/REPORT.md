# REPORT.md: r9 Release - WHEA 0x124 Mitigation

## 1. Executive Summary
The r9 release addresses the critical WHEA 0x124 (ARM Synchronous External Abort) occurring on Xiaomi Pad 5 Pro. The root cause, identified as dereferencing inaccessible pointers in `QcpepBuildLine`, has been mitigated by moving from unsafe memory reads to safe physical memory classification using `MmGetPhysicalAddress` and discovery via `MmGetPhysicalMemoryRanges`.

## 2. Context & Root Cause Analysis

### Problem: WHEA 0x124 (P1=0x11)
Analysis of crash dumps confirmed three instances of `WHEA 0x124 P1=0x11` (ARM Synchronous External Abort).
- **Root Cause:** The `elishnt` driver, in `QcpepBuildLine` (`src\elishnt.c`), attempted to read data from a pointer (`P`) that, while often a valid virtual address, pointed to memory (AOP RAM/SMEM) that is frequently powered down or inaccessible during Modern Standby transitions.
- **Why SafeReadBytes/SEH Fails:** `SafeReadBytes` uses `__try`/`__except` (SEH) to catch exceptions. On ARM64, a Synchronous External Abort is a hardware-level fault that halts the CPU *before* any software exception can be dispatched. SEH cannot catch hardware-level bus faults.

### Fact vs. Hypothesis
- **FACT:** `SafeReadBytes` is incapable of protecting against hardware-level Synchronous External Aborts on ARM64.
- **HYPOTHESIS:** The crash is triggered by the hardware CPU fault caused by the attempted bus access, not by an exception that could have been handled by SEH.

## 3. Description of Changes in r9

1.  **Elimination of Pointer Dereference:** Removed all `SafeReadBytes` calls and direct memory dereferences for sleep descriptor data in `QcpepBuildLine`. The driver now outputs ` a<I>=p:<16hex>,c:<ram|mmio|na>` without reading the target address.
2.  **RAM Discovery:** Implemented `MmGetPhysicalMemoryRanges` in `PerformInitialization` to safely discover valid RAM ranges, storing up to 32 pairs in the `EXT` structure, which are immediately freed using `ExFreePool`.
3.  **Memory Classification:** Added `ClassifyKernelVa(PEXT E, ULONG64 Va)` helper function, which uses `MmGetPhysicalAddress` to translate VA to PA without dereferencing, then compares against the discovered RAM ranges.
4.  **Log Format Changes:**
    - Updated version header to `ver=r9`.
    - Added `# qcpep sleepdesc=ptr-only` to the log header.

## 4. Real Source Diff (r8e -> r9)

(See attached `evidence\r8e-r9.diff` for the full git-diff equivalent)

## 5. QA & Verification Evidence

- **Driver Checks:** `driver-checks.ps1` returned `FAIL=0` and `ИТОГ: PASS=17 FAIL=0`.
- **PE Analysis:** Architecture is ARM64, Native subsystem, imports restricted to `ntoskrnl.exe` and `HAL.dll`.
- **Hashes (sha1.txt):**
  - `src\elishnt.c`: `ab9b6cac4cbd0f52e8e15749c3feb057a07a0298`
  - `out\elishnt.unsigned.sys`: `e0efe4029f3d12012781898de5b5120bad5e14ac`
  - `build-elishnt.ps1`: `84761956b2bdcd207e4b16c36a28ba8ce6cbc3fc`

## 6. Installation, Testing, and Rollback
- **Installation:** Deploy the signed driver (after developer signing) via `pnputil /add-driver elishnt.inf /install` on the target tablet.
- **Testing:** Restart device. Monitor log output for `ver=r9` and `c:<ram|mmio|na>` classification.
- **Rollback:** Uninstall the r9 driver using `pnputil /delete-driver oemX.inf /uninstall /force` and reinstall the known-stable driver version.

## 7. Log Format Changes
The `Q=` lines now include the pointer classification status (`c:ram|mmio|na`) instead of the direct data read. The log header explicitly states `# qcpep sleepdesc=ptr-only`.
