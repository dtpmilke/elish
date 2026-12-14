from trace import a,code
def ptr(off):
    return a.get_qword_at_rva(off)-a.OPTIONAL_HEADER.ImageBase
vt=0x14bfe8
if __name__=='__main__':
    for off in range(0,0xc0,8):
        fn=ptr(vt+off)
        print(hex(off),hex(fn))
        if off not in (0x30,0x38,0x40,0x48,0x60):continue
        for i in code(a,fn,fn+0x500):
            if i.mnemonic=='ret':break
            if i.mnemonic in ('blr','bl','b') and not i.op_str.startswith('#0x109') or i.mnemonic=='ldr' and (', #0x18]' in i.op_str or ', #0x10]' in i.op_str):
                print(f'  {i.address:x} {i.mnemonic} {i.op_str}')

