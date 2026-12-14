# Exact-p1x UBWC/cache/HBB audit

**The four startup UBWC/HBB encodings match the selected Android A650 path for the captured Windows tuple and archived platform description. No demonstrated HBB or missing A650 SP inversion bit justifies a patch.** This does not certify hardware readback, current DDR identity, every cache setting, surface descriptors, or the cause of afb. A separate adjacent GMEM-size/range policy difference is retained below rather than folded into an UBWC diagnosis.

Source-only audit; no device/KD/signing, code patch, power-policy experiment or frozen H7 artifact edit. REA tools and local rea launcher are absent; the installed reverse-engineer-anything workflow was consulted, but evidence here is ordinary local Capstone/pefile plus pinned sources, not REA Evidence. No configuration repair/package acquisition was undertaken in this offline scope.

Reproduce `python work/tasks/gmu-fwt1-20261117/kd-initial-review/audit_ubwc_p1x.py`. Exact disassembly/snapshot metadata are in ubwc-p1x-raw.txt; input hashes and derived tuple are in UBWC-P1X.json. Binary input is unsigned p1x SHA256 **9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce**. Android source is the existing Xiaomi elish KGSL checkout pinned at52a2f180865f8368828985d6384130acd093fa93; no source was fetched or modified.

## Actual selection and inputs

Fresh retained android-revision-20261118.json reports Adreno650v3. In this KGSL version the string suffix is patch+1, and archived chipid06050002 selects a650v2 ANY entry after the patch0-specific entry; that is the applicable A650 profile, not A640. The fresh record contains model/SoC revision but **no fresh DDR read**. Windows family71/model5002b2 are private software selectors, not direct silicon IDs or a proof of all A650 capabilities.

Five already saved H objects (HANG1/HANG5/HANG6/FWT4A/FWT3C; SHA256s in raw output) all contain:

| Field | Captured value | Bounded meaning |
|---|---:|---|
|H1138|5002b2|selected private model gate |
|H1198|71|selected private family |
|H149c|4010|low7 bits give HBB16; remaining packed fields are separate configuration |
|H1974|5|Windows mode path producing RGB565 predicate and AMSBC |
|H1154|100000|current object GMEM-size field, discussed separately |
|H1158 qword|0|current object GMEM-base field |

Constructor2aeea8..2aeee8 copies0x14 bytes from caller configuration+260 to H1498. Thus H149c comes from that configuration's+264; this is **not a DDR-type hardware read**. Source provenance beyond this caller field is not reconstructed here. In particular, packed4010 alone does not prove LPDDR5. Model-selection branch2b58dc..2b58e4 writes the model literal and mode field; the saved tuples confirm the selected result, without proving the tuple was immutable through every reset.

## Exact emitters and address translation

These names are established from pinned KGSL a6xx_reg.h word-register definitions and actual p1x base construction/store instructions, not a scan for matching16-bit constants. Here G is the GPU resource mapping loaded from[H]. KGSL word index multiplied by4 equals the observed Windows byte offset.

| Register | KGSL word index | Windows byte offset | Exact p1x store |
|---|---:|---:|---:|
|RB_NC_MODE_CNTL|8e08|23820|2b51ec, after G+23000 construction |
|TPL1_NC_MODE_CNTL|b604|2d810|2b5200, after G+2d000 construction |
|SP_NC_MODE_CNTL|ae02|2b808|2b5218, after G+2b000 construction |
|UCHE_MODE_CNTL|e01|3804|2b5228 |

At2b5090 the code reads H149c;2b50a8 reads H1974. Mode1 sets the legacy low mode bit; mode2 leaves it clear; modes3/4 select AMSBC; mode5 adds800 (RGB565 predicate) and AMSBC. W19/W20 start zero at2b4c14/18, so these flags are not stale register contents.

HBB calculation2b5110..2b5148 uses h=H149c&7f. For13..16, lower=h-13 and upper0. For out-of-range values it defaults lower0, except selected model5002b2 with h>16 uses an extended branch setting upper1 and a different lower calculation. That branch is **not selected by captured h=16**; it is not equivalent to KGSL's13..16 clamp and should not be generalized to this tablet.

Model literal2b5508 is5002b2. On equality2b5168 falls through:2b5178 sets W20=20. SP emission2b5208 combines that20 with mode/HBB. This is exactly the A650-family uavflagprd_inv2 encoding; the selected path does not retain the A640 zero value. Same model gate writes the five bicubic weights (0,3fe05ff4,3fa0ebee,3f5193ed,3f0243f0) via2b5188..2b51c8; these literals match KGSL's A650-family table. It also writes CP_APRIV6e, hang detect3ffff, and UCHE_CMDQ_CONFIG66906 at byte38f0 (XML worde3c). The last value is retained as a named literal: the reviewed KGSL startup does not provide a corresponding66906 write establishing its equivalence, harmlessness or faultiness.

