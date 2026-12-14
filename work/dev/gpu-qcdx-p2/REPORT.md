# REPORT — P2: diagnostic timeout patch for qcdx (`DAT_14001d1b8`, RVA `0x1d1b8`), NOT applied to device

**Task.** Prepare binary patch **P2** for `qcdxkm8250-s4a.sys` that increases the CP/RBBM wait
timeout constant `DAT_14001d1b8` (RVA `0x1d1b8`) in order to get a diagnostic window for
blocker **B8** — loop2 failure `0x1e72`, `RBBM_STATUS=0x800005`
(`docs/GPU-BRINGUP-V2.md:95,110,175`). Loop2 must not be removed/NOP'ed; the patch is
diagnostic only.
**The driver was NOT installed, NOT signed, and NOT run. No device/ssh/adb/fastboot/kd access
was performed. The host PC was not modified.**

Team G3 (lead, researcher, patcher, verifier). Workspace: `C:\elish-pc\work\dev\gpu-qcdx-p2`.
Deliverables: `patch_p2.py`, `verify_p2.py`, `out/*.unsigned.sys`, `PATCH-P2*.txt`,
`RESEARCH.md`, `VERIFY*.md`, `REPORT.md` (this file).

---

## 1. TL;DR

- The constant is **`0x0007a120` = 500,000**, an **inline literal inside `.text`** at RVA
  `0x1d1b8` / file offset `0x1b7b8`, loaded once by `ldr w24,#0x1d1b8` (RVA `0x1d0d0`).
- It is the **iteration limit of two polling loops** in `FUN_14001d0b0` (RVA `0x1d0b0`); each
  iteration calls `HAL!KeStallExecutionProcessor(1)` and does one GPU MMIO read. **One literal
  drives both loops** (loop1 = `CP_RB_RPTR`, log id `0x1e5e`; loop2 = `RBBM_STATUS`, log id
  `0x1e72`).
- A **single 4-byte** change is sufficient and safe statically: `20 a1 07 00` →
  `40 4b 4c 00` (x10 → 5,000,000) — **no code bytes, no NOP, no relocation, no branch change**.
- **Important timing finding:** "5 s" is only the *nominal lower bound*. Ring-log QPC evidence
  (19.2 MHz) shows the **unpatched x1 loop2 timeout already sits inside a 5.027 s span**, so
  the real x10 stall is bounded **[5 s, ~50 s]** (**[H]** likely ~13–37 s). A second, safer
  artifact with **x5** (`0x002625A0`) was therefore built and verified as the *recommended*
  diagnostic variant; the x10 artifact mandated by the task spec is also delivered and verified.
- Both artifacts are unsigned, certificate-stripped, PE-checksum-correct, and verified to differ
  from the base **only** in the declared spans (literal + checksum + zeroed security directory).

---

## 2. Base file identity (FACT)

| Item | Value | Evidence |
|---|---|---|
| Source (deployed, signed) | `C:\elish-pc\work\dev\signed\qcdxkm8250-s4a.sys` | file |
| SHA-256 | `1b88c001febcd25a6647474f60284b71635a267eaf44c915ebbff6543ee1fd35` | file hash |
| SHA-1 | `460a6adb796e9cb3cc41595af2aa985fe90e14f0` | file hash |
| Size | `2907392` = `0x2c5d00` | file |
| Working copy (read-only) | `qcdxkm8250-s4a.base.sys`, bit-identical | workspace |
| Docs consistency | qcdx s4a sha256 `1B88C001…` | `docs/GPU-BRINGUP-V2.md:294` |

PE layout **[F]** (parsed from file): PE32+ ARM64 (machine `0xAA64`), `e_lfanew=0xf8`,
ImageBase `0x140000000`, 10 sections, checksum field at file `0x150`, security dir
(DataDirectory[4]) at file `0x1a0` = `(0x2c5400, 0x900)`; the certificate is the last thing in
the file and ends exactly at EOF (`0x2c5400+0x900 = 0x2c5d00`); last raw section ends at
`0x2c5400`.
Cross-check **[F]**: deployed signed s4a differs from the earlier pipeline artifact
`work\dev\d6-gpu-s4\out\qcdxkm8250.s4a-unsigned.sys` only in the checksum dword and the
security-dir size field → it really is the s4a variant (s4a patch byte `09 00 00 14` at RVA
`0x2b5594` is present in the deployed file).

