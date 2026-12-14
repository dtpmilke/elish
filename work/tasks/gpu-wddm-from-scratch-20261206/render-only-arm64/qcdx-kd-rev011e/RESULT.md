# QCDX pre-cleanup ring, REV_011E, 7 December 2026

The tablet exported BCD and BCDEdit successfully enumerated the export.
The host copy matched SHA-256
`19861E067B190622ADA95A64EC6D6DEA6DCDB8D5D9F3ADDFFAE7EDBD0173EF8F`.
Debug was selected once using a copy of the normal loader. Both
temporary UEFI launches used SHA-1
`E95616D99355016AF863DA28762570F951DC5B10`.

The KD connection used USB EEM. QCDX loaded for GPU0 REV_011E and
stopped at its cleanup entry `0x2947AC` with `w19=C0000001`.
The first stop resumed before a file was saved. With SSH restored,
one restart of the exact GPU0 devnode within the same Debug boot
reproduced the stop. This time the 0x2800-byte software diagnostic
ring was captured before resuming the target. QCDX was loaded at
`0xfffff80261c50000` for the successful capture.
[KD evidence](kd-observations.txt).

The ring SHA-256 is
`5300D56B8F25F312A3F95A885652A9F69FBA39038837D204D369CF02F91CD48B`.
The 19 occupied records show event 0x2703 from RVA 0x2B850C at
sequence 51. The exact p2j image logs the negative status returned
by the callback at 0x2B7EE4, in an interconnect setup path identified
in the archived analysis. At sequence 67, 0xE91 at RVA 0x2B4E34
shows the GMU startup helper returned false. Sequences 94 and 95
report engine initialization failure and StartDevice status
`STATUS_UNSUCCESSFUL`. L0 contains no 0x497 wait-timeout record,
nor 0x77C/0x783 at the CM3-readiness poll. L0 shares sequence numbers
with other logging paths, so the first retained callback failure
does not establish the exact internal branch that made the GMU
helper return false.
[Decoded journal](qcdx-l0-decoded.csv) · [Raw ring](qcdx-l0.bin).

## What event 0x2703 means

The p2j call at 0x2B7EE4 uses the second function from the
`99f8bbdb-5b65-444b-adbe-5b87efedd76c` Qualcomm interconnect
interface. The two requested route names are
`ICBID_MASTER_GFX3D` and `ICBID_SLAVE_GFX3D_CFG`. The logged
status is the interface's node-count query failing with
`C0000001`. Its QCDX caller cleans up and returns true, so the
driver continues into the GMU path. The trace establishes the
missing configuration route result and subsequent GMU failure.
It does not prove that the route error alone caused the GMU failure.

The current qcpep hash was confirmed over SSH. The matching LPI
binary retains the original BCM names, including SN14 and SN15.
Those are absent in the archived SM8250 cmd-db, and the project's
older icb3 variant remapped them. A controlled comparison with the
remap is a justified hypothesis. The exact internal qcpep return
branch was not captured. The binary on the tablet was not changed.
[Interconnect contract](../../../audit-20261116/S1-qcpep-power.md)
· [Archived ICB changes](../../../../dev/qcpep-icb/REPORT.md).

The temporary Debug entry was removed and the cleanup checked the
original default/display order and absence of BootSequence.
Ordinary Windows was verified over authenticated SSH at 17:15:33
UTC+04. Kernel debugging was disabled, the Debug entry was absent,
and the QCDX binary hash was unchanged. GPU0 reported REV_011E and
the original failed-post-start problem. EFI binaries, Android and
driver files were left untouched.
[BCD cleanup](cleanup.log) · [Normal boot](normal-verify.log).

## Ordinary Windows SSH check after qcpep rollback

- REV_011E has ProblemCode 43, current ProblemStatus 0, service QCDX and installed INF oem7.inf.
- One targeted PnP restart returned exit 0. The very next property query still showed Code 43. The same SSH session eventually returned QCDX Stopped and no matching new channel entries. New SSH connections timed out at the banner. No configuration edits were made.
- The previous successful rendering evidence came from the older Windows installation. The tested normal UEFI there was B635AACA; the same UEFI on the current system enumerated REV_0D1E with BasicDisplay, while E95616D9 enumerates REV_011E with QCDX Code 43. The older evidence is not a matched A/B for the current boot.
- The old driver backup contains the same QCDX and qcsmmu hashes as the older rendering snapshot. The old qcpep backup is a different binary from the currently installed LPI. This comparison does not locate the first failing GMU subcall. Neither a new driver nor BCD/EFI/Android changes were applied.

