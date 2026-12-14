# Independent lifecycle review — local only

2026-11-18. Scope: `lifecycle.py`, `test_lifecycle.py`, `README.md`, and the binding of `engine-evidence/size-evidence.json`. No device, attach, endpoint, debugger process, or C:/kd access was used by this reviewer. Only this report was authored.

**ACCEPTED as INJECTED_ONLY_NOTLIVE.** No unresolved blocker remains within the stated local model scope. This is not production installation/cleanup transport or hardware readiness approval.

## Reviewed behavior

- Exclusive operation lock and flushed `install_pending` intent precede the mutating exchange. Uncertain/missing installation receipts preserve pending state. Cleanup handles both pending and installed records. Existing records prevent retry/rearm even after cleanup.
- Identity binds signed p1x hashes/timestamp, current module base, boot, debugger session, and module load incarnation. Context requires confirmed stop/noPending and stays unchanged across each exchange. Persisted source, engine, kernel and clock identities are checked during cleanup.
- Installation is restricted to current module-entry RVA1335f0, exact timeout RVA2bec5c/DWORD90fff468, vacant ID17, and consistent ARM64 execution-slot inventory. Each mutation requires an atomic compare-before-mutate receipt; collision/replacement refuses mutation in the simulated contract.
- Required facts have no valid defaults: GetType DATA1/ARM64AA64, GetDataParameters execute4/exact Size, flags enabled|one-shot14, address, owner and GetCommand. Proposed action is `.echo [HFI-TIMEOUT-STOP:<owner>]; r pc`, with no sequence/caller filter, guard-based continue, automatic g, wildcard clear, software PAGE breakpoint, or rearm. The text command remains explicitly inert and parser-unconfirmed.
- Exact request/operation/owner/context/clock ACKs must be synchronous and bounded, with ordered start/end within local before/after readings. The <=90s deadline starts before inspection and includes installation/cleanup. A last clock read prevents installation after a slow journal write exhausts the deadline. Late safe cleanup uses a separate bounded exchange and retains HOLD/deadline_met=false.
- Absence is not consumption proof. A consumed result needs the exact owned one-shot event. Foreign ID17 or changed parameters remain HOLD.
- Default evidence refuses. Arbitrary verified/reviewed booleans cannot unlock installation. The canonical Size4 record pins exact engine version/SHA and local artifact SHA. Engine-only proof explicitly retains NOT_VALIDATED_LOCAL_DUMP for the target kernel; runtime kernel identity is independently held stable. This review checked the evidence manifest and every referenced artifact digest for consistency, but did not repeat the separate engine investigation.

## Findings corrected during review

The initial model silently defaulted missing typed facts, accepted contradictory free-slot inventories, lacked atomic mutation receipts, and could dispatch installation after a slow intent write exhausted its deadline. These were corrected and covered by focused regression simulations. Independent probes reproduced the saturated-slot and delayed-journal failures before correction.

One additional concrete probe reproduced an adapter clearing both owned17 and foreign3 while the wrapper returned CLEARED. This was corrected: identical unrelated breakpoint objects are now required before/after every mutating receipt, and deletion/modification returns HOLD while retaining the prior persistent state. Both install and clear adversarial regressions pass. This detects a contract-violating adapter after the event; it does not undo or prevent arbitrary injected code from mutating objects.

## Readiness boundary

A real adapter is absent. Native typed readback, exclusive sender/source epochs, pending-request handling, compare-and-mutate ownership mapping, physical comparator availability/programming, PAGE hit behavior and text parser evaluation are therefore unverified. The clock model detects deadline violations; it cannot interrupt a blocking arbitrary transport or schedule a future cleanup by itself. A production supervisor must establish the 90s install-through-cleanup bound. These are concrete blockers to hardware readiness, not failures of the stated local simulation scope. No hardware action is authorized by this report.

## Final independent verification

`python -m unittest discover -s work/tasks/gmu-fwt1-20261117/hfi-breakpoint-local -p test_lifecycle.py -v`: **30/30 PASS**. Final source review confirms the narrow last patch rejects unrelated-object changes. No further broad testing was performed.

| Artifact | SHA256 |
|---|---|
| lifecycle.py | `2e3532e1c2d43c4aec02ab0e0e3b7aa826ef24324ec67c53ab2e7d06df1b9bac` |
| test_lifecycle.py | `f752e21b81d893ec91c09fd6efc1908bbf1e89a393e7884e9dbc245b8c1af2ea` |
| README.md | `e4172c1bcae37d77c49508167623d5eba968e51d402f9f74e4d91c9de73f4a8f` |
| engine-evidence/size-evidence.json | `a2cb35862fc8f76ad21989f2d1d8fdc203831cb4779ecbb36cdd800aa5da3a46` |