---

## 3. The constant: location, semantics, and safe increase (FACT)

### 3.1 Location — inline `.text` literal, not a `.data` global

`DAT_14001d1b8` (decompiler name, `qcdxkm8250.c:19831`) is **inline data at the end of
`FUN_14001d0b0`**, in `.text` inter-function padding:

| RVA | file off | bytes | meaning |
|---|---|---|---|
| `0x1d1b8` | `0x1b7b8` | `20 a1 07 00` | `0x0007a120` = **500,000** (the loop limit) |
| `0x1d1bc` | `0x1b7bc` | `00 00 00 00` | alignment padding |

- `.text`: RVA `0x2000`, raw `0x600`, raw size `0x147e00`; preceding dword at `0x1d1b4` is
  `ret` (`d65f03c0`); next function starts at `0x1d1c0`. `.pdata` entry: begin `0x1d0b0`, next
  `0x1d1c0` (region `0x110` = 264 code bytes + literal + pad). `.text` is non-paged
  (`MEM_EXECUTE|MEM_READ|MEM_NOT_PAGED`). **[F]**
- **Exactly one reference** to the literal in the whole image: `ldr w24, #0x1d1b8` at RVA
  `0x1d0d0`, word `0x18000758` (imm19 `0x3a` → target `0x1d0d0+0xe8 = 0x1d1b8`). Corrected scans:
  **1** LDR-literal xref, **0** ADRP+ADD/ADRP+LDR xrefs, **0** data pointers/relocations. **[F]**
  *Caveat:* the initial `recon.py` used an ADRP mask that included Rd bits and could never
  match a real ADRP; the "0 ADRP refs" conclusion was re-proven with the corrected mask
  (`res_graph2.py`). Do not cite the buggy scan itself.

### 3.2 Two loops, one limit (disassembly of `FUN_14001d0b0`, RVA `0x1d0b0`)

```
1d0cc ldr x19,[x20,#0x12c8]     ; ring/queue struct, NULL => skip loop1
1d0d0 ldr w24,#0x1d1b8          ; <== ONLY reader of the literal; w24 = N
1d0d4 cbz x19,#0x1d144          ; no queue -> loop2 directly
; --- loop1: wait CP_RB_RPTR == expected ---
1d0e8 ldr w8,[x23,#0x2018]      ; MMIO: CP_RB_RPTR (GPU+0x2018)
1d0ec str w8,[x19,#4]           ; current RPTR to driver memory
1d0f0 ldr w9,[x19,#4]
1d0f4 cmp w9,w22                ; expected [ring+8]
1d0f8 b.eq #0x1d144             ; matched -> loop2
1d0fc ldr x8,[x25,#8]           ; IAT 0x14a008 = HAL!KeStallExecutionProcessor
1d100 mov w0,#1
1d104 blr x8                    ; KeStallExecutionProcessor(1)
1d108 add w21,w21,#1
1d10c cmp w21,w24               ; unsigned limit
1d110 b.lo #0x1d0e8
1d118 ldr w8,[x8,#0x840]        ; timeout: read RBBM_STATUS
1d138 mov w0,#0x1e5e            ; log id 0x1e5e, arg = RBBM_STATUS
; --- loop2: wait (RBBM_STATUS & 0xfffffffe) == 0 ---
1d150 ldr w8,[x20,#0x840]       ; MMIO: RBBM_STATUS (GPU+0x840)
1d160 tst w9,#0xfffffffe        ; only bit0 ignored
1d164 b.eq #0x1d1a0             ; idle -> return 1
1d168 blr x8                    ; KeStallExecutionProcessor(1)
1d170 add w19,w19,#1
1d174 cmp w19,w24               ; the SAME w24 limit
1d178 b.lo #0x1d150
1d194 mov w0,#0x1e72            ; log id 0x1e72, arg = last RBBM_STATUS
1d19c mov w0,#0                   ; return 0 (failure)
```

**[F]** both `cmp …,w24` instructions share the single value loaded at `0x1d0d0`; the compare is
unsigned (`b.lo`). **[F]** `IAT slot RVA 0x14a008 = HAL.dll!KeStallExecutionProcessor`
(import table: HAL.dll descriptor, ILT thunk RVA `0x3583e0`; neighbours `KeQueryPerformanceCounter`
@`0x14a000`, `KeGetCurrentIrql` @`0x14a010`). **[F]** at most **one** loop can time out per
invocation: loop1 timeout logs `0x1e5e` and returns 0 *before* loop2; loop2 timeout logs `0x1e72`
and returns 0; success returns 1.

