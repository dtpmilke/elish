Goal: verify the locally prepared BCD bootsequence type and establish which evidence actually belongs to the failed boot.
Scope: READ ONLY local files under work/runs/hive-20261108-afterboot and work/runs/boot2-20261108/out2. No adb, fastboot, SSH, kd, signing, external writes or config changes. All scripts in files.
Known evidence: System.evtx and System2.evtx have identical SHA256 ed4188a531e603da034b1d6997bb91d7a378fab44affec88fce3c0dd44c80321. SYSTEM.v2 and SYSTEM.boot2 are also identical. These do not prove a successful recent boot. BCD bootmgr Elements/24000002/Element was written as REG_SZ. Backup BCD.before-bootseq has no such element (expected, not a ControlSet issue).
Deliverable: work/tasks/recovery-bcd-audit/RESULT.md, max 1500 characters; FACT/HYPOTHESIS/UNKNOWN labels and exact evidence.
Acceptance: verified Element type; no claim that historical logs describe the latest attempt; recommend one local correction and a rollback.
Budget: max 6 tool calls, 180 seconds, low reasoning. If blocked, save partial findings and exact blocker; never loop on 429. Independent coordinator review required.
