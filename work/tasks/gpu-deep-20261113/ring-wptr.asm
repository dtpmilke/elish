
C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1h.sys:	file format coff-arm64

Disassembly of section .text:

0000000140002000 <.text>:
14001a910: a9be7bfd    	stp	x29, x30, [sp, #-0x20]!
14001a914: 910003fd    	mov	x29, sp
14001a918: f9496409    	ldr	x9, [x0, #0x12c8]
14001a91c: 5280002c    	mov	w12, #0x1               // =1
14001a920: 52800008    	mov	w8, #0x0                // =0
14001a924: b5000149    	cbnz	x9, 0x14001a94c <.text+0x1894c>
14001a928: 52800165    	mov	w5, #0xb                // =11
14001a92c: 52800144    	mov	w4, #0xa                // =10
14001a930: 52800123    	mov	w3, #0x9                // =9
14001a934: 52800102    	mov	w2, #0x8                // =8
14001a938: 528000e1    	mov	w1, #0x7                // =7
14001a93c: 52808a20    	mov	w0, #0x451              // =1105
14001a940: 97ffd7f8    	bl	0x140010920 <.text+0xe920>
14001a944: 5280000c    	mov	w12, #0x0               // =0
14001a948: 1400000e    	b	0x14001a980 <.text+0x18980>
14001a94c: d5033fbf    	dmb	sy
14001a950: f9496409    	ldr	x9, [x0, #0x12c8]
14001a954: f940000a    	ldr	x10, [x0]
14001a958: b940092b    	ldr	w11, [x9, #0x8]
14001a95c: b9201d4b    	str	w11, [x10, #0x201c]
14001a960: f9484009    	ldr	x9, [x0, #0x1080]
14001a964: 365800c9    	tbz	w9, #0xb, 0x14001a97c <.text+0x1897c>
14001a968: f9400c0a    	ldr	x10, [x0, #0x18]
14001a96c: 9140b948    	add	x8, x10, #0x2e, lsl #12 // =0x2e000
14001a970: b94c4d09    	ldr	w9, [x8, #0xc4c]
14001a974: b90013e9    	str	w9, [sp, #0x10]
14001a978: b94013e8    	ldr	w8, [sp, #0x10]
14001a97c: 3707fea8    	tbnz	w8, #0x0, 0x14001a950 <.text+0x18950>
14001a980: 2a0c03e0    	mov	w0, w12
14001a984: a8c27bfd    	ldp	x29, x30, [sp], #0x20
14001a988: d65f03c0    	ret
14001a98c: 00000000    	udf	#0x0
14001a990: 17ffffe0    	b	0x14001a910 <.text+0x18910>
14001a994: 00000000    	udf	#0x0
14001a998: a9bf53f3    	stp	x19, x20, [sp, #-0x10]!
14001a99c: a9bf7bfd    	stp	x29, x30, [sp, #-0x10]!
14001a9a0: 910003fd    	mov	x29, sp
14001a9a4: aa0003f3    	mov	x19, x0
14001a9a8: f9496674    	ldr	x20, [x19, #0x12c8]
14001a9ac: 5292cd27    	mov	w7, #0x9669             // =38505
14001a9b0: f9496e6d    	ldr	x13, [x19, #0x12d8]
14001a9b4: b9400a89    	ldr	w9, [x20, #0x8]
14001a9b8: b9400288    	ldr	w8, [x20]
14001a9bc: 8b2949ae    	add	x14, x13, w9, uxtw #2
14001a9c0: 4b09010f    	sub	w15, w8, w9
14001a9c4: 510005ec    	sub	w12, w15, #0x1
14001a9c8: 4a4c118a    	eor	w10, w12, w12, lsr #4
14001a9cc: 4a4a1188    	eor	w8, w12, w10, lsr #4
14001a9d0: 4a482149    	eor	w9, w10, w8, lsr #8
14001a9d4: 4a49214b    	eor	w11, w10, w9, lsr #8
14001a9d8: 510005ea    	sub	w10, w15, #0x1
14001a9dc: 4a4b1148    	eor	w8, w10, w11, lsr #4
14001a9e0: 529c040a    	mov	w10, #0xe020            // =57376
14001a9e4: 12000d09    	and	w9, w8, #0xf
14001a9e8: 1ac928e9    	asr	w9, w7, w9
14001a9ec: 12000128    	and	w8, w9, #0x1
14001a9f0: 2a0a0108    	orr	w8, w8, w10
14001a9f4: cb0d01c9    	sub	x9, x14, x13
14001a9f8: 2a083d8b    	orr	w11, w12, w8, lsl #15
14001a9fc: 9342fd2a    	asr	x10, x9, #2
14001aa00: 51000de9    	sub	w9, w15, #0x3
14001aa04: b82a59ab    	str	w11, [x13, w10, uxtw #2]
14001aa08: f9496e6b    	ldr	x11, [x19, #0x12d8]
14001aa0c: 91000528    	add	x8, x9, #0x1
14001aa10: 8b0809cd    	add	x13, x14, x8, lsl #2
14001aa14: 1800026c    	ldr	w12, 0x14001aa60 <.text+0x18a60>
14001aa18: cb0b01a8    	sub	x8, x13, x11
14001aa1c: 9342fd09    	asr	x9, x8, #2
14001aa20: b829596c    	str	w12, [x11, w9, uxtw #2]
14001aa24: f9496e6c    	ldr	x12, [x19, #0x12d8]
14001aa28: cb0c01a8    	sub	x8, x13, x12
14001aa2c: 91001109    	add	x9, x8, #0x4
14001aa30: b9400a88    	ldr	w8, [x20, #0x8]
14001aa34: 9342fd2a    	asr	x10, x9, #2
14001aa38: b82a5988    	str	w8, [x12, w10, uxtw #2]
14001aa3c: b9000a9f    	str	wzr, [x20, #0x8]
14001aa40: 97ffffb4    	bl	0x14001a910 <.text+0x18910>
14001aa44: f94cf668    	ldr	x8, [x19, #0x19e8]
14001aa48: b9400109    	ldr	w9, [x8]
14001aa4c: b9000689    	str	w9, [x20, #0x4]
14001aa50: a8c17bfd    	ldp	x29, x30, [sp], #0x10
14001aa54: a8c153f3    	ldp	x19, x20, [sp], #0x10
14001aa58: d65f03c0    	ret
14001aa5c: d503201f    	nop
14001aa60: f1e2d3c4    	<unknown>
14001aa64: 00000000    	udf	#0x0
14001aa68: a9be53f3    	stp	x19, x20, [sp, #-0x20]!
14001aa6c: a9015bf5    	stp	x21, x22, [sp, #0x10]
14001aa70: a9bf7bfd    	stp	x29, x30, [sp, #-0x10]!
14001aa74: 910003fd    	mov	x29, sp
14001aa78: aa0003f4    	mov	x20, x0
14001aa7c: f9496693    	ldr	x19, [x20, #0x12c8]
14001aa80: 2a0103f5    	mov	w21, w1
14001aa84: d2800016    	mov	x22, #0x0               // =0
14001aa88: b4000533    	cbz	x19, 0x14001ab2c <.text+0x18b2c>
14001aa8c: b9400268    	ldr	w8, [x19]
14001aa90: 51000d09    	sub	w9, w8, #0x3
14001aa94: 6b0902bf    	cmp	w21, w9
14001aa98: 540004a8    	b.hi	0x14001ab2c <.text+0x18b2c>
14001aa9c: f94cf688    	ldr	x8, [x20, #0x19e8]
14001aaa0: b9400109    	ldr	w9, [x8]
14001aaa4: b9000669    	str	w9, [x19, #0x4]
14001aaa8: 2940a26a    	ldp	w10, w8, [x19, #0x4]
14001aaac: 0b15010b    	add	w11, w8, w21
14001aab0: 6b0a011f    	cmp	w8, w10
14001aab4: 540002a3    	b.lo	0x14001ab08 <.text+0x18b08>
14001aab8: b9400268    	ldr	w8, [x19]
14001aabc: 51000d09    	sub	w9, w8, #0x3
14001aac0: 6b09017f    	cmp	w11, w9
14001aac4: 54000289    	b.ls	0x14001ab14 <.text+0x18b14>
14001aac8: 97ffffb4    	bl	0x14001a998 <.text+0x18998>
14001aacc: f94cf688    	ldr	x8, [x20, #0x19e8]
14001aad0: b9400109    	ldr	w9, [x8]
14001aad4: b9000669    	str	w9, [x19, #0x4]
14001aad8: b940066a    	ldr	w10, [x19, #0x4]
14001aadc: 340001ca    	cbz	w10, 0x14001ab14 <.text+0x18b14>
14001aae0: 2940a269    	ldp	w9, w8, [x19, #0x4]
14001aae4: 0b15010a    	add	w10, w8, w21
14001aae8: 6b09015f    	cmp	w10, w9
14001aaec: 54000143    	b.lo	0x14001ab14 <.text+0x18b14>
14001aaf0: 17fffff7    	b	0x14001aacc <.text+0x18acc>
14001aaf4: f94cf688    	ldr	x8, [x20, #0x19e8]
14001aaf8: b9400109    	ldr	w9, [x8]
14001aafc: b9000669    	str	w9, [x19, #0x4]
14001ab00: b9400a6a    	ldr	w10, [x19, #0x8]
14001ab04: 0b15014b    	add	w11, w10, w21
14001ab08: b9400668    	ldr	w8, [x19, #0x4]
14001ab0c: 6b08017f    	cmp	w11, w8
14001ab10: 54ffff22    	b.hs	0x14001aaf4 <.text+0x18af4>
14001ab14: b9400a69    	ldr	w9, [x19, #0x8]
14001ab18: f9496e88    	ldr	x8, [x20, #0x12d8]
14001ab1c: 8b294916    	add	x22, x8, w9, uxtw #2
14001ab20: 0b150129    	add	w9, w9, w21
14001ab24: b9000a69    	str	w9, [x19, #0x8]
14001ab28: 14000008    	b	0x14001ab48 <.text+0x18b48>
14001ab2c: 52800205    	mov	w5, #0x10               // =16
14001ab30: 528001e4    	mov	w4, #0xf                // =15
14001ab34: 528001c3    	mov	w3, #0xe                // =14
14001ab38: 528001a2    	mov	w2, #0xd                // =13
14001ab3c: 52800181    	mov	w1, #0xc                // =12
14001ab40: 52809d00    	mov	w0, #0x4e8              // =1256
14001ab44: 97ffd777    	bl	0x140010920 <.text+0xe920>
14001ab48: aa1603e0    	mov	x0, x22
14001ab4c: a8c17bfd    	ldp	x29, x30, [sp], #0x10
14001ab50: a9415bf5    	ldp	x21, x22, [sp, #0x10]
14001ab54: a8c253f3    	ldp	x19, x20, [sp], #0x20
14001ab58: d65f03c0    	ret
14001ab5c: 00000000    	udf	#0x0
