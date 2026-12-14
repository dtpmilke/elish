# SCOUT gpu-mmu-geometry 2026-11-13 (offline, read-only). RVA = VA - 0x140000000

Files: qcdx p1h unsigned sha1 3efc8dc92e7e0918d9d78a54852cf943b559930d; signed cd39bb9415ccad9a3c6b1b0f4606404f97870905.
p1h.disasm.txt was produced from SIGNED. Check (python -I + pefile): all 10 sections (DxKmdAto, .text, .rdata, .data, .pdata, PAGE, PAGEDATA, INIT, .rsrc, .reloc)
are byte-identical in unsigned and signed (only the signature tail differs, +2304 bytes) => RVAs are the same.
DSDT: data/xe/elish-acpi/elish-DSDT.dsl sha1 f495dcd1d21a7c80b38e331225cd7440ad836848 (lines 68249-68260, 89677, 89689, 89707, 89719).
MS struct layouts are taken from MS docs (raw.githubusercontent MicrosoftDocs/windows-driver-docs-ddi), no local d3dkmddi.h.
A = qcdx adapter (x21/x20 in code); A+0 = copy of DXGKRNL_INTERFACE (A+8 = DeviceHandle), see Q2.

## Q1. What qcdx declares to Windows (DXGK_GPUMMUCAPS)
- [fact] QueryAdapterInfo: RVA 0x295c60, switch on [x22]=Type (<=0x1d), offset table RVA 0x29782c (base RVA 0x296c3c). Type numbers checked against the MS enum:
  1 DRIVERCAPS -> RVA 0x296428 (out >= 0x248); 13 GPUMMUCAPS -> RVA 0x2967d0; 14 PAGETABLELEVELDESC -> RVA 0x296854;
  types 2,3,4,8,12,18,21,22,28 -> RVA 0x2977ec (unsupported; 22 = HARDWARERESERVEDRANGES, 12 = SEGMENTMEMORYSTATE).
  The DRIVERCAPS branch (0x296428-0x296750) has NO VA-bit/level fields; 0x296550-0x2966e4 is caps/scheduling only (+0x4c=8, WDDMVersion +0x150).
- [fact] GPUMMUCAPS (out>=0x18; field order per docs: Flags, PageTableUpdateMode, VirtualAddressBitCount, LeafPageTableSizeFor64KPagesInBytes, PageTableLevelCount, LegacyBehaviors), RVA 0x2967d0-0x296850:
  +0x00 Flags = 0x7 | ([A+0x4230]&1)<<4. [A+0x4230] = DSDT SupportsCacheCoherency=1 (reader RVA 0x26180c, DSDT line 89719) => Flags=0x17:
        bit0 ReadOnly, bit1 NoExecute, bit2 ZeroInPte, bit4 CacheCoherent (bit order per docs; bit4 <- SupportsCacheCoherency supports it).
        NOT set: LargePage, DualPte, ExplicitPageTableInvalidation, PageTableUpdateRequireAddressSpaceIdle, SysMem64KB, InvalidTlbEntriesNotCached.
  +0x04 PageTableUpdateMode = 0
  +0x08 VirtualAddressBitCount = 9*N + 12  (RVA 0x296838-0x29683c)
  +0x0c LeafPageTableSizeFor64KPagesInBytes = 0x1000
  +0x10 PageTableLevelCount = N = u32 [[A+0x4150]+0x30]  (ctx of the PerProcess PT; RVA 0x296828-0x296830)
  +0x14 bit0 (LegacyBehaviors.SourcePageTableVaInTransfer) = 0
- [fact] PAGETABLELEVELDESC (out>=0x14, input>=4 bytes, level index [x22+8] is NOT read): ALL levels identical: PageTableIndexBitCount=9,
  PageTableSegmentId = PagingProcessPageTableSegmentId = [A+0x4704]+1, PageTableSizeInBytes=0x1000, PageTableAlignmentInBytes=0 (RVA 0x296854-0x2968d0).
- [fact] N is stored at RVA 0x266744 (bl 0x3d78; str w0,[ctx+0x30]) in VCM CreateContext (vtable 0x14014bfe8, slot +0x30 -> RVA 0x266580).
  RVA 0x3d78(start, end_incl, flag0): hb = top set bit of end; T=63-hb; T 16..24 -> 4 levels, 25..33 -> 3, 34..39 -> 2; hb>47 error. (flag!=0: "TTBR1-like" branch: start must be a top-aligned run of ones.)
