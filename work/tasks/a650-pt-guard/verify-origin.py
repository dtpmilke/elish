"""Offline instruction and AML cross-check for the narrow GMU profile."""
from pathlib import Path
import runpy,re
here=Path(__file__).resolve().parent
if not __debug__: raise RuntimeError('assertions required by pinned inputs')
v=runpy.run_path(str(here/'verify-pt.py'))
from trace import env,a,b
verify=v['verify']
v['slot'](0x50,0x32a00,0x7178)
v['slot'](0xa0,0x33760,0x71f0)
assert a.get_data(0x342668,11)==b'PAGETABLES\0'
assert re.search(r'Package \(0x07\)\s*\{\s*"GraphicsGmuPT",\s*(?:Zero,\s*){5}0x80000000\s*\}',env['aml'])
verify(a,{
0x260d6c:'adrp x9, #0x342000',0x260d70:'add x1, x9, #0x668',0x260d78:'bl #0x2cc0',
0x260f48:'add x13, x8, x19',0x260f60:'add x1, x13, #0x20',0x260f68:'bl #0x2a90',
0x260f78:'ldr x13, [x20, #0x4198]',0x260f80:'add x14, x13, x19',
0x260f84:'add x1, x14, #0x28',0x260f88:'bl #0x2a90',0x261068:'bl #0x2612a0',
0x261338:'bl #0x131298',0x26133c:'cbz w0, #0x261360',0x261360:'ldr x8, [x20, #0x4198]',
0x261364:'mov x12, #0x90',0x261368:'add x9, x25, #9',0x261370:'madd x10, x26, x12, x8',
0x261374:'str x10, [x24, x9, lsl #3]',0x29bb90:'bl #0x29b168',0x29bc28:'bl #0x29b168',
0x29b190:'mov x21, x2',0x29b194:'ubfx x25, x3, #0, #0x20',0x29b1fc:'add x24, x25, #9',
0x29b200:'ldr x3, [x21, x24, lsl #3]',0x29b214:'bl #0x2aa7e0',0x2aa81c:'mov x24, x3',
0x2aa838:'ldr x9, [x24, #0x28]',0x2aa840:'str x9, [sp, #0x28]',
0x2aa844:'ldr x8, [x24, #0x20]',0x2aa850:'str x8, [sp, #0x20]',
0x2aa848:'ldr w9, [x24, #0x3c]',0x2aa860:'ldr w8, [x24, #0x38]',
0x2aa868:'ldr w8, [x24, #0x34]',0x2aa88c:'str w8, [sp, #0x30]',
0x2aa8a0:'add x1, sp, #0x18',0x2aa8a8:'blr x19',0x2665a4:'mov x24, x1',
0x2665d0:'ldr w10, [x24, #0x18]',0x2665d4:'ubfx w9, w10, #3, #1',
0x2665e0:'csel w21, w9, w8, eq',0x2665e4:'tbz w10, #2, #0x266614',
0x2666ac:'mov w11, #-0x3ef',0x2666b0:'tst w21, #0x30',0x2666f4:'bfxil w10, w8, #0, #1',
0x266704:'and w8, w10, w11',0x26670c:'orr w11, w9, #0x10',0x266714:'b.ne #0x266724',
0x266718:'tbz w21, #3, #0x266730',0x266730:'ldp x0, x8, [x24, #8]',
0x266738:'add x9, x0, x8',0x26673c:'sub x1, x9, #1',
0x266b9c:'ldr w8, [x22, #0xa0]',0x266ba8:'and w8, w8, #1',0x266bac:'str w8, [sp, #0x20]',
0x266c0c:'add x9, x20, w24, uxtw #4',0x266c10:'ldr x25, [x9, #0x48]',
0x266c14:'ldr x8, [x25, #8]',0x266c18:'cbz x8, #0x266c70',
0x266c20:'ldrb w10, [x25, #0x10]',0x266c24:'ubfx w9, w8, #2, #8',
0x266c28:'cmp w9, w10',0x266c2c:'b.ne #0x266c70'})
verify(b,{0x32a98:'ldr w2, [sp, #0x14]',0x32a9c:'ldr x1, [sp, #0x28]',
          0x32aa0:'ldr x0, [sp, #0x30]',0x32aa4:'bl #0x278d0'})
for prior in range(1024):
    bits=((prior & ~1) & -0x3ef) | 0x10
    assert ((bits>>2)&255,bits&1)==(4,0)
print('PASS archived PAGETABLES -> +20 base, +28 bytes -> inclusive end 0x7fffffff')
print('PASS zero descriptor flags path: create flags 0, selector 4, attach flags 0 for 1024 prior bit patterns')
print('Static profile only. No live handles, CB3 assignment or DMA demonstrated.')
