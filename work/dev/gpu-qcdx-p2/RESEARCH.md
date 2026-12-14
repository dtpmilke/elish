# T1 RESEARCH — qcdxkm8250 P2 diagnostic patch: `DAT_14001d1b8` (RVA 0x1d1b8) semantics, safe factor, risks, kd plan

Owner: researcher (team G3). Deliverable for task-1. Feeds REPORT.md.
Date: 2026-11-07. Workspace: `C:\elish-pc\work\dev\gpu-qcdx-p2` (only writable dir).

**Base binary (read-only):** `qcdxkm8250-s4a.base.sys`, copy of deployed signed s4a,
size 2,907,392 = 0x2c5d00, sha256 `1b88c001febcd25a6647474f60284b71635a267eaf44c915ebbff6543ee1fd35`,
sha1 `460a6adb796e9cb3cc41595af2aa985fe90e14f0`. PE32+ ARM64, imagebase 0x140000000, e_lfanew 0xf8.

**Method / safety.** Offline only: `read`/`grep`/`glob` on project docs and logs, and my own read-only
Python scripts (`res_*.py`) inside this workspace (pefile 2024.8.26, capstone 5.0.7). No device,
no ssh/adb/fastboot/kd, no signing, no secrets, no packages installed, base copy and `out/` not touched
by me. Every [F] below is reproducible from local bytes/docs with the cited path:line or RVA; everything
inferred is marked [H]. Labels: **[F]** local-byte/local-doc fact, **[F-DOC]** documented Windows API
contract (not provable from local bytes), **[H]** hypothesis/inference.

**One-line verdict (for REPORT.md).** The patch is a single 4-byte inline-literal change
(0x0007a120 -> 0x004c4b40, x10) that only raises the iteration budget of the two polling loops in
`FUN_14001d0b0`. It is **arithmetically safe** and **statically well-contained** (one code reference,
no code/relocation changes). It is **not time-safe in the "5 s" sense**: 5 s is only the nominal
lower bound of the added busy-stall; local ring timestamps show the x1 timeout window on this device is
already embedded in a 3.7–5.0 s span, so the x10 stall may realistically be ~13–37 s (hard bound
≤ ~50 s). Recommendation: **prefer x5 (0x002625A0) as the diagnostic factor**; x10 is acceptable only
if the team explicitly accepts a possible multi-tens-of-seconds stall and does not treat it as a hang.

---

## 1. Semantics — what the value is and how the loops consume it

### 1.1 Location and nature of the constant

[F] The dword named `DAT_14001d1b8` by the decompiler is **not** in `.data`. It is an inline literal at
the very end of `FUN_14001d0b0`, in `.text` inter-function padding:

- RVA `0x1d1b8`, file offset `0x1b7b8`, bytes `20 a1 07 00`, value **0x0007a120 = 500,000**;
  next dword at 0x1d1bc = 0x00000000 (alignment padding).
- Preceding 4 bytes at RVA 0x1d1b4 = `d65f03c0` (`ret`) — end of `FUN_14001d0b0`.
- Following 8 bytes at RVA 0x1d1c0 = next function prologue (`a9be53f3` = `stp x19,x20,[sp,#-0x40]!`).
- Section mapping (from my `res_analysis.py`): `.text` RVA 0x2000, raw 0x600, raw size 0x147e00;
  characteristics `0x68000020` = CNT_CODE|MEM_EXECUTE|MEM_READ|**MEM_NOT_PAGED** -> the containing
  code is non-paged, so it is callable at any IRQL <= DISPATCH_LEVEL [F].
- `.pdata` (3057 entries) runtime-function entry for `FUN_14001d0b0`: begin 0x1d0b0, next begin
  0x1d1c0 -> range 0x1d0b0-0x1d1c0 (0x110 bytes); the 264 code bytes 0x1d0b0-0x1d1b7 plus the
  8-byte literal/pad are inside that range. The decompile header `qcdxkm8250.c:19819` says
  `rva=0x1d0b0 size=264` (code bytes only) [F].

[F] **Exactly one code reference** to the literal in the whole image:

- `ldr w24, #0x1d1b8` at RVA `0x1d0d0`, word `0x18000758` (imm19 = 0x3a -> target 0x1d0d0+0xe8 = 0x1d1b8),
  file offset 0x1b6d0, inside `FUN_14001d0b0`.
- My scan over all executable sections (DxKmdAto, .text, PAGE, INIT) with correct masks found:
  **1** LDR-literal reference (the one above), **0** ADRP+ADD/ADRP+LDR references to RVA 0x1d1b8,
  **0** raw data qwords = VA 0x14001d1b8, **0** base relocations mentioning it. [F]
  *Caveat for REPORT.md:* the pre-existing `recon.py` used the mask `(w & 0x9f00001f) == 0x90000000`
  for ADRP, which includes the Rd field (bits 4:0) and therefore **never matches a real ADRP with
  Rd != 0** — its "0 ADRP refs" line is not evidence. I re-ran the corrected mask
  `(w & 0x9f000000) == 0x90000000` (see `res_graph2.py` §A): still 0 references, so the conclusion
  "single reference" holds, but the report must not cite the buggy scan as proof.
  (Same mask bug is in `res_graph.py`; corrected scripts are `res_graph2.py`+.)

### 1.2 Disassembly of `FUN_14001d0b0` (base bytes, capstone)