## GMU return path verified against the installed p2j image

- SSH recovered at 192.0.2.1. REV_011E still has PnP Code 43 and QCDX is stopped. PnP event 411 record 593 gives 0xC00000E5. The live QCDX SHA-256 matches the archived p2j binary used for the disassembly. The baseline qcpep reports Running with EPM=0. Winload recorded policy rejection for qcpep, separately from the observed QCDX failure. See ssh-gmu-recheck.log.
- At QCDX+0x2B4E0C, StartDevice calls the GMU helper at +0x2BC680. The zero return takes the E91 path at +0x2B4E14 and branches to failure cleanup after logging. The helper has a common return at +0x2BD0D4. Multiple false-result paths reach that return without writing a distinct L0 record, including the callback at +0x2BCE08 and the helper returns checked at +0x2BC6F4 and +0x2BC7DC.
- QCDX+0x10920 puts the ICB error 2703, GMU failure E91, HFI wait 497, GX-vote failure C88 and CM3 poll tags 77C/783 in the same L0 ring. The ring contains 2703 at sequence 51 and E91 at sequence 67. It contains none of 497, C88, 77C or 783, and also none of the same-ring failure tags 656, 677, 696 or 73E. A confirmed example of a GX-vote timeout from the older HANG8 run contains 497 -> C88 -> E91. The current record does not show that sequence or identify the inner zero-return edge.
- The present SSH channels expose PnP and Code Integrity events, not the inner return edges. Identifying that edge requires observing the return values before they merge at +0x2BD0D4. No live KD, configuration edits, device restart or boot changes were made for this comparison.
- Exact p2j disassembly windows are in p2j-gmu-branches.txt.

## First-failure capture preparation

- Mapped 26 edges targeting the common return or shared zeroing block in the hash-pinned p2j image. Some of these edges also have a successful continuation or are reached after an inline failure, so an observation must capture the condition and value at the edge, with call versus callback status semantics preserved. See p2j-gmu-return-edges.tsv.
- The existing ordinary-Windows ETL shows DxgKrnl StartDevice boundaries and return status 0xC0000001. The archived QCDX events 2422 and 2423 do not reveal the first failed inner return in GMU. Local WinDbg cannot set breakpoints and needs a debug-enabled boot. A no-BCD route needs an observable diagnostic marker from the exact p2j image.
- SSH retried at 192.0.2.1 and timed out during banner exchange. No capture, signing, install, reboot or configuration changes were performed.

## First GMU failure captured on ordinary Windows

- A pre-test 0x109 was recovered from the Windows pagefile through a read-only ADB mount. Parameter 4 is 0x18. Matching kernel symbols place qcpep8250+0xF3E8C in the exception stack; qcdxkm8250 is listed as unloaded. The minidump does not prove which component originally corrupted the callout. See bugcheck-109-symbols.log.
- The tablet's original p2j image was copied and hash-verified before staging any diagnostic image. The diagnostic only tags GMU failure edges in a new RX section and emits the tag through the existing QCDX ETW event 2423 before resetting the Boolean to zero and taking the original cleanup edge. Its Authenticode signer matched the original.
- After an ETW preflight rejected the two-provider command before the driver was changed, the corrected one-provider run performed exactly one PnP restart. The signed diagnostic was restored to the original p2j image by the test runner. Independent SSH verification confirmed the original SHA-256, QCDX Stopped, Code 43, and temporary task removal.
- SSH transfer verified ETL SHA-256 7A57717D8DB542E2C998E93398AD571F9E96333E8826A142F9D8C10CA5391863. The trace has 53 QCDX events and one diagnostic marker, 0xE1A1000F, which maps to QCDX+0x2BCD98. At +0x2BCD90 the driver loads the DWORD at [x20+0x15DC]. The failure edge proves this DWORD was zero. This is an inline prerequisite check. The prior call at +0x2BCD78 reached its nonzero branch at +0x2BCD80.
- Exact p2j has one direct store to that field in the ICB bandwidth table initialization path at +0x2B8224, writing 1. The recovered earlier L0 trace shows the interconnect query GFX3D -> GFX3D_CFG returning 0xC0000001 (event 2703). The new trace confirms the missing ICB table readiness flag is the fatal GMU condition on this run. It does not record why qcpep failed to provide the route in the current boot.
- EFI binaries, BCD and Android partitions were unchanged. The trial diagnosed the failure and restored the baseline GPU state.
