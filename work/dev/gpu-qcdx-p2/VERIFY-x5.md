# VERIFY-x5.md - independent verification of the OPTIONAL x5 variant (T6)

**Verdict: PASS** -- all 10 checks pass, `verify_p2.py --factor 5 ...` exit code 0.
The x5 artifact changes **only the declared 4-byte timeout literal**; the only
other changes are the mandatory PE checksum refresh and the Authenticode
certificate strip. No code byte, no other data byte, no x10 artifact byte and
no x10 metadata byte was altered.

Verification is **independent**: every expected value is re-derived from
`qcdxkm8250-s4a.base.sys` and the task spec (expected new dword = base dword *
factor = 0x7a120 * 5 = 0x002625A0) by the same `struct`-based PE parser and own
PE-checksum implementation used for T3. Patcher output/declarations are only
cross-checked, never trusted. The patcher script is executed only for the
determinism re-run.

## Artifacts / identities

| Item | x5 variant (under test) | x10 declared artifact (must stay intact) |
|---|---|---|
| file | `out/qcdxkm8250-s4a-p2x5.unsigned.sys` | `out/qcdxkm8250-s4a-p2.unsigned.sys` |
| size | 2905088 bytes (`0x2c5400`) | 2905088 bytes (`0x2c5400`) |
| sha256 | `de3e58a79f95d971d76e37fb457ebf16105a5a16bac8f60429030aed24e22469` | `d9dbf6924043007ef42e4846d765d561e1fcdb5908fc12c2814012c820b0a83d` |
| sha1 | `1ed9cf09f442198b99f0739f6bb409bf31e7d593` | `bb979c1fa1ff418a7a5d5b9142869cdaf439ad52` |
| PE checksum | `0x002cce8b` | `0x002cf451` |
| format / signature | PE32+ ARM64, unsigned (cert removed, secdir `(0,0)`) | same |
| verified state | PASS (this document) | unchanged since T3 PASS |

Base identity (re-derived): `qcdxkm8250-s4a.base.sys`, size 2907392
(`0x2c5d00`), sha256 `1b88c001febcd25a6647474f60284b71635a267eaf44c915ebbff6543ee1fd35`,
sha1 `460a6adb796e9cb3cc41595af2aa985fe90e14f0`; signed original
`C:\elish-pc\work\dev\signed\qcdxkm8250-s4a.sys` has the same sha256.
`PATCH-P2.txt` (`04e8e4fd...`) and `out/p2-record.json` (`574ef038...`) are
byte-identical to their pre-x5 state, so the x10 build/metadata was not touched.

## Patch derivation (re-derived from base + factor, not read from patcher)

| Item | Expected | Actual | Result |
|---|---|---|---|
| `DAT_14001d1b8` RVA / file offset | `0x1d1b8` -> `0x1b7b8` | `0x1d1b8` -> `0x1b7b8` | PASS |
| base dword | `0x0007a120` = 500000 | `0x0007a120` (`20 a1 07 00`) | PASS |
| expected new dword (5 * 0x7a120, exact) | `0x002625a0` = 2500000 | `0x002625a0` (`a0 25 26 00`) | PASS |
| value sanity | `new/old == 5` exactly, `new < 2^31` (unsigned `cmp/b.lo` limit valid) | `0x2625a0 < 0x80000000` | PASS |
| nominal loop timeout | old ~0.5 s -> ~2.5 s | 500000 -> 2500000 iterations | PASS (nominal) |

## Check table

| # | Check | Expected | Actual | Result |
|---|---|---|---|---|
| C1 | base integrity (size + sha256 + sha1) | size 2907392, sha256 `1b88c001...fd35` | matches | **PASS** |
| C2 | independent PE parse + patch derivation (own parser, section mapping, base dword, `base_dword * 5`, cert layout) | e_lfanew `0xf8`, ARM64, ImageBase `0x140000000`, RVA `0x1d1b8`@`0x1b7b8`, old `0x7a120`, new `0x2625a0`, cert `0x2c5400`+`0x900`=filesize | matches | **PASS** |
| C3 | output PE32+ ARM64, same layout, size == cert offset, security dir `(0,0)`, certificate gone | valid PE32+ ARM64, size `0x2c5400`, secdir `(0,0)`, 0x900-byte cert removed | matches | **PASS** |
| C4 | byte-exact diff vs base over the whole output: only declared spans may differ | only 4-byte literal @`0x1b7b8` + 4-byte checksum @`0x150` + 8-byte secdir @`0x1a0` | 8 differing bytes, all inside the 3 declared spans | **PASS** |
| C5 | PE checksum: independent recomputation == stored (own impl + pefile cross-check; method validated on base) | stored `0x002cce8b` | own recompute `0x002cce8b`, pefile `0x002cce8b`; base stored==recomputed `0x002c8b8f` | **PASS** |
| C6 | FUN_14001d0b0 code integrity (`0x1d0b0..0x1d1b8`, 264 bytes) + `ldr w24,#0x1d1b8` word `0x18000758` @`0x1d0d0` + both loops/log ids | function byte-identical to base; ldr decodes literal target `0x1d1b8`; `tst w9,#0xfffffffe`, `cmp w19/w21,w24`, log-id movs `0x1e5e`/`0x1e72` intact | byte-identical; capstone: 66 instructions identical base==output, key words unchanged | **PASS** |
| C7 | value sanity / loop semantics | x5 exact, < 2^31, both loops share the same w24 limit | matches | **PASS** |
| C8 | `PATCH-P2-x5.txt` declaration consistent with artifact | declares base sha256, RVA/fileoff, old/new dwords, factor x5, cert range, output sha256/sha1 | all match actual (declared factor 5) | **PASS** |
| C9 | determinism: re-run `patch_p2.py --factor 5 --out out/_recheck_x5.unsigned.sys`, compare sha256 | byte-identical to declared x5 artifact | sha256 `de3e58a7...e22469` identical; artifact untouched; temp file deleted | **PASS** |
| C10 | rollback / coexistence: base copy, signed original, x10 artifact, x10 metadata untouched | base `1b88c001...`; signed original same; x10 `d9dbf692...`; `PATCH-P2.txt` `04e8e4fd...`; `p2-record.json` `574ef038...` | all unchanged; both artifacts coexist | **PASS** |

