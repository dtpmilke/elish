from trace import cs,b
cs.skipdata=True
known={}
for i in cs.disasm(b[0x10b000:0x115000],0x10b000):
    args=i.op_str.split(', ')
    if i.mnemonic in ('str','strb','stur') and args[0] in known and '#4]' in i.op_str:
        print(hex(known[args[0]]),hex(i.address),i.mnemonic,i.op_str)
    if i.mnemonic=='mov' and args[-1]=='#2': known[args[0]]=i.address
    elif args[0] in known and not i.mnemonic.startswith(('st','cmp','tb','cb')): known.pop(args[0])