- [fact, derived from code] Default PerProcess range for UseLowPT=1, GPU64b=1: [0x400000, 0x80_0000_0000) => end hb=38 => N=3 => VirtualAddressBitCount=39. Matches observation (3 levels, only root[0]).
  For UseLowPT=0: PerProcess [2^39, 2^40) => hb=39 => N=4 => 48 bits.
  [not verified] live values of [A+0x4118],[A+0x4120],[ctx+0x30]; the origin of the initial descriptor base/size before defaults is not traced (RVA 0x2aa698 overwrites with defaults when sums >= max VA).
- No ReservedVA as a QAI type (22 unsupported); reservation is done in CreateProcess, see Q2.

## Q3. UseLowPTForGfxPerProcess / GPU64bAddrEnabled / PAGETABLEUSAGE
- [fact] "UseLowPTForGfxPerProcess" (string RVA 0x342de0): reader RVA 0x293930-0x293960 -> [A+0x4140] = (val != 0), 0 if absent. DSDT 89677: One.
  "GPU64bAddrEnabled" (RVA 0x342e40): reader RVA 0x293a08-0x293a30 -> [A+0x60c]; DSDT 89689: One.
  CORRECTION to SCOUT2: [A+0x422c] = "SupportsSecureInAperture" (RVA 0x2617e4, string 0x3427a0), NOT UseLowPT.
