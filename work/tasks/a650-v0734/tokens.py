from trace import b,p,struct,re
for a in (0x1ede30,0x233da8):
    print(hex(a),b[a:a+16], [hex(m.start()) for m in re.finditer(re.escape(struct.pack("<Q",p.OPTIONAL_HEADER.ImageBase+a)),b)])
print(b[0x233d88:0x233db0])
from trace import pages,cs
for a in range(0x1d0000,0x230000,4):
    r=pages(b,a)
    if r and r[0]==0x16d000:
        for i in cs.disasm(b[a+4:a+36],a+4):
            if re.search(r'#0xd[789abc][0-9a-f]',i.op_str) and f'x{r[1]},' in i.op_str: print(hex(a),hex(i.address),i.mnemonic,i.op_str)
for a in range(0x16dd80,0x16de08,8):print(hex(a),hex(struct.unpack_from("<Q",b,a)[0]-p.OPTIONAL_HEADER.ImageBase))
