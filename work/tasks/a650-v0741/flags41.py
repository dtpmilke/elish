from trace import b,cs,h
print(h)
cs.skipdata=True
for i in cs.disasm(b[0x10b000:0x115000],0x10b000):
    if i.mnemonic in ('strb','ldrb','strh','ldrh') and i.op_str.endswith(', #8]'):
        print(hex(i.address),i.mnemonic,i.op_str)
