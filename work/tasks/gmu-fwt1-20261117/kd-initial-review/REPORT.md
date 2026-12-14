# Initial stop: isolated prep candidate

## Result

`kd-prep-boot.candidate.ps1` is a local, tested candidate. Production `tools/kd-v3` is unchanged. The initial task performed no `C:\kd` reads/writes, live wrapper operation, device commands, signing, or deployment. The follow-up below read the current KD log/report with explicit coordinator authorization; it did not mutate them or send commands.

The original prep waits for a fresh stop line, then insists the status already be `break`. The wrapper deliberately treats stop symbols as candidates until it sees a stable prompt (kdwrap.ps1 around 263–281); the initial `nt!DebugService2+0x8:` can therefore leave status `connected`. The sender's ordinary gate rejects that state; its `Force` option bypasses the state gate, not the liveness/ACK/boot machinery. Blindly forcing the preset would bypass the required evidence.

The candidate adds `initial-stop-proof.ps1` and retains the existing startup/Fresh protections. It points at the canonical tools library and wrapper, not copies. After the current prep's log token:

1. Require trusted `no_debuggee` baseline with live wrapper/KD, positive PID/start ticks and boot identity.
2. Reject rotation, wrong token, stale/dead status, changed boot/PIDs/start ticks, running/fatal/no-target states, unresolved request, or observed continue/loss/fatal in the window.
3. An already confirmed `break` is accepted. A `connected` state requires a fresh `Kernel Debugger connection established` line followed by the exact initial symbol `nt!DebugService2[+0x...]:`.
4. Send only `.echo __KD_INITIAL_STOP_<random nonce>__` with `Force`. Require consumed command, exit0, actual nonce output (not command echo), ACK and same BootId.
5. Require the wrapper subsequently to confirm `break` in the same session. ACK with status still `connected` is insufficient. No preset or g is forced.
6. Recheck same session and `break` before every preset command, before/after `bl`, and require per-command consumed/ACK/sameBootId. A failed preset ACK or changed boot stops before `bl`/g. `-NoGo` still returns `ready_no_go`, with `InitialStopProof` included in prep-report.

The fallback sends no break-in request and performs no additional restart. It cannot prove runtime correctness from offline mocks; it specifically avoids accepting the ambiguous ACK-only state.

## Verification

