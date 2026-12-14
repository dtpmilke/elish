from trace import a,b,code
if not __debug__:raise RuntimeError('assertions required')
def check(pe, seq):
    for pc,op in seq.items():
        i,=code(pe,pc,pc+4)
        assert i.mnemonic+' '+i.op_str==op,(hex(pc),i.mnemonic,i.op_str,op)
def string(rva):return a.get_data(rva,32).split(b'\0')[0].decode()
print('Range labels:',string(0x343030),string(0x343040))
assert a.get_dword_at_rva(0x14aeb0)==0x26a170
check(a,{0x29a6c8:'bl #0x26e108',0x26e350:'adrp x9, #0x26a000',0x26e354:'add x9, x9, #0x220',
0x26e358:'adrp x8, #0x26a000',0x26e35c:'add x8, x8, #0x170',0x26e360:'stp x8, x9, [x10, #0x1a8]'})
check(a,{0x2be444:'mov w8, #3',0x2be448:'str w8, [x20, #0xf0]',0x2be44c:'ldr x8, [x21, #0x1568]',
0x2be450:'add x9, x20, #0xe8',0x2be454:'str x9, [x20, #0xd8]',0x2be474:'ldr x19, [x21, #0x228]',
0x2be488:'add x1, x20, #0xc0',0x2be48c:'blr x19',0x2bc548:'mov w8, #3',0x2bc54c:'str w8, [x20, #0x1a70]',
0x2bc550:'ldr x8, [x20, #0x1568]',0x2bc574:'mov w9, #0x4000',0x2bc57c:'str w9, [x20, #0x1a40]',
0x2bc580:'ldr x19, [x20, #0x228]',0x2bc59c:'blr x19',0x2bc620:'and w12, w8, #0xfffff000',
0x2bc624:'lsr w8, w10, #0xc',0x2bc628:'sub w9, w8, #1',0x2bc62c:'and w11, w9, #0xff',
0x2bc630:'orr w10, w12, w11',0x2bc644:'str w10, [x9, #0x400]'})
print('PASS HFI/log flags 3, H+1568 and H+228; 4000 log encodes base | 3')
check(a,{0x26a1d8:'bl #0x279358',0x279380:'mov x24, #0',0x279414:'ldr w12, [x8, #8]',
0x279448:'tbz w12, #4, #0x279458',0x279450:'bl #0x2aaff0',0x27945c:'bl #0x2aadf8',
0x2aaecc:'ldr x19, [x9, #0x70]',0x2aaef0:'blr x19',0x2676f8:'ldr x20, [x26, #0xe0]',
0x26772c:'blr x20',0x26775c:'ldr x19, [x26, #0xc0]',0x2677a4:'str x0, [x21, #8]',
0x2677bc:'str wzr, [x21, #0x38]',0x27946c:'lsr w2, w26, #0xc',0x279488:'cbnz x24, #0x279534',
0x27948c:'mov w4, #1',0x279494:'bl #0x2ab318',0x2ab49c:'blr x8',0x2ab4a0:'mov x24, x0',
0x2ab4f0:'cmp w22, w8, lsr #12',0x2ab4f4:'b.hs #0x2ab500',0x2ab4f8:'orr w8, w11, #1',
0x2ab514:'ldr x19, [x9, #0x98]',0x2ab520:'mov x2, x24',0x2ab52c:'blr x19',
0x268018:'ldr x19, [x23, #0x90]',0x268084:'tbz w8, #0, #0x2680d8'})
imports={i.address-a.OPTIONAL_HEADER.ImageBase:i.name.decode() for lib in a.DIRECTORY_ENTRY_IMPORT for i in lib.imports if i.name}
print('PASS if H+228=26a170 and QCSMMU vtable: flags 3 -> dynamic +70 -> +98 -> v1 +90, import',imports[0x14a368])
check(b,{0x1636c:'mov w1, #1',0x16374:'bl #0x8c18',0x16d00:'mov w1, #0',0x16d08:'bl #0x8c18',
0x8c24:'uxtb w8, w1',0x8c28:'strb w8, [sp, #0x10]',0x8e4c:'tbz w8, #1, #0x8f24',
0x8e68:'bl #0x1b280',0x8f38:'b.eq #0x9020',0x8f58:'bl #0x12d50',0x8f5c:'ldrb w8, [sp, #0x10]',
0x8f68:'b.ne #0x9020',0x8f88:'bl #0x12da8',0x8fa8:'bl #0x12e00',0x8fd4:'tbz w8, #0, #0x9020',
0x8ff4:'bl #0x12e00',0x901c:'b #0x8fd0',0x12d90:'mov w2, #0x618',0x12de8:'mov w2, #0x7f0',
0x12e3c:'mov w2, #0x7f4',0x1b3e4:'b.eq #0x1b848',0x1b3f8:'bl #0x12d50',0x1b40c:'bl #0x12da8',
0x1b41c:'bl #0x1ae30',0x1ae98:'bl #0x12e00',0x1af28:'tbnz w8, #0, #0x1af38',0x1af48:'bl #0x12e00'})
print('PASS common enabled direct path W1=1 skips TLBSYNC wait, W1=0 polls bit 0; alternate path 1b280 has its own poll')
print('No runtime bank, active branch, ICACHE choice or DMA success inferred')

