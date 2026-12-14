# HANG8: startup failed before the observer could capture children

This attempt did not reach HANG/SMMU, H capture, epoch, page walk or CP-helper arm. No selected child, FAR or resource evidence exists for this tag. The frozen HANG8 broker was never invoked on a target stop and its files remain unchanged. Root separately owns shutdown/recovery.

Offline evidence: `work/runs/hang8-20261118-start-failed-l0.bin` (10240bytes, SHA256d070b238f833ad50901d278031bd12638c00d4a5de8d73387db615e6c0eb6297) and appended `start-failed-kd.log`. Reproducible decoder/source windows: `analyze_hang8_start_failed.py`, `hang8-start-failed-analysis.json`, `hang8-start-failed-raw.txt`. Exact p1x image SHA2569a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce. No device, Ckd, native calls, code patches or proof-file edits.

## Current startup, not older appended sessions

The log contains previous initial-stop sections. This audit isolates its latest actual initial-stop marker and subsequent QCDX entry. Current qcdx module base is fffff802_f5840000, confirmed by the exact final unload record. First actual SA-DDI-RET in this section is **w0=C0000001**. Later SA-DDI-RET zeros are other callback returns and do not prove qcdx successfully started. Current L0 count is2e and the binary contains46nonempty records in slots0..45 with increasing saved sequence/timestamps. This is a bounded partial ring, not a reconstructed runtime head.

The qcdx unload follows the failed start. The expected HANG/SMMU observation and CP phase therefore never occurred. Missing H8 child/CP/HFI supplementary artifacts are explained by this earlier lifecycle failure, not by an empty captured GPU workload.

## First meaningful divergence from successful HANG7 startup

Normalized exact caller RVAs, IDs and arguments for the first18retained records (seq6..53) match successful HANG7. This includes early3df8/C0000100 and repeated2d0d/fc2/C0000001. Those older negative records must not be promoted to the new fatal cause solely because they occur first in L0.

|Sequence|HANG8 actual|HANG7 at corresponding point|
|---|---|---|
|53|13d5{2,1,1a1,1a2,1a3}, LR2b5948|same|
|76|497{3,39,3a,3b,3c}, LR2bec5c|1183success-path record, LR2b558c|
|77|c88{3,129,12a,12b,12c}, LR2bdcd0|startup continues|
|78|e91, LR2b4e34|startup continues|
|105|3299{0,698,699,69a,69b}, LR29c6d8|not this failed return path|
|106|86d{C0000001,bc,bd,be,bf}, LR2941ec|not this failed return path|
|107|998{C0000001,f8,f9,fa,fb}, LR2947f8|not this failed return path|

Independent exact-p1x source review by the native reviewer establishes497 is logged on the waiter **STATUS_TIMEOUT** branch. This is the startup GX-vote request, header041e, waiter sequence3. c88 is the caller's failed vote result. The shared13d5 revision comparison is not the run-specific divergence; both runs contain it.

## Proven propagation and stores vs root-cause assumptions

At2b4e08, initialize calls2bc680; failure returns zero, retained inw23. E91 logs and branches2b54c8. There, failure cleanup2b6808 runs and2b54d4 returnsw23=0. This is a false initialization result, not successful initialization despite lack of a negative NTSTATUS at this particular bool boundary.

3299 at29c6d4 logs **callback slot index0**, not a zero boolean result. Exact source29c5e8 initializesw20=0;29c600 formsx22=x21+w20*6a8;29c640 loads callback[x22+640],29c650 loads its context[x22+638],x2=&[x22+778],x1=x24.29c65c calls it and29c664 branches on negative returned NTSTATUS to3299. This loop's error path stores initializedw27=1 to controller-object[x21+4ea4] at29c770 before returning its status. This marks failure in the dispatcher; it is not a firmware register write. The saved ring alone does not contain the callback pointer needed to prove its exact identity; native source analysis owns that binding and the bool-to-NTSTATUS bridge.

86d records C0000001 and its negative branch goes to cleanup at2947ac. At2947c4, `str xzr,[x20,#3fe8]` clears a cleanup/context pointer;998 then logs preserved negative status, followed by additional cleanup. That zero store is an observed cleanup action, **not evidence that writing the field caused the original timeout**. The failed StartAdapter status is independently observed at SA-DDI-RET; module unload is the later framework lifecycle result.

The actionable reason before another attempt is therefore **initial GX-vote HFI wait timeout, sequence3**, with exact failed-init propagation. This is earlier than render, UCHE translation, child selection, prefix/VSC data or the proposed CP snapshot. It supplies no WFI/NOP/IB/firmware patch justification.

## What remains unresolved before retry

There is no saved request/reply object, pending queue snapshot or actual IRQ-side state for this failing vote before cleanup. The evidence cannot choose between missing/late firmware response, IRQ dispatch/acknowledgment, mapping, or another startup dependency. Changing the observer or blaming a particular one of these paths would exceed the capture.

A meaningful retry should use a **new tag** and a narrow source-proved first-failed-vote capture before cleanup, with bounded request/header/queue/ownership checks; it should not blindly repeat an H8 child observer hoping a startup failure disappears. The actual native vote/wait source must supply any new resident-pointer/read ranges. Historical HANG7 FAR/root/children and the fact that SQE has an actual drain operation do not diagnose this separate failed startup.
