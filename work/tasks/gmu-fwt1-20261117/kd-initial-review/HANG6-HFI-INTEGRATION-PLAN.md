# HANG6 same-stop HFI host snapshot integration

**Design recommendation; not a live-ready artifact approval.** Offline review of `capture-fwt4-snapshot.ps1`, `fwt2-hfi-capture.kdc`, accepted HANG producer/wrapper, and prior HFI analysis. No live KD/device/signing or HANG5 modification performed.

## Minimal change

Use a versioned command builder returning a guarded KD command plus the expected file-size table, with no send/continue inside the builder. Invoke a new versioned host-HFI helper from the HANG wrapper after accepted core RAM capture and same-stop proof, before the optional physical IB broker. Keep the HANG5 broker, selector, adapter, epoch schema and breakpoint preset unchanged. Do not put HFI requirements into the existing physical-walk epoch: those additional blobs describe a related host observation, not translation-root proof.

Capture four additional blobs under the already exclusive run tag; reuse the same-stop existing H and L0/L1 captures for the seven-blob logical bundle. Record this mapping in an exclusive HFI sidecar manifest rather than overwriting/copying existing files. This avoids the legacy script's tag-conflict guard and duplicate writes. Missing HFI objects must leave the successfully captured core/IB source bundle intact.

Do **not** call the old snapshot script verbatim. Its sole target guard is t18 nonzero; it lacks current HANG site/object binding and child mapping checks, uses a hardcoded KD root, an unanchored end marker, and does not enforce the full acknowledged sender/status contract. Its inherited x19/x21 request-record print is meaningful only at the specific HFI request stop: HANG x19/x21 must not be treated as request pointers.

## Exact capture expressions and byte budget

Let H be the currently proven x20=t18 object; Q=poi(H+1580), S=poi(Q+120). These are runtime-derived pointers, never saved addresses from a prior boot.

| Logical part | Runtime source | Bytes | Treatment |
|---|---|---:|---|
| H | H | 1c00 | reuse core H.bin |
| ring-hfi-l0 | poi(qcdx+1c6b80) | 2800 | reuse ring-hang-l0.bin |
| ring-hfi-l1 | poi(qcdx+1c6c18) | 780 | reuse ring-hang-l1.bin |
| hfi-q118 | poi(Q+118) | 90 | new guarded write |
| hfi-q120obj | Q+120 | 100 | new guarded write; **inline window, not S** |
| hfi-qdata | poi(S+18) | 3000 | new guarded write |
| gmu-log | poi(H+1a48) | 4000 | new guarded write |

Sizes are hexadecimal. Extra bytes are 0x7190 = 29,072; logical seven-blob total is 0xbd10 = 48,400. Include no extra DTCM/MMIO, stack, oversized queue-header allocation, or guessed request-list capture. An optional memstore60/ringstate10 capture is a separate source-proven addition and is not included in this budget.

## Required guards and result binding

1. Host status Verdict ok, Alive, confirmed break, same BootId as the core capture, no blocked request; root remains sole sender. Require unused four destination paths and unused HFI sidecar. Accept only a validated tag/path under KdDir/log.
2. Repeat accepted nested target guards: PC=qcdx+1b798, fingerprint dwo(qcdx+1b794)=52815f60, w0=afb, x20 nonzero/kernel-canonical/aligned, x20=t18, vvalid(H,1c00). Checking H78 magic and H7c active is an additional conservative availability gate; failure should yield an explicit unavailable snapshot, not a guessed alternative object.
3. Before *any* nested dereference, validate the parent slot and then the child. Q must be nonzero/kernel-canonical/aligned and readable through Q+220 (the inline q120obj window ends there). Header pointer poi(Q+118) must independently be canonical/aligned/readable90. S must independently be canonical/aligned and readable through S+20, permitting its +18 qword load. Its data pointer must independently be canonical/aligned/readable3000. GMU-log CPU pointer poi(H+1a48) must independently be canonical/aligned/readable4000. H full-range validation already covers H1580/H1a48 slots.
4. Use nested `.if` conditions, no MASM `&&`. Per-component unavailable branches print fixed explicit markers; complete mapped branches write only their exact fixed span. A terminal marker outside the per-component branches distinguishes a fully processed optional capture from an unexecuted/wrong-stop command. Do not claim complete HFI capture unless all four new files have their exact expected sizes and the three reused files also have expected sizes.
5. Sender must be exit0, acknowledged, consumed, same BootId, TargetState break, valid ACK; match the terminal marker as an anchored repeated-prompt line in this command's fresh output. Recheck status/break/BootId and blocked-request state after it. Timeout, pending/unacknowledged command, stale boot, malformed completion or persistence failure means HOLD: no epoch/broker/continue afterwards. Do not clear blocked state or retry a possibly pending write.

## Time and failure policy

One extra ordinary command, timeout5 seconds and LockWaitSeconds1, adds a configured sender wait budget of approximately six seconds, plus local file/status/manifest work. This is **not** a hard upper bound on target execution: timeout can leave the command pending and must HOLD. Do not inherit Invoke-KdSend's default 60-second lock wait. No extra KD roundtrips per queue, automatic retries, or offline analysis while holding the CPU stopped. Preserve the existing broker's independent 25-second/12-page bound; this snapshot consumes no physical page budget.

Record component availability, expected/actual sizes, hashes, addresses, same BootId, stop PC/H and core-capture association in a new exclusive sidecar. A known unmapped component after a fully acknowledged, still-stopped command may be a clearly labeled optional-unavailable result; partial/wrong-size output must never be called complete. Unexpected transport or persistence errors must hold rather than silently continue. Preserve already written files on every refusal.

## What this can establish

The H binary already contains counters196c/1970, flags15c8, words1a30..1a38 and address fields1580/1a48/1a78; decode them offline. Header90 plus qdata3000 can preserve retained queue positions and raw ACK/message bytes at this first HANG stop. GMU-log4000 preserves its raw retained journal, with prior occupancy/order caveats. Compare queued sequence/header evidence with H counters and journal; counters4/start3 alone do not establish absent replies or a continuously stalled GMU. A timeout increment can coexist with a late reply, as proven in EARLY-HFI.md.

This stop is before continuing the trapped HANG logger call. It does not prove no earlier startup reset occurred, nor identify a live timeout request. Do not dereference x19 as a request here. CPU break does not freeze firmware queue/log writers, so the four files are sequential observations within one CPU stop, not an atomic GMU snapshot. Readability is not allocation-lifetime/freshness proof. Existing captured layouts support these sizes, but exact p1x Q/header/data allocation and teardown ownership should be attached before declaring the new producer source-proven. GMU host log allocation evidence exists in buffer-review/EXPLICIT-STORAGE-SCOUT.md; do not expand its 4000-byte span.

## Necessary offline acceptance checks for the versioned implementation

Validate generated command without sending. Exercise wrong PC/H/BootId, missing Q/header/S/data/log, repeated prompts, stale/end-marker refusal, partial/wrong-size file, pending sender, post-command boot change and sidecar write failure with inert mocked sender only. Assert no continue, no broker invocation after uncertain transport, no override of existing H/L0/L1, and exact wrapper diff. This review does not approve a not-yet-built implementation or substitute mapping checks for outstanding allocation proof.
