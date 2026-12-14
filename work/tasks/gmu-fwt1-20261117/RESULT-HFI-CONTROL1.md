# HFI1 — first live attempt, capture not reached

18 November 2026, Asia/Dubai. One authorized debug boot; no repeat. Driver and firmware unchanged.

## Observed

- Service temporary boot sent 21:57:38, Windows boot 21:57:52.447+04:00. Verified signed p1x SHA1 1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931, Valid, Stopped, Start=4, no StartOverride/armed, Guard=0, build 26100.4349. Adapter manifest: 29 files, zero mismatches.
- Arm Start=3/flush at 22:01:03, one-use BCD verified. Android completion confirmed; temporary debug boot sent 22:02:01. Fresh wrapper24552/KD18648, BootId1. Entry preset3 accepted/0 rejected; separate g22:02:33.
- Entry hit22:02:55, PC fffff8006ab835f0, module base fffff8006aa50000. ID13 consumed.
- Bootstrap first refused before dispatch: Python subprocess inherited incompatible PSModulePath; Windows PowerShell could not find Get-FileHash. Setting only that launch process's PSModulePath to C:/Windows/system32/WindowsPowerShell/v1.0/Modules made read-only probe succeed.
- Next .load used backslashes in quoted extension_path: KD interpreted escape sequences and LoadLibrary failed, with acknowledged result and clean queue. New runtime-forward-slash.json references the SAME pinned DLL using forward slashes.
- Corrected .load loaded DLL but bootstrap refused raw ACK. Actual output: `7: kd> 7: kd> __KD_ACK_fd9660e13f8b4a0c81ba61aaf0492283_END__`. host_adapter.py _confirmed requires line.strip()==ack and rejects debugger prompt prefixes. No adapter source/binary changed in this run.
- control/install never invoked, no ownership record and no ID17 installation. At22:05:09 `bl; r pc` ACK confirmed empty breakpoint list, same entry PC. Separate g22:05:21 resumed this boot for orderly return.

## Meaning

The prior direct Execute synthetic dump check correctly demonstrated nine commands/six matching blobs. It did not validate live sender/ACK envelopes. This live run reached entry but failed host integration before hardware breakpoint installation. No HFI hit or RAM capture can be claimed. The entry stop lasted about146s during diagnosis; this was not the90s installed-hook control window, which never started.

## Return status

COMPLETE. Cancel confirmed Start=4/FLUSH ok/StartOverride absent at22:07:50. Follow-up state confirmed ARMED=False, unchanged signed p1x/Guard0/build, but QCDX_STATE=Running. The service-state script exited1 because it expects Stopped; its Start4/signature/noarmed checks were readable and valid. Running is a new observation, not proof of functional GPU acceleration or stable startup. No HFI timeout conclusion is possible without capture.

End re-confirmed Start4 at22:08:37 and FLUSH ok/noOverride at22:08:38, then scheduled normal reboot. KD logged Shutdown occurred22:09:14.909 and transitioned to no_debuggee Boot2. Android serial ELISH_SERIAL sys.boot_completed=1 confirmed by the wait script and final direct check. Final KD alive/no_debuggee; no held request, pending input, pending break or blocked-request. No emergency reset or second debug boot.

Next work is local repair and live-envelope regression tests for Windows PowerShell module environment, .load path escaping and prompt-prefixed ACK parsing. Do not infer hardware acceptance or authorization for another run.

Artifacts: C:/elish-pc/work/runs/hfi1, plus hfi1-arm.log/hfi1-android.log/hfi1-debug-boot.log.