### 3.3 Semantics of the value

`N` = maximum loop iterations. Each iteration = 1× `KeStallExecutionProcessor(1)` (stalls at
least 1 µs **[F-DOC]**) + 1 MMIO read. Hence:

| | x1 (base) | x5 variant | x10 (task spec) |
|---|---|---|---|
| decimal | 500,000 | 2,500,000 | 5,000,000 |
| hex | `0x0007a120` | `0x002625a0` | `0x004c4b40` |
| LE bytes | `20 a1 07 00` | `a0 25 26 00` | `40 4b 4c 00` |
| nominal (lower bound) | ≥ 0.5 s | ≥ 2.5 s | ≥ 5.0 s |
| < 2^31 (unsigned) | yes | yes | yes |
| max MMIO reads (loop2) | 500,000 | 2,500,000 | 5,000,000 |

**How to increase safely (answer to task question 1).** Only this 4-byte literal needs to
change; there is no code/relocation/branch consequence, the compare is unsigned 32-bit, and any
`1 ≤ N < 2^31` is legal. x5/x10 stay far below 2^31. The *real* risk is not arithmetic but
**wall time** — see §5. Do not go beyond x10 for this diagnostic.

---

## 4. Callers / execution context (FACT / HYPOTHESIS)

- **[F]** Sole direct call: `BL` at **RVA `0x2b45d8`** inside `FUN_1402b4040` (the CP-ring/SQE
  init core), matching `qcdxkm8250.c:265010`
  (`if (FUN_14001a910(param_1)!=0) { uVar5 = FUN_14001d0b0(param_1); return uVar5; }`).
- **[F]** Also stored as a function pointer into an internal adapter ops table at
  `[ctx+0x1240]`: `adrp x8,#0x1d000` @RVA `0x2b72d4` + `add x8,x8,#0xb0` @`0x2b72d8` +
  `str x8,[x0,#0x1240]` @RVA `0x2b72e0`, inside `FUN_1402b7210` (`qcdxkm8250.c:266802`).
  Static scan finds **no `ldr [#0x1240]` reader** anywhere in the image → no second statically
  reachable call site. **[F]**
- **[F]** CP-init chain: `FUN_14001d0b0` ← `FUN_1402b4040` ← `FUN_1402b4be0` ←
  `FUN_1402b5c80` / `FUN_1402b6a60`; these are themselves ops-table slots `0x11e0`/`0x11f8`
  filled by `FUN_1402b7210`.
- **[H]** Execution context: kd start-failure stacks show the adapter start in a kernel
  **system thread** (`dxgkrnl!DpiDxgkDdiStartDevice` ← `DpiFdoStartAdapterThread` ←
  `nt!PspSystemThreadStartup`, `work\runs\gpu-s4a-20261105-kd.log:174-182`, e4 log `:306-314`);
  the wait loops run inside that sequence, so **almost certainly PASSIVE_LEVEL**. No stack
  capture *inside* the loop exists.
- **[F]** In `FUN_1402b4040` the wait is preceded by CP register programming:
  `[GPU+0x2000]/[+0x2004]`, `[+0x2008]`, `[+0x2010]/[+0x2014]`,
  `CP_SQE_CNTL [GPU+0x2020] |= 1` (`qcdxkm8250.c:264886`), then `FUN_14001a910` writes
  `CP_RB_WPTR [GPU+0x201c]` (`:18325`); the wait polls `CP_RB_RPTR [GPU+0x2018]` and
  `RBBM_STATUS [GPU+0x840]` — exactly the register set named in `docs/GPU-BRINGUP-V2.md:95`.

---

## 5. Timing: nominal vs real (key finding — mixed FACT/HYPOTHESIS)

Ring-log records carry QPC timestamps (`qcdxkm8250.c:6784-6805`, `:11824-11904`); record layout
`<QIIIIIIII>` (ts, seq, callerRVA, args…, log-id). Device QPC frequency = **19,200,000 Hz**
(1 tick = 52.083 ns), derived from 3,747 timestamped pairs in
`work\runs\sleep-night-20261107\elishnt.log`. **[F]**

