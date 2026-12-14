# HANG8 independent integration review

**ACCEPT, 2026-11-18, for the exact hashes in HANG8-MANIFEST.json.** Scope: new adjacent-child selection, versioned broker/wrappers/HANG epoch writer and strict dual-source CP helper8. No unresolved blocking defect found. Offline only; no live KD/device/service/signing action and no frozen H7 file changes.

## Reproducible verification

- Ordinary HANG8 broker discovery:27/27 PASS, independently rerun with saved H7/H6 source data and mocked transport only.
- Native helper8 discovery:17/17 PASS, independently rerun. Production helper is copied with its library import replaced by an inert sender; ValidateOnly paths do not access KD. Tests cover full HANG and SMMU Install→Capture, sender/raw-interval failures, strict source-kind/context/hash/PC rejections and generated SMMU guard order.
- Own test-hang8-observer.ps1:6/6 PASS with inert capture/sender/CP process. HANG and full SMMU install their corresponding source kind before clearing12/15 and separate continue. Core-only SMMU without epoch explicitly skips CP and follows normal clear/continue. Capture failure or either HANG/SMMU Install failure prevents clear/continue.
- Source base ValidateOnly independently returns1835core/2948queue/1055log characters. Base8 is byte-identical accepted H7, so the already reviewed HFI allocation, length, exclusive JSON, partial-bundle and timeout/lock rules remain unchanged.
- review_hang8_static.py: PASS. All20 existing H7 functions/methods except run are AST-identical, including inherited capture_depth1. Removing the single old prefix_sizes call and single new depth1 call makes run identical. Existing depth1.py, ring selector and adapter are byte-identical. CP transport/helper function block is byte-identical to accepted H7. An isolated copy of prepare_hang8.py reproduces all5 PowerShell files and new epoch writer byte-for-byte, without writing root artifacts.

## Child selection and bounds

adjacent_children.plan_children first invokes the accepted H5 pure plan. This parses the entire parent PM4 stream, validates all explicit opcode3f/count3 calls (including unselected ones), preserves exact counts/39bit alignment/end bounds/parent exclusion and rejects conflicting same-VA lengths. Exact repeats are deduplicated in encoded-call order. New pair selection does not scan arbitrary payloads for pointers.

Every pair of distinct unique children is checked for partial overlap, including pairs examined after an eligible candidate was found. Any overlap aborts selection. Candidates require exact address-range adjacency in either direction, union<=0xc00bytes and at most2virtual pages. Iteration uses original unique encoded order i then j>i; first eligible pair wins, and output keeps that order. No numeric address sort is used. Candidate inventory/count remains diagnostic. Adjacency means contiguous VA ranges, not consecutive parent-call positions: saved H7 selects unique indices[1,4], among3eligible pairs, with2088bytes on one virtual page.

When no eligible pair exists, selection falls back to the accepted first two unique children (or one if only one exists). The0xc00 union bound applies to chosen adjacent pairs, **not** to the legacy fallback; individual H5 limits remain at most0x400DWORDs/2virtual pages, under the existing global12-physical-page and25-second budget. Tests exercise encoded versus numeric order, reverse VA order, exact boundary/two-page pairs, later eligible pairs, exact repeats, later overlap/conflict, invalid unselected range, fallback and saved real H6/H7 data.

The inherited capture path saves each selected declared range exclusively under the active verified source root. PFN Active/reference/cache checks precede each physical page read; full-page contiguous parsing, raw ACK transport, same-boot stop, shared cache/page/deadline and unexpected-error HOLD are unchanged. Saved H7 mock needs5pages/12calls with the shared data page read once; that topology is not a future guarantee. Decode only annotates deeper references; they are not followed. Partial16-byte evidence/hash survives invalid next translation or transport hold. Exclusive/persistence uncertainty returns HOLD/2, preserving prior evidence and not resuming.

These selected bytes are typed resource evidence. The policy does not prove the GPU executed either selected IB, that the chosen pair is uniquely relevant, that child-root/lifetime state never changed, or that an invalid captured FAR completion identifies the missing fault resource. No allocation/root/order/lifetime patch is part of this acceptance.

## Explicit epoch and observer integration

write_capture_epoch8.py differs from the accepted HANG writer only by adding StopKind='HANG'. The HANG wrapper points to writer8; SMMU keeps its accepted writer with explicit SMMU/context. This resolves helper8's intentional refusal of missing/unknown source kinds while leaving frozen H7 unchanged. Existing tag exclusivity, source hashes and source-boot binding remain intact.

Observer8 runs CP Install only when the just-completed capture has an epoch, passing actual Event as SourceKind. A core-only SMMU has no supported H/source epoch and produces DRIVER_CP_UNAVAILABLE_NO_SOURCE_EPOCH rather than a fallback H. Malformed/stale epoch or nonzero Install process exit throws, preventing breakpoint clear and continue. New observer order is independently tested as above.

## SMMU CP helper8

Helper8 SHA256 e836f63d3b4468de2601a1dac5da1d3d7f11623280d249fa7bcd4e12ff9c0466 keeps accepted H7 sender and persistence functions unchanged. Explicit epoch kind is case-sensitive HANG/SMMU, and an explicitly passed SourceKind must match it. Source tag/BootId/module/H/kernel alignment/H-file size/hash/original D are checked before Install. Module-base equality is now also a target guard.

HANG keeps accepted PC1b798/fingerprint52815f60/w0afb/x20=H=t18 guards. SMMU instead requires actual PC3bac and x21==epochContextAddress, readable event3c, nodeDWORD+38 zero, nonzero canonical/aligned adapter pointer, readable adapter640, and derived Adapter638==epochH==t18. Only then are full H signature/active/originalD/readability/vtable/register-map binding checked. Parent slots are validated before nested loads. Tests cover node/context/H-chain/mapping refusal and guard ordering. It adds no SMMU fallback to stale HOBS and never calls a driver collector or accesses new MMIO.

Capture remains the naturally reached post-read190a4 route with exact fingerprint, current original H/D, x25 identity and source-owned stackSP+78 length38. The copied sender requires acknowledged/consumed/exit0/sameBoot/break/exact token, actual log generation/creation before and after bounded raw interval, one anchored ACK and END before ACK. Exclusive sender/interval/capture files and atomic arm-state updates preserve HOLD on ambiguity or persistence failure. Command+128ACKreserve<=3900 remains enforced, as do7-second send/1-second lock limits.

Strict arm metadata includes SourceKind and ContextAddress as well as H/D/Boot/source epoch/hash. Capture checks all these against the same source epoch. Saved output remains38-byte driver state plus fresh H1c00 and L02800, with exact sizes/hashes and no continue in helper modes.

One-shot bp16 is consumed by the first natural190a4 invocation, including a guard-failure invocation that prints unavailable and continues. No natural invocation, wrong context or collection after reset are valid unavailable/limited outcomes; no automatic rearm is authorized. Root must supervise the<=90-second phase and ensure16consumed or explicitly cleared before ending the run. Sequential register/host/GPU-memory observations do not establish an atomic retired CP instruction or pre-reset timing. Sole KD ownership remains necessary; no independent sender/reboot may race this workflow.

Frozen H7 outcome motivated the new coverage but is not replayed as a live input: addresses, roots and pair selection must always be rederived from this run. Raw captures, partials, epoch, sender intervals and manifests must be retained even when optional parsing refuses a shape.
