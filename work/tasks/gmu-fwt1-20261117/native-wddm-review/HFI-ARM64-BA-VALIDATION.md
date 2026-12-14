# ARM64 execution `ba` validation — local-only review

**Later local result, 18.11:** the earlier Size uncertainty below is superseded at the API/engine level by `../hfi-breakpoint-local/engine-evidence/engine-size-evidence.md`. Exact dbgeng.dll SHA256 `ad50a89dea9ec578a2db92273eccd6cd96f068a63e0b7b9fe8b9d74fdd73707b` accepted `DEBUG_BREAK_EXECUTE` Size4 on a synthetic ARM64 dump; GetType reported DATA/AA64 and GetDataParameters returned4/4. Its ARM64 validator was independently decoded at RVA119390. Size1 normalizes to4; canonical4 is selected. This does not establish physical breakpoint programming/hit. Text `ba` commands on the dump returned80040205 and remain parser-inconclusive. The historical unresolved findings below describe the previous pass.

Review date: 2026-11-18. Input: `HFI-TIMEOUT-BA-RECIPE.md`. **Result: ARM64 execution-breakpoint support and a two-execution-slot ceiling are documented; neither `e1` nor `e4` has been proved for the installed engine/ARM64 kernel combination. The timeout observer remains NOT READY to arm.**

No target session, attach, live endpoint, tablet network connection, driver change, breakpoint installation, debug-register write, or installation was performed. No `C:\kd` access was performed. Only this new report was written.

## Official Microsoft evidence

Sources were retrieved on the review date. Dates below are the pages' displayed last-update dates, not debugger versions.

| Question | Finding | Source |
|---|---|---|
| ARM64 support and slot count | Microsoft explicitly documents at most two execution breakpoints and two read/write breakpoints on ARM64. This is an architecture/debugger ceiling; it does not establish present free slots on the tablet. A breakpoint ID is not a hardware comparator number. | [Debugging on Arm64](https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/debugging-arm64), 2023-04-04 |
| Command order | Published kernel grammar places Access and Size before Options: `ba[ID] Access Size [Options] [Address [Passes]] ["CommandString"]`. `/1` removes the breakpoint upon triggering. The ID attaches to `ba`; the ID's numerical value is independent of comparator count. | [ba (Break on Access)](https://learn.microsoft.com/en-us/windows-hardware/drivers/debuggercmds/ba--break-on-access-), 2024-02-12 |
| ARM64 Size | The command's Size rules cover x86/x64 only, requiring Size 1 for execution on those architectures. ARM64 is absent. Its generic multiprocessor `ba e1` example does not explicitly certify ARM64. The all-platform environment table establishes command availability, not every size/access combination. | Same ba page |
| API route | `SetDataParameters(Size, AccessType)` refers size restrictions to the valid-parameters page. That page likewise enumerates x86/x64 only. An API call would not fill the documentation gap without engine-specific evidence. | [SetDataParameters](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/dbgeng/nf-dbgeng-idebugbreakpoint-setdataparameters), 2024-02-22; [Controlling Breakpoint Flags and Parameters](https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/controlling-breakpoint-flags-and-parameters), 2021-12-15 |
| Code overwrite | Processor breakpoints reside in CPU debug registers. Software breakpoints replace an instruction; Microsoft directs use of execution `ba` for code that cannot be overwritten. Manual debug-register editing is discouraged. | [Processor Breakpoints](https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/processor-breakpoints---ba-breakpoints-), 2023-08-29 |
| PAGE semantics | Driver section names beginning PAGE mark pageable code/data; driver locking APIs can make a whole pageable section resident. Section naming alone does not prove its current residency or lock state. | [Locking pageable code or data](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/locking-pageable-code-or-data) |
| IRQL semantics | Executing pageable code at or above DISPATCH_LEVEL is a documented fault cause. An execution comparator does not establish that a driver's IRQL and page/power behavior are correct. | [Bug Check 0xD1](https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xd1--driver-irql-not-less-or-equal) |

For this recipe's PAGE RVA `2bec5c`, the supported conceptual distinction is avoiding instruction replacement. **It is an inference, not a target-tested guarantee**, that a correctly supported execution processor breakpoint would avoid the particular PAGE code-patching problem. None of the reviewed pages says that `ba` pins pageable code, makes a missing page resident, survives this specific module lifecycle, or fixes unsafe IRQL/power execution. No such guarantee is claimed.

## Local installed engine evidence

Read-only filesystem/version checks found:

| Local item | Observation |
|---|---|
| `C:\Windows\System32\dbgeng.dll` | File version `10.0.26100.1 (WinBuild.160101.0800)`; product version `10.0.26100.1`; length 7,225,344 bytes. |
| `C:\Windows\SysWOW64\dbgeng.dll` | Same file/product versions; length 6,097,408 bytes. |
| `C:\Users\localuser\AppData\Local\Microsoft\WindowsApps\Microsoft.WinDbg_8wekyb3d8bbwe` | Execution aliases include cdbX64/cdbARM64/cdbX86, kdX64/kdARM64/kdX86, and WinDbgX. These are zero-byte aliases, not the payload binary. |
| Windows SDK debugger path | `C:\Program Files (x86)\Windows Kits\10\Debuggers\x64\kd.exe` was not found by the local existence check. |
| Package inventory | `Get-AppxPackage -Name Microsoft.WinDbg` returned access denied. No elevation or installation was attempted. |
| Target-free help attempt | Explicit invocation of `...\WindowsApps\cdbX64.exe -?` failed to start because Windows could not access the alias. There was no debugger session or target argument. |

The inbox `dbgeng.dll` versions do **not** establish the active WinDbg payload's engine version. No local debugger command help was obtained. Neither DLL version metadata nor alias names establishes ARM64 Size acceptance. An offline dump experiment was not performed: the command documentation limits `ba` to live debugging, so acceptance or rejection in a dump would not by itself validate target arming.

## Decision for the capture plan

- `ba17 e 1 /1 <address>`: syntactic ordering follows the published grammar, but **ARM64 execution Size 1 is unresolved**.
- `ba17 e 4 /1 <address>`: syntactic ordering follows the published grammar, but **ARM64 execution Size 4 is unresolved**. Four-byte ARM64 instruction width is insufficient command-support evidence.
- `ba17 /1 e4 ...`: not the documented parameter order. No claim is made that an undocumented parser order is rejected or accepted.
- Do not label either candidate validated, emit a ready-to-arm command, silently substitute one for the other, or test sizes on the tablet under this local-only authorization.

Even after independent engine/ARM64 Size evidence is obtained, a later authorized arming procedure must separately establish a free execution slot, exact module/address identity, processor-breakpoint type and parameters, ownership, and cleanup on failure/unload/timeout. Existing entry observers consume execution slots only if they themselves are processor breakpoints; this review did not inspect a live list. The recipe's source/lifetime/ownership gates remain applicable and are not revalidated by this syntax review.

Root additionally read the exact payload path retained in the completed CPCTRL1 evidence: `C:/Program Files/WindowsApps/Microsoft.WinDbg_1.2610.1001.0_x64__8wekyb3d8bbwe/amd64/kd.exe`, file version `10.0.29661.1004`. A target-free `-?` attempt against that explicit executable was denied by local process access. No target/session arguments or C:/kd access were used. This metadata identifies a local executable; it still does not establish ARM64 execution Size acceptance.

**Decisive status: no e1/e4 closure obtained. Preserve NOT READY. The old recipe's controlled-retry fallback predates the completed CPCTRL1 failure and is superseded: no additional hardware retry follows from this local preparation.**