Run from project root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File work/tasks/gmu-fwt1-20261117/kd-initial-review/test-initial-stop-proof.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File work/tasks/gmu-fwt1-20261117/kd-initial-review/test-candidate-integration.ps1
```

Results: **35 helper cases PASS** and **9 isolated whole-candidate integration cases PASS**.

Helper cases cover: existing break; connected→nonce→break; running; fatal; no-target; stale; boot/PID/start-tick changes; log rotation; generic breakpoint instead of initial symbol; observed continue; unresolved request; wrong window; untrusted baseline; probe timeout/wrongBoot/wrongNonce/notConsumed; ACK with no prompt; fatal/stale after probe.

The integration test generates a workspace-only fake library and runs the actual candidate in separate PowerShell child processes. Successful cases accepted a preset only after confirmation and used Force exactly once for the nonce (zero when already break). Initial live/fatal/stale cases returned original exit30/37 with **zero commands**. Changed boot at initial stop returned33 with zero commands. Changed boot in preset ACK returned34 and did not send `bl` or g. `-NoGo` was enforced in all cases.

`test-candidate-integration.ps1` writes only its own `fixture/` subtree; it does not load the production library and does not touch real process/session files. All four scripts passed PowerShell parse/check-script. The test copies substitute exactly the candidate's tool-root line and keep all other candidate code intact.

## Limits and use

Use the candidate path directly for a controlled new prep; do not overwrite production tools before coordinator review. Its report `ready_no_go`, original preset hash, accepted count and BootId remain compatible with the existing observer's normal path. A connected ACK that does not cause a stable prompt is intentionally a refusal; manual forcing of preset is not an automatic fallback.

No live initial stop has been tested. Wrapper restarts during the wait are rejected by identity checks even if BootId repeats. Changes between the final check and sender publish remain subject to the existing sender/wrapper guards; no global sender gates were relaxed.



## CRLF follow-up after the first hardware refusal

The coordinator reported `initial_symbol_missing`, accepted0, probe=null. A read-only check confirmed fresh connection and `nt!DebugService2+0x8:` lines in the same log. The original connection regex excluded both CR and LF before `$`; in .NET multiline mode `$` matches before LF but not before the preceding CR. Thus normal Windows CRLF caused a false refusal. This was an avoidable fixture coverage gap in the first candidate.

Fixed connection regex suffix to `[^\r\n]*\r?$` and initial symbol suffix to `[ \t]*\r?$`. Added CRLF helper fixtures for both suffixed and bare initial symbol, plus a whole-candidate CRLF integration fixture. All27helper+8integration cases pass. `observed-crlf.txt` preserves only the two harmless lines from the actual log (64bytes); `observed-crlf-result.txt` confirms `old_match=False corrected_match=True`. No transport keys or other log content were copied into this fixture. File sharing was explicitly ReadWrite|Delete to read the active log without locking it.

The candidate now writes `InitialStopBaseline`, `InitialStopStartToken` and `NoDebuggeeConfirmedUtc` into prep-report **before waiting**, then `InitialStopWait {Found,Match,StartToken,EndToken}` before proof. This permits a later same-session proof retry using the original evidence without restarting. An old report lacking these fields does not gain them retrospectively; do not invent a baseline/token from the current stopped state.

Updated SHA256:
- candidate: `93db6a7bd46eed3e006e2b2b3424dca4eec5d74d2860f45f464fbe6f4773f545`
- helper: `2e11af9acdbb35b3acce9e95b696512f650a3cc45eeec4fc53e42a96c68f56c4`

The corrected helper still requires actual nonce output, consumed+ACK and same BootId followed by status=break. Neither CRLF support nor persisted evidence relaxes live/stale/fatal/identity/rotation gates. The coordinator owns recovery of the currently stopped target.


## Repeated prompt follow-up

The second live prep safely refused a probe whose output was `kd> kd> <exact nonce>` despite consumed=true, exit0, valid ACK and same BootId. The old nonce regex only accepted one CPU-prefixed prompt (`N: kd>`); it did not accept a bare prompt or repeated prompts. The coordinator recovered that session separately using the saved baseline/token and a subsequently confirmed status=break; this worker performed no live action.

The corrected nonce regex accepts zero or more exact prompt tokens, each optionally CPU-prefixed:

```text
(?m)^[ \t]*(?:(?:\d+:[ \t]*)?kd>[ \t]*)*<escaped exact random nonce>[ \t]*\r?$
```

It remains anchored to the full nonce output line. It rejects `>>> .echo <nonce>`, arbitrary prefix/suffix text and a lookalike `notkd>` prompt. New tests cover bare `kd>`, repeated `kd> kd>`, mixed `0: kd> kd> 7: kd>` with CRLF, all four negative cases, and a successful nonce with status remaining connected for four100ms polls before becoming break. The existing permanently-connected case still refuses. The whole-candidate repeated-prompt integration fixture reaches ready_no_go with one forced nonce and only non-forced preset/bl commands.

Current checks: **35 helper cases PASS**, **9 whole-candidate integration cases PASS**, check-script4/4OK. Current helper SHA256 is `01411de074c7476b358a1bd2d6eba7d6941aa5d53165e884730df34923e3ac67`; candidate remains `93db6a7bd46eed3e006e2b2b3424dca4eec5d74d2860f45f464fbe6f4773f545`. Earlier hashes above describe the historical intermediate revisions.

No running/fatal/stale/session-identity/rotation/consumed/ACK/nonce or stable-break requirement was relaxed. The actual display/GMU experiment and live recovery remain owned by the coordinator.
