from trace import b,code
if not __debug__: raise RuntimeError('assertions required')
def op(pc):
    i,=code(b,pc,pc+4)
    return i.mnemonic+' '+i.op_str
assert op(0x2a604)=='str x1, [sp, #0x20]'
assert op(0x3049c)=='str x3, [sp, #0x20]'
for start in (0x2a9cc,0x30758):
    seq=[op(start+k*4) for k in range(23)]
    for index,expected in {0:'ldr x8, [sp, #0x20]',1:'add x8, x8, #0x30',3:'mov w8, #0x1000',
      6:'add x10, x8, #0x20',8:'add x8, x8, #0x2c',11:'ldr x8, [x10]',12:'add x8, x8, x9',
      13:'and x8, x8, #0xfff',17:'add x8, x8, #0x28',20:'add x8, x9, x8',
      21:'add x8, x8, #0xfff',22:'lsr x8, x8, #0xc'}.items():
        assert seq[index]==expected,(hex(start),index,seq[index])
    print('PASS',hex(start),'PFN array at +30, page count from StartVa + ByteOffset and ByteCount')
for offset,n,count in ((0,4096,1),(1,4096,2),(4095,1,1),(4095,2,2),(0,0xffc000,4092)):
    assert (offset+n+4095)>>12==count
print('PASS 5 page spans (arithmetic only)')
imports={i.address-b.OPTIONAL_HEADER.ImageBase:i.name.decode() for lib in b.DIRECTORY_ENTRY_IMPORT for i in lib.imports if i.name}
for call in (0x13a6c,0x13a98,0x13ab0,0x13af0):
    assert op(call)=='blr x8' and op(call-8)=='adrp x8, #0x41000'
    off=int(op(call-4).split('#')[1][:-1],16)
    print(hex(call),imports[0x41000+off])

