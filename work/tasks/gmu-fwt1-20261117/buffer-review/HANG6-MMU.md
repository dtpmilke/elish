# HANG6 saved-RAM review

Offline review only; frozen HANG6 production untouched. `analyze_hang6_capture.py`, `audit_hang6_controls.py`, `audit_hang6_resources.py` reproduce JSON/raw reports beside this file. All nine page hashes, all source epoch hashes, PFN-before-dq/cache ordering,20 transport ACKs, complete4096byte page reads and saved PTE bytes verified; `hang6-analysis.json` missing/mismatch list is empty. Manifest completed with no pending transport. All pages Active/refcount2/WriteComb. This establishes successful observations, not an absence of GPU faults elsewhere.

## Current submission and dependency

Latched executingb65/completedb64, active physical ring134c..13b2 DWORD, top IB29002f0000/127hexDWORD. Root192615000 agrees emitted/requested/readback state; H timeout4/start3. Top1180bytes SHA256f121d6aac743aee823930a80d623858d7dc7849de39d00f706aa383a697ce382. Both first children are complete and parse correctly, with no deeper explicit3f calls.

First child's final WAIT_MEM_GTE14/count4 polls2900000008 against6, preceded by exact EVENT_WRITE46 event1c/value5, event1d/value6 and event3f. Captured4bytes are06000000, SHA2567aa8ca4a02506da9133d8f889678b76f716ce45d02e22fdb7b70a15e56a0eff8. Documented signed32 comparison6>=6 is true. This excludes an unsatisfied captured value for this dependency at observation time. It does **not** establish that CP reached the WAIT, completed it, or was stopped there. GPU execution was not independently halted by this CPU-debugger observation.

Current mapping root L1[a4]→18785b000; L2[0]→186b5b000; L3[0]→192327000, yielding wait PA192327008. Prefix L3[110hex]→17a522000. Both data pages passed their own PFN/cache gate; no MMIO read was used.

## Prefixes actually captured

Top DWORD09b START_BIN50/count5={6,00110000,29,20,0}. Captured2900110000/300hexbytes, SHA2569e7228fcf98a467da94916635e401222a38c8d933962b364432f428895ddabef. All six32DWORD slots parse12 packets each. Every slot starts opcode65 payload14, then opcode2f/count7; fresh pinned PM4 XML names the latter CP_SET_BIN_DATA5 and types its first two address pairs; the third pair is retained raw. No IB pointer scanning or recursion is involved. BODY_DWORDS0 is recorded, with no claim that it disables prefix execution.

|Slot|BIN_DATA_ADDR|BIN_SIZE_ADDRESS|third address pair|
|---|---|---|---|
|0|29004f0000|2900ce8800|2902590000|
|1|290052fc40|2900ce8804|29025cfc40|
|2|290056f880|2900ce8808|290260f880|
|3|29005af4c0|2900ce880c|290264f4c0|
|4|29005ef100|2900ce8810|290268f100|
|5|290062ed40|2900ce8814|29026ced40|

Third pair is preserved as actual packet bytes pending exact firmware/source interpretation; unlike the first two pairs, the pinned CP_SET_BIN_DATA5 domain does not define this additional pair. Remaining register writes configure the six bin rectangles/state. Raw per-slot bytes, SHA and full packets are in `hang6-controls-analysis.json`.

## RPTR is coarse position evidence

Saved28byte memstore: {b65,0,b64,0,1,0,1388}; saved16byte ring metadata:{4000,1388,1402,b66}. H1b60=0 selects memstore RPTR shadow H19e8=H298+18hex by exact p1x source; root producer captured that RAM range. Metadata cached RPTR and shadow agree1388. At active ring1386 is3f payload{002f0000,29,127}; RPTR1388 points to its high-address DWORD29, before next packet138a. This ties the coarse parent fetch window to the selected top IB and agrees with executingb65/completedb64. It cannot locate the current child instruction: fetch/predecode and NO_UPDATE behavior can leave a pointer inside an already fetched parent packet. Host metadata producer WPTR1402 also shows queued following work; it does not mean b66 completed. Extra host blobs are separate same-stop capture artifacts, not hashes included in the three-input physical broker epoch.

## Next useful discriminator

The wait value is currently satisfied and prefix bytes valid; neither supplies a patch rationale. Source-grounded next candidate is bounded BIN_SIZE_ADDRESS data, six DWORDs2900ce8800..14, before interpreting DRAW output. Actual captured L2[6]=800000017b075003→missing L3 table17b075000; no size leaf/data has yet been read. Slot0 BIN_DATA29004f0000 requires missing L3 table195d5b000 via L2[2]. Third raw pair2902590000 requires missing L3 table19235b000 via L2[12hex]. Table pointers are observations of captured descriptor bytes, not authorization to bypass PFN gating.

An alternative small independent discriminator is actual asynchronous shader bytes2900150000/+100: current captured L3[150hex] already supplies a valid leaf to186a59000, whose data is absent. VPRE VS2901480000,UBO2901490000 and texture image29015f0000 need missing table18785d000. MRT and vertex data remain outside the capture. No invalid PTE has been demonstrated for these resources. Proposed next resource reads must rederive current epoch/root, obey unchanged Active/ref/cache/time/page gates, and use explicit selected typed ranges; no dump of the whole resource tree is justified.

Native SQE reviewer confirms the opcode2f VSC size-value format/write-completion semantics have **not** been established. Six proposed DWORDs must remain raw diagnostic values; nonzero/zero alone cannot prove binning complete, format validity or a fault. Actual opcode50 prefix-stride execution has independent firmware evidence, but it does not resolve opcode2f's additional pair or size semantics.

Retained L0 records include four497/c88 pairs with sequence24..27 and increasing saved timestamps. A retained bd3 record lies between the first and second pair in that bounded ordering; this is not a recovered runtime ring head. Hcounter4 matches the count but supplies no new GMU liveness diagnosis. Neither these historical records nor the satisfied WAIT justifies classifying this capture as a primary HFI failure.
