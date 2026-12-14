# HANG1 bounded ready-artifact review

## Verdict

**ACCEPT_OFFLINE_CURRENT_ARTIFACTS** for one bounded unchanged-p1x observation, subject to the coordinator's runtime state/source gates. No KD/device/signing action was performed by this reviewer. This acceptance covers artifact wiring and guarded host-RAM capture, not freshness of GPU readback or proof of a root cause.

Final reviewed SHA256:

| Artifact | SHA256 |
|---|---|
| preset-hang1.kd | be272d1aadc054060ada3d7c3711831b0385b0c21769739f30e8bd29c6f0f697 |
| capture-hang1.ps1 | 292c0d1d8ba113bc8a704a4ddbbb69610805729611b2ffc06286ad25864e32b2 |
| observe-hang1.ps1 | 6dd1f34c1b1618dc62a95a486d705962fd2d8be8e0ab4cfb21ee04e082f057e8 |
| run-hang1.ps1 | 0fca3c76d401a8f8f29f36c93b69eb98039a2bb5de203b28c843b9467b2c30d8 |
| prepare_hang1.py | 0639bd8d1ced7cefff3ff879520129e53b01a99a3c3f219ae9fdae5931772e96 |

## Scope and source gates

The independent source review is `buffer-review/EARLY1-SMMU.md` §§6–7, exact p1x unsigned SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`. It proves the direct resident point1b798 before BL10920/afb, x20=H, readback allocation18hex and ring allocation10000hex with corresponding free paths. These facts were inspected in the source report rather than repeated as a broad disassembly audit here.

Runtime service controls are unchanged EARLY1 baseline controls: signed p1x SHA1 `1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931`, stopped QCDX, Start4, valid signature, no override/armed, Guard0 required by RUN-HANG1. Coordinator reported those runtime gates separately; this reviewer did not query the device.

## Preset / startup / routing

prepare_hang1 pins the corrected EARLY1 source preset hash and replaces its common bu14 with direct bu15 at1b798. Other observer lines including FST8 and SMMU12 remain. New bu15 disables itself, captures t18=x20, prints `[HANG-EARLY-STOP]`, registers/count/root fields, then remains stopped. No compound `&&` expression or guessed HFI context is used. This is a direct CP HANG-branch observer, not a generic late-HFI counter.

Runner and observer both reference root `preset-hang1.kd`; observer requires ready_no_go, accepted30/rejected0, same BootId, matching current preset SHA1, live break and no blocked request. Manual fallback remains explicitly refused before state access. A matching HANG marker routes Event=HANG to capture-hang1; SMMU marker routes Event=SMMU. Actual clear command is **bc12;bc15**, followed by separate g with exit3/sameBootId. There is no HFI-only clear path. The inherited unused `$breakpoint` variable still mentions HFI14 but is never consumed; it has no runtime effect.

An isolated whole-observer integration fixture executed the actual copied observer with workspace-only mocks:

- HANG: `g → capture:HANG → bc12;bc15 → g`, exit0.
- SMMU: `g → capture:SMMU → bc12;bc15 → g`, exit0.
- Capture throws: `g → capture:HANG`, exit1; no clear and no second g.

All three passed. This tests event assignment and sequencing rather than merely searching for strings. Test and results: `test-hang1-observer.ps1`, `hang1-observer-test-results.txt`.

## HANG capture guards / content

The current command nests eight individual guards, in this outer-to-inner order:

1. PC=qcdx+1b798.
2. dwo(qcdx+1b794)=52815f60, the pinned mov-w0/afb fingerprint.
3. w0=afb.
4. x20 nonzero.
5. logical x20>>48 equalsffff.
6. x20 aligned to8.
7. t18=x20.
8. full H range1c00 valid.

Only inside those guards are H/descriptors/registers read and dump files written. Child readback18 and gpuring10000 dumps require `$vvalid` for the complete pointed ranges. No physical-address or MMIO read command is added. The three existing error-ring pointers remain the previously accepted host mappings. All false guards emit rejection/absence markers; they do not claim capture success by themselves.

MASM syntax for `$vvalid(Address,Length)`, logical `>>`, and bitwise `&` was checked against Microsoft's [MASM Numbers and Operators](https://learn.microsoft.com/en-us/windows-hardware/drivers/debuggercmds/masm-numbers-and-operators) documentation. No unsupported `&&` is used. Command-validator/ValidateOnly remains a structural check, not execution of the KD engine on this target.

Required files: H1c00, L02800, L1780, L2280 (hex). Optional files: gpuring10000 and mmu-readback18. Absent optional files are labelled OPTIONAL_UNAVAILABLE; present-but-wrong-size optional files fail. Missing/truncated required files fail. Exit0/sameBootId/current END marker and sizes are checked before CAPTURE_OK. Tag reuse is rejected.

The source report allows a useful H+registers+logs capture when optional pointers are unavailable. The final implementation now matches that contract instead of holding the target merely because an optional dump was skipped.

## SMMU route / error handling

The SMMU route calls the original capture-fwt3.ps1 with Event=SMMU and the same tag/KdDir. It retains PC3bac and three strict ring sizes; no HANG-specific stack layout is applied. The inherited stale-LASTEXITCODE check was removed: a successful same-process script need not refresh that variable; terminating capture errors propagate through ErrorActionPreference=Stop. Observer integration confirms failure prevents resume.

## Meaningful additional tests

The current actual size-contract tail was extracted and executed only against workspace fixture files. Six cases passed: required-only; all-six; short gpuring; short readback; short required H; missing required H. The first two accept, the other four reject, and required-only emits both optional-unavailable labels. Files/scripts/results: `test-hang1-size-contract.ps1`, `hang1-size-test-results.txt`. No KD functions or device paths were used by these fixtures.

Final checks also passed: check-script3/3 PS1, preset validator30commands/not_ok0, HANG and SMMU ValidateOnly. HANG character count varies with tag length; with `offline-review` it is1312 for the final guarded command, SMMU531. These checks do not establish runtime placement or the actual first-hit timing.

## Interpretation and remaining limits

Capture explicitly emits `[MMU-READBACK-MAY-BE-STALE]`. The18-byte buffer is initialized with ADAD sentinels and updated only when the relevant CP readback packet actually completes. Neither non-sentinel values nor a readable pointer prove the current translation generation. H13e0 is requested root state, not a synchronous hardware register read. Use the ring/packet/completion evidence to establish that link after capture.

Direct breakpoint placement avoids stopping at every common logger call, but the other diagnostic breakpoints and the capture itself still perturb timing. The stop is the first matched CP HANG branch after successful preset placement, not proof that no previous hardware/recovery event occurred outside these markers. Inspect accumulated rings for that distinction. No fence/preemption/event completion is forged.

If observer returns Event=none, that is not success or stability; inspect current status. Unknown stops remain held deliberately. Coordinator owns prompt capture/resume and end/cancel/flush, verifies the physical panel separately, and must not restart a live KD. Runtime mapping/freshness or device recovery is not asserted by this offline acceptance.
