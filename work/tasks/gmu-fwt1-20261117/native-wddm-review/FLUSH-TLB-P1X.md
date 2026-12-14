# FlushTLBOnEverySubmit in exact p1x — bounded offline audit

**Usable as a conditional same-root stale-TLB discriminator; it is not a direct fix trial for the proven changed-root HANG3 active batch66.** No setting, binary, firmware or live device was changed. Exact unsigned p1x SHA256: `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`.

## Configuration actually consumed

Candidate Windows native registry value: `HKLM\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS\FlushTLBOnEverySubmit`, **REG_DWORD**, nonzero enables. It is under GRAPHICS itself, not GRAPHICS\A6x. Use native64-bit registry view (Registry64) explicitly on ARM64 Windows.

Evidence from current bytes:

- RVA2af178 loads callback `[H+198]`; 2af188 passes x0=`[H+80]`; 2af194 passes ASCII name343b30=`FlushTLBOnEverySubmit`; x1=3426a0 is **an empty subsection string**, not the text GRAPHICS. Existing per-hardware-block callback supplies the GRAPHICS prefix. Do not interpret the empty string as a request for a root-level DxKMD value.
- 2af19c calls callback with output DWORD at sp+10. Negative status at2af1a0 or zero result at2af1a8 leaves H+7c unchanged. A nonzero successful result executes OR0x100 and store at2af1b4 (bytes `897e00b9`). No model/family test is present in this read/set block.
- Callback wrapper26c770 resolves per-block prefix through selected context+628 (fallback root context+3b98 for other handle kinds), then builds `%s\%s` at26c8d4..26c8ec and calls26e3d0. The project already established GRAPHICS callback addressing with actual ForceActive trials; this audit does not newly reconstruct every device-index/root-string assignment in that callback handle machinery. Prefix binding must still be checked by effective H-bit readback in an A/B trial.
- 26e3d0 ->270058 chooses registry/config lookup. Native registry path270164..27019c supplies a4-byte output buffer, calls286088, and accepts returned registry type **4 (REG_DWORD)**.2863e0..2863e8 returns KEY_VALUE_FULL_INFORMATION.Type. Internal w5=3 at26e40c is a lookup mode bitmask, **not REG_BINARY**. Cache/config fallback exists; registry query has priority in this path.
- Binary includes exact native root `\REGISTRY\MACHINE\Software\QCOM\Drivers\DxKMD`, ASCII3428b8 and UTF16 342b38. This confirms HKLM\SOFTWARE root, not Services\QCDX or display-class parameters.

**Default:** failed/absent/zero read does not set the bit; it does not clear an already set H-bit. Thus changing registry to0 or deleting it requires a **fresh adapter object/start**, not merely editing the value while GPU runs. Saved HANG1 H7c=3 and HANG3 H7c=3 => bit8 is currently0 in both captured runs. Do not call registry absence a proven global default override if another configuration source supplies the value.

## Exact reachability and packet change

At1c2d4, submit builder reads H7c. Bit8 clear bypasses the extra request. Bit8 set and w13=0 creates a zeroed local descriptor and sets `[sp+18]=1` at1c2f0. If w13 already denotes an explicit flush request, the flag does not add a second one.

Next, root comparison1c62c..1c658 takes precedence:

1. Different C+28 versus H13e0, different C+30 versus H13e8, or forced-root H7c.bit6 =>1c6ec, reserves changed-root sequence and invokes **1dfb8 at1c918**.
2. Same root and no forced-root bit =>1c65c. A requested flush `[sp+18]!=0` reserves **17 DWORDs** at1c6e4 and invokes **1e098 at1c93c**. Without the request, it skips that sequence.

Therefore the flag does **not** append an explicit TLBI to every root-switch packet. It fills the *same-root/no-existing-request* case. It has no separate model5002b2/family71 gate in this consumer. Hardware-bank selection inside1e098 depends on **H1080.bit17**, not the model string.

For captured H1080=0x18146bfff0 (bit17=1), current1e098 emits these12 DWORDs, derived from actual literals and instruction operations:

```
42a18601 00000001                  # type4 register2a186 =1 (TLBIALL)
4aa1fc01 00000001                  # type4 register2a1fc =1 (TLBSYNC)
70bc8006 00000003 0002a1fd 0 0 1 1 # WAIT_REG_MEM: bank TLBSTATUS, mask1/ref0
70268000                           # WAIT_FOR_IDLE
```

