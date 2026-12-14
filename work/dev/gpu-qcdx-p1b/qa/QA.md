# QA REPORT - T3 independent verification (builder-qa)

Task: shared task-3 (owner builder-qa, revision 3), depends on T2 (completed rev 4).
Role: independent verifier, NOT the patch author. No T2 file or out\*.sys byte
was written/edited by QA. QA wrote only qa\ (PLAN.md, verify_qa.py, logs) and
appended ASCII PROGRESS.md lines. All commands local/offline: no ssh/adb/kd,
no sign/install, no host or device changes, base inputs read-only.

## VERDICT: PASS - 10/10 checks PASS - FINDINGS: 0 (clean, no developer action)

Artifact under test (hashes independently recomputed by QA from bytes):
```
path    : C:\elish-pc\work\dev\gpu-qcdx-p1b\out\qcdxkm8250-s4a-p1b.unsigned.sys
size    : 0x2c5400 = 2905088 bytes
SHA1    : 73720fb0c02d3419ec368e3eecd220af2127a256
SHA256  : cd0fc0399b2178587bb4192bc79ea78d89889cfc0c5fdcd5b1e967b44a3bf717
CheckSum: 0x002d39ea @ file 0x150 (base 0x002cd1db)
```
Base (read-only input, unchanged after all QA runs):
```
C:\elish-pc\work\dev\d6-gpu-s4\out\qcdxkm8250.s4a-unsigned.sys
size 0x2c7260, SHA1 ca149837c143a4177421ebd315c02228cef2cd2a,
SHA256 c8023b71b15ac15dedc4293139ff68d1d132edf3416eed606b415f6ee0ee9f3c
```
Signed original (cross-check, unchanged):
```
C:\elish-pc\work\dev\signed\qcdxkm8250-s4a.sys
size 0x2c5d00, SHA1 460a6adb796e9cb3cc41595af2aa985fe90e14f0,
SHA256 1b88c001febcd25a6647474f60284b71635a267eaf44c915ebbff6543ee1fd35
```

