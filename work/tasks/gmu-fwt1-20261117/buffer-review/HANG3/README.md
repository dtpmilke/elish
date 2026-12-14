# HANG3 first-either design and versioned SMMU broker

**READY for integration review**, with the explicit source/lifetime/format gates below. No actual KD/device access, signing, preset or driver change was performed here. Accepted HANG2 broker/adapter remain untouched. Root wrapper captures the first HANG **or** SMMU, delegates HANG to HANG2, and uses this version only for SMMU. A failed optional walk must not discard the saved first-event RAM bundle.

## Exact p1x source proof

`source_proof.py` asserts unsigned p1x SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`; `source-raw.txt` contains exact bytes/disassembly and independently decoded HANG2 saved rings.

### SMMU stop at resident RVA3bac

| RVA | Proven operation |
|---|---|
|3ae4|x21 receives first argument: the SMMU event/GetFaultInfo receiver, **not H** |
|3adc..3afc|zeroes five16-byte pairs starting sp+20: **50hex-byte faultinfo** |
|3b28/3b40..348|GetFaultInfo callback interface+130, argument x1=sp+20 |
|3b94|w10=DWORD[sp+20]=FSR |
|3b98|x19=QWORD[sp+28]=FAR reported |
|3b9c..3ba0|enter3bac only when FSR&fffff9ff is nonzero |
|3c60..3c64|H638 branch is taken **only when DWORD[event+38]==0** |
|3c68|A=QWORD[event+20] |
|3c74|H=QWORD[A+638] |
|3c78|calls18868(H,1,FAR) |

3bac is before logger5ab3c28 and before18868 sets fault state on H. **w22 is fault index**, not a memstore completed fence and not proof event+38==0. x21 is a pointer; truncating w21 would likewise be meaningless as fence.

Receiver18868 independently checks H nonnull, DWORD[H+78]==DEADBEEF, H7c bit0. On success it writes H1188/H1190; this validates that A638 is the H receiver expected by the current driver path. Signature/active flag supplement pointer mapping checks; they do not prove every child allocation remains live.

Producer's SMMU path must therefore guard each read separately: event pointer/slot+20 and DWORD+38 mapped, node0, Adapter+638 slot mapped, derived H canonical/aligned and mapped1c00, H signature/bit0. This event-derived H is authoritative; prior HOBS `$t18` may legitimately be stale after object replacement and is not a match prerequisite. Only after all chain guards succeed may producer set `$t18` to derived H. Epoch proof then checks derived H==`$t18`. If node is nonzero or a slot/H guard fails, save faultinfo/core registers/rings and return explicit optional-abort; no epoch and no broker. Never fall back to old HOBS for a failed chain.

### Memstore bound and lifetime

Exact p1x2ac66c takes allocatorH88;2ac688 passes size60hex;2ac68c descriptorH290;2ac690 calls allocator. Successful initialization2ac6c8 loads CPU pointerH298 and2ac6d8..6ec zeroes96bytes. Teardown2acee4 checks H298 and2aceec..2acf04 calls freeH98 with descriptorH290. Thus ownership/bound is actually96bytes, but this capture needs only **12bytes**: DWORD+0 and DWORD+8. Do not expand to an unrelated full allocation dump.

Live-use proof1b2bc..2c4 reads DWORD[memstore+0] into w21 and DWORD[memstore+8] into w22 on IRQ; captured HANG1 packets independently write start fence toGPU80_00000000 and completion to80_00000008. Producer uses the mapped host pointer `[H+298]`, checks readable12bytes, and saves them. DescriptorH290..2af is already inside H.bin. Nonnull alone does not bypass teardown/mapping checks. CPU stop does not freeze GPU; a sampled start/completion mismatch is retained as data and causes optional abort.

Faultinfo layout is unchanged from EARLY1: FSR+0,FAR+8,FSYNR0+14,FSYNR1+18,SCTLR+20,**TTBR0+28**,TTBR1+30; total50bytes. Its slot remains on the current3bac stack until continuation. A buffer from a later stop or earlier SP is not reusable.

## HANG2 evidence / why this capture is needed

Saved `hang2-20261118-kd.log` final stop hasPC49403bac/base49400000, event x21=ffffcb0581c75aa0, HOBS$t18=ffffcb0583fb4000, FAR9_01260000,FSR402,FSYNR050002,MID1,TTBR01_6aaa1000. Direct CP error precedes it by0xddd×100ns≈0.3549ms. L0 is not full:30records/256slots, ending seq31303 adb/5e8 and31304 2fb7/progressfda. No previous afb/reset/HFI records appear in this saved L0; current SMMU log itself has not yet executed. This does not mean the device had no startup diagnostic errors.

HANG2 preserved only core fault/rings, not H/ring/readback/memstore/PTE/IB. HANG3 producer fixes this lost-context gap. FAR36 remains a reported/truncated fault address, not an IB locator. Full IB VA must come from the captured command packet. Never pick29_… by the old FAR pattern.

## SMMU broker API / epoch

Stable CLI (documentation only):

```
python work/tasks/gmu-fwt1-20261117/buffer-review/HANG3/capture_ib_ram.py --kd-dir C:/kd --tag hang3-20261118 --boot-id N --seconds 25
```

Read5 exclusive same-stop source files `KD_DIR/log/{tag}-{H,gpuring,mmu-readback,memstore,faultinfo}.bin`, lengths1c00/10000/18/c/50 respectively, and mandatory `{tag}-capture-epoch.json`:

```json
{"tag":"hang3-20261118","BootId":7,"StopKind":"SMMU","ContextAddress":"0xffff...","HAddress":"0xffff...","ModuleBase":"0xffff...","StopPC":"0xffff...","sha256":{"H":"64 lower hex chars","gpuring":"64 lower hex chars","mmu-readback":"64 lower hex chars","memstore":"64 lower hex chars","faultinfo":"64 lower hex chars"}}
```

Address strings above use placeholders; real fields are exact hexadecimal integers. Root producer derives ModuleBase=PC−3bac using Python integer arithmetic and verifies actual module/site bytes first. It creates epoch only after successful guarded capture, source file freshness/exclusivity and sameBoot ACK. Hashes bind all5 completed blobs. ContextAddress is stopped x21; HAddress is the proven derived H placed in `$t18` for capture. Node0 and pointer-chain proof are producer trust boundaries and must have an explicit capture success marker. No extra allocation or physical mapping is needed for these5 source captures.

Broker independently queries only **`r pc; r x21; r $t18`** and requires exact epoch match,PC=base+3bac,H signature/bit0 from H.bin. It never takes fence from SMMU GPRs. Start/completed come only from the hashed12-byte memstore and must satisfy start=completed+1 without wrap. Ring-derived active batch supplies full IB VA/count/root; it must match H13e0, readback first qword **and faultinfo TTBR0+28**. A mismatch is saved in manifest and returns optional-abort before any !pfn/physical read, preserving the interesting disagreement.

Startup TTBCR low6=25 andTG0=0 retain the accepted39-bit/4KiB gate. These are startup format observations, not a fresh TTBCR2/current-bank proof; actual fault bank TTBR0 also need not identify the issuing transaction if hardware kept running. All source epoch limitations from HANG2 remain.

## Reused bounded engine / limits

The versioned copy preserves reviewed HANG2 PFN/cache/full-page parsing/transport/deadline machinery. Each distinct physical page first requires matching referenced **Active** PFN and known cache attribute. Only then send exact matching `!dq [c/uc/wc] PA L200`; strict512qwords/addresses, local page cache, max12pages/30seconds (default25), no new command with<4seconds left. Every PFN/transport/raw page/binary/manifest is saved under exclusive `work/runs/{tag}-walk/`. Default walks only active IB; `--previous` uses previous batch's own emitted root. No recursive IB expansion, no MMIO/unknown page, no mutation/continue/reset/debugger restart.

Important bounded-format limitation: this version **retains HANG2's initial-prefix/nonwrapped monotonic-ring gate**. A late SMMU can have a wrapped ring (HANG2 progressfda is a warning that this is plausible), so it may return explicit optional-abort despite a complete RAM bundle. It does not guess chronology or silently broaden the parser. Retained RAM can support a separately reviewed offline circular parser later.

Normal existing kd-send only, expectedBoot/break checks around every request; sender8000char Output cap bypassed only via exact generation/creation-time/ACK-bound raw log interval. Repeated kd prompts supported. No unknown transport response or process exit is treated as safe completion. Wrapper must retain sole ownership of stopped epoch: pre/post BootId checks cannot make an external resume/reboot race atomic.

Return0 means completed or explicit optional-aborted with no uncertain request in flight; wrapper still checks sameBoot/break/no pending before finishing. Return2 means **HOLD** for pending/timeout/staleBoot/transport/output persistence failure. Any other return or missing manifest also means HOLD. Broker never resumes target. HANG branch remains HANG2; node-chain failure means core-only capture, no broker invocation.

## Offline checks

23 tests pass (`test-results.txt`). They parse the **last real HANG2 SMMU capture** registers and raw fault tuple, then use saved HANG1 H/ring/readback with clearly synthetic matching memstore and adjusted fault TTBR0 for a positive walk. Real unadjusted HANG2 TTBR0 correctly aborts before !pfn against HANG1 sources. Tests cover no GPR fence dependency, memstore/fault sizes, inconsistent fences, signature/stop/context/H gates, staleBoot/pending/timeout/disk HOLD, nonRAM PFN/cache, strict page addresses, two-page extraction, previous IB and FAR-independent fullVA selection. No real transport subprocess/device was invoked by these tests. HANG2's25+ tests and isolated fake-PowerShell adapter validation remain in its own version.