```
; prologue ...
01d0c8  mov  x20, x0                   ; x20 = ctx (param_1)
01d0cc  ldr  x19, [x20, #0x12c8]       ; x19 = CP ring/queue struct pointer (0 if not set up)
01d0d0  ldr  w24, #0x1d1b8             ; <== the ONLY reader of the literal; w24 = 500000
01d0d4  cbz  x19, #0x1d144             ; no queue -> skip loop1, go straight to loop2
        ; --------- loop 1: wait CP_RB_RPTR == expected ---------
01d0d8  ldr  w22, [x19, #8]            ; w22 = expected RPTR (target)
01d0dc  mov  w21, #0                 
01d0e0  ldr  x23, [x20]                ; x23 = GPU register base (MMIO VA)
01d0e4  adrp x25, #0x14a000            ; -> IAT page
01d0e8  ldr  w8, [x23, #0x2018]        ; MMIO read CP_RB_RPTR (GPU reg 0x806)
01d0ec  str  w8, [x19, #4]             ; store current RPTR in driver memory
01d0f0  ldr  w9, [x19, #4]
01d0f4  cmp  w9, w22
01d0f8  b.eq #0x1d144                  ; RPTR matched -> leave loop1 (go to loop2)
01d0fc  ldr  x8, [x25, #8]             ; x8 = [0x14a008] = HAL!KeStallExecutionProcessor
01d100  mov  w0, #1
01d104  blr  x8                        ; KeStallExecutionProcessor(1)
01d108  add  w21, w21, #1
01d10c  cmp  w21, w24                  ; unsigned compare (w24 = 500000)
01d110  b.lo #0x1d0e8                  ; loop while w21 < w24
01d114  ldr  x8, [x20]                 ; loop1 timeout:
01d118  ldr  w8, [x8, #0x840]          ;   read RBBM_STATUS (GPU reg 0x210)
01d11c  str  w8, [sp, #0x10]
...      mov  w0, #0x1e5e              ; log id 0x1e5e, arg1 = RBBM_STATUS
01d13c  bl   #0x10920                  ; log (level 0 ring)
01d140  b    #0x1d19c                  ; -> return 0 (loop2 NOT entered)
        ; --------- loop 2: wait RBBM idle: (RBBM_STATUS & ~1) == 0 ---------
01d144  ldr  x20, [x20]                ; x20 = GPU register base (MMIO VA)
01d148  mov  w19, #0                 
01d14c  adrp x21, #0x14a000
01d150  ldr  w8, [x20, #0x840]         ; MMIO read RBBM_STATUS
01d154  mov  w0, #1                    ; preset success return value
01d158  str  w8, [sp, #0x10]           ; keep last status on stack
01d15c  ldr  w9, [sp, #0x10]
01d160  tst  w9, #0xfffffffe           ; ignores only bit0
01d164  b.eq #0x1d1a0                  ; idle -> return 1
01d168  ldr  x8, [x21, #8]             ; KeStallExecutionProcessor
01d16c  blr  x8                        ; KeStallExecutionProcessor(1)
01d170  add  w19, w19, #1
01d174  cmp  w19, w24
01d178  b.lo #0x1d150
01d17c  ldr  w1, [sp, #0x10]           ; loop2 timeout: last RBBM_STATUS
...      mov  w0, #0x1e72              ; log id 0x1e72, arg1 = RBBM_STATUS
01d198  bl   #0x10920
01d19c  mov  w0, #0
01d1a0  ; epilogue / ret
```

[F] Both loops compare their counter against the **same** `w24` (0x1d10c `cmp w21,w24`;
0x1d174 `cmp w19,w24`) — one literal controls both timeouts. The branch is `b.lo` = **unsigned**
lower-than; the counters start at 0 and increment after each stall.

[F] IAT slot RVA `0x14a008` = **`HAL.dll!KeStallExecutionProcessor`** (import table parse;
neighbouring thunks 0x14a000 = KeQueryPerformanceCounter, 0x14a010 = KeGetCurrentIrql). Both loops
load it via `adrp x25/x21,#0x14a000` + `ldr x8,[x, #8]` (0x1d0e4/0x1d0fc and 0x1d14c/0x1d168) [F].

### 1.3 Iteration-count semantics (the core of "value = timeout")

[F] Per invocation of a loop, the counter starts at 0; every iteration executes exactly one
`KeStallExecutionProcessor(1)` and increments the counter after the stall; the loop exits when the
counter is no longer `< N` (N = w24) or when the success condition is met. Therefore:

- maximum iterations per loop = **N**, i.e. at most **N** calls to `KeStallExecutionProcessor(1)`;
- loop2 performs at most **N MMIO reads of RBBM_STATUS** (`GPU+0x840`, GPU register 0x210);
- loop1 performs at most **N MMIO reads of CP_RB_RPTR** (`GPU+0x2018`, GPU register 0x806) and
  N write/read pairs to driver memory `[queue+4]` (not MMIO).

[F-DOC] `KeStallExecutionProcessor(NumberOfMicroseconds)` stalls the caller for **at least** the
requested number of microseconds (plus call/loop overhead). Combined with [F] above, N is a
loop-iteration limit whose intended floor is N microseconds:
**N = 500,000 -> nominal >= 0.5 s per loop; x10 N = 5,000,000 -> nominal >= 5.0 s per loop.**
The actual wall time is strictly larger than nominal (MMIO read + loop overhead per iteration).
The observed timings in §4.2 show the overhead is not negligible on this path.