There are earlier failure gates. In particular H1080.bit11 at2b4e04 selects GMU initializer2bc680; a false return logs e91 and exits through2b54c8 before UBWC stores. No condition limited only to initial H15c8.bit0 encloses the four stores once the successful common initialization path reaches2b5090. Static reachability plus captured fields establishes expected writes, **not actual MMIO acceptance or absence of subsequent overwrite**.

## Android comparison

KGSL adreno_a6xx.c138..153 starts HBB13, reads qcom,highest-bank-bit, clamps13..16, and overrides to15 only for adreno_is_a650 with of_fdt_get_ddrtype()==7. drivers/of/fdt.c153..171 reads that type specifically from `/memory/ddr_device_type`; qcom,ddr-type options elsewhere are not the selected DDR identity.

The archived `data/xe/elish-gpu/work/mdp6-audit-20261103/agent-cphy/elish.dts` declares `/memory/ddr_device_type=8` at line13, and its GPU node declares HBB10hex/MAL20hex/UBWC4 at38266..38268. Those are concrete archived artifact fields, not marketing. Their collection provenance is not independently re-established here and they are not a fresh bootloader or silicon read. They nevertheless supply a consistent conditional platform tuple: type8 does not activate the type7 override, so HBB remains16. A fresh authoritative platform read is still needed to remove the historical-evidence qualification.

KGSL's formulas at549..568 yield the following (all values hex; MAL32):

| Path / input | RB | TP | SP | UCHE |
|---|---:|---:|---:|---:|
|p1x captured h16/mode5/model5002b2|816|6|26|600000 |
|Android A650, archived HBB16/UBWC4/type8|816|6|26|600000 |
|Android A650 if actual type7, overridden HBB15/UBWC4|814|4|24|400000 |
|Android A640, same HBB16 but UBWC3 and no A650 inversion|16|6|6|600000 |

The A640 row deliberately holds HBB/MAL fixed to expose family/UBWC differences; it is not the working donor's measured runtime configuration. A640 has a configurable DT HBB/default13 and UBWC mode, not one universal four-word constant. KGSL MAL64 would set additional MAL bits; archived MAL32 and Windows emitted clear MAL bits agree. Windows private mode5 and KGSL UBWC4 are compared by output encoding, not assumed to be the same enum.

**Conditional mismatch only:** if this exact platform actually selects DDRtype7, Windows HBB16 would differ from the KGSL override15. The reviewed retained evidence instead has archived type8 and matching encodings. Neither switch to15 nor a new DDR assumption is justified from the current source evidence.

## Working-A640 donor

Donor nabu-qcdxkm8150.sys SHA256443fa8f33acbcd187102817935a9a9639dc45acd0bf694a0cff9ced701eae34d already contains this model-gated machinery. p1x2b5090..2b522b versus donor2b4f20..2b50bb has one byte-different instruction: the relocated logging BL at2b50f0/2b4f80; both decode to BL10920. Every other instruction byte in that19c-byte range is identical. Literal blocks p1x2b54f8..2b551f and donor2b5388..2b53af are also identical, including5002b2 and the A650 weights/66906.

This confirms the current A650-like mode/HBB/inversion emitter was not lost along the patch chain. A working A640 package containing the code does not establish which model/mode/HBB its A640 runtime selected, or that the same complete hardware policy is appropriate for A650.

## Adjacent concrete cache/GMEM difference and limits

The saved Windows H1154=100000 exposes a1MiB object size while KGSL selected a650v2 profile declares SZ_1M+SZ_128K=120000. H1158 is zero. At2b5384 onward Windows unconditionally forms UCHE GMEM MIN/MAX from those fields on this successful common path;2b539c/53ac write MIN low/high, and following stores write the masked max. Android adreno.c840..842 skips assigning uche_gmem_base for A650-family, and adreno_a6xx.c456..465 writes ranges only if it is nonzero.

This is a real **software policy/source-field difference**, separate from the four matching UBWC words. It does not prove hardware advertises the wrong size, that1MiB is unsafe, that range registers should be cleared, or that the current draw exercises the excluded128KiB. Intentional exposed-size policy, internal addressing and hardware register mask semantics require separate proof. No GMEM expansion/range patch is proposed here.

The bounded audit did not establish all later register writes, surface-layout metadata, GMEM allocation use, physical DDR routing/density, or current hardware readback. Old STEP0_REPORT.md statements equating HBB16 with LPDDR5 and predicting only visual corruption/no hang are not adopted as proof. Existing ForceActive/preemption/IFPC experiments failing to remove the primary afb do not add a reason to repeat power patches. The concrete next source question, if pursuing this branch, is the1MiB exposed-size/range contract; for HBB the missing discriminator is authoritative current platform DDR/property data, not another guessed register write.
