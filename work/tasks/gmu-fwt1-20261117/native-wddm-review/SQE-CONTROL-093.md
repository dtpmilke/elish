# Exact SQE093: WAIT_MEM_GTE and bin-loop controls

Scope: offline bytes and source only. No target access, firmware change, runtime script change, or change to the frozen `CP-POSITION-P1X.md`. This is bounded disassembly and source-derived arithmetic, not full firmware/hardware emulation.

## Result

The actual embedded SQE093 implements all three opcodes: `14 -> PC095f`, `50 -> PC0ca0`, `51 -> PC0ce9`. The HANG5 START_BIN fifth word `BODY_DWORDS=0` is explicitly drained/discarded by this firmware path; it is not, by itself, evidence of an unsupported packet. The WAIT polls one DWORD and can wait indefinitely for reference 6. Importantly, START_BIN itself sets CP_RB_CNTL bit27 (NO_UPDATE); the bin path clears it on the final-bin equality condition. Therefore initial bit27-clear programming does **not** prove that the RAM RPTR shadow continues updating throughout this workload.

## Identity and reproducibility

- Firmware: `work/dev/d6-gpu/a650_sqe.fw`, 31,632 bytes, SHA256 `b4c27420fd6a5c6b511b254cc0fad8cdd40eea38ceb3418f895a1084f4460487`, header `016dd093`.
- Exact p1x unsigned SHA256: `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`. Its embedded segment at RVA `19e580` / raw `19bd80` equals firmware bytes `[4:]`, 31,628 bytes, SHA256 `94a77f163c55535a81bd716b6986be704c7dd5dd8e5cbf2b3a94b58680b0de80`. This equality is established by the prior `SQE-PROTOCOL.md` audit; no newer/different firmware is substituted here.
- Firmware PC `p` means file offset `4+4*p`, or p1x RVA `19e580+4*p`. Dispatch table begins PC `1e63`; all 128 entries are bounded inside the instruction segment. Bootstrap table loading is recorded in `SQE-PROTOCOL.md`.
- Reproduce this audit with `python work/tasks/gmu-fwt1-20261117/native-wddm-review/audit_sqe_controls_093.py`; raw output is `sqe-controls-093-raw.txt`.
- Decoder basis: local `afuc-source/{afuc.h,emu.c,emu-regs.c,adreno_control_regs.xml}` with primary import identities in `afuc-source/SOURCES.json`. The prior `SQE-PROTOCOL.md` describes the bounded decoder limitations. `resource-adreno-pm4.xml` names the packet fields; its source pin is in `resource-pm4-source.json`. Register `0802=CP_RB_CNTL` and bit27 NO_UPDATE are independently defined in `cp-position-adreno-common.xml` / the pinned A6xx XML used by `CP-POSITION-P1X.md`.

## WAIT_MEM_GTE 14: actual four-word payload

At `095f` it calls `0323`, with the first `$data` read in the CALL delay slot. `0960..0963` consume `{reserved, address_lo, address_hi, reference}`. In the observed child packet these are `{0,8,29,6}`: GPUVA `0x2900000008`, reference `6`. The local loop does not consult the reserved first word. Callee `0323..0328` synchronizes scheduling/WFI state through `0315`; it does not use that reserved value. This pre-loop synchronization is another possible wait, so recognizing the handler does not establish that execution reached its memory poll.

At `0964` it sets read count to one. `0966..0968` program controls `018/019=MEM_READ_ADDR`, `01a=MEM_READ_DWORDS`; `0969` consumes `$memdata` and subtracts the reference. The exact exit predicate is:

```
delta = (sample_uint32 - reference_uint32) modulo 2^32
exit iff delta < 0x80000000
```

Evidence: `096a` CMPs delta against `80000000`; Mesa AFUC `OPC_CMP` returns `00` for unsigned greater, `2b` equal, `1e` less. `096b` BRNEB bit2 repeats at `0966` when that bit is clear. Thus sample 5 loops, 6 or 7 exits for reference6. Exactly half-range delta `80000000` loops. This is signed modular-difference ordering, not an unqualified signed comparison of the original operands. For example sample `80000000` with reference6 exits because delta is `7ffffffa`.

The poll is **32-bit**, not a 64-bit comparison against the adjacent word. No timeout or independent escape is present in `0966..096c`; it rerequests the word each iteration. This proves neither CPU/GPU cache visibility nor that the sampled target currently equals 5/6, nor that the live CP is stopped here. The preceding EVENT values alone do not establish those events' completed memory writes.

## START_BIN 50: count5, zero fifth word, prefix addressing

