# HANG5 independent review

**ACCEPT, 2026-11-18, for the exact artifact hashes in `HANG5-MANIFEST.json`.** This is an offline review of the proposed bounded depth-one capture. No device, live KD, signing, target command or service action was performed. No blocking defect found.

## Verification

- `python review_hang5_static.py`: PASS. All 19 existing HANG4 functions/methods except Broker.run are AST-identical. Removing exactly one `self.capture_depth1(d['root'], d['active']['ib'][0])` statement makes Broker.run AST-identical too; the only new broker method is capture_depth1.
- Selector and transport adapter are byte-identical to accepted HANG4.
- Four generated wrappers are exact HANG4 copies after only the specified HANG5 broker/delegate/capture/observer path substitutions. Capture epoch writers, producer, preset, 25-second argument, stopped/same-boot checks, hold exceptions, observer breakpoint clears and separate continue retain the accepted HANG4 behavior.
- Independently ran `python buffer-review/HANG5/test_capture_ib_ram.py`: **29 tests PASS**. Actual saved HANG4 parent/PT pages are combined with synthetic child RAM and mocked transport. No RealTransport or live debugger is invoked by these tests. Tests include HANG and SMMU paths, parent parsing failures before child I/O, repeat deduplication, unsupported counts, graph conflicts, partial captures, PFN refusal, pending transport HOLD, exclusive files, metadata failure, shared page/time budgets.

## New read-target boundary

The saved parent hash and exact byte/count relationship must agree before selection. parse_pm4 consumes the entire parent stream, including its tail, using packet boundaries and type-7/type-4 count/parity checks. Top-level type-7 opcodes are restricted to the observed orchestration class. Only packet-boundary opcode 0x3f/count 3 supplies child VA/count; apparent pointers inside NOP payloads cannot become targets. An unsupported explicit IB count aborts.

All encoded parent child calls are validated before the first child read and before limiting selection to two. Each requires aligned VA in the supported 39-bit range, nonzero length at most 0x400 DWORD, bounded end, at most two virtual pages, and no overlap with the parent. Same-VA repeated calls require identical count and are deduplicated in encoded order with occurrence offsets retained. Conflicting lengths or an invalid later unselected call abort before child I/O.

Only the first two unique direct children are read, under the already verified active root. Each translation and physical page uses unchanged PFN/cache/full-page parsing and acknowledged transport gates. The shared cache/page limit and deadline include parent, page tables and children. The two-page child bound describes child virtual data, not the count of page-table pages required to translate it. No separate unlimited cache, transport, physical read path or deadline is introduced.

## Capture, abort and persistence

Child raw and JSON files use exclusive creation. Captured bytes, SHA-256, completeness and walk indices are recorded. On a safe optional abort during a child, any obtained prefix is retained with partial SHA-256; subsequent selected children remain explicitly not_started in the plan/final manifest. A transport hold preserves the same evidence but returns HOLD/2. Exclusive file conflicts, unexpected errors and failed JSON/partial persistence propagate to the existing outer HOLD path; they cannot become a safe return zero. Manifest persistence failure remains HOLD/2.

Captured child streams are parsed only to annotate deeper explicit references. No deeper pointer is translated or read. Observed references back into the parent, conflicting known lengths, self cycles and mutual cycles can abort after raw capture; they do not trigger graph traversal into new RAM. Child decode failures preserve raw bytes and are labeled malformed_or_unsupported, so this label does not establish malformed GPU commands. A fully captured but undecodable child can coexist with a second captured child and completed_with_decode_findings.

## Interpretation limits

`command_tree_complete=false` and the coverage text correctly state that only two unique direct opcode-0x3f children are followed. Opcode 0x50 external work is recorded as not followed. Resources, amble/prefix references, deeper IBs and unknown child opcode semantics are outside this experiment. Syntactic parsing and known graph consistency do not establish complete shader/resource state or successful GPU execution.

The existing HANG4 source limits remain: root/epoch agreement is required but CPU break does not freeze GPU memory; startup register readbacks do not prove current translation-cache state. Root must remain the sole KD owner. This acceptance does not supply new live MASM validation or hardware proof. Archive the raw parent/children, partials, epoch and final manifest to assess the next run.
