# HANG4 independent integration review

**ACCEPT — bounded offline artifact review, 2026-11-18.** Applies to the exact hashes in `HANG4-MANIFEST.json`. No device, KD, signing, service, or target command was used in this review. Acceptance permits the proposed controlled experiment; it does not establish a working GPU or prove target runtime behavior.

## Scope and verification

Read the complete new `ring_selector.py`, broker derive/source/run/main paths and adapter, and inspected the versioned wiring. Ran `python review_hang4_static.py`: PASS. This independently establishes four exact source-to-destination wrapper transformations and AST equality of 15 critical helpers/methods against accepted HANG2: integer/hash/prompt/JSON/PFN/page parsing, RealTransport, broker deadline/command/page/translation/IB capture. Adapter comparison establishes that the only change from HANG2 is adding the second fixed SMMU register query to its allowlist. Parent independently reran the builder's 33 offline/mock tests successfully; this review inspected their scenarios rather than repeating that broad suite.

All four generated scripts equal the accepted HANG2/HANG3 scripts after only the requested path substitutions. Thus the original capture guards, exclusive epoch writers, 25-second invocation, same-boot capture binding, failure hold, and post-broker stopped/no-blocked checks remain in place. HANG delegation reaches `capture-hang4-hang.ps1`; SMMU reaches the HANG4 broker. The observer retains separate capture, breakpoint clear 12/15, then continue. An exception or nonzero broker result prevents that continuation. Preset and source producer hashes equal the previously accepted artifacts; no breakpoint or driver change is introduced.

## New selector

Candidate discovery requires the exact COND header and six-word payload. Body NOP and each enclosed packet require the supported type-7 encoding, reserved-bit rule, both parity bits, exact opcode/count sequence and bounded extent. The optional root block, readback destination/register, fence writes/completion copies, markers, amble control words, and terminal zero YIELD payload are checked. Variable IB addresses/counts remain bounded to the supported 39-bit/0x800-DWORD range. Candidates crossing physical EOF are refused.

Active and previous must both be valid, unique candidates. Duplicate fences, overlapping valid ranges, possible fence wrap/mixed epochs, and an invalid candidate with an active/previous raw fence hint abort selection. A partial unrelated future candidate is diagnostic and cannot supply a root or predecessor.

For each needed predecessor, fence-minus-one identity is necessary but insufficient: its physical end must equal the successor start. The sole supported wrap edge requires successor offset zero, predecessor end at a unique NOP whose exact length reaches DWORD 0x4000, terminal marker F1E2D3C4 and matching NOP start offset, outside all valid candidate ranges. Root discovery follows only these verified edges. A missing root, hole, unsupported padding, cycle, or ambiguity aborts. Numeric sorting supplies audit inventory only. Previous IB root discovery is separate; it cannot substitute the active root. Initial-prefix classification supplies no bypass of predecessor checks.

The reviewed real-fixture tests cover the initial HANG1 ring and wrapped HANG3 active b66/root-bearing batch, plus the physical EOF bridge. Adversarial coverage includes fake numeric predecessor, duplicate fence, gaps, bad tail, unknown active opcode/parity, partial unrelated future and mixed root epochs.

## Source, transport and failure boundary

Default StopKind remains HANG for the existing epoch schema. SMMU requires its context address and five source hashes. HANG checks current PC/module offset 0x1b798 and x20/H; SMMU checks PC/module offset 0x3bac, x21/context and t18/H, derives fences from captured memstore and checks supported nonzero fault status. Event-derived H remains the accepted producer authority, with complete node-zero/adapter/signature proof before assigning t18; prior HOBS is not substituted.

Both kinds require the supported static register table, H signature/active flag, exactly one started incomplete fence, root from the verified chain equal to H requested root and readback root, and supported startup TCR. SMMU additionally requires fault TTBR0 equality before any PFN request. Current source files are bound by the exclusive epoch and hashes. The two adapter register queries are fixed strings; physical reads still require the original allowlisted PFN then cache-matched full-page request.

Selection/source incompatibility is an explicit optional abort with no outstanding command. Transport uncertainty, pending request, unexpected failure after command processing, stale epoch and manifest persistence failure return HOLD/2. Full acknowledged raw-log interval recovery, repeated prompt support, boot/status rechecks, cache attributes, PFN identity, contiguous complete 512-qword page parsing, 12-page budget and deadline protections are unchanged. No continue, force, guessed physical probe or register write was added.

## Limits for the live result

Root must remain the sole KD owner throughout capture and broker operation; pre/post boot checks do not provide an atomic expected-boot argument to the existing sender. CPU break does not freeze GPU memory. Physical retained batch order plus consecutive fences supports the selected batch/root relationship, but does not prove current GPU execution PC, TLB/UCHE contents, current TTBCR2 or readback freshness. Startup TCR and TTBR1 are snapshots. Unknown layouts must remain optional aborts. Existing offline checks do not validate MASM expressions against the live debugger engine; the unchanged accepted producer/preset retain their previous engine validation scope.

No unresolved blocking defect found in the reviewed artifact set. Record raw captures, epoch, selector audit and final manifest for the next run. A completed RAM walk establishes captured IB bytes under these gates, not successful GPU initialization.