Method: QA wrote its own verifier `qa\verify_qa.py` (own PE32+ parser, own
import/delay-import parser, own 16-bit LE PE checksum, own exact-diff whitelist,
capstone data-flow proofs). The developer's `verify_me_init.py` was also run
independently (its PASS is evidence, not the QA verdict). Raw command logs are
in `qa\logs\`.

## PASS/FAIL table

| ID | T3 item | Check | Result | Key evidence |
|---|---|---|---|---|
| C0 | prerequisite | base+signed identity/hashes match declared, unchanged | PASS | 0x2c7260 / ca149837... ; 0x2c5d00 / 460a6adb... |
| C1 | 1 | reproducibility: rebuild without output, then consecutive idempotent run | PASS | both runs exit 0; regenerated artifact byte-identical to claimed; run2 "no rewrite needed (idempotent)" |
| C2 | 2 | refusal on corrupted/truncated base: exit 2, no output written | PASS | corrupt base -> exit 2, no out file; truncated -> exit 2; `--out==--base` -> exit 2, base unchanged; positive `--base/--out` control rebuild identical |
| C3 | 3 | PE integrity: ARM64/PE32+/native/entry/SizeOfImage/sections/size/secdir/no cert | PASS | machine 0xaa64, magic 0x20b, subsystem 1, ImageBase 0x140000000, entry 0x1335f0 unchanged, SizeOfImage 0x35b000, 10 sections (400-byte table identical), raw end 0x2c5400 == file size, secdir (0,0), no overlay |
| C4 | 4 | imports + delay imports unchanged; only allowed DLLs | PASS* | 4 DLLs/174 funcs unchanged vs base; delay dir (0,0), bound dir (0,0). *task-text premise "only ntoskrnl/HAL" is false for the base: ksecdd.sys + WDFLDR.SYS are PRE-EXISTING (see observation O2) |
| C5 | 5 | independent PE checksum == stored @0x150 == pefile | PASS | method validated on base 0x002cd1db and signed 0x002c8b8f; output 0x002d39ea == recompute == pefile |
| C6 | 6 | exact diff whitelist: exactly the expected bytes, zero others | PASS | exactly 11 differing bytes listed below, correct old->new values, base tail absent |
| C7 | 7 | capstone proof E1/E2/E3 + ts stores + header + phantom word | PASS | E1 unique literal xref; E2 mov #0x16f -> str param_2+4; E3 add x0,x14,#0 => return param_2+0x30; ts_lo/ts_hi stores unchanged; 0x9100D020 0 hits |
| C8 | 8 | kernel checklist / structural no-op / ring consequences | PASS | all non-PAGE sections byte-identical; PE dirs identical; ring reservation unchanged; no inconsistency detectable (ring runtime composition HYPOTHESIS, see below) |
| C9 | 9 | developer-reported hashes/size/checksum + verify_me_init.py PASS | PASS | all reported values match; verify_me_init.py 10/10 PASS, exit 0 |
| C10 | - | no side effects: base/signed untouched, no cert, clean workspace/temp files | PASS | base+signed hashes unchanged; no overlay; qa\repro empty; only expected files in workspace |

## C1 - reproducibility (T3 item 1)

Commands (cwd = workspace):
```
Move-Item out\qcdxkm8250-s4a-p1b.unsigned.sys qa\repro\claimed-output.sys
python patch_me_init.py          # run 1 (output absent)
python patch_me_init.py          # run 2 (output present, idempotency)
```
Results:
- claimed artifact: size 2905088 (0x2c5400), SHA1 73720fb0c02d3419ec368e3eecd220af2127a256,
  SHA256 cd0fc0399b2178587bb4192bc79ea78d89889cfc0c5fdcd5b1e967b44a3bf717.
- run 1: exit 0, wrote `out\qcdxkm8250-s4a-p1b.unsigned.sys`;
  regenerated size/SHA1/SHA256 identical; byte-for-byte comparison claimed vs
  regenerated = **True**.
- run 2: exit 0; patcher printed `info: output already exists with byte-identical
  content; no rewrite needed (idempotent)`; hashes unchanged.
- extra positive control: `python patch_me_init.py --base qa\repro\base-copy.sys
  --out qa\repro\rebuild.sys` -> exit 0, SHA1 73720f... identical to declared
  artifact (proves the `--base`/`--out` path and pure-function determinism).
- logs: `qa\logs\patch_run1.log`, `qa\logs\patch_run2.log`,
  `qa\logs\rebuild_control.log`, `qa\logs\repro_evidence.txt`.

The final artifact in `out\` is the QA-regenerated file (bytes identical to the
developer artifact); `verify_qa.py` and `verify_me_init.py` were re-run on it.

## C2 - refusal test (T3 item 2)

- corrupt copy `qa\repro\corrupt-base.sys` = base with exactly one byte flipped
  (file 0x1000: 0xfd -> 0x02; size unchanged 0x2c7260):
  `python patch_me_init.py --base qa\repro\corrupt-base.sys --out qa\repro\refusal-out.sys`
  -> **exit 2**, stderr `FAIL/REFUSED: base sha1 8ae99e7d... != expected
  ca149837...`, `refusal-out.sys` **not created**. All checks run before any
  write; the declared artifact was unchanged (SHA256 cd0fc039... before == after).
- truncated copy (0x2c7000 bytes, wrong size) -> **exit 2**, no output created.
- `--out` pointing at the base copy (would overwrite the base) -> **exit 2**
  "refusing to overwrite the base image"; base-copy SHA256 unchanged.
- positive control (C1): exact base copy + `--out` -> exit 0, identical artifact.
- static confirmation: guards at `patch_me_init.py` lines 300-315 (size/SHA1/
  SHA256) and 349-361 (every old byte at every site) run before the write step
  at lines 465-493; `Fail` exits 2 (lines 576-584). Temp binaries were removed;
  logs kept in `qa\logs\refusal_*.log`.

## C3 - PE integrity (T3 item 3)

Parsed by QA's own parser and cross-checked with pefile:
- Machine 0xaa64, PE32+ magic 0x20b, Subsystem 1 (NATIVE), ImageBase
  0x140000000, SizeOfHeaders 0x400, e_lfanew 0xf8, NumberOfSections 10,
  SizeOfOptionalHeader 0xf0, DllCharacteristics 0x4160, COFF Characteristics
  0x22 (all unchanged vs base).
- EntryPoint RVA 0x1335f0 == base (unchanged); SizeOfImage 0x35b000 (unchanged);
  TimeDateStamp 0x672239f0 (unchanged).
- Section table = all 400 bytes identical to base; names/VA/VS/rawptr/rawsize:
  DxKmdAto 0x1000/0xcc/0x400/0x200, .text 0x2000/0x147dfc/0x600/0x147e00,
  .rdata 0x14a000/0x53254/0x148400/0x53400, .data 0x19e000/0xb91a8/0x19b800/0x28800,
  .pdata 0x258000/0x5f88/0x1c4000/0x6000, PAGE 0x25e000/0xf7714/0x1ca000/0xf7800,
  PAGEDATA 0x356000/0xe2c/0x2c1800/0x1000, INIT 0x357000/0x1550/0x2c2800/0x1600,
  .rsrc 0x359000/0x508/0x2c3e00/0x600, .reloc 0x35a000/0xfcc/0x2c4400/0x1000.
- Last raw section end (max RawPtr+RawSize) = 0x2c5400; file size exactly
  0x2c5400; `.reloc` raw data ends exactly at EOF => **no overlay**.
- Security directory = (0,0); bytes 0x1a0..0x1a7 all zero; base certificate
  (0x2c5400, size 0x1e60, real WIN_CERTIFICATE/PKCS#7 despite the "unsigned"
  filename) is absent from the output.
- checksum field file offset 0x150 confirmed.

## C4 - imports and delay imports (T3 item 4)

Own struct parser (import descriptor/thunk walk) + pefile cross-check; output
equals base exactly (same DLL order, same 174 function names/ordinals, same
INT/IAT RVAs). Import directory = (RVA 0x357038, size 0x64). No delay-import
directory (0,0) and no bound-import directory (0,0).

| DLL | functions | examples |
|---|---|---|
| ntoskrnl.exe | 155 | RtlAppendUnicodeToString, ZwEnumerateValueKey, KeBugCheckEx, ... |
| HAL.dll | 3 | KeQueryPerformanceCounter, KeStallExecutionProcessor, KeGetCurrentIrql |
| ksecdd.sys | 12 | BCryptCreateHash, BCryptHashData, BCryptEncrypt, ... |
| WDFLDR.SYS | 4 | WdfVersionBind, WdfVersionUnbind, WdfVersionBindClass, WdfVersionUnbindClass |

**Observation O2 (task-text discrepancy, NOT a regression):** T3 says "only
ntoskrnl.exe/HAL.dll (flag anything else)". The actual base image already
imports ksecdd.sys and WDFLDR.SYS. Both are PRE-EXISTING: the whole import
directory and all .text bytes holding import references are byte-identical
before/after the patch (C8), so the patch introduced no import. Nothing for the
developer to fix.

## C5 - checksum (T3 item 5)

Independent method = zero the 32-bit field at 0x150, sum 16-bit LE words over the
whole file with end-around carry, fold, add file size, mod 2^32.
- base: stored 0x002cd1db == own recompute 0x002cd1db (validates the method on
  the full base including its 0x1e60 certificate overlay);
- signed original: stored 0x002c8b8f == own recompute 0x002c8b8f;
- output: stored @0x150 0x002d39ea == own recompute 0x002d39ea ==
  `pefile.PE(output).generate_checksum()` 0x002d39ea.
- checksum bytes changed only at 0x150 (db->ea), 0x151 (d1->39), 0x152 (2c->2d);
  0x153 stays 00.

## C6 - exact diff whitelist (T3 item 6)

Compared `out[0..0x2c5400)` vs `base[0..0x2c5400)`: **exactly 11 differing
bytes, all with the expected old->new values, ZERO others**. The base tail
0x2c5400..0x2c7260 is correctly absent from the output (truncation).

```
0x000150: db -> ea   PE CheckSum byte0
0x000151: d1 -> 39   PE CheckSum byte1
0x000152: 2c -> 2d   PE CheckSum byte2
0x0001a1: 54 -> 00   security dir cert offset zeroed
0x0001a2: 2c -> 00   security dir cert offset zeroed
0x0001a4: 60 -> 00   security dir cert size zeroed
0x0001a5: 1e -> 00   security dir cert size zeroed
0x02256c9: ad -> 2d  E2 mov w11,#0x56f -> #0x16f (imm16 low byte)
0x02257f9: 11 -> 01  E3 add x0,x14,#4 -> #0 (imm12 low byte)
0x0225818: 0c -> 0b  E1 header literal 0x70C8800C -> 0x70C8000B
0x0225819: 80 -> 00  E1 header parity bit15 cleared
```
Neighbour invariants: E1 second literal dword stays zero padding; bytes 0x2256c8/
0x2256ca/0x2256cb, 0x2257f8/0x2257fa/0x2257fb and 0x22581a/0x22581b unchanged;
E1 nop before the literal unchanged.

## C7 - capstone disassembly proofs (T3 item 7)

Writer FUN_1402b9698 @RVA 0x2b9698 (file 0x225698..0x225814), disassembled from
the OUTPUT with capstone 5.0.7 (ARM64):

**E1 (data literal, dword 0 of the packet):**
- RVA 0x2b96ac `ldr w12, #0x2b9818` (word 0x18000b6c, unchanged) - unique
  LDR-literal xref to 0x2b9818 in the whole image (QA scan).