[F] Unsigned-compare safety: `cmp w21,w24; b.lo` treats the limit as unsigned 32-bit; any N up to
0xFFFFFFFE behaves predictably; N = 5,000,000 (0x004C4B40) is far below 2^31 = 0x80000000 and positive
in both signed and unsigned readings. There is no multiply/shift of the value, no other consumer
[F single xref], so no additional range constraint.

### 1.4 Success/failure structure (relevant for risk and kd plan)

[F] One invocation of `FUN_14001d0b0` can time out in **at most one** loop:
loop1 timeout -> log 0x1e5e -> `return 0` directly (loop2 not entered); loop1 success -> loop2;
loop2 success -> `return 1`; loop2 timeout -> log 0x1e72 -> `return 0`.
So patching the shared literal adds at most one x10 timeout stall per invocation, not two in series.
(With the ring pointer `[ctx+0x12c8] == 0` loop1 is skipped and only loop2 runs [F].)

---

## 2. Value choice and the factor verdict (x10 vs x5)

### 2.1 Arithmetic / encoding

| item | x1 (base) | x5 | x10 (declared P2 artifact) |
|---|---|---|---|
| decimal | 500,000 | 2,500,000 | 5,000,000 |
| hex | 0x0007A120 | 0x002625A0 | 0x004C4B40 |
| little-endian bytes | `20 a1 07 00` | `a0 25 26 00` | `40 4b 4c 00` |
| < 2^31 (unsigned compare) | yes | yes | yes |
| nominal loop timeout | >=0.5 s | >=2.5 s | >=5.0 s |

[F] The declared artifact `out/qcdxkm8250-s4a-p2.unsigned.sys` (sha256 `d9dbf692...`) has exactly
0x1d1b8: `20 a1 07 00 -> 40 4b 4c 00` (x10); a whole-file diff vs base is only 8 bytes (literal +
PE checksum + zeroed security directory), code bytes and the `ldr w24` instruction unchanged
(`PATCH-P2.txt`, `VERIFY.md`, independent T2/T3). No code/NOP patch is involved.

### 2.2 Why "nominal 5 s" is a lower bound, not the expected stall (important!)

[F] Ring-log records carry a QPC timestamp taken by `FUN_140009d60` (`KeQueryPerformanceCounter`)
inside the logger `FUN_1400107d8` (`qcdxkm8250.c:11824-11904`, `:6784-6805`); record layout
`<QIIIIIIII>` = ts, seq, callerRVA, 5 args, log-id (decoder script `res_ring.py`, same layout as
`data\xe\elish-gpu\tools\qcdx-ring-decode.py`).
[F] Device QPC frequency = **19,200,000 Hz**: derived from 3,747 timestamped QPC pairs in
`work\runs\sleep-night-20261107\elishnt.log` (`T=...Z ... qpc=0x...`): 29,368.245 s / 563,896,081,098
ticks -> 19,200,878 Hz implied, median per-interval 19,200,008 Hz (`res_qpc.py`). 1 tick = 52.083 ns.

[F] Decoded failing runs:

- **s4a** (`work\runs\gpu-s4a-20261105-ring.bin`, module base low32 0xb5a50000):
  seq79 log `0x1183` ts=c8b08ec9  ->  seq83 log **`0x1e72`** ts=ce7167b3:
  **delta 96,524,522 ticks = 5.027 s**; log `0x1e72` arg1 = `0x800005` (RBBM_STATUS at timeout,
  matches `qcdxkm8250.c:19845`); the next record `0x10fb` (seq84) is +1,602,587 ticks = 83.5 ms later.
- **e4** (`work\runs\gpu-e4-20261105-ring.bin`, base low32 0x17430000):
  seq82 log `0x289e` ts=b9beb0d2 -> seq85 log **`0x1e5e`** ts=be06a578:
  **delta 71,824,550 ticks = 3.740 s**; arg1 = `0x800005`; `0x1e5e`->`0x10fb` = 15 ticks = 0.78 us.

Interpretation: in s4a the span from the last "resource/model" log to the loop2 timeout **already
lasts 5.03 s** on the unpatched build; that span contains reglists + SQE copy/CP-init + loop1
(passed, iteration count unknown) + loop2's full 500,000 iterations. In e4 the span from the reglist
failure to the loop1 timeout lasts 3.74 s and contains SQE copy/CP-init + loop1's full 500,000
iterations. Therefore:

- [F] loop2 at x1 performs necessarily 500,000 iterations, each with a `KeStallExecutionProcessor(1)`
  call (>=1 us each) -> its wall time is **>= 0.5 s**;
- [F] loop2's wall time is also **<= 5.03 s** (it is inside that observed span);
- [F] consequently the x10 loop2 stall (5,000,000 equal-cost iterations) is bounded by
  **>= 5 s and <= ~50 s** (10x the observed span).
- [H] Timing inference: assuming the non-loop CP-init work is roughly equal in both runs, the
  difference 5.03 - 3.74 = 1.29 s is loop1's passed iterations in s4a plus reglist work; with
  loop1 <= 500,000 iterations this suggests an effective per-iteration cost of ~2.6-7.5 us,
  i.e. the x1 loop2 already costs ~1.3-3.7 s and **x10 would be ~13-37 s**, not 5 s.
  This is a hypothesis: loop1's actual iteration count and the exact non-loop work are not logged,
  so the safe statement for the report is the [F] interval [5 s, ~50 s] with a likely zone 13-37 s.

