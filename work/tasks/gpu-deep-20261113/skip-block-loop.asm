
C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1h.sys:	file format coff-arm64

Disassembly of section PAGE:

000000014025e000 <PAGE>:
14029c5e4: 5280003b    	mov	w27, #0x1               // =1
14029c5e8: 52800014    	mov	w20, #0x0               // =0
14029c5ec: 52800013    	mov	w19, #0x0               // =0
14029c5f0: d0fff577    	adrp	x23, 0x14014a000
14029c5f4: d0fff57a    	adrp	x26, 0x14014a000
14029c5f8: d280d509    	mov	x9, #0x6a8              // =1704
14029c5fc: d3407e88    	ubfx	x8, x20, #0, #32
14029c600: 9b095516    	madd	x22, x8, x9, x21
14029c604: b94632c9    	ldr	w9, [x22, #0x630]
14029c608: 34000329    	cbz	w9, 0x14029c66c <PAGE+0x3e66c>
14029c60c: f94156e8    	ldr	x8, [x23, #0x2a8]
14029c610: 52800001    	mov	w1, #0x0                // =0
14029c614: 913002c0    	add	x0, x22, #0xc00
14029c618: d63f0100    	blr	x8
14029c61c: aa1803e2    	mov	x2, x24
14029c620: 911fc2c1    	add	x1, x22, #0x7f0
14029c624: aa1503e0    	mov	x0, x21
14029c628: 97ffab46    	bl	0x140287340 <PAGE+0x29340>
14029c62c: 2a0003f3    	mov	w19, w0
14029c630: 37f80573    	tbnz	w19, #0x1f, 0x14029c6dc <PAGE+0x3e6dc>
14029c634: 7100027f    	cmp	w19, #0x0
14029c638: 1a9fa273    	csel	w19, w19, wzr, ge
14029c63c: d503229f    	csdb
14029c640: f94322d3    	ldr	x19, [x22, #0x640]
14029c644: f942cb48    	ldr	x8, [x26, #0x590]
14029c648: aa1303ef    	mov	x15, x19
14029c64c: d63f0100    	blr	x8
14029c650: f9431ec0    	ldr	x0, [x22, #0x638]
14029c654: 911de2c2    	add	x2, x22, #0x778
14029c658: aa1803e1    	mov	x1, x24
14029c65c: d63f0260    	blr	x19
14029c660: 2a0003f3    	mov	w19, w0
14029c664: 37f802b3    	tbnz	w19, #0x1f, 0x14029c6b8 <PAGE+0x3e6b8>
14029c668: b90ccedb    	str	w27, [x22, #0xccc]
14029c66c: 11000694    	add	w20, w20, #0x1
14029c670: 7100229f    	cmp	w20, #0x8
14029c674: 54fffc23    	b.lo	0x14029c5f8 <PAGE+0x3e5f8>
14029c678: b94632a8    	ldr	w8, [x21, #0x630]
14029c67c: 34ffbdc8    	cbz	w8, 0x14029be34 <PAGE+0x3de34>
14029c680: f9431ea0    	ldr	x0, [x21, #0x638]
14029c684: d2876d08    	mov	x8, #0x3b68             // =15208
14029c688: 8b0802a1    	add	x1, x21, x8
14029c68c: 94004b47    	bl	0x1402af3a8 <PAGE+0x513a8>