Decoded failing runs (independently re-decoded by the Lead with `res_ring.py`) **[F]**:

- **s4a** (`work\runs\gpu-s4a-20261105-ring.bin`): seq79 log `0x1183` (callerRVA `0x2b558c`)
  ts = `0xc8b08ec9` → seq83 log **`0x1e72`** (callerRVA `0x1d19c`, arg1 `0x800005`)
  ts = `0xce7167b3`: **Δ = 96,524,522 ticks ≈ 5.027 s**. Next record `0x10fb` +83.5 ms.
- **e4** (`work\runs\gpu-e4-20261105-ring.bin`): seq82 log `0x289e` (callerRVA `0x2b87c0`)
  ts = `0xb9beb0d2` → seq85 log **`0x1e5e`** (callerRVA `0x1d140`, arg1 `0x800005`)
  ts = `0xbe06a578`: **Δ = 71,824,550 ticks ≈ 3.740 s**.

Interpretation:

- **[F] bounds:** the x1 loop2 timeout on s4a is *inside* a 5.027 s span containing CP-init work
  + loop1 (passed) + the full 500,000 loop2 iterations. Therefore x1 loop2 wall time is
  `[0.5 s, 5.03 s]` and the **x10 loop2 stall is bounded `[5 s, ~50 s]`** (10×). Same bound
  applies to loop1 (x1 `[0.5 s, 3.74 s]` → x10 `[5 s, ~37 s]`). **[F]**
- **[H] likely zone:** if non-loop work is comparable between the s4a/e4 runs, the difference
  (5.03 − 3.74 = 1.29 s) plus a full loop1 suggests an effective per-iteration cost of
  ~2.6–7.5 µs, i.e. x1 loop2 already costs ~1.3–3.7 s and **x10 would be ~13–37 s, x5 ~6–18 s**.
  This is an inference (loop iteration counts are not logged).
- **[F]** the loop is *bounded*: if RBBM never idles, loop2 still exits after N iterations and
  logs `0x1e72`; there is no infinite hang *caused by this patch*. The risk is the *duration* of
  a PASSIVE busy-stall (looks like a hang), not a new deadlock.

**Consequence for the artifact choice:** the task-spec example x10 is statically safe but
time-risky. The team therefore delivers **two verified artifacts**:

| artifact | patch | nominal | real (bounded / likely) | role |
|---|---|---|---|---|
| `out/qcdxkm8250-s4a-p2.unsigned.sys` | x10 `0x004c4b40` | ≥5.0 s | **[5 s, ~50 s]** / ~13–37 s [H] | mandated task-spec variant |
| `out/qcdxkm8250-s4a-p2x5.unsigned.sys` | x5 `0x002625a0` | ≥2.5 s | **[2.5 s, ~25 s]** / ~6–18 s [H] | **recommended** diagnostic variant |

If the x10 boot "hangs" for tens of seconds, **that is expected, not a crash** — wait for
`0x1e72`/`0x1e5e` or Code 43. Do not inflate the timeout further (if x10 still logs `0x1e72`
with the counter exhausted, the answer is "stuck", and the next step is root-cause P1/ME_INIT,
not a longer timeout).

---

## 6. Output artifacts (FACT — verified)

### 6.1 Declared x10 artifact (task spec)

| Item | Value |
|---|---|
| file | `out/qcdxkm8250-s4a-p2.unsigned.sys` |
| size | `2905088` = `0x2c5400` |
| SHA-256 | `d9dbf6924043007ef42e4846d765d561e1fcdb5908fc12c2814012c820b0a83d` |
| SHA-1 | `bb979c1fa1ff418a7a5d5b9142869cdaf439ad52` |
| patch | file `0x1b7b8` (RVA `0x1d1b8`): `20 a1 07 00` → `40 4b 4c 00` (`0x7a120`→`0x4c4b40`, x10) |
| PE checksum | `0x002c8b8f` → `0x002cf451` (field `0x150`) |
| cert | overlay `0x2c5400..0x2c5d00` (2304 B) removed; security dir `0x1a0` zeroed |
| function | 264 code bytes unchanged (sha256 of body `3c1d9052…c3acb70`); `ldr w24` word `0x18000758` intact |

### 6.2 Recommended safer x5 variant

