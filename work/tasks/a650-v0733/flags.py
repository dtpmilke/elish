from trace import b,cs,p,struct,sys
import re
cs.skipdata=True
for a in [0x12e580]+[int(x,16) for x in sys.argv[1:]]:
    print(hex(a),"ptr",[hex(i.start()) for i in re.finditer(re.escape(struct.pack("<Q",p.OPTIONAL_HEADER.ImageBase+a)),b)])
for i in cs.disasm(b[0x12c000:0x133250],0x12c000):
    if (i.mnemonic.startswith("st") and ("#0x80]" in i.op_str or "#0x18]" in i.op_str and i.op_str.startswith("w"))) or "#0x580" in i.op_str or i.mnemonic=="ldrh":print(hex(i.address),i.mnemonic,i.op_str)
for i in cs.disasm(b[0x100000:0x109000],0x100000):
    if i.mnemonic.startswith("st") and ("#0x80]" in i.op_str or "#0x7c]" in i.op_str):print(hex(i.address),i.mnemonic,i.op_str)
for i in cs.disasm(b[0x1000:0x15a000],0x1000):
    if ("#0x54" in i.op_str and "sp" not in i.op_str and i.mnemonic in ("str","add","ldr")):print(hex(i.address),i.mnemonic,i.op_str)

for s in p.sections:
    if not s.Characteristics&0x20000000 or s.VirtualAddress<0x15a000:continue
    for i in cs.disasm(b[s.VirtualAddress:s.VirtualAddress+s.Misc_VirtualSize],s.VirtualAddress):
        if re.search(r'#0x54\b',i.op_str) and "sp" not in i.op_str and i.mnemonic in ("str","add","ldr"):print(hex(i.address),i.mnemonic,i.op_str)