`0cc6..0cc9` consume count, prefix low/high, and prefix DWORD count. `0cca` is `(rep) mov $00,$data`: it drains remaining packet words without storing them. For the observed count5 packet `{6,00110000,29,20,0}`, the fifth word is consumed and discarded. This proves handling of this packet shape; it does not imply every out-of-range count/address is valid. There is no explicit packet-length assertion here: fewer than four payload words must not be called supported merely because no rejection was decoded.

`0cc5` initializes scratch control158 to zero. At each pass `0ccc..0cce` obtains zero-based index i and stores i+1. `0cda` calls `09e0`; its four MUL8 products compute `low16(i) * low16(PREFIX_DWORDS)`. `0cdc` converts the product to bytes, `0cdd` adds it to the prefix low word, and `0cde..0ce0` program IB2 base controls014/015 and DWORD count016. This path adds into the low address word without explicit carry into the high word; the actual range does not cross a low-word boundary.

For the actual six bins the programmed prefix ranges are:

| i | IB2 GPUVA | Length |
|---:|---:|---:|
| 0 | `2900110000` | `20` DWORDs / `80` bytes |
| 1 | `2900110080` | `80` bytes |
| 2 | `2900110100` | `80` bytes |
| 3 | `2900110180` | `80` bytes |
| 4 | `2900110200` | `80` bytes |
| 5 | `2900110280` | `80` bytes |

The enclosing prefix span is `[2900110000,2900110300)`. This is source-derived programming, not proof that all six passes executed. It explains why capturing that 0x300-byte prefix is a concrete discriminator: it contains the per-bin IB2 programs selected by the actual firmware, rather than a guessed contiguous body length derived from the zero fifth word.

## RPTR shadow caveat: actual firmware modifies bit27

`0ca0..0ca8` selects GPU register0802 through REG_READ_ADDR027, reads `$regdata`, ORs `1<<27`, and writes it through REG_WRITE_ADDR024 / REG_WRITE025. It then performs a readback. This is START_BIN's NO_UPDATE set operation, independent of initialization policy.

At `0ccf` CMPs one-based index i+1 with BIN_COUNT. CMP's bit0 is set on equality only. `0cd0` branches around the clearing path when bit0 is clear; its delay slot always sets the internal bin-loop flag `$12.bit12`. On equality `0cd2` clears that flag and `0cd3..0cd9` clear CP_RB_CNTL bit27 using `(old | (1<<27)) xor (1<<27)`. Earlier valid bins retain the flag and NO_UPDATE.

Consequently a sampled RAM RPTR can be an earlier published position even if the CP advanced into bin prefixes/body. A stale shadow alone cannot establish a CP stall at that ring DWORD. Clearing NO_UPDATE allows subsequent publishing but does not, from these instructions alone, prove an immediate shadow write or exact publishing cadence. Do not reinterpret the frozen CP-POSITION report's initialization result as a whole-submission freshness guarantee.

## END_BIN 51 and remaining limits

`0ce9` tests `$12.bit12`. If clear it goes to `0d22..0d25`, clears internal bits12/13, and returns to packet dispatch. In the loop path it reads saved bin/control state (`0ceb..0cf9`), synchronizes controls080/069/082 (`0cfa..0d01`), and programs saved body address/count into IB1 controls010/011/012 at `0d02..0d06`. Later `0d0e..0d1d` can restore GPU register0803 (RB_RPTR) and clear register0806, with further control synchronization. At `0d1f` it consumes a header, sets `$rem=header&7fff` in the branch delay slot, and branches back to `0cc6` to read the replayed START_BIN payload. This is an explicit firmware replay path, not rejection of a zero BODY_DWORDS field.

The saved state at `0cb8..0cc4` comes from opaque controls002/003/005/004. The available older control XML does not independently establish their complete read-side meanings on this SQE; control004 even has a different symbolic label. Accordingly this report does not claim a fully reconstructed body-span/IB restoration model or hardware scheduling simulation. Likewise controls157..15e are described by their observed uses rather than invented public register names. There is no direct `$data` payload read on END_BIN entry; the later header read belongs to the replay/dispatch mechanism. That supports the usual zero-payload END_BIN shape but is not a general packet validator.

For live interpretation, neither opcode14 presence nor START_BIN support proves successful EVENT completion, shader execution, coherency, or a healthy prefix. Useful next evidence remains the reviewed RAM RPTR/header snapshot **with this NO_UPDATE caveat**, actual prefix bytes, and captured timestamp word. No firmware upgrade or driver change follows from this audit alone.
