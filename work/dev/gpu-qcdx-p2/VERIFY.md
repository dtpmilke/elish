# VERIFY.md - independent verification of the P2 diagnostic artifact

**Verdict: PASS** -- all 10 checks pass, `verify_p2.py` exit code 0.
The artifact changes **only the declared 4-byte timeout literal**; no code byte,
no other data byte and no certificate byte was altered beyond the declared
checksum field and security-directory zeroing.

Verification is **independent**: every expected value is re-derived from
`qcdxkm8250-s4a.base.sys` and the task spec by `verify_p2.py` (own `struct`-based
PE parser, own PE-checksum implementation; patcher's script/output is not
trusted). The patcher's `patch_p2.py` is only executed for the determinism check.

## Artifact under test

| Item | Value |
|---|---|
| file | `out/qcdxkm8250-s4a-p2.unsigned.sys` |
| size | 2905088 bytes (`0x2c5400`) |
| sha256 | `d9dbf6924043007ef42e4846d765d561e1fcdb5908fc12c2814012c820b0a83d` |
| sha1 | `bb979c1fa1ff418a7a5d5b9142869cdaf439ad52` |
| format | PE32+ ARM64 (machine `0xaa64`), e_lfanew `0xf8`, ImageBase `0x140000000`, 10 sections |
| signature | **unsigned** -- certificate removed, security dir `(0,0)` |

## Base identity (re-derived)

| Item | Expected | Actual | Result |
|---|---|---|---|
| `qcdxkm8250-s4a.base.sys` size | 2907392 (`0x2c5d00`) | 2907392 (`0x2c5d00`) | PASS |
| base sha256 | `1b88c001febcd25a6647474f60284b71635a267eaf44c915ebbff6543ee1fd35` | same | PASS |
| base sha1 | `460a6adb796e9cb3cc41595af2aa985fe90e14f0` | same | PASS |
| signed original `C:\elish-pc\work\dev\signed\qcdxkm8250-s4a.sys` | same sha256 as base copy | same | PASS |

## Patch derivation (re-derived from base + spec, not read from patcher)

| Item | Expected | Actual | Result |
|---|---|---|---|
| `DAT_14001d1b8` RVA | `0x1d1b8` in `.text` (va `0x2000`, raw `0x600`) | `0x1d1b8` -> file `0x1b7b8` | PASS |
| file offset | `0x1b7b8` | `0x1b7b8` | PASS |
| base dword | `0x0007a120` = 500000 | `0x0007a120` (`20 a1 07 00`) | PASS |
| expected new dword (spec x10, independently computed `old*10`) | `0x004c4b40` = 5000000 | `0x004c4b40` (`40 4b 4c 00`) | PASS |
| output value sanity | `new == 10*old` exactly, `new < 2^31` (unsigned `cmp/b.lo` limit valid) | 10x exact, `0x4c4b40 < 0x80000000` | PASS |

## Check table

| # | Check | Expected | Actual | Result |
|---|---|---|---|---|
| C1 | base integrity (size + sha256 + sha1) | size 2907392, sha256 `1b88c001...fd35` | matches | **PASS** |
| C2 | independent PE parse + patch derivation (own parser, section mapping, base dword, expected new dword, cert layout) | e_lfanew `0xf8`, ARM64, ImageBase `0x140000000`, RVA `0x1d1b8`@file `0x1b7b8`, old `0x7a120`, new `0x4c4b40`, cert `0x2c5400`+`0x900`=filesize | matches | **PASS** |
| C3 | output PE32+ ARM64, same layout, size == cert offset, security dir `(0,0)`, certificate gone | valid PE32+ ARM64, size `0x2c5400`, secdir `(0,0)`, cert 0x900 bytes removed | matches | **PASS** |
| C4 | byte-exact diff vs base over full output: only declared spans may differ | only 4-byte literal @`0x1b7b8` + 4-byte checksum @`0x150` + 8-byte secdir @`0x1a0` | 8 differing bytes, all inside the 3 declared spans | **PASS** |
| C5 | PE checksum: independent recomputation == stored (own impl + pefile cross-check; function validated on base) | output stored `0x002cf451` | own recompute `0x002cf451`, pefile `0x002cf451`; base stored==recomputed `0x002c8b8f` | **PASS** |
| C6 | FUN_14001d0b0 code integrity (`0x1d0b0..0x1d1b8`, 264 bytes) + `ldr w24,#0x1d1b8` word `0x18000758` @`0x1d0d0` + both loops/log ids | function byte-identical to base; ldr decodes literal target `0x1d1b8`; loop conditions `tst w9,#0xfffffffe`, `cmp w19/w21,w24`, log-id movs `0x1e5e`/`0x1e72` intact | byte-identical; capstone: 66 instructions identical base==output, key words unchanged | **PASS** |
| C7 | value sanity / loop semantics | x10 exact, < 2^31, both loops share the same w24 limit | matches | **PASS** |
| C8 | `PATCH-P2.txt` declaration consistent with artifact | declares base sha256, RVA/fileoff, old/new dwords, factor x10, cert range, output sha256/sha1 | all match actual | **PASS** |
| C9 | determinism: re-run `patch_p2.py` into `out/_recheck.unsigned.sys`, compare sha256 | byte-identical to declared artifact | sha256 `d9dbf692...0a83d` identical; declared artifact untouched; temp file deleted | **PASS** |
| C10 | rollback / no side effects: base copy + signed original untouched | sha256 unchanged after all runs | base = `1b88c001...fd35`, signed original = same; artifact unchanged | **PASS** |

