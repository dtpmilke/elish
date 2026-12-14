from trace import b,cs,h
cs.skipdata=True
print(h)
for i in cs.disasm(b[0x100000:0x109600],0x100000):
    if 'sp' not in i.op_str and any(s in i.op_str for s in ('#0x58]',', #0x58','#0x98]','#0x1079c0')):print(hex(i.address),i.mnemonic,i.op_str)
from trace import p,struct,pages
for s in p.sections:
    if not s.Characteristics&0x20000000:continue
    for a in range(s.VirtualAddress,s.VirtualAddress+s.Misc_VirtualSize-3,4):
        r=pages(b,a)
        if not r or r[0] not in (0x1ce000,0x107000):continue
        for i in cs.disasm(b[a+4:a+44],a+4):
            if not i.id: break
            base=f'x{r[1]}'
            if base in i.op_str and any('#'+hex(x) in i.op_str for x in ([0x930,0x8a0,0x7b0] if r[0]==0x1ce000 else [0x9c0])):
                print('xref',hex(a),hex(i.address),i.mnemonic,i.op_str)
            if i.op_str.startswith(base+',') and not i.mnemonic.startswith('st'):break
