
C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1h.sys:	file format coff-arm64

Disassembly of section .text:

0000000140002000 <.text>:
14001d3e0: a9be53f3    	stp	x19, x20, [sp, #-0x20]!
14001d3e4: f9000bf5    	str	x21, [sp, #0x10]
14001d3e8: a9bf7bfd    	stp	x29, x30, [sp, #-0x10]!
14001d3ec: 910003fd    	mov	x29, sp
14001d3f0: aa0103f3    	mov	x19, x1
14001d3f4: cb130088    	sub	x8, x4, x19
14001d3f8: 2a0203e1    	mov	w1, w2
14001d3fc: 9342fd15    	asr	x21, x8, #2
14001d400: aa0003f4    	mov	x20, x0
14001d404: 97ffffe9    	bl	0x14001d3a8 <.text+0x1b3a8>
14001d408: f948428b    	ldr	x11, [x20, #0x1080]
14001d40c: 6b0002bf    	cmp	w21, w0
14001d410: d35a6967    	ubfx	x7, x11, #26, #1
14001d414: 54000e0b    	b.lt	0x14001d5d4 <.text+0x1b5d4>
14001d418: 6b0002bf    	cmp	w21, w0
14001d41c: 1a9fa000    	csel	w0, w0, wzr, ge
14001d420: d503229f    	csdb
14001d424: 4b0002ae    	sub	w14, w21, w0
14001d428: 3400040e    	cbz	w14, 0x14001d4a8 <.text+0x1b4a8>
14001d42c: 510005cd    	sub	w13, w14, #0x1
14001d430: f9496e8c    	ldr	x12, [x20, #0x12d8]
14001d434: 4a4d11aa    	eor	w10, w13, w13, lsr #4
14001d438: 4a4a11a8    	eor	w8, w13, w10, lsr #4
14001d43c: 4a482149    	eor	w9, w10, w8, lsr #8
14001d440: 4a49214b    	eor	w11, w10, w9, lsr #8
14001d444: 510005ca    	sub	w10, w14, #0x1
14001d448: 5292cd2e    	mov	w14, #0x9669            // =38505
14001d44c: 4a4b1148    	eor	w8, w10, w11, lsr #4
14001d450: 529c040a    	mov	w10, #0xe020            // =57376
14001d454: 12000d09    	and	w9, w8, #0xf
14001d458: 1ac929c9    	asr	w9, w14, w9
14001d45c: 12000128    	and	w8, w9, #0x1
14001d460: 2a0a0108    	orr	w8, w8, w10
14001d464: cb0c0269    	sub	x9, x19, x12
14001d468: 2a083dab    	orr	w11, w13, w8, lsl #15
14001d46c: 9342fd2a    	asr	x10, x9, #2
14001d470: b82a598b    	str	w11, [x12, w10, uxtw #2]
14001d474: 91001273    	add	x19, x19, #0x4
14001d478: 3400018d    	cbz	w13, 0x14001d4a8 <.text+0x1b4a8>
14001d47c: 710001bf    	cmp	w13, #0x0
14001d480: 1a9f81ad    	csel	w13, w13, wzr, hi
14001d484: d503229f    	csdb
14001d488: 1800108c    	ldr	w12, 0x14001d698 <.text+0x1b698>
14001d48c: f9496e8b    	ldr	x11, [x20, #0x12d8]
14001d490: 510005ad    	sub	w13, w13, #0x1
14001d494: cb0b0268    	sub	x8, x19, x11
14001d498: 9342fd09    	asr	x9, x8, #2
14001d49c: b829596c    	str	w12, [x11, w9, uxtw #2]
14001d4a0: 91001273    	add	x19, x19, #0x4
14001d4a4: 35ffff4d    	cbnz	w13, 0x14001d48c <.text+0x1b48c>
14001d4a8: f9496e8b    	ldr	x11, [x20, #0x12d8]
14001d4ac: 18000f8c    	ldr	w12, 0x14001d69c <.text+0x1b69c>
14001d4b0: 9100126d    	add	x13, x19, #0x4
14001d4b4: 910011ae    	add	x14, x13, #0x4
14001d4b8: 5280000f    	mov	w15, #0x0               // =0
14001d4bc: cb0b0268    	sub	x8, x19, x11
14001d4c0: 9342fd09    	asr	x9, x8, #2
14001d4c4: b829596c    	str	w12, [x11, w9, uxtw #2]
14001d4c8: f9496e8b    	ldr	x11, [x20, #0x12d8]
14001d4cc: 12001c28    	and	w8, w1, #0xff
14001d4d0: 2a034109    	orr	w9, w8, w3, lsl #16
14001d4d4: 721e783f    	tst	w1, #0xfffffffd
14001d4d8: 3216012c    	orr	w12, w9, #0x400
14001d4dc: cb0b01a8    	sub	x8, x13, x11
14001d4e0: 9342fd09    	asr	x9, x8, #2
14001d4e4: b829596c    	str	w12, [x11, w9, uxtw #2]
14001d4e8: 52800009    	mov	w9, #0x0                // =0
14001d4ec: 54000080    	b.eq	0x14001d4fc <.text+0x1b4fc>
14001d4f0: f949f288    	ldr	x8, [x20, #0x13e0]
14001d4f4: 2a0803e9    	mov	w9, w8
14001d4f8: d360fd0f    	lsr	x15, x8, #32
14001d4fc: f9496e8c    	ldr	x12, [x20, #0x12d8]
14001d500: 530c7d2b    	lsr	w11, w9, #12
14001d504: 710000ff    	cmp	w7, #0x0
14001d508: 7a421824    	ccmp	w1, #0x2, #0x4, ne
14001d50c: cb0c01c8    	sub	x8, x14, x12
14001d510: 9342fd09    	asr	x9, x8, #2
14001d514: b829598b    	str	w11, [x12, w9, uxtw #2]
14001d518: f9496e8d    	ldr	x13, [x20, #0x12d8]
14001d51c: 910011ce    	add	x14, x14, #0x4
14001d520: 12003ca8    	and	w8, w5, #0xffff
14001d524: 2a0f410b    	orr	w11, w8, w15, lsl #16
14001d528: 910011d3    	add	x19, x14, #0x4
14001d52c: cb0d01c9    	sub	x9, x14, x13
14001d530: 9342fd2a    	asr	x10, x9, #2
14001d534: b82a59ab    	str	w11, [x13, w10, uxtw #2]
14001d538: 54000360    	b.eq	0x14001d5a4 <.text+0x1b5a4>
14001d53c: f9496e8b    	ldr	x11, [x20, #0x12d8]
14001d540: 18000b0c    	ldr	w12, 0x14001d6a0 <.text+0x1b6a0>
14001d544: cb0b0268    	sub	x8, x19, x11
14001d548: 9342fd09    	asr	x9, x8, #2
14001d54c: b829596c    	str	w12, [x11, w9, uxtw #2]
14001d550: f9496e8b    	ldr	x11, [x20, #0x12d8]
14001d554: 9100126c    	add	x12, x19, #0x4
14001d558: 9100118d    	add	x13, x12, #0x4
14001d55c: 910011ae    	add	x14, x13, #0x4
14001d560: cb0b0188    	sub	x8, x12, x11
14001d564: 9342fd09    	asr	x9, x8, #2
14001d568: b829597f    	str	wzr, [x11, w9, uxtw #2]
14001d56c: f9496e8c    	ldr	x12, [x20, #0x12d8]
14001d570: cb0c01a8    	sub	x8, x13, x12
14001d574: 9342fd09    	asr	x9, x8, #2
14001d578: b829599f    	str	wzr, [x12, w9, uxtw #2]
14001d57c: f9496e8b    	ldr	x11, [x20, #0x12d8]
14001d580: cb0b01c8    	sub	x8, x14, x11
14001d584: 9342fd09    	asr	x9, x8, #2
14001d588: b829597f    	str	wzr, [x11, w9, uxtw #2]
14001d58c: f9496e8c    	ldr	x12, [x20, #0x12d8]
14001d590: cb0c01c8    	sub	x8, x14, x12
14001d594: 91001109    	add	x9, x8, #0x4
14001d598: 9342fd2a    	asr	x10, x9, #2
14001d59c: b82a599f    	str	wzr, [x12, w10, uxtw #2]
14001d5a0: 14000039    	b	0x14001d684 <.text+0x1b684>
14001d5a4: b95b6288    	ldr	w8, [x20, #0x1b60]
14001d5a8: 340006e8    	cbz	w8, 0x14001d684 <.text+0x1b684>
14001d5ac: f9496e8b    	ldr	x11, [x20, #0x12d8]
14001d5b0: 180007ac    	ldr	w12, 0x14001d6a4 <.text+0x1b6a4>
14001d5b4: cb0b0268    	sub	x8, x19, x11
14001d5b8: 9342fd09    	asr	x9, x8, #2
14001d5bc: b829596c    	str	w12, [x11, w9, uxtw #2]
14001d5c0: b942b288    	ldr	w8, [x20, #0x2b0]
14001d5c4: b9000668    	str	w8, [x19, #0x4]
14001d5c8: b942b689    	ldr	w9, [x20, #0x2b4]
14001d5cc: b9000a69    	str	w9, [x19, #0x8]
14001d5d0: 1400002d    	b	0x14001d684 <.text+0x1b684>
14001d5d4: 6b0002bf    	cmp	w21, w0
14001d5d8: 1a9fb000    	csel	w0, w0, wzr, lt
14001d5dc: d503229f    	csdb
14001d5e0: 52807be5    	mov	w5, #0x3df              // =991
14001d5e4: 52807bc4    	mov	w4, #0x3de              // =990
14001d5e8: 52807ba3    	mov	w3, #0x3dd              // =989
14001d5ec: 52807b82    	mov	w2, #0x3dc              // =988
14001d5f0: 52807b61    	mov	w1, #0x3db              // =987
14001d5f4: 5285ab80    	mov	w0, #0x2d5c             // =11612
14001d5f8: 97ffccca    	bl	0x140010920 <.text+0xe920>
14001d5fc: 710002bf    	cmp	w21, #0x0
14001d600: 5400042d    	b.le	0x14001d684 <.text+0x1b684>
14001d604: 510006ac    	sub	w12, w21, #0x1
14001d608: f9496e8d    	ldr	x13, [x20, #0x12d8]
14001d60c: 4a8c118b    	eor	w11, w12, w12, asr #4
14001d610: 510006ae    	sub	w14, w21, #0x1
14001d614: 710006bf    	cmp	w21, #0x1
14001d618: 4a4b1188    	eor	w8, w12, w11, lsr #4
14001d61c: 7a40c9c4    	ccmp	w14, #0x0, #0x4, gt
14001d620: 4a481189    	eor	w9, w12, w8, lsr #4
14001d624: 13187d68    	asr	w8, w11, #24
14001d628: 4a49118a    	eor	w10, w12, w9, lsr #4
14001d62c: 4a4a1109    	eor	w9, w8, w10, lsr #4
14001d630: 5292cd28    	mov	w8, #0x9669             // =38505
14001d634: 4a0c012a    	eor	w10, w9, w12
14001d638: 12000d4b    	and	w11, w10, #0xf
14001d63c: 1acb2908    	asr	w8, w8, w11
14001d640: 12000109    	and	w9, w8, #0x1
14001d644: 529c040a    	mov	w10, #0xe020            // =57376
14001d648: 2a0a0129    	orr	w9, w9, w10
14001d64c: cb0d0268    	sub	x8, x19, x13
14001d650: 2a093dcb    	orr	w11, w14, w9, lsl #15
14001d654: 9342fd0a    	asr	x10, x8, #2
14001d658: b82a59ab    	str	w11, [x13, w10, uxtw #2]
14001d65c: 91001273    	add	x19, x19, #0x4
14001d660: 54000129    	b.ls	0x14001d684 <.text+0x1b684>
14001d664: 180001ac    	ldr	w12, 0x14001d698 <.text+0x1b698>
14001d668: f9496e8b    	ldr	x11, [x20, #0x12d8]
14001d66c: 510005ce    	sub	w14, w14, #0x1
14001d670: cb0b0268    	sub	x8, x19, x11
14001d674: 9342fd09    	asr	x9, x8, #2
14001d678: b829596c    	str	w12, [x11, w9, uxtw #2]
14001d67c: 91001273    	add	x19, x19, #0x4
14001d680: 35ffff4e    	cbnz	w14, 0x14001d668 <.text+0x1b668>
14001d684: aa1303e0    	mov	x0, x19
14001d688: a8c17bfd    	ldp	x29, x30, [sp], #0x10
14001d68c: f9400bf5    	ldr	x21, [sp, #0x10]
14001d690: a8c253f3    	ldp	x19, x20, [sp], #0x20
14001d694: d65f03c0    	ret
14001d698: 0badbad0    	<unknown>
14001d69c: 70108003    	adr	x3, 0x14003e69f <.text+0x3c69f>
14001d6a0: 706b0004    	adr	x4, 0x1400f36a3 <.text+0xf16a3>
14001d6a4: 70620002    	adr	x2, 0x1400e16a7 <.text+0xdf6a7>
