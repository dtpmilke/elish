ARM64 Capstone listing; RVAs relative to QCDX;
work/runs/hfi1r9/candidate/qcdxkm8250.signed.sys
b8c2e307f09e26a35fca7690f8d31b6a4d575e8dd78000c1c3f264a5ecc7dced

Callbacks, IRQ listener registration
000af348  041c8052  mov     w4, #0xe0
000af34c  e31b8052  mov     w3, #0xdf
000af350  c21b8052  mov     w2, #0xde
000af354  e103172a  mov     w1, w23
000af358  60f98052  mov     w0, #0x7cb
000af35c  7185fd97  bl      #0x10920
000af360  38000014  b       #0xaf440
000af364  08008452  mov     w8, #0x2000
000af368  e80300b9  str     w8, [sp]
000af36c  08009052  mov     w8, #0x8000
000af370  e80b00b9  str     w8, [sp, #8]
000af374  0880a052  mov     w8, #0x4000000
000af378  09008852  mov     w9, #0x4000
000af37c  e81300b9  str     w8, [sp, #0x10]
000af380  888a57b9  ldr     w8, [x20, #0x1788]
000af384  e90700b9  str     w9, [sp, #4]
000af388  09008252  mov     w9, #0x1000
000af38c  e90f00b9  str     w9, [sp, #0xc]
000af390  09150011  add     w9, w8, #5
000af394  3f210071  cmp     w9, #8
000af398  42040054  b.hs    #0xaf420
000af39c  13008052  mov     w19, #0
000af3a0  fa030091  mov     x26, sp
000af3a4  9bffff90  adrp    x27, #0x9f000
000af3a8  555b73b8  ldr     w21, [x26, w19, uxtw #2]
000af3ac  07048052  mov     w7, #0x20
000af3b0  06008052  mov     w6, #0
000af3b4  e50318aa  mov     x5, x24
000af3b8  040080d2  mov     x4, #0
000af3bc  e203152a  mov     w2, w21
000af3c0  63831d91  add     x3, x27, #0x760
000af3c4  e103172a  mov     w1, w23
000af3c8  20008052  mov     w0, #1
000af3cc  05eaff97  bl      #0xa9be0
000af3d0  888a57b9  ldr     w8, [x20, #0x1788]
000af3d4  205b28f8  str     x0, [x25, w8, uxtw #3]
000af3d8  000100b4  cbz     x0, #0xaf3f8
000af3dc  888a57b9  ldr     w8, [x20, #0x1788]
000af3e0  73060011  add     w19, w19, #1
000af3e4  7f160071  cmp     w19, #5
000af3e8  09050011  add     w9, w8, #1

Dispatch registered callback
0009f760  f353bea9  stp     x19, x20, [sp, #-0x20]!
0009f764  f50b00f9  str     x21, [sp, #0x10]
0009f768  fd7bbfa9  stp     x29, x30, [sp, #-0x10]!
0009f76c  fd030091  mov     x29, sp
0009f770  f403002a  mov     w20, w0
0009f774  010300b4  cbz     x1, #0x9f7d4
0009f778  330040b9  ldr     w19, [x1]
0009f77c  7f2e0071  cmp     w19, #0xb
0009f780  aa020054  b.ge    #0x9f7d4
0009f784  7f2e0071  cmp     w19, #0xb
0009f788  73b29f1a  csel    w19, w19, wzr, lt
0009f78c  9f2203d5  csdb    
0009f790  687e4093  sxtw    x8, w19
0009f794  093280d2  mov     x9, #0x190
0009f798  0a7d099b  mul     x10, x8, x9
0009f79c  0b0c0090  adrp    x11, #0x21f000
0009f7a0  69811691  add     x9, x11, #0x5a0
0009f7a4  28020058  ldr     x8, #0x9f7e8
0009f7a8  2801088b  add     x8, x9, x8
0009f7ac  556968f8  ldr     x21, [x10, x8]
0009f7b0  350100b4  cbz     x21, #0x9f7d4
0009f7b4  480500f0  adrp    x8, #0x14a000
0009f7b8  08c942f9  ldr     x8, [x8, #0x590]
0009f7bc  ef0315aa  mov     x15, x21
0009f7c0  00013fd6  blr     x8
0009f7c4  02008052  mov     w2, #0
0009f7c8  e103142a  mov     w1, w20
0009f7cc  e003132a  mov     w0, w19
0009f7d0  a0023fd6  blr     x21
0009f7d4  fd7bc1a8  ldp     x29, x30, [sp], #0x10
0009f7d8  f50b40f9  ldr     x21, [sp, #0x10]
0009f7dc  f353c2a8  ldp     x19, x20, [sp], #0x20
0009f7e0  c0035fd6  ret     

Type and IRQL gate
000e2f30  f353bea9  stp     x19, x20, [sp, #-0x20]!
000e2f34  f55b01a9  stp     x21, x22, [sp, #0x10]
000e2f38  fd7bbfa9  stp     x29, x30, [sp, #-0x10]!
000e2f3c  fd030091  mov     x29, sp
000e2f40  48030090  adrp    x8, #0x14a000
000e2f44  080940f9  ldr     x8, [x8, #0x10]
000e2f48  f403002a  mov     w20, w0
000e2f4c  f503012a  mov     w21, w1
000e2f50  f603022a  mov     w22, w2
000e2f54  13008052  mov     w19, #0
000e2f58  00013fd6  blr     x8
000e2f5c  081c0053  uxtb    w8, w0
000e2f60  1f090071  cmp     w8, #2
000e2f64  69000054  b.ls    #0xe2f70
000e2f68  b3008052  mov     w19, #5
000e2f6c  1f000014  b       #0xe2fe8
000e2f70  9f2e0071  cmp     w20, #0xb
000e2f74  88b29f1a  csel    w8, w20, wzr, lt
000e2f78  097d4093  sxtw    x9, w8
000e2f7c  0a6383d2  mov     x10, #0x1b18
000e2f80  2a7d0a9b  mul     x10, x9, x10
000e2f84  e80900d0  adrp    x8, #0x220000
000e2f88  08d10391  add     x8, x8, #0xf4
000e2f8c  496968b8  ldr     w9, [x10, x8]
000e2f90  680500f0  adrp    x8, #0x191000
000e2f94  08813d91  add     x8, x8, #0xf60
000e2f98  3f4d0071  cmp     w9, #0x13
000e2f9c  eaa3891a  csel    w10, wzr, w9, ge
000e2fa0  09d96ab8  ldr     w9, [x8, w10, sxtw #2]
000e2fa4  3f090071  cmp     w9, #2
000e2fa8  80010054  b.eq    #0xe2fd8
000e2fac  3f0d0071  cmp     w9, #3
000e2fb0  a0000054  b.eq    #0xe2fc4
000e2fb4  3f110071  cmp     w9, #4
000e2fb8  81010054  b.ne    #0xe2fe8
000e2fbc  13008052  mov     w19, #0
000e2fc0  0a000014  b       #0xe2fe8
000e2fc4  e203162a  mov     w2, w22
000e2fc8  e103152a  mov     w1, w21
000e2fcc  e003142a  mov     w0, w20
000e2fd0  c0170094  bl      #0xe8ed0
000e2fd4  04000014  b       #0xe2fe4
000e2fd8  e103152a  mov     w1, w21
000e2fdc  e003142a  mov     w0, w20
000e2fe0  a2470094  bl      #0xf4e68
000e2fe4  f303002a  mov     w19, w0
000e2fe8  e003132a  mov     w0, w19
000e2fec  fd7bc1a8  ldp     x29, x30, [sp], #0x10
000e2ff0  f55b41a9  ldp     x21, x22, [sp, #0x10]
000e2ff4  f353c2a8  ldp     x19, x20, [sp], #0x20
000e2ff8  c0035fd6  ret     
000e2ffc  00000000  udf     #0

Delivery to all display handles
000f4e68  fd7bbca9  stp     x29, x30, [sp, #-0x40]!
000f4e6c  f35301a9  stp     x19, x20, [sp, #0x10]
000f4e70  f55b02a9  stp     x21, x22, [sp, #0x20]
000f4e74  f71b00f9  str     x23, [sp, #0x30]
000f4e78  fd030091  mov     x29, sp
000f4e7c  6134fc97  bl      #0x2000
000f4e80  ffc302d1  sub     sp, sp, #0xb0
000f4e84  3f001172  tst     w1, #0x8000
000f4e88  ea079f1a  cset    w10, ne
000f4e8c  48011f32  orr     w8, w10, #2
000f4e90  3f001272  tst     w1, #0x4000
000f4e94  4b01881a  csel    w11, w10, w8, eq
000f4e98  68011e32  orr     w8, w11, #4
000f4e9c  3f001372  tst     w1, #0x2000
000f4ea0  6a01881a  csel    w10, w11, w8, eq
000f4ea4  48011c32  orr     w8, w10, #0x10
000f4ea8  3f001472  tst     w1, #0x1000
000f4eac  5501881a  csel    w21, w10, w8, eq
000f4eb0  f303002a  mov     w19, w0
000f4eb4  16008052  mov     w22, #0
000f4eb8  4100d036  tbz     w1, #0x1a, #0xf4ec0
000f4ebc  bf050094  bl      #0xf65b8
000f4ec0  75010034  cbz     w21, #0xf4eec
000f4ec4  7f2e0071  cmp     w19, #0xb
000f4ec8  68b29f1a  csel    w8, w19, wzr, lt
000f4ecc  690700d0  adrp    x9, #0x1e2000
000f4ed0  29c10c91  add     x9, x9, #0x330
000f4ed4  0a7d4093  sxtw    x10, w8
000f4ed8  086383d2  mov     x8, #0x1b18
000f4edc  34796af8  ldr     x20, [x9, x10, lsl #3]
000f4ee0  4b7d089b  mul     x11, x10, x8
000f4ee4  540100b5  cbnz    x20, #0xf4f0c
000f4ee8  56008052  mov     w22, #2
000f4eec  e003162a  mov     w0, w22
000f4ef0  ffc30291  add     sp, sp, #0xb0
000f4ef4  4b34fc97  bl      #0x2020
000f4ef8  f71b40f9  ldr     x23, [sp, #0x30]
000f4efc  f55b42a9  ldp     x21, x22, [sp, #0x20]
000f4f00  f35341a9  ldp     x19, x20, [sp, #0x10]
000f4f04  fd7bc4a8  ldp     x29, x30, [sp], #0x40
000f4f08  c0035fd6  ret     
000f4f0c  e8130091  add     x8, sp, #4
000f4f10  09810291  add     x9, x8, #0xa0
000f4f14  1f7d81a8  stp     xzr, xzr, [x8], #0x10
000f4f18  1f0109eb  cmp     x8, x9
000f4f1c  c1ffff54  b.ne    #0xf4f14
000f4f20  1f0100f9  str     xzr, [x8]
000f4f24  1f0900b9  str     wzr, [x8, #8]
000f4f28  f5000836  tbz     w21, #1, #0xf4f44
000f4f2c  68090090  adrp    x8, #0x220000
000f4f30  08011391  add     x8, x8, #0x4c0
000f4f34  696968b8  ldr     w9, [x11, x8]
000f4f38  69008036  tbz     w9, #0x10, #0xf4f44
000f4f3c  e003132a  mov     w0, w19
000f4f40  600a0094  bl      #0xf78c0
000f4f44  13008052  mov     w19, #0
000f4f48  57008052  mov     w23, #2
000f4f4c  88be40b9  ldr     w8, [x20, #0xbc]
000f4f50  1f090071  cmp     w8, #2
000f4f54  0831971a  csel    w8, w8, w23, lo
000f4f58  7f02086b  cmp     w19, w8
000f4f5c  82fcff54  b.hs    #0xf4eec
000f4f60  687e40d3  ubfx    x8, x19, #0, #0x20
000f4f64  f50300b9  str     w21, [sp]
000f4f68  090d0091  add     x9, x8, #3
000f4f6c  807a69f8  ldr     x0, [x20, x9, lsl #3]
000f4f70  e2030091  mov     x2, sp
000f4f74  81028052  mov     w1, #0x14
000f4f78  062e0094  bl      #0x100790
000f4f7c  73060011  add     w19, w19, #1
000f4f80  f3ffff17  b       #0xf4f4c

Handle validation and opcode dispatch
00100790  fd7bbba9  stp     x29, x30, [sp, #-0x50]!
00100794  f35301a9  stp     x19, x20, [sp, #0x10]
00100798  f55b02a9  stp     x21, x22, [sp, #0x20]
0010079c  f76303a9  stp     x23, x24, [sp, #0x30]
001007a0  f92300f9  str     x25, [sp, #0x40]
001007a4  fd030091  mov     x29, sp
001007a8  1606fc97  bl      #0x2000
001007ac  ff4309d1  sub     sp, sp, #0x250
001007b0  f90300aa  mov     x25, x0
001007b4  f50302aa  mov     x21, x2
001007b8  16008052  mov     w22, #0
001007bc  355300b4  cbz     x21, #0x101220
001007c0  195300b4  cbz     x25, #0x101220
001007c4  383f48d3  ubfx    x24, x25, #8, #8
001007c8  1f2f0071  cmp     w24, #0xb
001007cc  e90800d0  adrp    x9, #0x21e000
001007d0  2b010e91  add     x11, x9, #0x380
001007d4  08339f1a  csel    w8, w24, wzr, lo
001007d8  341f0012  and     w20, w25, #0xff
001007dc  6c5968f8  ldr     x12, [x11, w8, uxtw #3]
001007e0  2a7f50d3  ubfx    x10, x25, #0x10, #0x10
001007e4  9f0100f1  cmp     x12, #0
001007e8  0e1b4b7a  ccmp    w24, #0xb, #0xe, ne
001007ec  8e3a427a  ccmp    w20, #2, #0xe, lo
001007f0  82510054  b.hs    #0x101220
001007f4  695978f8  ldr     x9, [x11, w24, uxtw #3]
001007f8  495100b4  cbz     x9, #0x101220
001007fc  887e40d3  ubfx    x8, x20, #0, #0x20
00100800  0eb180d2  mov     x14, #0x588
00100804  08250e9b  madd    x8, x8, x14, x9
00100808  172100b1  adds    x23, x8, #8
0010080c  4e19447a  ccmp    w10, #4, #0xe, ne
00100810  82500054  b.hs    #0x101220
00100814  897e40d3  ubfx    x9, x20, #0, #0x20
00100818  685978f8  ldr     x8, [x11, w24, uxtw #3]
0010081c  cd0080d2  mov     x13, #6
00100820  2a290d9b  madd    x10, x9, x13, x10
00100824  8e1d80d2  mov     x14, #0xec
00100828  49210e9b  madd    x9, x10, x14, x8
0010082c  33910291  add     x19, x9, #0xa4
00100830  934f00b4  cbz     x19, #0x101220
00100834  2a040051  sub     w10, w1, #1
00100838  5f590071  cmp     w10, #0x16
0010083c  e84e0054  b.hi    #0x101218
00100840  49500010  adr     x9, #0x101248
00100844  2859aab8  ldrsw   x8, [x9, w10, uxtw #2]
00100848  69340010  adr     x9, #0x100ed4
0010084c  2809088b  add     x8, x9, x8, lsl #2
00100850  00011fd6  br      x8

Opcode 0x14 and exact event selector
00101138  b40240b9  ldr     w20, [x21]
0010113c  33008052  mov     w19, #1
00101140  f503142a  mov     w21, w20
00101144  14070034  cbz     w20, #0x101224
00101148  7f02146a  tst     w19, w20
0010114c  c0000054  b.eq    #0x101164
00101150  e103132a  mov     w1, w19
00101154  e00319aa  mov     x0, x25
00101158  0a120094  bl      #0x105980
0010115c  400000b4  cbz     x0, #0x101164
00101160  cc63ff97  bl      #0xda090
00101164  b57e0153  lsr     w21, w21, #1
00101168  737a1f53  lsl     w19, w19, #1
0010116c  f5feff35  cbnz    w21, #0x101148
00101170  2d000014  b       #0x101224

Event lookup
00105980  f30f1ff8  str     x19, [sp, #-0x10]!
00105984  fd7bbfa9  stp     x29, x30, [sp, #-0x10]!
00105988  fd030091  mov     x29, sp
0010598c  0a3c48d3  ubfx    x10, x0, #8, #8
00105990  5f2d0071  cmp     w10, #0xb
00105994  0b1c0012  and     w11, w0, #0xff
00105998  42040054  b.hs    #0x105a20
0010599c  c80800b0  adrp    x8, #0x21e000
001059a0  08010e91  add     x8, x8, #0x380
001059a4  0a796af8  ldr     x10, [x8, x10, lsl #3]
001059a8  5f0100f1  cmp     x10, #0
001059ac  6e19427a  ccmp    w11, #2, #0xe, ne
001059b0  82030054  b.hs    #0x105a20
001059b4  090380d2  mov     x9, #0x18
001059b8  687d40d3  ubfx    x8, x11, #0, #0x20
001059bc  0829099b  madd    x8, x8, x9, x10
001059c0  09c12c91  add     x9, x8, #0xb30
001059c4  e90200b4  cbz     x9, #0x105a20
001059c8  3f040071  cmp     w1, #1
001059cc  60020054  b.eq    #0x105a18
001059d0  28080051  sub     w8, w1, #2
001059d4  1f791e72  tst     w8, #0xfffffffd
001059d8  c0010054  b.eq    #0x105a10
001059dc  3f400071  cmp     w1, #0x10
001059e0  40010054  b.eq    #0x105a08
001059e4  130080d2  mov     x19, #0
001059e8  06118052  mov     w6, #0x88
001059ec  e5108052  mov     w5, #0x87
001059f0  c4108052  mov     w4, #0x86
001059f4  a3108052  mov     w3, #0x85
001059f8  82108052  mov     w2, #0x84
001059fc  a0d68052  mov     w0, #0x6b5
00105a00  d82bfc97  bl      #0x10960
00105a04  08000014  b       #0x105a24
00105a08  330540f9  ldr     x19, [x9, #8]
00105a0c  06000014  b       #0x105a24
00105a10  330140f9  ldr     x19, [x9]
00105a14  04000014  b       #0x105a24
00105a18  330940f9  ldr     x19, [x9, #0x10]
00105a1c  02000014  b       #0x105a24
00105a20  130080d2  mov     x19, #0
00105a24  e00313aa  mov     x0, x19
00105a28  fd7bc1a8  ldp     x29, x30, [sp], #0x10
00105a2c  f30741f8  ldr     x19, [sp], #0x10
00105a30  c0035fd6  ret     

KeSetEvent in IRQ completion
000da090  f353bfa9  stp     x19, x20, [sp, #-0x10]!
000da094  fd7bbfa9  stp     x29, x30, [sp, #-0x10]!
000da098  fd030091  mov     x29, sp
000da09c  f30300aa  mov     x19, x0
000da0a0  330100b5  cbnz    x19, #0xda0c4
000da0a4  c5118052  mov     w5, #0x8e
000da0a8  a4118052  mov     w4, #0x8d
000da0ac  83118052  mov     w3, #0x8c
000da0b0  62118052  mov     w2, #0x8b
000da0b4  41118052  mov     w1, #0x8a
000da0b8  a0828052  mov     w0, #0x415
000da0bc  19dafc97  bl      #0x10920
000da0c0  1f000014  b       #0xda13c
000da0c4  88030090  adrp    x8, #0x14a000
000da0c8  080940f9  ldr     x8, [x8, #0x10]
000da0cc  00013fd6  blr     x8
000da0d0  081c0053  uxtb    w8, w0
000da0d4  1f090071  cmp     w8, #2
000da0d8  c9010054  b.ls    #0xda110
000da0dc  88030090  adrp    x8, #0x14a000
000da0e0  080940f9  ldr     x8, [x8, #0x10]
000da0e4  00013fd6  blr     x8
000da0e8  67128052  mov     w7, #0x93
000da0ec  46128052  mov     w6, #0x92
000da0f0  011c0053  uxtb    w1, w0
000da0f4  40838052  mov     w0, #0x41a
000da0f8  25128052  mov     w5, #0x91
000da0fc  04128052  mov     w4, #0x90
000da100  e3118052  mov     w3, #0x8f
000da104  42008052  mov     w2, #2
000da108  06dafc97  bl      #0x10920
000da10c  0c000014  b       #0xda13c
000da110  74030094  bl      #0xdaee0
000da114  88030090  adrp    x8, #0x14a000
000da118  089941f9  ldr     x8, [x8, #0x330]
000da11c  f40300aa  mov     x20, x0
000da120  02008052  mov     w2, #0
000da124  01008052  mov     w1, #0
000da128  e00313aa  mov     x0, x19
000da12c  00013fd6  blr     x8
000da130  740000b4  cbz     x20, #0xda13c
000da134  28008052  mov     w8, #1
000da138  884200b9  str     w8, [x20, #0x40]
000da13c  fd7bc1a8  ldp     x29, x30, [sp], #0x10
000da140  f353c1a8  ldp     x19, x20, [sp], #0x10
000da144  c0035fd6  ret     

Secondary setter
000d9bf0  f30f1ff8  str     x19, [sp, #-0x10]!
000d9bf4  fd7bbfa9  stp     x29, x30, [sp, #-0x10]!
000d9bf8  fd030091  mov     x29, sp
000d9bfc  f30300aa  mov     x19, x0
000d9c00  530100b5  cbnz    x19, #0xd9c28
000d9c04  05098052  mov     w5, #0x48
000d9c08  e4088052  mov     w4, #0x47
000d9c0c  c3088052  mov     w3, #0x46
000d9c10  a2088052  mov     w2, #0x45
000d9c14  81088052  mov     w1, #0x44
000d9c18  40558052  mov     w0, #0x2aa
000d9c1c  41dbfc97  bl      #0x10920
000d9c20  40008052  mov     w0, #2
000d9c24  1d000014  b       #0xd9c98
000d9c28  880300b0  adrp    x8, #0x14a000
000d9c2c  080940f9  ldr     x8, [x8, #0x10]
000d9c30  00013fd6  blr     x8
000d9c34  081c0053  uxtb    w8, w0
000d9c38  1f090071  cmp     w8, #2
000d9c3c  e9010054  b.ls    #0xd9c78
000d9c40  880300b0  adrp    x8, #0x14a000
000d9c44  080940f9  ldr     x8, [x8, #0x10]
000d9c48  00013fd6  blr     x8
000d9c4c  a7098052  mov     w7, #0x4d
000d9c50  86098052  mov     w6, #0x4c
000d9c54  011c0053  uxtb    w1, w0
000d9c58  00568052  mov     w0, #0x2b0
000d9c5c  65098052  mov     w5, #0x4b
000d9c60  44098052  mov     w4, #0x4a
000d9c64  23098052  mov     w3, #0x49
000d9c68  42008052  mov     w2, #2
000d9c6c  2ddbfc97  bl      #0x10920
000d9c70  a0008052  mov     w0, #5
000d9c74  09000014  b       #0xd9c98
000d9c78  880300b0  adrp    x8, #0x14a000
000d9c7c  089941f9  ldr     x8, [x8, #0x330]
000d9c80  02008052  mov     w2, #0
000d9c84  01008052  mov     w1, #0
000d9c88  e00313aa  mov     x0, x19
000d9c8c  00013fd6  blr     x8
000d9c90  1f000071  cmp     w0, #0
000d9c94  e0139f1a  csel    w0, wzr, wzr, ne
000d9c98  fd7bc1a8  ldp     x29, x30, [sp], #0x10
000d9c9c  f30741f8  ldr     x19, [sp], #0x10
000d9ca0  c0035fd6  ret     

KeClearEvent wrapper
000d9ca8  f353bfa9  stp     x19, x20, [sp, #-0x10]!
000d9cac  fd7bbfa9  stp     x29, x30, [sp, #-0x10]!
000d9cb0  fd030091  mov     x29, sp
000d9cb4  f30300aa  mov     x19, x0
000d9cb8  14008052  mov     w20, #0
000d9cbc  530100b5  cbnz    x19, #0xd9ce4
000d9cc0  450a8052  mov     w5, #0x52
000d9cc4  240a8052  mov     w4, #0x51
000d9cc8  030a8052  mov     w3, #0x50
000d9ccc  e2098052  mov     w2, #0x4f
000d9cd0  c1098052  mov     w1, #0x4e
000d9cd4  205b8052  mov     w0, #0x2d9
000d9cd8  12dbfc97  bl      #0x10920
000d9cdc  54008052  mov     w20, #2
000d9ce0  19000014  b       #0xd9d44
000d9ce4  880300b0  adrp    x8, #0x14a000
000d9ce8  080940f9  ldr     x8, [x8, #0x10]
000d9cec  00013fd6  blr     x8
000d9cf0  081c0053  uxtb    w8, w0
000d9cf4  1f090071  cmp     w8, #2
000d9cf8  e9010054  b.ls    #0xd9d34
000d9cfc  880300b0  adrp    x8, #0x14a000
000d9d00  080940f9  ldr     x8, [x8, #0x10]
000d9d04  00013fd6  blr     x8
000d9d08  e70a8052  mov     w7, #0x57
000d9d0c  c60a8052  mov     w6, #0x56
000d9d10  011c0053  uxtb    w1, w0
000d9d14  e05b8052  mov     w0, #0x2df
000d9d18  a50a8052  mov     w5, #0x55
000d9d1c  840a8052  mov     w4, #0x54
000d9d20  630a8052  mov     w3, #0x53
000d9d24  42008052  mov     w2, #2
000d9d28  fedafc97  bl      #0x10920
000d9d2c  b4008052  mov     w20, #5
000d9d30  05000014  b       #0xd9d44
000d9d34  880300b0  adrp    x8, #0x14a000
000d9d38  089940f9  ldr     x8, [x8, #0x130]
000d9d3c  e00313aa  mov     x0, x19
000d9d40  00013fd6  blr     x8
000d9d44  e003142a  mov     w0, w20
000d9d48  fd7bc1a8  ldp     x29, x30, [sp], #0x10
000d9d4c  f353c1a8  ldp     x19, x20, [sp], #0x10
000d9d50  c0035fd6  ret     

Event/poll choice; loop and flags
000f3eb4  e8a30091  add     x8, sp, #0x28
000f3eb8  1f7d00a9  stp     xzr, xzr, [x8]
000f3ebc  df021a72  tst     w22, #0x40
000f3ec0  1f7d01a9  stp     xzr, xzr, [x8, #0x10]
000f3ec4  db220853  ubfx    w27, w22, #8, #1
000f3ec8  1f7d02a9  stp     xzr, xzr, [x8, #0x20]
000f3ecc  4b008052  mov     w11, #2
000f3ed0  1f7d03a9  stp     xzr, xzr, [x8, #0x30]
000f3ed4  28c341b9  ldr     w8, [x25, #0x1c0]
000f3ed8  2d008052  mov     w13, #1
000f3edc  f7230139  strb    w23, [sp, #0x48]
000f3ee0  17098052  mov     w23, #0x48
000f3ee4  ffe30629  stp     wzr, w24, [sp, #0x34]
000f3ee8  f32300f9  str     x19, [sp, #0x40]
000f3eec  e82b00b9  str     w8, [sp, #0x28]
000f3ef0  08098052  mov     w8, #0x48
000f3ef4  f813881a  csel    w24, wzr, w8, ne
000f3ef8  f71700b9  str     w23, [sp, #0x14]
000f3efc  f8df0929  stp     w24, w23, [sp, #0x4c]
000f3f00  fb3300b9  str     w27, [sp, #0x30]
000f3f04  b6002837  tbnz    w22, #5, #0xf3f18
000f3f08  28db41b9  ldr     w8, [x25, #0x1d8]
000f3f0c  68000035  cbnz    w8, #0xf3f18
000f3f10  09008052  mov     w9, #0
000f3f14  02000014  b       #0xf3f1c
000f3f18  29008052  mov     w9, #1
000f3f1c  e813762a  mvn     w8, w22, lsr #4
000f3f20  0801090a  and     w8, w8, w9
000f3f24  e95f40b9  ldr     w9, [sp, #0x5c]
000f3f28  df021372  tst     w22, #0x2000
000f3f2c  e82f00b9  str     w8, [sp, #0x2c]
000f3f30  33010032  orr     w19, w9, #1
000f3f34  c9320c53  ubfx    w9, w22, #0xc, #1
000f3f38  f35f00b9  str     w19, [sp, #0x5c]
000f3f3c  6811891a  csel    w8, w11, w9, ne
000f3f40  0a01092a  orr     w10, w8, w9
000f3f44  6a000035  cbnz    w10, #0xf3f50
000f3f48  a8c240b9  ldr     w8, [x21, #0xc0]
000f3f4c  02000014  b       #0xf3f54
000f3f50  e8030a2a  mov     w8, w10
000f3f54  0c010a2a  orr     w12, w8, w10
000f3f58  28d741b9  ldr     w8, [x25, #0x1d4]
000f3f5c  f95740b9  ldr     w25, [sp, #0x54]
000f3f60  ec2300b9  str     w12, [sp, #0x20]
000f3f64  1a008052  mov     w26, #0
000f3f68  4e0900f0  adrp    x14, #0x21e000
000f3f6c  1f090071  cmp     w8, #2
000f3f70  09818b1a  csel    w9, w8, w11, hi
000f3f74  e91b00b9  str     w9, [sp, #0x18]
000f3f78  a8be40b9  ldr     w8, [x21, #0xbc]
000f3f7c  1f090071  cmp     w8, #2
000f3f80  08318b1a  csel    w8, w8, w11, lo
000f3f84  5f03086b  cmp     w26, w8
000f3f88  82220054  b.hs    #0xf43d8
000f3f8c  e83740f9  ldr     x8, [sp, #0x68]
000f3f90  4a7f40d3  ubfx    x10, x26, #0, #0x20
000f3f94  08010a8b  add     x8, x8, x10
000f3f98  09614c39  ldrb    w9, [x8, #0x318]
000f3f9c  3f010071  cmp     w9, #0
000f3fa0  ab018b1a  csel    w11, w13, w11, eq
000f3fa4  9f0d0071  cmp     w12, #3
000f3fa8  01010054  b.ne    #0xf3fc8
000f3fac  7a000035  cbnz    w26, #0xf3fb8
000f3fb0  73021d32  orr     w19, w19, #8
000f3fb4  04000014  b       #0xf3fc4
000f3fb8  28018012  mov     w8, #-0xa
000f3fbc  6802080a  and     w8, w19, w8
000f3fc0  13011c32  orr     w19, w8, #0x10
000f3fc4  f35f00b9  str     w19, [sp, #0x5c]
000f3fc8  7f010c6a  tst     w11, w12
000f3fcc  c01f0054  b.eq    #0xf43c4
000f3fd0  480d0091  add     x8, x10, #3
000f3fd4  e84f00f9  str     x8, [sp, #0x98]
000f3fd8  b47a68f8  ldr     x20, [x21, x8, lsl #3]
000f3fdc  16008052  mov     w22, #0
000f3fe0  f44b00f9  str     x20, [sp, #0x90]
000f3fe4  741f00b4  cbz     x20, #0xf43d0
000f3fe8  19008052  mov     w25, #0
000f3fec  ff5700b9  str     wzr, [sp, #0x54]
000f3ff0  13010036  tbz     w19, #0, #0xf4010
000f3ff4  020080d2  mov     x2, #0
000f3ff8  e1a30091  add     x1, sp, #0x28
000f3ffc  e00314aa  mov     x0, x20
000f4000  64390094  bl      #0x102590
000f4004  4e0900d0  adrp    x14, #0x21e000
000f4008  f603002a  mov     w22, w0
000f400c  36040035  cbnz    w22, #0xf4090
000f4010  bb1c0035  cbnz    w27, #0xf43a4
000f4014  8a3e48d3  ubfx    x10, x20, #8, #8
000f4018  5f2d0071  cmp     w10, #0xb
000f401c  ea7300b9  str     w10, [sp, #0x70]
000f4020  971e0012  and     w23, w20, #0xff
000f4024  8b7e50d3  ubfx    x11, x20, #0x10, #0x10
000f4028  ee3a427a  ccmp    w23, #2, #0xe, lo
000f402c  eb8300b9  str     w11, [sp, #0x80]
000f4030  621a0054  b.hs    #0xf437c
000f4034  c8010e91  add     x8, x14, #0x380
000f4038  09596af8  ldr     x9, [x8, w10, uxtw #3]
000f403c  091a00b4  cbz     x9, #0xf437c
000f4040  e87e40d3  ubfx    x8, x23, #0, #0x20
000f4044  0cb180d2  mov     x12, #0x588
000f4048  08250c9b  madd    x8, x8, x12, x9
000f404c  08210091  add     x8, x8, #8
000f4050  e83f00f9  str     x8, [sp, #0x78]
000f4054  481900b4  cbz     x8, #0xf437c
000f4058  68090051  sub     w8, w11, #2
000f405c  e51740b9  ldr     w5, [sp, #0x14]
000f4060  1f050071  cmp     w8, #1
000f4064  e9879f1a  cset    w9, ls
000f4068  e303092a  mov     w3, w9
000f406c  e91f00b9  str     w9, [sp, #0x1c]
000f4070  e403182a  mov     w4, w24
000f4074  42008052  mov     w2, #2
000f4078  41008052  mov     w1, #2
000f407c  e00314aa  mov     x0, x20
000f4080  88430094  bl      #0x104ea0
000f4084  e0010035  cbnz    w0, #0xf40c0
000f4088  f6008152  mov     w22, #0x807
000f408c  4e0900d0  adrp    x14, #0x21e000
000f4090  737a1f12  and     w19, w19, #0xfffffffe
000f4094  e003162a  mov     w0, w22
000f4098  f35f00b9  str     w19, [sp, #0x5c]
000f409c  27090094  bl      #0xf6538
000f40a0  f403002a  mov     w20, w0
000f40a4  e01b40b9  ldr     w0, [sp, #0x18]
000f40a8  ea03002a  mov     w10, w0
000f40ac  00040051  sub     w0, w0, #1
000f40b0  e01b00b9  str     w0, [sp, #0x18]
000f40b4  ca170034  cbz     w10, #0xf43ac
000f40b8  e84f40f9  ldr     x8, [sp, #0x98]
000f40bc  c7ffff17  b       #0xf3fd8
000f40c0  1f030071  cmp     w24, #0
000f40c4  e2179f1a  cset    w2, eq
000f40c8  01008052  mov     w1, #0
000f40cc  e00314aa  mov     x0, x20
000f40d0  02360094  bl      #0x1018d8
000f40d4  20010034  cbz     w0, #0xf40f8
000f40d8  e103002a  mov     w1, w0
000f40dc  602f8052  mov     w0, #0x17b
000f40e0  66018052  mov     w6, #0xb
000f40e4  45018052  mov     w5, #0xa
000f40e8  24018052  mov     w4, #9
000f40ec  03018052  mov     w3, #8
000f40f0  e2008052  mov     w2, #7
000f40f4  0b72fc97  bl      #0x10920
000f40f8  33011836  tbz     w19, #3, #0xf411c
000f40fc  930600d0  adrp    x19, #0x1c6000
000f4100  69da47f9  ldr     x9, [x19, #0xfb0]
000f4104  2a008052  mov     w10, #1
000f4108  28514291  add     x8, x9, #0x94, lsl #12
000f410c  29594291  add     x9, x9, #0x96, lsl #12
000f4110  0a9100b9  str     w10, [x8, #0x90]
000f4114  2a9100b9  str     w10, [x9, #0x90]
000f4118  05000014  b       #0xf412c
000f411c  73002037  tbnz    w19, #4, #0xf4128
000f4120  e003172a  mov     w0, w23
000f4124  a3d00094  bl      #0x1283b0
000f4128  930600d0  adrp    x19, #0x1c6000
000f412c  1f030071  cmp     w24, #0
000f4130  ff1300b9  str     wzr, [sp, #0x10]
000f4134  e8430191  add     x8, sp, #0x50
000f4138  03019f9a  csel    x3, x8, xzr, eq
000f413c  1f030071  cmp     w24, #0
000f4140  e8330191  add     x8, sp, #0x4c
000f4144  02119f9a  csel    x2, x8, xzr, ne
000f4148  21008052  mov     w1, #1
000f414c  e00314aa  mov     x0, x20
000f4150  44450094  bl      #0x105660
000f4154  e3430091  add     x3, sp, #0x10
000f4158  ff5700b9  str     wzr, [sp, #0x54]
000f415c  f603002a  mov     w22, w0
000f4160  e003172a  mov     w0, w23
000f4164  020080d2  mov     x2, #0
000f4168  e1530191  add     x1, sp, #0x54
000f416c  4f3b0094  bl      #0x102ea8
000f4170  760c0034  cbz     w22, #0xf42fc
000f4174  e81340b9  ldr     w8, [sp, #0x10]
000f4178  280c0034  cbz     w8, #0xf42fc
000f417c  b7000034  cbz     w23, #0xf4190
000f4180  ff060071  cmp     w23, #1
000f4184  080084d2  mov     x8, #0x2000
000f4188  ec13889a  csel    x12, xzr, x8, ne
000f418c  02000014  b       #0xf4194
000f4190  0c0080d2  mov     x12, #0
000f4194  68da47f9  ldr     x8, [x19, #0xfb0]
000f4198  8901088b  add     x9, x12, x8
000f419c  2a514291  add     x10, x9, #0x94, lsl #12
000f41a0  4b0940b9  ldr     w11, [x10, #8]
000f41a4  69010012  and     w9, w11, #1
000f41a8  28011f32  orr     w8, w9, #2
000f41ac  7f011f72  tst     w11, #2
000f41b0  2a01881a  csel    w10, w9, w8, eq
000f41b4  48011e32  orr     w8, w10, #4
000f41b8  7f011e72  tst     w11, #4
000f41bc  4901881a  csel    w9, w10, w8, eq
000f41c0  28011d32  orr     w8, w9, #8
000f41c4  7f011d72  tst     w11, #8
000f41c8  2a01881a  csel    w10, w9, w8, eq
000f41cc  48011c32  orr     w8, w10, #0x10
000f41d0  7f011c72  tst     w11, #0x10
000f41d4  4901881a  csel    w9, w10, w8, eq
000f41d8  28011b32  orr     w8, w9, #0x20
000f41dc  7f011b72  tst     w11, #0x20
000f41e0  2a01881a  csel    w10, w9, w8, eq
000f41e4  69da47f9  ldr     x9, [x19, #0xfb0]
000f41e8  48011a32  orr     w8, w10, #0x40
000f41ec  7f011a72  tst     w11, #0x40
000f41f0  4b01881a  csel    w11, w10, w8, eq
000f41f4  8801098b  add     x8, x12, x9
000f41f8  0a514291  add     x10, x8, #0x94, lsl #12
000f41fc  68011932  orr     w8, w11, #0x80
000f4200  4c0540b9  ldr     w12, [x10, #4]
000f4204  9f010072  tst     w12, #1
000f4208  6a01881a  csel    w10, w11, w8, eq
000f420c  48011832  orr     w8, w10, #0x100
000f4210  9f011f72  tst     w12, #2
000f4214  4901881a  csel    w9, w10, w8, eq
000f4218  28011732  orr     w8, w9, #0x200
000f421c  9f011e72  tst     w12, #4
000f4220  2a01881a  csel    w10, w9, w8, eq
000f4224  48011632  orr     w8, w10, #0x400
000f4228  9f011872  tst     w12, #0x100
000f422c  4901881a  csel    w9, w10, w8, eq
000f4230  28011532  orr     w8, w9, #0x800
000f4234  9f011c72  tst     w12, #0x10
000f4238  2a01881a  csel    w10, w9, w8, eq
000f423c  48011432  orr     w8, w10, #0x1000
000f4240  9f011b72  tst     w12, #0x20
000f4244  4901881a  csel    w9, w10, w8, eq
000f4248  28011332  orr     w8, w9, #0x2000
000f424c  9f011a72  tst     w12, #0x40
000f4250  2a01881a  csel    w10, w9, w8, eq
000f4254  48011232  orr     w8, w10, #0x4000
000f4258  9f011972  tst     w12, #0x80
000f425c  4301881a  csel    w3, w10, w8, eq
000f4260  f95740b9  ldr     w25, [sp, #0x54]
000f4264  08028052  mov     w8, #0x10
000f4268  e7018052  mov     w7, #0xf
000f426c  e80300b9  str     w8, [sp]
000f4270  c6018052  mov     w6, #0xe
000f4274  a5018052  mov     w5, #0xd
000f4278  e203192a  mov     w2, w25
000f427c  84018052  mov     w4, #0xc
000f4280  e103162a  mov     w1, w22
000f4284  20338052  mov     w0, #0x199
000f4288  b671fc97  bl      #0x10960
000f428c  e87340b9  ldr     w8, [sp, #0x70]
000f4290  18008052  mov     w24, #0
000f4294  fb3f40f9  ldr     x27, [sp, #0x78]
000f4298  f58340b9  ldr     w21, [sp, #0x80]
000f429c  145d1853  lsl     w20, w8, #8
000f42a0  1f03176b  cmp     w24, w23
000f42a4  80000054  b.eq    #0xf42b4
000f42a8  681740b9  ldr     w8, [x27, #0x14]
000f42ac  1f050071  cmp     w8, #1
000f42b0  c1010054  b.ne    #0xf42e8
000f42b4  091f4092  and     x9, x24, #0xff
000f42b8  01168052  mov     w1, #0xb0
000f42bc  e0830291  add     x0, sp, #0xa0
000f42c0  930209aa  orr     x19, x20, x9
000f42c4  e53e0094  bl      #0x103e58
000f42c8  68fe48d3  lsr     x8, x19, #8
000f42cc  0a21152a  orr     w10, w8, w21, lsl #8
000f42d0  681e4092  and     x8, x19, #0xff
000f42d4  e2830291  add     x2, sp, #0xa0
000f42d8  4b5d1853  lsl     w11, w10, #8
000f42dc  600108aa  orr     x0, x11, x8
000f42e0  41018052  mov     w1, #0xa
000f42e4  2b310094  bl      #0x100790
000f42e8  18070011  add     w24, w24, #1
000f42ec  1f0b0071  cmp     w24, #2
000f42f0  83fdff54  b.lo    #0xf42a0
000f42f4  f5d348a9  ldp     x21, x20, [sp, #0x88]
000f42f8  02000014  b       #0xf4300
000f42fc  f95740b9  ldr     w25, [sp, #0x54]
000f4300  e103192a  mov     w1, w25
000f4304  e003172a  mov     w0, w23
000f4308  06ce0094  bl      #0x127b20
000f430c  f84f40b9  ldr     w24, [sp, #0x4c]
000f4310  01008052  mov     w1, #0
000f4314  e00314aa  mov     x0, x20
000f4318  1f030071  cmp     w24, #0
000f431c  e2179f1a  cset    w2, eq
000f4320  8e350094  bl      #0x101958
000f4324  20010034  cbz     w0, #0xf4348
000f4328  e103002a  mov     w1, w0
000f432c  e0368052  mov     w0, #0x1b7
000f4330  a6028052  mov     w6, #0x15
000f4334  85028052  mov     w5, #0x14
000f4338  64028052  mov     w4, #0x13
000f433c  43028052  mov     w3, #0x12
000f4340  22028052  mov     w2, #0x11
000f4344  7771fc97  bl      #0x10920
000f4348  e85340b9  ldr     w8, [sp, #0x50]
000f434c  e403182a  mov     w4, w24
000f4350  e31f40b9  ldr     w3, [sp, #0x1c]
000f4354  02008052  mov     w2, #0
000f4358  01008052  mov     w1, #0
000f435c  e00314aa  mov     x0, x20
000f4360  e503082a  mov     w5, w8
000f4364  e81700b9  str     w8, [sp, #0x14]
000f4368  ce420094  bl      #0x104ea0
000f436c  f35f40b9  ldr     w19, [sp, #0x5c]
000f4370  fb3340b9  ldr     w27, [sp, #0x30]
000f4374  60010035  cbnz    w0, #0xf43a0
000f4378  44ffff17  b       #0xf4088
000f437c  c7008052  mov     w7, #6
000f4380  a6008052  mov     w6, #5
000f4384  85008052  mov     w5, #4
000f4388  64008052  mov     w4, #3
000f438c  43008052  mov     w3, #2
000f4390  e2030a2a  mov     w2, w10
000f4394  e103172a  mov     w1, w23
000f4398  e02a8052  mov     w0, #0x157
000f439c  7171fc97  bl      #0x10960
000f43a0  76e7ff35  cbnz    w22, #0xf408c
000f43a4  59e7ff35  cbnz    w25, #0xf408c
000f43a8  14008052  mov     w20, #0
000f43ac  a85e40b9  ldr     w8, [x21, #0x5c]
000f43b0  2d008052  mov     w13, #1
000f43b4  ec2340b9  ldr     w12, [sp, #0x20]
000f43b8  4e0900d0  adrp    x14, #0x21e000
000f43bc  0801192a  orr     w8, w8, w25
000f43c0  a85e00b9  str     w8, [x21, #0x5c]
000f43c4  5a070011  add     w26, w26, #1
000f43c8  4b008052  mov     w11, #2
000f43cc  ebfeff17  b       #0xf3f78
000f43d0  76008152  mov     w22, #0x803
000f43d4  2fffff17  b       #0xf4090

Hardware kickoff single port
001283b0  a0000034  cbz     w0, #0x1283c4
001283b4  1f040071  cmp     w0, #1
001283b8  080084d2  mov     x8, #0x2000
001283bc  e913889a  csel    x9, xzr, x8, ne
001283c0  02000014  b       #0x1283c8
001283c4  090080d2  mov     x9, #0
001283c8  e80400d0  adrp    x8, #0x1c6000
001283cc  08d947f9  ldr     x8, [x8, #0xfb0]
001283d0  2b008052  mov     w11, #1
001283d4  0901098b  add     x9, x8, x9
001283d8  2a514291  add     x10, x9, #0x94, lsl #12
001283dc  4b9100b9  str     w11, [x10, #0x90]
001283e0  c0035fd6  ret     

Arm/disarm class mask
001018d8  fd7bbda9  stp     x29, x30, [sp, #-0x30]!
001018dc  f35301a9  stp     x19, x20, [sp, #0x10]
001018e0  f55b02a9  stp     x21, x22, [sp, #0x20]
001018e4  fd030091  mov     x29, sp
001018e8  c601fc97  bl      #0x2000
001018ec  ffc302d1  sub     sp, sp, #0xb0
001018f0  f60300aa  mov     x22, x0
001018f4  f503012a  mov     w21, w1
001018f8  01168052  mov     w1, #0xb0
001018fc  e0030091  mov     x0, sp
00101900  f303022a  mov     w19, w2
00101904  14008052  mov     w20, #0
00101908  54090094  bl      #0x103e58
0010190c  b3000034  cbz     w19, #0x101920
00101910  e80340b9  ldr     w8, [sp]
00101914  09010032  orr     w9, w8, #1
00101918  e90300b9  str     w9, [sp]
0010191c  02000014  b       #0x101924
00101920  e90340b9  ldr     w9, [sp]
00101924  c9000034  cbz     w9, #0x10193c
00101928  e2030091  mov     x2, sp
0010192c  e1008052  mov     w1, #7
00101930  e00316aa  mov     x0, x22
00101934  97fbff97  bl      #0x100790
00101938  f403002a  mov     w20, w0
0010193c  e003142a  mov     w0, w20
00101940  ffc30291  add     sp, sp, #0xb0
00101944  b701fc97  bl      #0x2020
00101948  f55b42a9  ldp     x21, x22, [sp, #0x20]
0010194c  f35341a9  ldp     x19, x20, [sp, #0x10]
00101950  fd7bc3a8  ldp     x29, x30, [sp], #0x30
00101954  c0035fd6  ret     
00101958  fd7bbda9  stp     x29, x30, [sp, #-0x30]!
0010195c  f35301a9  stp     x19, x20, [sp, #0x10]
00101960  f55b02a9  stp     x21, x22, [sp, #0x20]
00101964  fd030091  mov     x29, sp
00101968  a601fc97  bl      #0x2000
0010196c  ffc302d1  sub     sp, sp, #0xb0
00101970  f60300aa  mov     x22, x0
00101974  f503012a  mov     w21, w1
00101978  01168052  mov     w1, #0xb0
0010197c  e0030091  mov     x0, sp
00101980  f303022a  mov     w19, w2
00101984  14008052  mov     w20, #0
00101988  34090094  bl      #0x103e58
0010198c  b3000034  cbz     w19, #0x1019a0
00101990  e80340b9  ldr     w8, [sp]
00101994  09010032  orr     w9, w8, #1
00101998  e90300b9  str     w9, [sp]
0010199c  02000014  b       #0x1019a4
001019a0  e90340b9  ldr     w9, [sp]
001019a4  c9000034  cbz     w9, #0x1019bc
001019a8  e2030091  mov     x2, sp
001019ac  01018052  mov     w1, #8
001019b0  e00316aa  mov     x0, x22
001019b4  77fbff97  bl      #0x100790
001019b8  f403002a  mov     w20, w0
001019bc  e003142a  mov     w0, w20
001019c0  ffc30291  add     sp, sp, #0xb0
001019c4  9701fc97  bl      #0x2020
001019c8  f55b42a9  ldp     x21, x22, [sp, #0x20]
001019cc  f35341a9  ldp     x19, x20, [sp, #0x10]
001019d0  fd7bc3a8  ldp     x29, x30, [sp], #0x30
001019d4  c0035fd6  ret     

op7/8 mask registers
00100ba8  ab0240b9  ldr     w11, [x21]
00100bac  7f3d0072  tst     w11, #0xffff
00100bb0  e0feff54  b.eq    #0x100b8c
00100bb4  69010012  and     w9, w11, #1
00100bb8  28011f32  orr     w8, w9, #2
00100bbc  7f011f72  tst     w11, #2
00100bc0  2a01881a  csel    w10, w9, w8, eq
00100bc4  48011e32  orr     w8, w10, #4
00100bc8  7f011e72  tst     w11, #4
00100bcc  4901881a  csel    w9, w10, w8, eq
00100bd0  28011d32  orr     w8, w9, #8
00100bd4  7f011d72  tst     w11, #8
00100bd8  2a01881a  csel    w10, w9, w8, eq
00100bdc  48011c32  orr     w8, w10, #0x10
00100be0  7f011c72  tst     w11, #0x10
00100be4  4d01881a  csel    w13, w10, w8, eq
00100be8  b4000034  cbz     w20, #0x100bfc
00100bec  9f060071  cmp     w20, #1
00100bf0  080084d2  mov     x8, #0x2000
00100bf4  ec13889a  csel    x12, xzr, x8, ne
00100bf8  02000014  b       #0x100c00
00100bfc  0c0080d2  mov     x12, #0
00100c00  2e0600d0  adrp    x14, #0x1c6000
00100c04  c8d947f9  ldr     x8, [x14, #0xfb0]
00100c08  8901088b  add     x9, x12, x8
00100c0c  2a514291  add     x10, x9, #0x94, lsl #12
00100c10  4b1141b9  ldr     w11, [x10, #0x110]
00100c14  4d000036  tbz     w13, #0, #0x100c1c
00100c18  6b011f32  orr     w11, w11, #2
00100c1c  68011732  orr     w8, w11, #0x200
00100c20  bf011f72  tst     w13, #2
00100c24  6a01881a  csel    w10, w11, w8, eq
00100c28  48010f32  orr     w8, w10, #0x20000
00100c2c  bf011e72  tst     w13, #4
00100c30  4b01881a  csel    w11, w10, w8, eq
00100c34  68010732  orr     w8, w11, #0x2000000
00100c38  bf011d72  tst     w13, #8
00100c3c  6a01881a  csel    w10, w11, w8, eq
00100c40  48010b32  orr     w8, w10, #0x200000
00100c44  bf011c72  tst     w13, #0x10
00100c48  4b01881a  csel    w11, w10, w8, eq
00100c4c  c8d947f9  ldr     x8, [x14, #0xfb0]
00100c50  8901088b  add     x9, x12, x8
00100c54  2a514291  add     x10, x9, #0x94, lsl #12
00100c58  4b1101b9  str     w11, [x10, #0x110]
00100c5c  cbffff17  b       #0x100b88
00100c60  ab0240b9  ldr     w11, [x21]
00100c64  7f3d0072  tst     w11, #0xffff
00100c68  20020054  b.eq    #0x100cac
00100c6c  69010012  and     w9, w11, #1
00100c70  28011f32  orr     w8, w9, #2
00100c74  7f011f72  tst     w11, #2
00100c78  2a01881a  csel    w10, w9, w8, eq
00100c7c  48011e32  orr     w8, w10, #4
00100c80  7f011e72  tst     w11, #4
00100c84  4901881a  csel    w9, w10, w8, eq
00100c88  28011d32  orr     w8, w9, #8
00100c8c  7f011d72  tst     w11, #8
00100c90  2a01881a  csel    w10, w9, w8, eq
00100c94  48011c32  orr     w8, w10, #0x10
00100c98  7f011c72  tst     w11, #0x10
00100c9c  4101881a  csel    w1, w10, w8, eq
00100ca0  e003142a  mov     w0, w20
00100ca4  81990094  bl      #0x1272a8
00100ca8  ab0240b9  ldr     w11, [x21]
00100cac  7f3d1072  tst     w11, #0xffff0000
00100cb0  a02b0054  b.eq    #0x101224
00100cb4  7f011072  tst     w11, #0x10000
00100cb8  e1079f1a  cset    w1, ne
00100cbc  e003142a  mov     w0, w20
00100cc0  329a0094  bl      #0x127588
00100cc4  58010014  b       #0x101224

Class mask disable and W1C helper
001272a8  0a008052  mov     w10, #0
001272ac  a0000034  cbz     w0, #0x1272c0
001272b0  1f040071  cmp     w0, #1
001272b4  080084d2  mov     x8, #0x2000
001272b8  ec13889a  csel    x12, xzr, x8, ne
001272bc  02000014  b       #0x1272c4
001272c0  0c0080d2  mov     x12, #0
001272c4  3f7c0071  cmp     w1, #0x1f
001272c8  ed0400f0  adrp    x13, #0x1c6000
001272cc  a0000054  b.eq    #0x1272e0
001272d0  a8d947f9  ldr     x8, [x13, #0xfb0]
001272d4  09010c8b  add     x9, x8, x12
001272d8  2a514291  add     x10, x9, #0x94, lsl #12
001272dc  4a1141b9  ldr     w10, [x10, #0x110]
001272e0  48791e12  and     w8, w10, #0xfffffffd
001272e4  3f000072  tst     w1, #1
001272e8  4a01881a  csel    w10, w10, w8, eq
001272ec  48791612  and     w8, w10, #0xfffffdff
001272f0  3f001f72  tst     w1, #2
001272f4  4b01881a  csel    w11, w10, w8, eq
001272f8  68790e12  and     w8, w11, #0xfffdffff
001272fc  3f001e72  tst     w1, #4
00127300  6a01881a  csel    w10, w11, w8, eq
00127304  48790612  and     w8, w10, #0xfdffffff
00127308  3f001d72  tst     w1, #8
0012730c  4b01881a  csel    w11, w10, w8, eq
00127310  68790a12  and     w8, w11, #0xffdfffff
00127314  3f001c72  tst     w1, #0x10
00127318  6b01881a  csel    w11, w11, w8, eq
0012731c  a8d947f9  ldr     x8, [x13, #0xfb0]
00127320  09010c8b  add     x9, x8, x12
00127324  2a514291  add     x10, x9, #0x94, lsl #12
00127328  4b1101b9  str     w11, [x10, #0x110]
0012732c  c0035fd6  ret     
00127330  c0000034  cbz     w0, #0x127348
00127334  1f040071  cmp     w0, #1
00127338  81000054  b.ne    #0x127348
0012733c  090084d2  mov     x9, #0x2000
00127340  0d0084d2  mov     x13, #0x2000
00127344  03000014  b       #0x127350
00127348  0d0080d2  mov     x13, #0
0012734c  090080d2  mov     x9, #0
00127350  ee0400f0  adrp    x14, #0x1c6000
00127354  c8d947f9  ldr     x8, [x14, #0xfb0]
00127358  0901098b  add     x9, x8, x9
0012735c  2a514291  add     x10, x9, #0x94, lsl #12
00127360  4b1141b9  ldr     w11, [x10, #0x110]
00127364  69050153  ubfx    w9, w11, #1, #1
00127368  7f011772  tst     w11, #0x200
0012736c  28011f32  orr     w8, w9, #2
00127370  2a01881a  csel    w10, w9, w8, eq
00127374  48011e32  orr     w8, w10, #4
00127378  7f010f72  tst     w11, #0x20000
0012737c  4901881a  csel    w9, w10, w8, eq
00127380  7f010772  tst     w11, #0x2000000
00127384  28011d32  orr     w8, w9, #8
00127388  2a01881a  csel    w10, w9, w8, eq
0012738c  48011c32  orr     w8, w10, #0x10
00127390  7f010b72  tst     w11, #0x200000
00127394  4c01881a  csel    w12, w10, w8, eq
00127398  8a011f53  ubfiz   w10, w12, #1, #1
0012739c  48011732  orr     w8, w10, #0x200
001273a0  9f011f72  tst     w12, #2
001273a4  4b01881a  csel    w11, w10, w8, eq
001273a8  68010f32  orr     w8, w11, #0x20000
001273ac  9f011e72  tst     w12, #4
001273b0  6a01881a  csel    w10, w11, w8, eq
001273b4  48010732  orr     w8, w10, #0x2000000
001273b8  9f011d72  tst     w12, #8
001273bc  4b01881a  csel    w11, w10, w8, eq
001273c0  68010b32  orr     w8, w11, #0x200000
001273c4  9f011c72  tst     w12, #0x10
001273c8  6a01881a  csel    w10, w11, w8, eq
001273cc  48010032  orr     w8, w10, #1
001273d0  3f000072  tst     w1, #1
001273d4  4b01881a  csel    w11, w10, w8, eq
001273d8  68011832  orr     w8, w11, #0x100
001273dc  3f001f72  tst     w1, #2
001273e0  6a01881a  csel    w10, w11, w8, eq
001273e4  48011032  orr     w8, w10, #0x10000
001273e8  3f001e72  tst     w1, #4
001273ec  4b01881a  csel    w11, w10, w8, eq
001273f0  68010c32  orr     w8, w11, #0x100000
001273f4  3f001c72  tst     w1, #0x10
001273f8  6a01881a  csel    w10, w11, w8, eq
001273fc  48010432  orr     w8, w10, #0x10000000
00127400  3f001b72  tst     w1, #0x20
00127404  4b01881a  csel    w11, w10, w8, eq
00127408  68010832  orr     w8, w11, #0x1000000
0012740c  3f001d72  tst     w1, #8
00127410  6b01881a  csel    w11, w11, w8, eq
00127414  c8d947f9  ldr     x8, [x14, #0xfb0]
00127418  09010d8b  add     x9, x8, x13
0012741c  2a514291  add     x10, x9, #0x94, lsl #12
00127420  4b1101b9  str     w11, [x10, #0x110]
00127424  c0035fd6  ret     

Poll or wait for selected KEVENT
00105660  f353bba9  stp     x19, x20, [sp, #-0x50]!
00105664  f55b01a9  stp     x21, x22, [sp, #0x10]
00105668  f76302a9  stp     x23, x24, [sp, #0x20]
0010566c  f96b03a9  stp     x25, x26, [sp, #0x30]
00105670  fb2300f9  str     x27, [sp, #0x40]
00105674  fd7bbfa9  stp     x29, x30, [sp, #-0x10]!
00105678  fd030091  mov     x29, sp
0010567c  f50300aa  mov     x21, x0
00105680  f403012a  mov     w20, w1
00105684  f60303aa  mov     x22, x3
00105688  13008052  mov     w19, #0
0010568c  151500b4  cbz     x21, #0x10592c
00105690  420000b5  cbnz    x2, #0x105698
00105694  d61400b4  cbz     x22, #0x10592c
00105698  8a020012  and     w10, w20, #1
0010569c  48011f32  orr     w8, w10, #2
001056a0  9f021f72  tst     w20, #2
001056a4  4b01881a  csel    w11, w10, w8, eq
001056a8  68011e32  orr     w8, w11, #4
001056ac  9f021e72  tst     w20, #4
001056b0  6a01881a  csel    w10, w11, w8, eq
001056b4  48011d32  orr     w8, w10, #8
001056b8  9f021d72  tst     w20, #8
001056bc  4b01881a  csel    w11, w10, w8, eq
001056c0  68011c32  orr     w8, w11, #0x10
001056c4  9f021c72  tst     w20, #0x10
001056c8  7701881a  csel    w23, w11, w8, eq
001056cc  77010035  cbnz    w23, #0x1056f8
001056d0  13008152  mov     w19, #0x800
001056d4  c60f8052  mov     w6, #0x7e
001056d8  a50f8052  mov     w5, #0x7d
001056dc  840f8052  mov     w4, #0x7c
001056e0  630f8052  mov     w3, #0x7b
001056e4  420f8052  mov     w2, #0x7a
001056e8  e103142a  mov     w1, w20
001056ec  a0c48052  mov     w0, #0x625
001056f0  8c2cfc97  bl      #0x10920
001056f4  97000014  b       #0x105950
001056f8  220e00b4  cbz     x2, #0x1058bc
001056fc  690600d0  adrp    x9, #0x1d3000
00105700  39013891  add     x25, x9, #0xe00
00105704  4d0040b9  ldr     w13, [x2]
00105708  5b130058  ldr     x27, #0x105970
0010570c  69130018  ldr     w9, #0x105978
00105710  680340f9  ldr     x8, [x27]
00105714  18008052  mov     w24, #0
00105718  2c4340b9  ldr     w12, [x25, #0x40]
0010571c  b41e0012  and     w20, w21, #0xff
00105720  8a7d089b  mul     x10, x12, x8
00105724  08e284d2  mov     x8, #0x2710
00105728  4b0dc89a  sdiv    x11, x10, x8
0010572c  08718252  mov     w8, #0x1388
00105730  8801080b  add     w8, w12, w8
00105734  087da99b  umull   x8, w8, w9
00105738  09fd60d3  lsr     x9, x8, #0x20
0010573c  367d0d53  lsr     w22, w9, #0xd
00105740  287d0d53  lsr     w8, w9, #0xd
00105744  7a412d8b  add     x26, x11, w13, uxtw
00105748  28010034  cbz     w8, #0x10576c
0010574c  bf35496b  cmp     w13, w9, lsr #13
00105750  e3000054  b.lo    #0x10576c
00105754  280200b0  adrp    x8, #0x14a000
00105758  080940f9  ldr     x8, [x8, #0x10]
0010575c  00013fd6  blr     x8
00105760  081c0053  uxtb    w8, w0
00105764  1f050071  cmp     w8, #1
00105768  69000054  b.ls    #0x105774
0010576c  38008052  mov     w24, #1
00105770  56068052  mov     w22, #0x32
00105774  93018152  mov     w19, #0x80c
00105778  150084d2  mov     x21, #0x2000
0010577c  94000034  cbz     w20, #0x10578c
00105780  9f060071  cmp     w20, #1
00105784  e913959a  csel    x9, xzr, x21, ne
00105788  02000014  b       #0x105790
0010578c  090080d2  mov     x9, #0
00105790  0d0600b0  adrp    x13, #0x1c6000
00105794  a8d947f9  ldr     x8, [x13, #0xfb0]
00105798  2901088b  add     x9, x9, x8
0010579c  2a514291  add     x10, x9, #0x94, lsl #12
001057a0  4b1141b9  ldr     w11, [x10, #0x110]
001057a4  69010012  and     w9, w11, #1
001057a8  28011f32  orr     w8, w9, #2
001057ac  7f011872  tst     w11, #0x100
001057b0  2a01881a  csel    w10, w9, w8, eq
001057b4  48011e32  orr     w8, w10, #4
001057b8  7f011072  tst     w11, #0x10000
001057bc  4901881a  csel    w9, w10, w8, eq
001057c0  28011c32  orr     w8, w9, #0x10
001057c4  7f010c72  tst     w11, #0x100000
001057c8  2a01881a  csel    w10, w9, w8, eq
001057cc  48011b32  orr     w8, w10, #0x20
001057d0  7f010472  tst     w11, #0x10000000
001057d4  4901881a  csel    w9, w10, w8, eq
001057d8  28011d32  orr     w8, w9, #8
001057dc  7f010872  tst     w11, #0x1000000
001057e0  2c01881a  csel    w12, w9, w8, eq
001057e4  9f01176a  tst     w12, w23
001057e8  01060054  b.ne    #0x1058a8
001057ec  1f070071  cmp     w24, #1
001057f0  e1000054  b.ne    #0x10580c
001057f4  56010034  cbz     w22, #0x10581c
001057f8  280200b0  adrp    x8, #0x14a000
001057fc  080540f9  ldr     x8, [x8, #8]
00105800  e003162a  mov     w0, w22
00105804  00013fd6  blr     x8
00105808  04000014  b       #0x105818
0010580c  087d8052  mov     w8, #0x3e8
00105810  c07e081b  mul     w0, w22, w8
00105814  c954ff97  bl      #0xdab38
00105818  0d0600b0  adrp    x13, #0x1c6000
0010581c  94000034  cbz     w20, #0x10582c
00105820  9f060071  cmp     w20, #1
00105824  e913959a  csel    x9, xzr, x21, ne
00105828  02000014  b       #0x105830
0010582c  090080d2  mov     x9, #0
00105830  a8d947f9  ldr     x8, [x13, #0xfb0]
00105834  2901088b  add     x9, x9, x8
00105838  2a514291  add     x10, x9, #0x94, lsl #12
0010583c  4b1141b9  ldr     w11, [x10, #0x110]
00105840  69010012  and     w9, w11, #1
00105844  28011f32  orr     w8, w9, #2
00105848  7f011872  tst     w11, #0x100
0010584c  2a01881a  csel    w10, w9, w8, eq
00105850  48011e32  orr     w8, w10, #4
00105854  7f011072  tst     w11, #0x10000
00105858  4901881a  csel    w9, w10, w8, eq
0010585c  28011c32  orr     w8, w9, #0x10
00105860  7f010c72  tst     w11, #0x100000
00105864  2a01881a  csel    w10, w9, w8, eq
00105868  48011b32  orr     w8, w10, #0x20
0010586c  7f010472  tst     w11, #0x10000000
00105870  4901881a  csel    w9, w10, w8, eq
00105874  28011d32  orr     w8, w9, #8
00105878  7f010872  tst     w11, #0x1000000
0010587c  2c01881a  csel    w12, w9, w8, eq
00105880  680340f9  ldr     x8, [x27]
00105884  294340b9  ldr     w9, [x25, #0x40]
00105888  2a7d089b  mul     x10, x9, x8
0010588c  08e284d2  mov     x8, #0x2710
00105890  4b0dc89a  sdiv    x11, x10, x8
00105894  7f011aeb  cmp     x11, x26
00105898  6bfaff54  b.lt    #0x1057e4
0010589c  9f01176a  tst     w12, w23
001058a0  80050054  b.eq    #0x105950
001058a4  d0ffff17  b       #0x1057e4
001058a8  e103172a  mov     w1, w23
001058ac  e003142a  mov     w0, w20
001058b0  a0860094  bl      #0x127330
001058b4  13008052  mov     w19, #0
001058b8  26000014  b       #0x105950
001058bc  b60400b4  cbz     x22, #0x105950
001058c0  9f0a0071  cmp     w20, #2
001058c4  c1000054  b.ne    #0x1058dc
001058c8  41008052  mov     w1, #2
001058cc  e00315aa  mov     x0, x21
001058d0  2c000094  bl      #0x105980
001058d4  400000b4  cbz     x0, #0x1058dc
001058d8  f450ff97  bl      #0xd9ca8
001058dc  e103142a  mov     w1, w20
001058e0  e00315aa  mov     x0, x21
001058e4  27000094  bl      #0x105980
001058e8  000100b4  cbz     x0, #0x105908
001058ec  c10240b9  ldr     w1, [x22]
001058f0  13008052  mov     w19, #0
001058f4  1951ff97  bl      #0xd9d58
001058f8  c0020034  cbz     w0, #0x105950
001058fc  4f000094  bl      #0x105a38
00105900  f303002a  mov     w19, w0
00105904  13000014  b       #0x105950
00105908  66108052  mov     w6, #0x83
0010590c  45108052  mov     w5, #0x82
00105910  24108052  mov     w4, #0x81
00105914  03108052  mov     w3, #0x80
00105918  e20f8052  mov     w2, #0x7f
0010591c  e103142a  mov     w1, w20
00105920  a0ce8052  mov     w0, #0x675
00105924  ff2bfc97  bl      #0x10920
00105928  0a000014  b       #0x105950
0010592c  73008152  mov     w19, #0x803
00105930  e103152a  mov     w1, w21
00105934  260f8052  mov     w6, #0x79
00105938  050f8052  mov     w5, #0x78
0010593c  e40e8052  mov     w4, #0x77
00105940  c30e8052  mov     w3, #0x76
00105944  a20e8052  mov     w2, #0x75
00105948  00c48052  mov     w0, #0x620
0010594c  f52bfc97  bl      #0x10920
00105950  e003132a  mov     w0, w19
00105954  fd7bc1a8  ldp     x29, x30, [sp], #0x10
00105958  fb2340f9  ldr     x27, [sp, #0x40]
0010595c  f96b43a9  ldp     x25, x26, [sp, #0x30]
00105960  f76342a9  ldp     x23, x24, [sp, #0x20]
00105964  f55b41a9  ldp     x21, x22, [sp, #0x10]
00105968  f353c5a8  ldp     x19, x20, [sp], #0x50
0010596c  c0035fd6  ret     

Wait wrapper
000d9d58  f353bfa9  stp     x19, x20, [sp, #-0x10]!
000d9d5c  fd7bbfa9  stp     x29, x30, [sp, #-0x10]!
000d9d60  fd030091  mov     x29, sp
000d9d64  f40300aa  mov     x20, x0
000d9d68  f303012a  mov     w19, w1
000d9d6c  340100b5  cbnz    x20, #0xd9d90
000d9d70  c50c8052  mov     w5, #0x66
000d9d74  a40c8052  mov     w4, #0x65
000d9d78  830c8052  mov     w3, #0x64
000d9d7c  620c8052  mov     w2, #0x63
000d9d80  410c8052  mov     w1, #0x62
000d9d84  e0658052  mov     w0, #0x32f
000d9d88  e6dafc97  bl      #0x10920
000d9d8c  13000014  b       #0xd9dd8
000d9d90  880300b0  adrp    x8, #0x14a000
000d9d94  080940f9  ldr     x8, [x8, #0x10]
000d9d98  00013fd6  blr     x8
000d9d9c  081c0053  uxtb    w8, w0
000d9da0  1f050071  cmp     w8, #1
000d9da4  e9010054  b.ls    #0xd9de0
000d9da8  880300b0  adrp    x8, #0x14a000
000d9dac  080940f9  ldr     x8, [x8, #0x10]
000d9db0  00013fd6  blr     x8
000d9db4  670d8052  mov     w7, #0x6b
000d9db8  460d8052  mov     w6, #0x6a
000d9dbc  011c0053  uxtb    w1, w0
000d9dc0  a0668052  mov     w0, #0x335
000d9dc4  250d8052  mov     w5, #0x69
000d9dc8  040d8052  mov     w4, #0x68
000d9dcc  e30c8052  mov     w3, #0x67
000d9dd0  22008052  mov     w2, #1
000d9dd4  d3dafc97  bl      #0x10920
000d9dd8  40008052  mov     w0, #2
000d9ddc  09000014  b       #0xd9e00
000d9de0  b3000034  cbz     w19, #0xd9df4
000d9de4  e8e18412  mov     w8, #-0x2710
000d9de8  687e081b  mul     w8, w19, w8
000d9dec  097d4093  sxtw    x9, w8
000d9df0  892e00f9  str     x9, [x20, #0x58]
000d9df4  e103132a  mov     w1, w19
000d9df8  e00314aa  mov     x0, x20
000d9dfc  75060094  bl      #0xdb7d0
000d9e00  fd7bc1a8  ldp     x29, x30, [sp], #0x10
000d9e04  f353c1a8  ldp     x19, x20, [sp], #0x10
000d9e08  c0035fd6  ret     
000d9e0c  00000000  udf     #0
000d9e10  f353bea9  stp     x19, x20, [sp, #-0x20]!
000d9e14  f55b01a9  stp     x21, x22, [sp, #0x10]
000d9e18  fd7bbfa9  stp     x29, x30, [sp, #-0x10]!
000d9e1c  fd030091  mov     x29, sp
000d9e20  f50300aa  mov     x21, x0
000d9e24  f60301aa  mov     x22, x1
000d9e28  14008052  mov     w20, #0
000d9e2c  350100b5  cbnz    x21, #0xd9e50
000d9e30  050e8052  mov     w5, #0x70
000d9e34  e40d8052  mov     w4, #0x6f
000d9e38  c30d8052  mov     w3, #0x6e
000d9e3c  a20d8052  mov     w2, #0x6d
000d9e40  810d8052  mov     w1, #0x6c
000d9e44  a06c8052  mov     w0, #0x365
000d9e48  b6dafc97  bl      #0x10920
000d9e4c  3c000014  b       #0xd9f3c

Wait on dispatcher objects
000db7d0  f353bea9  stp     x19, x20, [sp, #-0x20]!
000db7d4  f50b00f9  str     x21, [sp, #0x10]
000db7d8  fd7bbda9  stp     x29, x30, [sp, #-0x30]!
000db7dc  fd030091  mov     x29, sp
000db7e0  f40300aa  mov     x20, x0
000db7e4  f503012a  mov     w21, w1
000db7e8  b5000034  cbz     w21, #0xdb7fc
000db7ec  e8e18412  mov     w8, #-0x2710
000db7f0  a87e081b  mul     w8, w21, w8
000db7f4  097d4093  sxtw    x9, w8
000db7f8  e90b00f9  str     x9, [sp, #0x10]
000db7fc  b9fdff97  bl      #0xdaee0
000db800  f40f00f9  str     x20, [sp, #0x18]
000db804  f30300aa  mov     x19, x0
000db808  20008052  mov     w0, #1
000db80c  f30000b4  cbz     x19, #0xdb828
000db810  68e20191  add     x8, x19, #0x78
000db814  49008052  mov     w9, #2
000db818  e81300f9  str     x8, [sp, #0x20]
000db81c  694200b9  str     w9, [x19, #0x40]
000db820  40008052  mov     w0, #2
000db824  f40f40f9  ldr     x20, [sp, #0x18]
000db828  140500b4  cbz     x20, #0xdb8c8
000db82c  bf020071  cmp     w21, #0
000db830  e8430091  add     x8, sp, #0x10
000db834  06119f9a  csel    x6, x8, xzr, ne
000db838  680300f0  adrp    x8, #0x14a000
000db83c  08a940f9  ldr     x8, [x8, #0x150]
000db840  070080d2  mov     x7, #0
000db844  05008052  mov     w5, #0
000db848  04008052  mov     w4, #0
000db84c  03008052  mov     w3, #0
000db850  22008052  mov     w2, #1
000db854  e1630091  add     x1, sp, #0x18
000db858  00013fd6  blr     x8
000db85c  1f040071  cmp     w0, #1
000db860  09030054  b.ls    #0xdb8c0
000db864  1f080471  cmp     w0, #0x102
000db868  61000054  b.ne    #0xdb874
000db86c  d4008052  mov     w20, #6
000db870  1e000014  b       #0xdb8e8
000db874  1f000271  cmp     w0, #0x80
000db878  b4008052  mov     w20, #5
000db87c  21010054  b.ne    #0xdb8a0
000db880  c5398052  mov     w5, #0x1ce
000db884  a4398052  mov     w4, #0x1cd
000db888  83398052  mov     w3, #0x1cc
000db88c  62398052  mov     w2, #0x1cb
000db890  41398052  mov     w1, #0x1ca
000db894  20098252  mov     w0, #0x1049
000db898  32d4fc97  bl      #0x10960
000db89c  13000014  b       #0xdb8e8
000db8a0  653a8052  mov     w5, #0x1d3
000db8a4  443a8052  mov     w4, #0x1d2
000db8a8  233a8052  mov     w3, #0x1d1
000db8ac  023a8052  mov     w2, #0x1d0
000db8b0  e1398052  mov     w1, #0x1cf
000db8b4  c0098252  mov     w0, #0x104e
000db8b8  2ad4fc97  bl      #0x10960
000db8bc  0b000014  b       #0xdb8e8
000db8c0  14008052  mov     w20, #0
000db8c4  09000014  b       #0xdb8e8
000db8c8  54008052  mov     w20, #2
000db8cc  053b8052  mov     w5, #0x1d8
000db8d0  e43a8052  mov     w4, #0x1d7
000db8d4  c33a8052  mov     w3, #0x1d6
000db8d8  a23a8052  mov     w2, #0x1d5
000db8dc  813a8052  mov     w1, #0x1d4
000db8e0  800a8252  mov     w0, #0x1054
000db8e4  1fd4fc97  bl      #0x10960
000db8e8  330200b4  cbz     x19, #0xdb92c
