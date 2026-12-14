
C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1h.sys:	file format coff-arm64

Disassembly of section .text:

0000000140002000 <.text>:
14001cd10: a9bb7bfd    	stp	x29, x30, [sp, #-0x50]!
14001cd14: a90153f3    	stp	x19, x20, [sp, #0x10]
14001cd18: a9025bf5    	stp	x21, x22, [sp, #0x20]
14001cd1c: a90363f7    	stp	x23, x24, [sp, #0x30]
14001cd20: a9046bf9    	stp	x25, x26, [sp, #0x40]
14001cd24: 910003fd    	mov	x29, sp
14001cd28: 97ff94b6    	bl	0x140002000 <.text>
14001cd2c: d10183ff    	sub	sp, sp, #0x60
14001cd30: aa0003f4    	mov	x20, x0
14001cd34: f9400e88    	ldr	x8, [x20, #0x18]
14001cd38: 5280006c    	mov	w12, #0x3               // =3
14001cd3c: f948428a    	ldr	x10, [x20, #0x1080]
14001cd40: 5280003a    	mov	w26, #0x1               // =1
14001cd44: 2a0103f6    	mov	w22, w1
14001cd48: 52800035    	mov	w21, #0x1               // =1
14001cd4c: 9140b909    	add	x9, x8, #0x2e, lsl #12  // =0x2e000
14001cd50: d35afd48    	lsr	x8, x10, #26
14001cd54: b90c592c    	str	w12, [x9, #0xc58]
14001cd58: b91a8e9a    	str	w26, [x20, #0x1a8c]
14001cd5c: 37000ba8    	tbnz	w8, #0x0, 0x14001ced0 <.text+0x1aed0>
14001cd60: f9496688    	ldr	x8, [x20, #0x12c8]
14001cd64: b5000148    	cbnz	x8, 0x14001cd8c <.text+0x1ad8c>
14001cd68: 528050c5    	mov	w5, #0x286              // =646
14001cd6c: 528050a4    	mov	w4, #0x285              // =645
14001cd70: 52805083    	mov	w3, #0x284              // =644
14001cd74: 52805062    	mov	w2, #0x283              // =643
14001cd78: 52805041    	mov	w1, #0x282              // =642
14001cd7c: 52839660    	mov	w0, #0x1cb3             // =7347
14001cd80: 97ffcee8    	bl	0x140010920 <.text+0xe920>
14001cd84: 52800015    	mov	w21, #0x0               // =0
14001cd88: 140000ad    	b	0x14001d03c <.text+0x1b03c>
14001cd8c: b9517e88    	ldr	w8, [x20, #0x117c]
14001cd90: 5280008b    	mov	w11, #0x4               // =4
14001cd94: 340000e8    	cbz	w8, 0x14001cdb0 <.text+0x1adb0>
14001cd98: f9484289    	ldr	x9, [x20, #0x1080]
14001cd9c: 52800008    	mov	w8, #0x0                // =0
14001cda0: 36680069    	tbz	w9, #0xd, 0x14001cdac <.text+0x1adac>
14001cda4: f272013f    	tst	x9, #0x4000
14001cda8: 1a9f1188    	csel	w8, w12, wzr, ne
14001cdac: 1100110b    	add	w11, w8, #0x4
14001cdb0: 52800001    	mov	w1, #0x0                // =0
14001cdb4: aa1403e0    	mov	x0, x20
14001cdb8: 9400017c    	bl	0x14001d3a8 <.text+0x1b3a8>
14001cdbc: d0000968    	adrp	x8, 0x14014a000
14001cdc0: f9420908    	ldr	x8, [x8, #0x410]
14001cdc4: d2825e19    	mov	x25, #0x12f0            // =4848
14001cdc8: 0b0b000b    	add	w11, w0, w11
14001cdcc: 8b190280    	add	x0, x20, x25
14001cdd0: 11008577    	add	w23, w11, #0x21
14001cdd4: d63f0100    	blr	x8
14001cdd8: 2a1703e1    	mov	w1, w23
14001cddc: aa1403e0    	mov	x0, x20
14001cde0: 97fff722    	bl	0x14001aa68 <.text+0x18a68>
14001cde4: aa0003f3    	mov	x19, x0
14001cde8: b5000133    	cbnz	x19, 0x14001ce0c <.text+0x1ae0c>
14001cdec: 52805165    	mov	w5, #0x28b              // =651
14001cdf0: 52805144    	mov	w4, #0x28a              // =650
14001cdf4: 52805123    	mov	w3, #0x289              // =649
14001cdf8: 52805102    	mov	w2, #0x288              // =648
14001cdfc: 528050e1    	mov	w1, #0x287              // =647
14001ce00: 52839ae0    	mov	w0, #0x1cd7             // =7383
14001ce04: 97ffcee7    	bl	0x1400109a0 <.text+0xe9a0>
14001ce08: 1400002c    	b	0x14001ceb8 <.text+0x1aeb8>
14001ce0c: 52802022    	mov	w2, #0x101              // =257
14001ce10: 8b374a78    	add	x24, x19, w23, uxtw #2
14001ce14: aa1303e1    	mov	x1, x19
14001ce18: aa1403e0    	mov	x0, x20
14001ce1c: 94000563    	bl	0x14001e3a8 <.text+0x1c3a8>
14001ce20: 2a1603e2    	mov	w2, w22
14001ce24: cb130008    	sub	x8, x0, x19
14001ce28: aa0003e1    	mov	x1, x0
14001ce2c: aa1403e0    	mov	x0, x20
14001ce30: 9342fd13    	asr	x19, x8, #2
14001ce34: 94000309    	bl	0x14001da58 <.text+0x1ba58>
14001ce38: b9517e88    	ldr	w8, [x20, #0x117c]
14001ce3c: 340000a8    	cbz	w8, 0x14001ce50 <.text+0x1ae50>
14001ce40: aa0003e1    	mov	x1, x0
14001ce44: aa1403e0    	mov	x0, x20
14001ce48: 52800002    	mov	w2, #0x0                // =0
14001ce4c: 9400042b    	bl	0x14001def8 <.text+0x1bef8>
14001ce50: aa0003e1    	mov	x1, x0
14001ce54: aa1403e0    	mov	x0, x20
14001ce58: 52802002    	mov	w2, #0x100              // =256
14001ce5c: 94000553    	bl	0x14001e3a8 <.text+0x1c3a8>
14001ce60: 2a1303e5    	mov	w5, w19
14001ce64: aa0003e1    	mov	x1, x0
14001ce68: aa1403e0    	mov	x0, x20
14001ce6c: aa1803e4    	mov	x4, x24
14001ce70: 2a1703e3    	mov	w3, w23
14001ce74: 52800002    	mov	w2, #0x0                // =0
14001ce78: 9400015a    	bl	0x14001d3e0 <.text+0x1b3e0>
14001ce7c: f9414e88    	ldr	x8, [x20, #0x298]
14001ce80: aa1403e0    	mov	x0, x20
14001ce84: b900291a    	str	w26, [x8, #0x28]
14001ce88: b9407e89    	ldr	w9, [x20, #0x7c]
14001ce8c: 321a012a    	orr	w10, w9, #0x40
14001ce90: b9007e8a    	str	w10, [x20, #0x7c]
14001ce94: 97fff69f    	bl	0x14001a910 <.text+0x18910>
14001ce98: 35000120    	cbnz	w0, 0x14001cebc <.text+0x1aebc>
14001ce9c: 52805205    	mov	w5, #0x290              // =656
14001cea0: 528051e4    	mov	w4, #0x28f              // =655
14001cea4: 528051c3    	mov	w3, #0x28e              // =654
14001cea8: 528051a2    	mov	w2, #0x28d              // =653
14001ceac: 52805181    	mov	w1, #0x28c              // =652
14001ceb0: 5283a520    	mov	w0, #0x1d29             // =7465
14001ceb4: 97ffce9b    	bl	0x140010920 <.text+0xe920>
14001ceb8: 52800015    	mov	w21, #0x0               // =0
14001cebc: d0000968    	adrp	x8, 0x14014a000
14001cec0: f9420d08    	ldr	x8, [x8, #0x418]
14001cec4: 8b190280    	add	x0, x20, x25
14001cec8: d63f0100    	blr	x8
14001cecc: 1400005c    	b	0x14001d03c <.text+0x1b03c>
14001ced0: f9414e88    	ldr	x8, [x20, #0x298]
14001ced4: b9005516    	str	w22, [x8, #0x54]
14001ced8: d5033fbf    	dmb	sy
14001cedc: b95a8a88    	ldr	w8, [x20, #0x1a88]
14001cee0: 340005a8    	cbz	w8, 0x14001cf94 <.text+0x1af94>
14001cee4: f9484288    	ldr	x8, [x20, #0x1080]
14001cee8: 52800013    	mov	w19, #0x0               // =0
14001ceec: d3526509    	ubfx	x9, x8, #18, #8
14001cef0: f1006d3f    	cmp	x9, #0x1b
14001cef4: 540002a8    	b.hi	0x14001cf48 <.text+0x1af48>
14001cef8: 7100053f    	cmp	w9, #0x1
14001cefc: 54000160    	b.eq	0x14001cf28 <.text+0x1af28>
14001cf00: 7100413f    	cmp	w9, #0x10
14001cf04: 54000300    	b.eq	0x14001cf64 <.text+0x1af64>
14001cf08: 7100693f    	cmp	w9, #0x1a
14001cf0c: 540000a0    	b.eq	0x14001cf20 <.text+0x1af20>
14001cf10: 71006d3f    	cmp	w9, #0x1b
14001cf14: 540001a1    	b.ne	0x14001cf48 <.text+0x1af48>
14001cf18: 52802c28    	mov	w8, #0x161              // =353
14001cf1c: 14000013    	b	0x14001cf68 <.text+0x1af68>
14001cf20: 52806c28    	mov	w8, #0x361              // =865
14001cf24: 14000011    	b	0x14001cf68 <.text+0x1af68>
14001cf28: 528052a5    	mov	w5, #0x295              // =661
14001cf2c: 52805284    	mov	w4, #0x294              // =660
14001cf30: 52805263    	mov	w3, #0x293              // =659
14001cf34: 52805242    	mov	w2, #0x292              // =658
14001cf38: 52805221    	mov	w1, #0x291              // =657
14001cf3c: 5283ab00    	mov	w0, #0x1d58             // =7512
14001cf40: 97ffce78    	bl	0x140010920 <.text+0xe920>
14001cf44: 14000008    	b	0x14001cf64 <.text+0x1af64>
14001cf48: 52805345    	mov	w5, #0x29a              // =666
14001cf4c: 52805324    	mov	w4, #0x299              // =665
14001cf50: 52805303    	mov	w3, #0x298              // =664
14001cf54: 528052e2    	mov	w2, #0x297              // =663
14001cf58: 528052c1    	mov	w1, #0x296              // =662
14001cf5c: 5283ab80    	mov	w0, #0x1d5c             // =7516
14001cf60: 97ffce70    	bl	0x140010920 <.text+0xe920>
14001cf64: 52802428    	mov	w8, #0x121              // =289
14001cf68: f9400289    	ldr	x9, [x20]
14001cf6c: b9228128    	str	w8, [x9, #0x2280]
14001cf70: f948428a    	ldr	x10, [x20, #0x1080]
14001cf74: 365800ca    	tbz	w10, #0xb, 0x14001cf8c <.text+0x1af8c>
14001cf78: f9400e89    	ldr	x9, [x20, #0x18]
14001cf7c: 9140b929    	add	x9, x9, #0x2e, lsl #12  // =0x2e000
14001cf80: b94c4d2a    	ldr	w10, [x9, #0xc4c]
14001cf84: b90003ea    	str	w10, [sp]
14001cf88: b94003f3    	ldr	w19, [sp]
14001cf8c: 370ffef3    	tbnz	w19, #0x1, 0x14001cf68 <.text+0x1af68>
14001cf90: 1400002b    	b	0x14001d03c <.text+0x1b03c>
14001cf94: 910023e8    	add	x8, sp, #0x8
14001cf98: f9405693    	ldr	x19, [x20, #0xa8]
14001cf9c: a9007d1f    	stp	xzr, xzr, [x8]
14001cfa0: a9017d1f    	stp	xzr, xzr, [x8, #0x10]
14001cfa4: a9027d1f    	stp	xzr, xzr, [x8, #0x20]
14001cfa8: a9037d1f    	stp	xzr, xzr, [x8, #0x30]
14001cfac: aa1303ef    	mov	x15, x19
14001cfb0: a9047d1f    	stp	xzr, xzr, [x8, #0x40]
14001cfb4: a9057d1f    	stp	xzr, xzr, [x8, #0x50]
14001cfb8: 52800088    	mov	w8, #0x4                // =4
14001cfbc: 29016be8    	stp	w8, w26, [sp, #0x8]
14001cfc0: f9414e88    	ldr	x8, [x20, #0x298]
14001cfc4: b90017f6    	str	w22, [sp, #0x14]
14001cfc8: b9400909    	ldr	w9, [x8, #0x8]
14001cfcc: d0000968    	adrp	x8, 0x14014a000
14001cfd0: f942c908    	ldr	x8, [x8, #0x590]
14001cfd4: b9001be9    	str	w9, [sp, #0x18]
14001cfd8: d63f0100    	blr	x8
14001cfdc: f9404280    	ldr	x0, [x20, #0x80]
14001cfe0: 910023e1    	add	x1, sp, #0x8
14001cfe4: d63f0260    	blr	x19
14001cfe8: 36f801c0    	tbz	w0, #0x1f, 0x14001d020 <.text+0x1b020>
14001cfec: 7100001f    	cmp	w0, #0x0
14001cff0: 1a9fb000    	csel	w0, w0, wzr, lt
14001cff4: d503229f    	csdb
14001cff8: 2a0003e2    	mov	w2, w0
14001cffc: 5283b6e0    	mov	w0, #0x1db7             // =7607
14001d000: 528053e7    	mov	w7, #0x29f              // =671
14001d004: 528053c6    	mov	w6, #0x29e              // =670
14001d008: 528053a5    	mov	w5, #0x29d              // =669
14001d00c: 52805384    	mov	w4, #0x29c              // =668
14001d010: 52805363    	mov	w3, #0x29b              // =667
14001d014: 2a1603e1    	mov	w1, w22
14001d018: 97ffce42    	bl	0x140010920 <.text+0xe920>
14001d01c: 14000008    	b	0x14001d03c <.text+0x1b03c>
14001d020: 52805485    	mov	w5, #0x2a4              // =676
14001d024: 52805464    	mov	w4, #0x2a3              // =675
14001d028: 52805443    	mov	w3, #0x2a2              // =674
14001d02c: 52805422    	mov	w2, #0x2a1              // =673
14001d030: 52805401    	mov	w1, #0x2a0              // =672
14001d034: 5283b7c0    	mov	w0, #0x1dbe             // =7614
14001d038: 97ffce4a    	bl	0x140010960 <.text+0xe960>
14001d03c: 2a1503e0    	mov	w0, w21
14001d040: 910183ff    	add	sp, sp, #0x60
14001d044: 97ff93f7    	bl	0x140002020 <.text+0x20>
14001d048: a9446bf9    	ldp	x25, x26, [sp, #0x40]
14001d04c: a94363f7    	ldp	x23, x24, [sp, #0x30]
14001d050: a9425bf5    	ldp	x21, x22, [sp, #0x20]
14001d054: a94153f3    	ldp	x19, x20, [sp, #0x10]
14001d058: a8c57bfd    	ldp	x29, x30, [sp], #0x50
14001d05c: d65f03c0    	ret
