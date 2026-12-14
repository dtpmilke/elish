// p1f cave (RVA 0x355720). x0=ctx on entry, returns w0 (1 ok / 0 fail) in place of bl 0x1d0b0 @0x2b45d8
// bl targets are placeholders (reloc, 0x94000000) -- build_p1f.py fills them via bl() and checks.
.text
cave:
  stp x29, x30, [sp, #-0x20]!
  mov x29, sp
  stp x19, x20, [sp, #0x10]
  mov x19, x0
  bl w_idle1                 // 0x1d0b0: wait RPTR + idle after ME_INIT
  cbz w0, Lret               // timeout -> 0
  ldr x8, [x19, #0x1080]
  tbz w8, #13, Lone          // ZAP not required (same gating as original 0x2b4ed8)
  ldr w9, [x19, #0x15c8]
  tbnz w9, #0, Lzap          // original 0x2b4ecc: [15c8]&1 -> load regardless of bit14
  tbnz w8, #14, Lsec         // already loaded -> skip
Lzap:
  mov x0, x19
  bl w_zap                   // 0x2b9068: load ZAP, sets bit14 on success
  cbz w0, Lone               // ZAP failed: no packet, return success of idle
Lsec:
  ldr x8, [x19, #0x1080]
  tbz w8, #13, Lone
  tbz w8, #14, Lone
  mov x0, x19
  mov w1, #2
  bl w_tail                  // 0x1d3a8
  add w20, w0, #2
  mov x0, x19
  mov w1, w20
  bl w_resv                  // 0x1aa68
  cbz x0, Lfail
  movz w8, #0x0001
  movk w8, #0x70e6, lsl #16
  stp w8, wzr, [x0]
  str wzr, [x19, #0x1180]
  add x1, x0, #8
  add x4, x0, w20, uxtw #2
  mov w3, w20
  mov w2, #2
  mov w5, #0
  mov x0, x19
  bl w_fill                  // 0x1d3e0
  mov x0, x19
  bl w_wptr                  // 0x1a910
  cbz w0, Lfail
  mov x0, x19
  bl w_idle2                 // 0x1d0b0
Lret:
  ldp x19, x20, [sp, #0x10]
  ldp x29, x30, [sp], #0x20
  ret
Lone:
  mov w0, #1
  b Lret
Lfail:
  mov w0, #0
  b Lret