- RVA 0x2b96c0 `str w12, [x11, w9, uxtw #2]` with index = (x1 - x11)>>2 =>
  store target = param_2 + 0 (packet dword 0).
- data word RVA 0x2b9818 = **0x70C8000B** (old 0x70C8800C). Decoded header:
  type = 7, op = 0x48, parity(op)=1 (bit23), count = 11, parity(11)=0 (bit15).
  Independent parity math reproduces both old 0x70C8800C (count 12, bit15=1)
  and new 0x70C8000B (count 11, bit15=0). Count = payload dwords, so packet =
  count+1 dwords: 12 -> 13 dwords (0x30) from 11 -> 12 dwords (0x34 old 13).
  This matches the writer advance change in E3.

**E2 (payload dword 1 / mask):**
- RVA 0x2b96c8: `mov w11, #0x56f` (0x5280ADEB) -> `mov w11, #0x16f`
  (0x52802DEB); decoded MOVZ fields (Rd=11, imm16 0x56f -> 0x16f, hw=0);
  imm16 XOR = 0x400 = bit10 cleared.
- Store chain: 0x2b96c4 `ldr x12,[x19,#0x12d8]`; 0x2b96cc `sub x8,x13,x12`
  with x13 = x1+4 (0x2b96b0 `add x13,x1,#4`); 0x2b96d0 `asr x9,x8,#2`;
  0x2b96d4 `str w11,[x12,w9,uxtw #2]` => address = x12 + ((x1+4 - x12)>>2)*4 =
  **param_2+4 = packet payload dword 1**. All chain words unchanged.

