# HANG7 — first SMMU, different parent, supported scope refusal

2026-11-18. Unchanged p1x1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931/Valid, temporarye3a1ea06, Windows26100.4349/USBoff/DisableExternal4. Final artifact ACCEPT and exacthash check;21broker/8producer/4observer/11helper tests passed. No driver/firmware/OS/feature change.

Service18:45:07, strict recheck19:03 passed. Arm19:04:14 BCDverified/Start3flush; Android then temporaryboot19:05:06. Freshprep30/0+separateg Boot1/Cursor97:15621. No incidental-stop marker reported by observer.

First event was SMMU atqcdx3bac, captured19:10:40. Source Event node0 resolves Hffff830f9a773000, timeoutcounter0/startcounter7. Executing1045/completed1044. Faultinfo FSR402,FARreported9_01230000,FSYNR050002,FSYNR1=1,TTBR0198960000. Read/translation-fault/MID1UCHE interpretation comes from pinned definitions; full39bit VA and issuing shader are not known. Root198960000 agrees current emitted/requested/readback/faultTTBR0; previous retainedroot1e6a74000 is distinct but its tables/data were not captured.

SMMU source bundle/epoch succeeded. Broker10ACK/4PFN-gated WriteComb pages completed top-level IB capture; activeVA29001d0000/234DWORD/936B SHA256f2b26ddd2c3fedda64c5eecbc1bea347a992013fe2dca7459b979751137350e1,95parity-validPM4packets/7directIBcalls. No START_BIN is present. Prefix/size helper explicitly optional_aborted before further physical reads; no prefix/BIN_SIZE data captured. This is a different source class, not a failed physical read.

Captured tables show exactreportedVA L1[24]=0. Conditional inventory of all8supported39bit VAs sharinglow36bits is also invalid:29candidate L1[a4]valid thenL2[9]=0, other7havezeroL1. This does not select the true full VA or locate truncation; it does not distinguish missingallocation from wrongroot/stalereference/late request. Sourcepoint/hardwarefaultcontext is not independently frozen against GPU execution. Detail buffer-review/HANG7-MMU.md.

HANG-only HFI supplements and CPInstall were NOT executed. C:/kd/log/hang7-20261118-cp-arm.json absent; no bp16 installed, no orphan hook or CP phase. Observerbc12/15+g succeeded. Archive work/runs/hang7-20261118-* and -walk/, summary and artifactmanifest retained. No HFI queue state claim from absent files.

End19:11:50 confirmed Start4/flush/noOverride and normal reboot scheduled. KDno_debuggeeBoot2/Android ELISH_SERIAL boot_completed1 confirmed19:16:25. Clean return, no emergencyreset.

Next bounded capture: two source-explicit adjacent state IBs29001a0000/107DW and29001a041c/103DW share one valid saved leaf (historicalPA1988ee000),2088B union. Future addresses/root must be rederived and new PFN/cache proof required. Decode these actual state pointers before proposing a mapping/ordering/firmware patch. Extend the natural-driver CP observer to the strict SMMU epoch as well; its previous HANG-only branch could not run here. No workingfix accepted.
