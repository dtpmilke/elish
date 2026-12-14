# HANG6 — wait/prefix/RPTR observations completed

2026-11-18. Unchanged signed p1x SHA1 1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931, temporary e3a1ea06, Windows26100.4349, USBoff/DisableExternal4. Scope frozen NOHFI. Independent integration ACCEPT; root ordinary46tests PASS/static/5PSparse/baseValidateOnly1835/preset30/0. No driver/SQE/OS/feature change.

Serviceboot18:12:52 strictbaseline passed. Arm18:23:37 Start3flush/BCDverified, Android then temporaryboot18:24:29. Freshprep30/0+separate g confirmed Boot1/Cursor96:15623. FirstdirectHANG capture18:29:55, executingb65/completedb64, Hffffe7010f4d9000, HFIcounter4/start3. No incidental-stop marker reported by observer this run. Core6RAMblobs plus28Bmemstore/16Bheader saved, source epoch written.

Broker COMPLETED20ACK calls/9PFNActiveWriteComb pages, then bc12/15+separateg. Root192615000 requested/emitted/readback agrees. Parent1180B and2children fully captured. WaitVA2900000008 mapsPA192327008; DWORD6/reference6, SHA7aa8ca4a02506da9133d8f889678b76f716ce45d02e22fdb7b70a15e56a0eff8. Condition is satisfied at snapshot time; no proof CP reached/completed this instruction. Actual SQE093 independently supports opcode14 and a modular-difference comparison, equivalent for observed6/ref6; see native-wddm-review/SQE-CONTROL-093.md.

PrefixVA2900110000,768bytes/6slots*32DWORD; SHA9e7228fcf98a467da94916635e401222a38c8d933962b364432f428895ddabef. Every slot parses12packets; opcode2f count7 contains source-typed BIN_DATA/BIN_SIZE pairs and a third raw pair whose semantics are not established. No arbitrary resources followed. Six sizeDWORDs are not captured. No invalid PTE demonstrated in covered resources. Full independent analysis buffer-review/HANG6-MMU.md.

Memstore sevenDWORDs {b65,0,b64,0,1,0,1388}; header {4000,1388,1402,b66}. Shadow/cachedRPTR1388 points at high-addressDWORD29 inside parentIB packet1386:{3f,002f0000,29,127}, active ring134c..13b2. It is coarse fetch evidence only. SQE START_BIN explicitly sets NO_UPDATE until last-bin path; do not equate a frozen shadow with an executing-child PC or stalled CP. SoftwareWPTR1402/headerfenceb66 is queued work, not completedb66. Extra host samples are same CPU-stop sequential RAM captures, outside the broker three-source hash epoch.

Raw work/runs/hang6-20261118-* and -walk/, summary hang6-20261118-summary.json. Artifacts copied to work/runs/hang6-20261118-artifacts.json. Only unused test entrypoint changed after initial seal; original preserved in -artifacts-before-runner-refresh.json and independently documented in kd-initial-review/HANG6-RUNNER-REFRESH.json; all production/source/test-suite hashes remained unchanged.

## Shutdown and recovery

Initial endSSH timed out; wait-ssh reconfirmed samepeer, retry18:31:54 confirmed Start4/flush/noOverride and scheduled normal reboot. Windows instead raised a first-chance possible-deadlock in nt!ExpWaitForFastResource at18:33:56, resourceffffe701116b9490. Bounded .time/k12/one-specific-lock ACK saved, followed by only2marked-owner thread stacks: DWM threads waiting in dxgkrnl adapter core resource acquisition/allocation destruction and Win32k display-resource query. This is shutdown contention evidence, not a proven lock cycle or the original GPU root cause. No broad !stacks/locks sweep.

ACKs confirmed/no pending request; raw postcapture log saved. EmergencyKD.reboot consumed18:37:09 Boot1->2 after confirmed priorStart4flush. Android ELISH_SERIAL boot_completed1 confirmed18:37:56. This was an emergency reset, not clean shutdown. Current Android/p1x/autostartoff. Next typed size-resource observation and optional existing-driver CP snapshot route; no fix accepted yet.
