
C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1h.sys:	file format coff-arm64

Disassembly of section PAGE:

000000014025e000 <PAGE>:
1402b6660: a9be53f3    	stp	x19, x20, [sp, #-0x20]!
1402b6664: a9015bf5    	stp	x21, x22, [sp, #0x10]
1402b6668: a9be7bfd    	stp	x29, x30, [sp, #-0x20]!
1402b666c: 910003fd    	mov	x29, sp
1402b6670: aa0003f4    	mov	x20, x0
1402b6674: 2a0103f3    	mov	w19, w1
1402b6678: 2a0203f5    	mov	w21, w2
1402b667c: 52800036    	mov	w22, #0x1               // =1
1402b6680: b5000154    	cbnz	x20, 0x1402b66a8 <PAGE+0x586a8>
1402b6684: 52805845    	mov	w5, #0x2c2              // =706
1402b6688: 52805824    	mov	w4, #0x2c1              // =705
1402b668c: 52805803    	mov	w3, #0x2c0              // =704
1402b6690: 528057e2    	mov	w2, #0x2bf              // =703
1402b6694: 528057c1    	mov	w1, #0x2be              // =702
1402b6698: 5283e3a0    	mov	w0, #0x1f1d             // =7965
1402b669c: 97f568a1    	bl	0x140010920 <.text+0xe920>
1402b66a0: 52800016    	mov	w22, #0x0               // =0
1402b66a4: 14000053    	b	0x1402b67f0 <PAGE+0x587f0>
1402b66a8: f9484288    	ldr	x8, [x20, #0x1080]
1402b66ac: 365800a8    	tbz	w8, #0xb, 0x1402b66c0 <PAGE+0x586c0>
1402b66b0: 52800062    	mov	w2, #0x3                // =3
1402b66b4: 52800061    	mov	w1, #0x3                // =3
1402b66b8: aa1403e0    	mov	x0, x20
1402b66bc: 97f5ad67    	bl	0x140021c58 <.text+0x1fc58>
1402b66c0: 12000268    	and	w8, w19, #0x1
1402b66c4: 34000235    	cbz	w21, 0x1402b6708 <PAGE+0x58708>
1402b66c8: 340000a8    	cbz	w8, 0x1402b66dc <PAGE+0x586dc>
1402b66cc: b9428e88    	ldr	w8, [x20, #0x28c]
1402b66d0: 37000068    	tbnz	w8, #0x0, 0x1402b66dc <PAGE+0x586dc>
1402b66d4: 32000108    	orr	w8, w8, #0x1
1402b66d8: b9028e88    	str	w8, [x20, #0x28c]
1402b66dc: 360800b3    	tbz	w19, #0x1, 0x1402b66f0 <PAGE+0x586f0>
1402b66e0: b9428e88    	ldr	w8, [x20, #0x28c]
1402b66e4: 37080068    	tbnz	w8, #0x1, 0x1402b66f0 <PAGE+0x586f0>
1402b66e8: 321f0108    	orr	w8, w8, #0x2
1402b66ec: b9028e88    	str	w8, [x20, #0x28c]
1402b66f0: 36100433    	tbz	w19, #0x2, 0x1402b6774 <PAGE+0x58774>
1402b66f4: b9428e88    	ldr	w8, [x20, #0x28c]
1402b66f8: 371003e8    	tbnz	w8, #0x2, 0x1402b6774 <PAGE+0x58774>
1402b66fc: 321e0108    	orr	w8, w8, #0x4
1402b6700: b9028e88    	str	w8, [x20, #0x28c]
1402b6704: 1400001c    	b	0x1402b6774 <PAGE+0x58774>
1402b6708: 340000a8    	cbz	w8, 0x1402b671c <PAGE+0x5871c>
1402b670c: b9428e88    	ldr	w8, [x20, #0x28c]
1402b6710: 36000068    	tbz	w8, #0x0, 0x1402b671c <PAGE+0x5871c>
1402b6714: 121f7908    	and	w8, w8, #0xfffffffe
1402b6718: b9028e88    	str	w8, [x20, #0x28c]
1402b671c: 360800b3    	tbz	w19, #0x1, 0x1402b6730 <PAGE+0x58730>
1402b6720: b9428e88    	ldr	w8, [x20, #0x28c]
1402b6724: 36080068    	tbz	w8, #0x1, 0x1402b6730 <PAGE+0x58730>
1402b6728: 121e7908    	and	w8, w8, #0xfffffffd
1402b672c: b9028e88    	str	w8, [x20, #0x28c]
1402b6730: 361000b3    	tbz	w19, #0x2, 0x1402b6744 <PAGE+0x58744>
1402b6734: b9428e88    	ldr	w8, [x20, #0x28c]
1402b6738: 36100068    	tbz	w8, #0x2, 0x1402b6744 <PAGE+0x58744>
1402b673c: 121d7908    	and	w8, w8, #0xfffffffb
1402b6740: b9028e88    	str	w8, [x20, #0x28c]
1402b6744: f9484288    	ldr	x8, [x20, #0x1080]
1402b6748: 36580168    	tbz	w8, #0xb, 0x1402b6774 <PAGE+0x58774>
1402b674c: f9400e89    	ldr	x9, [x20, #0x18]
1402b6750: 9140b928    	add	x8, x9, #0x2e, lsl #12  // =0x2e000
1402b6754: b94c1509    	ldr	w9, [x8, #0xc14]
1402b6758: b90013e9    	str	w9, [sp, #0x10]
1402b675c: b94013ea    	ldr	w10, [sp, #0x10]
1402b6760: 340000aa    	cbz	w10, 0x1402b6774 <PAGE+0x58774>
1402b6764: b94013ea    	ldr	w10, [sp, #0x10]
1402b6768: f9400e88    	ldr	x8, [x20, #0x18]
1402b676c: 9140b909    	add	x9, x8, #0x2e, lsl #12  // =0x2e000
1402b6770: b90c112a    	str	w10, [x9, #0xc10]
1402b6774: b9428e89    	ldr	w9, [x20, #0x28c]
1402b6778: 1200012a    	and	w10, w9, #0x1
1402b677c: 530c2d4b    	lsl	w11, w10, #20
1402b6780: 36080069    	tbz	w9, #0x1, 0x1402b678c <PAGE+0x5878c>
1402b6784: b953c288    	ldr	w8, [x20, #0x13c0]
1402b6788: 2a0a510b    	orr	w11, w8, w10, lsl #20
1402b678c: 361000c9    	tbz	w9, #0x2, 0x1402b67a4 <PAGE+0x587a4>
1402b6790: f9484288    	ldr	x8, [x20, #0x1080]
1402b6794: 36d00068    	tbz	w8, #0x1a, 0x1402b67a0 <PAGE+0x587a0>
1402b6798: 3218016b    	orr	w11, w11, #0x100
1402b679c: 14000002    	b	0x1402b67a4 <PAGE+0x587a4>
1402b67a0: 3213016b    	orr	w11, w11, #0x2000
1402b67a4: f9400288    	ldr	x8, [x20]
1402b67a8: b9480508    	ldr	w8, [x8, #0x804]
1402b67ac: b90013e8    	str	w8, [sp, #0x10]
1402b67b0: b94013e9    	ldr	w9, [sp, #0x10]
1402b67b4: 0a0b012a    	and	w10, w9, w11
1402b67b8: b90013ea    	str	w10, [sp, #0x10]
1402b67bc: b94013e8    	ldr	w8, [sp, #0x10]
1402b67c0: 34000088    	cbz	w8, 0x1402b67d0 <PAGE+0x587d0>
1402b67c4: b94013e9    	ldr	w9, [sp, #0x10]
1402b67c8: f9400288    	ldr	x8, [x20]
1402b67cc: b900dd09    	str	w9, [x8, #0xdc]
1402b67d0: f9400288    	ldr	x8, [x20]
1402b67d4: b900e10b    	str	w11, [x8, #0xe0]
1402b67d8: f9484289    	ldr	x9, [x20, #0x1080]
1402b67dc: 365800a9    	tbz	w9, #0xb, 0x1402b67f0 <PAGE+0x587f0>
1402b67e0: 52800082    	mov	w2, #0x4                // =4
1402b67e4: 52800061    	mov	w1, #0x3                // =3
1402b67e8: aa1403e0    	mov	x0, x20
1402b67ec: 97f5ad1b    	bl	0x140021c58 <.text+0x1fc58>
1402b67f0: 2a1603e0    	mov	w0, w22
1402b67f4: a8c27bfd    	ldp	x29, x30, [sp], #0x20
1402b67f8: a9415bf5    	ldp	x21, x22, [sp, #0x10]
1402b67fc: a8c253f3    	ldp	x19, x20, [sp], #0x20
