# CPCTRL1 startup failure: saved-artifact analysis

The sole control run reproduced H8 startup failure before the CP observer became reachable. No repeat was performed. This does not test the corrected CP helper at runtime.

L0 contains 46 occupied records (slots0..45, sequence6..124) with strictly increasing saved timestamps. Current unload base is fffff801_b4e20000. ASLR-normalized first18 records match successful H7 through sequence53. H7 then emits ID1183; this control instead follows the H8 failure chain:

| Sequence | ID | Return RVA | Meaning from exact-p1x source |
|---:|---:|---:|---|
|76|497|2bec5c|HFI wait returned STATUS_TIMEOUT102; request sequence3|
|77|c88|2bdcd0|GX vote rejected by wait/reply status check|
|78|e91|2b4e34|startup GMU initialization returned false|
|105|3299|29c6d8|engine0 initialization failure|
|106|86d|2941ec|C0000001 propagation|
|107|998|2947f8|StartAdapter cleanup|

The first38 records match H8 in sequence, IDs, arguments and normalized returns. The first later difference is an allocation-valued argument, not a new failure branch. The failure source mapping is documented in HANG8-START-SOURCE.md and rechecked for the STATUS_TIMEOUT102/497 path against the unchanged SHA256-pinned unsigned p1x.

The source-bound trigger is the existing HFI failed wait, not the CP hook timer. The observer is installed only after an accepted HANG/SMMU epoch; neither occurred. The 90-second CP hook window never started. No ID491 is retained; L0 sequences and request sequence3 are counters, not elapsed seconds.

The saved shared interrupt-time samples at QCDX-ENTRY and the failing StartAdapter return differ by42.3448848 seconds. Later SA return zeros are other callbacks; qcdx unload follows them. They do not reverse the first C0000001 result.

The pinned watchdog v1 source sets Start4 at boot. Its disable/reboot branch additionally requires an armed marker older than10 minutes and absent gpu-ok. early1 Arm removes stale armed/gpu-ok and does not create armed. This saved42-second startup failure is not evidence of that ten-minute branch firing. Remote watchdog execution/log evidence is needed to establish actual task execution; a host wait timeout is also distinct from a watchdog action.

497 plus c88 proves an elapsed wait and rejected request. It does not distinguish missing ACK from late/error reply, dead GMU, interrupt visibility, power/reset or retained-state causes. No failure-time H/HFI/GMU state was captured. L0 timestamp order is retained raw; its clock frequency is not independently captured here.

Inputs and full decoded records: cpctrl1-start-failed-analysis.json. No live target, C:/kd, device, SSH or ADB access was used by this analysis.
