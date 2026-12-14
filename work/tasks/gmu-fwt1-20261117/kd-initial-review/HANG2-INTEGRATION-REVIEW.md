# HANG2 integration and broker independent review

## Verdict and scope

**ACCEPT_CURRENT_ARTIFACTS** for the documented single-owner, unchanged-p1x first-HANG observation. Broker code/adapter and wrapper integration were independently read after the fixes below. This is not evidence that a live capture has succeeded or that the GPU mapping is defective.

No live KD/device/signing operation was performed by this reviewer. Eight isolated wrapper tests were executed with inert transport/broker fixtures and the actual epoch writer. Root separately reruns the builder's26 offline broker tests; this reviewer inspected those tests and the final code rather than duplicating that run.

Reviewed SHA256:

| Artifact | SHA256 |
|---|---|
| capture-hang2.ps1 | e53c3b45b72eda41ea401d69c05652dd792fbb93b4b7f2aff6c7a1540b03b4a6 |
| write_capture_epoch.py | 632e72d480045e0b9e2d1bbb9d1a056225de2672293a11a4b7673b5b08fdce99 |
| observe-hang2.ps1 | e799c7f0d79d52d2636eec87244e927d8f2d29944869a197d06ec29e44294f7a |
| run-hang2.ps1 | 0ff7eda0eff41684fd704bf4f0d036937244f0566a23619ea879c4dae87985a9 |
| buffer-review/HANG2/capture_ib_ram.py | a7b06e46e425d7d9c9de5b328f8397146bf2b1c85de8a58524869655a5f4ce78 |
| buffer-review/HANG2/transport.ps1 | de4739a516cf3bd3de7fc86c874cc49b872782e411eb79427d95f6a707fa49ef |

Full hashes including generator and unchanged accepted HANG1 preset are in `hang2-reviewed-hashes.json`.

## Wrapper / epoch binding

The final wrapper records sourceBoot before old capture for the live HANG path, then requires the same boot after accepted capture-hang1. ValidateOnly and SMMU do not enter the epoch/broker path. Capture-hang1's previously accepted source/site/H guards and file-size checks remain the initial provenance gate.

After capture, the normal ACK register proof nests **actual** `PC==qcdx+1b798` and `x20==$t18` and requires `[EPOCH-STOP-PROOF]`. This fixes the initial weak proof which merely printed PC/x20: the epoch writer's page-aligned `PC-1b798` alone was not proof of actual module binding. Regexes require full16hex-digit register values; no conversion through a PowerShell floating-point number occurs.

The actual Python writer validates the tag, positive BootId, canonical/aligned H and canonical PC/module alignment; uses Python exact integers; hashes newly captured H/gpuring/readback files; writes `{tag,BootId,HAddress,ModuleBase,StopPC,sha256,CreatedUtc}` with exclusive `open('x')`. Existing epoch or reused capture tag is not silently overwritten. Missing optional source hashes make the broker abort its optional walk before physical reads, not invent a source generation.

Wrapper launches broker with argv parameters for the same tag/KdDir/BootId and25seconds. Broker rc2 or any nonzero process exit throws and holds. A return0 (completed or explicit optional abort) is followed by an independent sameBoot/live-break/no-blocked-request check. Observer retains the accepted30-command HANG1 preset proof and only then clears12/15 and sends separate g. The wrapper itself never resumes or resets.

## Isolated integration tests

`test-hang2-integration.ps1` copies the actual current wrapper into a workspace fixture, supplies an inert capture-hang1 and transport library, uses the actual write_capture_epoch.py, and substitutes a mock broker CLI. It does not load the real KD library or touch C:\kd.

Eight cases passed: complete0; explicit optional-abort0; broker2→held error; changed boot after broker0→held error; blocked request after broker0→held error; SMMU→no epoch/broker; missing/wrong proof marker→no broker; source boot changes across old capture→no broker. The five broker-dispatched cases also assert exact64-bit module/H/PC strings, BootId and tag in the generated epoch. Results: `hang2-integration-test-results.txt`.

## Broker / transport code review

