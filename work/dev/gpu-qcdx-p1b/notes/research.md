# T1 research: qcdxkm8250 s4a -> p1b CP_ME_INIT diagnostic patch - independent verification

[redacted]
Scope: verify the three byte-patch sites E1/E2/E3 against the base image, establish PE
layout/checksum/truncation rules, constraints/risks, and KB impact.

Inputs (read-only; identities re-verified here):
- BASE   C:\elish-pc\work\dev\d6-gpu-s4\out\qcdxkm8250.s4a-unsigned.sys
         size 0x2c7260, SHA1 ca149837c143a4177421ebd315c02228cef2cd2a,
         SHA256 c8023b71b15ac15dedc4293139ff68d1d132edf3416eed606b415f6ee0ee9f3c.
- SIGNED C:\elish-pc\work\dev\signed\qcdxkm8250-s4a.sys
         size 0x2c5d00, SHA1 460a6adb796e9cb3cc41595af2aa985fe90e14f0 (cross-check only).
         NOTE: gpu-qcdx-p2\qcdxkm8250-s4a.base.sys is byte-identical to SIGNED (same SHA1).
- Decompile C:\elish-pc\data\xe\elish-gpu\work\qcdxkm8250.c (lines 268290-268348 = FUN_1402b9698).
- Disassembler C:\elish-pc\data\xe\elish-gpu\tools\a64dis.py (capstone 5.0.7, Python 3.13.7).
- Analyses: 20261107-232343-team-ti-meinit-ds.answer.md (ds), 20261107-232342-team-ti-meinit-gm.answer.md (gm).
- Prior tooling: gpu-qcdx-p2\patch_p2.py, verify_p2.py; d6-gpu-s4\REPORT.md.

Method / reproducibility:
- notes\scan_p1b.py scans both images end-to-end (word-pattern scans, structural decode,
  LDR-literal/ADRP/BL xref scans, pdata function-boundary lookup, independent PE checksum,
  base-vs-signed diff). Full captured output: notes\scan_out.txt.
- Command: `python notes\scan_p1b.py` (from C:\elish-pc\work\dev\gpu-qcdx-p1b).
- Register-chain and store-address proofs below are derived from the a64dis listing of the
  writer copied in section 3.3; the caller listing is in section 5.4.

================================================================================
0. VERDICT SUMMARY (what the developer/builder may rely on)
================================================================================
| item | result |
|---|---|
| E1 site/value | CONFIRMED: RVA 0x2b9818 / file 0x225818, 0c 80 c8 70 (0x70C8800C) -> 0b 00 c8 70 (0x70C8000B). Unique word in image; exactly one LDR-literal xref at RVA 0x2b96ac. |
| E2 site/value | CONFIRMED, but the RVA/Rd in gm 2.3 is WRONG: real site is RVA 0x2b96c8 / file 0x2256c8, word 0x5280ADEB = `mov w11,#0x56f` -> 0x52802DEB = `mov w11,#0x16f`; 1 changed byte at file 0x2256c9 (ad->2d). Only 1 of 11 image-wide MOVZ #0x56F occurrences is the writer's data store; the other 10 are debug log line-number constants (section 2.3). |
| E3 literal | REFUTED as written: word 0x9100D020 (`add x0,x1,#0x34`) has 0 hits in BASE and SIGNED (also raw bytes absent). Semantics CONFIRMED: the writer returns param_2+0x34 via `add x0,x14,#4` at RVA 0x2b97f8 / file 0x2257f8, word 0x910011C0, where x14 = param_2+0x30. Minimal correct change: word -> 0x910001C0 (`add x0,x14,#0`), file 0x2257f9: 0x11->0x01, returns param_2+0x30. Unambiguous, exactly one instruction sets x0 after the timestamp call. |
| E3 in ds 3.3 table | ds's OLD and NEW literals are both wrong (0x9100D020 / 0x9100C020 do not exist), but ds's stated SEMANTICS ("return param_2+0x30", 1 byte) is right. |
| gm 2.3 Tochka 2 | REFUTED: RVA 0x2b96a8 / file 0x2256a8 and `movz w8` are wrong; no 0x56F word exists there. |
| gm 2.3 Tochka 4 | REFUTED and DANGEROUS: file 0x220428 `mov w11,#0x25` is the 37-entry MMIO register init-list copy loop, NOT the ring length. Do not patch it (details 5.5). |
| PE layout | CONFIRMED: PE32+ ARM64, 10 sections, CheckSum field file 0x150 (base 0x002cd1db, valid), security dir file 0x1a0 = (0x2c5400, 0x1e60), last raw section end 0x2c5400, overlay is exactly one WIN_CERTIFICATE of 0x1e60 bytes; file len = 0x2c5400 + 0x1e60. |
| base vs signed | Code/data in [0,0x2c5400) is IDENTICAL: only 4 bytes differ - checksum (file 0x150-0x151) and cert size (file 0x1a4-0x1a5). Both checksums self-consistent. |
| ambiguity | NONE blocking. The only residual is runtime acceptance by A650 ucode (HYPOTHESIS, section 5.6), not a static ambiguity. |

================================================================================
1. E1 - DAT_1402b9818 header literal (CP_ME_INIT type7 dword0)
================================================================================
1.1 [FACT] Bytes and offsets.
- PAGE section: VirtualAddress 0x25e000, PointerToRawData 0x1ca000, SizeOfRawData 0xf7800
  => file offset = RVA - 0x94000 for all PAGE bytes.
