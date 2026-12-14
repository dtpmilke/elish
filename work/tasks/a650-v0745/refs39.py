from trace import p,b,struct,pages,cs,sys,re
base=p.OPTIONAL_HEADER.ImageBase
def dump(start,end):
    for a in range(start,end,8):
        x=struct.unpack_from('<Q',b,a)[0]
        if x: print(hex(a),hex(x-base) if base<=x<base+len(b) else hex(x))
if __name__=='__main__':
    targets=[int(x,16) for x in sys.argv[1:]]
    for x in targets:
        print(hex(x),[hex(m.start()) for m in re.finditer(re.escape(struct.pack('<Q',base+x)),b)][:20])
    for s in p.sections:
        if not s.Characteristics&0x20000000:continue
        for a in range(s.VirtualAddress,s.VirtualAddress+s.Misc_VirtualSize-3,4):
            r=pages(b,a)
            if not r or r[0] not in {x&~4095 for x in targets}:continue
            reg=f'x{r[1]}'
            for i in cs.disasm(b[a+4:a+64],a+4):
                if f'{reg}, #' in i.op_str:
                    for x in targets:
                        if r[0]==x&~4095 and i.op_str.rstrip(']!').endswith('#'+hex(x%4096)):print(hex(x),hex(a),hex(i.address),i.mnemonic,i.op_str)
                if i.op_str.startswith(reg+',') and not i.mnemonic.startswith('st'):break
