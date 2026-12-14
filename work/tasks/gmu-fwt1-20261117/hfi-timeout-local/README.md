# Local-only HFI timeout command proposal

Later local validation confirmed canonical API Size4 on pinned dbgeng SHA256 ad50a89dea9ec578a2db92273eccd6cd96f068a63e0b7b9fe8b9d74fdd73707b; see `../hfi-breakpoint-local/engine-evidence/size-evidence.json`. Current generated metadata selects4, while `ba` parser and hardware arming remain unvalidated. The older unresolved-size description below and local-review.proposal.json describe the previous phase; local-review-size4.proposal.json is the updated synthetic example. No live sender or installation is emitted.

Status: **LOCAL_ONLY_NOT_READY**. This directory contains a pure local generator and tests. It has no sender, imported live harness, target connection, install script or automatic execution path. Hardware installation remains blocked pending a reviewed production adapter and actual target validation; canonical Size4 is confirmed only for the pinned engine API. No `ba` command is emitted.

Generate an inert JSON proposal from the pinned unsigned p1x PE:

```powershell
python work/tasks/gmu-fwt1-20261117/hfi-timeout-local/generate.py --module-base 0xfffff8016a000000 --boot-id 123 --tag local-review --include-gx-packet --output work/tasks/gmu-fwt1-20261117/hfi-timeout-local/local-review.proposal.json
python -m unittest discover -s work/tasks/gmu-fwt1-20261117/hfi-timeout-local -p test_generate.py -v
```

The module base and boot above are examples, not current target facts. Output is created exclusively and existing files are refused. `--binary` permits an explicit local input path but its bytes must still match the pinned SHA256. The generator checks ARM64 PE identity, entry RVA1335f0 in `.text`, timeout RVA2bec5c in PAGE, DWORD90fff468, and both three-queue static profiles.

The JSON contains proposed sequential commands, not a runnable script. Default order is source bind, H1c00, waiter38, saved caller/sequence, three ownership-gated HFI spans90/100/3000, independent GMU log4000, final source proof. Optional GXpacket10 comes after saved caller/sequence and requires saved LR=module+2bdc9c, waiter=SP+90 and readable SP+c8..d8. The first timeout is never filtered by sequence or caller. Reply pointer waiter+28 is retained only as raw bytes and never dereferenced.

Every command is independently bounded to3900 ASCII bytes including128 bytes reserved for a future transport acknowledgement. The `bind-source` command reserves debugger pseudo-registers t10..t15 to retain H,Q,waiter,SP,caller and an epoch cookie. Each later command rechecks exact PC/fingerprint/status, canonical aligned/readable parents, H magic/active flag, current H1580→Q relationship and the bound source tuple before a write. Nested conditions preserve parent-before-child evaluation. `[HFI-U]` means that command is unavailable and the future consumer must stop/review; it must not claim completion from an echo after `.writemem`. Exact output lengths and command responses require independent validation.

Current H228/H230 allocator/free callbacks, Q shared descriptor size30b8, CPU alias and retained owner, selected module profile, version/count, all three indices/capacities/offsets/data aliases and sentinel gate HFI captures. Q+120's100-byte span remains inline inside Q. Log ownership is independent. A failed optional gate does not remove preceding core files or authorize fallback access. L0 is omitted and explicitly marked UNAVAILABLE_ALLOCATION_LIFETIME_NOT_PROVEN. The legacy2800-byte request and current global slot1c6b80 do not establish allocation/lifetime. No L0 memory command is emitted.

Boot/module identity, exclusive source epoch, stopped transport, no pending request and no intervening resume must be enforced **before every command** by a future reviewed consumer. Boot is not represented as a fictitious target register or a `$t18` assumption. Same PC and pointers alone do not prove that no resume occurred. This directory intentionally supplies no such consumer and claims no successful capture.

These are sequential RAM observations. CPU stop does not freeze GMU DMA. H7c inactive explicitly refuses; there is no ownership fallback. Without reply bytes the result cannot distinguish a late ACK from an error ACK. Nothing here emits `.call`, new MMIO, software PAGE breakpoint, hardware install, continue, reset or boot commands. Source rationale remains in `../native-wddm-review/HFI-TIMEOUT-BA-RECIPE.md` and `HFI-OWNERSHIP-P1X.md`.