| Item | Value |
|---|---|
| file | `out/qcdxkm8250-s4a-p2x5.unsigned.sys` |
| size | `2905088` = `0x2c5400` |
| SHA-256 | `de3e58a79f95d971d76e37fb457ebf16105a5a16bac8f60429030aed24e22469` |
| SHA-1 | `1ed9cf09f442198b99f0739f6bb409bf31e7d593` |
| patch | `20 a1 07 00` → `a0 25 26 00` (`0x7a120`→`0x2625a0`, x5) |
| PE checksum | `0x002c8b8f` → `0x002cce8b` |

Byte-exact diff vs base over `[0,0x2c5400)` is **8 differing bytes only** for each artifact:
literal 3 bytes (`0x1b7b8..0x1b7ba`), PE checksum 2 bytes (`0x150,0x151`), zeroed security dir
3 bytes (`0x1a1,0x1a2,0x1a5`). **No code/instruction byte differs.** **[F]** — independent
`verify_p2.py` PASS (10/10, exit 0) for the x10 artifact (`VERIFY.md`); the x5 variant was
independently verified with the same tool (extended backward-compatibly with
`--artifact/--factor/--declaration` flags): **10/10 PASS, exit 0** (`VERIFY-x5.md`).
Determinism: re-running `patch_p2.py` (x10 or `--factor 5`) reproduces byte-identical output.
**Final Lead acceptance re-run:** `python verify_p2.py` → PASS (exit 0) on x10 and
`python verify_p2.py --factor 5 …` → PASS (exit 0) on x5; both artifacts coexist, base and
signed original unchanged. **[F]**

Declarations: `PATCH-P2.txt` (x10) and `PATCH-P2-x5.txt` (x5), plus machine-readable
`out/p2-record.json`.

Build: `patch_p2.py` (base SHA-256 guard, on-source function verification incl. single xref,
section-mapped RVA write, cert strip, checksum recompute, self-check, `--factor/--value/--out`
overrides, workspace-path guard). Style follows `work\dev\qcpep-merged\merge.py` and
`work\dev\d6-gpu-s4\tools\patch.py`.
Verify: `verify_p2.py` (own struct PE parser + own PE-checksum, not trusting the patcher).

---

## 7. What to look for in kd (diagnostic plan; question 4)

Breakpoints by RVA (from `lm m qcdxkm8250`; `<base>` = module base). **Do not breakpoint inside
the polling body** (up to 5M hits):

| # | `bp <base>+` | when | read |
|---|---|---|---|
| 1 | `0x1d0d8` | every CP-init wait entry | `r w24` (expect `0x4c4b40` for x10 / `0x2625a0` for x5); `dd @x19 L2` → `[x19+4]` current RPTR, `[x19+8]` expected (guard null x19) |
| 2 | `0x1d148` | loop2 first iteration | `dd @x20+0x840 L1` RBBM_STATUS; `@x20+0x2018` CP_RB_RPTR; `@x20+0x201c` CP_RB_WPTR; `@x20+0x2020` CP_SQE_CNTL; optional `@x20+0x84c` RBBM_STATUS3 (SMMU_STALLED_ON_FAULT bit24) |
| 3 | `0x1d17c` | loop2 counter exhausted | `r w19` = iteration count (expect 5,000,000/2,500,000); `dd @sp+0x10 L1` = last RBBM_STATUS |
| 4 | `0x1d1a0` | loop2 PASS | `.echo L2PASS`; ring timestamps for elapsed time |
| 5 | `0x1d114` | loop1 counter exhausted | `r w21`; `dd @sp+0x10 L1` RBBM at loop1 timeout |

**Decision table:**

| observation | conclusion | next |
|---|---|---|
| no `0x1e72`/`0x1e5e`; CP proceeds | RBBM idles slowly; longer window fixed the symptom | record idle latency from ring QPC ts; proceed to normal start verification; keep x5/x10 only as diagnostic |
| `0x1e72`, `w19` == N, RBBM still `0x800005` | **stuck**, not slow | revert to x1; attack root cause B7 (ME_INIT A690/A650 data lists) / CP state — do not inflate timeout |
| `0x1e5e` (`w21` == N) | CP never advanced RPTR (stronger failure) | prior E4-class: check SQE copy / `CP_SQE_CNTL` / reglist, not the timeout |
| `0x10fb` failure without timeout log | CP init failed elsewhere | read failure log/ring; wait loops were not the cause |

