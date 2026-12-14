# Existing driver CP-register snapshot route, exact p1x

## Result

**A concrete existing driver route exists.** RVA `1fc60` reads CP ring and IB1/IB2 state through the driver's register-map helpers and saves the results into caller-owned RAM. Its caller `19018` provides a zeroed 0x38-byte stack object; at **RVA `190a4`, immediately after the virtual call returns, `[SP+78, SP+b0)` contains that state**. This is a substantially more precise future observer candidate than the RAM RPTR shadow. Reading that saved state requires no additional MMIO access or invocation of a driver helper.

**This is not proof that the route runs between the first IRQ HANG and ResetEngine in the current workload.** It is reached through a debug collector and can be skipped by existing predicates. The IRQ `1b798` logger itself does not populate it. A future observer must verify natural invocation, same H/epoch, callback binding, and actual reset ordering; if it never runs, the current HANG RAM bundle has no proved equivalent IB1/IB2 snapshot. No target operation or runtime-script change was performed for this scout.

## Exact artifact and reproducibility

Binary `work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys`, SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`. All addresses below are RVAs in this binary, not offsets inherited from earlier builds. `audit_driver_snapshot_p1x.py` uses existing local Python pefile/Capstone to inspect it; this is ordinary offline tooling output, not REA retained Evidence. Connected REA tools were not available; no configuration repair or tool installation was attempted.

Run the script without arguments for the bounded proof ranges and identities; output is `driver-snapshot-p1x-raw.txt`. The `xref`, `addr`, `vcall`, `field`, `imm`, and explicit `RVA:length` modes retain the exploratory scout output in the neighboring `driver-snapshot-*.txt` files. These searches produce candidates; only the explicit dataflow below is interpreted as register evidence.

The register identities use the pinned local A6xx XML, SHA256 `0d26b3d8fb18241dc7c4853c2412b26274f9231d6d919c8c2ea69be22fde79d0`, at `work/scout/refs-a650-20261109/envytools-master/registers/adreno/a6xx.xml`: lines967–973 cover RB base/control/pointers, lines1053–1058 the six IB registers. This report does not substitute A8xx numbering or AFUC control-register numbering.

## Ownership and actual read implementation

Let `D=poi(H+13b8)`. At `2b61b0..2b61c8` the driver allocates **0x140 bytes**, pool type200, and keeps the returned D in x19. It installs primary vtable `14c270` at D+0 (`2b61d4..2b6218`), assigns `D+20=H+10` (the existing register-map object), and stores D into H+13b8 at `2b62d4`. `D+9c` is initially cleared by the 64-bit zero store at D+98. The normal teardown at `2b6560..2b6588` invokes vtable+10 with free flag1 and nulls H+13b8. Non-null D alone is consequently not a live ownership/freshness proof; future capture guards should bind it to the same current H and exact vtable.

Vtable `14c270+18=14c288` contains `1fc60`. That function accepts D in x0 and snapshot destination in x1, preserves the destination in x4, and returns zero only on its null-destination branch. It does not itself prove power safety or perform a checked snapshot transaction.

`1fc60` obtains the register-map object from D+20 before every read. Helper `18ca0` selects a mapped range using its range count at +e0, records with stride18 and lengths at record+10, and GPU register-start numbers at +c0+4*i. It then executes one ordinary 32-bit mapped read and stores the value to x2. `1fb70` performs the corresponding 64-bit read, using either an aligned 64-bit load or two 32-bit loads. The fallback index8 path when no matching range exists means these helpers are **not** independently safe arbitrary-register APIs. Their existing use is evidence of the driver's read path; no new call to them is proposed.

## Snapshot layout

| Destination offset | Width | Register / meaning | Exact callsite |
|---:|---:|---|---:|
| `00` | 8 | CP_RB_BASE / HI, registers800/801 | `1fca8` |
| `08` | 4 | CP_RB_WPTR,807 | `1fcf8` |
| `0c` | 4 | CP_RB_RPTR,806 | `1fce8` |
| `10` | 4 | Derived ring capacity DWORDs, `2 << (RB_CNTL & 3f)` | `1fd1c..1fd30` |
| `14` | 4 | CP_RB_CNTL,802 | `1fcd8` |
| `18` | 8 | CP_IB1_BASE / HI,928/929 | `1fcb8` |
| `20` | 4 | CP_IB1_REM_SIZE,92a | `1fd08` |
| `24` | 4 | Padding, not written by1fc60 | caller zeroes |
| `28` | 8 | CP_IB2_BASE / HI,92b/92c | `1fcc8` |
| `30` | 4 | CP_IB2_REM_SIZE,92d | `1fd18` |
| `34` | 4 | Padding, not written by1fc60 | caller zeroes |

For known RB sizefield13decimal, capacity is4000DWORDs. The two 64-bit IB bases and remaining DWORD counts are actual register reads, unlike software WPTR metadata or the RPTR shadow. They still are sequential observations: CPU breakpoints do not freeze CP/firmware. A base/rem pair is useful evidence for identifying a current nested IB, but this audit does not prove an exact current instruction address or a universally valid `base+executed*4` formula.

## Known caller and bounded RAM capture point

`19018` allocates its stack frame and zeroes all **0x38 bytes at SP+78** (`1903c..1905c`). It keeps D in x25 (`19050`), loads vtable+18 at `19088`, passes x1=SP+78 at `19098`, and invokes the method at `190a0`. At **190a4** it has returned from all the reads; the next instruction is `mov w23,1`, bytes `37008052` (little-endian DWORD `0x52800037`). The stack object remains owned by the current frame and is copied without a new hardware read. The earlier `38008052` transcription was incorrect; the retained exact-p1x raw disassembly has `37008052`.

At `190b0..190f0`, when the caller's output buffer has at least40hexbytes, the code emits header `{u16 abcd, u16 0b01, u32 40}` followed by the complete38hexbyte state. The copy reaches output+3f. This gives an alternative recognizable RAM record if a separately bounded collector output is captured later; blindly scanning arbitrary RAM for magic is not a justified capture design.

Future observer design, requiring separate runtime review/authorization by the sole KD owner:

- Stop **only after naturally reached 190a0 returns**, at190a4. Do not invoke19018/1fc60 manually.
- Verify exact binary/adjacent instruction, current boot and accepted H; `x25==poi(H+13b8)`, D vtable==module+14c270, and D+20==H+10. Require the whole D allocation and `[SP+78,SP+b0)` readable; the source owns those spans.
- Capture exactly38hexbytes from SP+78. Binding and reset-order metadata should accompany it. Failure means unavailable; no fallback to raw MMIO.
- Source alone cannot guarantee this breakpoint is hit, nor that a preceding existing driver read successfully returns. It must not justify additional waits, forced continuation, or calls into the driver's collector.

A caller-independent internal point **1fd34** also exists after the last destination store and before the return value/epilogue. There x4 is the snapshot destination. However only `[x4,x4+34)` is filled by this method (padding24 remains untouched), and ownership of an arbitrary caller's buffer needs its caller proof. For the known19018 caller, source expects `x4=SP+88` at1fd34 and **saved caller LR at `[SP+8]` equals module+190a4**. Live LR has been overwritten by the last BL; do not use it as the caller identifier. The simpler190a4 point avoids these extra caveats.

## Collector route, predicates, and reset timing

The architecture constructor writes **18330 into caller-supplied callback table+88** at `2aed4c..2aed54`. It is not stored in H itself at that offset. Collector18330 validates non-null output/outlength/H, H+78 magicDEADBEEF, H+7c bit0, output size>8, and D=H13b8 non-null. It performs earlier collection steps before reaching19018.

At18430 it calls D virtual+70, **21b70**. That routine performs existing status/control operations, then calls virtual+80=21aa0 and virtual+88=21af0. `21aa0` reads register1f8d0 and sets D+9c=1 only when bits6/7 are clear. The18330 collector tests D+9c at18520 and skips the CP collection branch if zero. After additional successful collectors, it calls19018 at185ec with the remaining output buffer and its size. An additional imported predicate at185c0..185d0 can skip that particular19018 call. These are meaningful existing guards, but this audit does not relabel them as a complete documented hardware power-safety contract.

In exact p1x,154d0 is registered at the DDI table's118hexslot:13a28..13a30 construct154d0 and store it at SP+168 with table baseSP+50. The local WDK `dispmprt.h` names that slot DxgkDdiCollectDbgInfo. The fresh154d0 bytes independently show an engine collection loop: at157e4 it obtains callback `[Adapter+n*6a8+6c8]`, at157f8 it supplies `H=[Adapter+n*6a8+638]`, then passes output/size/outlength and invokes the callback at15808. Binding the actual callback value to18330 is a useful runtime guard; this report does not infer it solely from similar offsets in a different table.

The exact reset routine299fd0 emits logger2858 at29a050 and logger2882 at29a16c, before its engine callback at29a1ac. There is no direct call from the inspected IRQ HANG logger/tail or this inspected reset routine into19018/1fc60. Dxgkrnl can invoke collection separately; the binary's local control flow does not prove that collection happens before reset, or before every reset. Thus **source establishes an existing snapshot route and exact after-read RAM stop; source does not establish current first-HANG availability**. Capture ordering must record whether the snapshot preceded the reset callbacks and whether the H/start generation still matches.

## Scope boundary

The CP crash-dump machinery is also present: vtable+58=218b0 programs CP_CRASH_DUMP_SCRIPT_BASE900/901 and CNTL902 and waits on a RAM sentinel. That path may be used by the existing collector, but is not equivalent to a passive cached register snapshot and is not proposed as a new action. The fixed38hexbyte post-read object above is the narrower route.

This scout writes only its own review directory. It leaves frozen HANG6 proof files and all live/device/KD/signing/driver code unchanged.