Source gate checks exclusive walk directory, epoch schema/tag/BootId and SHA256 of each captured source before deriving anything. It uses a normal stopped register query for PC/x20/start/completed fences, ties these to the epoch, requires a single nonwrapped started-incomplete batch and its preceding completed batch, and derives the last emitted root rather than using old-boot addresses. Requested H13e0, emitted TABLE_UPDATE and first readback qword must agree. Unknown type7 opcode/raw type4/unsupported packet layout, root/readback/TCR mismatch, absent generation or invalid descriptor cause optional abort.

The supported walk is intentionally narrow: startup TTBCR gate39-bit/4KiB, up to three table levels, validated descriptor form/alignment/leaf AF, bounded IB length and12physical-page cap. Each new physical page first requests its matching PFN; exactly one matching identity, nonzero reference, Active state and recognized cache attribute are required before any physical read. Cached/NonCached/WriteComb select only their matching flag. It never retries another flag or falls back to guessed memory.

The `!dq [c/uc/wc]` form and caching flags were checked against [Microsoft's physical display command documentation](https://learn.microsoft.com/en-us/windows-hardware/drivers/debuggercmds/-db---dc---dd---dp---dq---du---dw). PFN-gating and the current stop ownership are separate requirements; valid physical bytes do not establish their GPU generation.

Adapter allowlist is limited to the exact stopped register query, !pfn and !dq L200; normal Stay sender only. It checks boot/break and full sender consumed/ACK/exit/state before and after reads. Full page output bypasses the sender's8000-character JSON cap by reading only its acknowledged raw LogPos..LogPosEnd interval, with fixed generation/creation-time, ≤64KiB interval and exactly one anchored ACK. Repeated bare/CPU prompts are accepted in ACK/regs/page parsers. No whole-tail or rotated-log fallback exists. Page parser requires512qwords with exact consecutive physical row addresses before persisting4096bytes.

Python transport uses shell=False argv arrays and no visible console. Deadline leaves at least4seconds before starting a request; command timeout≤3seconds plus one-second lock wait and remaining-time subprocess limit. Subprocess timeout, nonzero transport process exit, malformed JSON/ACK/log epoch, stale boot or pending sender state is HOLD2. The broker never sends g, break-in, register writes, memory writes or resets.

## Findings resolved before acceptance

- Raw register/page prefix and ACK handling originally missed repeated prompts; final parser/adapter strips or accepts them.
- Unknown type7 opcodes originally passed through the bounded batch decoder; final code has an explicit verified opcode allowlist and a regression test.
- Native nonzero returncode is now a HOLD, even if a JSON envelope happens to look successful.
- Critical I/O masking is fixed: the source-only optional-abort try ends before broker.run. An unexpected error after transport starts, including response-log persistence failure before pending-status inspection, cannot be converted to safe optional abort. Broker.run returns HOLD2 on unexpected exceptions; manifest persistence failure also returns2. The builder added a disk-full-after-request regression test.
- Optional previous-IB mode now uses its own last root, not the active IB root. The normal wrapper does not request this optional mode.

## Limits that remain explicit

The broker's pre/post BootId checks are not an atomic expected-boot send primitive. The wrapper must own the sole stopped session throughout capture/proof/broker/final check: no other actor may g/reboot/restart KD. If that ownership cannot be maintained, this acceptance does not apply. A replaced wrapper can reuse BootId values; the existing architecture does not make arbitrary cross-owner histories trustworthy.

CPU stop does not stop the GPU. Readback TTBR1/TCR are startup snapshots, upper ADAD sentinel is intentionally unwritten, and even a root agreement does not prove current TLB/UCHE/current-IB-PC state. These are observations with generation constraints, not an atomic hardware snapshot or a diagnosis. Unknown format, nonRAM/PFN failure, missing optional source, deadline/page limit may safely produce optional_aborted; those are not evidence of an invalid GPU mapping.

No unresolved blocker was identified in the reviewed artifact version. Actual live engine parsing, current source/UEFI/USB state and capture results remain coordinator responsibilities. Check-script3/3 wrapper/observer/runner plus adapter passed; capture ValidateOnly retains HANG/SMMU validation only and does not execute the broker.
