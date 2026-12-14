# HANG8 early StartAdapter failure — independent exact-p1x source audit

**The first new failure is a startup GMU/HFI GX-vote wait/rejection, before the observed GPU workload fault path.** The actual L0 sequence497→c88→e91 maps to a timed-out request followed by the vote wrapper returning false and startup GMU initialization aborting. It does not establish missing ACK versus late/error ACK, a dead GMU, retained hardware state, or a new model/revision mismatch. The CP observer was never installed/executed in this run; this failure is not evidence against its190a4 capture path.

## Inputs and independent work split

Only root-copied local files were read; no C:\kd, device, MMIO, service, boot or driver mutation was performed.

- `work/runs/hang8-20261118-start-failed-l0.bin`, 0x2800 bytes, SHA256 `d070b238f833ad50901d278031bd12638c00d4a5de8d73387db615e6c0eb6297`.
- `work/runs/hang8-20261118-start-failed-kd.log`, SHA256 `2ca493fed6475f6dfaea5021ee9afa08a31454988aa18dedc22f17d530adc882`.
- Exact unsigned p1x binary SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`.

The buffer agent owns ring chronology/decoding: `buffer-review/analyze_hang8_start_failed.py`, `hang8-start-failed-analysis.json` and companion raw. That analysis identifies46 occupied slots, sequence6..124, normalizes recorded return-low32 using the last current qcdx unload base low32f5840000, and compares H7's first18 records. This audit independently maps those retained return RVAs to the current ARM64 bytes. Its new raw windows are `hang8-start-failure-source-raw.txt`, `hang8-start-gmu-init-raw.txt`, `hang8-start-gmu-tail-raw.txt`, `hang8-start-gx-vote-raw.txt`, `hang8-start-vote-request-raw.txt`, `hang8-start-sequence-raw.txt`, `hang8-start-propagation-raw.txt` and `hang8-start-call-xrefs.txt`.

## Earliest new branch

| Actual log sequence | ID | Recorded return RVA | Source meaning |
|---:|---:|---:|---|
|76|497|2bec5c|wait returned STATUS_TIMEOUT102; log waiter sequence3 |
|77|c88|2bdcd0|GX vote request3 rejected by return-status/reply-status check |
|78|e91|2b4e34|startup GMU initializer2bc680 returned false |
|105|3299|29c6d8|engine0 initialization failure propagated |
|106|86d|2941ec|negativeC0000001 from29ba78 propagated |
|107|998|2947f8|same negative StartAdapter path enters cleanup |

At2bec20 the HFI wait helper calls the existing wait import.2bec24 stores its return in w23. **Only equality with102 at2bec28** takes the497 path;2bec30..38 increments H196c and2bec3c loads request+24 as the logged w1. Actual497 argument3 therefore identifies request sequence3. The rest of that log's arguments39..3c are static source tags, not raw hardware error registers.

This timeout alone is deliberately insufficient for an absent-ACK conclusion: after removing the waiter from the list,2becdc..e4 changes the returned status to zero if a reply pointer has arrived at request+28. The caller at2bdc98 saves the helper result in w19. A nonzero w19 branches to c88; if zero,2bdca4..ac also branches to c88 when DWORD[reply+8] is nonzero. Only zero wait status **and** zero reply status skip the failure. Thus the observed497+c88 proves an elapsed wait and an ultimately rejected attempt, while preserving the late-reply/error-reply ambiguity. L0 does not contain the captured reply pointer/status or queue/GMU state needed to distinguish these cases.

## How this is reached during startup

The ordinary hardware startup function2b4be0 checks H1080.bit11 at2b4e00..04. If set, it calls **2bc680 at2b4e0c**; a false result in w23 at2b4e10..14 emits e91 and branches to cleanup2b54c8. That cleanup calls2b6808 with argument1 and finally returns the same w23 false at2b54d4. The observed e91 specifically binds this failure to the startup GMU initializer; it is not an interrupt CP-HANG log.

Within2bc680 the source sets up GMU state, invokes the HFI initializer2be180 at2bc7e4, passes other startup stages, and performs the initial GX vote through **2bcf9c→2bd950**. A false result at2bcfa0/04 branches to the common2bd0d4 return and then e91.2bd950 is called once directly in this startup function; the observed c88 is the HFI branch of that vote routine. This locates the failed return path without claiming that every earlier asynchronous setup operation completed on hardware.

The4-DWORD HFI branch requires H1080.bit12 at2bdba4..ac and constructs:

```
2bdc70..94:
word0 = 0000041e       # ID1e, size4 template
word1 = 1
word2 = performance argument
word3 = (argument3 & ff) | ((argument2 & ff) << 8)
```

2bdc98 calls2be938 with this request and a stack waiter.2bea64..88 preserves the header's low20 bits, inserts a global sequence counter shifted20, and records the same sequence into waiter+24. Consequently the logged request sequence3 binds the constructed header to **0030041e**. The actual performance/BW payload values are not saved in the failure L0; this report does not substitute values from H7 or a later request. The counter is global driver storage; sequence3 alone must not be equated with the total number of GMU messages or startups.

**Absence of H-OBS does not mean no H allocation/GMU initialization occurred.** H-OBS is at21e24, a later vote-observation wrapper. The startup function calls2bd950 directly and can fail before ever entering21e24. Root's H8 producer installs the CP observer only after an accepted HANG/SMMU capture; neither event/epoch occurred here, so no CP arm was attempted. The host helper's existence does not execute it during StartAdapter.

## Revision/class information versus the successful H7 prefix

The buffer analysis finds exact ID/argument/normalized-return equality through the first18 retained records, sequence6..53. Common diagnostics include3df8/C0000100 and2d0d/fc2/C0000001. Their occurrence in the successful H7 prefix prevents treating those earlier messages as the newly decisive failure solely because their status values look negative.

Common sequence53 ID13d5 at return2b5948 has arguments{2,1,1a1,1a2,1a3}. Fresh source2b590c loads H11a2 into w1, compares it to1, and if different loads H11a0 into w2 before logging13d5. These are revision-related fields in the selected hardware initialization profile; the message is already present with the same values in H7. Immediately afterward the code checks H1198 against71 and H119c against1c1, but those actual field values were not captured in H8 H RAM. This audit does not turn13d5 into a new revision-identification regression or claim a fresh silicon-register measurement.

The next retained H7 event at sequence76 is1183/return2b558c; H8 instead produces the timeout/rejection chain above. That establishes a new startup outcome in otherwise matching retained initialization evidence. It does not identify the external condition that changed that outcome.

## Hardware retention and practical limit

Source2bc680 contains family71-specific setup and H15c8 transition-dependent branches, so initialization depends on existing state and configured transition flags. **H8 lacks an H/HFI/GMU snapshot at the failure.** There is no source-bound actual H15c8 value, queue ACK state, power/reset telemetry or cross-boot hardware-state sample here. A retained-state explanation is therefore only a hypothesis; a different scheduling/IRQ/ACK visibility/firmware/power condition could produce the same saved timeout/rejection. H7 start counter7 is not a measured cross-boot hardware-retention state and does not prove or exclude that hypothesis.

The narrow result is a different, earlier startup failure that should be classified separately from the prior SMMU/GPU workload stalls. Actual caller-buffer/queue/reply evidence would be needed to select among the remaining HFI causes. No new live collection, patch or recovery action is embedded in this report.