## Declared-span diff detail

Diff computed over the whole output (`[0, 0x2c5400)`) against the base prefix;
the base certificate tail (`0x2c5400..0x2c5d00`, 0x900 bytes) is correctly
absent. Total differing bytes: **8**, all inside the declared spans:

| Span | file offsets | base -> output | changed bytes |
|---|---|---|---|
| patch literal | `0x1b7b8..0x1b7bc` | `20 a1 07 00` -> `a0 25 26 00` (`0x0007a120` -> `0x002625a0`) | 3 (`0x1b7b8`,`0x1b7b9`,`0x1b7ba`; top byte `00` unchanged) |
| PE checksum | `0x150..0x154` | `8f 8b 2c 00` -> `8b ce 2c 00` (`0x002c8b8f` -> `0x002cce8b`) | 2 |
| security dir | `0x1a0..0x1a8` | `00 54 2c 00 00 09 00 00` -> `00 00 00 00 00 00 00 00` | 3 |

**Explicit statement: the x5 patch is limited to the declared 4-byte literal at
RVA `0x1d1b8` / file `0x1b7b8`; the only other changes are the mandatory PE
checksum refresh and the Authenticode certificate strip (8-byte security
directory zeroed, file truncated at `0x2c5400`). The x5 artifact differs from
the x10 artifact only in the literal dword, the PE checksum field and nothing
else (same 8-byte diff pattern vs base).**

## Determinism evidence

Verifier-run command (cwd = workspace, declared artifact untouched):

```
python patch_p2.py --factor 5 --out out/_recheck_x5.unsigned.sys
```

- exit code 0
- `_recheck_x5` size 2905088 (`0x2c5400`), sha256 `de3e58a79f95d971d76e37fb457ebf16105a5a16bac8f60429030aed24e22469`
- identical to declared x5 artifact sha256 -> deterministic
- declared x5 artifact sha256 before/after re-run unchanged; temp file deleted

## Backward compatibility of the verifier

`verify_p2.py` was extended with optional flags (`--artifact`, `--factor`,
`--declaration`, `--recheck`, `--other-artifact`, `--other-sha256`, `--expect`)
without changing defaults. **`python verify_p2.py` still verifies the x10
declared artifact and exits 0 (PASS)**; the x5 run is:

```
python verify_p2.py --factor 5 \
  --artifact out/qcdxkm8250-s4a-p2x5.unsigned.sys \
  --declaration PATCH-P2-x5.txt --recheck out/_recheck_x5.unsigned.sys \
  --other-artifact out/qcdxkm8250-s4a-p2.unsigned.sys \
  --other-sha256 d9dbf6924043007ef42e4846d765d561e1fcdb5908fc12c2814012c820b0a83d \
  --expect "PATCH-P2.txt=04e8e4fd7c35a0dd0707de3e21d255627424d8f837c816d6a02a01fa085e59e4" \
  --expect "out/p2-record.json=574ef038790ccf87993fc19dc0fac9653d869492462274efb4fba71d6a86df6a"
```

Both runs print `VERDICT: PASS` and exit 0.

## Scope, residual concerns and limitations

- **Unsigned / not installed**: this x5 artifact is `UNSIGNED` and `NOT applied
  to any device`; signing and deployment are out of scope.
- **Nominal vs real duration**: 2,500,000 iterations is a nominal ~2.5 s
  (the x10 artifact's nominal is ~5 s). T1 RESEARCH.md §2.2 [H] measured ring
  QPC evidence showing per-iteration cost is likely >1 us (x1 loop2 already
  costs ~1.3-3.7 s), so the real x5 stall is expected to be roughly
  **~2.5 s to ~25 s** (half of x10's bounded ~5-50 s window, likely ~13-37 s);
  the loop is bounded and exits with log id `0x1e72`, so this is a long passive
  stall, not an infinite hang from the patch.
- **Both loops affected**: RPTR wait (log id `0x1e5e`) and RBBM_STATUS wait
  (log id `0x1e72`) share the same w24 limit, so both get the x5 window
  (intended, same blast radius as x10).
- **Static/offline verification only**: runtime behaviour (watchdog/TDR, NoC
  read behaviour, actual GPU bring-up success) cannot be verified offline.
- No signing, no device/ssh/kd access, no file outside the task workspace was
  written during verification.
