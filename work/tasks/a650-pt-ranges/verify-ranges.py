"""Offline checks for the single-descriptor 0x71 GMU profile."""
from pathlib import Path
import runpy
base=Path(__file__).resolve().parent
v=runpy.run_path(str(base/'verify-life.py'))['v']
for script in ['icache.py','check-flow.py']:
    runpy.run_path(str(base.parent/'a650-provider-study'/script))
for row in [(0x78,0x33030,0x71b4),(0xc0,0x33c10,0x7220),(0xd0,0x33e70,0x7238),
            (0xe0,0x340f0,0x7250),(0xe8,0x34230,0x725c),(0xf0,0x34370,0x7268),
            (0xf8,0x344a0,0x7274),(0x100,0x345d0,0x7280)]:
    v['slot'](*row)
v['verify'](v['a'],{
0x29b5f8:'cmp w23, #0x71',0x29b60c:'mov x9, #0x1000000',0x29b614:'mov x2, x9',
0x29b698:'mov x9, #0x5f000000',0x29b6a4:'mov x2, x9',0x29b6e0:'mov x2, #0x20000000',
0x2aac30:'mov x24, x2',0x2aaca8:'mov x2, x24',0x267354:'ubfiz w9, w10, #1, #1',
0x26735c:'tst w10, #2',0x267360:'csel w19, w9, w8, eq',0x267374:'mov w2, w19',
0x2673c4:'mov x25, x0',0x267404:'cmp x0, #1',0x267438:'stp x0, x25, [x22, #0x10]',
0x27937c:'mov w19, #0',0x279404:'mov w14, #6',0x279418:'eor w8, w19, w12, lsl #3',
0x27941c:'tst w12, #8',0x279420:'and w9, w8, #0x38',0x279424:'mov w8, #2',
0x279428:'csel w8, w14, w8, eq',0x27942c:'eor w11, w9, w19',
0x279434:'orr w19, w11, w8',0x27943c:'mov w4, w19',0x2aae1c:'str w4, [sp]',
0x2aaedc:'mov x4, sp',0x2ab014:'str w4, [sp]',0x2ab0d4:'mov x4, sp',
0x2bc560:'mov w10, #0xc',0x2bc564:'str w10, [x20, #0x1a44]',
0x2be460:'mov w8, #0xc',0x2be464:'str w8, [x20, #0xc4]',
0x267708:'csel w19, w3, w8, hs',0x267774:'cmp x0, #1'})
for start in [0x267688,0x26789c]:
    for pos,op in enumerate(['ldr w11, [x4]','and w8, w11, #1','eor w9, w8, #1',
        'orr w8, w9, #0x20','tst w11, #2','csel w10, w9, w8, eq',
        'orr w8, w10, #0x40','tst w11, #4','csel w9, w10, w8, eq',
        f'tbz w11, #4, #{start+48:#x}','orr w9, w9, #0x100',f'b #{start+56:#x}',
        f'tbz w11, #3, #{start+56:#x}','orr w9, w9, #0x200','tst w11, #0x20',
        'orr w8, w9, #0x80','csel w9, w9, w8, eq','orr w8, w9, #0x400',
        'tst w11, #0x40','csel w24, w9, w8, eq']):
        v['verify'](v['a'],{start+4*pos:op})
for desc,expected in [(31,0x1a1),(3,0x161)]:
    f=((desc<<3)&0x38) | (2 if desc&8 else 6)
    bits=(1^(f&1))|((f&6)<<4)|((f&32)<<2)|(256 if f&16 else 512 if f&8 else 0)
    assert bits==expected
    print(f'PASS first descriptor {desc:#x} -> {f:#x} -> {bits:#x}')
print('PASS 0x71 parent and child slots, 4 KiB alignment input. No live provider or DMA evidence.')
v['verify'](v['b'],{
0x3418c:'ldr w3, [sp, #0x14]',0x34190:'ldr w2, [sp, #0x18]',0x34194:'ldr x1, [sp, #0x28]',
0x3419c:'bl #0x2dc70',0x342cc:'ldr w3, [sp, #0x14]',0x342d0:'ldr x2, [sp, #0x28]',
0x342d4:'ldr x1, [sp, #0x30]',0x342dc:'bl #0x2e470',
0x2e210:'ldr x8, [sp, #0x10]',0x2e214:'add x9, x8, #0x10',0x2e218:'ldr x8, [sp, #0x78]',
0x2e21c:'str x8, [x9]',0x2eaa8:'ldr x8, [sp, #0x10]',0x2eaac:'add x9, x8, #0x10',
0x2eab0:'ldr x8, [sp, #0x80]',0x2eab4:'str x8, [x9]',0x33ca4:'bl #0x2cfc8',
0x2d14c:'ldr x8, [sp, #0x20]',0x2d150:'add x8, x8, #0x10',0x2d154:'ldr x8, [x8]',
0x2d158:'str x8, [sp, #0x28]',0x2d1d8:'ldr x0, [sp, #0x28]',
0x330c4:'bl #0x29a38',0x3314c:'ldr w0, [sp, #0x10]',
0x34404:'bl #0x2ed08',0x3448c:'ldr w0, [sp, #0x10]'})
print('PASS both child constructors populate +10 and +c0 returns that field. Release wrappers return W0.')
