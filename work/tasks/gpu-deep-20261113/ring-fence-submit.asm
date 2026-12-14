
C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1h.sys:	file format coff-arm64

Disassembly of section .text:

0000000140002000 <.text>:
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