**RBBM_STATUS** — wait condition is `(STATUS & 0xfffffffe)==0` (only bit0 ignored). Observed at
timeout: `0x800005` → `& ~1 = 0x800004` = **bit2 + bit31**. **[F]** bit2 =
`A6XX_RBBM_STATUS_CP_BUSY` (`data\share\drv\linux-ref\v6.6\drivers\gpu\drm\msm\adreno\a6xx.xml.h:1470-1494`).
**[H]** bit31 = GPU/CP busy (A5xx analogy); the local A6xx map defines no bit31.
**Measuring duration without adding code [F]:** ring timestamps are QPC-based; dump the L0/L1/L2
rings (bases `qcdxkm8250+0x1c6b80/0x1c6c18/0x1c6c58`, sizes `+0x1c6bac/+0x1c6c48/+0x1c6bf0`) and
decode with `data\xe\elish-gpu\tools\qcdx-ring-decode.py` (or `res_ring.py`); Δts/19.2MHz gives
the exact loop duration. The L1/L2 rings were not dumped in previous runs — dumping them likely
brackets loop2 start exactly.

---

## 8. Rollback (question 3)

- **Nothing on this host/system is changed by the task**: both artifacts are *unsigned* files in
  the workspace; signing/installation is out of scope. The original
  `C:\elish-pc\work\dev\signed\qcdxkm8250-s4a.sys` (sha256 `1b88c001…`) and the base copy were
  never modified **[F]**, and there is **no persistent state** (no registry/ACPI/NVRAM/service
  change — the patch is a single in-memory timeout literal).
- To abandon a P2 test later: do not deploy P2 / restore the previously signed s4a payload
  (sha256 `1b88c001…`). The only rollback is "use s4a again"; the unsigned artifacts can simply
  be discarded.
- If x10 was tried and looked like a hang: this is the documented time risk (§5) — wait for the
  timeout log, then rerun with the x5 artifact (or revert to x1).

---

## 9. Risks (question: NoC hang, etc.)

1. **[H] Wall-time / apparent hang** — the real x10 stall is bounded `[5 s, ~50 s]`
   (likely ~13–37 s); x5 is `[2.5 s, ~25 s]` (likely ~6–18 s). Bounded, logged, not a deadlock,
   but a multi-tens-of-seconds PASSIVE stall can look like a boot hang and may in principle trip
   host PnP/dxgkrnl start timeouts (values not provable offline).
2. **[H] IRQL/watchdog** — if some hidden path invoked the function at `DISPATCH_LEVEL` or with
   a lock held, a multi-second `KeStallExecutionProcessor` busy-wait could trip the DPC watchdog
   or stall other CPUs. Static evidence says the reachable call path is a kernel system thread
   (§4), i.e. PASSIVE; no static `[+0x1240]` reader exists. Residual unknown, not observed.
3. **[H] NoC / MMIO exposure** — loop2 performs N read-only MMIO reads of `RBBM_STATUS`
   (`GPU+0x840`); loop1 N reads of `CP_RB_RPTR` (`GPU+0x2018`). The patch changes only the
   **count/duration** of identical reads (x10 → up to 5,000,000 reads, one per ≥1 µs), not the
   access kind, address, ordering, or rate-per-iteration; the loops perform no MMIO writes.
   In the failing runs the reads returned a real value (`0x800005`), not `0xFFFFFFFF`. Known
   project NoC hazards are of a different kind (writes / PDC-IPCC reads,
   `docs/GPU-BRINGUP-V2.md:250-252`). Practical NoC risk from this patch is **low**, but cannot
   be proven zero offline.
4. **[F] loop1 is also extended** (same literal): normally loop1 passes quickly (no `0x1e5e` in
   the s4a baseline), so no change; if RPTR never advances, failure is detected later (up to the
   same xN window). Worst case per invocation is **one** extended timeout, not two (§3.2).
5. **[F] Not a fix** — the root cause of `0x1e72` (RBBM not idle; main candidate B7 = A690 vs
   A650 ME_INIT data lists, `docs/GPU-BRINGUP-V2.md:110`) is untouched; the patch only
   discriminates "slow vs stuck".
6. **[F] Unsigned artifact** — must be signed before any device test (out of scope; deployed
   cat-file/signing procedure belongs to the deploy team).