Additional caveat: the loop is bounded — even if RBBM never idles, loop2 exits after N iterations,
logs `0x1e72`, and start fails with Code 43; there is no infinite hang *from this patch* [F from
loop structure]. The risk is the *duration* of a PASSIVE-thread busy stall, not a new deadlock.

### 2.3 Recommendation

**Recommend x5 (0x002625A0) as the primary diagnostic factor; x10 is only conditionally acceptable.**

Justification:
1. Diagnostic goal is "slow vs stuck". If RBBM refuses to idle for the current >=0.5-5 s window, it is
   most likely stuck (B7/ME_INIT-class root cause); x5 already multiplies the window 5x in the same
   units and (given the likely >1 us per-iteration cost) gives a real window of ~2.5 s to ~25 s.
2. x10 doubles the worst-case stall vs x5 (bounded by up to ~50 s) while adding little diagnostic
   value over x5 — a one-shot boot with no breakpoints can look like a hang for tens of seconds.
3. The x10 artifact is already produced and verified, and `patch_p2.py` supports
   `--factor 5 --out out/qcdxkm8250-s4a-p2x5.unsigned.sys` (`patch_p2.py:29,318-322`), so switching
   is a cheap re-run + re-verify. If the team chooses to keep x10, REPORT.md must state explicitly:
   "nominal +5 s, real possible stall ~13-37 s (hard bound ~50 s); not a hang; wait for 0x1e72/Code 43".
4. Do **not** go above x10 for this diagnostic; if x10 still logs 0x1e72 with the counter exhausted,
   the answer is "stuck", and further timeout inflation wastes boots.

---

## 3. Blast radius

[F] Only the two loops in `FUN_14001d0b0` are affected, for these independent reasons:

1. The literal has exactly **one** code reference (`ldr w24,#0x1d1b8` @0x1d0d0) in all executable
   sections; no ADRP+ADD/LDR xref, no data pointer, no base relocation [F, corrected scans].
2. `.pdata` covers it only as part of `FUN_14001d0b0` (0x1d0b0-0x1d1c0); it is inline .text padding,
   not a shared `.data` global, so no other function can read it by name/address [F].
3. Both loops use the same `w24` register copy -> both get the x10 limit (intended). No other
   comparisons in the function use the literal [F from disasm: other constants are log arg line
   numbers 0x2af-0x2b8].
4. Nothing else in the file needs rewriting: no branch displacement changes, no relocation, no
   counter size change; loop compare stays unsigned 32-bit [F].
5. `.text` is non-paged, read-only executable per section flags; the patch is a pre-image edit, not a
   runtime write, so no page-protection issue [F].

Consequences:
- **loop1 (CP_RB_RPTR wait) also becomes x10.** In the s4a baseline run loop1 passed quickly (no
  `0x1e5e` in the ring), so normally this changes nothing. But if CP never advances RPTR in a future
  run, the driver now busy-stalls up to ~5-50 s before logging `0x1e5e` (instead of ~0.5-5 s) and
  returning 0 (loop2 is not reached in that case) [F structure + H timing].
- Since at most one loop can time out per invocation (§1.4), worst-case added delay per call is the
  single x10 timeout window, not 2x [F].
- Ring/diagnostic IDs are unchanged (0x1e5e/0x1e72 still logged with the same args) -> kd/ring
  evidence stays comparable with previous runs [F].
- No persistent system state is touched by the patch itself; effect exists only while this driver
  file is loaded (and it is unsigned, i.e. test-only, not installed by T1) [F].

---

## 4. Risks — callers, IRQL, timing, NoC

### 4.1 Callers of `FUN_14001d0b0` (offline xref + .pdata + IAT scan)

[F] Exactly one direct branch to 0x1d0b0 in the whole image: `BL` at **RVA 0x2b45d8**
(file 0x2205d8), inside `FUN_1402b4040` (`.pdata` 0x2b4040-0x2b4618). This is the CP-init core
that writes CP ring/SQE registers and kicks ME_INIT; matches decompile `qcdxkm8250.c:265010`
(`uVar5 = FUN_14001d0b0(param_1); return uVar5;` at the end of the CP init).
[F] No other `BL`/`B` target, no ADRP+ADD function-address materialisation except the ops-table
registration below, no raw VA qword, no DIR64 relocation to it.

[F] `FUN_14001d0b0` is also stored as a function pointer into an internal ops table:
`adrp x8,#0x1d000` @RVA 0x2b72d4 + `add x8,x8,#0xb0` @0x2b72d8 + `str x8,[x0,#0x1240]` @RVA 0x2b72e0,
inside `FUN_1402b7210` (`.pdata` 0x2b7210-0x2b73c0; decompile `qcdxkm8250.c:266802`).
`FUN_1402b7210` itself is referenced by a DIR64 base relocation from a .rdata hardware/block
descriptor table at RVA 0x14d4f8 [F].
[F] Scan result: the ops table slots at ctx+0x11e0..0x12c0 are read and `blr`-called at 49 sites in
the binary (e.g. slot 0x11e0 called from `FUN_1402ac3c0` @0x2ac930), **but there is no load of
`[...,#0x1240]` anywhere** (the only instruction with byte offset 0x1240 is the store above).
=> statically there is no second reachable call site in this image.
[H] Therefore any runtime invocation through ops slot +0x1240 (e.g. by a different component/path not
visible as a fixed-offset load in this binary) cannot be ruled out offline; if it exists, its IRQL is
unknown. No local evidence for such a path was found.

