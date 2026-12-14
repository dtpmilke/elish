
C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1h.sys:	file format coff-arm64

Disassembly of section PAGE:

000000014025e000 <PAGE>:
1402b703c: f9404280    	ldr	x0, [x20, #0x80]
1402b7040: 90000468    	adrp	x8, 0x140343000 <PAGE+0xe5000>
1402b7044: 910043e3    	add	x3, sp, #0x10
1402b7048: 91356102    	add	x2, x8, #0xd58
1402b704c: 913382c1    	add	x1, x22, #0xce0
1402b7050: d63f0260    	blr	x19
1402b7054: b94013e8    	ldr	w8, [sp, #0x10]
1402b7058: 52800349    	mov	w9, #0x1a               // =26
1402b705c: 7100001f    	cmp	w0, #0x0
1402b7060: 1a88b129    	csel	w9, w9, w8, lt
1402b7064: b90013e9    	str	w9, [sp, #0x10]
1402b7068: 34000269    	cbz	w9, 0x1402b70b4 <PAGE+0x590b4>
1402b706c: 7100053f    	cmp	w9, #0x1
1402b7070: 540001a0    	b.eq	0x1402b70a4 <PAGE+0x590a4>
1402b7074: 7100413f    	cmp	w9, #0x10
1402b7078: 54000080    	b.eq	0x1402b7088 <PAGE+0x59088>
1402b707c: 51006928    	sub	w8, w9, #0x1a
1402b7080: 7100051f    	cmp	w8, #0x1
1402b7084: 54000188    	b.hi	0x1402b70b4 <PAGE+0x590b4>
1402b7088: f948428a    	ldr	x10, [x20, #0x1080]
1402b708c: 92401d29    	and	x9, x9, #0xff
1402b7090: b278012b    	orr	x11, x9, #0x100
1402b7094: 9266dd48    	and	x8, x10, #0xfffffffffc03ffff
1402b7098: aa0b4909    	orr	x9, x8, x11, lsl #18
1402b709c: f9084289    	str	x9, [x20, #0x1080]
1402b70a0: 1400000f    	b	0x1402b70dc <PAGE+0x590dc>
1402b70a4: f9484288    	ldr	x8, [x20, #0x1080]
1402b70a8: b36e22e8    	bfi	x8, x23, #18, #9
1402b70ac: f9084288    	str	x8, [x20, #0x1080]
1402b70b0: 1400000b    	b	0x1402b70dc <PAGE+0x590dc>
1402b70b4: f9484288    	ldr	x8, [x20, #0x1080]
1402b70b8: b36e22e8    	bfi	x8, x23, #18, #9
1402b70bc: f9084288    	str	x8, [x20, #0x1080]
1402b70c0: 52805e85    	mov	w5, #0x2f4              // =756
1402b70c4: 52805e64    	mov	w4, #0x2f3              // =755
1402b70c8: 52805e43    	mov	w3, #0x2f2              // =754
1402b70cc: 52805e22    	mov	w2, #0x2f1              // =753
1402b70d0: 52805e01    	mov	w1, #0x2f0              // =752
1402b70d4: 52845d20    	mov	w0, #0x22e9             // =8937
1402b70d8: 97f56612    	bl	0x140010920 <.text+0xe920>
