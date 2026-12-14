# HANG5 — bounded depth1 nested IB capture

Independent review ACCEPT exact artifact hashes: kd-initial-review/HANG5-INTEGRATION-REVIEW.md and HANG5-MANIFEST.json. Root reran29tests PASS and static AST/wiring verification. User18Nov authorized autonomous nested-buffer/resource investigation toward working GPU. Root sole live KD/device owner. Service temporaryboot17:52:21, strictp1xStopped/Start4/Valid/noOverride/noarmed/Guard0 passed. Fresh KDprep waiting initialstop at18:00; arm requested. Runtime outcome pending.

Change only capture coverage: accepted HANG4 source epoch and RAM broker, add first two unique explicit child IBs from fully validated parent PM4 (opcode3f/count3). Re-derive addresses/root every stop; historical HANG4 addresses never become live inputs. Depth1 only, max2 children, each<=0x400DWORD/2pages, full39bit aligned bounds/no overflow/parent overlap/cycles/conflicting lengths. Keep25sec/12pages total and PFN Active/ref/cache gate on EACH new physical page; same matching cache flag only. No arbitrary pointer scan. Partial results retained explicitly. Pending/stale/IO uncertainty HOLD2; no g while pending. Root has exclusive KD use throughout broker.

Baseline unchanged p1x SHA1 1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931, Valid signature, Windows26100.4349, e3a1ea06999b7d56e35f63cf3601c49d9c717968 temporary UEFI, USBoff/DisableExternal4. No driver/SQE/firmware/OS/feature change. Service stage strict Stopped/Start4/noOverride/noarmed/Guard0 gate, then BCDverified/Start3flush arm. Prepare KD after service gate and just before arm to avoid240second stale waiting window. Never restart live KD.

Validation before arm:

    python prepare_hang5.py
    python tools/check-script.py work/tasks/gmu-fwt1-20261117/capture-hang5-hang.ps1 work/tasks/gmu-fwt1-20261117/capture-hang5.ps1 work/tasks/gmu-fwt1-20261117/observe-hang5.ps1 work/tasks/gmu-fwt1-20261117/run-hang5.ps1
    powershell -NoProfile -ExecutionPolicy Bypass -File work/tasks/nokd-20261115/validate-preset.ps1 -Preset work/tasks/gmu-fwt1-20261117/preset-hang1.kd

Expected PS parse PASS and unchanged preset30commands/0rejected; broker tests realHANG4fixture and adversarial child/budget/HOLD cases; exact wrapper transforms + independently reviewed manifest.

Question: do first explicit child IBs have valid mappings and PM4, and which shader/resource references can be read from them? Missing PTE or malformed child gives concrete next source/lifetime investigation. Valid child packets narrow resource selection; neither establishes exact GPU execution PC. No physical panel observation claimed without user feedback. Completion counters are device evidence, not visual proof.

Runtime commands same remote-early1.sh stage/arm/end/cancel; run-hang5.ps1 -Tag hang5-20261118. First HANG or node0SMMU source capture plus epoch then bounded broker; observer clear12/15 and separate g only on safe completion. Archive tag via archive_early_observation.py. End promptly Start4flush/noOverride normal reboot and exact-serial Android boot_completed1 check. If shutdown hangs, repeat flush gate, confirmed break, bounded state ACK, emergency KD reset and Android confirmation; do not count emergency reset as clean shutdown.