**E3 (writer return value) - the ONE intentional deviation from the task text:**
- actual instruction: RVA 0x2b97f8 `add x0, x14, #4` (0x910011C0) at file
  0x2257f8 -> `add x0, x14, #0` (0x910001C0); ADD fields (Rd=0, Rn=14,
  imm12 4 -> 0). The literal task-text word **0x9100D020 (`add x0,x1,#0x34`)
  has 0 aligned AND 0 unaligned hits** in the base image, in the signed original
  and in the output (QA scanned all three).
- data-flow proof (linear add chain from x1 = param_2): ... x13/x14/x15/x20
  are computed by unchanged `add #4` instructions; after the 11 payload stores
  x20 = param_2+0x2c (ts_lo slot) at 0x2b9780 and x14 = param_2+0x30 (ts_hi
  slot) at 0x2b97dc. Therefore BASE return = x14+4 = param_2+0x34 (matches
  decompile `qcdxkm8250.c:268347 return param_2 + 0x34`), PATCHED return =
  x14+0 = **param_2+0x30** = exactly the requested semantics.
- ts_lo store RVA 0x2b97ec word 0xb829598f: target param_2+0x2c; ts_hi store
  RVA 0x2b9804 word 0xb82a59a8: target param_2+0x30; both instruction words
  IDENTICAL to base; only 0x2b96c8 (E2) and 0x2b97f8 (E3) differ among the
  writer's instruction words; epilogue ldp/ret/nop intact.

**E3 DEVIATION BOX (prominent):** T2/T3 task text asks to change word
0x9100D020 at RVA ~0x2b980c. That word does not exist anywhere in this image
(0 hits). The developer correctly did NOT invent it and instead applied the
minimal semantically-correct change at the real return site: 0x910011C0
`add x0,x14,#4` -> 0x910001C0 `add x0,x14,#0` (1 byte, file 0x2257f9 0x11->0x01),
giving return param_2+0x30 as required. This is the only deviation from the
literal task text and it is unavoidable; it is documented in patch_me_init.py,
verify_me_init.py and REPORT.md. QA independently reproduced the proof.

## C8 - kernel checklist / structural safety (T3 item 8)