[F] Direct CP-init chain (offline `BL` scan): `FUN_14001d0b0` <- `FUN_1402b4040` (0x2b45d8)
<- `FUN_1402b4be0` (call at 0x2b5444) <- called from `FUN_1402b5c80` (0x2b6120) and
`FUN_1402b6a60` (0x2b6ab0); `FUN_1402b6a60` is called from `FUN_1402b74e0` (0x2b7788).
`FUN_1402b5c80` / `FUN_1402b6a60` / `FUN_1402b74e0` are exactly ops-table slots 0x11e0 / 0x11f8 /
0x1208 written by `FUN_1402b7210`, so this is the adapter hardware-init dispatch path.

[F] Execution context: both kd session logs show the adapter start running in a kernel **system
thread**, not a DPC: stack at the start-failure breakpoint (s4a `work\runs\gpu-s4a-20261105-kd.log:174-182`,
e4 `work\runs\gpu-e4-20261105-kd.log:306-314`):
`qcdxkm8250+0x294800 <- dxgkrnl!DpiDxgkDdiStartDevice+0x8c <- dxgkrnl!DpiFdoStartAdapter+0x900
<- dxgkrnl!DpiFdoStartNonLdaAdapter+0x8c <- dxgkrnl!DpiFdoStartAdapterThreadImpl+0x56c
<- dxgkrnl!DpiFdoStartAdapterThread+0x48 <- nt!PspSystemThreadStartup+0x54 <- nt!KiStartSystemThread+0x24`.
[H] The CP-init/loop executes earlier in that same start sequence (ring log order GMURES ->
ZAP -> SQEBASE -> 0x1e72/0x1e5e -> 0x10fb -> 0x998 -> start-failure stop), so its IRQL is almost
certainly PASSIVE_LEVEL in that system thread; no stack capture *during* the loop exists, so this is
marked [H], not [F].

### 4.2 IRQL / watchdog / system-timeout assessment

- If the loop runs at PASSIVE (most likely, §4.1 [H]): a 5-50 s busy-wait blocks only the adapter
  start thread; other CPUs/threads keep running. It delays GPU device start/boot and looks like a
  hang, but does not by itself bugcheck. Windows DPC watchdog (0x133) applies to long DPС/high-IRQL
  execution, not to a PASSIVE thread [F-DOC rationale, H applicability].
- If any hidden ops-slot invocation ran at DISPATCH_LEVEL or with a spinlock held, a multi-second
  stall could trip the DPC watchdog or stall other CPUs on the lock [H]. No static evidence of such a
  path was found (no `[#0x1240]` reader), so this is a residual unknown, not an observed risk.
- One unpatched observation supports "system survives the stall": in the s4a run the unpatched x1
  loop2 window was already embedded in a 5.03 s span and the system continued to the start-failure
  path and produced a ring dump (no bugcheck) [F from ring + kd log].
- PnP/dxgkrnl have internal timeouts whose exact values are not provable from local files; a
  multi-tens-of-seconds start delay could in principle trip one [H]. Keep the kd session and expect
  the `0x1e72`/`0x10fb`/Code 43 path even in the worst case.

### 4.3 NoC / MMIO exposure risk

[F] loop2 is a **read-only** poll: N MMIO reads of RBBM_STATUS (`GPU+0x840`, reg 0x210); loop1 adds
N reads of CP_RB_RPTR (`GPU+0x2018`, reg 0x806). In the failing runs the reads returned a real
value (`0x800005`), not `0xFFFFFFFF` ("no response"), at timeout (ring arg) [F].
[F] The patch changes the **number** of identical reads (x10: 5,000,000 RBBM reads max) and the
duration, not the access kind/rate: one read per `KeStallExecutionProcessor(1)` iteration, same
address, same ordering, no writes by these loops.
[H] Increased cumulative read count over a longer window increases any hypothetical
long-exposure/NoC effect, but there is no local evidence of read-induced NoC hangs; known project
NoC hazards are writes (RBBM_SECVID_TRUST_CNTL without ZAP) and reads of PDC/IPCC
(`docs\GPU-BRINGUP-V2.md:250-252`). Practical verdict: NoC risk from this patch is low and of the
same kind as the base poll; cannot be proven zero offline.

### 4.4 What cannot be proven offline (must stay [H] in REPORT.md)

1. Actual per-iteration cost of `KeStallExecutionProcessor(1)` + MMIO read on this device (hence the
   true x1/x10 wall time); only bounds [F] and a likely zone [H] are available (§2.2).
2. Exact IRQL of the loop execution and whether any hidden component invokes ops slot +0x1240
   (§4.1).
3. Whether RBBM_STATUS bit31 semantics on A650 is `GPU_BUSY` (bit2 = CP_BUSY is locally documented,
   see §5.2) and the real reason RBBM stays busy (B7/ME_INIT candidate).
4. Whether the x10 window is long enough to observe "slow" behaviour — by definition unprovable
   before the run; that is exactly what the kd run is for.

---

## 5. kd observation plan (distinguish "slow" vs "stuck")

