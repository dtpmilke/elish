# HANG2 — first SMMU, IB walk not entered, 18.11.2026

Unchanged p1x SHA1 1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931. Same UEFI e3a1ea06/Windows26100.4349/USBoff/DisableExternal4. Service16:28:38 strict p1x/Stopped/Start4/Valid/noOverride/noArmed/Guard0 passed. HANG2 broker and integration independently accepted after26builder and8integration cases. No driver/firmware/feature/OS replacement.

ARM16:32:13 BCDverified/Start3flush, Androidcompleted1, temporaryboot16:33:04. KD prep30accepted/0rejected, automaticg. This run had no inherited && expression incident.

**First trapped event was SMMU, not HANG.** Capture completed16:38:38, raw FAR9_01260000 / FSR402 / FSYNR050002 / FSYNR1=1, TTBR01_6aaa1000 / TTBR10001_0001_ffdcd000. Three fault log rings saved with verified sizes. Existing SMMU fallback captured only these rings and continued (bc12/15 and separateg).

Consequently **no HANG source epoch was created, no IB broker invocation and no physical RAM reads occurred**. This run does not validate the broker on hardware. It exposes an observation coverage gap: the full H/readback/GPURing bundle must also be captured at the first SMMU point, rather than only at HANG. Don't reinterpret absent IB data as invalid mapping.

End16:40:18 confirmed CANCEL Start4, FLUSHok, noStartOverride and clean reboot scheduled. KD subsequently no_debuggee/Boot2 and AndroidELISH_SERIAL boot_completed1 confirmed16:41–42. No emergencyreset or user physical action required. P1x remains installed.

Raw work/runs/hang2-20261118-* and taskroot summary. Next HANG3 design must prove SMMU→H object chain, capture same-stop H/GPURing/readback/faultinfo/memstore, bind epoch and only enter optional walk if current root/IB/format gates agree. No patch justified by this run alone.
