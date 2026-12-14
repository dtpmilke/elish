# EARLY1 ready-artifact review

> LIVE follow-up: the initial artifact's `&&` expressions were rejected by the KD MASM evaluator (`Numeric expression missing at '&...'`). The static acceptance below did not establish engine-expression validity. The original compound-expression trap/capture is **not accepted for further live use**. Coordinator is replacing it with nested `.if` and performing a read-only engine proof before g. Updated nested artifacts require a new hash check/review; no live action is performed by this reviewer.

## Verdict

**ACCEPT_OFFLINE_FINAL_ARTIFACTS** for the declared normal `ready_no_go` → observer path, after the coordinator's fixes below. No device/KD/signing actions were performed in this review. Runtime installation, first-hit timing, physical panel behavior, and successful remote restaging remain coordinator checks.

Reviewed final SHA256:

| Artifact | SHA256 |
|---|---|
| capture-early1.ps1 | a8453f81d35d620fb6e87dcb3797a1511abb24a69a6e9fcef3c26a01f1611501 |
| observe-early1.ps1 | c8d1dbbe72bdc611854dd4d28023e9d5df1975f06d4038468c49e456a87c326d |
| run-early1.ps1 | 55457a3cb65a568f7858b5bd4a95098e649607e5e706c64e965c8027b9bb692d |
| early1-control/autostart-prep.ps1 | bece75831cd037e14dd8f0551f16578353c5f6fba40f77741168246ba575fdbe |
| early1-control/arm-control.ps1 | bc7fdf8b26593a38933c375bf59faba417384fd63b12877574e36ddb71833d51 |
| early1-control/end.ps1 | 6a9cf180b3d31f6b7b10159059ac18061316e167619019b6e89000de44e0b0c7 |
| early1-control/state.ps1 | bb01b32803f1f007ce4e4d50c6ad76fd6035c01e07f85b57d49583c9b43fa75a |
| remote-early1.sh | aa0fcff692f422d81062f1b895be998939df38e0e462ca6a559514fab96d9ded |
| preset-early-hfi.kd | 2dd3dd2293de262794fc5a2afff5246132c7abaf9c3b752b0dbd3e2f87da831e |

Full manifest, including RUN-EARLY1.md: `early1-reviewed-hashes.json`. The manifest was generated independently of prepare_early1.py by `verify_early1_artifacts.py`.

## Defects found and fixed before acceptance

1. **BOM blocker:** initial prepare_early1.py wrote UTF-8 without BOM, stripping the inherited BOM from Russian autostart-prep.ps1. Windows PowerShell5.1 parsed it as ANSI; check-script exposed syntax errors. Coordinator regenerated final files with BOM. All seven final PS1 files now pass. A remote folder staged before this correction must be restaged **before arm**; a successful ASCII state.ps1 probe alone does not validate the Russian prep file. Coordinator reported not armed and is restaging.
2. InitialAckFile inherited a manual path capable of forcing g from connected based on old report/ACK data. Final observer throws on any supplied InitialAckFile **before loading state/library**. The old branch remains textually present but is unreachable; normal runner never supplies this option. An isolated child test confirms the explicit refusal with a nonexistent workspace KdDir.
3. Marker/capture-END regexes initially accepted only one prompt, despite known repeated `kd> kd>` output. Final patterns accept repeated bare or CPU-prefixed prompts. Eighteen regex cases pass, including CRLF, bare/repeated/mixed prefixes and rejection of command-echo/noise/suffix text.
4. Known-stray resume originally depended on historical trace only. Final observer now requests `u @pc L1`, checks same BootId/exit0, and requires an anchored exact known current PC symbol before g. This prevents resuming an unrelated current stop merely because a known stop existed earlier in the trace.

## Preset and source