## Declared-span diff detail

Diff was computed over the whole output (`[0, 0x2c5400)`) against the base
prefix, and the base tail (certificate area `0x2c5400..0x2c5d00`) is correctly
absent. Total differing bytes: **8**, all inside the declared spans:

| Span | file offsets | base -> output | changed bytes |
|---|---|---|---|
| patch literal | `0x1b7b8..0x1b7bc` | `20 a1 07 00` -> `40 4b 4c 00` (`0x0007a120` -> `0x004c4b40`) | 3 (`0x1b7b8`,`0x1b7b9`,`0x1b7ba`; top byte `00` unchanged) |
| PE checksum | `0x150..0x154` | `8f 8b 2c 00` -> `51 f4 2c 00` (`0x002c8b8f` -> `0x002cf451`) | 2 |
| security dir | `0x1a0..0x1a8` | `00 54 2c 00 00 09 00 00` -> `00 00 00 00 00 00 00 00` | 3 |

No other byte differs anywhere in the output. **Explicit statement: the patch
is limited to the declared 4-byte literal at RVA `0x1d1b8` / file `0x1b7b8`;
the only other changes are the mandatory PE checksum refresh and the
Authenticode certificate strip (8-byte security directory zeroed, file
truncated at `0x2c5400`).**

## Determinism evidence

Command (verifier-run, cwd = workspace, declared artifact untouched):

```
python patch_p2.py --out out/_recheck.unsigned.sys
```

- exit code 0
- `_recheck` size 2905088 (`0x2c5400`), sha256 `d9dbf6924043007ef42e4846d765d561e1fcdb5908fc12c2814012c820b0a83d`
- identical to declared artifact sha256 -> deterministic
- declared artifact sha256 before/after the re-run unchanged; temp file deleted

## How to reproduce

```
cd C:\elish-pc\work\dev\gpu-qcdx-p2
python verify_p2.py            # exit 0 == PASS, 1 == FAIL, 2 == artifact/input missing
```

`verify_p2.py` uses plain `python` 3.13.7 (pefile/capstone only as optional
cross-checks; the primary implementation uses only the standard library).

## Scope, residual concerns and limitations

- This artifact is **UNSIGNED** and **NOT installed / NOT applied to any
  device**; signing and deployment are out of scope for T3.
- Nominal timeout semantics (`~0.5 s -> ~5.0 s`) follow from the loop being
  N iterations of `KeStallExecutionProcessor(1)`; that is a nominal estimate
  (`[H]` in RESEARCH.md), not measured on hardware.
- Both wait loops of `FUN_14001d0b0` (CP_RB_RPTR log id `0x1e5e` and
  RBBM_STATUS log id `0x1e72`) use the same w24 limit, so both get the longer
  timeout -- intended, but it is part of the blast radius documented in
  RESEARCH.md/REPORT.md.
- Verification is byte/structural/static only (offline); runtime behaviour
  (watchdog/TDR, NoC hang, GPU bring-up success) cannot be verified offline.
- Note: the first verifier run reported C6 as FAIL because of a bug in
  `verify_p2.py` itself (eager evaluation of the error-message `next()`
  expression). The verifier was fixed and re-run; the final run above is the
  authoritative result (PASS). No patcher file was modified at any point.
