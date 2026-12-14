# QA PLAN - T3 independent verification of out\qcdxkm8250-s4a-p1b.unsigned.sys

Owner: builder-qa. Status: PREP ONLY - task-3 NOT claimed yet (blocked_by task-2).
Role: independent verifier, NOT patch author. Do not edit patch_me_init.py,
verify_me_init.py, or any out\*.sys content. All QA writes stay in qa\; only
PROGRESS.md lines are appended (ASCII English, write/edit tools, never shell).

Deliverable: qa\QA.md = PASS/FAIL table + evidence + explicit findings list
(empty = clean). Report to "developer" and "lead"; re-verify after every fix;
claim/complete task-3 only during the GO phase.

---

## 1. Ground truth verified during prep (read-only)

### 1.1 Inputs

| item | path | sha1 | sha256 | size |
|---|---|---|---|---|
| base (read-only) | C:\elish-pc\work\dev\d6-gpu-s4\out\qcdxkm8250.s4a-unsigned.sys | ca149837c143a4177421ebd315c02228cef2cd2a | c8023b71b15ac15dedc4293139ff68d1d132edf3416eed606b415f6ee0ee9f3c | 2912864 = 0x2c7260 |
| signed original (cross-check, read-only) | C:\elish-pc\work\dev\signed\qcdxkm8250-s4a.sys | 460a6adb796e9cb3cc41595af2aa985fe90e14f0 | 1b88c001febcd25a6647474f60284b71635a267eaf44c915ebbff6543ee1fd35 | 2907392 = 0x2c5d00 |
| artifact under test | C:\elish-pc\work\dev\gpu-qcdx-p1b\out\qcdxkm8250-s4a-p1b.unsigned.sys | TBD from T2 run | TBD | expected 2905088 = 0x2c5400 |

Base is NOT byte-identical to the signed original: in [0, 0x2c5400) only the
checksum field (0x150-0x153) and the security-directory size (0x1a0-0x1a7)
differ, plus the certificate blobs differ in size (0x1e60 vs 0x900). All code
and data compared by T3 are therefore taken from the base file, with the signed
original used only as a semantic cross-check.

