# qcpep-lpi ICB name comparison

The current installed qcpep hashes to
`167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648`.
The archived signed copy matches. Its image matches the pinned unsigned
LPI build after normalizing the certificate directory and checksum.

The comparison image changes 11 bytes in nine BCM names in .rdata,
plus the PE checksum. The bytes were checked against the archived ICB
reference and the independent Windows ImageHlp checksum and offset
comparison passed. QoS, GEM, B2, LPI and executable sections are
preserved. The build produced an unsigned candidate. The signed deployment is recorded below.
[Build evidence](build.log) · [Independent check](independent-check.log).

Candidate SHA-256
`5FBF9697E913080DD54DE7B50AAC19E4B72FC29AC1600A207429B78005741EDC`.
The signed LPI copy is the rollback image, with the original installed
SHA-256 above.

The proposed hardware test compares event 0x2703 from the
`GFX3D → GFX3D_CFG` query, GMU event 0xE91, and GPU0 PnP status
with the [captured baseline](../qcdx-kd-rev011e/RESULT.md). The change
addresses the archived SM8250 name mismatch. It does not by itself
establish what caused the GMU helper to return false. Signing and a
hardware test are pending. No tablet data or settings were modified.

## One-boot test on REV_011E UEFI

- The signed test binary has SHA-256 `12675DF11D333D90C6A5CA54A48C1D5236473C8E7D339B6C0EFD6076E1899E75`. OpenSSL chain verification and host Authenticode validation passed. The signer matched the installed baseline. The tablet reported the same untrusted-root status for both images.
- Backed up SYSTEM on the tablet and copied the baseline driver to `backup/qcpep8250.sys` on the host. Verified the expected SHA-256 before deployment.
- Copied the signed candidate to the live qcpep DriverStore path, verified the resulting SHA-256 and confirmed the existing ACL. Restarted and booted the temporary UEFI with SHA-1 `E95616D99355016AF863DA28762570F951DC5B10`.
- SSH did not return within the initial probe. USB interfaces disappeared after the successful fastboot boot. The user reported that the UEFI spinner remained on screen. Windows startup and the GPU test were not confirmed. The rollback was completed through ADB. Only the Windows NTFS volume (/dev/block/sda36) was mounted and the original qcpep8250.sys was restored in place. The backup was staged in the /dev tmpfs. The baseline SHA-256 was confirmed after unmounting and remounting read-only; see adb-rollback.log. The same temporary REV_011E UEFI was launched for the recovery check. SSH appeared after the initial probe at 192.0.2.1 using the pinned tablet host key. Windows build 26300 authenticated and reported a new boot (Kernel-General event 3195, uptime 182 seconds). The tablet clock lagged the host. The baseline SHA-256 matched live, qcpep and qcsmmu were running, and REV_011E enumerated with QCDX stopped and PnP Code 43. DXGI returned only Microsoft Basic Render Driver. The Adreno D3D11 test could not run. Winload recorded Code Integrity event 3077 for qcpep on this restored boot even though the service later reported Running. See restored-boot.log.

## Full signed ICB patch

The older SCM trace proved the ICB arbiter initialization returned early when the SM8150 BCM table requested SN14, which is absent from the Elish SM8250 cmd-db. This was observed on the historical image. The installed LPI image retains those entries. The current QCDX trace proved the consequent missing bandwidth table readiness check at 0x2BCD98, with the older ICB route query returning 0xC0000001. The current boot has no direct qcpep arbiter state capture.

The already signed merged image has SHA-256 1EFB8E22BA9C9F6E360868A6662062668B8663D987B012645B0D843A27E48A13. Its code/data match the installed LPI baseline plus the 12 archived fixed-size edits for BCM, GEM, QoS and B2. Signature and checksum verified. The historical merged build initialized ICB with EPM=0. A fresh driver and SYSTEM backup were downloaded and SHA-256 verified before the online replacement. The expected merged driver hash and retained ACL were verified on the tablet after writing. SSH accepted the restart. The exact temporary REV_011E UEFI (E95616D9) launched. SSH did not appear during 195 seconds, and neither ADB nor fastboot nor USB Mass Storage was visible at the final probe. Screen and test result remain unconfirmed. The merged image remains on disk. Rollback uses the freshly verified backup and the full-ICB ADB rollback template once Android USB is available, or online swap -Rollback if Windows SSH returns.

## Full ICB trial, 0x101

