
C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1h.sys:	file format coff-arm64

Disassembly of section PAGE:

000000014025e000 <PAGE>:
1402aebe0: a9bb53f3    	stp	x19, x20, [sp, #-0x50]!
1402aebe4: a9015bf5    	stp	x21, x22, [sp, #0x10]
1402aebe8: a90263f7    	stp	x23, x24, [sp, #0x20]
1402aebec: a9036bf9    	stp	x25, x26, [sp, #0x30]
1402aebf0: f90023fb    	str	x27, [sp, #0x40]
1402aebf4: d10943ff    	sub	sp, sp, #0x250
1402aebf8: a9007bfd    	stp	x29, x30, [sp]
1402aebfc: 910003fd    	mov	x29, sp
1402aec00: aa0103fa    	mov	x26, x1
1402aec04: b90013ff    	str	wzr, [sp, #0x10]
1402aec08: aa0303fb    	mov	x27, x3
1402aec0c: a9026ffa    	stp	x26, x27, [sp, #0x20]
1402aec10: aa0003f5    	mov	x21, x0
1402aec14: aa0203f3    	mov	x19, x2
1402aec18: d2800014    	mov	x20, #0x0               // =0
1402aec1c: d2800018    	mov	x24, #0x0               // =0
1402aec20: d2800019    	mov	x25, #0x0               // =0
1402aec24: 180035f6    	ldr	w22, 0x1402af2e0 <PAGE+0x512e0>
1402aec28: b4003215    	cbz	x21, 0x1402af268 <PAGE+0x51268>
1402aec2c: b40031fa    	cbz	x26, 0x1402af268 <PAGE+0x51268>
1402aec30: b40031d3    	cbz	x19, 0x1402af268 <PAGE+0x51268>
1402aec34: b40031bb    	cbz	x27, 0x1402af268 <PAGE+0x51268>
1402aec38: d2802702    	mov	x2, #0x138              // =312
1402aec3c: 52800001    	mov	w1, #0x0                // =0
1402aec40: aa1303e0    	mov	x0, x19
1402aec44: 97f54d0f    	bl	0x140002080 <.text+0x80>
1402aec48: 2a1603e2    	mov	w2, w22
1402aec4c: d2838201    	mov	x1, #0x1c10             // =7184
1402aec50: 52804000    	mov	w0, #0x200              // =512
1402aec54: 97f56bf3    	bl	0x140009c20 <.text+0x7c20>
1402aec58: aa0003f4    	mov	x20, x0
1402aec5c: b5000154    	cbnz	x20, 0x1402aec84 <PAGE+0x50c84>
1402aec60: 52803ea5    	mov	w5, #0x1f5              // =501
1402aec64: 52803e84    	mov	w4, #0x1f4              // =500
1402aec68: 52803e63    	mov	w3, #0x1f3              // =499
1402aec6c: 52803e42    	mov	w2, #0x1f2              // =498
1402aec70: 52803e21    	mov	w1, #0x1f1              // =497
1402aec74: 5281e8e0    	mov	w0, #0xf47              // =3911
1402aec78: 97f5874a    	bl	0x1400109a0 <.text+0xe9a0>
1402aec7c: 18003353    	ldr	w19, 0x1402af2e4 <PAGE+0x512e4>
1402aec80: 1400018e    	b	0x1402af2b8 <PAGE+0x512b8>
1402aec84: 910123e0    	add	x0, sp, #0x48
1402aec88: 52804002    	mov	w2, #0x200              // =512
1402aec8c: aa1503e1    	mov	x1, x21
1402aec90: 97f54d74    	bl	0x140002260 <.text+0x260>
1402aec94: 910123e1    	add	x1, sp, #0x48
1402aec98: 52804002    	mov	w2, #0x200              // =512
1402aec9c: 91020280    	add	x0, x20, #0x80
1402aeca0: 97f54d70    	bl	0x140002260 <.text+0x260>
1402aeca4: d0ffffe8    	adrp	x8, 0x1402ac000 <PAGE+0x4e000>
1402aeca8: 910f0108    	add	x8, x8, #0x3c0
1402aecac: d0ffffe9    	adrp	x9, 0x1402ac000 <PAGE+0x4e000>
1402aecb0: 91338129    	add	x9, x9, #0xce0
1402aecb4: a9002668    	stp	x8, x9, [x19]
1402aecb8: b0ffeb48    	adrp	x8, 0x140017000 <.text+0x15000>
1402aecbc: 913a0108    	add	x8, x8, #0xe80
1402aecc0: f0ffffe9    	adrp	x9, 0x1402ad000 <PAGE+0x4f000>
1402aecc4: 9103c129    	add	x9, x9, #0xf0
1402aecc8: a9012668    	stp	x8, x9, [x19, #0x10]
1402aeccc: b0ffeb48    	adrp	x8, 0x140017000 <.text+0x15000>
1402aecd0: 913b0108    	add	x8, x8, #0xec0
1402aecd4: b0ffeb49    	adrp	x9, 0x140017000 <.text+0x15000>
1402aecd8: 913e0129    	add	x9, x9, #0xf80
1402aecdc: a9022668    	stp	x8, x9, [x19, #0x20]
1402aece0: f0ffffe8    	adrp	x8, 0x1402ad000 <PAGE+0x4f000>
1402aece4: 910b8108    	add	x8, x8, #0x2e0
1402aece8: f0ffffe9    	adrp	x9, 0x1402ad000 <PAGE+0x4f000>
1402aecec: 910e8129    	add	x9, x9, #0x3a0
1402aecf0: a9032668    	stp	x8, x9, [x19, #0x30]
1402aecf4: f0ffffe8    	adrp	x8, 0x1402ad000 <PAGE+0x4f000>
1402aecf8: 91164108    	add	x8, x8, #0x590
1402aecfc: f0ffffe9    	adrp	x9, 0x1402ad000 <PAGE+0x4f000>
1402aed00: 91190129    	add	x9, x9, #0x640
1402aed04: a9042668    	stp	x8, x9, [x19, #0x40]
1402aed08: f0ffffe8    	adrp	x8, 0x1402ad000 <PAGE+0x4f000>
1402aed0c: 911f0108    	add	x8, x8, #0x7c0
1402aed10: f0ffffe9    	adrp	x9, 0x1402ad000 <PAGE+0x4f000>
1402aed14: 9122c129    	add	x9, x9, #0x8b0
1402aed18: a9052668    	stp	x8, x9, [x19, #0x50]
1402aed1c: d0ffeb48    	adrp	x8, 0x140018000 <.text+0x16000>
