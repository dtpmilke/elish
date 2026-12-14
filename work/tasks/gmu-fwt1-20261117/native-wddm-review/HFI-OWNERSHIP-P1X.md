# HFI/log host-buffer ownership — exact p1x

**All four proposed HFI/log capture spans fit explicit current-p1x source allocations.** Q is a0x5b0-byte owned pool object. Header and three queue data regions are slices of one0x30b8-byte shared allocation. S=Q120 points to a module.data profile table, not a second heap object. The GMU log has its own0x4000-byte shared allocation. This establishes sizes/owners and teardown paths; current pointers/readability/epoch remain mandatory runtime gates.

No target/KD/device/producer/firmware changes. Exact input unsigned p1x SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`. All offsets/sizes in this report are hexadecimal unless stated otherwise. Reproduction: `audit_hfi_ownership_p1x.py`; raw: `hfi-ownership-p1x-raw.txt`.

## 1. Q and the inline Q+120 object window

Initializer2be180 loads Q fromH1580. On its new-object path:

-2be374 sets allocation size**5b0**;2be378 pool type200;2be37c calls9c20;2be384 stores returned pointer intoH1580.
-2be3d0 tests H1080.bit12.2be3dc..2be400 selects **S=module+1bc010 when set, otherwise module+1bbf90**, then stores S atQ120. It also stores Q version2/1 atQ0.
- Therefore the proposed inline capture `[Q+120,Q+220)` of100bytes is inside Q's `[Q,Q+5b0)` allocation. **It is not `[S,S+100)`**. The first qword of that inline capture contains S; later bytes are Q fields, not adjacent static-profile records.

Normal teardown2bd2cc..2bd2e0 loadsH1580, calls pool-free import14a528 and setsH1580=0. New-object failure cleanup2be718..2be728 likewise frees Q and nullsH1580. A cached historical Q is not usable after either path.

## 2. Static profile S and contiguous queue data

Both module.data profiles have exactly3nonzero records of stride20, followed by a size-zero sentinel:

| Profile RVA | Record indices | Types | DWORD capacity per record |
|---|---|---|---|
|1bbf90|0,1,2|0,4,5|400,400,400 |
|1bc010|0,1,2|0,1,2|400,400,400 |

The sizeDWORD is record+8.2be40c..2be440 walks records, verifies record.index equals loop index, accumulates count atQ128 and adds each size*4 to an initial28-byte overhead.2be468..2be470 adds count*30 and stores final requested byte size atQ+c0:

```
Q128 count = 3
Q+c0 requested size = 28 + 3*1000 + 3*30 = 30b8
```

S lies in the loaded module's writable.data; validate equality to one of these exact current-module RVAs, **not arbitrary canonical RAM**. The current initializer writes the per-queue offset atS_record+10 and CPU data pointer atS_record+18 (2be54c/2be554), so these fields are mutable and must be read for the current epoch. Do not assume old saved S+18 data remains live after free/reinit.

## 3. Shared allocation/header/data derivation

The shared descriptor starts atQ+c0.2be44c takes domain handleH1568 (`GmuInternal`),2be454 sets descriptor.entry-array pointerQ+d8=Q+e8,2be448 sets entry flags3,2be458 sets one domain entry,2be464 sets alignmentc.2be474..2be48c invokes **H228 with descriptorQ+c0**.2be4a0 checks returned CPU aliasA=`qword(Q+c8)`.

After successful allocation:

-2be510 loadsA;2be520 storesA atQ108.
-2be51c/2be528 sets **Q118=A+18**, the header base.
- Each header is30bytes; three headers occupy `[A+18,A+a8)`.
-2be52c..2be534 aligns the data start: `((18+3*30)&fffffff0)+10 = b0`.
-2be53c..2be564 assigns S[0].data=A+b0, S[1].data=A+10b0, S[2].data=A+20b0; each queue occupies1000bytes. The combined data region is `[A+b0,A+30b0)`.

Thus the requested captures are source-bounded:

| Capture | Exact pointer | Length | Exclusive end within owner |
|---|---|---|---|
|hfi-q118|Q118=A+18|90|A+a8 ≤ A+30b8 |
|hfi-q120obj|Q+120|100|Q+220 ≤ Q+5b0 |
|hfi-qdata|S[0]+18=A+b0|3000|A+30b0 ≤ A+30b8 |
|gmu-log|H1a48|4000|separate4000 allocation below |

Both profiles produce the same layout and queue size. The script independently derives count/total/header/data bounds from the actual static records and asserts these exact values. There is8bytes of unused requested extent after the data end; no tail access is proposed.

## 4. Backing ownership and free — not just vvalid

Existing exact-p1x `buffer-review/EXPLICIT-STORAGE-SCOUT.md` proves the callback chain for H228/H230 using captured module-relative pointers. Current HANG4 saved H agrees: H228=module26a170 and H230=module26a220. These wrappers validate context and route to279358/2796f0. The HFI initializer and GMU-log initializer use this **same allocator ABI** with their own descriptors.

The established allocator flow uses descriptor.size/alignment, domain allocator2aadf8→vtable+70, page backing2ab318 (MmAllocatePagesForMdlEx), domain mapvtable+98, and CPU alias2ab918 (MmMapLockedPagesSpecifyCache, CacheType2/MmWriteCombined).2794f4 writes the CPU alias into descriptor+8. The retained backing/ownership object is descriptor+20: **Q+e0 for HFI**, **H1a60 for log**. The CPU pointers are shared RAM aliases, not GFX/GMU MMIO windows.

Explicit normal HFI free path is **2bed18**, called by2bd27c before the Q pool free2bd2dc:

-2bed2c loadsQ fromH1580;2bed38 takes CPUVAQ+c8 and removes diagnostic registration through2b3f78.
-2bed40 loadsH230;2bed58 passes descriptorQ+c0;2bed5c invokes free.
- The same descriptor is passed on new-object failure at2be70c..2be710.
-2796f0 frees its retained ownership object: flags drive2ab740 (unmap/free backing) and2ab1e8 (domain VA release);279778 clears each entry GMU VA;2797a8/2797ac clear descriptor CPU alias and owned-object pointer. S_record.data pointers and Q118 are **not demonstrated as cleared by this free**, so their nonnull value alone does not prove lifetime.
- Q pool free is separate/later, described above. A live-looking Q object can therefore outlive its shared data mapping.

This distinction matters for capture: source size proof plus readable stale S+18 is not enough to declare a current HFI allocation. Verify current descriptorCPUVA/owner and the exact alias relationships as well.

## 5. GMU log is independently bounded

Current2bc520 initializer programs descriptorH1a40:

-2bc574/2bc57c writes size4000; alignmentc atH1a44; one domain entry atH1a50; entry arrayH1a68; H1568 domain; flags3; H1a60 retained owner; H1a78 GMU VA.
-2bc580..2bc59c invokesH228 with descriptorH1a40; CPU alias isH1a48. Its source-requested extent is4000, independent of the HFI allocation.
- Normal free2bd1f4..2bd220 removes diagnostic registration and callsH230 with the same descriptorH1a40, which clears alias/owner through the shared free path.

Saved HANG4 H has size4000, nonzero CPU alias and nonzero ownerH1a60, GMU VA60001000. Those are historical metadata, not a reusable pointer or a current log snapshot. No DTCM register mapping or GMU MMIO access is needed for the proposed host-log capture.

## 6. Runtime validity contract for a future optional producer

Do not change the accepted first-HANG ownership/site/BootId checks. After validatingH, apply parent-before-child readability guards and preserve optional-unavailable results. Add source-shape expectations where choosing to claim source-proven ownership:

1. Q is currentH1580, nonzero/canonical/aligned, readable through at leastQ+220; Q allocation bound5b0 is the source fact. Q0 is the expected version; S=Q120 matches the exact module.data profile selected by H1080.bit12; Q128=3.
2. Before dereferencing S+18, validate the bounded static-profile record and preserve all3size/index/offset relations. Each size must400DWORDs. Validate CPU aliasA=Q+c8, requestedsizeQ+c0=30b8 and **retained ownerQ+e0 nonzero**. Do not chase the owner pointer as a new capture target.
3. Require Q118=A+18, S[0].data=A+b0, S[1].data=A+10b0, S[2].data=A+20b0; each pointer must independently cover its requested span. These relationships exclude arbitrary/stale independent pointers even when individually readable.
4. Log requiresH1a40=4000, nonzeroH1a48 and retained ownerH1a60, and full4000readability. HFI and log are independent optional components: failure must not erase accepted core/IB evidence or trigger fallback MMIO.
5. Current first-HANG receiver does not by itself prove no earlier startup reset/cleanup occurred. Preserve H15c8 and allocator metadata; do not infer ownership from an undocumented single state flag. A partially executing teardown can be sampled; invalid/mismatched/unmapped components remain unavailable. Parent's existing no-teardown/site/epoch discipline is still required.
6. Firmware continues to update queue headers/data/log during CPU break. These are bounded sequential RAM observations, not an atomic transaction or an IRQ/heartbeat proof. Repeating shape/epoch validation around capture may reveal movement; no cache flush, helper invocation, driver change or new MMIO is proposed.

The original four spans remain0x7190extra bytes. Allocation proof does not authorize a larger Q/S/request-list dump. In particular, keep the100-byte q120obj capture inline underQ; do not reinterpret it as100bytes from staticS.
