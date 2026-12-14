from trace import p,b,struct,cs
for s in p.sections:
    if not s.Characteristics&0x20000000:continue
    for a in range(s.VirtualAddress,s.VirtualAddress+s.Misc_VirtualSize-3,4):
        w=struct.unpack_from("<I",b,a)[0]
        if (w&0xffc00000)==0x91000000 and (w>>10)&4095==0x54 or (w&0xffc00000)==0xb9000000 and ((w>>10)&4095)==21 and (w>>5)&31!=31:
            for i in cs.disasm(b[a:a+4],a):print(hex(a),i.mnemonic,i.op_str)
