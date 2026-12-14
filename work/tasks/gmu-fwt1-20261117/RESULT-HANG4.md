# HANG4 — actual active IB and page-table capture

2026-11-18, unchanged signed p1x SHA1 1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931, temporary e3a1ea06 UEFI, Windows26100.4349, USBoff/DisableExternal4. Independent integration ACCEPT and34broker tests. No driver/firmware/OS/feature change.

Strict service baseline passed. ARM17:35:32 Start3/flush/BCDverified. Initial prep expired before connection (0accepted/0rejected/no g); verified real no_debuggee, restarted guarded prep. Temporary boot17:36:31;30accepted/0rejected, separate g Boot1/Cursor95:17297. No initial manual stop.

First direct HANG qcdx+1b798 captured17:42:02: executingc0d/completedc0c(hex), IRQ800000, Hffff988320be6000, timeoutcounter5/startcounter4. Six RAM blobs and same-stop epoch saved. Requested/emitted/readback TTBR0=19960c000, startupTTBR1=10001ffda1000/TCR90191059 (upperADAD intentionally unwritten).

Broker completed10 acknowledged transport calls, four PFN-gated WriteComb Active/refcount2 physical pages. L1[0xa4] at19960c000 ->1ad22e000; L2[1] ->1b090a000; L3[0xf0] descriptor00400001ad5a1c6b ->physical1ad5a1000. Active IB VA29002f0000,295DWORD/1180bytes, SHA2567ebc8d3bca5bd523d3f65e100f78c10a7945d14771f0150f6288a5fa0f882a18. Manifest statuscompleted, no pending command; observer cleared12/15 and separately continued17:42:13.

Independent initial decode verifies hashes/PFN evidence/descriptor bytes and108 parity-valid PM4 packets, markerDX11IBOS. Nine nested IB calls are present; their contents were NOT captured. A valid top-level IB mapping does not establish that referenced children/resources are mapped or correct, nor that CP PC was inside this IB. CPU stop does not freeze GPU. Completedc0c=3084 shows substantial prior progress, not a wholly dead initialization.

Raw: work/runs/hang4-20261118-*, work/runs/hang4-20261118-walk/. Archive summary/hashes: hang4-20261118-summary.json. Detailed independent analysis: buffer-review/HANG4-MMU.md (in progress at initial result write).

End17:42:55 confirmed Start4/flush/noStartOverride and scheduled normal reboot, which hung. Repeat cancel17:44:33 confirmed Start4/flush/noOverride. Confirmed KD break and bounded .time/k12 ACK (KDNET stack only, not shutdown-owner diagnosis). Emergency .reboot consumed17:45:12 Boot1->2. Android ELISH_SERIAL boot_completed1 confirmed by17:46. This was an emergency reset, not clean shutdown. Current Android, unchanged p1x/autostartoff. No working-GPU fix claimed; next question is child IB/resource addressing and actual fault position.
