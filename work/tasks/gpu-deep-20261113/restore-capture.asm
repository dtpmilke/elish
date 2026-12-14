
C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1h.sys:	file format coff-arm64

Disassembly of section PAGE:

000000014025e000 <PAGE>:
1402b4290: b9513aa9    	ldr	w9, [x21, #0x1138]
1402b4294: 18001ba8    	ldr	w8, 0x1402b4608 <PAGE+0x56608>
1402b4298: 6b09015f    	cmp	w10, w9
1402b429c: 1a881169    	csel	w9, w11, w8, ne
1402b42a0: f94002a8    	ldr	x8, [x21]
1402b42a4: b921051f    	str	wzr, [x8, #0x2104]
1402b42a8: f94002a9    	ldr	x9, [x21]
1402b42ac: 91408d2a    	add	x10, x9, #0x23, lsl #12 // =0x23000
1402b42b0: b909415b    	str	w27, [x10, #0x940]
1402b42b4: 97f5a43d    	bl	0x14001d3a8 <.text+0x1b3a8>
1402b42b8: 2a0003ec    	mov	w12, w0
1402b42bc: aa1503e0    	mov	x0, x21
1402b42c0: 97f5a706    	bl	0x14001ded8 <.text+0x1bed8>
1402b42c4: f949bea8    	ldr	x8, [x21, #0x1378]
1402b42c8: 5280000b    	mov	w11, #0x0               // =0
1402b42cc: 2a0003ed    	mov	w13, w0
1402b42d0: b4000108    	cbz	x8, 0x1402b42f0 <PAGE+0x562f0>
1402b42d4: f949baa8    	ldr	x8, [x21, #0x1370]
1402b42d8: b40000c8    	cbz	x8, 0x1402b42f0 <PAGE+0x562f0>
1402b42dc: 97f5a6e5    	bl	0x14001de70 <.text+0x1be70>
1402b42e0: 2a0003e8    	mov	w8, w0
1402b42e4: 97f5a6cf    	bl	0x14001de20 <.text+0x1be20>
1402b42e8: 0b080008    	add	w8, w0, w8
1402b42ec: 1100310b    	add	w11, w8, #0xc
1402b42f0: 0b0c01a8    	add	w8, w13, w12
1402b42f4: 0b0b0109    	add	w9, w8, w11
1402b42f8: 11003537    	add	w23, w9, #0xd
1402b42fc: 2a1703e1    	mov	w1, w23
1402b4300: aa1503e0    	mov	x0, x21
1402b4304: 97f599d9    	bl	0x14001aa68 <.text+0x18a68>
1402b4308: aa0003f6    	mov	x22, x0
1402b430c: 8b374ad9    	add	x25, x22, w23, uxtw #2
1402b4310: b5000136    	cbnz	x22, 0x1402b4334 <PAGE+0x56334>
1402b4314: 528003e5    	mov	w5, #0x1f               // =31
1402b4318: 528003c4    	mov	w4, #0x1e               // =30
1402b431c: 528003a3    	mov	w3, #0x1d               // =29
1402b4320: 52800382    	mov	w2, #0x1c               // =28
1402b4324: 52800361    	mov	w1, #0x1b               // =27
1402b4328: 5280cba0    	mov	w0, #0x65d              // =1629
1402b432c: 97f5717d    	bl	0x140010920 <.text+0xe920>
1402b4330: 17ffff57    	b	0x1402b408c <PAGE+0x5608c>
1402b4334: b955caa8    	ldr	w8, [x21, #0x15c8]
1402b4338: 528000a9    	mov	w9, #0x5                // =5
1402b433c: 6a09011f    	tst	w8, w9
1402b4340: 54000e00    	b.eq	0x1402b4500 <PAGE+0x56500>
1402b4344: 37080de8    	tbnz	w8, #0x1, 0x1402b4500 <PAGE+0x56500>
1402b4348: b95132a8    	ldr	w8, [x21, #0x1130]
1402b434c: 1800160a    	ldr	w10, 0x1402b460c <PAGE+0x5660c>
1402b4350: 52800009    	mov	w9, #0x0                // =0
1402b4354: 6b0a011f    	cmp	w8, w10
1402b4358: 54000181    	b.ne	0x1402b4388 <PAGE+0x56388>
1402b435c: f0fff828    	adrp	x8, 0x1401bb000
1402b4360: 913a2108    	add	x8, x8, #0xe88
1402b4364: b940010a    	ldr	w10, [x8]
1402b4368: 3400024a    	cbz	w10, 0x1402b43b0 <PAGE+0x563b0>
1402b436c: f9400508    	ldr	x8, [x8, #0x8]
1402b4370: 9100110b    	add	x11, x8, #0x4
1402b4374: b8420568    	ldr	w8, [x11], #0x20
1402b4378: 5100054a    	sub	w10, w10, #0x1
1402b437c: 0b090109    	add	w9, w8, w9
1402b4380: 35ffffaa    	cbnz	w10, 0x1402b4374 <PAGE+0x56374>
1402b4384: 1400000b    	b	0x1402b43b0 <PAGE+0x563b0>
1402b4388: f0fff828    	adrp	x8, 0x1401bb000
1402b438c: 913a6108    	add	x8, x8, #0xe98
1402b4390: b940010a    	ldr	w10, [x8]
1402b4394: 340000ea    	cbz	w10, 0x1402b43b0 <PAGE+0x563b0>
1402b4398: f9400508    	ldr	x8, [x8, #0x8]
1402b439c: 9100110b    	add	x11, x8, #0x4
1402b43a0: b8420568    	ldr	w8, [x11], #0x20
1402b43a4: 5100054a    	sub	w10, w10, #0x1
1402b43a8: 0b080129    	add	w9, w9, w8
1402b43ac: 35ffffaa    	cbnz	w10, 0x1402b43a0 <PAGE+0x563a0>
1402b43b0: b9507aa8    	ldr	w8, [x21, #0x1078]
1402b43b4: 5280016a    	mov	w10, #0xb               // =11
1402b43b8: b919e2a9    	str	w9, [x21, #0x19e0]
1402b43bc: f94046b4    	ldr	x20, [x21, #0x88]
1402b43c0: b91522aa    	str	w10, [x21, #0x1520]
1402b43c4: d282a11a    	mov	x26, #0x1508            // =5384
1402b43c8: 53061918    	ubfx	w24, w8, #6, #1
1402b43cc: 0b090308    	add	w8, w24, w9
1402b43d0: 11011513    	add	w19, w8, #0x45
1402b43d4: d0fff4a8    	adrp	x8, 0x14014a000
1402b43d8: f942c908    	ldr	x8, [x8, #0x590]
1402b43dc: aa1403ef    	mov	x15, x20
1402b43e0: d63f0100    	blr	x8
1402b43e4: f94042a0    	ldr	x0, [x21, #0x80]
1402b43e8: 52800183    	mov	w3, #0xc                // =12
1402b43ec: 531d7262    	lsl	w2, w19, #3
1402b43f0: 8b1a02a1    	add	x1, x21, x26
1402b43f4: d63f0280    	blr	x20
1402b43f8: 34000120    	cbz	w0, 0x1402b441c <PAGE+0x5641c>
1402b43fc: 52800485    	mov	w5, #0x24               // =36
1402b4400: 52800464    	mov	w4, #0x23               // =35
1402b4404: 52800443    	mov	w3, #0x22               // =34
1402b4408: 52800422    	mov	w2, #0x21               // =33
1402b440c: 52800401    	mov	w1, #0x20               // =32
1402b4410: 5280d220    	mov	w0, #0x691              // =1681
1402b4414: 97f57163    	bl	0x1400109a0 <.text+0xe9a0>
1402b4418: 17ffff1d    	b	0x1402b408c <PAGE+0x5608c>
1402b441c: d0fff748    	adrp	x8, 0x14019e000
1402b4420: 91110101    	add	x1, x8, #0x440
1402b4424: aa0103ea    	mov	x10, x1
1402b4428: 528004ab    	mov	w11, #0x25              // =37
1402b442c: b8408549    	ldr	w9, [x10], #0x8
1402b4430: 5100056b    	sub	w11, w11, #0x1
1402b4434: f94002a8    	ldr	x8, [x21]
1402b4438: b8695908    	ldr	w8, [x8, w9, uxtw #2]
1402b443c: b81fc148    	stur	w8, [x10, #-0x4]
1402b4440: 35ffff6b    	cbnz	w11, 0x1402b442c <PAGE+0x5642c>
1402b4444: 90fff7a8    	adrp	x8, 0x1401a8000
1402b4448: 91044114    	add	x20, x8, #0x110
1402b444c: aa1403ea    	mov	x10, x20
1402b4450: 528003cb    	mov	w11, #0x1e              // =30
1402b4454: b8408549    	ldr	w9, [x10], #0x8
1402b4458: 5100056b    	sub	w11, w11, #0x1
1402b445c: f94002a8    	ldr	x8, [x21]
1402b4460: b8695908    	ldr	w8, [x8, w9, uxtw #2]
1402b4464: b81fc148    	stur	w8, [x10, #-0x4]
1402b4468: 35ffff6b    	cbnz	w11, 0x1402b4454 <PAGE+0x56454>
1402b446c: f94a8aac    	ldr	x12, [x21, #0x1510]
1402b4470: 528010c8    	mov	w8, #0x86               // =134
1402b4474: b919debf    	str	wzr, [x21, #0x19dc]
1402b4478: b919daa8    	str	w8, [x21, #0x19d8]
1402b447c: 52800948    	mov	w8, #0x4a               // =74
1402b4480: 52802502    	mov	w2, #0x128              // =296
1402b4484: f90ce6ac    	str	x12, [x21, #0x19c8]
1402b4488: 91004193    	add	x19, x12, #0x10
1402b448c: 79001d88    	strh	w8, [x12, #0xe]
1402b4490: aa1303e0    	mov	x0, x19
1402b4494: b900019f    	str	wzr, [x12]
1402b4498: f800419f    	stur	xzr, [x12, #0x4]
1402b449c: b959dea8    	ldr	w8, [x21, #0x19dc]
1402b44a0: 7973b2aa    	ldrh	w10, [x21, #0x19d8]
1402b44a4: 8b384108    	add	x8, x8, w24, uxtw
1402b44a8: d37df109    	lsl	x9, x8, #3
1402b44ac: d342fd2b    	lsr	x11, x9, #2
1402b44b0: 0b2b2148    	add	w8, w10, w11, uxth
1402b44b4: 79001988    	strh	w8, [x12, #0xc]
1402b44b8: 97f5376a    	bl	0x140002260 <.text+0x260>
1402b44bc: 9104a26a    	add	x10, x19, #0x128
1402b44c0: 9103c28c    	add	x12, x20, #0xf0
1402b44c4: a8c12688    	ldp	x8, x9, [x20], #0x10
1402b44c8: a8812548    	stp	x8, x9, [x10], #0x10
1402b44cc: eb0c029f    	cmp	x20, x12
1402b44d0: 54ffffa1    	b.ne	0x1402b44c4 <PAGE+0x564c4>
1402b44d4: 9108626a    	add	x10, x19, #0x218
1402b44d8: b9507aa8    	ldr	w8, [x21, #0x1078]
1402b44dc: f90ceaaa    	str	x10, [x21, #0x19d0]
