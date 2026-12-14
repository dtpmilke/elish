138c4 mov w8, #0xf003
138c8 str w8, [sp, #0x50]
138cc adrp x9, #0x293000
138d0 add x8, x9, #0x2c0
138d4 str x8, [sp, #0x58]
138d8 adrp x10, #0x293000
138dc add x9, x10, #0x4b0
138e0 str x9, [sp, #0x60]
138e4 adrp x8, #0x294000
138e8 add x8, x8, #0xc20
138ec adrp x9, #0x294000
138f0 add x9, x9, #0xca0
138f4 stp x8, x9, [sp, #0x68]
138f8 adrp x8, #0x294000
138fc add x8, x8, #0xd80
13900 adrp x9, #0x14000
13904 add x9, x9, #0x100
13908 stp x8, x9, [sp, #0x78]
1390c adrp x8, #0x14000
13910 add x8, x8, #0xd30
13914 adrp x9, #0x294000
13918 add x9, x9, #0xf20
1391c stp x8, x9, [sp, #0x88]
13d98 adrp x8, #0x284000
13d9c add x8, x8, #0x50
13da0 adrp x9, #0x2a0000
13da4 add x9, x9, #0xd90
13da8 str x8, [sp, #0x4f0]
13dac add x2, sp, #0x50
13db0 str x9, [sp, #0x518]
13db4 mov x1, x21
13db8 mov x0, x20
13dbc bl #0x133fd0
14100 stp x29, x30, [sp, #-0x60]!
14104 stp x19, x20, [sp, #0x10]
14108 stp x21, x22, [sp, #0x20]
1410c stp x23, x24, [sp, #0x30]
14110 stp x25, x26, [sp, #0x40]
14114 str x27, [sp, #0x50]
14118 mov x29, sp
1411c bl #0x2000
14120 sub sp, sp, #0x800
14124 mov x20, x0
14128 str wzr, [sp, #0x64]
1412c mov x27, #0
14130 mov w26, #0
14134 mov w24, #0
14138 mov w21, #0
1413c mov w19, #0
14140 adrp x12, #0x14a000
14144 cbnz x20, #0x14168
14148 mov w5, #0x124
1414c mov w4, #0x123
14150 mov w3, #0x122
14154 mov w2, #0x121
14158 mov w1, #0x120
1415c mov w0, #0xbe9
14160 bl #0x10920
14164 b #0x14cc8
14168 ldr w13, [x20, #0x2ec]
1416c str x20, [sp, #0x90]
14170 mov w14, #0
14174 str wzr, [sp, #0x60]
14178 cbz w13, #0x141b8
1417c mov x15, #0x30
14180 sub w13, w13, #1
14184 add x8, x13, #0x10
14188 mul x9, x8, x15
1418c madd x8, x13, x15, x20
14190 ldr x10, [x9, x20]
14194 ldr w11, [x10]
14198 ldr w8, [x8, #0x2f8]
1419c lsr w9, w11, w8
141a0 and w10, w9, #1
141a4 orr w8, w10, w14, lsl #1
141a8 uxtb w14, w8
141ac cbnz w13, #0x14180
141b0 str w14, [sp, #0x60]
141b4 adrp x12, #0x14a000
141b8 mov x8, #0x4a40
141bc add x23, x20, x8
141c0 mov w22, #0
141c4 add x21, x20, #0x638
141c8 mov w11, #1
141cc mov w27, #0
141d0 b #0x141d8
141d4 adrp x12, #0x14a000
141d8 ldur w8, [x21, #-8]
141dc cbz w8, #0x142a4
141e0 ldr x25, [x21]
141e4 cbz x25, #0x142a4
141e8 ldr x19, [x21, #0x30]
141ec cbz x19, #0x142a4
141f0 ldr w9, [x21, #0x5b8]
141f4 mov x10, #0x120
141f8 ldr x8, [x20, #0x42c8]
141fc madd x10, x9, x10, x8
14200 ldr w9, [x10, #0xd0]
14204 add x8, x10, x9, lsl #5
14208 ldr w9, [x8, #0x54]
1420c cbnz w9, #0x142a4
14210 add x8, sp, #0x160
14214 stp xzr, xzr, [x8]
14218 mov x15, x19
1421c stp xzr, xzr, [x8, #0x10]
14220 stp xzr, xzr, [x8, #0x20]
14224 stp xzr, xzr, [x8, #0x30]
14228 stp xzr, xzr, [x8, #0x40]
1422c stp xzr, xzr, [x8, #0x50]
14230 lsl w8, w11, w22
14234 orr w27, w8, w27
14238 ldr x8, [x12, #0x590]
1423c blr x8
14240 add x1, sp, #0x160
14244 mov x0, x25
14248 blr x19
1424c add x12, sp, #0x1a0
14510 add x8, sp, #0x68
14514 stp xzr, xzr, [x8]
14518 stp xzr, xzr, [x8, #0x10]
1451c str xzr, [x8, #0x20]
14520 ldr x8, [x20, #0x3bc0]
14524 cbz x8, #0x14568
14528 ldr x0, [x20, #0x3ba0]
1452c add x1, sp, #0x68
14530 bl #0x22ea8
14534 tbz w0, #0x1f, #0x14568
14538 cmp w0, #0
1453c csel w0, w0, wzr, lt
14540 csdb 
14544 mov w1, w0
14548 mov w0, #0xcd5
1454c mov w6, #0x138
14550 mov w5, #0x137
14554 mov w4, #0x136
14558 mov w3, #0x135
1455c mov w2, #0x134
14560 bl #0x10920
14564 b #0x14cc4
14568 ldr w8, [sp, #0x68]
1456c cbz w8, #0x14cc4
14570 ldr w11, [sp, #0x78]
14574 mov w26, #1
22ef0 add x24, x22, #0xf40
22ef4 ldr x8, [x24]
22ef8 cbz x8, #0x23564
22efc add x25, x22, #0xf10
22f00 ldr x8, [x25]
22f04 cbz x8, #0x23564
22f08 stp xzr, xzr, [x20]
22f0c add x19, x22, #0xf00
22f10 stp xzr, xzr, [x20, #0x10]
22f14 mov x9, #0x328
22f18 str xzr, [x20, #0x20]
22f1c ldr w8, [x19]
22f20 mov w1, #0
22f24 ldr x0, [x24]
22f28 mul x2, x8, x9
22f2c bl #0x2080
22f30 ldr w8, [x19]
22f34 mov w21, #0
22f38 mov w10, #1
22f3c mov w11, #2
22f40 cbz w8, #0x22fa8
22f44 ubfx x8, x21, #0, #0x20
22f48 mov x9, #0x318
22f4c mul x26, x8, x9
22f50 ldr x8, [x25]
22f54 str x26, [sp, #0x10]
22f58 add x9, x26, x8
22f5c ldr x19, [x9, #0x300]
22f60 str x19, [sp, #0x18]
22f64 cbnz x19, #0x22fc8
22f68 mov w6, #0x1b4
22f6c mov w5, #0x1b3
22f70 mov w4, #0x1b2
22f74 mov w3, #0x1b1
22f78 mov w2, #0x1b0
22f7c mov w1, w21
22f80 mov w0, #0x11d4
22f84 bl #0x10960
22f88 mov w10, #1
22f8c ldr w26, [sp]
22f90 add x19, x22, #0xf00
22f94 ldr w8, [x19]
22f98 add w21, w21, #1
22f9c cmp w21, w8
22fa0 b.lo #0x22f44
22fa4 mov w11, #2
22fa8 cbz w27, #0x23548
22fac ldr x8, [x24]
22fb0 str x8, [x20, #8]
22fb4 ldr w9, [x19]
22fb8 str w9, [x20, #0x10]
22fbc cbnz w26, #0x23558
22fc0 str w10, [x20]
22fc4 b #0x23568
22fc8 mov w1, w21
22fcc mov x0, x22
22fd0 bl #0x22b98
22fd4 cbz w0, #0x22f88
22fd8 ldr x8, [x25]
22fdc mov w10, #1
22fe0 ldr w9, [x26, x8]
22fe4 lsl w11, w10, w9
22fe8 ldr w10, [x20, #0x20]
22fec add x9, sp, #0x80
22ff0 stp xzr, xzr, [x9]
22ff4 stp xzr, xzr, [x9, #0x10]
22ff8 orr w8, w11, w10
22ffc stp xzr, xzr, [x9, #0x20]
23000 str w8, [x20, #0x20]
23004 str xzr, [x9, #0x30]
23008 ldr x8, [x19]
2300c ldr x19, [x8, #0x68]
23010 adrp x9, #0x14a000
23014 ldr x8, [x9, #0x590]
23018 mov x15, x19
2301c blr x8
23020 ldr x0, [sp, #0x18]
23024 add x1, sp, #0x80
23028 blr x19
e3734 adrp x8, #0xe2000
e3738 add x8, x8, #0xf30
e373c adrp x9, #0xe4000
e3740 add x9, x9, #0x730
e3744 str x8, [x19, #0x30]
e3748 str x9, [x19, #0x110]
e37e8 mov x2, x19
e37ec mov x1, x22
e37f0 mov w0, w20
e37f4 bl #0xe4788
e37f8 mov w21, w0
e37fc cbnz w21, #0xe38c0
e3800 adrp x8, #0xf4000
e3804 add x8, x8, #0xb40
e3808 adrp x9, #0xf4000
e380c add x9, x9, #0xcd0
e3810 stp x8, x9, [x19, #0x70]
f4b40 stp x19, x20, [sp, #-0x20]!
f4b44 str x21, [sp, #0x10]
f4b48 stp x29, x30, [sp, #-0xc0]!
f4b4c mov x29, sp
f4b50 cmp w0, #0xb
f4b54 adrp x8, #0x1e2000
f4b58 add x8, x8, #0x330
f4b5c csel w9, w0, wzr, lt
f4b60 mov x21, x1
f4b64 ldr x20, [x8, w9, sxtw #3]
f4b68 mov w19, #0
f4b6c cbnz x20, #0xf4b78
f4b70 mov w19, #2
f4b74 b #0xf4bec
f4b78 add x8, sp, #0x10
f4b7c add x9, x8, #0xb0
f4b80 stp xzr, xzr, [x8], #0x10
f4b84 cmp x8, x9
f4b88 b.ne #0xf4b80
f4b8c ldr x0, [x20, #0x18]
f4b90 add x2, sp, #0x10
f4b94 mov w1, #6
f4b98 bl #0x1012b0
f4b9c cbnz w0, #0xf4be8
f4ba0 ldr w12, [sp, #0x10]
f4ba4 ubfiz w10, w12, #0xf, #1
f4ba8 orr w8, w10, #0x4000
f4bac tst w12, #2
f4bb0 csel w11, w10, w8, eq
f4bb4 orr w8, w11, #0x2000
f4bb8 tst w12, #4
f4bbc csel w10, w11, w8, eq
f4bc0 tbz w12, #3, #0xf4bd0
f4bc4 and w8, w12, #0xffff0000
f4bc8 str w8, [x20, #0x58]
f4bcc orr w10, w10, #0x4000000
f4bd0 tst w12, #0x10
f4bd4 str wzr, [x21, #4]
f4bd8 orr w8, w10, #0x1000
f4bdc csel w8, w10, w8, eq
f4be0 str w8, [x21]
f4be4 b #0xf4bec
f4be8 mov w19, #7
f4bec mov w0, w19
f4bf0 ldp x29, x30, [sp], #0xc0
f4bf4 ldr x21, [sp, #0x10]
f4bf8 ldp x19, x20, [sp], #0x20
f4bfc ret 
1012b0 stp x19, x20, [sp, #-0x10]!
1012b4 stp x29, x30, [sp, #-0x20]!
1012b8 mov x29, sp
1012bc mov x19, x2
1012c0 mov w20, #0
1012c4 cbz x19, #0x1018c0
1012c8 cbz x0, #0x1018c0
1012cc and w0, w0, #0xff
1012d0 cmp w1, #6
1012d4 b.eq #0x1014ec
1012d8 cmp w1, #0xc
1012dc b.eq #0x10132c
1014ec str wzr, [x19]
1014f0 mov x7, #0x2000
1014f4 cbz w0, #0x101504
1014f8 cmp w0, #1
1014fc csel x9, xzr, x7, ne
101500 b #0x101508
101504 mov x9, #0
101508 adrp x6, #0x1c6000
10150c ldr x8, [x6, #0xfb0]
101510 add x9, x8, x9
101514 add x10, x9, #0x94, lsl #12
101518 ldr w11, [x10, #0x110]
10151c ubfx w9, w11, #1, #1
101520 orr w8, w9, #2
101524 tst w11, #0x200
101528 csel w10, w9, w8, eq
10152c orr w8, w10, #4
101530 tst w11, #0x20000
101534 csel w9, w10, w8, eq
101538 orr w8, w9, #8
10153c tst w11, #0x2000000
101540 csel w10, w9, w8, eq
101544 orr w8, w10, #0x10
101548 tst w11, #0x200000
10154c csel w12, w10, w8, eq
101550 cbz w0, #0x101560
101554 cmp w0, #1
101558 csel x9, xzr, x7, ne
10155c b #0x101564
101560 mov x9, #0
101564 ldr x8, [x6, #0xfb0]
101568 add x9, x9, x8
10156c add x10, x9, #0x94, lsl #12
101570 ldr w11, [x10, #0x110]
101574 and w9, w11, #1
101578 tbz w11, #8, #0x101580
10157c orr w9, w9, #2
101580 orr w8, w9, #4
101584 tst w11, #0x10000
101588 csel w9, w9, w8, eq
10158c orr w8, w9, #0x10
101590 tst w11, #0x100000
101594 csel w10, w9, w8, eq
101598 orr w8, w10, #0x20
10159c tst w11, #0x10000000
1015a0 csel w9, w10, w8, eq
1015a4 orr w8, w9, #8
1015a8 tst w11, #0x1000000
1015ac csel w9, w9, w8, eq
1015b0 and w1, w9, w12
1015b4 bl #0x127330
1015b8 and w15, w1, #1
1015bc tbz w1, #1, #0x1015c4
1015c0 orr w15, w15, #2
1015c4 tst w1, #4
1015c8 orr w8, w15, #4
1015cc csel w9, w15, w8, eq
1015d0 orr w8, w9, #8
1015d4 tst w1, #8
1015d8 csel w10, w9, w8, eq
1015dc ldr w9, [x19]
1015e0 orr w8, w10, #0x10
1015e4 tst w1, #0x10
1015e8 csel w10, w10, w8, eq
1015ec orr w10, w10, w9
1015f0 str w10, [x19]
127330 cbz w0, #0x127348
127334 cmp w0, #1
127338 b.ne #0x127348
12733c mov x9, #0x2000
127340 mov x13, #0x2000
127344 b #0x127350
127348 mov x13, #0
12734c mov x9, #0
127350 adrp x14, #0x1c6000
127354 ldr x8, [x14, #0xfb0]
127358 add x9, x8, x9
12735c add x10, x9, #0x94, lsl #12
127360 ldr w11, [x10, #0x110]
127364 ubfx w9, w11, #1, #1
127368 tst w11, #0x200
12736c orr w8, w9, #2
127370 csel w10, w9, w8, eq
127374 orr w8, w10, #4
127378 tst w11, #0x20000
12737c csel w9, w10, w8, eq
127380 tst w11, #0x2000000
127384 orr w8, w9, #8
127388 csel w10, w9, w8, eq
12738c orr w8, w10, #0x10
127390 tst w11, #0x200000
127394 csel w12, w10, w8, eq
127398 ubfiz w10, w12, #1, #1
12739c orr w8, w10, #0x200
1273a0 tst w12, #2
1273a4 csel w11, w10, w8, eq
1273a8 orr w8, w11, #0x20000
1273ac tst w12, #4
1273b0 csel w10, w11, w8, eq
1273b4 orr w8, w10, #0x2000000
1273b8 tst w12, #8
1273bc csel w11, w10, w8, eq
1273c0 orr w8, w11, #0x200000
1273c4 tst w12, #0x10
1273c8 csel w10, w11, w8, eq
1273cc orr w8, w10, #1
1273d0 tst w1, #1
1273d4 csel w11, w10, w8, eq
1273d8 orr w8, w11, #0x100
1273dc tst w1, #2
1273e0 csel w10, w11, w8, eq
1273e4 orr w8, w10, #0x10000
1273e8 tst w1, #4
1273ec csel w11, w10, w8, eq
1273f0 orr w8, w11, #0x100000
1273f4 tst w1, #0x10
1273f8 csel w10, w11, w8, eq
1273fc orr w8, w10, #0x10000000
127400 tst w1, #0x20
127404 csel w11, w10, w8, eq
127408 orr w8, w11, #0x1000000
12740c tst w1, #8
127410 csel w11, w11, w8, eq
127414 ldr x8, [x14, #0xfb0]
127418 add x9, x8, x13
12741c add x10, x9, #0x94, lsl #12
127420 str w11, [x10, #0x110]
127424 ret 
e2f30 stp x19, x20, [sp, #-0x20]!
e2f34 stp x21, x22, [sp, #0x10]
e2f38 stp x29, x30, [sp, #-0x10]!
e2f3c mov x29, sp
e2f40 adrp x8, #0x14a000
e2f44 ldr x8, [x8, #0x10]
e2f48 mov w20, w0
e2f4c mov w21, w1
e2f50 mov w22, w2
e2f54 mov w19, #0
e2f58 blr x8
e2f5c uxtb w8, w0
e2f60 cmp w8, #2
e2f64 b.ls #0xe2f70
e2f68 mov w19, #5
e2f6c b #0xe2fe8
e2f70 cmp w20, #0xb
e2f74 csel w8, w20, wzr, lt
e2f78 sxtw x9, w8
e2f7c mov x10, #0x1b18
e2f80 mul x10, x9, x10
e2f84 adrp x8, #0x220000
e2f88 add x8, x8, #0xf4
e2f8c ldr w9, [x10, x8]
e2f90 adrp x8, #0x191000
e2f94 add x8, x8, #0xf60
e2f98 cmp w9, #0x13
e2f9c csel w10, wzr, w9, ge
e2fa0 ldr w9, [x8, w10, sxtw #2]
e2fa4 cmp w9, #2
e2fa8 b.eq #0xe2fd8
e2fac cmp w9, #3
e2fb0 b.eq #0xe2fc4
e2fb4 cmp w9, #4
e2fb8 b.ne #0xe2fe8
e2fbc mov w19, #0
e2fc0 b #0xe2fe8
e2fc4 mov w2, w22
e2fc8 mov w1, w21
e2fcc mov w0, w20
e2fd0 bl #0xe8ed0
e2fd4 b #0xe2fe4
e2fd8 mov w1, w21
e2fdc mov w0, w20
e2fe0 bl #0xf4e68
e2fe4 mov w19, w0
f4e68 stp x29, x30, [sp, #-0x40]!
f4e6c stp x19, x20, [sp, #0x10]
f4e70 stp x21, x22, [sp, #0x20]
f4e74 str x23, [sp, #0x30]
f4e78 mov x29, sp
f4e7c bl #0x2000
f4e80 sub sp, sp, #0xb0
f4e84 tst w1, #0x8000
f4e88 cset w10, ne
f4e8c orr w8, w10, #2
f4e90 tst w1, #0x4000
f4e94 csel w11, w10, w8, eq
f4e98 orr w8, w11, #4
f4e9c tst w1, #0x2000
f4ea0 csel w10, w11, w8, eq
f4ea4 orr w8, w10, #0x10
f4ea8 tst w1, #0x1000
f4eac csel w21, w10, w8, eq
f4eb0 mov w19, w0
f4eb4 mov w22, #0
f4eb8 tbz w1, #0x1a, #0xf4ec0
f4ebc bl #0xf65b8
f4ec0 cbz w21, #0xf4eec
f4ec4 cmp w19, #0xb
f4ec8 csel w8, w19, wzr, lt
f4ecc adrp x9, #0x1e2000
f4ed0 add x9, x9, #0x330
f4ed4 sxtw x10, w8
f4ed8 mov x8, #0x1b18
f4edc ldr x20, [x9, x10, lsl #3]
f4ee0 mul x11, x10, x8
f4ee4 cbnz x20, #0xf4f0c
f4ee8 mov w22, #2
f4eec mov w0, w22
f4ef0 add sp, sp, #0xb0
f4ef4 bl #0x2020
f4ef8 ldr x23, [sp, #0x30]
f4efc ldp x21, x22, [sp, #0x20]
f4f00 ldp x19, x20, [sp, #0x10]
f4f04 ldp x29, x30, [sp], #0x40
f4f08 ret 
f4f0c add x8, sp, #4
f4f10 add x9, x8, #0xa0
f4f14 stp xzr, xzr, [x8], #0x10
f4f18 cmp x8, x9
f4f1c b.ne #0xf4f14
f4f20 str xzr, [x8]
f4f24 str wzr, [x8, #8]
f4f28 tbz w21, #1, #0xf4f44
f4f2c adrp x8, #0x220000
f4f30 add x8, x8, #0x4c0
f4f34 ldr w9, [x11, x8]
f4f38 tbz w9, #0x10, #0xf4f44
f4f3c mov w0, w19
f4f40 bl #0xf78c0
f4f44 mov w19, #0
f4f48 mov w23, #2
f4f4c ldr w8, [x20, #0xbc]
f4f50 cmp w8, #2
f4f54 csel w8, w8, w23, lo
f4f58 cmp w19, w8
f4f5c b.hs #0xf4eec
f4f60 ubfx x8, x19, #0, #0x20
f4f64 str w21, [sp]
f4f68 add x9, x8, #3
f4f6c ldr x0, [x20, x9, lsl #3]
f4f70 mov x2, sp
f4f74 mov w1, #0x14
f4f78 bl #0x100790
f4f7c add w19, w19, #1
f4f80 b #0xf4f4c
101138 ldr w20, [x21]
10113c mov w19, #1
101140 mov w21, w20
101144 cbz w20, #0x101224
101148 tst w19, w20
10114c b.eq #0x101164
101150 mov w1, w19
101154 mov x0, x25
101158 bl #0x105980
10115c cbz x0, #0x101164
101160 bl #0xda090
101164 lsr w21, w21, #1
101168 lsl w19, w19, #1
10116c cbnz w21, #0x101148
101170 b #0x101224
101174 mov w1, w24
105980 str x19, [sp, #-0x10]!
105984 stp x29, x30, [sp, #-0x10]!
105988 mov x29, sp
10598c ubfx x10, x0, #8, #8
105990 cmp w10, #0xb
105994 and w11, w0, #0xff
105998 b.hs #0x105a20
10599c adrp x8, #0x21e000
1059a0 add x8, x8, #0x380
1059a4 ldr x10, [x8, x10, lsl #3]
1059a8 cmp x10, #0
1059ac ccmp w11, #2, #0xe, ne
1059b0 b.hs #0x105a20
1059b4 mov x9, #0x18
1059b8 ubfx x8, x11, #0, #0x20
1059bc madd x8, x8, x9, x10
1059c0 add x9, x8, #0xb30
1059c4 cbz x9, #0x105a20
1059c8 cmp w1, #1
1059cc b.eq #0x105a18
1059d0 sub w8, w1, #2
1059d4 tst w8, #0xfffffffd
1059d8 b.eq #0x105a10
1059dc cmp w1, #0x10
1059e0 b.eq #0x105a08
1059e4 mov x19, #0
1059e8 mov w6, #0x88
1059ec mov w5, #0x87
1059f0 mov w4, #0x86
1059f4 mov w3, #0x85
1059f8 mov w2, #0x84
1059fc mov w0, #0x6b5
105a00 bl #0x10960
105a04 b #0x105a24
105a08 ldr x19, [x9, #8]
105a0c b #0x105a24
105a10 ldr x19, [x9]
105a14 b #0x105a24
105a18 ldr x19, [x9, #0x10]
105a1c b #0x105a24
105a20 mov x19, #0
105a24 mov x0, x19
da0f8 mov w5, #0x91
da0fc mov w4, #0x90
da100 mov w3, #0x8f
da104 mov w2, #2
da108 bl #0x10920
da10c b #0xda13c
da110 bl #0xdaee0
da114 adrp x8, #0x14a000
da118 ldr x8, [x8, #0x330]
da11c mov x20, x0
da120 mov w2, #0
da124 mov w1, #0
da128 mov x0, x19
da12c blr x8
da130 cbz x20, #0xda13c
da134 mov w8, #1
a8900 stp x29, x30, [sp, #-0x30]!
a8904 stp x19, x20, [sp, #0x10]
a8908 stp x21, x22, [sp, #0x20]
a890c mov x29, sp
a8910 bl #0x2000
a8914 sub sp, sp, #0x220
a8918 adrp x8, #0x1c6000
a891c ldr x8, [x8, #0xfb0]
a8920 ldr w10, #0xa8d08
a8924 mov w20, w1
a8928 mov w19, #0
a892c ldr w9, [x8, #0x10]
a8930 and w11, w9, w10
a8934 and w9, w11, #1
a8938 orr w8, w9, #2
a893c tst w11, #0x10
a8940 csel w10, w9, w8, eq
a8944 orr w8, w10, #4
a8948 tst w11, #0x20
a894c csel w9, w10, w8, eq
a8950 orr w8, w9, #8
a8954 tst w11, #0x100
a8958 csel w10, w9, w8, eq
a895c orr w8, w10, #0x10
a8960 tst w11, #0x4000
a8964 csel w9, w10, w8, eq
a8968 orr w8, w9, #0x20
a896c tst w11, #0x1000
a8970 csel w10, w9, w8, eq
a8974 orr w8, w10, #0x80
a8978 tst w11, #0x2000
a897c csel w9, w10, w8, eq
a8980 tst w11, #4
a8984 orr w8, w9, #0x40
a8988 csel w21, w9, w8, eq
a898c cmp w0, #1
a8990 b.eq #0xa8aac
a8994 cmp w0, #2
a8aac cmp w20, #0xb
a8ab0 csel w8, w20, wzr, lt
a8ab4 sxtw x9, w8
a8ab8 mov x10, #0x1b18
a8abc adrp x8, #0x21f000
a8ac0 add x8, x8, #0x5a0
a8ac4 mul x10, x9, x10
a8ac8 mov x9, #0x1b98
a8acc add x11, x8, x9
a8ad0 add x12, x10, x11
a8ad4 ldr w8, [x12, #0x10]
a8ad8 cmp w8, #0x10
a8adc csel w9, wzr, w8, ge
a8ae0 adrp x13, #0x18f000
a8ae4 add x8, x13, #0xe20
a8ae8 ldr w22, [x8, w9, sxtw #2]
a8aec tbz w21, #0, #0xa8c60
a8c60 adrp x8, #0x190000
a8c64 add x8, x8, #0x1c8
a8c68 ldr w9, [x8, w22, sxtw #2]
a8c6c tst w9, w21
a8c70 b.eq #0xa8ce4
a8c74 mov x8, sp
a8c78 str xzr, [x8]
a8c7c cmp w20, #0xb
a8c80 b.ge #0xa8ce4
a8c84 cmp w20, #0xb
a8c88 csel w20, w20, wzr, lt
a8c8c csdb 
a8c90 sxtw x8, w20
a8c94 mov x9, #0x190
a8c98 mul x10, x8, x9
a8c9c adrp x11, #0x21f000
a8ca0 add x8, x11, #0x5a0
a8ca4 ldr x9, #0xa8d00
a8ca8 mov x12, #0x1428
a8cac add x8, x8, x9
a8cb0 add x9, x8, x12
a8cb4 ldr x21, [x10, x9]
a8cb8 cbz x21, #0xa8ce4
a8cbc adrp x8, #0x14a000
a8cc0 ldr x8, [x8, #0x590]
a8cc4 mov x15, x21
a8cc8 blr x8
a8ccc mov x1, sp
a8cd0 mov w0, w20
a8cd4 blr x21
a8cd8 cbnz w0, #0xa8ce4
a8cdc ldr w8, [sp]
a8ce0 orr w19, w8, w19
a8ce4 mov w0, w19
a8ce8 add sp, sp, #0x220
a8cec bl #0x2020
a8cf0 ldp x21, x22, [sp, #0x20]
a8cf4 ldp x19, x20, [sp, #0x10]
a8cf8 ldp x29, x30, [sp], #0x30
a8cfc ret 
28cf0 stp x29, x30, [sp, #-0x50]!
28cf4 stp x19, x20, [sp, #0x10]
28cf8 stp x21, x22, [sp, #0x20]
28cfc stp x23, x24, [sp, #0x30]
28d00 stp x25, x26, [sp, #0x40]
28d04 mov x29, sp
28d08 bl #0x2000
28d0c sub sp, sp, #0x50
28d10 mov x20, x0
28d14 mov x19, x1
28d18 cbnz x19, #0x28d3c
28d1c mov w5, #0x92
28d20 mov w4, #0x91
28d24 mov w3, #0x90
28d28 mov w2, #0x8f
28d2c mov w1, #0x8e
28d30 mov w0, #0x76e
28d34 bl #0x10920
28d38 b #0x2905c
28d3c stp xzr, xzr, [x19]
28d40 mov x8, sp
28d44 stp xzr, xzr, [x19, #0x10]
28d48 mov x1, sp
28d4c stp xzr, xzr, [x19, #0x20]
28d50 str xzr, [x19, #0x30]
28d54 ldr w0, [x20, #0x540]
28d58 stp xzr, xzr, [x8]
28d5c stp xzr, xzr, [x8, #0x10]
28d60 stp xzr, xzr, [x8, #0x20]
28d64 stp xzr, xzr, [x8, #0x30]
28d68 stp xzr, xzr, [x8, #0x40]
28d6c bl #0x306c0
28d70 ldp w8, w9, [sp, #0x38]
28d74 mov w21, w0
306c0 stp x19, x20, [sp, #-0x50]!
306c4 stp x21, x22, [sp, #0x10]
306c8 stp x23, x24, [sp, #0x20]
306cc stp x25, x26, [sp, #0x30]
306d0 str x27, [sp, #0x40]
306d4 stp x29, x30, [sp, #-0x30]!
306d8 mov x29, sp
306dc mov x19, x1
306e0 cmp x19, #0
306e4 mov w20, w0
306e8 ccmp w20, #0xb, #4, ne
306ec mov w26, #0
306f0 b.ge #0x30b04
306f4 cmp w20, #0xb
306f8 csel w20, w20, wzr, lt
306fc csdb 
30700 stp xzr, xzr, [x19]
30704 stp xzr, xzr, [x19, #0x10]
30708 sxtw x8, w20
3070c stp xzr, xzr, [x19, #0x20]
30710 mov x9, #0x1b18
30714 stp xzr, xzr, [x19, #0x30]
30718 mov w1, w20
3071c mul x21, x8, x9
30720 mov w0, #1
30724 stp xzr, xzr, [x19, #0x40]
30728 bl #0xa8900
3072c mov w22, w0
30730 cbz w22, #0x30b08
30734 mov w8, #1
30738 stp w20, w8, [x19, #0x38]
3073c adrp x8, #0x21f000
30740 add x25, x8, #0x5a0
30744 str w22, [x19, #0x40]
30748 mov w24, #0
3074c tbz w22, #0, #0x3076c
309a8 tst w22, #0x400000
309ac orr w8, w24, #0x400000
309b0 csel w10, w24, w8, eq
309b4 orr w8, w10, #0x1000
309b8 tst w22, #0x1000
309bc csel w11, w10, w8, eq
309c0 orr w8, w11, #0x8000
309c4 tst w22, #0x8000
309c8 csel w23, w11, w8, eq
309cc tbz w22, #0xe, #0x30a18
30ad0 mov w2, w23
30ad4 mov w1, w20
30ad8 mov w0, #1
30adc bl #0x33d10
30ae0 str x0, [x19, #0x20]
30ae4 cbz x0, #0x30af0
30ae8 mov w8, #1
30aec str w8, [x19, #0x28]
30af0 mov w2, w22
30af4 mov w1, w20
30af8 mov w0, #1
30afc bl #0xa8d10
33d10 mov w8, w0
33d14 cmp w8, #1
33d18 mov x0, #0
33d1c b.eq #0x33d44
33d20 cmp w8, #2
33d24 adrp x9, #0x21f000
33d28 add x8, x9, #0x5a0
33d2c ldr x10, #0x33de0
33d30 add x9, x8, x10
33d34 add x10, x9, #0xc60
33d38 add x8, x9, #0xd80
33d3c csel x11, x10, x8, eq
33d40 b #0x33d64
33d44 adrp x10, #0x21f000
33d48 add x8, x10, #0x5a0
33d4c ldr x11, #0x33de0
33d50 cmp w1, #0xb
33d54 add x8, x8, x11
33d58 csel w9, w1, wzr, lo
33d5c mov x12, #0x120
33d60 madd x11, x9, x12, x8
33d64 ldr w8, [x11, #0x10c]
33d68 orr w9, w2, w8
33d6c ldr w8, [x11, #0x108]
33d70 str w9, [x11, #0x10c]
33d74 tst w9, w8
33d78 b.eq #0x33dd8
33d7c mov w12, #1
33d80 add x10, x11, #0x114
33d84 ldaxr w8, [x10]
33d88 stlxr w9, w12, [x10]
33d8c cbnz w9, #0x33d84
33d90 dmb ish
33d94 cbnz w8, #0x33dd8
33d98 ldr w9, [x11, #0x10c]
33d9c add x10, x11, #0x110
33da0 ldr w8, [x11, #0x108]
33da4 and w12, w9, w8
33da8 ldaxr w9, [x10]
33dac orr w9, w9, w12
33db0 stlxr w8, w9, [x10]
33db4 cbnz w8, #0x33da8
33db8 dmb ish
33dbc ldr w8, [x11, #0x110]
33dc0 cbz w8, #0x33dcc
33dc4 add x0, x11, #0x110
33dc8 str wzr, [x11, #0x10c]
33dcc add x8, x11, #0x114
33dd0 stlr wzr, [x8]
33dd4 dmb ish
33dd8 ret 
2901c ldr w8, [sp, #0x28]
29020 cbz w8, #0x29050
29024 mov w8, #2
29028 str w8, [x19]
2902c ldr x8, [sp, #0x20]
29030 add x10, x20, #0x690
29034 str x8, [x20, #0x688]
29038 ldaxr w9, [x10]
2903c add w9, w9, #1
29040 stlxr w8, w9, [x10]
29044 cbnz w8, #0x29038
29048 dmb ish
2904c b #0x2905c
23520 ldr w8, [sp, #0x80]
23524 mov w10, #1
23528 cmp w8, #2
2352c b.ne #0x22f8c
23530 ldr x8, [x24]
23534 mov w26, #1
23538 str w26, [sp]
2353c add x9, x8, x12
23540 str w10, [x9, #0x308]
23544 b #0x22f90
23548 str xzr, [x20, #8]
2354c str wzr, [x20, #0x10]
23550 str wzr, [x20]
23554 cbz w26, #0x23568
23558 str w11, [x20]
2355c str xzr, [x20, #0x18]
23560 b #0x23568
23564 ldr w23, #0x23590
14ca8 cmp w8, #2
14cac b.ne #0x14cc4
14cb0 mov x8, #0x4058
14cb4 str w25, [x20, x8]
14cb8 ldr x8, [sp, #0x80]
14cbc mov w24, #1
14cc0 str x8, [x20, #0x4060]
14cc4 ldp w19, w21, [sp, #0x60]
14cc8 add x3, sp, #0x68
14ccc mov w2, w19
14cd0 mov w1, w21
14cd4 mov x0, x27
14cd8 bl #0x13ef8
14cdc cbz w24, #0x14cfc
14ce0 ldr x19, [x27, #0x30]
14ce4 adrp x8, #0x14a000
14ce8 ldr x8, [x8, #0x590]
14cec mov x15, x19
14cf0 blr x8
14cf4 ldr x0, [x27, #8]
14cf8 blr x19
14cfc mov w0, w26
14e2c mov x19, #0x4058
14e30 ldr w8, [x21, x19]
14e34 mov x27, #0x318
14e38 cbz w8, #0x14f24
14e3c mov w8, #-1
14e40 ldr x9, [x24, #0xbb0]
14e44 str w8, [sp, #0x10]
14e48 ldr x8, [x21, #0x4060]
14e4c str x8, [sp, #0x18]
14e50 tbz w9, #0x10, #0x14e7c
14e54 mov w2, #0x10
14e58 add x1, sp, #0x10
14e5c mov w0, #0x10
14e60 bl #0x10580
14e64 ldr w8, [x25, #0xf80]
14e68 tbz w8, #9, #0x14e7c
14e6c ldr x4, [sp, #0x18]
14e70 add x1, x26, #0x9d0
14e74 ldr w3, [sp, #0x10]
14e78 bl #0xf478
14e7c ldr x22, [x21, #0x3ba0]
14e80 str wzr, [x21, x19]
14e84 cbz x22, #0x14f24
14e88 mov x8, #0x10d0
14e8c add x10, x22, x8
14e90 mov w11, #0
14e94 ldaxr w8, [x10]
14e98 stlxr w9, w11, [x10]
14e9c cbnz w9, #0x14e94
14ea0 dmb ish
14ea4 cbz w8, #0x14ec4
14ea8 mov x8, #0x1058
14eac add x0, x22, x8
14eb0 adrp x8, #0x14a000
14eb4 ldr x8, [x8, #0x330]
14eb8 mov w2, #0
14ebc mov w1, #0
14ec0 blr x8
14ec4 ldr w8, [x22, #0xf00]
14ec8 mov w23, #0
14ecc adrp x25, #0x14a000
14ed0 cbz w8, #0x14f28
14ed4 mov w1, w23
14ed8 mov x0, x22
14edc bl #0x22b98
14ee0 cbz w0, #0x14f10
14ee4 ldr x8, [x22, #0xf10]
14ee8 ubfx x9, x23, #0, #0x20
14eec madd x9, x9, x27, x8
14ef0 ldr x20, [x9, #0x300]
14ef4 ldr x8, [x20]
14ef8 ldr x19, [x8, #0x78]
14efc ldr x8, [x25, #0x590]
14f00 mov x15, x19
14f04 blr x8
14f08 mov x0, x20
14f0c blr x19
29080 mov w11, #0
29084 add x10, x0, #0x690
29088 ldaxr w8, [x10]
2908c stlxr w9, w11, [x10]
29090 cbnz w9, #0x29088
29094 dmb ish
29098 cbz w8, #0x290a8
2909c ldr x1, [x0, #0x688]
290a0 mov w0, #1
290a4 b #0x33de8
290a8 ret 
33de8 stp x19, x20, [sp, #-0x50]!
33dec stp x21, x22, [sp, #0x10]
33df0 stp x23, x24, [sp, #0x20]
33df4 stp x25, x26, [sp, #0x30]
33df8 str x27, [sp, #0x40]
33dfc stp x29, x30, [sp, #-0x10]!
33e00 mov x29, sp
33e04 cmp w0, #1
33e08 b.eq #0x33e30
33e0c adrp x8, #0x21f000
33e10 add x8, x8, #0x5a0
33e14 ldr x9, #0x33f08
33e18 add x9, x8, x9
33e1c cmp w0, #2
33e20 add x10, x9, #0xc60
33e24 add x8, x9, #0xd80
33e28 csel x25, x10, x8, eq
33e2c b #0x33e54
33e30 ldr w8, [x1, #8]
33e34 ldr x11, #0x33f08
33e38 mov x12, #0x120
33e3c cmp w8, #0xb
33e40 csel w9, wzr, w8, hs
33e44 adrp x10, #0x21f000
33e48 add x8, x10, #0x5a0
33e4c add x8, x8, x11
33e50 madd x25, x9, x12, x8
33e54 mov w10, #0
33e58 ldaxr w22, [x1]
33e5c stlxr w9, w10, [x1]
33e60 cbnz w9, #0x33e58
33e64 dmb ish
33e68 mov w20, #0
33e6c adrp x27, #0x14a000
33e70 mov w26, #1
33e74 lsl w23, w26, w20
33e78 cbz w22, #0x33eec
33e7c tst w23, w22
33e80 b.eq #0x33ee0
33e84 ldr x21, [x25, w20, uxtw #3]
33e88 cbz x21, #0x33ee0
33e8c ldr x19, [x21, #8]
33e90 ldr x9, [x27, #0x590]
33e94 ldr x24, [x21, #0x20]
33e98 mov x15, x19
33e9c blr x9
33ea0 ldr x1, [x21, #0x10]
33ea4 mov w0, w23
33ea8 blr x19
33eac ldr w8, [x21, #0x2c]
33eb0 cmp w8, #1
33eb4 b.ne #0x33ec4
33eb8 mov x0, x21
33ebc bl #0xa9a30
33ec0 b #0x33ed0
33ec4 b.ls #0x33ed0
33ec8 sub w8, w8, #1
33ecc str w8, [x21, #0x2c]
33ed0 mov x21, x24
33ed4 cbnz x24, #0x33e8c
33ed8 mvn w8, w23
33edc and w22, w8, w22
33ee0 add w20, w20, #1
33ee4 cmp w20, #0x20
33ee8 b.lo #0x33e74
33eec ldp x29, x30, [sp], #0x10
33ef0 ldr x27, [sp, #0x40]
33ef4 ldp x25, x26, [sp, #0x30]
33ef8 ldp x23, x24, [sp, #0x20]
33efc ldp x21, x22, [sp, #0x10]
33f00 ldp x19, x20, [sp], #0x50
33f04 ret 
af364 mov w8, #0x2000
af368 str w8, [sp]
af36c mov w8, #0x8000
af370 str w8, [sp, #8]
af374 mov w8, #0x4000000
af378 mov w9, #0x4000
af37c str w8, [sp, #0x10]
af380 ldr w8, [x20, #0x1788]
af384 str w9, [sp, #4]
af388 mov w9, #0x1000
af38c str w9, [sp, #0xc]
af390 add w9, w8, #5
af394 cmp w9, #8
af398 b.hs #0xaf420
af39c mov w19, #0
af3a0 mov x26, sp
af3a4 adrp x27, #0x9f000
af3a8 ldr w21, [x26, w19, uxtw #2]
af3ac mov w7, #0x20
af3b0 mov w6, #0
af3b4 mov x5, x24
af3b8 mov x4, #0
af3bc mov w2, w21
af3c0 add x3, x27, #0x760
af3c4 mov w1, w23
af3c8 mov w0, #1
af3cc bl #0xa9be0
af3d0 ldr w8, [x20, #0x1788]
9f760 stp x19, x20, [sp, #-0x20]!
9f764 str x21, [sp, #0x10]
9f768 stp x29, x30, [sp, #-0x10]!
9f76c mov x29, sp
9f770 mov w20, w0
9f774 cbz x1, #0x9f7d4
9f778 ldr w19, [x1]
9f77c cmp w19, #0xb
9f780 b.ge #0x9f7d4
9f784 cmp w19, #0xb
9f788 csel w19, w19, wzr, lt
9f78c csdb 
9f790 sxtw x8, w19
9f794 mov x9, #0x190
9f798 mul x10, x8, x9
9f79c adrp x11, #0x21f000
9f7a0 add x9, x11, #0x5a0
9f7a4 ldr x8, #0x9f7e8
9f7a8 add x8, x9, x8
9f7ac ldr x21, [x10, x8]
9f7b0 cbz x21, #0x9f7d4
9f7b4 adrp x8, #0x14a000
9f7b8 ldr x8, [x8, #0x590]
9f7bc mov x15, x21
9f7c0 blr x8
9f7c4 mov w2, #0
9f7c8 mov w1, w20
9f7cc mov w0, w19
9f7d0 blr x21
9f7d4 ldp x29, x30, [sp], #0x10
9f7d8 ldr x21, [sp, #0x10]
9f7dc ldp x19, x20, [sp], #0x20
9f7e0 ret 
RVA 14c6a0 vtable +68 / +78: 0x28cf0 0x29080
RVA a8d00 literal: 0x32b88
RVA a8d08 literal: 0x117135
