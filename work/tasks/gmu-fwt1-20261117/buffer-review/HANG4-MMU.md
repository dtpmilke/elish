# HANG4: actual PTE/IB capture, диагноз и следующий bounded depth1 съём

**Broker действительно завершил разрешённый walk, а не optional-abort/pending.** Independently verified saved source hashes,10sameBoot/break ACK responses, PFN-before-physical-read/cache ordering, four4096-byte page hashes and every table-entry byte against manifest. Actual root is **19960c000**, active fence**c0d**, completed**c0c**. Top-level IB **29_002f0000 /127hexDWORD =1180bytes** is mapped through valid L1/L2/L3 and fully decodes into108PM4 packets with correct parity/bounds. Its first NOP identifies **DX11IBOS**.

This rules against a missing/invalid top-level IB mapping or malformed/truncated top-level command buffer **in the saved snapshot**. It does not prove CP reached that IB, certify TLB/cache visibility at fault time, or validate the resources/nested IBs it uses. The next discriminating data is the bounded contents of explicit child IBs; a root/ASID/header patch is not supported by these bytes.

All analysis here is local saved-file work. Root owns live KD/recovery. Files: `analyze_hang4_capture.py`, `hang4-analysis.json`, `hang4-analysis-raw.txt`, `hang4-active-ib-annotated.txt`. Legacy annotation includes explicitly marked memory-based opcode guesses; facts below rely on raw opcodes, verified packet boundaries, captured PTE bytes and local XML/header definitions.

## 1. Completed observation and epoch

Source directory `work/runs/hang4-20261118-walk/`; manifest.status=`completed`,resume_policy=`optional_walk_finished_no_pending_command`, BootId1,10transport calls,4pages. No pending/uncertain transport result is present. Every saved physical request was immediately preceded by its matching PFN proof; all four PFNs are Active,reference_count2,WriteComb, and all reads use `[wc] L200`.

Source epoch: H=ffff988320be6000,modulebasefffff80049c40000,stopPCfffff80049c5b798,CreatedUtc2026-11-18T13:42:02.535666Z. Saved fresh query repeats x20=H,w21=c0d,w22=c0c. Source hashes are independently matched to source copies; pure selector re-derivation reproduces manifest active/root exactly.

| Item | SHA256 |
|---|---|
|H|5f5a5292b63735f22f3269b8acaa64611fe81c952ab9aefc36182485ee9ff21a|
|gpuring|0b5e3cf54ef48dc73f2edda9b14f9f7a94952dd9f4cb4e45296ce9422fd5a17b|
|mmu-readback|1b88928bfbb4ba5077c55695e61a9572aae9e7a1d0c945b56aaeaa6e10832a12|
|actual active IB1180B|**7ebc8d3bca5bd523d3f65e100f78c10a7945d14771f0150f6288a5fa0f882a18**|

Active batch starts DWORD6d2,ends738; root update is in activec0d itself and readback packet at6f0. Previous completedc0c is physically adjacent and inherits **14abd5000**, with IB29_00830000 /aDWORD. Do not use HANG3's previous rootff7d7000 or its page addresses for this run. Captured readback: TTBR0=19960c000; startupTTBR1=00010001ffda1000; startupTTBCR32=90191059; highADAD is intentionally unwritten. All root comparisons use this run's requested/emitted/readback tuple.

## 2. Actual page-table chain / raw page evidence

| Level / slot | Entry address | Actual entry | Result |
|---|---|---|---|
|L1[a4]|19960c520|80000001ad22e003|next table1ad22e000|
|L2[1]|1ad22e008|80000001b090a003|next table1b090a000|
|L3[f0]|1b090a780|00400001ad5a1c6b|leaf PA**1ad5a1000**|

All descriptors match the bytes in captured full pages; no table entry was inferred from a stale log. Leaf AF=1,AP=1,AttrIndx2,SH0,nG1,XN1. MAIR/full translation configuration is not captured, so do not invent the memory type from AttrIndx2 or treat CPU execute-never as proof CP data fetch cannot work.

| Captured page PA | Role | SHA256 |
|---|---|---|
|19960c000|L1|1fe2df04b704abb598d8e09eaa8f571cf5e7f21f1c7ea17f9363cbdd5d2369b0|
|1ad22e000|L2|290594ed1fd5f4d9fab05a394aa832290475b0ec03819cf64a7e91fa908b0997|
|1b090a000|L3|74302e292e7bbbac4c27dd7f7881acc168c8fa0dcfaa3524a1e7f715146fc578|
|1ad5a1000|IB data page|17343c1abdf6870a1147141e41054bfd5388135199d348c0366f584af198e5a5|

CP's exact issuing PC/RPTR/currentIB was not captured. Requested root agreement and readback support progress through active root switch; they do not prove which of108top-level packets or9nested calls is currently blocking. No SMMU faultinfo/FAR was captured at this HANG stop.

## 3. Nine explicit child IB calls, eight unique ranges

These are raw validated opcode3f/count3 payloads in the actual captured IB, in encoded order. “Mapped” below means legal leaf descriptor found in already captured tables; it is **not a child PFN/RAM proof or a data read**. All child ranges fit one4KiB page in this snapshot.