Patch nature: 3 immediate/data values (E1 2 bytes data, E2 1 byte MOVZ imm16,
E3 1 byte ADD imm12) + security-dir zeroing + checksum. No instruction length,
count or branch target changes; writer now returns 2 instructions earlier
arithmetically but the same instructions execute (only the ADD immediate changed,
it is not a branch). Structural proof: **every non-PAGE section is byte-identical
to base** (DxKmdAto, .text, .rdata, .data, .pdata, PAGEDATA, INIT, .rsrc,
.reloc); PAGE differs only in the 4 whitelisted payload bytes. PE data
directories IMPORT/RESOURCE/EXCEPTION(pdata)/BASERELOC/DEBUG/LOAD_CONFIG/IAT
unchanged; entry, SizeOfImage, TimeDateStamp unchanged.

| Checklist item | Impact | Evidence |
|---|---|---|
| control flow / branch targets | none | only imm16/imm12 data changed; all writer words except E2/E3 identical; .text byte-identical (KB 11-checklist crit. 9,10) |
| IRQL / waits | none | no new calls/waits; only data-driven ring packet content changed |
| locks / spinlocks / guarded mutex | none | no lock code touched (KB 11 crit. 5) |
| allocation / free / pool | none | no allocator code touched (KB 11 crit. 10, verif 25) |
| SEH / exception handling | none | .pdata byte-identical (KB 08-seh) |
| MMIO / foreign memory access | none | all loads/stores unchanged, including ts_lo/ts_hi stores; only values written into the existing ring buffer differ (KB 07-memory, 11 crit. 6-7) |
| DPC/ISR timing, timeout loops | none | FUN_14001d0b0 timeout/loop code in .text is byte-identical (KB 01-irql) |
| journal/log message format | untouched | no log-id immediate changed; .text byte-identical; only CP ME_INIT ring packet format changes (KB 11 crit. 19) |
| PE load safety | safe | section table identical, entry/SizeOfImage unchanged, pdata/reloc/INIT/rsrc/loadconfig/debug unchanged, valid PE checksum, security dir (0,0) so the image is correctly unsigned (no stale cert pointer) |
| rollback | trivial | delete output / rebuild with `python patch_me_init.py`; base remains valid |

Source: `work\kb\driver-guide\11-checklist.md` (crit. 5,6,7,9,10,19),
01-irql.md, 07-memory.md, 08-seh.md, 09-verifier.md.

### Ring-format consequence (FACT vs HYPOTHESIS)

FACT (statically verified):
- ME_INIT packet after patch = header (d0, 0x70C8000B) + 11 payload dwords
  = 12 dwords = 0x30 bytes; writer advance per E3 = param_2+0x30. dword layout:
  d1=0x16F (mask), d2=3, d3=0x20000000, d4..d6=0, d7=2, d8=[ctx+0x1508],
  d9=[ctx+0x150c], d10=0, d11=ts_lo at +0x2c (last payload dword, inside the
  packet), ts_hi at +0x30 = dword 12 (outside the packet).
