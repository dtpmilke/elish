from trace import b,cs,h,p
print(h)
cs.skipdata=True
for i in cs.disasm(b[0x108000:0x115000],0x108000):
    if (i.mnemonic=="bl" and i.op_str in ("#0x112a60","#0x1128b0")) or (i.mnemonic=="ldrb" and i.op_str.endswith(", #8]")) or "0xd30" in i.op_str or "#0x10108" in i.op_str:print(hex(i.address),i.mnemonic,i.op_str)

import struct
for s in p.sections:
    if not s.Characteristics&0x20000000:continue
    for a in range(s.VirtualAddress,s.VirtualAddress+s.Misc_VirtualSize-3,4):
        w=struct.unpack_from("<I",b,a)[0]
        if w>>26 in (5,37) and (w<<2) & 0xffffffc in ((0x112a60-a)&0xffffffc,(0x1128b0-a)&0xffffffc):
            print("direct",hex(a),hex((a+(w<<2))&0xffffffc))