- RVA 0x2b9818 -> file 0x225818.
- BASE   file 0x225818: 0c 80 c8 70 = word 0x70C8800C (LE).
- SIGNED file 0x225818: identical 0c 80 c8 70 = 0x70C8800C.
- Function boundary of the writer: the pdata function record starts at RVA 0x2b9698, size 0x17C
  (FUN_1402b9698, decompile header "rva=0x2b9698 size=380"); the literal at 0x2b9818 sits
  immediately after the function's trailing `nop` at 0x2b9814, i.e. it is a read-only data
  literal inside PAGE, not code.

1.2 [FACT] Uniqueness.
- Full-image word scan (base, 4-byte aligned, whole 0x2c7260 file): word 0x70C8800C occurs
  exactly 1 time, at file 0x225818. Same for SIGNED (1 hit). => the header value is used once.
- Full-image LDR-literal xref scan: exactly 1 instruction targets RVA 0x2b9818:
  RVA 0x2b96ac / file 0x2256ac, word 0x18000B6C = `ldr w12, #0x2b9818`
  (imm19 = 0x5B, 0x2b96ac + 0x5B*4 = 0x2b9818). Same 1 hit in SIGNED.
- ADRP-based xref scan: the only ADRP whose page target is 0x2b9000 is at RVA 0x2b9dec
  (word 0x90000008, page 0x2b9000) but it is immediately followed by
  `add x1, x8, #0xb60` (RVA 0x2b9df0) => target 0x2b9b60, NOT 0x2b9818. No ADRP ref to the
  literal exists. [FACT - scan + a64dis at 0x2b9de0]
- Decompile agrees: the only reference to DAT_1402b9818 is at qcdxkm8250.c:268301.