- ts_hi is overwritten by the next packet header: caller passes the writer's
  return value to the next writers - `qcdxkm8250.c:264985 uVar5 =
  FUN_1402b9698(param_1,lVar6); 264987 FUN_14001de78(param_1,uVar5)`; de78
  writes header DAT_14001ded0 = 0x70DF0001 at param_2 (verified data word at RVA
  0x1ded0), i.e. at param_2+0x30, overwriting ts_hi. If that branch is skipped,
  FUN_14001def8 (line 265006) also writes its header (DAT_14001df98 = 0x70E60001,
  verified at RVA 0x1df98 / file 0x1c598; its third dword DAT_14001df9c at RVA
  0x1df9c is 0x70268000, as is de78's third dword DAT_14001ded4) at the returned
  pointer +0x30. So ts_hi is transient in all paths.
- Reservation/trailer are computed independently of the writer return:
  `qcdxkm8250.c:264905 uVar11 = iVar2+iVar12+iVar4+0xd` executes BEFORE the
  writer call; line 265007 uses `uVar11` and the fixed end
  `lVar6+uVar11*4` for the trailer. The reserver assembly
  `add w23,w9,#0xd` @RVA 0x2b42f8 / file 0x2202f8, word 0x11003537, is
  UNCHANGED (outside the diff whitelist). Therefore WPTR 0x25 (37 dwords) and
  the meta length computed elsewhere do not depend on E3; the 1 reserved dword
  that the shortened writer no longer fills becomes gap handled by the existing
  padding/trailer logic (ds report 3.4: CP_NOP pad at d32, trailer d33..d36,
  d34 = 0x00250402).
- The dword 0x00250402 is NOT stored statically anywhere in the image (0 hits):
  it is computed at runtime. QA cannot statically assert its value; it can and
  did prove that all code that computes it is unchanged (zero diffs outside the
  whitelist). No static inconsistency detected.

HYPOTHESIS (not provable offline, not a QA defect): exact runtime ring
composition of 37 dwords (d32 CP_NOP pad, d34 = 0x00250402), the A650 uC
accepting count=11 / mask=0x16F, and treating the nonzero d11 (ts_lo) as an
ignored pad dword. These remain runtime risks for the kd test phase
(ds report 3.4/3.8); the artifact itself is internally consistent.

## C9 - reported values and developer verifier (T3 item 9)

- developer/Lead-reported SHA1 73720fb0c02d3419ec368e3eecd220af2127a256,
  SHA256 cd0fc0399b2178587bb4192bc79ea78d89889cfc0c5fdcd5b1e967b44a3bf717,
  size 0x2c5400, checksum 0x002d39ea -> all four match QA's independent
  recomputation from bytes (C9 in qa\verify_qa.py).
- `python verify_me_init.py` -> exit 0, `SUMMARY: 10 checks, 10 PASS, 0 FAIL`,
  `VERDICT: PASS` (logs `qa\logs\verify_me_init.log` and
  `qa\logs\verify_me_init_final.log`, run before and after the QA rebuild).
- QA's own verifier `python qa\verify_qa.py` -> exit 0,
  `QA VERDICT: PASS (8 checks, 8 pass, 0 fail)`
  (`qa\logs\verify_qa_pre.log`, `qa\logs\verify_qa_final.log`).

## C10 - no side effects

- base and signed original re-hashed after all QA runs: unchanged (C0 values).
- artifact has no certificate/overlay and secdir (0,0).
- QA never edited patch_me_init.py / verify_me_init.py / out\*.sys; the only
  output-file operation was the sanctioned rename for C1, after which the
  patcher rewrote a byte-identical artifact (final file is the regenerated one).
- temp binaries (claimed copy, corrupt/truncated base, rebuild, refusal outputs)
  deleted; `qa\repro\` is empty; only logs kept. Workspace inventory:
  patch_me_init.py, verify_me_init.py, out\qcdxkm8250-s4a-p1b.unsigned.sys,
  PROGRESS.md, REPORT.md, notes\*, qa\* - no stray/partial files.
- no ssh/scp/adb/fastboot/kd, no signing, no install, no network, no host or
  device change was performed.

## FINDINGS

**None. The patch artifact passes every independent check; no developer action
is required.**

Non-blocking observations (documentation/expectation items, not defects):
- O1 (E3 deviation): task text quotes 0x9100D020 / `add x0,x1,#0x34`; that word
  has 0 hits in base, signed original and output. Applied minimal equivalent
  change at the real return site (0x910011C0 -> 0x910001C0, file 0x2257f9).
  Correct and unavoidable; already documented in the T2 scripts/REPORT.md - it
  must stay documented in REPORT.md.
- O2 (imports): task text says only ntoskrnl.exe/HAL.dll, but the base also
  imports ksecdd.sys (12) and WDFLDR.SYS (4) - pre-existing, unchanged.
- O3 (naming): the base file is called "*-unsigned.sys" but still contains a
  real 0x1e60-byte Authenticode certificate; the output correctly strips it and
  zeroes the security directory.
- O4 (runtime): A650 ucode acceptance of the new ME_INIT format remains
  HYPOTHESIS (no device test in this offline task).
- O5 (CORRECTION, documentation-only): an earlier version of this file stated
  DAT_14001df98 = 0x70268000. Re-checked against base and output bytes at RVA
  0x1df98 / file 0x1c598: the value is **0x70E60001** (def8's packet header,
  count 1). 0x70268000 is DAT_14001df9c (def8's third dword) and
  DAT_14001ded4 (de78's third dword), not def8's header. The structural
  conclusion is unchanged: the next packet's header (0x70DF0001 from de78, or
  0x70E60001 from def8) is written at param_2+0x30 and still overwrites ts_hi.
  No verdict, artifact, hash or diff change; corrected per scribe cross-check.

## Reproduce QA

```
python qa\verify_qa.py                     # exit 0, 8/8 PASS
python verify_me_init.py                   # exit 0, 10/10 PASS
```
Full command/evidence logs: `qa\logs\` (run1/run2 rebuild, rebuild control,
refusal corrupt/truncated/overwrite-base, repro evidence, verify_qa and
verify_me_init pre/final).

QA verdict: **PASS**. Artifact is the intended unsigned, offline-only
diagnostic image; it is NOT signed, installed, or run.
