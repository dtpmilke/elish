# HANG2 bounded RAM broker — READY for integration review

Offline implementation, not a live-run approval or an executed device capture. No actual KD/device operation was performed in development. Root owns the capture wrapper, independent review and any future run.

```
python work/tasks/gmu-fwt1-20261117/buffer-review/HANG2/capture_ib_ram.py --kd-dir C:/kd --tag hang2-20261118 --boot-id N --seconds 25
```

Optional `--previous` adds the preceding completed IB, using its own last emitted root. Default reads only the active IB range (HANG1 fixture: two pages); no recursive IB expansion or whole table-tree enumeration. This example is documentation, not a command executed here.

## Inputs / outputs

Existing source files in `KD_DIR/log/{tag}-{H,gpuring,mmu-readback}.bin`, exact sizes1c00/10000/18. Mandatory fresh wrapper attestation `{tag}-capture-epoch.json`:

```json
{"tag":"hang2-20261118","BootId":7,"HAddress":"0xffff...","ModuleBase":"0xffff...","StopPC":"0xffff...","sha256":{"H":"64 lower hex chars","gpuring":"64 lower hex chars","mmu-readback":"64 lower hex chars"}}
```

Hex address strings must contain real1–16 hexadecimal digits; ellipses above are placeholders. Producer creates epoch and source tag exclusively, after successful same-stop capture, exact PC=actual modulebase+1b798 and x20==$t18 validation, normal sameBoot ACK. Producer hashes completed capture files. Never bless stale/missing files from a reused tag. This provenance is a trust boundary: the broker cannot prove that arbitrary user-supplied bytes were captured at that stop.

Output is exclusive `C:/elish-pc/work/runs/{tag}-walk/`; existing output directory causes failure, never overwrite. Contains source copies/epoch, each transport JSON, each raw PFN response, each full page text and4096-byte binary, active-ib.bin (and optional previous), and manifest.json. Page records include PFN identity/state/refcount/cache flag/SHA256. Invalid-descriptor paths are recorded before abort. Physical page bytes are not written until all512qwords parse with strict addresses.

## Gates and supported shape

Broker independently queries `r pc; r x20; r w21; r w22` through acknowledged normal Stay transport. It checks PC/H against epoch, start=completed+1, one matching active batch, preceding completed batch, monotonically ordered nonwrapped fences. Only the verified HANG1 initial prefix/packet shape is supported; unknown type7 opcode, type4/raw packet, unexpected count/layout, absent yield or unsupported wrapped ring aborts the optional walk. This is intentional bounded coverage, not a general PM4 decoder.

It derives the last TABLE_UPDATE root through the active batch and requires exact equality with H13e0 and readback first qword. It requires startup TTBCR low6=25 and TG0=0, then uses39-bit/4KiB L1/L2/L3 walk. IB length is capped at800DWORD per selected IB; legal block mappings are supported, invalid/reserved/misaligned descriptors and absent leaf AF abort. Neither ASID nor physical address is derived from legacy decoder labels.

Epoch limitation: first qword is last completed root-switch readback; TTBR1/TTBCR are startup snapshots, upper sentinel DWORD is intentionally untouched. No TTBCR2/current CP PC/TLB/UCHE cache proof. Sequential ring execution and wrapper-owned unchanged p1x first-HANG context are required. CPU KD stop does not freeze the GPU, so pages are observations, not an atomic hardware snapshot.

## Physical access discipline

For every distinct physical page, first send `!pfn PFN`. Require exactly one matching PFN, a nonzero hexadecimal reference count, Active state and exactly one recognized cache attribute. Unknown/nonRAM/Modified/Standby/zero-reference/malformed responses abort before sending any physical read for that page. Cache mapping is exact:

| PFN attribute | Physical command |
|---|---|
|Cached|`!dq [c] PA L200`|
|WriteComb / WriteCombined|`!dq [wc] PA L200`|
|NonCached|`!dq [uc] PA L200`|

Flags verified against [Microsoft's physical display command documentation](https://learn.microsoft.com/en-us/windows-hardware/drivers/debuggercmds/-db---dc---dd---dp---dq---du---dw); observed WriteComb format comes from saved e1cy-kd.log4595+. Never retry with a different cache flag. Never read an unproven page, MMIO, a guessed pointer, or a register alias. Every table/data page follows the same gate. Cache pages locally within this broker run; hard cap12 physical pages and30seconds overall, default25. If fewer than4seconds remain, no new request is started. A subprocess timeout may leave an engine request pending, so it always returns HOLD.

## Transport contract

Python uses subprocess argv arrays, shell=False, CREATE_NO_WINDOW. PowerShell adapter calls existing tools/kd-v3/kd-send.ps1 with normal Stay defaults, TimeoutSeconds≤3, LockWaitSeconds1; no Force, Continue, restart, reset, register mutation, breakpoint or debugger configuration command. Only the exact register query, !pfn and !dq [c/uc/wc] L200 pass its command allowlist. It checks expectedBoot/break before and after every request, acknowledged/consumed sender result and process exit code.

Important transport detail: kdv3-lib.ps1 caps JSON.Output at8000characters; !dq L200 exceeds this. Adapter extracts only the acknowledged raw byte interval LogPos..LogPosEnd (maximum64KiB), requires equal generation/creation-time tokens/current log identity and exactly one anchored matching ACK. It accepts repeated CPU/bare kd> prefixes. No tail search, older logs, rotated-log fallback or truncated Output parsing. Malformed/unavailable transport/ACK/log epoch => HOLD.

Existing kd-send has no atomic ExpectedBoot parameter. Pre/post checks cannot prevent an external actor from resuming/rebooting between them. **Wrapper must keep sole ownership and hold the same stopped epoch throughout broker execution**, then recheck sameBoot/break/no pending/block before deciding to resume. The broker never sends g. If that ownership cannot be guaranteed, this implementation is NOT READY for a live run.

## Return / resume policy

| Return | manifest.status | Wrapper action |
|---|---|---|
|0|completed|Optional walk finished; wrapper independently rechecks stop/boot/pending before its existing finish path|
|0|optional_aborted|Bounded source/format/PFN/page/budget failure, no uncertain request in flight; same independent wrapper finish checks|
|2|unsafe_transport_pending_or_stale_epoch|**HOLD**; no more broker KD commands, no automatic resume/reset/restart|
|other / missing manifest|Unexpected process failure/output collision|Treat as HOLD pending wrapper review|

These are capture policies, not diagnosis. Invalid IB PTE needs allocation/lifetime/context evidence; valid IB pages do not prove UCHE resource translation correct. No patch recommendation follows from the broker alone.

## Offline validation

`python .../HANG2/test_capture_ib_ram.py`: **26 passing tests**, results in test-results.txt. Tests use saved HANG1 sources and synthetic PFN/page responses: root/IB selection, two-page extraction, previous IB, source/transport staleBoot, missing/nonRAM/malformed PFN, all cache flags, zero reference/nonActive, address gap/duplicate/truncation, invalid descriptor, unknown CP opcode/raw type4, deadline/page bounds, pending/timeout/nonzero process HOLD, output persistence failure after a request, repeated prompts, strict JSON. Saved e1cy PFN and complete512qword page parse directly.

The PowerShell adapter itself is tested in an isolated temporary **fake repository** with inert stub kd-send/kdv3-lib and a fake out.log. This verifies ACK interval recovery and repeated prompts when JSON.Output is truncated. It does not load real tools or access C:/kd. RealTransport subprocess construction is mocked. Python compilation and PowerShell AST parsing pass. No hardware, network service, signing or live integration test was performed.
