from trace import b,cs,h,p,pages
if not __debug__: raise RuntimeError("assertions required")
p.parse_data_directories()
imports={i.address-p.OPTIONAL_HEADER.ImageBase:i.name for d in p.DIRECTORY_ENTRY_IMPORT for i in d.imports}
assert imports[0x16a2e8]==b'KeGetCurrentThread'
assert imports[0x16a330]==b'memcpy_s'
print(h)
for a,op in {
0x231514:'bl #0x107fd0',0x107fdc:'adrp x9, #0x1d4000',0x107fe0:'ldr w20, [x9, #0x8e4]',
0x107fec:'cmp w20, #0xa',0x107ff0:'b.hs #0x108168',0x108000:'mov x9, #0x38',
0x108004:'mul x19, x20, x9',0x108008:'bl #0x153378',0x10800c:'adrp x8, #0x1d4000',
0x108010:'add x8, x8, #0x8f0',0x108014:'str x0, [x19, x8]',
0x153428:'mov x19, x0',0x153444:'str xzr, [x19]',0x15344c:'str x0, [x19, #8]',
0x153530:'mov x0, x19',0x153538:'stp x20, x20, [x19, #0x10]',
0x153174:'ldr x21, [x12]',0x153178:'cbz x21, #0x153194',0x1531d8:'cmp x21, #0',
0x10803c:'adrp x10, #0x1ce000',0x108040:'str w20, [x10, #0x930]',
0x107b18:'adrp x8, #0x1ce000',0x107b1c:'ldr w19, [x8, #0x930]',
0x107b20:'adrp x9, #0x16a000',0x107b24:'ldr x8, [x9, #0x2e8]',0x107b28:'blr x8',
0x107b2c:'mov w1, w0',0x107b30:'mov w0, w19',0x107b34:'bl #0x1530e0',
0x153100:'mov x9, #0x38',0x153104:'mul x24, x8, x9',0x153108:'adrp x10, #0x1d4000',
0x15310c:'add x25, x10, #0x8f0',0x153110:'mov w23, w1',0x15317c:'ldr x22, [x21, #8]',
0x153180:'ldr w8, [x22]',0x153184:'cmp w8, w23',0x153188:'b.eq #0x153194',
0x1531dc:'csel x0, x22, xzr, ne',0x107b40:'cbz x0, #0x107b5c',
0x107b44:'ldr x22, [x0, #8]',0x107b5c:'mov x22, #0',0x107c30:'cbz x22, #0x107c58',
0x107c3c:'bl #0x1081f0',0x108240:'ldr w8, [x20, #0x98]',0x108244:'tbz w8, #2, #0x10828c',
0x108268:'add x0, x19, #0x48',0x10826c:'bl #0x108430',0x108274:'add x0, x19, #0x58',
0x108278:'bl #0x108430',0x1084a8:'stp xzr, x23, [x0]',0x1084c0:'str x0, [x19, #8]',
0x10741c:'ldr x0, [x20, #0x58]',0x10743c:'adrp x8, #0x16a000',0x107440:'ldr x8, [x8, #0x330]',0x107444:'blr x8'
}.items():
    i=next(cs.disasm(b[a:a+4],a))
    assert i.mnemonic+' '+i.op_str==op,(a,i.mnemonic,i.op_str)
print('PASS constructor initializes empty list head, lookup of empty list returns NULL before entry+8')
print('PASS lookup by low32(KeGetCurrentThread), entry+8 gates transaction, bit2 queues two lists')
print('PASS 10741c supplies memcpy_s destination. GFX3D transaction and completion remain unknown.')
for s in p.sections:
    if not s.Characteristics&0x20000000: continue
    for a in range(s.VirtualAddress,s.VirtualAddress+s.Misc_VirtualSize-3,4):
        r=pages(b,a)
        if not r or r[0]!=0x1d4000:continue
        for i in cs.disasm(b[a+4:a+44],a+4):
            reg=f'x{r[1]}'
            if (f'[{reg}, #' in i.op_str or (i.mnemonic=='add' and f', {reg}, #' in i.op_str)) and any(
                    i.op_str.rstrip(']!').endswith('#'+hex(off)) for off in range(0x8e4,0xb80,4)):
                print('candidate table or pool reference',hex(a),hex(i.address),i.mnemonic,i.op_str)
            if i.op_str.startswith((reg+',','w'+str(r[1])+',')) and not i.mnemonic.startswith('st'): break
