
C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1h.sys:	file format coff-arm64

Disassembly of section PAGE:

000000014025e000 <PAGE>:
14026c770: a9bc53f3    	stp	x19, x20, [sp, #-0x40]!
14026c774: a9015bf5    	stp	x21, x22, [sp, #0x10]
14026c778: a90263f7    	stp	x23, x24, [sp, #0x20]
14026c77c: f9001bf9    	str	x25, [sp, #0x30]
14026c780: a9bd7bfd    	stp	x29, x30, [sp, #-0x30]!
14026c784: 910003fd    	mov	x29, sp
14026c788: aa0103f4    	mov	x20, x1
14026c78c: f90013ff    	str	xzr, [sp, #0x20]
14026c790: aa0203f7    	mov	x23, x2
14026c794: 29027fff    	stp	wzr, wzr, [sp, #0x10]
14026c798: aa0303f8    	mov	x24, x3
14026c79c: b9001bff    	str	wzr, [sp, #0x18]
14026c7a0: b5000140    	cbnz	x0, 0x14026c7c8 <PAGE+0xe7c8>
14026c7a4: 52804fa5    	mov	w5, #0x27d              // =637
14026c7a8: 52804f84    	mov	w4, #0x27c              // =636
14026c7ac: 52804f63    	mov	w3, #0x27b              // =635
14026c7b0: 52804f42    	mov	w2, #0x27a              // =634
14026c7b4: 52804f21    	mov	w1, #0x279              // =633
14026c7b8: 52823660    	mov	w0, #0x11b3             // =4531
14026c7bc: 97f69059    	bl	0x140010920 <.text+0xe920>
14026c7c0: 18000d93    	ldr	w19, 0x14026c970 <PAGE+0xe970>
14026c7c4: 14000063    	b	0x14026c950 <PAGE+0xe950>
14026c7c8: 910063e4    	add	x4, sp, #0x18
14026c7cc: 910043e3    	add	x3, sp, #0x10
14026c7d0: 910053e2    	add	x2, sp, #0x14
14026c7d4: 910083e1    	add	x1, sp, #0x20
14026c7d8: 97f662de    	bl	0x140005350 <.text+0x3350>
14026c7dc: 2a0003f3    	mov	w19, w0
14026c7e0: 36f80133    	tbz	w19, #0x1f, 0x14026c804 <PAGE+0xe804>
14026c7e4: 52805045    	mov	w5, #0x282              // =642
14026c7e8: 52805024    	mov	w4, #0x281              // =641
14026c7ec: 52805003    	mov	w3, #0x280              // =640
14026c7f0: 52804fe2    	mov	w2, #0x27f              // =639
14026c7f4: 52804fc1    	mov	w1, #0x27e              // =638
14026c7f8: 52823800    	mov	w0, #0x11c0             // =4544
14026c7fc: 97f69049    	bl	0x140010920 <.text+0xe920>
14026c800: 14000054    	b	0x14026c950 <PAGE+0xe950>
14026c804: b94013e8    	ldr	w8, [sp, #0x10]
14026c808: 51000508    	sub	w8, w8, #0x1
14026c80c: 7100051f    	cmp	w8, #0x1
14026c810: 54000088    	b.hi	0x14026c820 <PAGE+0xe820>
14026c814: f94013e8    	ldr	x8, [sp, #0x20]
14026c818: f95dcd13    	ldr	x19, [x8, #0x3b98]
14026c81c: 14000006    	b	0x14026c834 <PAGE+0xe834>
14026c820: b98017e8    	ldrsw	x8, [sp, #0x14]
14026c824: d280d50b    	mov	x11, #0x6a8             // =1704
14026c828: f94013e9    	ldr	x9, [sp, #0x20]
14026c82c: 9b0b2508    	madd	x8, x8, x11, x9
14026c830: f9431513    	ldr	x19, [x8, #0x628]
14026c834: b5000133    	cbnz	x19, 0x14026c858 <PAGE+0xe858>
14026c838: 528050e5    	mov	w5, #0x287              // =647
14026c83c: 528050c4    	mov	w4, #0x286              // =646
14026c840: 528050a3    	mov	w3, #0x285              // =645
14026c844: 52805082    	mov	w2, #0x284              // =644
14026c848: 52805061    	mov	w1, #0x283              // =643
14026c84c: 52823a40    	mov	w0, #0x11d2             // =4562
14026c850: 97f69034    	bl	0x140010920 <.text+0xe920>
14026c854: 17ffffdb    	b	0x14026c7c0 <PAGE+0xe7c0>
14026c858: 39c00268    	ldrsb	w8, [x19]
14026c85c: aa1303e9    	mov	x9, x19
14026c860: 34000068    	cbz	w8, 0x14026c86c <PAGE+0xe86c>
14026c864: 38c01d28    	ldrsb	w8, [x9, #0x1]!
14026c868: 35ffffe8    	cbnz	w8, 0x14026c864 <PAGE+0xe864>
14026c86c: 39c00288    	ldrsb	w8, [x20]
14026c870: cb13012b    	sub	x11, x9, x19
14026c874: aa1403ea    	mov	x10, x20
14026c878: 34000068    	cbz	w8, 0x14026c884 <PAGE+0xe884>
14026c87c: 38c01d48    	ldrsb	w8, [x10, #0x1]!
14026c880: 35ffffe8    	cbnz	w8, 0x14026c87c <PAGE+0xe87c>
14026c884: cb140148    	sub	x8, x10, x20
14026c888: 8b0b0116    	add	x22, x8, x11
14026c88c: d0fff6e8    	adrp	x8, 0x14014a000
14026c890: f9428508    	ldr	x8, [x8, #0x508]
14026c894: 18000719    	ldr	w25, 0x14026c974 <PAGE+0xe974>
14026c898: 91000ac1    	add	x1, x22, #0x2
14026c89c: 2a1903e2    	mov	w2, w25
14026c8a0: 52800020    	mov	w0, #0x1                // =1
14026c8a4: d63f0100    	blr	x8
14026c8a8: aa0003f5    	mov	x21, x0
14026c8ac: b5000155    	cbnz	x21, 0x14026c8d4 <PAGE+0xe8d4>
14026c8b0: 52805185    	mov	w5, #0x28c              // =652
14026c8b4: 52805164    	mov	w4, #0x28b              // =651
14026c8b8: 52805143    	mov	w3, #0x28a              // =650
14026c8bc: 52805122    	mov	w2, #0x289              // =649
14026c8c0: 52805101    	mov	w1, #0x288              // =648
14026c8c4: 52823c00    	mov	w0, #0x11e0             // =4576
14026c8c8: 97f69036    	bl	0x1400109a0 <.text+0xe9a0>
14026c8cc: 18000573    	ldr	w19, 0x14026c978 <PAGE+0xe978>
14026c8d0: 14000020    	b	0x14026c950 <PAGE+0xe950>
14026c8d4: d00006a8    	adrp	x8, 0x140342000 <PAGE+0xe4000>
14026c8d8: 91216102    	add	x2, x8, #0x858
14026c8dc: aa1403e4    	mov	x4, x20
14026c8e0: aa1303e3    	mov	x3, x19
14026c8e4: 91000ac1    	add	x1, x22, #0x2
14026c8e8: aa1503e0    	mov	x0, x21
14026c8ec: 97f65759    	bl	0x140002650 <.text+0x650>
14026c8f0: 2a0003f3    	mov	w19, w0
14026c8f4: 36f80133    	tbz	w19, #0x1f, 0x14026c918 <PAGE+0xe918>
14026c8f8: 52805225    	mov	w5, #0x291              // =657
14026c8fc: 52805204    	mov	w4, #0x290              // =656
14026c900: 528051e3    	mov	w3, #0x28f              // =655
14026c904: 528051c2    	mov	w2, #0x28e              // =654
14026c908: 528051a1    	mov	w1, #0x28d              // =653
14026c90c: 52823d00    	mov	w0, #0x11e8             // =4584
14026c910: 97f69004    	bl	0x140010920 <.text+0xe920>
14026c914: 1400000a    	b	0x14026c93c <PAGE+0xe93c>
14026c918: 7100027f    	cmp	w19, #0x0
14026c91c: 1a9fa273    	csel	w19, w19, wzr, ge
14026c920: d503229f    	csdb
14026c924: f94013e0    	ldr	x0, [sp, #0x20]
14026c928: aa1803e3    	mov	x3, x24
14026c92c: aa1703e2    	mov	x2, x23
14026c930: aa1503e1    	mov	x1, x21
14026c934: 940006a7    	bl	0x14026e3d0 <PAGE+0x103d0>
14026c938: 2a0003f3    	mov	w19, w0
14026c93c: d0fff6e8    	adrp	x8, 0x14014a000
14026c940: f9429508    	ldr	x8, [x8, #0x528]
14026c944: 2a1903e1    	mov	w1, w25
14026c948: aa1503e0    	mov	x0, x21
14026c94c: d63f0100    	blr	x8
14026c950: 2a1303e0    	mov	w0, w19
14026c954: a8c37bfd    	ldp	x29, x30, [sp], #0x30
14026c958: f9401bf9    	ldr	x25, [sp, #0x30]
14026c95c: a94263f7    	ldp	x23, x24, [sp, #0x20]
14026c960: a9415bf5    	ldp	x21, x22, [sp, #0x10]
14026c964: a8c453f3    	ldp	x19, x20, [sp], #0x40
14026c968: d65f03c0    	ret
14026c96c: d503201f    	nop
14026c970: c000000d    	mov	za0h.b[w12, 13], p0/m, z0.b
14026c974: 42584471    	<unknown>
14026c978: c00000a0    	mov	za0h.b[w12, 0], p0/m, z5.b
14026c97c: 00000000    	udf	#0x0
