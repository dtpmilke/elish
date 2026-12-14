"""Pin the ARM64 call and registration sites. This does not execute vendor code."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'a650-provider-study'))
from trace import a,b,code
def verify(pe, rows):
    for rva,expected in rows.items():
        i,=code(pe,rva,rva+4)
        if i.mnemonic+' '+i.op_str!=expected:
            raise ValueError((hex(rva),expected,i.mnemonic,i.op_str))
def slot(offset,ptr,rva):
    verify(b,{rva-8:f'adrp x8, #{ptr&~4095:#x}',rva-4:f'add x8, x8, #{ptr&4095:#x}',
              rva:f'str x8, [sp, #{0x1f8+offset:#x}]'})
for row in [(0x90,0x333c0,0x71d8),(0x98,0x33630,0x71e4),(0x188,0x35700,0x7340)]:
    slot(*row)
verify(a,{0x266614:'ldr x19, [x26, #0x50]',0x266628:'ldp x0, x1, [x24, #8]',
0x26662c:'mov w2, w21',0x266630:'blr x19',0x266634:'mov x27, x0',
0x2666e0:'str x27, [x20, #0x50]',0x266c3c:'ldr x19, [x14, #0xa0]',
0x266c4c:'ldr w2, [sp, #0x20]',0x266c50:'ldr x1, [x25, #8]',
0x266c54:'ldr x0, [x22, #0x50]',0x266c58:'blr x19',0x266c5c:'str x0, [x26, #0x10]',
0x2676f8:'ldr x20, [x26, #0xe0]',0x26772c:'blr x20',0x26775c:'ldr x19, [x26, #0xc0]',
0x2677b8:'stp x23, x20, [x21, #0x28]',0x267944:'ldr x19, [x13, #0xe8]',
0x267968:'blr x19',0x2679b4:'stp x21, x0, [x20, #0x28]',
0x267f90:'mov x22, x2',0x267fa8:'ldr x21, [x20, #0x30]',
0x268018:'ldr x19, [x23, #0x90]',0x26802c:'mov x1, x22',0x268030:'mov x0, x21',
0x268034:'blr x19',0x268084:'tbz w8, #0, #0x2680d8',0x268218:'tbz w12, #0, #0x268274',
0x268274:'ldr x19, [x21, #0x98]',0x268284:'ldr x0, [x20, #0x30]',0x268288:'blr x19',
0x268a84:'ldr x20, [x9, #0x188]',0x268ab0:'ldr x21, [x1, #0x50]',
0x268ac8:'mov x0, x21',0x268acc:'blr x20',0x268ad0:'mov w19, w0',
0x2ab4f0:'cmp w22, w8, lsr #12',0x2ab4f4:'b.hs #0x2ab500',
0x2ab4f8:'orr w8, w11, #1',0x2ab514:'ldr x19, [x9, #0x98]'})
verify(b,{0x333c8:'str x0, [sp, #0x28]',0x333cc:'str x1, [sp, #0x20]',
0x3345c:'bl #0x2a5f8',0x33638:'str x0, [sp, #0x20]',0x336c4:'bl #0x2b690',
0x35708:'str x0, [sp, #0x20]',0x35794:'bl #0x27340'})
print('PASS v1 full MDL +90(object, MDL), +98(object), +188(table) and QCDX create/attach sites')
print('Owner required for table descriptors, attachment, exclusive reservations, coherency and completion')
