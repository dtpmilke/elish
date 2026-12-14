
C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1h.sys:	file format coff-arm64

Disassembly of section .text:

0000000140002000 <.text>:
140017ec0: a9be53f3    	stp	x19, x20, [sp, #-0x20]!
140017ec4: a9015bf5    	stp	x21, x22, [sp, #0x10]
140017ec8: a9bf7bfd    	stp	x29, x30, [sp, #-0x10]!
140017ecc: 910003fd    	mov	x29, sp
140017ed0: aa0003f4    	mov	x20, x0
140017ed4: 2a0103f6    	mov	w22, w1
140017ed8: 52800015    	mov	w21, #0x0               // =0
140017edc: b4000354    	cbz	x20, 0x140017f44 <.text+0x15f44>
140017ee0: b9407a88    	ldr	w8, [x20, #0x78]
140017ee4: 180004a9    	ldr	w9, 0x140017f78 <.text+0x15f78>
140017ee8: 6b09011f    	cmp	w8, w9
140017eec: 540002c1    	b.ne	0x140017f44 <.text+0x15f44>
140017ef0: b9407e88    	ldr	w8, [x20, #0x7c]
140017ef4: 36000288    	tbz	w8, #0x0, 0x140017f44 <.text+0x15f44>
140017ef8: f9491693    	ldr	x19, [x20, #0x1228]
140017efc: f0000988    	adrp	x8, 0x14014a000
140017f00: f942c908    	ldr	x8, [x8, #0x590]
140017f04: aa1303ef    	mov	x15, x19
140017f08: d63f0100    	blr	x8
140017f0c: 52800022    	mov	w2, #0x1                // =1
140017f10: 2a1603e1    	mov	w1, w22
140017f14: aa1403e0    	mov	x0, x20
140017f18: d63f0260    	blr	x19
140017f1c: 35000240    	cbnz	w0, 0x140017f64 <.text+0x15f64>
140017f20: 52801105    	mov	w5, #0x88               // =136
140017f24: 528010e4    	mov	w4, #0x87               // =135
140017f28: 528010c3    	mov	w3, #0x86               // =134
140017f2c: 528010a2    	mov	w2, #0x85               // =133
140017f30: 52801081    	mov	w1, #0x84               // =132
140017f34: 5280d100    	mov	w0, #0x688              // =1672
140017f38: 97ffe27a    	bl	0x140010920 <.text+0xe920>
140017f3c: 32020bf5    	mov	w21, #-0x3fffffff       // =-1073741823
140017f40: 14000009    	b	0x140017f64 <.text+0x15f64>
140017f44: 52801065    	mov	w5, #0x83               // =131
140017f48: 52801044    	mov	w4, #0x82               // =130
140017f4c: 52801023    	mov	w3, #0x81               // =129
140017f50: 52801002    	mov	w2, #0x80               // =128
140017f54: 52800fe1    	mov	w1, #0x7f               // =127
140017f58: 5280cfe0    	mov	w0, #0x67f              // =1663
140017f5c: 97ffe271    	bl	0x140010920 <.text+0xe920>
140017f60: 180000f5    	ldr	w21, 0x140017f7c <.text+0x15f7c>
140017f64: 2a1503e0    	mov	w0, w21
140017f68: a8c17bfd    	ldp	x29, x30, [sp], #0x10
140017f6c: a9415bf5    	ldp	x21, x22, [sp, #0x10]
140017f70: a8c253f3    	ldp	x19, x20, [sp], #0x20
140017f74: d65f03c0    	ret
140017f78: deadbeef    	<unknown>
140017f7c: c000000d    	mov	za0h.b[w12, 13], p0/m, z0.b