1.3 [FACT] Load -> store chain proves it is payload dword 0.
Writer listing (a64dis, RVA shown):
  2b9698: a9bf53f3  stp x19, x20, [sp, #-0x10]!
  2b969c: a9be7bfd  stp x29, x30, [sp, #-0x20]!
  2b96a0: 910003fd  mov x29, sp
  2b96a4: aa0003f3  mov x19, x0                 ; x19 = param_1 (ctx)
  2b96a8: f9496e6b  ldr x11, [x19, #0x12d8]     ; x11 = ring CPU VA (base)
  2b96ac: 18000b6c  ldr w12, #0x2b9818          ; w12 = DAT_1402b9818 = 0x70C8800C
  2b96b0: 9100102d  add x13, x1, #4              ; x13 = param_2+4
  2b96b4: 910011ae  add x14, x13, #4             ; x14 = param_2+8
  2b96b8: cb0b0028  sub x8, x1, x11
  2b96bc: 9342fd09  asr x9, x8, #2
  2b96c0: b829596c  str w12, [x11, w9, uxtw #2]
Store address derivation for 2b96c0: address = x11 + zero_extend32(x9)*4,
x9 = (x1 - x11) >> 2, where x11 = [ctx+0x12d8] is the same ring base that the caller got
from the reservation helper (section 5.4). x1 = param_2 is a 4-byte-aligned pointer inside
that ring, so address = x11 + (param_2 - x11) = param_2 = payload dword 0. [FACT]

1.4 [FACT] type7 header arithmetic (independent recomputation of ds 3.1 / ds L88-90).
Formula (Qualcomm PM4, ds L88): type7 = (7<<28) | count | parity(count)<<15
                                       | (op&0x7F)<<16 | parity(op)<<23,
parity = odd parity: bit = 1 iff popcount(value) is EVEN.
- OLD word 0x70C8800C:
  type = (0x70C8800C>>28)&0xF = 7;
  op = (word>>16)&0x7F = 0x48 (CP_ME_INIT); popcount(0x48=0b1001000)=2 (even) -> bit23=1;
  count = word & 0x7FFF = 0x000C = 12 (bit15 is the parity bit, not part of count);
  popcount(12=0b1100)=2 (even) -> bit15=1.
  Rebuild: 0x70000000 | 0x00480000 | 0x00800000 | 0x00008000 | 0x0000000C = 0x70C8800C. MATCH.
- NEW word 0x70C8000B (count 11):
  type=7; op=0x48 -> bit23=1 (unchanged);
  count=11=0b1011, popcount=3 (odd) -> bit15=0;
  Rebuild: 0x70000000 | 0x00480000 | 0x00800000 | 0x0000000B = 0x70C8000B. 
- Byte consequence: new bytes 0b 00 c8 70 (LE) vs 0c 80 c8 70:
  changed bytes file 0x225818: 0c->0b, and file 0x225819: 80->00. 2 bytes changed.
  [FACT value/arith; the semantic claim "A650 ucode wants count 11" is HYPOTHESIS - see 5.6]

================================================================================
2. E2 - MOVZ #0x56F -> #0x16F in the writer (ordinal mask)
================================================================================
2.1 [FACT] Search predicate, whole image.
MOVZ (32-bit) immediate: word = 0x52800000 | (hw<<21) | (imm16<<5) | Rd.
With hw=0, imm16=0x56F: (word & 0xFFFFFFE0) == (0x52800000 | 0x56F<<5) = 0x5280ADE0.
Both BASE and SIGNED were scanned end-to-end over the whole file (not only code sections).
Also scanned the 64-bit form (word & 0xFFFFFFE0) == 0xD280ADE0 (`movz xD, #0x56f`): 0 hits.

2.2 [FACT] All 11 occurrences of `movz wD, #0x56f` in BASE (SIGNED identical).
| # | file off | RVA | section | word | Rd | enclosing function (pdata) | context / role |
|---|---|---|---|---|---|---|---|
| 1 | 0x0655e8 | 0x66fe8 | .text | 0x5280ADE6 | w6 | FUN_140066150 | part of descending w7..w3 = 0x570..0x56c log-line arguments (log helper) |
| 2 | 0x1ef4c8 | 0x2834c8 | PAGE | 0x5280ADE5 | w5 | FUN_140283370 | same pattern, log-line args 0x56c..0x570 |
| 3 | 0x207224 | 0x29b224 | PAGE | 0x5280ADE4 | w4 | FUN_14029b168 | same pattern, log-line args 0x56c..0x570 |
| 4 | 0x21f1b8 | 0x2b31b8 | PAGE | 0x5280ADE0 | w0 | FUN_1402b2db0 | `mov w0,#0x56f; bl #0x10920` (log-line no.) |
| 5 | **0x2256c8** | **0x2b96c8** | PAGE | **0x5280ADEB** | **w11** | **FUN_1402b9698 = the ME_INIT writer** | **first instruction of payload dword 1 store sequence** |
| 6 | 0x25fd8c | 0x2f3d8c | PAGE | 0x5280ADE0 | w0 | FUN_1402f36f0 | log-line no. (`bl #0x10920`) |
| 7 | 0x25fdc4 | 0x2f3dc4 | PAGE | 0x5280ADE1 | w1 | FUN_1402f36f0 | log-line no. argument to `bl #0x4d9a0` |
| 8 | 0x25fdf4 | 0x2f3df4 | PAGE | 0x5280ADE2 | w2 | FUN_1402f36f0 | line no. argument to indirect log call |
| 9 | 0x27222c | 0x30622c | PAGE | 0x5280ADE0 | w0 | FUN_1403060b0 | log-line no. |
| 10 | 0x272274 | 0x306274 | PAGE | 0x5280ADE1 | w1 | FUN_1403060b0 | line no. argument to `bl #0x4d9a0` |
| 11 | 0x2722a4 | 0x3062a4 | PAGE | 0x5280ADE2 | w2 | FUN_1403060b0 | line no. argument to indirect log call |

Why the other 10 are NOT the writer [FACT]:
(a) The writer's function extent (pdata) is RVA 0x2b9698..0x2b9814; only hit #5 is inside it.
    Every other hit lies in a different function, as listed.
(b) Every other hit is consumed by the logging machinery: it is either one element of a
    descending argument sequence (w7..w3 = 0x570,0x56f,0x56e,0x56d,0x56c) immediately
    followed by `bl #0x10920` (FUN_140010920 log helper), or an argument to
    `bl #0x4d9a0`/indirect log call. These are debug trace LINE NUMBERS (0x56f = 1391),
    not a packet data value.
(c) The decompile corroborates: the only assignment of the value 0x56f into memory is
    qcdxkm8250.c:268304 (the writer). All other textual "0x56f" in the decompile are log-line
    arguments or struct offsets (e.g. param_1+0x56f0), never a stored data value.
(d) Hit #5 is the only one followed by the ring store sequence; its STR is proven below.

2.3 [FACT] Writer hit #5 and the STR that proves it writes payload dword 1 (param_2+4).
  2b96c4: f9496e6c  ldr x12, [x19, #0x12d8]   ; x12 = ring base reloaded
  2b96c8: 5280adeb  mov w11, #0x56f          ; <-- E2 word, Rd=w11
  2b96cc: cb0c01a8  sub x8, x13, x12         ; x13 = param_2+4 (set at 0x2b96b0)
  2b96d0: 9342fd09  asr x9, x8, #2
  2b96d4: b829598b  str w11, [x12, w9, uxtw #2]
Store address = x12 + zero_extend32((x13-x12)>>2)*4 = x13 = param_2+4 = payload dword 1. [FACT]
No other store in the writer writes the value from w11; the decompile line 268304 is this store.

2.4 [FACT] Patch bytes.
- RVA 0x2b96c8, file 0x2256c8, Rd=w11:
  OLD word 0x5280ADEB, bytes eb ad 80 52 -> capstone `mov w11, #0x56f`.
  NEW word 0x52802DEB, bytes eb 2d 80 52 -> capstone `mov w11, #0x16f`.
  0x56F - 0x16F = 0x400 => clears BIT10 only. Exactly 1 byte changes: file 0x2256c9 ad->2d.
- SIGNED has the identical old bytes at the identical offset. [FACT]
- CAUTION: gm 2.3 "Tochka 2" says RVA 0x2b96a8 / file 0x2256a8 and `movz w8` (e8 ad 80 52).
  That is wrong: at file 0x2256a8 the word is 0xAA0003F3 (`mov x19,x0`); the only writer
  MOVZ #0x56F is at 0x2b96c8 with Rd=w11. Use 0x2256c8 / eb ad 80 52 -> eb 2d 80 52 only.

================================================================================
3. E3 - writer return value (+0x34 -> +0x30)
================================================================================
3.1 [FACT] The literal in the task / ds / gm does not exist.
- Full-image scan for word 0x9100D020 (`add x0,x1,#0x34`): 0 hits in BASE, 0 hits in SIGNED;
  raw little-endian byte search "20 d0 00 91": none in either file (tool: scan_p1b.py section 3).
- Also 0x9100C020 (`add x0,x1,#0x30`, ds's proposed NEW word): not present (nothing to change).
- The register-chain proof below replaces both literals.

3.2 [FACT] Exactly one instruction writes x0 in the writer, after the timestamp call.
Full capstone decode of RVA 0x2b9698..0x2b9814 found only one instruction whose first operand
is x0/w0: RVA 0x2b97f8, word 0x910011C0, `add x0, x14, #4`.
- `bl #0x9d60` at 0x2b97d0 also writes x0 (return value of FUN_140009d60), but x0 is consumed
  by `sub x15, x0, x8` at 0x2b97e0 and overwritten at 0x2b97f8.
- RET at 0x2b9810 restores x29/x30, x19/x20 only (ldp at 0x2b9808/0x2b980c); it does not touch
  x0 => the RET returns what 0x2b97f8 computed.

3.3 [FACT] Register chain from param x1 to x0 at RET (full writer listing evidence).
Call site sets x1 = param_2: RVA 0x2b4500 `aa1603e1 mov x1, x22`; x0 = x21 (ctx);
RVA 0x2b4508 `94001464 bl #0x2b9698` (only BL caller in the whole image; 1 hit in BASE and SIGNED).
Inside the writer (x19 = ctx, x1 = param_2; all constants are `add rX, rY, #4` chains):
| RVA | insn | effect |
|---|---|---|
| 0x2b96b0 | add x13, x1, #4 | x13 = param_2+4 |
| 0x2b96b4 | add x14, x13, #4 | x14 = param_2+8 |
| 0x2b96e0 | add x13, x14, #4 | x13 = param_2+0xc |
| 0x2b9708 | add x13, x13, #4 | x13 = param_2+0x10 |
| 0x2b970c | add x14, x13, #4 | x14 = param_2+0x14 |
| 0x2b9720 | add x13, x14, #4 | x13 = param_2+0x18 |
| 0x2b9734 | add x14, x13, #4 | x14 = param_2+0x1c |
| 0x2b9738 | add x15, x14, #4 | x15 = param_2+0x20 |
| 0x2b9760 | add x14, x15, #4 | x14 = param_2+0x24 |
| 0x2b9778 | add x13, x14, #4 | x13 = param_2+0x28 |
| 0x2b9780 | add x20, x13, #4 | x20 = param_2+0x2c |
| 0x2b97dc | add x14, x20, #4 | x14 = param_2+0x30 |
| **0x2b97f8** | **add x0, x14, #4** | **x0 = param_2+0x34 (return value)** |
Cross-check that x14 = param_2+0x30 independently: the ts_hi store at 0x2b9804 is
`str w8, [x13, w10, uxtw #2]` with x9 = (x14 - x13)>>2 (0x2b97fc), i.e. it stores at x14;
the decompile writes ts_hi to param_2+0x30. Hence x14 = param_2+0x30 and the RET value is
param_2+0x34. [FACT - instruction chain + decompile lines 268342-268346]
Writer's other stores also land exactly on param_2+0x04 .. param_2+0x30, and decompile
line 268348 is `return param_2 + 0x34;` - consistent.

3.4 [FACT] Minimal correct change (capstone before/after).
- Site: RVA 0x2b97f8, file 0x2257f8 (= RVA - 0x94000).
- OLD: word 0x910011C0, bytes c0 11 00 91, capstone `add x0, x14, #4` -> x0 = param_2+0x34.
- NEW: word 0x910001C0, bytes c0 01 00 91, capstone `add x0, x14, #0` -> x0 = param_2+0x30.
- Encoding: ADD (immediate, 64-bit): 0x91000000 | (imm12<<10) | (Rn<<5) | Rd. imm12 4 -> 0,
  Rn=14, Rd=0. Exactly 1 byte changes: file 0x2257f9, 0x11 -> 0x01.
- Only x0 is affected; the instruction at 0x2b97fc uses x14 as a memory address for the
  ts_hi store, and the store still happens before RET (it is then overwritten by the next
  packet header - see 5.3).
- SIGNED has the identical old word/bytes at the identical offset.

3.5 [FACT] E3 is required for internal consistency (not optional cosmetics).
The new header declares count 11 => CP will consume 12 dwords (header + 11 payload) and
treat the following dword as the next packet header. Without E3 the caller starts the next
packet at param_2+0x34, so the dword at param_2+0x30 (ts_hi = (timestamp>>32), e.g. 0) would
be parsed as a packet header -> invalid/garbage header. E3 makes the next packet start at
param_2+0x30, overwriting ts_hi. [FACT - structural; runtime parser behaviour HYPOTHESIS 5.6]
Alternatives considered and rejected:
- Patching `add x14, x20, #4` at 0x2b97dc to #0 would also move param_2+0x30, corrupting the
  ts_hi store address and the decompiled layout; not minimal.
- Removing/nop-ing the ts_hi store changes more bytes and is E4 (optional, not recommended).
- There is no `add x0,x1,#0x34` instruction anywhere to patch.

================================================================================
4. PE layout, checksum, truncation (all FACT unless marked)
================================================================================
4.1 [FACT] Headers (both BASE and SIGNED).
- DOS e_lfanew = 0xf8; PE sig; Machine = 0xaa64 (ARM64); NumberOfSections = 10;
  SizeOfOptionalHeader = 0xf0; Magic = 0x20b (PE32+); SizeOfHeaders = 0x400;
  SectionAlignment = 0x1000; FileAlignment = 0x200.
- Optional header file offset = 0xf8 + 24 = 0x110.
- CheckSum field = OptionalHeader + 0x40 => file 0x150.
  BASE stored 0x002cd1db; SIGNED stored 0x002c8b8f.
- Data directory #4 (Security): OptionalHeader + 112 + 4*8 = +0x90 => file 0x1a0.
  BASE: (VirtualAddress=0x2c5400, Size=0x1e60).
  SIGNED: (VirtualAddress=0x2c5400, Size=0x900).
- Section table file offset = 0x110 + 0xf0 = 0x200; 10*40 = 0x190 bytes, ends at 0x390
  (< SizeOfHeaders 0x400).

4.2 [FACT] Section table (identical in both images).
| name | VirtualAddress | VirtualSize | RawPtr | RawSize | RawEnd |
|---|---|---|---|---|---|
| DxKmdAto | 0x00001000 | 0x000000cc | 0x00000400 | 0x00000200 | 0x00000600 |
| .text | 0x00002000 | 0x00147dfc | 0x00000600 | 0x00147e00 | 0x00148400 |
| .rdata | 0x0014a000 | 0x00053254 | 0x00148400 | 0x00053400 | 0x0019b800 |
| .data | 0x0019e000 | 0x000b91a8 | 0x0019b800 | 0x00028800 | 0x001c4000 |
| .pdata | 0x00258000 | 0x00005f88 | 0x001c4000 | 0x00006000 | 0x001ca000 |
| PAGE | 0x0025e000 | 0x000f7714 | 0x001ca000 | 0x000f7800 | 0x002c1800 |
| PAGEDATA | 0x00356000 | 0x00000e2c | 0x002c1800 | 0x00001000 | 0x002c2800 |
| INIT | 0x00357000 | 0x00001550 | 0x002c2800 | 0x00001600 | 0x002c3e00 |
| .rsrc | 0x00359000 | 0x00000508 | 0x002c3e00 | 0x00000600 | 0x002c4400 |
| .reloc | 0x0035a000 | 0x00000fcc | 0x002c4400 | 0x00001000 | 0x002c5400 |
- PAGE mapping used by E1/E2/E3: file = RVA - 0x25e000 + 0x1ca000 = RVA - 0x94000.
- Last raw section end = max(RawPtr+RawSize) = .reloc end = 0x2c5400.

4.3 [FACT] Overlay and file length.
- BASE length 0x2c7260 = 0x2c5400 + 0x1e60. Bytes at 0x2c5400:
  60 1e 00 00 00 02 02 00 30 82 1e 4f 06 09 2a 86 ... = WIN_CERTIFICATE:
  dwLength=0x1e60, wRevision=0x0200, wCertificateType=0x0002, then PKCS#7 DER (30 82 1e 4f).
  So the "unsigned" base still carries a certificate blob; its Security directory points to
  it. [FACT - bytes; whether it is a valid test signature: not verified, irrelevant]
- SIGNED length 0x2c5d00 = 0x2c5400 + 0x900, same structure, size 0x900.

4.4 [FACT] Base vs signed: code/data identical in [0, 0x2c5400).
Byte diff over the common mapped region shows exactly 4 differing bytes:
- file 0x150..0x151: base db d1, signed 8f 8b (CheckSum low half; high half 0x002c common).
- file 0x1a4..0x1a5: base 60 1e, signed 00 09 (Security directory Size low half:
  0x1e60 vs 0x0900).
Everything else in [0,0x2c5400) is byte-identical, including all three patch sites.
=> The base image is the signed original with a different overlay/cert-size and recomputed
   checksum. Cross-check conclusion: E1/E2/E3 old bytes in SIGNED are identical to BASE.

4.5 [FACT] Checksum method (independent + pefile; both validated on BASE and SIGNED).
- Algorithm (classic IMAGE_OPTIONAL_HEADER.CheckSum, same as
  gpu-qcdx-p2\verify_p2.py::pe_checksum and patch_p2.py):
  1) copy the buffer; 2) zero the 4 CheckSum bytes (file 0x150..0x153);
  3) if length is odd, append one 0x00; 4) sum all 16-bit little-endian words into a
  32-bit accumulator, folding carry after each add: s = (s & 0xFFFF) + (s >> 16);
  5) fold once more; 6) result = (s + file_length) & 0xFFFFFFFF.
- Independent implementation result on unmodified BASE: 0x002cd1db == stored 0x002cd1db.
  On SIGNED: 0x002c8b8f == stored. => both inputs are internally consistent, and the method
  is confirmed correct for this image.
- pefile 2024.8.26 cross-check: pefile.PE(data).generate_checksum() returns the same values
  (0x002cd1db / 0x002c8b8f).
- pefile.write() behaviour checked: forcing a different CheckSum and calling write() changes
  ONLY file 0x150..0x153 (4 bytes), nothing else. This is the safe method to store the new
  checksum (as patch_p2.py does, with a post-check that pefile changed nothing else).
- The exact new checksum value after patching is intentionally NOT computed here
  (no patched artifact is produced in T1; ds 3.5 marks it [H] and T2/T3 compute it).

4.6 [FACT] Truncation rule for the output image.
Output must be exactly 0x2c5400 bytes:
- The patch invalidates any existing Authenticode signature, and the project pipeline
  (gpu-qcdx-p2\patch_p2.py steps [6]/[7], verify_p2.py C3/C5) always strips the certificate:
  * assert Security directory is non-empty and cert start == last raw section end (0x2c5400);
  * assert cert end == file length (cert is the last thing in the file);
  * zero the 8-byte Security directory at file 0x1a0;
  * truncate the file to the cert start: new length = 0x2c5400;
  * recompute CheckSum over the truncated buffer and store at 0x150.
- Consequences the builder must verify: output size == 0x2c5400; Security directory bytes at
  file 0x1a0 == 00*8; bytes >= 0x2c5400 absent; all section raw data preserved; output
  CheckSum stored == independent recomputation == pefile generate_checksum.
- NOTE: for BASE the cert size is 0x1e60 (not 0x900 as in SIGNED); truncation removes 0x1e60
  bytes. Do not hardcode 0x900; take the value from the Security directory (but assert it is
  0x1e60 for this exact input, as p2 asserts constants for its input).

================================================================================
5. Constraints / expected diff / ring consistency / risks
================================================================================
5.1 [FACT] Exact expected diff whitelist vs BASE (patch applied, then cert stripped).
Only these bytes may differ; compare over [0, 0x2c5400) after normalizing/fixing length:
| file offset | old | new | meaning |
|---|---|---|---|
| 0x2256c9 | ad | 2d | E2: movz imm16 0x56F -> 0x16F (1 byte) |
| 0x2257f9 | 11 | 01 | E3: add x0,x14,#4 -> #0 (1 byte) |
| 0x225818 | 0c | 0b | E1: header count 12 -> 11 (byte 0 of literal) |
| 0x225819 | 80 | 00 | E1: header parity bit15 1 -> 0 (byte 1 of literal) |
| 0x150..0x153 | 0x002cd1db | recomputed | PE CheckSum field (whole dword rewritten) |
| 0x1a0..0x1a7 | 00 54 2c 00 60 1e 00 00 | 00 00 00 00 00 00 00 00 | Security directory zeroed |
| length | 0x2c7260 | 0x2c5400 | Authenticode overlay 0x1e60 bytes removed |
=> exactly 4 bytes of code/data change (E1 2 + E2 1 + E3 1), plus 4 checksum bytes, plus
   8 zeroed security-dir bytes, plus truncation. Anything else is a defect.
(For diffing, zero/normalize file 0x150..0x153 on both sides exactly like
 verify_p2.py / d6-gpu-s4 verify do; then require byte equality everywhere else.)

5.2 [FACT] What the patch changes functionally (summary of 1-3).
- dword0 of CP_ME_INIT: 0x70C8800C -> 0x70C8000B (count 12 -> 11).
- payload dword1 (param_2+4): 0x56F -> 0x16F (BIT10 cleared).
- writer return end: param_2+0x34 -> param_2+0x30, so ME_INIT is 12 dwords
  (header + 11 payload) instead of 13, and the next packet header lands on param_2+0x30.

5.3 [FACT -> HYPOTHESIS] Ring / WPTR / meta-length consistency.
CODE FACTS verified here:
- Total submission length is precomputed BEFORE the writer runs:
  RVA 0x2b42f8 `11003537 add w23, w9, #0xd` => the ME_INIT contribution is a hardcoded 0xd
  (13 dwords) regardless of what the writer returns.
  RVA 0x2b42fc..0x2b4304: `mov w1, w23; mov x0, x21; bl #0x1aa68` = reserve w23 dwords.
  RVA 0x2b430c: `add x25, x22, w23, uxtw #2` = fixed ring end pointer = base + w23*4.
  RVA 0x2b4308: x22 = returned buffer pointer = writer's param_2.
- Reservation helper FUN_14001aa68 (decompile lines ~18378-18431) advances the ring write
  index (ring+8) by param_2 dwords and returns ring_base + old_index*4; it does NOT look at
  the writer's return value.
- Kick FUN_14001a910 (decompile ~18310-18329) writes ring[+8] to MMIO 0x201c (CP_RB_WPTR).
  => WPTR depends only on the precomputed w23, not on E3.
- Trailer emitter FUN_14001d3e0 is called at RVA 0x2b45a4 with (ctx, current_ptr,
  param_3=2, param_4=w23, param_5=x25=end, param_6=0). In it: trailer_size =
  FUN_14001d3a8(ctx,2) = 4; gap = (end - current_ptr)>>2; if gap > 4 it emits ONE
  CP_NOP header word `count=(gap-4-1) | (parity | 0xe020)<<15` at current_ptr and fills the
  rest with DAT_14001d698, then writes the 4-dword trailer starting where the CP_NOP packet
  ended: [DAT_14001d69c (=0x70108003), (param_6&0xFFFF | param_4<<16 | 0x400) = 0x00250402,
  0, 0]. (decompile FUN_14001d3e0 lines 19993-20109 = ds Q:19975-20109).
- Arithmetic consequence:
  * BASE (return +0x34): packets = 13+3+12+2+3 = 33 dw, gap = w23-33; with w23=37: gap=4
    => no CP_NOP padding; trailer at d33..d36; ring = 37 dw.
  * PATCHED (return +0x30): packets = 12+3+12+2+3 = 32 dw, gap = 37-32 = 5
    => 1 dword CP_NOP padding at d32 (word 0x70108000 = type7/op 0x10/count 0/parity(count)=1),
    trailer at d33..d36 => ring still 37 dw, WPTR still 0x25, meta-length still
    `2 | 0x25<<16 | 0x400 = 0x00250402`. Exactly ds 3.4.
  * Consequence: ts_lo at param_2+0x2c remains and becomes payload dword 10 (kgsl "pad"); ts_hi at
    param_2+0x30 is written but then overwritten by the next packet header (0x70DF0001,
    CP_SET_PROTECTED_MODE) because the next emitter starts at the returned pointer. [FACT code]
PRIOR RUNTIME EVIDENCE (cited, not re-derived here): gpu5 kd dump shows BASE ring = 37 dw,
CP_RB_RPTR=CP_RB_WPTR=0x25, d32=0x70268000, d33..d36=70108003/00250402/0/0, d1=0x56F,
d11=ts_lo=0x277AD425 - ds section 1 table (ds L24-48). This supports w23=0x25 numerically.
HYPOTHESIS (runtime, unproven): A650 ucode accepts this exact ring after the patch, i.e.
(1) count 11 + parity + mask 0x16F accepted; (2) nonzero pad dword (ts_lo) not interpreted;
(3) CP_NOP count-0 padding at d32 accepted by the ROQ parser; (4) CP advances RPTR > 1.
These are the experiment's purpose; they cannot be proven by static analysis.

5.4 [FACT] Caller constraints (why E3 cannot silently break the submit length).
- The writer FUN_1402b9698 has exactly 1 caller: BL at RVA 0x2b4508 inside FUN_1402b4040
  (pdata function start 0x2b4040). Same in BASE and SIGNED.
- Call setup: 0x2b4500 mov x1,x22 (param_2 = reserved buffer pointer); 0x2b4504 mov x0,x21
  (param_1 = ctx); 0x2b4508 bl #0x2b9698.
- Return use: 0x2b450c reloads [ctx+0x1378]; 0x2b451c `mov x1, x0` feeds the returned pointer
  to FUN_1401de78; afterwards the chained emitters keep advancing the write pointer; the
  final trailer call uses the precomputed w23/x25, not the writer's return (5.3).
  => the return value is a write pointer only; changing +0x34 -> +0x30 moves subsequent
  packets by -1 dword and does not alter the reserved length/WPTR/meta-length. [FACT]

5.5 [FACT] Things that must NOT be changed (explicit warning).
- Do NOT patch RVA 0x2b4428 / file 0x220428 (`mov w11, #0x25`) as gm 2.3 "Tochka 4" proposes.
  That instruction is the loop count of the MMIO register init-list builder: the loop at
  RVA 0x2b442c..0x2b4440 (`ldr w9,[x10],#8; sub w11,w11,#1; ldr w8,[x8,w9,uxtw #2];
  stur w8,[x10,#-4]; cbnz w11`) copies 0x25 = 37 register (offset,value) pairs from the table
  at VA 0x19e440 into the init-list; it is NOT the ring size. The ring length is not a
  constant - it comes from w23 = ... + 0xd (0x2b42f8) and stays 0x25 after the patch.
  Patching 0x220428 would truncate the A650 register init list by one register and would not
  change the ring at all. [FACT - disasm + decompile of FUN_1402b4040]
- Do NOT change timestamp stores (E4): ds 3.3 optional E4 (`str wzr` for ts_lo, nop for
  ts_hi) is explicitly NOT recommended by ds 3.2/3.8; the minimal patch keeps them. The patch
  must not touch the size 0x25 / WPTR / trailer itself.
- Do NOT touch the literal's neighbours: 0x2b9814 is `nop` and 0x2b9818 is the only word
  changed in that literal; do not rewrite 4-byte word if only 2 bytes differ (keep the
  whitelist exact: 0x225818 and 0x225819 only).
- Do NOT modify BASE or SIGNED in place; output is a NEW file under the workspace.

5.6 [HYPOTHESIS] Risks / unproven runtime assumptions.
1. A650 ucode acceptance of count=11, parity bit15=0, mask 0x16F, nonzero pad (ts_lo):
   unproven; this is the experiment. If rejected, symptom likely stays "silent stop"
   (RPTR=1) or a fault appears.
2. CP ROQ parser acceptance of the CP_NOP(count=0) padding word 0x70108000 injected at d32:
   valid per PM4 type7 rules (ds 3.4, PM4 refs), runtime unproven.
3. ts_hi overwrite: relies on the next emitter actually writing the next header at the
   returned pointer. Verified code path always continues to the emitters after the writer
   call (FACT), and writes are same-thread program order, so the overwrite is deterministic.
   If a future/branch path skipped those emitters, a stale ts_hi would remain at +0x30 -
   not the case for this build.
4. Failure mode if CP stalls/faults on the GPU: GPU-side error can surface as a device
   start failure, TDR/0x117, or WHEA 0x124 (Arm SEA/SError) - SError is not catchable by SEH
   (KB 08); no dump may be written (KB 10). Runtime diagnosis is out of scope for T1.
5. Mask semantics: if A650 actually expects BIT10, the patch removes a feature the ucode
   needs; diagnostic test may be negative for the wrong reason. Revert path is byte-exact
   (restore 4 bytes + checksum + cert from BASE or rebuild from BASE SHA1).
6. Deployment: patched image has no valid signature; it must be test-signed/loaded by the
   on-device procedure (not part of T1/T2/T3); "unsigned" must not be installed as-is.
7. No static ambiguity found in E1/E2/E3 after the corrections; the only "unknown" is the
   A650 runtime behaviour above.

================================================================================
6. KB review (C:\elish-pc\work\kb\driver-guide) - reviewed and impact
================================================================================
Reviewed: INDEX.md, 00-MUST.md (full), 01-irql.md, 02-pnp.md, 06-power.md, 07-memory.md,
08-seh.md, 09-verifier.md, 10-diagnostics.md, 11-checklist.md (headings + relevant text).
| topic | impact of this patch / why |
|---|---|
| 00-MUST (all rules) | No API/IRQL/pool/threading change: patch is 4 bytes of constants/one immediate in existing code paths. Rule 14 (MMIO only when powered) unaffected - same MMIO reads/writes, same ring/Kick sequence. |
| 01-irql | The patched instructions execute at the same IRQL as before; no new waits, no paged-pool access, no pageable-code change (writer is already in PAGE). Not impacted. |
| 02-pnp (Start/Stop) | GPU start path submits the ring; if the patched ME_INIT makes CP stall, the observable symptom is on the Start/initialization path (device start failure / code 43), possibly slow start. The patch does not change PnP/IPR handling or Start structure. Relevant only as a risk model (0x9F/PnP lock if something blocks Start). |
| 06-power | No power-path change; ME_INIT content affects GPU init/resume state, but no power IRP/callback change. Not impacted; watch for power-transition symptoms only as a consequence of a GPU fault. |
| 07-memory | No allocation/mapping change; ring buffer is still written inside the same reserved 37 dw; no new dereference. Not impacted. |
| 08-seh | Relevant risk framing: if the GPU faults on the bad packet, ARM SError/Synchronous External Abort can escalate to WHEA 0x124 (P1=0x11/0x12) which SEH cannot catch; our patch adds no driver-side exception handling. Not a code-semantics change. |
| 09-verifier | Patch is data/format only (no DDI, no IRQL, no object lifetime change), so Driver Verifier/SDV concerns are minimal; the real constraint is image signing/loading of the patched binary (test-sign), which is outside the offline patch task. |
| 10-diagnostics | Use for runtime interpretation: expect no bugcheck on success; failure may show 0x124 (SEA/SError), 0x9F (power/PnP start), or TDR-like symptoms; Kernel-Power 41 may appear without a dump. Not affected by the patch itself. |
| 11-checklist | Authoring/self-check list; only the "verify before ship" spirit applies (byte-exact diff whitelist, checksum, revert plan). |
Not applicable: 03-threads, 04-wait-sync, 05-registry-file-io (no thread/wait/file/registry change).

================================================================================
7. Deviations from the reference documents (must-know for Lead/T2/T3)
================================================================================
D1. Task text / ds 3.3 / gm 2.3 E3 literal is wrong. There is NO `add x0,x1,#0x34`
    (word 0x9100D020) anywhere in BASE or SIGNED (0 hits; raw bytes absent). The actual
    instruction is `add x0,x14,#4` (word 0x910011C0) at RVA 0x2b97f8/file 0x2257f8 with
    x14 = param_2+0x30. ds's proposed NEW word 0x9100C020 is likewise absent.
    Correct minimal change: word 0x910011C0 -> 0x910001C0 (file 0x2257f9: 11 -> 01).
    The SEMANTICS stated by ds ("return param_2+0x30", 1 byte changed) is confirmed.
D2. gm 2.3 "Tochka 2" gives RVA 0x2b96a8 / file 0x2256a8 and `movz w8` - refuted. The real
    E2 site is RVA 0x2b96c8 / file 0x2256c8, word 0x5280ADEB = `mov w11,#0x56f`.
    File 0x2256a8 is `mov x19,x0` (0xAA0003F3); there is no 0x56F MOVZ there.
D3. gm 2.3 "Tochka 4" (patch file 0x220428 mov w11,#0x25 -> #0x24, "36 dword ring") is
    refuted and must NOT be applied: 0x2b4428 is the 37-entry register init-list copy loop,
    not the ring size (5.5). ds 3.4's conclusion - ring/WPTR/meta-length unchanged because
    the submit length is precomputed with +0xd and reserved before the writer - is confirmed
    by disassembly/decompile (5.3/5.4).
D4. gm 2.3 "Tochka 3" equals ds's optional E4 (suppress/nop ts stores) which ds explicitly
    does not recommend; the minimal patch keeps timestamp stores. Not part of T2.
D5. The only writer caller is BL at RVA 0x2b4508 in FUN_1402b4040; its return value is used
    purely as the next write pointer (0x2b451c `mov x1,x0` -> FUN_1401de78), never as a
    length. This makes E3 safe with respect to ring sizing. [FACT]
D6. ds 3.3's E2 search mask `(W & 0xFFFFFFE0) == 0x5280ADE0` is correct as a predicate and
    yields exactly 11 hits image-wide; only the one at 0x2b96c8 belongs to the writer.
    Note also that the image contains no 64-bit `movz xD,#0x56f` form (0 hits) - so a scan
    using only the 32-bit pattern is sufficient here, but listing all 11 matters because 10
    are log line-number constants (2.2).

================================================================================
8. Open questions / blockers
================================================================================
- No blocking ambiguity for E1/E2/E3: all three sites are byte-verified in BASE and SIGNED,
  semantics unambiguous, minimal encodings computed.
- Unproven (by design, runtime only): A650 ucode acceptance and the resulting ROQ RPTR
  progress (5.6). Also unproven: whether BIT10 was in fact the blocker; the patch is the
  diagnostic experiment for that.
- Nothing in T1 requires device/host/network access; all work was offline and read-only.

================================================================================
9. Raw evidence highlights (verbatim scan output; full file notes\scan_out.txt)
================================================================================
- base   len=0x2c7260 sha1=ca149837c143a4177421ebd315c02228cef2cd2a
- signed len=0x2c5d00 sha1=460a6adb796e9cb3cc41595af2aa985fe90e14f0
- base   checksum field @file 0x150; calc=0x002cd1db  match=True
- signed checksum field @file 0x150; calc=0x002c8b8f  match=True
- base   secdir=(0x2c5400,0x1e60) raw_end=0x2c5400 ; signed secdir=(0x2c5400,0x900)
- base/signed diff in common mapped region: 4 bytes (0x150..0x151, 0x1a4..0x1a5)
- E1 base   file 0x225818 bytes=0c 80 c8 70 word=0x70c8800c (sec PAGE)
- E1 base   occurrences of word 0x70C8800C: 1
- E1 base   LDR-literal xrefs to RVA 0x2b9818: 1 -> rva 0x2b96ac / file 0x2256ac / word 0x18000b6c
- E2 base   MOVZ w,#0x56f hits: 11; writer range hits: 1 -> file 0x2256c8 word 0x5280adeb Rd=w11
- E2/MOVZ x,#0x56f: 0 hits (both images)
- E3 base   word 0x9100D020 hits: 0 (raw byte find: none); same for signed
- E3 base   only ADD x0,xN,#imm in writer range: file 0x2257f8 rva 0x2b97f8 word 0x910011c0 add x0,x14,#4
- BL callers of RVA 0x2b9698: 1 -> rva 0x2b4508 / file 0x220508 / word 0x94001464
- capstone: 0x5280adeb -> mov w11,#0x56f ; 0x52802deb -> mov w11,#0x16f
- capstone: 0x910011c0 -> add x0,x14,#4 ; 0x910001c0 -> add x0,x14,#0
- changed bytes E2: file 0x2256c9 ad->2d ; E3: file 0x2257f9 11->01 ;
  E1: file 0x225818 0c->0b and 0x225819 80->00