Constraints from project rules: kd attached before boot; <=2 `ba e4`, everything else `bp`; MMIO
only through the driver's mapping (never raw physical reads); one change per boot.
Previous run style: `work\runs\gpu-s4a-20261105-kd.log:134-145`.

### 5.1 Breakpoints (RVA from `lm m qcdxkm8250`; `<base>` = module base)

| # | `bp` RVA | when it hits | what to read |
|---|---|---|---|
| 1 | `0x1d0d8` (after prologue loads) | every CP-init wait entry | `r w24` (should be 0x4c4b40 with x10); `dd @x19 L2` -> queue struct: `[x19+4]` current RPTR, `[x19+8]` expected/target (guard null x19: use `j`/conditional or accept safe dd error) |
| 2 | `0x1d148` | loop2 first iteration (x20 already = GPU base) | `dd @x20+0x840 L1` RBBM_STATUS; `dd @x20+0x2018 L1` CP_RB_RPTR; `dd @x20+0x201c L1` CP_RB_WPTR; `dd @x20+0x2020 L1` CP_SQE_CNTL; optional `dd @x20+0x84c L1` RBBM_STATUS3 (reg 0x213; bit24 SMMU_STALLED_ON_FAULT, `data\share\drv\linux-ref\v6.6\drivers\gpu\drm\msm\adreno\a6xx.xml.h:1501`) |
| 3 | `0x1d17c` | loop2 counter exhausted (timeout path) | `r w19` = iteration count (expect 5,000,000 for x10); `dd @sp+0x10 L1` = last RBBM_STATUS |
| 4 | `0x1d1a0` | loop2 PASS | `.echo L2PASS` (plus ring/INFO log timestamps to measure elapsed) |
| 5 | `0x1d114` | loop1 counter exhausted (timeout path) | `r w21` = iteration count; `dd @sp+0x10 L1` = RBBM_STATUS read at loop1 timeout |
| (6) | `0x1d0b0` | function entry (optional) | `r x0` ctx; time-stamp bracket |
Do **not** put a breakpoint inside the polling body (0x1d0e8/0x1d150): up to 5M hits, unusable.

### 5.2 Why these values answer the question

- RBBM_STATUS mask in code is `tst #0xfffffffe`: only bit0 is ignored; the wait requires bits 1..31
  all zero. Observed at timeout: `0x800005` -> `& ~1 = 0x800004` = **bit2 + bit31**.
  [F] bit2 = `A6XX_RBBM_STATUS_CP_BUSY` (0x4) — local Linux ref
  `data\share\drv\linux-ref\v6.6\drivers\gpu\drm\msm\adreno\a6xx.xml.h:1470-1494` (same map in
  `...xiaomi-elish-r-oss\drivers\gpu\drm\msm\adreno\a6xx.xml.h:506-530`).
  [H] bit31 = GPU busy by A5xx analogy (`a5xx.xml.h:1828 A5XX_RBBM_STATUS_GPU_BUSY_IGN_AHB 0x80000000`);
  the A6xx map locally defines no bit31 for RBBM_STATUS, so bit31 semantics stays [H] (matches
  `docs\GPU-BRINGUP-V2.md:95,110`).
- Interpretation:
  - If with x10 loop2 **passes**: "slow" it is. Record when (ring QPC ts of the pass, or kd `.time`
    bracket) and the iteration count via `w19`-style observation — this gives the real idle latency
    and calibrates cost-per-iteration.
  - If loop2 still logs `0x1e72` with `w19 == 5,000,000` and last RBBM_STATUS still `0x800005`
    (bit2 CP_BUSY set): "stuck". Additional timeout inflation is pointless; the root cause is CP/GPU
    state after ME_INIT (B7 candidate) — revert to x1 and proceed with P1 analysis.
  - If `0x1e5e` appears instead (loop1 timeout): CP never advanced CP_RB_RPTR within the x10 window;
    read `w21` (must equal N) and the RBBM value; this is a different, stronger failure (CP did not
    execute the init command), see `docs\GPU-BRINGUP-V2.md:95,175`.

### 5.3 Measuring elapsed time without adding code

[F] Driver logs carry QPC timestamps (§2.2). After the run, dump and decode all three log rings:
ring base pointers are `DAT_1401c6b80`, `DAT_1401c6c18`, `DAT_1401c6c58` (log levels 0/1/2 set in
`FUN_1400107d8`), sizes at `DAT_1401c6bac`, `DAT_1401c6c48`, `DAT_1401c6bf0`; the level-0 ring was
dumped before with `dq qcdxkm8250+1c6b80 L1` + `.writemem` (`gpu-s4a-20261105-kd.log:185-188`), and
`data\xe\elish-gpu\tools\qcdx-ring-decode.py` decodes it. The level-1/2 (INFO/WARN) rings were **not**
dumped in previous runs; they contain the missing sequence numbers between the error records
(e.g. s4a seq 80-82 between `0x1183` seq79 and `0x1e72` seq83) and therefore likely brackets the loop2
start, giving the exact loop duration from two QPC timestamps (QPC = 19.2 MHz [F]).
Command sketch (kd):
```
lm m qcdxkm8250
dq qcdxkm8250+0x1c6b80 L1      ; L0 ring base ptr
dq qcdxkm8250+0x1c6c18 L1      ; L1 ring base ptr
dq qcdxkm8250+0x1c6c58 L1      ; L2 ring base ptr
; then per pointer: .writemem <file> <ptr> L?<size dwords>
```
Then on the PC: `python res_ring.py <ring.bin> <module_base_low32_hex>` and compare ts (19.2 MHz)
of the records around `0x1e72`/`0x1e5e`. If no INFO record is adjacent, use kd `.time` bracketing at
breakpoints 1 and 4/3 as a coarse fallback [H resolution].

