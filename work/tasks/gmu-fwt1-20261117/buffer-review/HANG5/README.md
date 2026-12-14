# HANG5 — first two explicit depth1 IB captures

**READY for independent integration review.** Versioned from accepted HANG4. No wrappers, presets, live KD/device, signing or driver/firmware were touched. Root wires only this broker path after review.

CLI/source epoch/output contract remains HANG4:

```
python work/tasks/gmu-fwt1-20261117/buffer-review/HANG5/capture_ib_ram.py --kd-dir C:/kd --tag hang5-20261118 --boot-id N --seconds 25
```

This example was not executed against KD. Default25seconds, existing hard ceiling30seconds,12physical pages and≥4seconds before starting another request remain global across top IB and children. Normal Stay transport only; no Force/continue/restart/reset/mutations. Default captures the selected depth1 set; optional historical `--previous` remains explicit and consumes the same global budget.

## Exact change

New `depth1.py` contains pure PM4 validation, explicit-child planning and observed-graph checks. New `Broker.capture_depth1` runs immediately after accepted `active-ib.bin` capture. `Broker.run` differs only by that one call. Every other existing HANG4 function is AST-identical; adapter and ring selector are byte-identical. PFN/cache/page/transport/deadline/HOLD code and source/epoch/root selection are unchanged.

1. Read the saved top-level IB and verify its recorded SHA. Parse **all** PM4 packet boundaries/parity/counts before any child I/O. Top-level support is the exact HANG4 orchestration opcode class plus type4 writes. Unknown packet type/opcode, bad parity, truncation or unsupported opcode3f shape is an explicit optional-abort; it cannot be hidden after two earlier good calls.
2. Only exact type7 opcode3f/count3 supplies child VA/count. Do not scan NOP/register/data payloads for pointer-looking words. Validate every explicit top-level call before selecting:4-byte-aligned fullVA<2^39,positive count≤400hexDWORD,no address overflow,≤2covered4KiB pages,no overlap with parent IB range.
3. Exact `(root,VA,count)` repeats are deduplicated in encoded order. Same VA with conflicting lengths or direct parent/self cycles rejects the plan. Select **at most the first two unique children**, fixed in code; there is no option to expand this into recursive traversal.
4. Each selected child uses the same proven active root and shared page cache. Every new table/data page follows unchanged exact-PFN Active/nonzero-refcount/cache gate, then matching full4096-byte physical read. Existing cached table data does not waive the PFN gate on a new child data PA.
5. Captured child PM4 is parsed only to record explicit deeper references. They carry `depth:2,followed:false`; no deeper command/resource/prefix read is issued. Known conflicting lengths, parent overlap or a cycle in observed encoded edges rejects further optional work after preserving the child bytes. Incomplete/malformed child decode is a diagnostic finding, not permission to chase arbitrary memory.

PM4 conditional skip/mode semantics are not simulated. A detected encoded cycle is a fail-closed capture limit, not proof that the runtime traversed it. No observed cycle does not prove the uncaptured tree is acyclic.

## Coverage is deliberately incomplete

Real HANG4 top has108packets,9opcode3f calls,8unique children. Planner selects29_00200000/1c9DWORD and29_002c0000/2c9DWORD. These addresses are **historical fixture values**, always rederived for a new epoch. Both known leaves share already captured L3 in that fixture, so the mock run needs6total pages/14transport calls rather than the original4/10.

`command_tree_complete` is always false. Selected-set completion is not whole command-tree/resource completion. Opcode50 at parentDWORD09b (native scout: CP_START_BIN/prefix29_00110000) is separately recorded as external work not followed; it is not one of the two selected opcode3f children. Prefixes, AMBLE/pseudo-register resources, shaders, stream buffers, remaining direct children and all deeper descendants remain outside this change. See `native-wddm-review/HANG4-RESOURCES.md` for the independent resource inventory.

## Saved files / partial outcomes

Existing exclusive output directory `work/runs/{tag}-walk/` is retained. New immutable `depth1-plan.json` records the fully validated initial plan. Per selected child:

- `child-01-ib.bin`, `child-02-ib.bin` are created with exclusive `xb`, include only exact declared IB bytes, and have SHA256 in manifest/per-child JSON.
- `child-01.json` / `child-02.json` are exclusive final per-child records with VA/count/root/occurrences,status,captured bytes,data_complete,hash,walk indices,decode findings and never-followed deeper calls.
- On an interrupted multi-page child, available bytes are preserved exclusively as `child-XX-partial.bin` with separate partial SHA. `data_complete:false` and the exact per-child status remain visible; later children stay `not_started`.

Global manifest records `depth1.status`,coverage,selected/unique counts and all child records. `depth1.completed` means only the bounded selected set; `completed_with_decode_findings` means raw selected data complete with child decode findings. Malformed top produces optional_aborted before child I/O. Invalid child PTE/PFN/deadline/page cap produces optional_aborted with retained partial evidence. Any pending/timeout/stale epoch/nonzero/unacknowledged transport or persistence failure remains **HOLD/return2**, including failures while saving child metadata. Existing/missing/unexpected output cannot be silently overwritten or relabeled safe.

CPU KD stop does not freeze GPU. All HANG4 snapshot/root/format limitations and sole-wrapper ownership requirements remain. Broker never resumes the target.

## Offline evidence / tests

**29 tests pass**, `test-results.txt`. Inputs are actual saved HANG4 top-level IB, root/table pages, source H/ring/readback/epoch; child data and transport are explicitly synthetic. No actual child contents were read during development.

Tests cover real108packet/8unique plan;6page/14request two-child mock capture; exact-repeat order; fake pointer/header inside NOP ignored; malformed/unsupported top tail before child I/O; type4/type7 parity and truncation; all-call range/conflicting length checks;39-bit/alignment/count/overflow/two-page bounds; direct/observed deeper cycles and parent overlap; deeper refs recorded without follow; malformed child bytes retained with a decode finding; nonRAM child blocks physical read;16-byte partial child on safe abort and on HOLD; exclusive files; child metadata disk failure; shared page/time limits; dual SMMU path; and AST/byte identity with accepted HANG4.

Python compilation and PowerShell AST parsing pass. RealTransport is mocked throughout these tests. No live integration test was performed by this agent; independent reviewer/root controls the next step.
