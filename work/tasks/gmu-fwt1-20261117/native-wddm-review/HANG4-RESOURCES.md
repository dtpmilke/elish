# HANG4 top-level GPU resources — saved-file audit

**No invalid resource mapping is demonstrated by the captured bytes.** Five unique explicit child IBs have valid leaf mappings in the captured L3. All other nonzero top-level resource classes stop at a valid pointer to an **uncaptured L3**, so their leaf validity/data cannot yet be assessed. An additional command-fetch resource is the **CP_START_BIN prefix buffer**, which is distinct from the9explicit child calls.

No device/KD/broker/physical reads or source-driver changes. Output is local to this review directory.

## Sources and exact snapshot

- Input `work/runs/hang4-20261118-walk/active-ib.bin`:1180bytes,295DWORDs, SHA256 `7ebc8d3bca5bd523d3f65e100f78c10a7945d14771f0150f6288a5fa0f882a18`. Independently parsed108complete PM4 packets with parity and packet-bound checks.
- Root **19960c000**, captured L1 page19960c000, L2 page1ad22e000, L3 page1b090a000; each page is rehashed against completed capture manifest before use. `HANG4-MMU.md` in buffer-review supplies the original capture/epoch audit; this report performs no transport replay.
- Register source: `work/scout/refs-a650-20261109/envytools-master/registers/adreno/a6xx.xml`,180334bytes, SHA256 **0d26b3d8fb18241dc7c4853c2412b26274f9231d6d919c8c2ea69be22fde79d0**. This is the actual local register XML. Files named mesa_a6xx.xml/envytools_a6xx.xml alongside it are14-byte failed-fetch stubs and were not used.
- PM4 packet source: retained `resource-adreno-pm4.xml`, from official NetBSD/xsrc imported Mesa source; [primary source](https://github.com/NetBSD/xsrc/blob/trunk/external/mit/MesaLib/dist/src/freedreno/registers/adreno/adreno_pm4.xml), immutable Git blob **c53f6a2d069072557b3e515e7c7d75b7d9dd5e41**, local SHA256 **484ed0a50718b431d9cfade59c4bb7980389c529170cd5e358874212e86797bb**. File content was matched against the Git blob hash; provenance retained in resource-pm4-source.json.

All positions below are parent IB **DWORD offsets in hexadecimal**. Addresses retain full high DWORD29; no32-bit truncation.

## Explicit command buffers

| Parent DW | Child GPU VA | Declared DWORDs / bytes | Captured-table result |
|---|---|---|---|
|006|29_00200000|1c9 /724hex|valid leaf →PA1b0bb1000; child bytes not captured |
|024|29_002c0000|2c9 /b24hex|valid leaf →PA1ad1b9000; bytes not captured |
|076,b1|29_00320010|7f /1fchex|valid leaf →PA1bdf80010; repeated same range |
|07a|29_00170000|114 /450hex|missing L3 page1ad230000 |
|0a1|29_01510000|48 /120hex|missing L3 page1ad24c000 |
|0a7|29_00380000|107 /41chex|valid leaf →PA1ad1af000; bytes not captured |
|0c1|29_00350000|56 /158hex|valid leaf →PA1b0a7f000; bytes not captured |
|0cf|29_01540000|48 /120hex|missing L3 page1ad24c000 |

Each range fits within a single4KiB page; the script checks each covered page. Valid leaf is a saved PTE fact, not a PFN/readability authorization, child-content validation or proof of CP execution. These are9calls/8unique child ranges, with5unique children resolved through the captured L3.

## Additional command-fetch reference: bin prefixes

At **DW09b**, exact opcode50/count5 payload:

```
00000006 00110000 00000029 00000020 00000000
```

PM4 XML CP_START_BIN domain1775–1789 defines these as BIN_COUNT6, PREFIX_ADDR**29_00110000**, PREFIX_DWORDS**20hex (32)**, BODY_DWORDS**0**. The source describes a per-bin prefix executed as IB2 before the following IB1 body. This is a source-defined command reference, not a guessed pointer in arbitrary data.

The six consecutive32DWORD prefix slots imply a candidate prefix span **29_00110000..29_001102ff**,768bytes total, if all six slots execute with the documented DWORD stride. This whole span fits one page. Its L2[0] entry points to **uncaptured L3 page1ad230000**. No prefix contents, shader/state programming, child calls or actual execution count are inferred.

BODY_DWORDS is actually0 in this packet. The source labels the field; this audit does not invent a nonzero value, declare the stream invalid from that observation, or resolve firmware-specific body/end-bin behavior. The actual parent later has CP_END_BIN opcode51 atDW0d5. Any future prefix capture should retain exact source state and compare actual handler semantics before interpreting field0 as an error.

## VSC resources

| Parent DW / register | Actual GPU VA | Mapping result |
|---|---|---|
|03b /0c03 VSC_DRAW_STRM_SIZE_ADDRESS|29_00cc8800|L2[6] valid table pointer; missing L3 **1ad22d000** |
|062 /0c30 VSC_PRIM_STRM_ADDRESS|29_025b0000|L2[12hex] valid pointer; missing L3 **1ad237000** |
|067 /0c34 VSC_DRAW_STRM_ADDRESS|29_004d0000|L2[2] valid pointer; missing L3 **1ad234000** |

All three are source-typed64-bit waddress registers (`a6xx.xml:1453,1484,1487`), not composite integer fields misread as pointers. No whole-allocation size is encoded by the base address.

The actual PITCH is **3fc40**, LIMIT **3fc00** for both streams. XML1468–1489 documents per-pipe addressing `base + pipe_num * pitch` and limit=pitch−64; **the observed values satisfy that relationship**. Pipe configs0..5 have nonzero W/H; configs6..31 are zero. NX2/NY3 is consistent with six configured bins, but does not prove which pipes executed or how much stream data was produced.

For these six nonempty configured pipes, potential capacity windows are derived, not measured contents:

- Prim pipe0:29_025b0000..29_025efbff; pipe5:29_026eed40..29_0272e93f.
- Draw pipe0:29_004d0000..29_0050fbff; pipe5:29_0060ed40..29_0064e93f.

Every intermediate pipe window and endpoint walk is retained in JSON/raw. All checked endpoints stop at uncaptured L3. This neither validates every interior page nor demonstrates an invalid entry. VSC_DRAW_STRM_SIZE_ADDRESS's full record/array extent is **not guessed** from its name.

## Event address operands and zero pointers

Five opcode46/count4 packets explicitly encode64-bit address operands (PM4 CP_EVENT_WRITE domain1431–1451):

| Parent DW | Event code/name in source | Address | Fourth payload DWORD |
|---|---|---|---|
|080|04 CACHE_FLUSH_TS|29_00000000|00000000 |
|108|1a PC_CCU_RESOLVE_TS|29_00000008|00000000 |
|111|1c PC_CCU_FLUSH_DEPTH_TS|29_00000000|dead0000 |
|116|1d PC_CCU_FLUSH_COLOR_TS|29_00000000|dead0001 |
|120|04 CACHE_FLUSH_TS|29_00000000|dead0000 |

Both target pages use L2[0]→missing L3 **1ad230000**. These are encoded address operands. The XML's destination fields are explicit but some event/value details are marked incomplete; therefore no universal write width, actual timestamp/fence completion, cache visibility or execution order beyond packet encoding is fabricated. The one-word EVENT_WRITE packets contain no explicit address and are not parsed as resource pointers.

AtDW0ab and0ae, SP_TP_BORDER_COLOR_BASE_ADDR(b302) and SP_PS_TP_BORDER_COLOR_BASE_ADDR(b180) both encode0, with source align128 metadata. These do not justify a walk of GPU VA0 or prove an erroneous shader access: whether border sampling uses them is unknown without shader/state content.

AtDW0c9, CP_SET_DRAW_STATE has flags**00740000**, count0, address0: the explicit DISABLE_ALL_GROUPS bit18 is set along with mode bits20–22. This is not evidence of a nonzero state-buffer fetch. No shader instruction base, texture descriptor, vertex-buffer address or nonzero draw-state address is directly programmed in the captured top-level IB. Those can be established only from child/prefix bytes or prior inherited state.

## What this changes

The saved top-level IB is a binning/render orchestration stream with real command/resource references whose leaf coverage is incomplete. It supports expanding observation to bounded child/prefix state; it does not support changing root, ASID, ring size, shader pointers or resource allocation from a guessed malformed address.

A useful future observation beyond the first two direct children is the **same-stop L3 page serving L2[0]**: it would resolve the bin prefix,29_00170000 child and the encoded event targets together. That would be table evidence only; any data capture still needs the existing root-owned PFN/cache/epoch checks. This report authorizes or performs no additional live capture and does not propose reading resource-sized VSC buffers blindly.

## Reproduce

`python C:/elish-pc/work/tasks/gmu-fwt1-20261117/native-wddm-review/audit_hang4_resources.py`

Outputs `HANG4-RESOURCES.json` and stdout retained in `hang4-resources-raw.txt`. Independent packet/typed-register parsing, saved-page hash checks and bounded39-bit three-level walks only. Sources are read; only own output files are written. No imports of device/broker transport code.