- [fact] Consumers of [A+0x4140]: RVA 0x2aa420-0x2aa440 (function 0x2aa240: default VA layout) and RVA 0x26c26c-0x26c280 (VA->PT router, function 0x26c1f0). No others (grep of #0x4140).
- [fact] Layout (0x2aa240 -> A+0x4108 Global.base, +0x4110 Global.size, +0x4118 PerProc.base, +0x4120 PerProc.size, +0x4128 Secure.base, +0x4130 Secure.size, +0x4138 ?, max VA):
  UseLowPT=1, GPU64b=1: Global [0x80_0000_0000, +0x8_0000_0000); PerProc [0x40_0000, +0x7f_ffc0_0000) = [4MB, 2^39); Secure [0x88_0000_0000, +0xc000_0000); A+0x4138=0x2_0000_0000; max VA 2^48.
  UseLowPT=0, GPU64b=1: Global [0x40_0000, +0x7_ffc0_0000) = [4MB, 32GB); PerProc [2^39, +2^39); Secure [0x8_0000_0000, +0xc000_0000).
  (GPU64b=0: 32-bit variant, max VA 4GB, constants 0x8000_0000/0x6000_0000/0xe000_0000 at RVA 0x2aa450-0x2aa528.)
  Router 0x26c1f0: UseLowPT=1: VA >= [A+0x4108] -> Global PT [A+0x4148], else PerProcess PT [A+0x4150]; UseLowPT=0: VA < Global.end -> Global, else PerProcess (RVA 0x26c2a0-0x26c2b4).
  I.e. UseLowPT=1 MOVES the Global PT ABOVE the per-process range (into the bit-39 area); it does not copy globals into the per-process root. No code copying global entries into a per-process root was found.
- [fact] PAGETABLEUSAGE: parser RVA 0x25f500 (string xref RVA 0x25f79c); entry = 0x54 bytes {name[0x20], count@+0x20, A[6]@+0x24, B[6]@+0x3c}: Global(0,0x03030000), PerProcess(0,0x03030000), Secure(1,0x030A0000), Gmu(3,0x03030008).
  Names matched at 0x29b178 (GraphicsGlobalPT->[A+0x4148], PerProcess->[A+0x4150], Secure->[A+0x4178]) and 0x2aa5xx. [not established] what of A/B reaches 0x2aa7e0 / qcsmmu (CB index or mask).

## Q2. Global buffers and the "root"
- [fact] qcdx has its OWN PT objects (ctx 0x7b0 bytes, created by VCM CreateContext RVA 0x266580): Global [A+0x4148], PerProcess [A+0x4150], Secure [A+0x4178], also [A+0x4160]. The PT root lives not in qcdx but in a qcsmmu domain: ctx[+0x50] = handle returned by
  IOMMU interface method +0x50 (call RVA 0x266614-0x266630: (base, size, flags)). Level count by 0x3d78: Global (end 0x88_0000_0000, hb=39) => 4 levels, PerProcess => 3 levels.
- [fact] Ring: HW init RVA 0x2b5ec0-0x2b5ed0 calls [H+0x88]([H+0x80], &[H+0x12d0] (u64 out), size 0x10000, flags 0xc); the value goes to CP_RB_BASE (MMIO +0x2000/+0x2004) at RVA 0x2b4138-0x2b4150.
  0x80_00008000 = Global.base + 0x8000 (arithmetic). The same H+0x12d0/4 is also copied from a saved block [req+0x168/0x16c] at RVA 0xa3e0.
  [not established] what [H+0x88] is (HAL OS-callback table) and where it maps: not traced to MapVa (0x2ab9c0). Direct DxgkCbMapGpuVirtualAddress calls from this chain not found.
- [fact] The per-process root for CP comes only from SetRootPageTable -> 0x2ad8b0 -> [C+0x28] (SCOUT gpu-smmu-scout). qcdx does NOT program TTBR1/TCR/TTBCR: the words TTBR1/ttbcr occur only in the VcmGetSecureFaultInfo fatal dump strings (.text file offsets 0x13b-0x13c).
- [fact] VA reservation: CreateProcess RVA 0x2a0300 (identified by DXGKARG_CREATEPROCESS layout: ProcessName copy from [x22+0x28/0x30], hKmdProcess stored at [x22+8]) calls [A+0x118](DeviceHandle=[A+8], &args) in a loop
  (RVA 0x2a0524-0x2a0560). By the member order of the MS DXGKRNL_INTERFACE doc, slot 0x118 = DxgkCbReserveGpuVirtualAddressRange; args (hDxgkProcess, SizeInBytes, Alignment, BaseAddress@+0x20) match DXGKARGCB_RESERVEGPUVIRTUALADDRESSRANGE.
  Reserved (RVA 0x2aab40): reserved region of the low PT, reserved region of the high PT and the "hole" between them (if low.end < high.base). PT reserved region: [end, 2^(9N+12)) for the non-TTBR1 variant (RVA 0x2667a8-0x266860).
- [hypothesis] CP ring/fence VAs (bit 39) live in the Global PT, which has its own root in a qcsmmu domain; after CP_SMMU_TABLE_UPDATE TTBR0 = the 3-level Windows per-process root, where 0x80_xxxxxxxx is neither indexable (39 bits) nor present.
  Consistent with E1be (RPTR stops at 0x36+0x22 = CP prefetch). CB TCR (T0SZ) was NOT read => unproven.

## Q4. kgsl (data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm, drivers/iommu)
- [fact] kgsl_iommu.h:14-16: GLOBAL_MEM_SIZE 20MB; BASE32 0xf8000000, BASE64 0xfc000000 (both below 4GB). :32-33 VA_BASE64 0x5_0000_0000..0x6_0000_0000; :40-41 SVM_BASE64 0x7_0000_0000..0x8_0000_0000; comment :35-39 "only 36 bit supported, CPU has 39".
- [fact] Global IS mapped into EVERY per-process pt: kgsl_iommu.c:1379 (_init_per_process_pt) -> kgsl_iommu_map_globals (:129-146, loop over global_pt_entries -> kgsl_mmu_map); also :1688 for defaultpagetable. Global allocator :210-254 (bitmap inside 20MB from BASE).
- [fact] One TTBR0: kgsl_iommu.c:1240,1365 DOMAIN_ATTR_TTBR0; adreno_iommu.c:252-280 CP_SMMU_TABLE_UPDATE count=4 (ttbr0 lo/hi, contextidr, cb_num). TTBR1 unused: io-pgtable-arm.c:1195-1198 T0SZ=64-ias and EPD1 "Disable speculative walks through TTBR1"; arm-smmu.c:2246 TTBCR2.SEP=UPSTREAM.
- [fact] ias: arm-smmu.c:2537 ias=smmu->va_size (ID2.UBS, :5393); :2541 with DT option "qcom,use-3-lvl-tables" (:448) ias=min(ias,39); :2607,2659 aperture_end=(1<<ias)-1. kgsl_iommu.c:2661 DT features "qcom,global_pt","qcom,force-32bit".
  [not found] a kgsl_smmu DT node with use-3-lvl-tables for kona/sm8250 in the local tree (no kona.dtsi; kona-mtp.dtsi has no smmu), so the concrete ias for SM8250 is not confirmed locally.
- [fact] adreno.c:1443 a6xx => KGSL_MMU_SMMU_APERTURE; kgsl_iommu.c:1212-1226 SCM CP_SMMU_APERTURE (0x1B) only in _init_global_pt when per-process.
- GMU: separate iommu domains gmu_user/gmu_kernel (kgsl_gmu.c:63-64, 291-327).

## Not verified
- live values [A+0x4108..0x4138], [ctx+0x30], CB0 TCR/TTBR (T0SZ); CB index/flags from PAGETABLEUSAGE;
- identity and implementation of [H+0x88] (ring allocation) and the Global PT mapping path; qcsmmu interface methods (+0x50).
