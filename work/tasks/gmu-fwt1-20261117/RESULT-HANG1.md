# HANG1 — first CP HANG before HFI, 18.11.2026

Unchanged p1x SHA1 1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931, same UEFI e3a1ea06/Windows26100.4349/USBoff/DisableExternal4. Service gate Stopped/Start4/Valid/noOverride/noArmed/Guard0. No driver/firmware/OS/feature changes.

Service boot15:56:00, arm16:01:21 Start3/flush/BCDverified; Android boot_completed1, temporary debugboot16:02:12. Fresh initial prep accepted30/rejected0, automaticg. No incidental syntax stop or manual intervention before capture. Source/lifetime proof buffer-review/EARLY1-SMMU.md sections6–7; independent artifact/flow/size checks kd-initial-review/HANG1-ARTIFACT-REVIEW.md.

Direct resident breakpoint15 at qcdx+1b798 caught the HANG branch before BLloggerafb. H=x20=ffffe58f34f70000, W0=afb, W1=12, W2=11, W3=800000. H timeout counter0 / start counter3. Capture completed16:07:21, six blobs verified (H7168bytes, MMUreadback24bytes, GPURing65536bytes, logrings10240/1920/640bytes). Canonical/alignment/adjacent instruction/full mapping guards passed. Automaticbc12/bc15 and separateg continued Windows. No new MMIO/physical reads.

Raw files work/runs/hang1-20261118-*. Summary with SHA256s hang1-20261118-summary.json. Legacy packet decoder output hang1-gpuring.txt is a starting point, not independent proof of all current packet meanings.

At first HANG: requested rootH13e0=1e2454000; readback rawQWORDs=1e2454000,10001fffd1000,adadadad90191059. Buffer is explicitly labelled MAY-BE-STALE. UpperADAD in the third QWORD is not automatically a partially completed hardware write; the exact command can intentionally write only five DWORDs. Current source/register-table and packet/fence proof are being checked in buffer-review/HANG1-MMU.md.

Ring contains13 batches, fences7..13hex. Root change for fence10hex emits1e2454000, fences11/12hex have no new root. Batch12hex references IB29007d0000/count485hex; batch11hex references2900800000/count15ehex. W1/W2 values12/11 must be tied to exact source and GPU MEM_WRITE/completion packets before selecting active IB. Root/readback equality alone does not prove correct PTE visibility, TLB state or allocation lifetime.

Independent bounded APRIV check native-wddm-review/APRIV-P1X.md finds no static APRIV policy mismatch: model5002b2 writes6e, H1b60=0 selects RBbit27clear, consistent with our A650v3 KGSL profile. This does not certify all preemption/MMU behavior and does not justify a new APRIV patch.

END16:08:39: CANCEL Start4, FLUSHok, StartOverride absent, clean shutdown scheduled. Android ELISH_SERIAL boot_completed1 confirmed afterwards. P1x remains installed; no emergency reset or physical user intervention was needed for HANG1. GPU is not yet stable or accepted.