| Parent DWORD | Full child VA | DWORDs | Bytes | Existing table evidence |
|---|---|---|---|---|
|006|29_00200000|1c9|724|L3[000]=00400001b0bb1c6b →PA1b0bb1000; data not captured|
|024|29_002c0000|2c9|b24|L3[0c0]=00400001ad1b9c6b →PA1ad1b9000; data not captured|
|076|29_00320010|07f|1fc|L3[120]=00400001bdf80c6b →PA1bdf80010; data not captured|
|07a|29_00170000|114|450|L2[0]=80000001ad230003 →L3 table1ad230000 **not captured**|
|0a1|29_01510000|048|120|L2[a]=80000001ad24c003 →L3 table1ad24c000 **not captured**|
|0a7|29_00380000|107|41c|L3[180]=00400001ad1afc6b →PA1ad1af000; data not captured|
|0b1|29_00320010|07f|1fc|exact repeat of076; capture once|
|0c1|29_00350000|056|158|L3[150]=00400001b0a7fc6b →PA1b0a7f000; data not captured|
|0cf|29_01540000|048|120|same missing L3 table1ad24c000; leaf unknown|

All calls share L1[a4], already captured. Five unique child leaves are proven from captured L3 page1b090a000; three unique children need one of two additional L3 pages. None of the five known child data PAs equals one of the four captured pages, so **no child contents have accidentally already been captured**. Unknown child/table PA must still pass fresh PFN/cache gates before any physical read in a future stop.

Top-level bytes orchestrate binning/rendering state, VSC stream addresses and nested work. They contain no direct draw packet in the captured wrapper; draw/shader/resource setup can reside in children. There are mode/skip/visibility packets and repeated references, so encoded order is not a claim all9calls executed or were blocking. The first two encoded calls are the useful minimal next references, not a guessed current PC.

## 4. HFI chronology is five timeouts in this run

H snapshot and stop log give **timeoutcounter5/startcounter4**, not HANG3's4/3. L0 has41records/256slots and is not full; the five exact497/c88 pairs are:

| Log sequences | Request seqhex | Relative context |
|---|---|---|
|567/568|c|early initialization phase; then e91seq569 and20e6seq574|
|21652/21653|38|later before current HANG|
|21948/21949|39|later before current HANG|
|22285/22286|3a|later before current HANG|
|22666/22667|3b|later before current HANG|

No earlier afb/adb/SMMU5ab/5b9/5d4/reset2858/2882 is present in this nonfull L0. Current afb is absent because capture is before its logger call. L1 is full and cannot establish global absence; L2 is zero.

Exact p1x semantics from HANG3-MMU§4 still apply:497 means wait returned102; helper may still accept a late reply pointer, but paired c88 means caller saw either nonzero wait return or nonzero reply+8. These pairs **cannot be relabeled successful late ACKs with status0**. Request/reply/queue bytes are absent, so they also cannot prove that an ACK never arrived or GMU continuously stopped. Early e91/20e6 are additional startup-failure-path diagnostics, not evidence that current CP frame never ran. Completedc0c=3084 submissions proves substantial GPU command-stream progress after startup; it is not a direct GMU IRQ/queue heartbeat.

## 5. Next experiment: bounded depth1, first two explicit children

Recommended next change is capture coverage, not a driver/SQE patch: retain accepted same-stop HANG/SMMU bundle and PFN/page engine, then allow **at most the first two unique encoded depth1 IB calls from the captured top-level IB**. On this historical snapshot those are29_00200000/1c9 and29_002c0000/2c9. Re-derive all addresses from the new capture; these historical PAs are not reusable live addresses.

Concrete design requirements for later independent implementation/review:

1. Verify source epoch, selected batch/root/readback and top-level IB hash. Parse its full PM4 boundaries/parity; accept children only from exact opcode3f,count3 packets. No scanning arbitrary data words for pointer-looking values.
2. Limit depth to1, max2selected unique children for the first experiment, each≤400DWORD and≤2covered4KiB pages,4-byte alignment, fullVA<2^39,no overflow. Deduplicate exact `(root,VA,count)` repeats. Reject conflicting lengths for the same VA and child ranges overlapping the parent IB; record direct cycles. Deeper calls found while annotating children are recorded but never followed.
3. Reuse the **same source epoch root** and already gated page cache. Every newly touched table/data physical page first requires fresh matching Active PFN/nonzero reference/recognized cache, then only the matching c/wc/uc full-page read. A PTE from the current capture is not permission to read an unverified physical page. Missing/invalid PTE is a retained result, no fallback to previous process root.
4. Preserve25second/12page global bounds and existing≥4second request-start guard. Unknown transport/timeout/staleBoot/persistence failure remains HOLD; ordinary bounded decode/coverage abort remains explicit optional. Partial child capture keeps its manifest/status; never silently calls it complete.
5. On the actual HANG4 topology, first two child leaves are already in cached L3, so this adds only **two newly PFN-gated data pages**:6total pages, about4extra transport requests. Trying all8unique children can require up to14pages including the parent/root walk and2missing L3 pages, exceeding the present12page cap without any recursive expansion; do not promise all8under the current envelope.

Interpretation: invalid child PTE or malformed child PM4 would identify a concrete address/lifetime/buffer issue. Valid child PM4 would expose shader/state/resource references for the next selected-page check. It would still not identify the exact blocking packet without CP execution-position evidence. Existing root/PTE evidence already removes “top-level IB is simply unmapped” from the leading explanation for this snapshot.

Native SQE protocol follow-up also constrains patch guesses: `native-wddm-review/SQE-PROTOCOL.md` actualhandler section proves software intent for count3/defaultbank0 and TLBI/TLBSYNC; it does not certify physical bank mapping or visibility. Count3 alone is therefore not a supported cause to patch while child contents remain unknown.
