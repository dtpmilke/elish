# HANG5 — actual two-child capture completed

2026-11-18. Same signed p1x SHA1 1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931 / temporary e3a1ea06 / Windows26100.4349 / USBoff / DisableExternal4. Independent HANG5 integration ACCEPT and29offline/mock tests root rerun PASS. Only capture coverage changed; no driver/firmware/OS/feature change.

Service boot17:52:21 strict p1x/Valid/Stopped/Start4/noOverride/noarmed/Guard0 passed. Arm18:01:09 BCDverified/Start3flush, Android then temporaryboot18:02:07. Preset30accepted/0rejected, initialg18:02:34 Boot1/Cursor95:256649. One disabled-FST breakpoint race was verified and automatically resumed (RESUMED_DISABLED_FST_RACE Count1); unlike HANG4, this was not entirely incidental-stop-free. Do not hide this timing limitation.

First direct HANG capture18:07:38: executingb53/completedb52, IRQ800000, Hffffbf0733bde000, timeoutcounter4/startcounter3. Requested/emitted/readback root17b620000. Sourceepoch and6RAMblobs saved. Broker completed14ACK calls/6PFN-gated pages; parent295DWORD/108PM4 packets, two direct children captured fully. Observer cleared12/15 then separateg18:07:53. No pending transport.

| Child | VA | Bytes / packets | SHA256 |
|---|---|---|---|
|01|2900200000|1828 /152|37a2587f64aa6ac808eacc1c2ca34cc1b9a31250019e95daf0d3ffaa71cb93a9|
|02|29002c0000|2852 /127|fb177b9884d67f4e4792d9e956b6941c52bf6e5a099dcdd4575ec4c95b46385c|

Independent initial audit matches source/transport/PFN/cache/page/PTE/childJSON/SHA proofs. Both child PM4 streams have valid parity and bounds, markers DX11ASYN/DX11VPRE. No explicit opcode3f deeper calls. This is syntactic/coverage evidence, not successful GPU execution. Remaining children, prefix buffers and referenced resources remain uncaptured.

Typed shader/object/state/texture/vertex references are now available. Child01 also ends with event writes and CP_WAIT_MEM_GTE at a nonzero memory address/ref6; no wait-target value was captured. Future evidence should resolve that target and parent CP_START_BIN prefixes, plus RAM-only CP ring-read-pointer if source-proven; do not infer an invalid PTE from missing table coverage. Detailed report buffer-review/HANG5-MMU.md pending at initial result write.

Raw work/runs/hang5-20261118-* and work/runs/hang5-20261118-walk/. Hash summary hang5-20261118-summary.json. Initial end SSH timed out; wait-ssh reconfirmed sameIP/host, retry end18:09:28 confirmed Start4/flush/noOverride and normal shutdown. Android ELISH_SERIAL boot_completed1 confirmed18:10:46, KDno_debuggeeBoot2. No emergency reset. Current Android/p1x/autostartoff, no live debugrun. No working-GPU fix claimed.