Base tail fact: base[0x2c5400:0x2c7260] is a real WIN_CERTIFICATE
(len 0x1e60, rev 0x0200, type 0x0002, PKCS#7 DER at 0x2c5404) - the file is
named "unsigned" but still carries an Authenticode certificate. Output must be
truncated at 0x2c5400 and the security directory zeroed.

### 1.2 Base PE facts (all to be re-checked on the output)

machine 0xaa64, magic 0x20b (PE32+), subsystem 1 (NATIVE), ImageBase
0x140000000, entry RVA 0x1335f0, SizeOfImage 0x35b000, SizeOfHeaders 0x400,
e_lfanew 0xf8, NumberOfSections 10, SizeOfOptionalHeader 0xf0,
DllCharacteristics 0x4160, checksum field file 0x150 (base 0x002cd1db),
security dir file 0x1a0 = (0x2c5400, 0x1e60), last raw section (.reloc) end
0x2c5400, file size 0x2c7260, PAGE mapping file = RVA - 0x94000.

Sections (name VA VS rawptr rawsize) identical requirement:
DxKmdAto 0x1000/0xcc/0x400/0x200; .text 0x2000/0x147dfc/0x600/0x147e00;
.rdata 0x14a000/0x53254/0x148400/0x53400; .data 0x19e000/0xb91a8/0x19b800/0x28800;
.pdata 0x258000/0x5f88/0x1c4000/0x6000; PAGE 0x25e000/0xf7714/0x1ca000/0xf7800;
PAGEDATA 0x356000/0xe2c/0x2c1800/0x1000; INIT 0x357000/0x1550/0x2c2800/0x1600;
.rsrc 0x359000/0x508/0x2c3e00/0x600; .reloc 0x35a000/0xfcc/0x2c4400/0x1000.

### 1.3 Imports (prep finding - see section 5)

Base import directory: 4 DLLs, no delay imports and no bound imports:
- ntoskrnl.exe: 155 functions
- HAL.dll: 3 (KeQueryPerformanceCounter, KeStallExecutionProcessor, KeGetCurrentIrql)
- ksecdd.sys: 12 (BCrypt*)
- WDFLDR.SYS: 4 (WdfVersionBind/Unbind/UnbindClass/BindClass)

The T3 task text says "only ntoskrnl.exe/HAL.dll (flag anything else)"; the
actual base carries ksecdd.sys and WDFLDR.SYS. They are PRE-EXISTING and must be
reported as unchanged vs base, not as a patch regression. This will be a
documented finding against the TASK TEXT, not against the developer.

### 1.4 Patch sites and expected new values (re-derived from base)

| id | RVA | file off | old word | old bytes | new word | new bytes | changed bytes |
|---|---|---|---|---|---|---|---|
| E1 | 0x2b9818 | 0x225818 | 0x70C8800C | 0c 80 c8 70 | 0x70C8000B | 0b 00 c8 70 | 0x225818, 0x225819 |
| E2 | 0x2b96c8 | 0x2256c8 | 0x5280ADEB (mov w11,#0x56f) | eb ad 80 52 | 0x52802DEB (mov w11,#0x16f) | eb 2d 80 52 | 0x2256c9 |
| E3 | 0x2b97f8 | 0x2257f8 | 0x910011C0 (add x0,x14,#4) | c0 11 00 91 | 0x910001C0 (add x0,x14,#0) | c0 01 00 91 | 0x2257f9 |
| PE | - | 0x150-0x153 | base 0x002cd1db | db d1 2c 00 | recomputed | TBD | any of 4 |
| secdir | - | 0x1a0-0x1a7 | (0x2c5400,0x1e60) | 00 54 2c 00 60 1e 00 00 | (0,0) | 00 x8 | all 8 (unless already 0) |

Expected total differing bytes output vs base in [0, 0x2c5400): at most
4 (checksum) + 8 (secdir) + 1 (E2) + 1 (E3) + 2 (E1) = 16. No byte at
>= 0x2c5400 exists in the output. The diff must be byte-exact: only these
spans, with exactly these old->new values, and ZERO other differing bytes.

Header arithmetic (independently re-derived):
- type7 = bits[31:28]=7; op = (word>>16)&0x7f = 0x48; count = word & 0xfff.
- odd-parity bit = 1 iff popcount(field) is EVEN (bit23 for op, bit15 for count).
- old: count 12 popcount 2 -> bit15=1; popcount(0x48)=2 -> bit23=1 => 0x70C8800C.
- new: count 11 popcount 3 -> bit15=0; popcount(0x48)=2 -> bit23=1 => 0x70C8000B.
- count = payload dwords; packet = count+1 dwords. Old: 13 dw = 0x34 (return +0x34).
  New: 12 dw = 0x30 (return +0x30). ts_lo is payload dword 11 (+0x2c, inside);
  ts_hi at +0x30 is dword 12 (outside new packet, overwritten by next header).

### 1.5 Writer disassembly (FUN_1402b9698, RVA 0x2b9698, file 0x225698..0x225814)

Chain facts to prove E2/E3 on the OUTPUT with capstone:
- 0x2b96ac: ldr w12, #0x2b9818 (literal still targets E1 data).
- 0x2b96b0/0x2b96b4: x13=x1+4, x14=x13+4; 0x2b96b8/0x2b96bc index calc;
  0x2b96c0: str w12,[x11,w9,uxtw #2] -> writes param_2+0 = header (E1).
- 0x2b96c4: ldr x12,[x19,#0x12d8]; 0x2b96cc/0x2b96d0: index from param_2+4;
  0x2b96d4: str w11,[x12,w9,uxtw #2] -> writes param_2+4 = payload dword 1 (E2).
- 0x2b9780: add x20,x13,#4; after the 11 stores x20 = param_2+0x2c (ts_lo slot),
  then 0x2b97dc: add x14,x20,#4 = param_2+0x30 (ts_hi slot).
- 0x2b97ec: str w15 -> ts_lo at param_2+0x2c; 0x2b9800/0x2b9804: str w8 (ts_hi)
  -> param_2+0x30 via x14. These two stores must remain byte-identical.
- 0x2b97f8: add x0,x14,#4 (old) = return param_2+0x34; new add x0,x14,#0 =
  return param_2+0x30. 0x2b9808-0x2b9810 epilogue ldp/ret unchanged.

E3 DEVIATION (flag prominently in QA.md): the literal word 0x9100D020
("add x0,x1,#0x34") DOES NOT EXIST in the base image - 0 hits aligned and
0 hits at any byte offset (verified in prep; will re-verify in base, signed,
output). The real return instruction is 0x910011C0 (add x0,x14,#4) at
RVA 0x2b97f8 / file 0x2257f8; the minimal semantically-correct change
0x910001C0 (add x0,x14,#0) yields return param_2+0x30 because x14 = param_2+0x30.
Decompile cross-check: qcdxkm8250.c:268347 "return param_2 + 0x34". Any claim
of patching 0x9100D020 or "add x0,x1,#0x34" would be false; only the
semantically-equivalent form above is verifiable.

### 1.6 Ring-format / kernel-checklist facts for the impact analysis

- The writer reservation elsewhere uses 13 dwords: `add w23,w9,#0xd` at
  RVA 0x2b42f8 / file 0x2202f8, word 0x11003537 (verified in prep). It is
  outside the diff whitelist, so it must stay unchanged => WPTR/reserved
  length stay 0x25=37 dw even though the writer now advances 12 dw; the extra
  dw becomes gap/padding handled by existing trailer code (ds report 3.4).
- Static word 0x00250402 (meta length) has 0 hits in the base image: it is
  computed at runtime, so QA can only prove the computing code is unchanged
  (zero diffs outside whitelist) and flag any inconsistency; exact runtime
  value is HYPOTHESIS per ds 3.4, not a statically verifiable FACT.
- Log/journal message format is not touched: no log-id immediates may change
  (proved globally by the exact-diff whitelist).
- KB references for checklist mapping: work\kb\driver-guide\00-MUST.md,
  01-irql.md, 05-registry-file-io.md, 07-memory.md, 08-seh.md, 09-verifier.md,
  11-checklist.md (crit 5,6,7,9,10,19,23, verif 25).

---

## 2. QA execution plan (GO phase) - checks Q1..Q13

Artifact snapshot first: record sha1/sha256/size/checksum of the output BEFORE
any action; take the developer's reported values from the Lead/developer
message and PROGRESS.md and compare (Q13).

### Q1 - Reproducibility (run patcher twice)
- Move ONLY the output aside: `Move-Item out\qcdxkm8250-s4a-p1b.unsigned.sys qa\repro\claimed-output.sys`
  (reversible; keeps developer artifact hashes).
- Run `python patch_me_init.py` (capture full stdout/stderr to qa\logs\run1.log).
- Compare regenerated output byte-for-byte and SHA1/SHA256 to the claimed
  artifact; require exact equality.
- Run `python patch_me_init.py` a second consecutive time (run2); require same
  SHA1/SHA256 and no error (idempotent, deterministic).
- Restore/keep the regenerated artifact (identical); delete qa\repro copy only
  after Q1-Q13 pass. Commands use Get-FileHash + python byte compare.

### Q2 - Refusal on a corrupted base (no bad output)
- Inspect patcher CLI: `python patch_me_init.py --help` (must not write).
- Copy base -> qa\repro\corrupt-base.sys, flip exactly one byte (e.g. file
  offset 0x2256c9) with a tiny python one-liner inside qa\.
- If patcher has a documented base/input override: run it against the corrupted
  copy with output redirected inside qa\repro\; require non-zero exit and NO
  output file written (and declared output hash unchanged).
- If no override: qa\refusal_probe.py imports patch_me_init as a module, points
  its BASE/OUT module globals at qa\repro\corrupt-base.sys and a qa\repro out
  path (leaving all its expected-SHA constants untouched), calls its entry
  point, and requires refusal / non-zero / no output. Also cite the guard lines
  statically (SHA/size check before any write; per-site old-byte checks before
  write).
- Additionally test a truncated-base copy (wrong size) if cheap.
- Clean up qa\repro\corrupt* and any should-not-exist output; keep logs.

### Q3 - PE integrity of output
`qa\verify_qa.py` (own struct PE parser; pefile only as second opinion):
machine 0xaa64; magic 0x20b; subsystem 1; ImageBase 0x140000000; entry RVA
0x1335f0 unchanged; SizeOfImage 0x35b000; SizeOfHeaders 0x400; e_lfanew 0xf8;
nsec 10; opt size 0xf0; DllCharacteristics 0x4160; section table 400 bytes
identical to base; last raw end 0x2c5400; file size exactly 0x2c5400; security
dir (0,0); no overlay/cert (size == last raw end, no WIN_CERTIFICATE magic,
file ends at raw end).

### Q4 - Imports / delay imports
Own struct parser of the import directory + pefile cross-check on output and
base: same DLL list, same function names/ordinals, same thunk RVAs/IAT, no
delay-import directory, no bound-import directory. Only pre-existing
ntoskrnl.exe/HAL.dll/ksecdd.sys/WDFLDR.SYS allowed; flag anything new/removed.

### Q5 - Checksum
Zero 0x150-0x153, 16-bit LE sum of all words with end-around carry, fold +
file size (mod 2^32). Validate the implementation on the base first (base
stored checksum must equal recomputation over the full base INCLUDING the
0x1e60 overlay). Then require output stored at 0x150 == independent recompute
== pefile.PE(output).generate_checksum(); stored != 0; stored != base.

### Q6 - Exact diff whitelist vs base over [0, 0x2c5400)
Allowed offsets ONLY: 0x150-0x153 checksum; 0x1a0-0x1a7 zeroed secdir;
0x2256c9 (AD->2D); 0x2257f9 (11->01); 0x225818 (0C->0B) and 0x225819 (80->00).
Verify every old/new byte value; list every differing byte; require ZERO bytes
outside these spans. Also require output length == 0x2c5400 (base tail absent).

### Q7 - Capstone disassembly proof on the OUTPUT
- RVA 0x2b96ac: ldr w12, #0x2b9818 (literal target unchanged).
- RVA 0x2b96c8: mov w11, #0x16f (E2); chain 0x2b96c4 ldr x12,[x19,#0x12d8],
  0x2b96cc/0x2b96d0 index math, 0x2b96d4 str w11 -> param_2+4 (payload dword 1).
- RVA 0x2b97f8: add x0, x14, #0 (E3); x14 = param_2+0x30 from 0x2b97dc; verify
  capstone rendering and raw word 0x910001C0; prove return = param_2+0x30.
- RVA 0x2b9804: ts_hi store still targets param_2+0x30 (x14, index from
  x14-ringbase); 0x2b97ec ts_lo store still param_2+0x2c; both raw words equal
  to base.
- Data word RVA 0x2b9818 = 0x70C8000B (raw word; not a valid instruction, do not
  require capstone mnemonic).
- Full writer instruction list base vs output: only E2 and E3 words differ.
- Re-run the 0x9100D020 scan (aligned + unaligned) on base, signed original and
  output -> 0 hits; document E3 deviation.

### Q8 - Kernel checklist / structural safety (report as impact per item)
Data/immediate-only patch: E1 = data dword, E2/E3 = imm16/imm12 in existing
instructions; no instruction length/count/PC change, no branch target change.
Per item: no control-flow change; no IRQL/DPC/ISR timing change; no
lock/spinlock change; no allocation/free; no SEH; no new MMIO or foreign-memory
access (all loads/stores in the writer unchanged); journal/log message format
untouched (no log-id immediate changed); PE safe to load (pdata/reloc/INIT/
rsrc/load-config/debug dirs byte-identical, section table identical, entry and
SizeOfImage unchanged). Ring consequence: 12-dword ME_INIT (header+11 payload),
ts_hi dword12 outside packet and overwritten by the next header at +0x30;
WPTR 0x25 and meta length computed elsewhere (reservation add #0xd at
0x2b42f8 unchanged) - report any inconsistency; runtime acceptance is
HYPOTHESIS, not proven offline.

### Q9 - verify_me_init.py and developer-declared values
Run `python verify_me_init.py` (capture output/exit code) -> require PASS/exit
0. Compare output SHA1/SHA256/size/checksum to values in the developer/Lead
message and PROGRESS.md and to any declaration file (PATCH-P1B.txt/record json)
if present. Any mismatch = FINDING.

### Q10 - Base/signed files untouched + no side effects
Re-hash base and signed original at the end of QA: must equal prep values
(read-only). Confirm no host/device/signing actions were performed (static:
QA only runs local python/pwsh). Confirm no files were written outside the
workspace.

### Q11 - Idempotency/determinism cross-check of the verifier
Already covered by Q1 (two runs); optionally run patcher a third time with a
moved output if run1/run2 differ (then it is a FINDING, not a fix by QA).

### Q12 - QA.md assembly
PASS/FAIL table (check id, expected, observed, verdict, evidence: file
offsets/words/hashes/log path), explicit findings list (empty = clean),
E3 deviation box, imports note, ring consequence HYPOTHESIS note, artifact
inventory. Message developer + lead. If findings: wait for developer fix,
repeat Q1-Q13, until no findings; then complete task-3 and message Lead.

### Q13 - Reproducible command log
All commands and raw outputs saved under qa\logs\ (ASCII). QA scripts kept in
qa\ (verify_qa.py, refusal_probe.py if needed). No edits to T2 files.

---

## 3. Message protocol
- To developer: concrete finding IDs (Q-id), expected vs observed, file offset,
  evidence path; do NOT propose edits to their code beyond the required value.
- To lead: short PASS/FAIL + findings count + artifact hashes.
- PROGRESS.md after each finished step: `[HH:MM] builder-qa: ... | next: ... | blockers: ...`

## 4. Known risks / pitfalls
- Patcher may not accept a base override (CLI unknown until T2 finishes): use
  the module-probe decision tree in Q2 without altering expected constants.
- Patcher may write a declaration/metadata file on the declared run; only its
  own output path may change - never the base.
- CheckSum must be computed over the truncated file (0x2c5400), not the base
  length; validate method on base first.
- Base tail is a real certificate despite the "unsigned" name; do not treat it
  as zeros and do not copy any overlay bytes into the output.
- Import-expectation mismatch (Q4) is a task-text issue, not a developer bug.
- E3 task text's 0x9100D020 is a phantom literal: verify absence explicitly and
  treat the x14-based form as the only correct minimal change.
