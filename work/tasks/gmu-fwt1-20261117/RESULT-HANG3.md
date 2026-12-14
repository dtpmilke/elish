# HANG3 — wrapped ring, saved context, black-screen recovery

18.11.2026. Unchanged p1x1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931; same e3a1ea06/Windows26100.4349/USBoff/DisableExternal4. Source/producer/integration/broker independently accepted before arm;23SMMUbroker/9wrapper fixtures passed. New SMMU context path is present but was not exercised by the first event in this run.

Service16:53:29 strictp1x/Stopped/Start4/Valid/Guard0 passed. ARM16:57:50 BCDverified/Start3flush/reboot; Androidcompleted1, temporaryUEFI16:58:41. KDprep30/0, automaticg. No initial expression-error stop this boot.

## First event and optional walk

Direct first HANG atqcdx1b798, capture completed17:04:06. Source H=x20=ffffdb8f16021000, executing fenceb66/completedb65(hex), IRQstatus800000. H timeoutcounter4/startcounter3. Six host-RAM dumps saved and sizes verified. Source epoch binds actualPC/H/module/boot/filehashes; no manual pause before capture.

Requested/readbackTTBR0=154ff1000, startupTTBR10001_0001_ffdd9000, thirdqwordadadadad90191059 (highADAD intentional). This boot had progressed through thousands of fences before this HANG; counter4 is a wait-timeout count and does not alone establish persistent HFI failure or causality. Prior497/c88 require exact chronological/return-value decoding.

HANG2 broker returned optional_aborted, reason **ring epoch/prefix layout not supported**, after two acknowledged status/register calls. Ring no longer matched the deliberately narrow initial/unwrapped format. **No PFN queries and no physical RAM reads occurred.** It is wrong to infer invalid PTE or missing IB data from this supported-shape refusal. Manifest work/runs/hang3-20261118-walk/manifest.json. Automatic clear12/15 and separateg completed.

Raw work/runs/hang3-20261118-*; task summary includes hashes and manifest. Full ring/H/readback retained for independent wrapped-ring selection. Do not reuse addresses from this boot later.

## Panel and recovery

User reported black screen after continuation. End17:05:04 confirmed Start4/flush/noOverride and clean reboot scheduled, but Android wait timed out while KD stayed running. Repeat cancel17:07:45 again confirmed Start4/flush/noOverride. Confirmed break-in, bounded `.time;k12` ACK saved (only KDNET stack, not a diagnosed shutdown-owner cycle). No broad stack/lock walk was used.

Emergency `.reboot -AllowDanger` consumed17:08:16, bootchanged1→2. Android ELISH_SERIAL boot_completed1 subsequently confirmed17:09. This was an emergency reset, not clean shutdown. No experimental driver installed, no flash/partition writes, no user physical action required. Current state Android/p1x/autostartoff.

Next offline question: uniquely identify activeb66/previousb65 and emitted root in the wrapped command ring; validate packet shapes and ordering before broadening the optional broker. Also decode whether prior497 waits resolved by lateACK. No hardware fix accepted from this run.
