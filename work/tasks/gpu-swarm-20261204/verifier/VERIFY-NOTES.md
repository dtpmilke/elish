# Verifier notes (interim; SYNTHESIS.md comes after cp-ring)

## smmu-cache REPORT.md — PASS (no sev 1-2)
Checked with verify_smmu_cache.py against p2j (sha b6ed5d8c…f93), qcsmmu8250.xblfix (stock) and -hupcf:
- 0x00a784 (file 0x9b84): stock 08791712 / hupcf 08011832 `orr w8,w8,#0x100` — OK. CFIE/CFRE/AFFD/M bits at 0x00a7c8..0x00a810 — OK.
- 0 DC/IC/SYS instrs in qcsmmu exec sections — OK. KeFlushIoBuffers(1,1) at 0x013a9c..0x013ab0 — OK. 'EnablePtCaching' @0x040ab0 — OK.
- TCR IRGN/ORGN clear at 0x01780c, MAIR0 0xe4/0x47/0x44 at 0x021188, MAIR1 0x4f/0xf4/0xff.. — OK. CBA2R VA64 orr #1 at 0x02356c — OK.
- p2j registry: 0x26e3d0 -> bl 0x270058, w5=3; [ctx+0x18] first, tbz w19,#31 return at 0x2701b8; fallback [ctx+0x10] — OK. Strings at 0x3428b8/0x342b38/0x342838/0x343950/0x343b30/0x343a70/0x3426a0("") — OK.
- EnableSysCacheForGpuhtw 0x2ac870 x1=0x3426a0 (""), bit 0x400 of [x21+0x7c]; FlushTLBOnEverySubmit 0x2af198 x1=0x3426a0, bit 0x100 — OK.
- GmemSize from DSDT PROPERTIES (strncmp 0x1312f0) -> [x20+0x1154]; DSDT line 67828 = 0x00100000 — OK.
- MmCached sites 0x287a48/0x287ac0, 0x291f8c/0x292004, 0x2a4884, 0x2da0f8/0x2da450 — all w2/w4=1 — OK. MdlFlags&5 gate 0x2da0c8..0x2da0e0 and 0x2da424..0x2da438 — OK.
- LLCC flags 0x2634d4..0x26352c ([x23+0x1290]/[x23+0x1938] -> 0x80/0x100 into [x20+0x124]) — OK.
- sev3: engine stride 0x6a8 / base 0x628 is inferred (loop base x20=adapter+0x628 confirmed at 0x26194c; stride not directly seen). [x13+4] being DXGK_ALLOCATIONINFO.Flags is inference.
- sev3 nuance: when MdlFlags&5 != 0, existing system VA is reused (its cache type was set by whoever mapped it) — p2k-renderkm only affects MDLs not yet mapped.

## etl-forensics REPORT.md — PASS (no sev 1-2)
Independent parse (verify_etl_forensics.py + inline), schema from TDH (175_v1: hContext,hQueuePacketContext,PacketType,uliSubmissionId,...):
- lost=0 in all 7 ETLs. 540 counts 1/0/1/1/1/3/0 — OK.
- Node0 switches ok: 331/1503/64/39/11/119(report 117)/4; each captured hang = switch: 4855(seq24), 2954(seq1), 4026(seq1), 549303(seq62), 550838(seq26), 552261(seq73) — OK.
- 309/310 in 50ms pre-submit: 40/20, 63/33, 49/11, 67/48, 58/49, 53/36 — exact match.
- 540->first 177: 2145.96 / 212.79 / 1090.82 / 272.25 / 267.62 / 259.57ms; kernel 467(reason 7) then UM 467(reason 6); 182 DeviceState=3 for 1520/10248/6136/1652 — OK.
- 548 Status=0xc0000099 confirmed raw; report's name "STATUS_FILE_LOCK_CONFLICT" is wrong label (that is 0xC0000054) — sev3 cosmetic.
- sev3: explorer_ab_driven succeeded switches 119 by my count vs 117 (unknown-ctx inference difference).
- Caveat: node-0 attribution for desktop_manual/ab_driven relies on "unknown ctx & PacketType==0" inference (no DCStart rundown for those ctxs).
