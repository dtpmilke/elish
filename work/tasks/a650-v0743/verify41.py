"""Check the visible request flag path. No assumptions about other writers."""
import verify40
from verify39 import verify_ops
verify_ops({
0x10e12c:'ldr x10, [x23, #0x18]',0x10e138:'ldr x0, [x10, #8]',
0x10e160:'cbnz x0, #0x10e178',0x10e170:'stp xzr, xzr, [x0]',
0x112afc:'stp xzr, xzr, [x11]',0x112b04:'ldr x10, [x0, #0x18]',
0x113830:'mov x24, x2',0x113838:'ldr w10, [x24, #4]',0x113844:'str w10, [x20, #8]',
0x113898:'sxtw x6, w19',0x1138a0:'add x8, x6, #1',0x1138a4:'mov x9, #0xc',
0x1138a8:'madd x9, x8, x9, x24',0x1138ac:'add x10, sp, #0x10',
0x1138b8:'ldr w9, [x9, #8]',0x1138c0:'str w9, [x10, #8]',
0x113924:'ldrb w8, [sp, #0x18]',0x113928:'lsl x11, x6, #3',
0x11392c:'cmp w8, #0',0x113930:'ldr x8, [x20]',0x113934:'cset w10, ne',
0x113938:'add x9, x8, x11',0x11393c:'str w10, [x9, #4]',
0x10d740:'ldr x8, [x1, #0x10]',0x10d74c:'ldr x23, [x8, #0x10]',
0x10d754:'ldr w20, [x8, #0x18]',0x10d75c:'bl #0x111db0',0x10d760:'cbz w20, #0x10d97c',
0x111e30:'ldr x1, [x19, #0x10]',0x111e34:'bl #0x113f48',
0x113f68:'mov x24, x1',0x113fa8:'mov x19, x10',0x113fac:'cmp x24, x19',0x113fb0:'b.eq #0x113ff8',
0x114078:'mov w27, #1',0x11407c:'ldr x8, [x19]',0x114084:'add x10, x8, x9, lsl #3',
0x114088:'ldr w9, [x10, #4]',0x11408c:'cmp w9, #2',0x114090:'b.ne #0x114168',
0x114120:'bl #0xfe678',0x114124:'ldr x8, [x24, #0x10]',0x114128:'ldr w11, [x24, #0x18]',
0x11412c:'ldr x12, [x8, #0x10]',0x11413c:'ldr w8, [x10]',0x114140:'cmp w8, w11',
0x114144:'b.eq #0x11415c',0x11415c:'strb w27, [x10, #8]',0x114160:'str w0, [x10, #4]',
0x10d7d4:'ldr x11, [x23, #0x10]',0x10d7e4:'ldr w8, [x10]',0x10d7e8:'cmp w8, w20',
0x10d7ec:'b.eq #0x10d808',0x10d808:'ldrb w8, [x10, #8]',0x10d80c:'cbnz w8, #0x10d828',
0x10d810:'mov w1, w20',0x10d81c:'mov w1, w20'})
print('PASS active builder 113934 CSET NE -> command +4 is 0/1 at construction')
print('PASS matched type 2 stores result +4 and sets request byte +8. Nonzero skips remove and wake at 10d818/24.')
print('PASS fresh and normally recycled entries start with zero +8. No live type or later mutations inferred.')
