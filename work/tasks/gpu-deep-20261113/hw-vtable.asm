
C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1h.sys:	file format coff-arm64

Disassembly of section PAGE:

000000014025e000 <PAGE>:
1402b7210: f81f0ff3    	str	x19, [sp, #-0x10]!
1402b7214: a9bf7bfd    	stp	x29, x30, [sp, #-0x10]!
1402b7218: 910003fd    	mov	x29, sp
1402b721c: 52800033    	mov	w19, #0x1               // =1
1402b7220: b5000140    	cbnz	x0, 0x1402b7248 <PAGE+0x59248>
1402b7224: 52805fc5    	mov	w5, #0x2fe              // =766
1402b7228: 52805fa4    	mov	w4, #0x2fd              // =765
1402b722c: 52805f83    	mov	w3, #0x2fc              // =764
1402b7230: 52805f62    	mov	w2, #0x2fb              // =763
1402b7234: 52805f41    	mov	w1, #0x2fa              // =762
1402b7238: 52846920    	mov	w0, #0x2349             // =9033
1402b723c: 97f565b9    	bl	0x140010920 <.text+0xe920>
1402b7240: 52800013    	mov	w19, #0x0               // =0
1402b7244: 14000059    	b	0x1402b73a8 <PAGE+0x593a8>
1402b7248: d0ffffe8    	adrp	x8, 0x1402b5000 <PAGE+0x57000>
1402b724c: 91320108    	add	x8, x8, #0xc80
1402b7250: f908f008    	str	x8, [x0, #0x11e0]
1402b7254: f0ffffe9    	adrp	x9, 0x1402b6000 <PAGE+0x58000>
1402b7258: 91104129    	add	x9, x9, #0x410
1402b725c: f0ffffe8    	adrp	x8, 0x1402b6000 <PAGE+0x58000>
1402b7260: 91284108    	add	x8, x8, #0xa10
1402b7264: f908f409    	str	x9, [x0, #0x11e8]
1402b7268: f908f808    	str	x8, [x0, #0x11f0]
1402b726c: f0ffffe9    	adrp	x9, 0x1402b6000 <PAGE+0x58000>
1402b7270: 91298129    	add	x9, x9, #0xa60
1402b7274: 90000008    	adrp	x8, 0x1402b7000 <PAGE+0x59000>
1402b7278: 910f0108    	add	x8, x8, #0x3c0
1402b727c: f908fc09    	str	x9, [x0, #0x11f8]
1402b7280: f9090008    	str	x8, [x0, #0x1200]
1402b7284: b0000009    	adrp	x9, 0x1402b8000 <PAGE+0x5a000>
1402b7288: 911a8129    	add	x9, x9, #0x6a0
1402b728c: 90000008    	adrp	x8, 0x1402b7000 <PAGE+0x59000>
1402b7290: 91138108    	add	x8, x8, #0x4e0
1402b7294: f9090809    	str	x9, [x0, #0x1210]
1402b7298: f9090408    	str	x8, [x0, #0x1208]
1402b729c: 90ffeb29    	adrp	x9, 0x14001b000 <.text+0x19000>
1402b72a0: 912f4129    	add	x9, x9, #0xbd0
1402b72a4: 90ffeb28    	adrp	x8, 0x14001b000 <.text+0x19000>
1402b72a8: 913f8108    	add	x8, x8, #0xfe0
1402b72ac: f9090c09    	str	x9, [x0, #0x1218]
1402b72b0: f9091008    	str	x8, [x0, #0x1220]
1402b72b4: b0ffeb29    	adrp	x9, 0x14001c000 <.text+0x1a000>
1402b72b8: 91344129    	add	x9, x9, #0xd10
1402b72bc: d0ffeb28    	adrp	x8, 0x14001d000 <.text+0x1b000>
1402b72c0: 91018108    	add	x8, x8, #0x60
1402b72c4: f9091409    	str	x9, [x0, #0x1228]
1402b72c8: f9091808    	str	x8, [x0, #0x1230]
1402b72cc: f0ffffe9    	adrp	x9, 0x1402b6000 <PAGE+0x58000>
1402b72d0: 91184129    	add	x9, x9, #0x610
1402b72d4: d0ffeb28    	adrp	x8, 0x14001d000 <.text+0x1b000>
1402b72d8: 9102c108    	add	x8, x8, #0xb0
1402b72dc: f9091c09    	str	x9, [x0, #0x1238]
1402b72e0: f9092008    	str	x8, [x0, #0x1240]
1402b72e4: f0ffeb09    	adrp	x9, 0x14001a000 <.text+0x18000>
1402b72e8: 912d8129    	add	x9, x9, #0xb60
1402b72ec: f0ffeb08    	adrp	x8, 0x14001a000 <.text+0x18000>
1402b72f0: 91264108    	add	x8, x8, #0x990
1402b72f4: f9092409    	str	x9, [x0, #0x1248]
1402b72f8: f9092808    	str	x8, [x0, #0x1250]
1402b72fc: d0ffeb29    	adrp	x9, 0x14001d000 <.text+0x1b000>
1402b7300: 91070129    	add	x9, x9, #0x1c0
1402b7304: f0ffffe8    	adrp	x8, 0x1402b6000 <PAGE+0x58000>
1402b7308: 91198108    	add	x8, x8, #0x660
1402b730c: f9092c09    	str	x9, [x0, #0x1258]
1402b7310: f9093008    	str	x8, [x0, #0x1260]
1402b7314: d0ffeb29    	adrp	x9, 0x14001d000 <.text+0x1b000>
1402b7318: 910b8129    	add	x9, x9, #0x2e0
1402b731c: f0ffffe8    	adrp	x8, 0x1402b6000 <PAGE+0x58000>
1402b7320: 912ec108    	add	x8, x8, #0xbb0
1402b7324: f9093409    	str	x9, [x0, #0x1268]
1402b7328: f9093808    	str	x8, [x0, #0x1270]
1402b732c: f0ffffe9    	adrp	x9, 0x1402b6000 <PAGE+0x58000>
1402b7330: 91374129    	add	x9, x9, #0xdd0
1402b7334: b0000008    	adrp	x8, 0x1402b8000 <PAGE+0x5a000>
1402b7338: 91348108    	add	x8, x8, #0xd20
1402b733c: f9093c09    	str	x9, [x0, #0x1278]
1402b7340: f9094008    	str	x8, [x0, #0x1280]
1402b7344: b0000009    	adrp	x9, 0x1402b8000 <PAGE+0x5a000>
1402b7348: 913ec129    	add	x9, x9, #0xfb0
1402b734c: f0ffeb28    	adrp	x8, 0x14001e000 <.text+0x1c000>
1402b7350: 91208108    	add	x8, x8, #0x820
1402b7354: f9094409    	str	x9, [x0, #0x1288]
1402b7358: f9094c08    	str	x8, [x0, #0x1298]
1402b735c: 90ffeb49    	adrp	x9, 0x14001f000 <.text+0x1d000>
1402b7360: 91298129    	add	x9, x9, #0xa60
1402b7364: 90000028    	adrp	x8, 0x1402bb000 <PAGE+0x5d000>
1402b7368: 91030108    	add	x8, x8, #0xc0
1402b736c: f9095009    	str	x9, [x0, #0x12a0]
1402b7370: f9095408    	str	x8, [x0, #0x12a8]
1402b7374: f0000009    	adrp	x9, 0x1402ba000 <PAGE+0x5c000>
1402b7378: 91144129    	add	x9, x9, #0x510
1402b737c: f0000008    	adrp	x8, 0x1402ba000 <PAGE+0x5c000>
1402b7380: 91260108    	add	x8, x8, #0x980
1402b7384: f9095809    	str	x9, [x0, #0x12b0]
1402b7388: f9095c08    	str	x8, [x0, #0x12b8]
1402b738c: d0ffeb29    	adrp	x9, 0x14001d000 <.text+0x1b000>
1402b7390: 910bc129    	add	x9, x9, #0x2f0
1402b7394: b0000008    	adrp	x8, 0x1402b8000 <PAGE+0x5a000>
1402b7398: 91324108    	add	x8, x8, #0xc90
1402b739c: f9096009    	str	x9, [x0, #0x12c0]
1402b73a0: f9094808    	str	x8, [x0, #0x1290]
1402b73a4: 97fffe8f    	bl	0x1402b6de0 <PAGE+0x58de0>
1402b73a8: 2a1303e0    	mov	w0, w19
1402b73ac: a8c17bfd    	ldp	x29, x30, [sp], #0x10
1402b73b0: f84107f3    	ldr	x19, [sp], #0x10
1402b73b4: d65f03c0    	ret
