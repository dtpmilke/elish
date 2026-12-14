# Research Report: WHEA 0x124 and R9 Implementation

## WHEA 0x124 P1=0x11 Root Cause Analysis

### Facts
- **Crash Type:** WHEA 0x124 P1=0x11 (Arm Synchronous External Abort).
- **Mechanism:** The CPU generates a bus abort when accessing inaccessible memory. In the context of `elishnt`, this occurs when `QcpepBuildLine` (src\elishnt.c) dereferences pointers (`P`) to sleep descriptors that may reside in memory blocks (MMIO/AOP message RAM) currently powered down or otherwise inaccessible.
- **Current Limitation:** `SafeReadBytes` uses `__try`/`__except` blocks to guard memory reads. While SEH protects against some page faults (e.g., accessing invalid paged memory), it *cannot* protect against Synchronous External Aborts on ARM64 caused by bus/device aborts. The CPU halts before the exception is even dispatched to the OS handler.
- **Validation:** `MmIsAddressValid` (used currently) is not a reliable mechanism to guard against such aborts (TOCTOU, MS recommendation against its use, and it only validates PTE existence, not accessibility of the target device/memory block).

### Hypothesis
The crash is caused by attempting to read from a memory location (`P`) that is currently inaccessible to the CPU, triggering a hardware-level bus fault that cannot be trapped by software-level SEH.

## R9 Implementation Specification

### Design Requirements
1. **Never dereference `P`:** Remove all `SafeReadBytes(P, ...)` and direct accesses to the memory pointed to by `P`.
2. **Memory Classification:** Introduce `ClassifyKernelVa(PEXT E, ULONG64 Va)` to classify a virtual address as `'ram'`, `'mmio'`, or `'na'`.
   - Use `MmGetPhysicalAddress` for VA -> PA translation.
   - Compare the PA against valid RAM ranges stored in `EXT`.
3. **`EXT` Struct Additions:** Store RAM ranges in `EXT`.
   - Add a field (e.g., `PHYSICAL_MEMORY_RANGE RamRanges[32]`) and a count.
4. **`PerformInitialization` Changes:**
   - Retrieve RAM ranges using `MmGetPhysicalMemoryRanges()`.
   - Store up to 32 pairs in `EXT`.
   - Free the buffer immediately using `ExFreePool`.
5. **Start/Cleanup:**
   - Clear the RAM ranges in `Start()` (or on initialization reset).
6. **Log Header Update:**
   - Update `ver=r8` -> `ver=r9`.
   - Add `# qcpep sleepdesc=ptr-only` to the header.

### ClassifyKernelVa Logic (Proposed)
```c
static const char* ClassifyKernelVa(PEXT E, ULONG64 Va) {
    PHYSICAL_ADDRESS Pa;
    Pa = MmGetPhysicalAddress((PVOID)Va);
    if (Pa.QuadPart == 0) return "na"; // Invalid translation
    
    // Check against E->RamRanges
    for (int i = 0; i < E->RamRangeCount; ++i) {
        if (Pa.QuadPart >= E->RamRanges[i].BaseAddress.QuadPart &&
            Pa.QuadPart < E->RamRanges[i].BaseAddress.QuadPart + E->RamRanges[i].NumberOfBytes.QuadPart) {
            return "ram";
        }
    }
    return "mmio"; // Assume MMIO if it's a valid VA but not in RAM ranges
}
```

## Compatibility with MUST/ACCEPTANCE
- This approach avoids direct reads of the sleep descriptor, satisfying the constraint of avoiding access to potentially unstable memory units.
- It moves validation to a hardware-based memory translation check, which is safe from Synchronous External Aborts.
- Adheres to the prohibition of `KeDelayExecutionThread` and other forbidden operations.
