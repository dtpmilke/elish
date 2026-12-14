# SQE093 pre-TTBR ordering versus WAIT_FOR_IDLE26

**A missing pre-TTBR WFI is not supported by the exact firmware bytes.** CP_SMMU_TABLE_UPDATE53 already emits the same pipe80/81 primitives as CP_WAIT_FOR_IDLE26 and explicitly waits for WFI_PEND_CTR to reach zero before its selected-context-bank MMU transaction. That transaction additionally halts the GX/bus interfaces and waits for their ACK bits before the TTBR stores. It also emits cache/CCU events before this wait. This is much stronger than judging ordering only from the host's WFM→TABLE_UPDATE→WFI packet sequence.

**A complete hardware proof of UCHE dirty-line writeback/cache coverage is still unavailable.** Byte equivalence to the WFI handler establishes the firmware barrier path, not every hardware implementation guarantee, firmware erratum, completed runtime event, CPU PTE cache visibility, or the execution position at a captured fault. No emitter/firmware change follows from this audit.

## Exact input, decoder and sources

- Actual `a650_sqe.fw`: SHA256 `b4c27420fd6a5c6b511b254cc0fad8cdd40eea38ceb3418f895a1084f4460487`, header016dd093. `SQE-PROTOCOL.md` established its exact embedded identity in current p1x SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`; this audit uses that same blob. PCp means firmware offset4+4p and moduleRVA19e580+4p.
- Reproduction: `audit_sqe093_drain.py`; raw output `sqe093-drain-raw.txt`. Assertions verify dispatch targets, the exact WFI26 word sequence, corresponding SMMU barrier words, counter-wait call and event operands. This is bounded actual-word decoding, not full execution simulation.
- Primary Mesa AFUC bitfields/operand roles and delay slots are already pinned under `afuc-source/SOURCES.json`. In `afuc.h`, register1d is **$addr when written** and $memdata when read. Consequently `movi $1d,80<<24` below is a pipe-register operation, not a memory-data write. `emu-regs.c` documents/implements the high-byte pipe-register addressing convention; its emulator does not implement complete hardware WFI/cache/bus behavior.
- Fresh primary imported Mesa pipe definitions: [NetBSD/xsrc adreno_pipe_regs.xml](https://github.com/NetBSD/xsrc/blob/trunk/external/mit/MesaLib/dist/src/freedreno/registers/adreno/adreno_pipe_regs.xml), saved verbatim as `sqe093-drain-pipe.xml`, SHA256 `6934188107da9ee442fa25d3c49f991dc4556c54f938058eb81dd8e994399099`, Git blob SHA1 `70ce19d7cd1ba2d4c17739ab3a2d1e21437c13c9`. It identifies81 as void WFI_PEND_DECR and says A6xx pipe writes are pipelined with ordinary register writes. This older XML does not name80; its WFI role here is inferred from the exact actual26 handler, not invented as a public register label.
- Existing pinned `adreno_control_regs.xml` identifies control030 WFI_PEND_INCR and038 WFI_PEND_CTR, stating that the former increments and pipe81 decrements. `resource-adreno-pm4.xml` identifies event operands. Local KGSL `a6xx_reg.h` and pinned A6xx XML identify RBBM_GBIF_HALT16/ACK17, GBIF_HALT3c45/ACK3c46. Source file hashes are printed in raw output; existing source pins remain unchanged.

## Actual dispatch and comparator

| Packet | Dispatch PC | Relevant firmware behavior |
|---|---:|---|
| WAIT_FOR_IDLE26 |0431| increment WFI counter; pipe80; pipe81; next packet |
| WAIT_FOR_ME13 |0436| control05d mode change; increment WFI counter; wait counter zero with pipe81 in CALL delay slot; restore mode; next packet |
| SMMU_TABLE_UPDATE53 |09f6| consume3/optional4 payload words; issue pre-events and pipe80/81; enter MMU synchronization helper |

The complete26 handler is:

```
0431 a8000030  cwrite $00,@030    # WFI_PEND_INCR
0432 8b1d0080  mov $addr,80<<24  # pipe80
0433 8b1d0081  mov $addr,81<<24  # WFI_PEND_DECR
0434 d8000000  waitin
0435 981f0806  mov $01,$data     # next packet header, delay slot
```

`waitin` here is firmware input/dispatch handling; it is not by itself a GPU-idle instruction. Handler26's actual GPU synchronization primitive is the counter/pipe sequence above. Handler13 lacks pipe80, so the host's preceding WFM cannot alone be treated as an equivalent full WFI. The SMMU handler supplies the missing comparison point internally.

## SMMU normal path before the real selected-bank TTBR change

The normal entry gate at09f6 requires $12==0; the nonzero path transfers to042e (unsupported/error path already bounded in SQE-PROTOCOL). Count3 consumes low/high/contextID and defaults bank-offset11 to zero; count4 consumes the fourth bank word shifted10. Both converge at09fd.

1. **09fd:** increments WFI_PEND_CTR through030.
2. **09fe..0a07:** invokes09f1 with event operands1c,18,1d,19,04. They name CCU_FLUSH_DEPTH_TS, CCU_INVALIDATE_DEPTH, CCU_FLUSH_COLOR_TS, CCU_INVALIDATE_COLOR and CACHE_FLUSH_TS in the pinned PM4 XML.
3. **0a08:** writes pipe80. **0a09..0a0a:** invokes09f1 with31hex (49 decimal), CACHE_INVALIDATE. **0a0b:** writes pipe80 again. **0a0c** calls0a10, with **0a0d pipe81 in its delay slot**.
4. **0a10..0a1d:** saves/disables PREEMPT_ENABLE and runs the shared helper0a39 once with register operands889/88a/938. These are not the selected SMMU bank addresses.889/88a lie inside the XML's CP scratch-register array883..88a;938's full semantics are unestablished here. Do not mistake this pass's shared helper instructions for an already issued selected-bank TTBR write.
5. **0a1e..0a22:** selects control05d mode2<<28 in the CALL delay slot and calls0315. **0315..0317 repeatedly reads WFI_PEND_CTR038 until zero**, then returns; mode3<<28 is restored. This wait completes before selected-bank address setup and its helper call.
6. **0a23..0a35:** sets the real bus registers and context-bank operands. `2<<16 | 8000` is28000; with default bank-offset0, actual MMU addresses become2a008(TTBR low),2a00c(TCR),2a00d(CONTEXTIDR),2a186(TLBIALL),2a1fc(TLBSYNC),2a1fd(TLBSTATUS). Optional bank-offset is added before OR28000, exactly as prior protocol audit established. The selected-bank helper is called at0a34, with final TLBSTATUS address construction in its delay slot.

Helper09f1 writes pipee7, invokes0292, and returns.0292 starts an event state at CP_EVENT_STARTd600, writes HLSQ_EVENT_CMDbb02 and PC_EVENT_CMD9842 with low event operand plus high state ID, then0283 emits event5 and CP_EVENT_ENDd601. These register names/fields are present in the pinned A6xx XML. This establishes event issuance and ordering at the firmware-programming level. It does not simulate the resulting cache hardware or independently prove a particular runtime completion.

## Additional selected-bank drain and TTBR/TLBI order

At the selected-bank0a39 invocation, register assignments are4=16,5=17,0c=3c45,0f=3c46. The helper:

- Polls opaque control0af.bit0 until clear at0a39..0a3b. Its complete hardware meaning is not established by available XML.
- Writes1 to **RBBM_GBIF_HALT16** and waits **RBBM_GBIF_HALT_ACK17.bit0==1** (`0a3c..0a41`).
- Writes2 to **GBIF_HALT3c45** and waits **GBIF_HALT_ACK3c46.bit1==1** (`0a42..0a47`). KGSL names the matching client/arbiter/GX masks; the decoded values and register identities are direct evidence without assuming undocumented flush coverage.
- Performs TLBIALL=0, TLBSYNC=0 and waits TLBSTATUS.bit0 clear (`0a4a..0a50`), then adjusts TCR (`0a51..0a57`).
- Stores the packet's TTBR low/high and CONTEXTIDR at `0a58..0a5c`.
- Performs TLBIALL/TLBSYNC/status wait again (`0a5d..0a63`), reads back TTBR until low and high match (`0a64..0a6d`), restores TCR bits and clears bus halt requests (`0a6e..0a79`).
- Returns through0a36..0a38 restoring PREEMPT_ENABLE. The host's subsequent WFM/WFI remains an additional outside-handler sequence; it must not be moved conceptually before these internal operations.

No CPU cache-clean operation is present here: SQE actions cannot by themselves establish that CPU-generated page-table lines were visible before the GPU read. Conversely, the exact internal cache events, WFI primitives, explicit counter completion and bus ACK waits rule out the narrow claim that this firmware simply writes a new TTBR while omitting every prior drain.

## Decision for the current investigation

**Pre-TTBR WFI primitive present and explicitly awaited: proven for the normal selected-bank path. Complete UCHE/cache/pipeline correctness on the failing runtime: unresolved.** The available evidence gives no sound basis to add a pre-WFI emitter patch as a missing-instruction fix. A change might alter timing, but such an experiment would need a separately supported predicate and could not be called a repaired absent barrier.

The current next useful discriminator remains an actual naturally captured driver CP state and bound first-fault/context evidence. This report neither locates the live CP inside this handler nor proves that the handler reached its bus ACK/TLBI completion. No device/KD/firmware/source modifications were made; only new audit artifacts were written.
