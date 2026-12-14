from trace import p,b,struct
base=p.OPTIONAL_HEADER.ImageBase
def dump(start,end):
    for a in range(start,end,8):
        x=struct.unpack_from('<Q',b,a)[0]
        if x: print(hex(a),hex(x-base) if base<=x<base+len(b) else hex(x))
if __name__=='__main__':
    dump(0x1ac040,0x1ac138)
    dump(0x1b5c50,0x1b5ce0)
from trace import pages,cs
for s in p.sections:
    if not s.Characteristics&0x20000000:continue
    for a in range(s.VirtualAddress,s.VirtualAddress+s.Misc_VirtualSize-3,4):
        r=pages(b,a)
        if not r or r[0] not in (0x1ac000,0x1b5000,0x154000):continue
        reg=f'x{r[1]}'
        for i in cs.disasm(b[a+4:a+52],a+4):
            if f'{reg}, #' in i.op_str:
                for val in {0x1ac000:[0xa0,0xa8,0xd8],0x1b5000:[0xc40,0xc58,0xc88],0x154000:[0x618]}[r[0]]:
                    if i.op_str.rstrip(']!').endswith('#'+hex(val)):print('ref',hex(a),hex(i.address),i.mnemonic,i.op_str)
            if i.op_str.startswith(reg+',') and not i.mnemonic.startswith('st'): break
