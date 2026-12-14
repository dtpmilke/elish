# RESULT — independent RO review, BCD local artifact

Task: bcd-local-fix-20261108. Scope: read-only acceptance of a LOCAL COPY. Not proof of bootability.
Tool: own helper `review/check.py` (python-registry, uv run --with python-registry --python 3.13).
Method: recursive walk of every key + every value (type, raw_data hex, decoded value) in all three hives; set-diff over full paths. verify.py not used, not executed.

## VERDICT: PASS (artifact is exactly the intended edit + one known service difference)

### SHA256 (recomputed independently, all match spec)
- BCD.before-bootseq 68c0e218fa7f6c3ca98d3363702ccb11da68c0bdb48fbda033ccee8f0d842840 = OK
- BCD (bad)          ef029b6e01c1c282bdbfc4ff52eda0f471731ffcb8450c75724577d7a2c4e460 = OK
- BCD.fixed          8ab37b34a5cff112f5b48b090d829c67486ff1da92a57b83c28f2623049d6c30 = OK

### Value counts (nodes: keys+values)
before 219, bad 221, fixed 221. Fixed adds exactly the 2 nodes bad already had.

### Difference before -> fixed (FULL registry values: exactly 2)
1. \Objects\{9dea862c-...}\Elements\24000002\Element — absent -> REG_MULTI_SZ(7)
   raw: 7b0036003900360038003000660034...7d00 0000 0000
   = UTF16LE "{69680f4d-d8d9-11f1-a795-000000005aad}" + UTF16 NUL + UTF16 NUL (double NUL); expected hex recomputed from GUID+'\0\0' => identical bytes.
2. \Description\KeyName — REG_SZ "BCD00000000" -> "BCD00000001"
   Service name of the store mounted by stock bcdedit; not a boot parameter. Confirmed independently, NOT masked.

### Difference bad -> fixed (FULL registry values: exactly 2)
1. 24000002\Element: REG_SZ(1) -> REG_MULTI_SZ(7), same GUID payload (defect = wrong type, fixed type).
2. \Description\KeyName: BCD00000000 -> BCD00000001 (same service rename).
=> no other value differs anywhere in the hive; no collateral edits.

### Difference before -> bad (1)
Only 24000002\Element: absent -> REG_SZ(1) — reproduces the defect source. REG_SZ confirmed.

### Separate verdicts as demanded
- BCD Elements (bootsequence element only): exactly ONE diff.
- Full registry values (whole hive): TWO diffs (element + \Description\KeyName). Both verified, neither ignored.

### Fixed REG_MULTI_SZ correctness
- value_type() == 7 (REG_MULTI_SZ); decoded ['{69680f4d-...}', '', ''] i.e. double NUL terminator present in raw bytes.
- GUID object {69680f4d-d8d9-11f1-a795-000000005aad} EXISTS in fixed hive (key present) and in both baselines.
- enum-after: bootsequence {69680f4d-...} present under loader {9dea862c-...}; in enum-before it is absent. Only enum delta (diff of enum-before/after = +1 line).
- debug Yes belongs to object {69680f4d-...} ("Windows 11 (kd)", path \Windows\system32\winload.efi, testsigning Yes, nointegritychecks Yes) — present in enum-before TOO, so not introduced by the edit; it is the pre-existing kd target.
- device/osdevice "unknown" on host for local objects in BOTH enum-before and enum-after; full-hive diff shows zero device elements changed. Unknown on host is not evidence of partition invalidity and is not grounds to change device. Not touched.

## Facts vs hypotheses vs unverified
- FACTS: hashes; 1 element diff vs before; 2 full-value diffs; type 7 + exact bytes; GUID key present; debug Yes on GUID object in both enums.
- HYPOTHESIS: bootsequence now points at the kd-enabled loader entry as intended.
- UNVERIFIED / out of scope: whether firmware/BCD actually boots (no device, no adb/fastboot/kd/ESP/reg load); device "unknown" underlying cause; whether BCD00000001 naming is harmless for real boot (service-name only, plausible but not proven on target).

## Gaps
- verify.py currently asserts full diff == 1 and will fail on the real 2-diff state; needs narrowing to exactly the two named paths, not a broad ignore. Not modified by me (outside my write boundary).
- No device-side validation; this is not bootability evidence.
