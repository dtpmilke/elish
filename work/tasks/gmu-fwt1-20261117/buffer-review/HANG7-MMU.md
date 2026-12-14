# HANG7 actual first SMMU: parent captured, prefix scope safely aborted

Offline saved-file audit only. Frozen HANG7 production/proof/tests were not modified. `analyze_hang7_capture.py` and `audit_hang7_prefix_sizes.py`, JSON/raw outputs alongside this report, independently verify every saved source hash, selector, ACK/BootId/cache-order proof,4096byte page SHA/PFN and descriptor entry. No mismatches. Device/KD/Ckd was not accessed.

## Actual scope/result

Final manifest is **optional_aborted**, reason `prefix parent gate: START_BIN absent or ambiguous`;10 acknowledged transport calls,4 physical RAM pages. All four are Active/refcount2/WriteComb with exact PFN proof before matching physical read. No pending transport. This is the designed refusal of an unsupported source class, not an attempt to interpret absent size buffers.

StopKind SMMU. Exact source epoch covers H,gpuring,mmu-readback,12byte memstore and80byte faultinfo. Executing fence1045/completed1044. Root198960000 agrees selected parent batch, requested/readback and fault TTBR0. Parent VA29001d0000,eaDWORDs/936bytes, SHA256f2b26ddd2c3fedda64c5eecbc1bea347a992013fe2dca7459b979751137350e1. Full parity/bounds parse produces95 packets and **no START_BIN50**. Seven explicit3f child calls are retained below; none was fetched by this observer. Prefix bytes and six size DWORDs were consequently **not captured**; HANG6 values must not be substituted.

Root L1[a4]=8000000175dc1003→175dc1000; L2[0]=800000016c8c1003→16c8c1000; L3[1d0]=004000019b8eec6b→19b8ee000, where exact parent bytes match the physical page. All four pages were individually PFN-gated. H counters timeout0/start7; this is a different execution path than HANG6's timeout4/start3.

## Raw fault and bounded mapping fact

Fault80byte layout was established in EARLY1-SMMU.md from exact GetFaultInfo producer source. Actual fields here:

|Field|Raw|
|---|---|
|FSR|402|
|FAR report|00000009_01230000|
|FSYNR0|50002|
|FSYNR1|1|
|TTBR0|00000001_98960000|
|TTBR1|00010001_ffdc5000|

Existing local SMMU definitions support translation-fault/read and MID1 UCHE catch-all. They do not identify a particular shader instruction/resource or justify a patch. Exact reported FAR as a VA has L1[24]=0 in captured root. The mathematically possible eight39bit addresses sharing its low36 bits also all encounter an invalid descriptor in captured bytes: high pattern29 has L1[a4] valid then **L2[9]=0**; seven others have zero L1 entries. This conditional enumeration requires only the saved tables; it does **not** prove which full transaction VA was used, where any hardware/driver truncation occurs, or that an expected allocation was missing rather than a wrong-root/stale-address lifecycle issue. In particular, do not promote29_01230000 to the faulting VA solely because other IB addresses start29.

No physical MMIO or speculative invalid-table child read followed any absent descriptor.

## Retained CP/ring evidence

L0 has no497/c88 before this snapshot. Latest retained CP diagnostic records include ADB with first argument5e8 and a following2fb7 carrying{0,1045,5df,5e0,5e1}. Their saved sequence/physical ordering supplies bounded evidence only; there is no new proven runtime logger head. Ring DWORDs5df..5e1 lie within opcode56/count15 at5d9, before parent3f at5eb. These are diagnostic pointer/index associations, not a proven faulting CP instruction pointer. No GMU/HFI liveness failure is inferred from absent historical events or from later capture behavior. The root's bounded register-snapshot/HFI phase is separately owned and must be joined only after its archives exist.

## Explicit child references and useful next read

|Parent DWORD|VA|DWORDs|Captured-table result|
|---|---|---|---|
|06|29002c0000|6b|L2[1]→missing L3 table196ddd000|
|40|29001a0000|107|valid leaf→1988ee000; data absent|
|4a|29014e0010|7f|L2[a]→missing L3 table196ed3000|
|5a|2900350000|4f|L2[1]→missing196ddd000|
|b0|29001a041c|103|same valid1988ee000 page; data absent|
|ba|29014e020c|7f|missing196ed3000|
|ca|290035013c|39|missing196ddd000|

The parent contains two structurally similar render/state sections. A small source-backed next discriminator can capture the exact union of adjacent explicit state-child ranges29001a0000/107DWORDs and29001a041c/103DWORDs:**2088bytes total (0x828)** within one physical page according to the current saved leaf. This would require one new PFN+matching-cache page read in this epoch, while saving only those exact command ranges. Future runs must rederive current root/address/count/class and repeat PFN gates; the historical PA1988ee000 is not a reusable target authorization. Fully parse both children before deriving any typed resource read. The first explicit child29002c0000 is another legitimate setup reference but needs its missing table page plus data; do not infer contents from HANG5/HANG6's different child.

Current evidence establishes an actual UCHE translation fault with invalid mapping candidates, and a scope mismatch for the HANG7 prefix-only observer. It does not establish a VSC-size issue, shader faulting resource, root-switch bug, HFI primary failure or firmware patch rationale.