### 5.4 Pass/fail decision table for the boot

| observation | conclusion | next |
|---|---|---|
| no `0x1e72`, no `0x1e5e`, no `0x10fb`; CP proceeds | slow RBBM idle; x10 fixed the symptom | record idle latency from ring ts; next step = normal start verification; consider making x5 permanent only after root-cause |
| `0x1e72` with full iteration count and RBBM `0x800005` | stuck; not a timing issue | revert to x1; attack B7 (ME_INIT A690/A650 data lists) / CP state, not the timeout |
| `0x1e5e` (loop1) with RBBM `0x800005` | CP did not make progress at all | prior E4-class failure; check SQE copy/CP_SQE_CNTL/reglist, not the timeout |
| `0x10fb` start failure without either timeout log | CP init failed later/differently; the wait loops did not cause it | read the failure log path and ring |

---

## 6. Rollback

[F] This task (T1) changed no binary, no registry, no service, no device state: only `RESEARCH.md`,
`PROGRESS.md`, and read-only analysis scripts (`res_*.py`) were written in the workspace.
[F] P2 is a two-stage pipeline artifact only: `out/qcdxkm8250-s4a-p2.unsigned.sys` is **unsigned** and
not installed; base copy `qcdxkm8250-s4a.base.sys` sha256 stays
`1b88c001...`; the deployed signed original `C:\elish-pc\work\dev\signed\qcdxkm8250-s4a.sys`
is untouched (T3 re-checked its sha256).
[F] Rollback of the *test* (executed later by whoever deploys): restore the previously signed s4a
file (same sha256) / keep `QCDX Start=4`; no persistent change exists to undo; the unsigned artifact
can simply be discarded. Deploy/sign procedure and cat-file details are out of scope for T1 and
belong to the Lead's process (signing was not performed here).
[H] Since the patch only changes a literal inside an unsigned test image, a failed boot with the
patched file cannot leave persistent corruption; the only lasting artifact would be the driver file
itself if someone installs it, which is exactly what rollback (restore signed s4a) handles.

---

## 7. Fact vs Hypothesis (consolidated)

### [F] Facts (local bytes / local docs, reproducible)

1. Base identity and PE layout: sha256 `1b88c001...`, size 0x2c5d00, PE32+ ARM64, imagebase
   0x140000000, `.text` RVA 0x2000/raw 0x600/size 0x147e00, non-paged (`0x68000020`); `.pdata` 3057
   entries; cert dir file 0x2c5400..0x2c5d00 -> file end.
2. Literal: RVA 0x1d1b8 / file 0x1b7b8 = 0x0007a120 (500,000), inline `.text` padding after `ret`,
   before next function at 0x1d1c0.
3. Exactly one reference to it: `ldr w24,#0x1d1b8` @RVA 0x1d0d0, word 0x18000758 (LDR-literal);
   0 ADRP+ADD/LDR xrefs (corrected mask), 0 data pointers, 0 relocations (scripts `res_analysis.py`,
   `res_graph2.py`).
4. `FUN_14001d0b0`: `.pdata` range 0x1d0b0-0x1d1c0; decompile `qcdxkm8250.c:19819-19860`; disasm
   loops: loop1 RPTR poll (`GPU+0x2018`) with log id 0x1e5e (@0x1d138), loop2 RBBM poll
   (`GPU+0x840`) with `tst #0xfffffffe` and log id 0x1e72 (@0x1d194); both use the same w24 limit
   (`cmp w21,w24` @0x1d10c, `cmp w19,w24` @0x1d174, `b.lo`).
5. IAT slot 0x14a008 = HAL.dll!KeStallExecutionProcessor; each iteration of both loops calls it once
   through `adrp #0x14a000` + `ldr [x,#8]` + `blr` (@0x1d0e4/0x1d0fc/0x1d104 and
   0x1d14c/0x1d168/0x1d16c).
6. Iteration semantics: at most N iterations per loop, N KeStall(1) calls, N RBBM_STATUS MMIO reads
   in loop2, N RPTR MMIO reads in loop1; unsigned compare, N=5,000,000 safe.
7. One invocation times out in at most one loop: loop1 timeout returns 0 before loop2; loop2
   success/fail -> return 1/0.
8. Callers: one direct `BL` @RVA 0x2b45d8 in `FUN_1402b4040` (CP-init core; decompile 265010);
   one function-pointer store at `[ctx+0x1240]` @RVA 0x2b72e0 in `FUN_1402b7210` (decompile 266802);
   FUN_1402b7210 referenced from .rdata RVA 0x14d4f8 via DIR64 reloc; NO `ldr [#0x1240]` reader in
   the image; direct CP-init chain to `FUN_1402b5c80`/`FUN_1402b6a60`/`FUN_1402b74e0` ops slots.
9. Start path is a kernel system thread at PASSIVE: dxgkrnl!DpiFdoStartAdapterThread ->
   ...DpiDxgkDdiStartDevice (kd stacks s4a log:174-182, e4 log:306-314); ring order shows the CP-init
   loop runs inside that start sequence.