The independent previous exact-byte review remains applicable: p1x unsigned SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`, resident10920 prologue and timeout callsite2bec58/LR2bec5c. Root `verify_early_observation.py` was also rerun and returned ACCEPT_OFFLINE_PRESET_ONLY. Candidate has30commands: old bu11 loses only nested ba14, `$t17=0` and conditional bu14 are added, FST bp8 remains identical.

On matching timeout: bd14; t18=x21 and t17=x19; marker `[HFI-EARLY-STOP]`; PC/LR/w0/w1/w8/w9 and both pointers printed; H+196c/1970 and request+20 read. Other logger calls auto-continue. The trap does not write driver/firmware memory or dump files; it leaves the accepted event stopped.

## Capture and observer

Final HFI capture guard requires **all**: PC10920, w0=497, LR2bec5c, nonzero x21/x19, t18=x21, t17=x19. Wrong-PC branch prints only rejection, never the successful END marker. SMMU guard remains PC3bac. No new MMIO/DTCM read was introduced: both use the existing host H/queue/log/ring pointers/templates.

HFI validates all seven exact lengths: q11890, q120obj100, qdata3000, GMU log4000, ringL02800, ringL1780, H1c00 (hex). SMMU validates the existing three ring lengths2800/780/280. Reused tag files are rejected; same boot/exit0/success marker and full-size files are required before CAPTURE_OK.

Observer normal gate requires fresh live break, ready_no_go, accepted30/rejected0, same BootId, exact current preset SHA1 and no blocked request. Cursor is taken before initial separate g. After capture returns successfully it issues `bc12;bc14`, validates its result, then sends separate g and checks dispatched exit3/same BootId. A capture throw prevents those resume commands. Existing disabled-FST race handling verifies disabled bp8 and original PC instruction; known stray now verifies current PC as above. A different unknown stop is not automatically resumed.

## Service controls and limits

State requires stopped QCDX, Start4, no Override/Armed, exact signed p1x SHA1 `1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931` and Valid signature. ARM requires the same driver hash, Start4/override gate and expected enabled watchdog/hash, writes Start3 last with flush/readback and rollback on later errors. BCD BootSequence is explicitly read back before restart. End requires confirmed cancel/flush before shutdown. The task stages scripts only and performs no driver replacement/signing.

Guard is printed by state; coordinator still must enforce the existing runtime policy if it unexpectedly equals1. USB/UEFI/profile equality and remote scripts matching this final BOM version are runtime preconditions, not established by local file checks.

`OBSERVE_DONE Event=none` is no captured event, not proof of GPU stability, no timeout, or a running target. An unknown break is intentionally held; coordinator must inspect status after timeout rather than treating exit0/Eventnone as successful recovery. Common logger conditional breakpoints perturb timing, even on nonmatching calls. Capture stage must be short and followed by explicit resume ownership. Panel success is not inferred from g.

## Checks performed

- check-script: final7PS1 PASS.
- capture ValidateOnly: HFI1246characters and SMMU531characters accepted by the existing command validator; validation exits before any KD status/send operation.
- independent static artifact script: ACCEPT_STATIC_ARTIFACT_STRUCTURE, hashes saved.
-18marker cases and manual-path refusal PASS (`test-early1-markers.ps1`).
- Source/preset review rerun ACCEPT; previous direct-byte analysis provides independent source mapping.

No live KD status or device was queried in this review. No artifact outside this review directory was changed by the reviewer; coordinator made the corrections and regenerated root artifacts.


## MASM follow-up and clean-replay artifacts

The earlier compound `&&` trap was rejected by the actual KD MASM expression engine. This is an established defect, not a hypothetical limitation: the static command checker validates framing/allowed commands, not engine-specific expression grammar. Its earlier PASS/ValidateOnly therefore did **not** prove the expression executable. The original `kd-initial-review/preset-early-hfi.kd` is historical and must not be used directly for another boot.

The coordinator reported a read-only nested conditional proof (`COND-FALSE-ID` at the non497 logger stop), rearmed nested bp14, checked bl/ACK, and separately continued execution at15:37:57. The reviewer did not run these commands. The existing live observer initially accepted the old disk preset hash; its repaired bp14 and roughly two-minute initial stop are live deviations that must be recorded with the current run, not described as an untouched clean replay.

**ACCEPT_STRUCTURAL_NESTED_REPLAY** for the following final on-disk paths/hashes:

- root `preset-early1.kd`: `fb710e32260264be18936efbb69fe1f689e20134fd8cb2069a3a8d76f5da50b5`
- `capture-early1.ps1`: `339698d44f674d5f3aa9b894287e51d02db13f190e6e0aa1aa1eb29317c4ec27`
- `observe-early1.ps1`: `899921feca2839e4c908b8249e0cbf0d6207f61908d0fd52760bc85ca7f48c2e`
- `run-early1.ps1`: `2d2ae9d2c8f5b669994655b4c2d78270e360eea15a5ba9882222649e769d2494`
- `rearm-early1.kdc`: `1e2bc7f3df1b57c982b2ca3c032239d67c80905f4b9e0f9ac00592810cbbc6ab`

Root preset is identical to the previous30-command candidate except bu14 now nests `.if (@w0==497)` and `.if (@lr==qcdx+2bec5c)`; both false branches g and only the double-true branch disables14/captures context/stays stopped. FST and the other original observers remain unchanged. Both runner and observer now point to root `preset-early1.kd`, so their clean-run preset proof uses the same current hash.

Capture constructs its seven guards as nested `.if` in the correct order: PC, w0, LR, H nonzero, request nonzero, H pseudo-register equality, request pseudo-register equality. Every false branch emits WRONG-PC only; successful END is inside all guards, and no guard branch sends g. The temporary generated unary-plus bug was corrected before review; current action starts `($action -join '; ')` without extra coercion. HFI/SMMU ValidateOnly passed1466/531characters with tagoffline-review (length varies with tag); this checks construction/outer validator only, not MASM engine semantics.

Final independent static checks: no&&/|| in the trap, no&& in capture command construction, exact two nested trap conditions/false branches, correct seven capture guards and their reverse wrapping, root runner/observer preset paths, same source hashes/service gates/BOM and original FST unchanged. `verify_early1_artifacts.py` PASS; final hashes are in `early1-nested-artifact-hashes.json`. Marker/manual-path18cases still PASS, check-script4/4 and validate-preset30/0 PASS for new root files. Treat those as structural checks, not engine evaluation.

`nested-if-proof.kdc` in this review folder provides only read-only `.expr`, two individual numeric comparisons and nested `.echo` cases, without g or target writes, for the coordinator's optional engine proof. Runtime recovery/continuation remains exclusively the coordinator's action.

Documentation note: RUN-EARLY1.md's original offline validation command still names the historical review-folder preset. Update it to root `preset-early1.kd` and the new artifact verifier before treating that document as a clean replay recipe. The actual final runner path already uses the corrected root preset.
