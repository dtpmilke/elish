# Early HFI stop: resident software breakpoint

> Superseded syntax: the historical `preset-early-hfi.kd` compound `&&` expression was rejected by KD MASM. Use the corrected root `preset-early1.kd` and final paths/hashes in EARLY1-ARTIFACT-REVIEW.md. The callsite/register/timeout analysis below remains applicable; the earlier static PASS did not prove engine expression syntax.

## Result

**Accept the proposed resident breakpoint design for independent review.** Isolated candidate: `preset-early-hfi.kd`, SHA256 `2dd3dd2293de262794fc5a2afff5246132c7abaf9c3b752b0dbd3e2f87da831e`. It is copied from root `preset-fwt3.kd` SHA1 `5f53e7ae772d7d43a7d8b3fb323dc853b4131a50`; root preset was not changed. FST bp8 and every other original top-level observer are preserved. Only the nested ba14 is removed from bu11; `$t17=0` and resident bu14 are added before `bl`. The accepted timeout hit disables bp14 and stays stopped, without capture/disk writes or g.

Checks: `check-script` OK; `validate-preset` **30 commands, not_ok=0**. This is not a live parser/placement or first-timeout result. Coordinator must independently review the exact bytes/diff before use.

## Exact source and timeout branch

Source `work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys`, SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`. `audit_early_hfi.py` checks this digest, maps RVA via pefile, and disassembles actual bytes with Capstone; output `early-hfi-disasm.txt`. No REA provider was available. All actions in this task were offline.

| RVA | Exact instruction / effect |
|---|---|
| 2bec1c | `mov x0,x19`: wait object is the request record |
| 2bec20 | `blr x8`, from IAT14a370 = KeWaitForSingleObject |
| 2bec24 | `mov w23,w0`: wait result |
| 2bec28 | `cmp w23,#0x102` |
| 2bec2c | `b.ne 2bece8`: all non-STATUS_TIMEOUT returns skip increment |
| 2bec30 | `ldr w8,[x21,#0x196c]`: old timeout count |
| 2bec34 | `add w9,w8,#1` |
| 2bec38 | `str w9,[x21,#0x196c]` |
| 2bec3c | `ldr w1,[x19,#0x24]`: request seq |
| 2bec54 | `mov w0,#0x497` |
| 2bec58 | `bl 10920`; return LR=2bec5c |
| 2bec5c onward | request-list lock/removal/cleanup, then return |

At **entry10920 before its first instruction** the caller has not overwritten x19/x21/w8/w9: x21=H, x19=request, w1=request seq, w8=old counter, w9=new stored counter. Event id w0=497 plus exact LR2bec5c identifies this callsite rather than another logger user. First counter increment should yield `w8=0`, `w9=1`, `[H+196c]=1`. Captured start count `[H+1970]` need not be1; do not filter it.

**Counter meaning:** the direct increment is specifically for `KeWaitForSingleObject` returning `STATUS_TIMEOUT (0x102)`, not any failed ACK/result. However, this is not identical to a final failed transaction: after cleanup, 2becdc–2bece4 tests `[request+0x28]` and changes w23 to0 when a reply pointer has appeared. A late reply can therefore coexist with an increment. Capture the full `{flag,seq,reply-low,reply-high}` at request+20 and the actual queues; do not infer no reply solely from the counter.

## Why use 10920

10920 belongs to `.text` RVA2000,size147dfc, characteristics68000020 (NOT_PAGED). The wait branch2becxx belongs to PAGE RVA25e000, characteristics60000020. Direct `bu qcdx+2bec30` would be physically before increment but still has the previously observed pageable-code placement problem. Do not patch PAGE code or claim that a deferred address proves insertion. The resident logger stop is physically **after the increment**, but before the current497 record is emitted, before timeout cleanup and before the caller can begin its reset handling. Its old/new register values retain evidence of the first increment.

Minimal trap line used in the isolated candidate:

```text
bu14 qcdxkm8250+0x10920 ".if ((@w0 == 0x497) && (@lr == qcdxkm8250+0x2bec5c)) { bd 14; r $t18 = @x21; r $t17 = @x19; .echo [HFI-EARLY-STOP]; r pc; r lr; r w0; r w1; r w8; r w9; r x19; r x21; .catch { dd @$t18+0x196c L2 }; .catch { dd @$t17+0x20 L4 }; .catch { dq fffff780`00000008 L1 } } .else { g }"
```

No `ba` depends on the first H-OBS. The current call's real x21/x19 provide context and request, including init/table/start transactions preceding the first vote. Hit bp14 is disabled, not deleted, so capture can be reviewed before `bc14` and separate g. Unmatched logger invocations auto-continue. Keep the existing FST/POLL etc observers unchanged for a single observer change.

**Measurement limit:** software breakpoint10920 is a common logger entry. Its condition runs on every hit even when false; this introduces debugger overhead and may affect timing. It is a bounded first-event diagnostic, not a transparent observer or a stability test. Disable/delete it after capture. Do not leave the target stopped while doing offline analysis.

## RET1: established late capture, unknown reason

`ret1-20261118-prep.json` confirms ready_no_go,28accepted/0rejected and the original preset. In the current RET1 portion of the transcript H-OBS at line3480 records H=ffffba8d2417b000; first printed HFI-TMO-STOP is line3655. It stops at2bec38 with x21=$t18 equal to that H. The captured H blob contains timeout count4/start count3 **before** this store, so this is the fifth increment, not the first.

The captured L0 has four prior497 records from LR2bec5c, request seq34,35,36,37 (hex). Their paired c88 records are also present. This independently corroborates earlier timeout waits. The current497 is not yet present, as execution stopped before the store/logger call. L0 also contains afb/2fb7 records; absence of a prior SMMU trap does not establish absence of prior render/reset activity.

Why ba14 first stopped late is **not established** by these artifacts. H-OBS did not dump initial196c/1970, and it is a vote wrapper (`21e24 b 2bd950`), not the generic HFI send entry. Earlier init requests may already have timed out before it armed the watchpoint. Missed/lost hardware watchpoints are another possible mechanism, but neither per-core loss nor debugger failure is proven. Do not select one explanation without evidence. The new software trap removes both dependence on H-OBS and the data-watchpoint mechanism.

## Capture guard and next acceptance

The existing capture guard `PC==qcdx+2bec38` must be adapted by root; otherwise it correctly refuses the new stop. Require all: PC10920, w0=497, LR2bec5c, non-null x19/x21 and t18=x21/t17=x19 in the same boot. Snapshot H+196c/1970 and request+20 before using the existing queue/log/ring readers. With oldCount0/newCount1, label first wait timeout; otherwise label a late capture and preserve its context, rather than declaring first by marker name. Current transaction's497 log record is expected to be absent because the software breakpoint is at logger entry.

Before live use: current exact driver/bytes, confirmed initial stop, accepted preset and `bl` entry14, no nested ba14, prepared bounded capture/resume owner. Capture failure must leave an explicit stopped status; success must clear14 and send g separately. Do not infer device recovery from g alone. No hardware test was run for this candidate.