The surrounding caller supplies `70df0001 0` (PROT0), `70268000` (WFI), then these12 words, then `70df0001 1` (PROT1), total17. Bit17=0 instead selects TLBIALL12186/TLBSYNC121fc/status121fd. These address choices must not be silently replaced with Linux bank values. Raw evidence retains both exact variants. No new completion fence or CPU-side fence is added by this flag: existing batch fence/submit ordering remains. The in-stream TLBSYNC/status wait/WFI serialize this maintenance sequence; they do not constitute a CPU cache clean.

Current changed-root1dfb8 separately emits WFM, **CP_SMMU_TABLE_UPDATE count3**, WFM, WFI, SET_DRAW_STATE disable-all, EVENT_WRITE31, optional REG_TO_MEM. This differs from the explicit12-word TLBI emitter. What the selected SQE performs internally for CP_SMMU_TABLE_UPDATE is a firmware protocol question; current host code alone does not prove or disprove implicit full invalidation. Do not claim “flag inserts missing TLBI into the changed-root path.”

## What this trial can and cannot test

A relevant predicate is: a failing access follows one or more **same-root submits**, with page-table entries updated or mapping reused under that same root, and no already emitted explicit flush. Then enabling the flag changes an identified missing-maintenance opportunity. Capture must show the new packet tuple, not only a registry value.

HANG3 active batch66 is a changed-root batch. By itself it does **not** satisfy that predicate. Enabling this flag could change preceding same-root traffic/timing; a resulting improvement would then be indirect evidence requiring correlation, not proof of a changed-root flush defect. If decoded traffic already issues the same full maintenance on each relevant submit, this trial adds no useful discriminator.

This flag cannot clean dirty CPU PTE cache lines, repair a wrong TTBR/bank, extend prematurely freed backing, repair SQE packet compatibility, or fix ring/IB lifetime bugs. Whether CPU cache clean is separately required depends on real allocation attributes/coherency and PTE producer ordering. The code above adds no CPU DC CVAC/CVAC-style operation or barrier and supplies no evidence that a new CPU cache flush is required. **Do not combine an unproven CPU cache patch with this one-variable test.**

## Concrete reversible A/B plan — prepared, not applied

Proceed only if the predicate above becomes supported by HANG4/producer evidence. Keep p1x, SQE/GMU firmware, ACPI, workload, registry neighbours and capture settings identical.

1. **Before fresh start:** verify deployed p1x identity; open `HKLM` via `RegistryKey.OpenBaseKey(LocalMachine, Registry64)`. Save a CLIXML state record containing whether DxKMD/GRAPHICS existed, whether this exact value existed, original `RegistryValueKind`, and exact original data from `GetValue(..., DoNotExpandEnvironmentNames)`. Read back the saved state. This preserves absent versus DWORD0 versus any original type/data. Do not use the old helper's recursive empty-key cleanup as an exact-state backup/restore mechanism.
2. **A control:** use the preserved baseline state; create a fresh adapter instance and verify H7c.bit8=0. Save H identity/model/family/H1080 and a relevant same-root batch. If the bit is already1 or the batch already contains the maintenance sequence, stop: A/B predicate is absent or configuration precedence is different. Registry readback alone is insufficient.
3. **B:** set only this value to DWORD1 in the same Registry64 key; flush and re-read kind/data. Fresh adapter/start is required because it is read while H is created. Verify H7c changes only in the expected bit8 (baseline3 =>103), model/family remain5002b2/71, and an otherwise comparable same-root submit contains the17-word wrapper/12-word TLBI body above. If not, call the trial ineffective and restore; do not attribute a hang change to this toggle.
4. Compare first-fault location/FSR/FSYNR/root/producer history and completed submit/fence progress under the same workload. A single hang-free interval is not a fix claim. A repeat A after restoration helps distinguish changed timing.
5. **Exact restore:** if value originally existed, `SetValue(name, originalData, originalKind)`; otherwise `DeleteValue(name,false)`. Flush, close and re-open native registry key and compare exact original existence/type/data. Only remove GRAPHICS/DxKMD keys created solely for this trial if they were originally absent and remain empty. Preserve all other values/subkeys. Fresh start and verify effective H7c.bit8 returns to the original state. Restore before any later distinct trial.

No commands to mutate a live registry, reload GPU, or boot the tablet were executed or embedded in the audit script.

## Reproduction and limits

`python C:/elish-pc/work/tasks/gmu-fwt1-20261117/native-wddm-review/audit_flush_tlb_p1x.py`

Reads exact unsigned p1x and saved HANG captures, asserts SHA256, prints bounded disassembly/strings/literals/type handling and both packet variants into `flush-tlb-p1x-raw.txt`. Existing pefile/Capstone only. Literal/data decoding is not treated as proven control flow. This verifies the current binary, not just p1f or old PLAN text. Global callback-prefix construction is partly grounded in the already recorded project registry work; effective H readback remains mandatory.
