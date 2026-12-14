# SQE protocol scout — exact p1x, no firmware changes

**Updated: exact SQE093 explicitly accepts payload count3 with default bank0 and implements post-TTBR TLBIALL/TLBSYNC/status waits.** The follow-up section below gives the actual firmware CFG and bounded execution evidence. Earlier tool-availability notes are retained as acquisition history; the handler question is now resolved for the normal path. No firmware changes or device actions were performed.

## Exact payload identity

Input unsigned p1x SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`.

| Object | Verified bytes |
|---|---|
| `work/dev/d6-gpu/a650_sqe.fw` |31632 (0x7b90) bytes; SHA256 `b4c27420fd6a5c6b511b254cc0fad8cdd40eea38ceb3418f895a1084f4460487` |
| Source SHA1 |`130a0df5c562e69ab717867ebc0b7abf6f3bcb3f` |
| p1x embedding |RVA **19e580**, file19bd80, section.data, length31628 (0x7b8c); **byte-for-byte equal to original fw[4:]** |
| Embedded-body SHA256 |`94a77f163c55535a81bd716b6986be704c7dd5dd8e5cbf2b3a94b58680b0de80` |
| Source first DWORDs |`00000000 016dd093 01001e63 88020001` |
| Current slot first DWORDs |`016dd093 01001e63 88020001 a8020080` |
| Segment declared size |low24 bits of01001e63 =>0x1e63 DWORDs =>0x798c bytes, followed by512-byte tail within embedded body |

Important offset correction: old d6-gpu/build_s3.py placed the body at19e588 after an8-byte donor wrapper. **Current p1x has the version header at19e580 itself.** Reusing the old19e588 embedding offset would miss the first8 bytes and falsely report a mismatch. All31628 source-body bytes match at19e580, so the source was not merely identified by searching the version immediate.

Current selector2b57d0..2b5808 checks H1198=71, selects x22+140 where x22=19e440, and saves pointer19e580 toH11b8; H11b0=26de is the donor slot-copy length. Model setup2b58dc still assigns5002b2. This establishes the selected source slot, not a fresh measurement of SQE SRAM contents or execution.

## What Linux095 means

Pinned local Linuxv6.6 `drivers/gpu/drm/msm/adreno/a6xx_gpu.c:1070–1107` explicitly requires A650 low version>=095; the surrounding comment says A650 does not need whereami but still needs the threshold for other security fixes. The local file SHA256 is `224a68f6f3e7b299d94e8a0444c04ff736f2660da5c5d6ab513cc23f63f25e0e`.

This is a Linux driver acceptance/security floor. It is **not evidence of a functional093 SMMU packet bug**, a version-to-version handler diff, or a Windows-firmware compatibility guarantee. Current rendering/root-switch progress already excludes a universal immediate hard rejection of every count3 packet. It does not establish correct bank/TLBI semantics.

## Decoder availability and primary-source limits

On the current host, `afuc-disasm`, `afuc-asm` and `meson` are absent from PATH; ninja and clang exist. Workspace source inventory found no AFUC source/decoder (only a Mesa register XML reference). No package, configuration or toolchain was installed.

[Mesa Freedreno documentation](https://docs.mesa3d.org/drivers/freedreno.html) describes SQE as the microcontroller processing the command stream and links qrisc material. **The currently served page does not contain the literal afuc-disasm usage instructions**; do not cite it as a verified CLI syntax manual. Official release notes independently establish the shipped AFUC tools and raw-disassembly feature: [Mesa20.3.0](https://docs.mesa3d.org/relnotes/20.3.0.html), [Mesa23.1.0](https://docs.mesa3d.org/relnotes/23.1.0.html); [Mesa23.3.0](https://docs.mesa3d.org/relnotes/23.3.0.html) records a substantially expanded AFUC README and conversion to isaspec.

Canonical source targets are `src/freedreno/afuc/README.rst`, `disasm.c`, `meson.build` and the associated ISA definitions under the [official Mesa repository](https://gitlab.freedesktop.org/mesa/mesa). Canonical GitLab raw/blob and cgit requests failed through browsing; a direct read-only HTTPS fetch failed DNS resolution. Therefore no source revision/hash, CLI flags, jump-table format or handler disassembly is fabricated here.

## Concrete feasible offline method and acceptance evidence

1. Obtain a pinned Mesa source revision containing AFUC; inspect that revision's README/build definition and dependencies. Build only in an isolated host work area if separately chosen, or use an existing trusted host afuc-disasm. No GPU is required. Preserve tool/version/source hash.
2. Decode the **original source a650_sqe.fw** above using its documented firmware mode. If raw mode is necessary, determine the header/table expectations from the pinned parser first. Do not feed an arbitrary truncated blob or donor wrapper and accept plausible-looking output as proof.
3. Validate disassembly with entrypoint/dispatch-table bounds, code length and any documented assembler roundtrip. Retain mapping from firmware file offsets to instruction addresses. AFUC's existence does not guarantee perfect support for this particular firmware revision.
4. Locate the dispatch handler for opcode53, CP_SMMU_TABLE_UPDATE. Follow packet-count tests and every input-data read; trace both paths for payload counts3 and4. Required answer: does3 skip the4th read and supply a defined default bank; read a stale/default register; consume the next header; or take an error path? Determine actual context-bank selector and TTBR/contextidr writes, plus TLBIALL/TLBSYNC/wait ordering. The3-word Windows packet is lo/hi/contextidr0; KGSL4th word explicitly supplies cb_num.
5. If supported, use the tool's documented offline emulator with bounded synthetic packet streams and sentinel after packet3. Trace consumed words and emulated register writes for3/4. Treat this as firmware semantic evidence, not hardware validation. If the handler calls hardware-assisted operations whose effects are not modeled, retain that gap explicitly.

At the initial acquisition pass, before the source-backed follow-up below, count3 compatibility/default bank/TLBI behavior was unresolved. No firmware change follows from the093-versus095 check alone.

## Reproduce identity audit

`python C:/elish-pc/work/tasks/gmu-fwt1-20261117/native-wddm-review/audit_sqe_protocol_p1x.py`

Only exact local file reads, hashes, PE extraction comparison, tool availability and bounded current-selector disassembly. Output: `sqe-protocol-p1x-raw.txt`. The script does not disassemble SQE instructions with ARM64 Capstone; Capstone is used only on Windows ARM64 selector code.
## Follow-up: actual SQE093 handler decoded from public Mesa AFUC source

**Updated result: count3 is explicitly implemented, defaults to context-bank offset0 and does not consume the next PM4 header. The ordinary root-switch handler itself includes TLBIALL/TLBSYNC/status waits and TTBR readback.** This supersedes the earlier unresolved-handler status above. Physical execution, interconnect visibility and producer cache coherence remain separate questions.

### Source acquisition and bounded decoder

The read-only GitHub connector successfully retrieved upstream Mesa code as shipped in the **official NetBSD/xsrc vendor tree**. This is a direct imported source mirror, not a blog interpretation. [AFUC header](https://github.com/NetBSD/xsrc/blob/trunk/external/mit/MesaLib/dist/src/freedreno/afuc/afuc.h), [disassembler](https://github.com/NetBSD/xsrc/blob/trunk/external/mit/MesaLib/dist/src/freedreno/afuc/disasm.c), [emulator](https://github.com/NetBSD/xsrc/blob/trunk/external/mit/MesaLib/dist/src/freedreno/afuc/emu.c), [control-register definitions](https://github.com/NetBSD/xsrc/blob/trunk/external/mit/MesaLib/dist/src/freedreno/registers/adreno/adreno_control_regs.xml).

All retrieved files are retained under `afuc-source/`; SOURCES.json records original URL and Git blob SHA, and `sqe093-handler-raw.txt` records local SHA256. Blob hashes were recomputed as Git objects and matched the connector metadata after preserving exact source bytes. Important pins: afuc.h059b24cef3e1c2c483062e4a4774ab9e33309bcc; disasm.c5be0670d908d607e239b30a1b36805bb959d853c; emu.c959761d3d78bd667c3020243e9f37424d4ec3117; emu-regs.c91802253eaca7e36aeaab1f67aba32e1a03133b9; control XML24ce699c69ff49f7bf946264b7d8ff5c9e779784. This source is older than current Mesa, but its instruction field definitions decode this093 path coherently; no newer ISA support is assumed.

`decode_sqe093_bounded.py` implements the relevant AFUC bitfields/instruction formatting and a tiny executable **prefix-only** model directly from those source definitions. This is not a built afuc-disasm or a complete firmware emulator. Full official tool build remains unattempted: host meson is absent, and the retained build requires Mesa libfreedreno_rnn/util plus POSIX mmap/unistd facilities and emulator support. No installation or platform emulation was introduced. The task's protocol question can be answered from the narrowly decoded paths without pretending to have that full tool.

### Dispatch and address conventions

Firmware instruction PC0 corresponds to source fw file offset4, current p1x RVA19e580. PCn => fw offset4+4*n and current module RVA19e580+4*n. The version/NOP metadata and first bootstrap instructions are retained in raw output.

Dispatch table begins at PC1e63 (fw[2]&ffff), has128 DWORDs and table[53]=09f6. This is not an isolated tail-value guess: startup PC001b..0031 reads the SQE instruction-base GPU registers, derives the table address from firmware metadata, sets128-word read count, resets @PACKET_TABLE_WRITE_ADDR(control60), then `(rep)cwrite $memdata,@PACKET_TABLE_WRITE(control61)`. Mesa XML/emulator give those register meanings and load entries sequentially. Mesa emu.c dispatches packet opcode to jmptbl[id] with $rem set to packet payload count.

### Count3/count4 CFG — exact words

| PC | Word | Effective instruction |
|---|---|---|
|09f6|c240fa38|if $12!=0 branch042e;09f7 is executed as delay slot |
|09f7|981f6806|$0d=$data: consume TTBR low |
|09f8|981f7006|$0e=$data: consume TTBR high |
|09f9|981f8006|$10=$data: consume contextidr |
|09fa|c7800003|if $rem==0 branch09fd |
|09fb|98008806|**delay slot always sets $11=0** |
|09fc|4bf1000a|only with remaining payload: $11=$data<<10 |
|09fd|a8000030|continue synchronization path |

Thus payload3 -> $rem0 -> no4th read -> bank offset0. Payload4 -> consume4th word cb_num -> bank offset cb_num<<10 (word-register addressing). There is no stale-bank-register dependence:09fb explicitly resets the register even on the3-word path. Initial `$12!=0` takes a packet-discard path at042e; this audit does not infer that register's full meaning or claim every input state performs a root switch.

The script executes the **actual prefix words** with branch delay slots and a sentinel next header70138000. Four passing cases: count3 consumes3 and leaves sentinel; count4 consumes4 with cb0/1/2 yielding offsets0/400/800 and leaves sentinel. It asserts the exact prefix words. This proves control/data consumption in the stated model; it does not simulate device reads, waits or preemption.

### TTBR and TLB sequence from the handler

PC0a0c calls0a10; the A650 MMU block setup at0a23..0a35 builds the following REG_WRITE_ADDR/REG_READ_ADDR control values, with bank-word-offset `B=$11` added before OR with0x28000:

| Register/use | Programmed control value | Source semantic check |
|---|---|---|
|TTBR0 low/high|2a008+B /2a009+B|context offset20/24 bytes |
|TCR access|2a00c+B|context offset30 bytes |
|CONTEXTIDR|2a00d+B|context offset34 bytes |
|TLBIALL|2a186+B|context offset618 bytes |
|TLBSYNC|2a1fc+B|context offset7f0 bytes |
|TLBSTATUS|2a1fd+B|context offset7f4 bytes |

KGSL `kgsl_iommu.c:42–52` independently supplies TTBR0/CONTEXTIDR/TLBIALL/TLBSYNC/TLBSTATUS byte offsets. `adreno_control_regs.xml:42–62` plus emu-regs.c establish control24=REG_WRITE_ADDR,25=REG_WRITE (auto-increment destination),26=REG_READ_DWORDS,27=REG_READ_ADDR, with results read from $regdata=1e. The old Mesa emulator treats upper control-address bits as flags and masks them before its GPU-register model access; that model is not used here to assert physical MMIO addressing. The firmware OR0x28000 and context-relative offsets are retained exactly. Interpreting the resulting2a000-based values as the platform SMMU GPU aperture requires the independent Windows/platform mapping; it is not proven by this emulator. Named SMMU offsets and operation ordering are supported by the exact offset pattern and KGSL register list.

Followed ordinary path:

1. Handler synchronization calls09f1 and0a10, saves/disables PREEMPT_ENABLE control71 and uses WFI counters/pipe operations. Their hardware completion is not emulated here. Followed callees09f1→0292→029e/0283→02a5 and0315 preserve the selected bank11 and saved payload0d/0e/10 before the MMU writes.
2.0a4a..0a50 writes TLBIALL=0, TLBSYNC=0, then repeats TLBSTATUS reads while bit0 is set. A zero operand here is the firmware's actual invalidate/sync command operand, not a no-op interpretation.
3.0a51..0a57 reads/updates TCR around the change; the code ORs bits23/7 and retains a complement mask to clear them afterward. No CPU data-cache clean occurs in these SQE instructions.
4.0a58..0a5c writes TTBR low, high, CONTEXTIDR from the packet.
5.0a5d..0a63 writes **TLBIALL=0; TLBSYNC=0; polls TLBSTATUS.bit0 until clear again**.
6.0a64..0a6d reads2 DWORDs from TTBR0 and loops until low/high compare equal to packet values.
7.0a6e..0a79 restores masked TCR/control state and returns.0a36..0a38 restores PREEMPT_ENABLE; handler returns to command processing at0a0e/waitin with its delay-slot next-header read.

This is stronger than the observation that changed-root batches sometimes progress: it establishes intentional3-word compatibility/default-bank0 and the **post-TTBR full invalidate/sync sequence in exact093**. It does not prove every wait returns, that the physical bank/aperture is correct, or that a CPU-written page-table entry became visible to the walker before this sequence. Cache visibility is not repaired merely by invalidating a translation cache.

### Consequence for the next discriminator

Do not change count3→4 merely because KGSL supplies4 words, and do not append another TLBI based solely on an assumed absence: the exact firmware already implements both options and the invalidate sequence. Count4 with cb0 is semantically the same bank selection in the examined path. A bank-selection trial would need evidence that the intended bank is nonzero or the GPU aperture mapping differs. Existing same-root FlushTLBOnEverySubmit remains a distinct hypothesis about updates without a root switch.

The remaining direct evidence should come from matching actual fault-root/producer PTE history and platform-bank identity with the emitted root. No claim is made that093 is free of other bugs; Linux095 security minimum remains as documented above, with no functional causal inference.

Reproduce: `python C:/elish-pc/work/tasks/gmu-fwt1-20261117/native-wddm-review/decode_sqe093_bounded.py`. No target access, patching, firmware change, or installation.