The user reported a blue screen and reboot. The pagefile dump was retrieved over a read-only ADB mount and hash-verified as F1F530D590C23C9CEE118FE41635FEF438F8DEF534803E67A5F28B034BE5ED08. It confirms 0x101 after 42.671 seconds, parameter 4 = 4, with qcpep8250+0xF3E8C in the captured stack. QCDX is listed loaded in this dump. This triage dump does not identify what prevented the clock interrupt from being serviced or confirm a working adapter.

The ADB rollback preflight confirmed the merged driver is still installed. NTFS refused a read-write mount because of the crash, and the script exited before writing. The tablet was moved from Android to Fastboot and presented its disk through UEFI Mass Storage. Native Windows NTFS rollback matched the tablet Windows partition, verified the original driver hash (167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648) and ACL after writing, and flushed the volume cache. See full-icb-mass-rollback.log. Normal boot verification is pending. EFI, BCD and Android partitions were not written.

## Comparison with previous 0x7E and GPU RUN16

The 0x109 (baseline LPI, QCDX unloaded) and 0x101 (merged ICB, QCDX loaded) trap frames have the same valid PC, qcpep+0xF3E8C, and ESR 0x96000006. At this PC both binaries contain the same load instruction, ldr x9,[x8,#8]. The captured x8 is 0 for 0x109 and 0xC0 for 0x101, consistent with near-null reads at 0x08 and 0xC8. KD reports that some other trap registers are absent, so their displayed zero values are not evidence. The 0x101 triage dump cannot switch to the hung CPU 4. It does not establish how the captured CPU fault and the watchdog are causally related.

The function loads the performance table base from qcpep+0x1CD310 and forms x8 = base + index * 0x60. Its direct caller at +0x46404 logs the resulting CPU boost frequency. The earlier 0x7E at +0xF3B18 used the same base and record width through a different entry. The older repair kept EPM=0 and gated the PoFx/PPM dispatch while keeping LPI notifications. This rule protects the earlier notification path. The current direct boost call to +0xF3E28 is a separate entry that needs its own table initialization and lifetime investigation.

The old GPU RUN16 also ended in 0x101, with CPU 3, after a positively observed ICB bandwidth request. RUN17 reproduced a hang at RBBM_SECVID_TRUST_CNTL with failed ZAP startup. ZAP/GFXSUC staging let the older driver advance (E4); current 0x101 has no captured SECVID access. On the current test the module list proves QCDX loaded, while ICB readiness after installing merged was not captured. The working ICB evidence remains historical. This distinction prevents treating the old GPU/MMIO fix as a proven remedy for the new crashes.

The restored driver is on disk and the tablet remains in Mass Storage. No additional device change was made during this audit.

## Guard for the crash-dump callback and a controlled ICB retest

The apparent CPU boost failure at +0xF3E8C occurs during bugcheck handling. The archived decompilation identifies the sole direct caller (+0x46404) in +0x463B0. The entry is registered by KeRegisterBugCheckReasonCallback as KbCallbackAddPages with label PEP OS Crash Dump Directory. The ARM64 trap snapshots show a secondary near-null load in this path at the bugcheck IRQL. This explains why matching secondary PCs do not identify the original cause of 0x101 or 0x109.

Built LPI and merged variants of the same null-table guard. The original caller zeroes its output before the guarded site. If x23 is zero, the guard takes qcpep's existing unsuccessful path without reading the table. Otherwise it executes the displaced MOV and returns to the original code. Independent checks found one changed instruction across the existing PE sections, one new executable/read-only section, unchanged unwind tables and valid checksums. Authenticode verified after the user's explicit signing approval. Signed body matches reviewed unsigned sections in both cases.

Guarded LPI SHA-256 6CDA252D358AF1F5B0E21ABCCEF109A47B7F5DCDAE117E38B5C773DCECAFCD50 booted normally under authenticated SSH with qcpep and both IOMMU services running. QCDX remained stopped, REV_011E had Code 43, and the hardware D3D11 test had no Adreno adapter. Guarded merged SHA-256 5CC241139149C3D51415017B4E0D99BB09471DD0CA1B1E9779A74505362A701F staged after both driver and SYSTEM backups for both phases were copied and hash-checked. Combined trial completed and reproduced 0x101. Rollback to original LPI can use restore-qcpep-boost-guard-offline.ps1 through Mass Storage.

The older thermal EPSS profile was restored with target indices 16/13/12 and only tc3 enabled as a Windows EPSS writer. The first boot showed 25 valid temperatures, ThermCtl=1, no thermal cap or observed overrides. WMI still reports 1805/710/845 MHz, so the profile does not establish that the higher hardware clock targets have taken effect. A local ARM64 build adds raw EPSS request readback and target LUT telemetry without changing the existing writer. It remains unsigned and has not run on the tablet.
## Guarded ICB trial and rollback status

The watchdog fired after 40.016 seconds. Bugcheck parameter 4 identifies CPU 1. Active context is nt!KeAccumulateTicks, with no secondary qcpep dump callback on the captured stack. The 693235698-byte kernel bitmap dump reports 96% completion. The current thread for CPU 1 belongs to csrss.exe, but the CPU has no usable captured registers or stack. This identifies a clock-interrupt timeout and leaves its originating instruction unresolved. Dump SHA-256 16E92CF5B05456C2AA402905FB0ADC84DB9875BC558FFE9DA9D7BE02C2ED5B91.

All three QCDX rings were recovered and decoded (31 records). Sequence 67 records IOCTL 0x9C41241C returning 0xC0000001. Sequence 68 at QCDX +0x2B9418 records the same failure in the SecureUcodeLoad path. The last captured record, 0x0EC6, follows the secure firmware loader returning zero. qcpep arbiter fields +0x1D4EA4 and +0x1D4E74 read 2 and 4. These observations establish a firmware load failure and do not establish which instruction blocked the watchdog CPU or whether the GFX3D bandwidth request succeeded. See guarded-101-qcdx-decoded.csv and guarded-101-rings.log.

ADB in Android verified the guarded merged hash is still installed. On this specific crash, NTFS refused a read-write mount with norecover and fell back to read-only. No driver was written. Restore the original LPI driver through Mass Storage before attempting another Windows boot.

Mass Storage rollback restored the original LPI driver and verified its SHA-256, permissions and volume-cache flush. See boost-guard-mass-rollback.log. The connected follow-up verified Windows boot below.

## Connected tablet follow-up

Windows booted normally after rollback. Authenticated SSH reports build 26300, baseline qcpep hash, qcpep and both IOMMU services running, and GPU0 REV_011E at Code 43. QCDX is stopped and the D3D11 probe found no Adreno adapter. QCOM251B and qcPILC report OK/Running. See boost-guard-rollback-boot.log and rollback-pil-live.log.

Read directly from the tablet Windows partition. Both ZAP filenames in the active QCDX DriverStore package exist and match the archived ZAP SHA-256 F6051BC3858D712FE1D707CD919B99AB363FB8512C5218384B129A3F2786405F. The actual QCDX image has SHA-256 30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6. No restaging was performed.

The failing dump's qcPILC table has 10 entries. The GFXSUC GUID c7e8fde3-884c-42c4-8226-bbd6af3e2281 exists with address 0x86820000, reservation 0x1000 and alignment 0x1000. Its mapped flag at +0x38 and virtual address at +0x20 are both zero. The matching qcPILC disassembly at +0x6950 rejects a matching GUID whose mapped flag is zero. None of the 10 entries has its mapped flag set. The saved system physical RAM runs do not contain 0x86820000. The PIL memory-return list still holds two ranges. Those observations do not distinguish a skipped map pass from failed mappings or establish the specific preceding error.

The source path at qcPILC +0x6c00 can abort the return of physical memory and prevent the subsequent mapping pass. Compare the current PIL memory-return status and mapping callbacks against E4 before changing any platform memory settings. Neither qcPILC nor the GPU package was changed during the connected tablet follow-up.

The current IOCTL, status and events 0x33C4 and 0x0EC6 match the archived RUN17 failure before its observed SECVID write. Archived E4 passed ZAP LOAD/AUTH with the fixed GFXSUC tuple (address 0x86820000, reservation/alignment 0x1000) and reached a later QCDX start failure. Check the active Windows QCOM251B SubsystemLoad configuration and the QCDX firmware sibling before considering another ICB trial. No GFXSUC or firmware changes were made during rollback.

Read-only parsing of the hash-verified SYSTEM hive acquired immediately before the combined trial found the exact E4 GFXSUC tuple already present on the active QCOM251B instance. See pretrial-pil-subsystemload.log. An earlier live staging log reports creating qcdxkmsuc8280.mbn. The connected follow-up verified that file on disk and confirmed that qcpil received the GFXSUC tuple during the failing boot.

## PIL boot trace follow-up

Collected one boot with the provider registered through EtwRegister and one boot with the two classic WPP control GUIDs read from the crashing PIL image and registration list. Both captures started and stopped successfully, and both hashed correctly after transport. Both contain only the two system metadata records with no PIL payload. The KMDF dump extension also could not recover a client recorder. Both temporary AutoLogger keys were removed, and authenticated SSH subsequently verified that neither exists. See pil-trace-final-windows.log.

The pending memory-return list at qcPILC +0x23510 contains ranges [0x8D800000,0x96E00000) and [0x8BD80000,0x8BE00000). The first intersects a RAM run already listed by Windows at [0x92700000,0x96E00000), while the 0x86820000 GFXSUC page is outside those RAM runs. This is a concrete lead for the memory-return pass. The status from the call at qcPILC +0x6CC8 remains unavailable. No PIL memory-policy changes were applied, and the two boot traces did not change GPU0 Code 43.

## VENUS address mismatch identified after rollback

System event 41 at 2026-12-08 10:40:28 +04:00 gives bugcheck 0x1A with arguments 0x1233, 0x96E00, 0x1, 0x0. Microsoft defines 0x1233 as a driver attempting to map an unlocked physical page and argument 2 as the PFN. At 4 KiB per page, 0x96E00 is PA 0x96E00000. The earlier guarded dump's Windows physical memory descriptor places that address inside RAM [0x92700000,0x9812C000).

Live Windows QCOM251B SubsystemLoad and the qcpilEXT8250 INF both assign VENUS to exactly 0x96E00000 for 0x00500000 bytes. The Elish DT describes the corresponding no-map video carveout at 0x86E00000 with the same length. Verify ownership against the active temporary UEFI and compare all configured PIL ranges before an address correction. A stack from the 0x1A boot is unavailable. The event confirms the physical page and failure class but leaves the caller and the preceding MmAddPhysicalMemory status unproven. The broad DoNotReturnMemoryToHLOS change remains rolled back.

## Root cause of the PIL initialization crashes

Authenticated SSH after the PGCM rollback recovered the second Event 41. The PGCM size-only trial reports the same 0x1A / 0x1233 violation as the earlier memory-return trial, now with PFN 0x98800, physical address 0x98800000. This is the exact SPSS start in the pretrial hive and vendor extension. The guarded dump's RAM run [0x987A0000,0x98811000) contains that page. Previously the corresponding collision was at VENUS 0x96E00000. IPA and SLPI also intersect Windows RAM in the same profile. See pil-pgcm-restored-boot.log and pil-venus-memory-audit.log.

The clean installation's active QCOM251B configuration combines an Elish UEFI memory map with an MTP PGCM range and additional MTP subsystem entries. Two independently readable archived SYSTEM hives have PGCM 0x8BB00000/0x02600000, ADSP 0x8BB00000/0x02500000 and GFXSUC 0x86820000/0x1000, with no VENUS, SLPI, SPSS or IPA records. The November 23 SLPI test is another, distinct profile. These records establish a profile difference. The December 5 archive taken when the GPU was running is incomplete and cannot establish the exact profile of that successful boot. See pil-historical-hive-comparison.log.

The verified failures are illegal mappings of Windows RAM at two MTP subsystem addresses. The static qcpil code maps fixed records in its shared initialization stage, and a failed map leaves +0x38 clear. On the guarded ICB crash, the valid GFXSUC record also had +0x38 clear and QCDX logged SecureUcodeLoad failure. An instruction-level stack for either 0x1A and the earlier MmAddPhysicalMemory return status remain unavailable. This evidence supports correcting the platform profile as a unit. The earlier PGCM test preserved ADSP containment while leaving the rest of the MTP records eligible, so it did not validate a coherent profile.

For GPU acceptance, first prove valid or excluded ranges for every PIL record, including the unchanged IPA entry. Then verify GFXSUC mapping and ZAP LOAD/AUTH before combining with ICB. The separate baseline ICB trace showed its GFX3D/GFX3D_CFG request failing, and fixing that alone produced the later 0x101 path. The old 0x540 under load is a separate unresolved symptom after hardware rendering is available. No post-rollback settings were changed during this analysis.

After read-verified rollback Windows build 26300 booted at 11:54 Dubai time, with PGCM size 0x0E780000, VENUS 0x86E00000 and IPA 0x98700000. The original qcpep hash matched. The elishwav endpoint and interactive playback call passed again, without an acoustic measurement. QCDX remained stopped, GPU0 had Code 43, and the D3D11 probe found no Adreno. See pgcm-audio-after-rollback.log and pgcm-gpu-after-rollback.log.