10. Ring log format/timestamps: 0x28-byte `<QIIIIIIII>` records, ts from KeQueryPerformanceCounter
    (`qcdxkm8250.c:6784-6805`, `:11824-11904`); device QPC = 19.2 MHz derived from
    `work\runs\sleep-night-20261107\elishnt.log` pairs (19,200,008 Hz median).
11. Observed timing: s4a 0x1183->0x1e72 = 96,524,522 ticks = 5.027 s, 0x1e72 arg=0x800005;
    e4 0x289e->0x1e5e = 71,824,550 ticks = 3.740 s, 0x1e5e arg=0x800005; e4 0x1e5e->0x10fb = 0.78 us.
12. RBBM bit2 = CP_BUSY from local A6xx generated header (a6xx.xml.h:1470-1494); the driver ignores
    only bit0; `0x800005 & ~1 = 0x800004` = bit2+bit31; bit31 has no A6xx local definition.
13. Patch scope of the declared x10 artifact (T2/T3): single 4-byte literal change + PE checksum +
    zeroed security directory only; no code bytes; verified PASS independently.

### [H] Hypotheses / unproven (must be flagged as such in REPORT.md)

1. Effective per-iteration cost is >1 us (likely ~2.6-7.5 us) because the observed 3.74-5.03 s spans
   already contain one full 500k-iteration loop each; therefore the real x10 stall is ~13-37 s
   (hard bound [5 s, ~50 s]) rather than the nominal 5 s. Assumes comparable non-loop work between
   runs and unknown loop1 iteration counts.
2. The loop executes at PASSIVE_LEVEL in the dxgkrnl adapter-start system thread (no stack capture
   inside the loop; strong inference from the start-path stacks and ring ordering).
3. No hidden caller invokes ops slot +0x1240 (static scan finds none); if one exists, its IRQL and
   frequency are unknown.
4. RBBM_STATUS bit31 = "GPU/CP busy" (A5xx analogy); the actual reason RBBM stays busy after ME_INIT
   (root cause of 0x1e72) is not a timeout issue; main candidate is the A690-vs-A650 ME_INIT data
   lists (B7), per `docs\GPU-BRINGUP-V2.md:110` and `work\mimo\gpu-e4.report.md`.
5. Loop1's x10 budget also raises the worst-case RPTR-wait stall (no observed impact in s4a because
   loop1 passed), with the same ~[5 s, ~50 s] bound.
6. Whether any host-side PnP/dxgkrnl/boot timeout fires during a multi-tens-of-seconds PASSIVE stall
   (no local source for those timeout values).
7. Increased cumulative MMIO read count (5M RBBM reads) has no NoC/interconnect side effect; no local
   evidence of read-induced hangs, but not provable offline.

---

## 8. Reproduction / artifact appendix

Workspace-only scripts (read-only analysis; nothing outside the workspace is modified):

| script | purpose |
|---|---|
| `recon.py` (pre-existing, Lead) | initial recon; **ADRP mask is buggy** `(w & 0x9f00001f)` — do not cite its ADRP result |
| `res_analysis.py` | identity/import/IAT/literal/xref(ADRP+LDR-literal)/0x7a120 copies/direct callers/ops-slot scans |
| `res_graph.py`, `res_graph2.py`, `res_graph3.py`, `res_graph4.py` | caller chains, corrected ADRP scans, .rdata block table, ops-slot readers/blr, KeStall sites, StartDevice callee lists |
| `res_ring.py` | decode qcdx level-0 ring dumps (ts/seq/callerRVA/args/log-id), QPC deltas |
| `res_qpc.py` | derive QPC frequency from a log that prints both ISO time and qpc value (19.2 MHz) |

Key local references used:

- `C:\elish-pc\docs\GPU-BRINGUP-V2.md:95,110,175` — blocker B8: loop2 1e72, RBBM 0x800005, P2 as
  diagnostic only, "do not NOP loop2"; `:250-252` NoC/0x101 hazards.
- `C:\elish-pc\data\xe\elish-gpu\work\qcdxkm8250.c:19819-19860` — decompiled `FUN_14001d0b0`;
  `:11824-11904`, `:6784-6805` — ring logger & timestamp; `:264840-265017` — CP init/FUN_04040;
  `:266786-266825` — ops-table registration.
- `C:\elish-pc\work\runs\gpu-s4a-20261105-kd.log:134-145,173-182,185-188` — bp set, stack, ring dump.
- `C:\elish-pc\work\runs\gpu-s4a-20261105-ring.bin`, `work\runs\gpu-e4-20261105-ring.bin` — decoded
  ring evidence with QPC timestamps.
- `C:\elish-pc\work\runs\sleep-night-20261107\elishnt.log` — QPC frequency calibration source.
- `C:\elish-pc\data\share\drv\linux-ref\v6.6\drivers\gpu\drm\msm\adreno\a6xx.xml.h:1470-1501` —
  RBBM_STATUS bit map (CP_BUSY=0x4, STATUS3 SMMU_STALLED_ON_FAULT=0x01000000);
  `...\a5xx.xml.h:1828` — GPU_BUSY bit31 analogy.
- `C:\elish-pc\work\dev\gpu-qcdx-p2\PATCH-P2.txt`, `VERIFY.md`, `out/p2-record.json` — x10 artifact
  identity/proof, and `patch_p2.py:29,318-322` — `--factor`/`--value`/`--out` override for x5.