---

## 10. Constraints compliance (host safety)

- No ssh/scp/adb/fastboot/kd; no `C:\kd\in.txt` writes; no `secrets\`; no web; no package
  installs; no signing (`osslsigncode`); no driver installation/loading on this host.
- All writes confined to `C:\elish-pc\work\dev\gpu-qcdx-p2\`; originals/base only read (hashes
  verified unchanged). **[F]**

---

## 11. FACT vs HYPOTHESIS summary

**FACT** (local bytes / docs / hashes; reproducible)
1. Base = signed deployed s4a, sha256 `1b88c001…fd35`, size `0x2c5d00`; PE32+ ARM64,
   ImageBase `0x140000000`, cert `0x2c5400..0x2c5d00`. (`recon.py`, file hashes)
2. Literal `0x0007a120` @RVA `0x1d1b8`/file `0x1b7b8`, inline `.text`; single xref
   `ldr w24,#0x1d1b8` @RVA `0x1d0d0` word `0x18000758`; 0 ADRP/data/reloc refs (corrected
   scan). (`res_analysis.py`, `res_graph2.py`, `RESEARCH.md`)
3. `FUN_14001d0b0` (`qcdxkm8250.c:19819-19860`): both loops share `w24`; loop1=`CP_RB_RPTR
   [GPU+0x2018]` log `0x1e5e`; loop2=`RBBM_STATUS [GPU+0x840]`, `tst #0xfffffffe`, log `0x1e72`;
   one `HAL!KeStallExecutionProcessor(1)` per iteration (IAT `0x14a008`); at most one loop times
   out per call. (disasm, imports, `RESEARCH.md`)
4. Callers: direct `BL` @RVA `0x2b45d8` in `FUN_1402b4040` (`C:265010`); function-pointer store
   `[ctx+0x1240]` @RVA `0x2b72e0` in `FUN_1402b7210` (`C:266802`), no static reader of that slot.
5. Ring QPC evidence: s4a `0x1183`→`0x1e72` = 96,524,522 ticks ≈ 5.027 s (arg `0x800005`);
   e4 `0x289e`→`0x1e5e` = 71,824,550 ticks ≈ 3.740 s; QPC = 19.2 MHz.
6. x10 patch = 1 dword `0x7a120→0x4c4b40`; x5 patch = `0x7a120→0x2625a0`; no code bytes changed.
7. Artifact identities (§6); diff vs base = 8 bytes in declared spans only; checksums valid;
   deterministic; base/originals unchanged (`verify_p2.py` PASS, `VERIFY.md`, `VERIFY-x5.md`).
8. RBBM bit2 = `CP_BUSY` (local A6xx header); wait ignores only bit0.

**HYPOTHESIS**
1. Effective per-iteration cost >1 µs (likely ~2.6–7.5 µs) ⇒ real x10 stall ~13–37 s
   (bounded `[5 s, ~50 s]`) rather than nominal 5 s; x5 likely ~6–18 s.
2. Loop executes at PASSIVE_LEVEL in the dxgkrnl adapter-start system thread (no in-loop stack).
3. No hidden caller invokes ops slot `+0x1240`; if one exists, its IRQL/frequency is unknown.
4. RBBM_STATUS bit31 = GPU/CP busy (A5xx analogy; not in local A6xx map); the root cause of
   RBBM staying busy after ME_INIT is B7-class (unfixed by P2).
5. No host-side PnP/dxgkrnl/boot timeout value is provable locally for a multi-tens-of-seconds
   PASSIVE stall.
6. Increased cumulative read count (up to 5M RBBM reads) has no NoC side effect — low risk,
   not provable offline.

---

Generated by team G3. Artifacts in `C:\elish-pc\work\dev\gpu-qcdx-p2`:
`patch_p2.py`, `verify_p2.py`, `PATCH-P2.txt`, `PATCH-P2-x5.txt`, `out/p2-record.json`,
`out/qcdxkm8250-s4a-p2.unsigned.sys` (x10, task spec),
`out/qcdxkm8250-s4a-p2x5.unsigned.sys` (x5, recommended),
`RESEARCH.md`, `VERIFY.md`, `VERIFY-x5.md`, `qcdxkm8250-s4a.base.sys` (read-only base copy),
`PROGRESS.md`.
**Signing and installation are NOT part of this task.**
