
C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1h.sys:	file format coff-arm64

Disassembly of section .text:

0000000140002000 <.text>:
14001c978: b94023f3    	ldr	w19, [sp, #0x20]
14001c97c: 340000db    	cbz	w27, 0x14001c994 <.text+0x1a994>
14001c980: aa0003e1    	mov	x1, x0
14001c984: aa1703e0    	mov	x0, x23
14001c988: 2a1303e3    	mov	w3, w19
14001c98c: 52800022    	mov	w2, #0x1                // =1
14001c990: 940006ac    	bl	0x14001e440 <.text+0x1c440>
14001c994: 34001aba    	cbz	w26, 0x14001cce8 <.text+0x1ace8>
14001c998: b4001758    	cbz	x24, 0x14001cc80 <.text+0x1ac80>
14001c99c: f9414ab6    	ldr	x22, [x21, #0x290]
14001c9a0: 340001fb    	cbz	w27, 0x14001c9dc <.text+0x1a9dc>
14001c9a4: aa0003e1    	mov	x1, x0
14001c9a8: aa1703e0    	mov	x0, x23
14001c9ac: 940006d5    	bl	0x14001e500 <.text+0x1c500>
14001c9b0: b94017e8    	ldr	w8, [sp, #0x14]
14001c9b4: 340000a8    	cbz	w8, 0x14001c9c8 <.text+0x1a9c8>
14001c9b8: aa0003e1    	mov	x1, x0
14001c9bc: aa1703e0    	mov	x0, x23
14001c9c0: 94000754    	bl	0x14001e710 <.text+0x1c710>
14001c9c4: 14000006    	b	0x14001c9dc <.text+0x1a9dc>
14001c9c8: 350000b3    	cbnz	w19, 0x14001c9dc <.text+0x1a9dc>
14001c9cc: aa0003e1    	mov	x1, x0
14001c9d0: aa1503e0    	mov	x0, x21
14001c9d4: 528001a2    	mov	w2, #0xd                // =13
14001c9d8: 94000674    	bl	0x14001e3a8 <.text+0x1c3a8>
14001c9dc: b9402308    	ldr	w8, [x24, #0x20]
14001c9e0: 2a1403f3    	mov	w19, w20
14001c9e4: 6b08029f    	cmp	w20, w8
14001c9e8: 54000662    	b.hs	0x14001cab4 <.text+0x1aab4>
14001c9ec: 6b08029f    	cmp	w20, w8
14001c9f0: 1a9f3294    	csel	w20, w20, wzr, lo
14001c9f4: d503229f    	csdb
14001c9f8: f94017fa    	ldr	x26, [sp, #0x28]
14001c9fc: b94033f9    	ldr	w25, [sp, #0x30]
14001ca00: d2800307    	mov	x7, #0x18               // =24
14001ca04: 3500025b    	cbnz	w27, 0x14001ca4c <.text+0x1aa4c>
14001ca08: d3407e6b    	ubfx	x11, x19, #0, #32
14001ca0c: 91000d68    	add	x8, x11, #0x3
14001ca10: 9b077d09    	mul	x9, x8, x7
14001ca14: b878692a    	ldr	w10, [x9, x24]
14001ca18: 360001aa    	tbz	w10, #0x0, 0x14001ca4c <.text+0x1aa4c>
14001ca1c: 9b076168    	madd	x8, x11, x7, x24
14001ca20: f94012e4    	ldr	x4, [x23, #0x20]
14001ca24: aa0003e1    	mov	x1, x0
14001ca28: aa1a03e6    	mov	x6, x26
14001ca2c: 52800023    	mov	w3, #0x1                // =1
14001ca30: b9404d09    	ldr	w9, [x8, #0x4c]
14001ca34: 12002668    	and	w8, w19, #0x3ff
14001ca38: 9100a2c2    	add	x2, x22, #0x28
14001ca3c: aa1503e0    	mov	x0, x21
14001ca40: 12004d2a    	and	w10, w9, #0xfffff
14001ca44: 2a0a2905    	orr	w5, w8, w10, lsl #10
14001ca48: 94000318    	bl	0x14001d6a8 <.text+0x1b6a8>
14001ca4c: d3407e68    	ubfx	x8, x19, #0, #32
14001ca50: 9b076109    	madd	x9, x8, x7, x24
14001ca54: b9400308    	ldr	w8, [x24]
14001ca58: f9402922    	ldr	x2, [x9, #0x50]
14001ca5c: b9404d2a    	ldr	w10, [x9, #0x4c]
14001ca60: 36100168    	tbz	w8, #0x2, 0x14001ca8c <.text+0x1aa8c>
14001ca64: 7100033f    	cmp	w25, #0x0
14001ca68: 7a541260    	ccmp	w19, w20, #0x0, ne
14001ca6c: 12004d43    	and	w3, w10, #0xfffff
14001ca70: 54000081    	b.ne	0x14001ca80 <.text+0x1aa80>
14001ca74: 0b4a5063    	add	w3, w3, w10, lsr #20
14001ca78: 52800019    	mov	w25, #0x0               // =0
14001ca7c: 14000005    	b	0x14001ca90 <.text+0x1aa90>
14001ca80: d354fd49    	lsr	x9, x10, #20
14001ca84: 8b090842    	add	x2, x2, x9, lsl #2
14001ca88: 14000002    	b	0x14001ca90 <.text+0x1aa90>
14001ca8c: 2a0a03e3    	mov	w3, w10
14001ca90: aa0003e1    	mov	x1, x0
14001ca94: aa1503e0    	mov	x0, x21
14001ca98: 940004b2    	bl	0x14001dd60 <.text+0x1bd60>
14001ca9c: b9402308    	ldr	w8, [x24, #0x20]
14001caa0: 11000673    	add	w19, w19, #0x1
14001caa4: 6b08027f    	cmp	w19, w8
14001caa8: 54fffac3    	b.lo	0x14001ca00 <.text+0x1aa00>
14001caac: 52800039    	mov	w25, #0x1               // =1
14001cab0: 14000002    	b	0x14001cab8 <.text+0x1aab8>
14001cab4: f94017fa    	ldr	x26, [sp, #0x28]
14001cab8: 340000fb    	cbz	w27, 0x14001cad4 <.text+0x1aad4>
14001cabc: b94023e8    	ldr	w8, [sp, #0x20]
14001cac0: 350000a8    	cbnz	w8, 0x14001cad4 <.text+0x1aad4>
14001cac4: aa0003e1    	mov	x1, x0
14001cac8: aa1503e0    	mov	x0, x21
14001cacc: 528001c2    	mov	w2, #0xe                // =14
14001cad0: 94000636    	bl	0x14001e3a8 <.text+0x1c3a8>
14001cad4: b94043f6    	ldr	w22, [sp, #0x40]
14001cad8: b94027f3    	ldr	w19, [sp, #0x24]
14001cadc: aa0003e1    	mov	x1, x0
14001cae0: aa1503e0    	mov	x0, x21
14001cae4: 2a1303e2    	mov	w2, w19
14001cae8: 9400034e    	bl	0x14001d820 <.text+0x1b820>
14001caec: 3400049b    	cbz	w27, 0x14001cb7c <.text+0x1ab7c>
14001caf0: b94017e8    	ldr	w8, [sp, #0x14]
14001caf4: 34000108    	cbz	w8, 0x14001cb14 <.text+0x1ab14>
14001caf8: f94012eb    	ldr	x11, [x23, #0x20]
14001cafc: 18000fe8    	ldr	w8, 0x14001ccf8 <.text+0x1acf8>
14001cb00: 29002c08    	stp	w8, w11, [x0]
14001cb04: b9000c1f    	str	wzr, [x0, #0xc]
14001cb08: d360fd69    	lsr	x9, x11, #32
14001cb0c: b9000809    	str	w9, [x0, #0x8]
14001cb10: 91004000    	add	x0, x0, #0x10
14001cb14: f94006ef    	ldr	x15, [x23, #0x8]
14001cb18: 18000f6c    	ldr	w12, 0x14001cd04 <.text+0x1ad04>
14001cb1c: 9100100d    	add	x13, x0, #0x4
14001cb20: 910011ae    	add	x14, x13, #0x4
14001cb24: f9496deb    	ldr	x11, [x15, #0x12d8]
14001cb28: cb0b0008    	sub	x8, x0, x11
14001cb2c: 9342fd09    	asr	x9, x8, #2
14001cb30: b829596c    	str	w12, [x11, w9, uxtw #2]
14001cb34: f9496dec    	ldr	x12, [x15, #0x12d8]
14001cb38: 18000e8b    	ldr	w11, 0x14001cd08 <.text+0x1ad08>
14001cb3c: b9420ae8    	ldr	w8, [x23, #0x208]
14001cb40: cb0c01a9    	sub	x9, x13, x12
14001cb44: 9342fd2a    	asr	x10, x9, #2
14001cb48: b82a5988    	str	w8, [x12, w10, uxtw #2]
14001cb4c: f9496ded    	ldr	x13, [x15, #0x12d8]
14001cb50: f94106e8    	ldr	x8, [x23, #0x208]
14001cb54: cb0d01ca    	sub	x10, x14, x13
14001cb58: d360fd09    	lsr	x9, x8, #32
14001cb5c: 9342fd48    	asr	x8, x10, #2
14001cb60: b82859a9    	str	w9, [x13, w8, uxtw #2]
14001cb64: f9496dec    	ldr	x12, [x15, #0x12d8]
14001cb68: 910011ce    	add	x14, x14, #0x4
14001cb6c: 910011c0    	add	x0, x14, #0x4
14001cb70: cb0c01c8    	sub	x8, x14, x12
14001cb74: 9342fd09    	asr	x9, x8, #2
14001cb78: b829598b    	str	w11, [x12, w9, uxtw #2]
14001cb7c: aa0003e1    	mov	x1, x0
14001cb80: aa1503e0    	mov	x0, x21
14001cb84: 52802002    	mov	w2, #0x100              // =256
14001cb88: 94000608    	bl	0x14001e3a8 <.text+0x1c3a8>
14001cb8c: b9401be3    	ldr	w3, [sp, #0x18]
14001cb90: 2a1603e5    	mov	w5, w22
14001cb94: b94037e2    	ldr	w2, [sp, #0x34]
14001cb98: aa0003e1    	mov	x1, x0
14001cb9c: aa1a03e4    	mov	x4, x26
14001cba0: aa1503e0    	mov	x0, x21
14001cba4: 9400020f    	bl	0x14001d3e0 <.text+0x1b3e0>
14001cba8: b95a9aa8    	ldr	w8, [x21, #0x1a98]
14001cbac: 34000088    	cbz	w8, 0x14001cbbc <.text+0x1abbc>
14001cbb0: 51406109    	sub	w9, w8, #0x18, lsl #12  // =0x18000
14001cbb4: f9400ea8    	ldr	x8, [x21, #0x18]
14001cbb8: b8295913    	str	w19, [x8, w9, uxtw #2]
14001cbbc: aa1503e0    	mov	x0, x21
14001cbc0: 97fff754    	bl	0x14001a910 <.text+0x18910>
14001cbc4: 35000120    	cbnz	w0, 0x14001cbe8 <.text+0x1abe8>
14001cbc8: 52804f85    	mov	w5, #0x27c              // =636
14001cbcc: 52804f64    	mov	w4, #0x27b              // =635
14001cbd0: 52804f43    	mov	w3, #0x27a              // =634
14001cbd4: 52804f22    	mov	w2, #0x279              // =633
14001cbd8: 52804f01    	mov	w1, #0x278              // =632
14001cbdc: 528386c0    	mov	w0, #0x1c36             // =7222
14001cbe0: 97ffcf50    	bl	0x140010920 <.text+0xe920>
14001cbe4: 52800019    	mov	w25, #0x0               // =0
14001cbe8: 5280002a    	mov	w10, #0x1               // =1
14001cbec: b95a8ea8    	ldr	w8, [x21, #0x1a8c]
14001cbf0: b91a8aaa    	str	w10, [x21, #0x1a88]
14001cbf4: 340000a8    	cbz	w8, 0x14001cc08 <.text+0x1ac08>
14001cbf8: f9400ea8    	ldr	x8, [x21, #0x18]
14001cbfc: 9140b909    	add	x9, x8, #0x2e, lsl #12  // =0x2e000
14001cc00: b90c592a    	str	w10, [x9, #0xc58]
14001cc04: b91a8ebf    	str	wzr, [x21, #0x1a8c]
14001cc08: 34000073    	cbz	w19, 0x14001cc14 <.text+0x1ac14>
14001cc0c: f94966a8    	ldr	x8, [x21, #0x12c8]
14001cc10: b9000d13    	str	w19, [x8, #0xc]
14001cc14: d2825f08    	mov	x8, #0x12f8             // =4856
14001cc18: 8b0802a0    	add	x0, x21, x8
14001cc1c: d0000968    	adrp	x8, 0x14014a000
14001cc20: f9411108    	ldr	x8, [x8, #0x220]
14001cc24: d63f0100    	blr	x8
14001cc28: 35000199    	cbnz	w25, 0x14001cc58 <.text+0x1ac58>
14001cc2c: b94027e8    	ldr	w8, [sp, #0x24]
14001cc30: f94966a9    	ldr	x9, [x21, #0x12c8]
14001cc34: b913eea8    	str	w8, [x21, #0x13ec]
14001cc38: b4000109    	cbz	x9, 0x14001cc58 <.text+0x1ac58>
14001cc3c: f9414ea8    	ldr	x8, [x21, #0x298]
14001cc40: b9400d29    	ldr	w9, [x9, #0xc]
14001cc44: b940090a    	ldr	w10, [x8, #0x8]
14001cc48: 6b0a013f    	cmp	w9, w10
14001cc4c: 54000061    	b.ne	0x14001cc58 <.text+0x1ac58>
14001cc50: aa1503e0    	mov	x0, x21
14001cc54: 94000579    	bl	0x14001e238 <.text+0x1c238>
14001cc58: 2a1903e0    	mov	w0, w25
14001cc5c: 910403ff    	add	sp, sp, #0x100
14001cc60: 97ff94f0    	bl	0x140002020 <.text+0x20>
14001cc64: f9402bfb    	ldr	x27, [sp, #0x50]
14001cc68: a9446bf9    	ldp	x25, x26, [sp, #0x40]
14001cc6c: a94363f7    	ldp	x23, x24, [sp, #0x30]
14001cc70: a9425bf5    	ldp	x21, x22, [sp, #0x20]
14001cc74: a94153f3    	ldp	x19, x20, [sp, #0x10]
14001cc78: a8c67bfd    	ldp	x29, x30, [sp], #0x60
14001cc7c: d65f03c0    	ret
14001cc80: 340001fb    	cbz	w27, 0x14001ccbc <.text+0x1acbc>
14001cc84: aa0003e1    	mov	x1, x0
14001cc88: aa1703e0    	mov	x0, x23
14001cc8c: 9400061d    	bl	0x14001e500 <.text+0x1c500>
14001cc90: b94017e8    	ldr	w8, [sp, #0x14]
14001cc94: 340000a8    	cbz	w8, 0x14001cca8 <.text+0x1aca8>
14001cc98: aa0003e1    	mov	x1, x0
14001cc9c: aa1703e0    	mov	x0, x23
14001cca0: 9400069c    	bl	0x14001e710 <.text+0x1c710>
14001cca4: 14000006    	b	0x14001ccbc <.text+0x1acbc>
14001cca8: 350000b3    	cbnz	w19, 0x14001ccbc <.text+0x1acbc>
14001ccac: aa0003e1    	mov	x1, x0
14001ccb0: aa1503e0    	mov	x0, x21
14001ccb4: 528001a2    	mov	w2, #0xd                // =13
14001ccb8: 940005bc    	bl	0x14001e3a8 <.text+0x1c3a8>
14001ccbc: b9403fe3    	ldr	w3, [sp, #0x3c]
14001ccc0: aa0003e1    	mov	x1, x0
14001ccc4: f94047e2    	ldr	x2, [sp, #0x88]
14001ccc8: aa1503e0    	mov	x0, x21
14001cccc: 94000425    	bl	0x14001dd60 <.text+0x1bd60>
14001ccd0: 340000db    	cbz	w27, 0x14001cce8 <.text+0x1ace8>
14001ccd4: 350000b3    	cbnz	w19, 0x14001cce8 <.text+0x1ace8>
14001ccd8: aa0003e1    	mov	x1, x0
14001ccdc: aa1503e0    	mov	x0, x21
14001cce0: 528001c2    	mov	w2, #0xe                // =14
14001cce4: 940005b1    	bl	0x14001e3a8 <.text+0x1c3a8>
14001cce8: f94017fa    	ldr	x26, [sp, #0x28]
14001ccec: 17ffff7b    	b	0x14001cad8 <.text+0x1aad8>
