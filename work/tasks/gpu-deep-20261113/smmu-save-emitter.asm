
C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1h.sys:	file format coff-arm64

Disassembly of section .text:

0000000140002000 <.text>:
14001e500: d10083ff    	sub	sp, sp, #0x20
14001e504: f9400407    	ldr	x7, [x0, #0x8]
14001e508: 1800100c    	ldr	w12, 0x14001e708 <.text+0x1c708>
14001e50c: b90007ff    	str	wzr, [sp, #0x4]
14001e510: 910003ed    	mov	x13, sp
14001e514: b90013ff    	str	wzr, [sp, #0x10]
14001e518: f80143ff    	stur	xzr, [sp, #0x14]
14001e51c: f9496ceb    	ldr	x11, [x7, #0x12d8]
14001e520: cb0b0028    	sub	x8, x1, x11
14001e524: 9342fd09    	asr	x9, x8, #2
14001e528: b829596c    	str	w12, [x11, w9, uxtw #2]
14001e52c: 18000f08    	ldr	w8, 0x14001e70c <.text+0x1c70c>
14001e530: f940280b    	ldr	x11, [x0, #0x50]
14001e534: b90003e8    	str	w8, [sp]
14001e538: f9401408    	ldr	x8, [x0, #0x28]
14001e53c: 9100102c    	add	x12, x1, #0x4
14001e540: f90007e8    	str	x8, [sp, #0x8]
14001e544: a94025a8    	ldp	x8, x9, [x13]
14001e548: f94009aa    	ldr	x10, [x13, #0x10]
14001e54c: a9002568    	stp	x8, x9, [x11]
14001e550: b94019a8    	ldr	w8, [x13, #0x18]
14001e554: 9100118d    	add	x13, x12, #0x4
14001e558: f900096a    	str	x10, [x11, #0x10]
14001e55c: 910011ae    	add	x14, x13, #0x4
14001e560: b9001968    	str	w8, [x11, #0x18]
14001e564: f9496ceb    	ldr	x11, [x7, #0x12d8]
14001e568: cb0b0188    	sub	x8, x12, x11
14001e56c: 9342fd09    	asr	x9, x8, #2
14001e570: b829597f    	str	wzr, [x11, w9, uxtw #2]
14001e574: f940300a    	ldr	x10, [x0, #0x60]
14001e578: f9496cec    	ldr	x12, [x7, #0x12d8]
14001e57c: b940114a    	ldr	w10, [x10, #0x10]
14001e580: cb0c01a8    	sub	x8, x13, x12
14001e584: 9342fd09    	asr	x9, x8, #2
14001e588: b829598a    	str	w10, [x12, w9, uxtw #2]
14001e58c: f9403008    	ldr	x8, [x0, #0x60]
14001e590: 910011cc    	add	x12, x14, #0x4
14001e594: f9496ced    	ldr	x13, [x7, #0x12d8]
14001e598: b9401509    	ldr	w9, [x8, #0x14]
14001e59c: cb0d01ca    	sub	x10, x14, x13
14001e5a0: 9342fd48    	asr	x8, x10, #2
14001e5a4: 1200412b    	and	w11, w9, #0x1ffff
14001e5a8: b82859ab    	str	w11, [x13, w8, uxtw #2]
14001e5ac: f94840e8    	ldr	x8, [x7, #0x1080]
14001e5b0: 36d800a8    	tbz	w8, #0x1b, 0x14001e5c4 <.text+0x1c5c4>
14001e5b4: f940d009    	ldr	x9, [x0, #0x1a0]
14001e5b8: f940480a    	ldr	x10, [x0, #0x90]
14001e5bc: f9400928    	ldr	x8, [x9, #0x10]
14001e5c0: f9001948    	str	x8, [x10, #0x30]
14001e5c4: f9496ceb    	ldr	x11, [x7, #0x12d8]
14001e5c8: 5280002d    	mov	w13, #0x1               // =1
14001e5cc: cb0b0188    	sub	x8, x12, x11
14001e5d0: 9342fd09    	asr	x9, x8, #2
14001e5d4: b829596d    	str	w13, [x11, w9, uxtw #2]
14001e5d8: f940500a    	ldr	x10, [x0, #0xa0]
14001e5dc: 9100118d    	add	x13, x12, #0x4
14001e5e0: f9496cec    	ldr	x12, [x7, #0x12d8]
14001e5e4: 910011ae    	add	x14, x13, #0x4
14001e5e8: b940114a    	ldr	w10, [x10, #0x10]
14001e5ec: cb0c01a8    	sub	x8, x13, x12
14001e5f0: 9342fd09    	asr	x9, x8, #2
14001e5f4: b829598a    	str	w10, [x12, w9, uxtw #2]
14001e5f8: f9405008    	ldr	x8, [x0, #0xa0]
14001e5fc: f9496ced    	ldr	x13, [x7, #0x12d8]
14001e600: b9401509    	ldr	w9, [x8, #0x14]
14001e604: cb0d01ca    	sub	x10, x14, x13
14001e608: 9342fd48    	asr	x8, x10, #2
14001e60c: 910011ce    	add	x14, x14, #0x4
14001e610: 1200412b    	and	w11, w9, #0x1ffff
14001e614: b82859ab    	str	w11, [x13, w8, uxtw #2]
14001e618: f9496cec    	ldr	x12, [x7, #0x12d8]
14001e61c: 5280004b    	mov	w11, #0x2               // =2
14001e620: 910011cd    	add	x13, x14, #0x4
14001e624: cb0c01c8    	sub	x8, x14, x12
14001e628: 9342fd09    	asr	x9, x8, #2
14001e62c: b829598b    	str	w11, [x12, w9, uxtw #2]
14001e630: f9496ceb    	ldr	x11, [x7, #0x12d8]
14001e634: 910011ae    	add	x14, x13, #0x4
14001e638: cb0b01a8    	sub	x8, x13, x11
14001e63c: 9342fd09    	asr	x9, x8, #2
14001e640: b829597f    	str	wzr, [x11, w9, uxtw #2]
14001e644: f9496cec    	ldr	x12, [x7, #0x12d8]
14001e648: 910011cd    	add	x13, x14, #0x4
14001e64c: cb0c01c8    	sub	x8, x14, x12
14001e650: 9342fd09    	asr	x9, x8, #2
14001e654: b829599f    	str	wzr, [x12, w9, uxtw #2]
14001e658: f9496ceb    	ldr	x11, [x7, #0x12d8]
14001e65c: 5280006c    	mov	w12, #0x3               // =3
14001e660: 910011ae    	add	x14, x13, #0x4
14001e664: 910011cf    	add	x15, x14, #0x4
14001e668: cb0b01a8    	sub	x8, x13, x11
14001e66c: 9342fd09    	asr	x9, x8, #2
14001e670: b829596c    	str	w12, [x11, w9, uxtw #2]
14001e674: f940900a    	ldr	x10, [x0, #0x120]
14001e678: f9496cec    	ldr	x12, [x7, #0x12d8]
14001e67c: b940114a    	ldr	w10, [x10, #0x10]
14001e680: cb0c01c8    	sub	x8, x14, x12
14001e684: 9342fd09    	asr	x9, x8, #2
14001e688: 910011ee    	add	x14, x15, #0x4
14001e68c: b829598a    	str	w10, [x12, w9, uxtw #2]
14001e690: f9409008    	ldr	x8, [x0, #0x120]
14001e694: f9496ced    	ldr	x13, [x7, #0x12d8]
14001e698: b9401509    	ldr	w9, [x8, #0x14]
14001e69c: cb0d01ea    	sub	x10, x15, x13
14001e6a0: 9342fd48    	asr	x8, x10, #2
14001e6a4: 910011cf    	add	x15, x14, #0x4
14001e6a8: 1200412b    	and	w11, w9, #0x1ffff
14001e6ac: b82859ab    	str	w11, [x13, w8, uxtw #2]
14001e6b0: f9496cec    	ldr	x12, [x7, #0x12d8]
14001e6b4: 5280008b    	mov	w11, #0x4               // =4
14001e6b8: cb0c01c8    	sub	x8, x14, x12
14001e6bc: 9342fd09    	asr	x9, x8, #2
14001e6c0: b829598b    	str	w11, [x12, w9, uxtw #2]
14001e6c4: f940b00a    	ldr	x10, [x0, #0x160]
14001e6c8: 910011ee    	add	x14, x15, #0x4
14001e6cc: f9496ced    	ldr	x13, [x7, #0x12d8]
14001e6d0: b940114a    	ldr	w10, [x10, #0x10]
14001e6d4: cb0d01e8    	sub	x8, x15, x13
14001e6d8: 9342fd09    	asr	x9, x8, #2
14001e6dc: b82959aa    	str	w10, [x13, w9, uxtw #2]
14001e6e0: f940b008    	ldr	x8, [x0, #0x160]
14001e6e4: 910011c0    	add	x0, x14, #0x4
14001e6e8: f9496cec    	ldr	x12, [x7, #0x12d8]
14001e6ec: b9401509    	ldr	w9, [x8, #0x14]
14001e6f0: cb0c01ca    	sub	x10, x14, x12
14001e6f4: 9342fd48    	asr	x8, x10, #2
14001e6f8: 1200412b    	and	w11, w9, #0x1ffff
14001e6fc: b828598b    	str	w11, [x12, w8, uxtw #2]
14001e700: 910083ff    	add	sp, sp, #0x20
14001e704: d65f03c0    	ret
14001e708: 70d6800f    	adr	x15, 0x13ffcb70b
14001e70c: 241350d5    	cmpgt	p5.b, p4/z, z6.b, z19.d
