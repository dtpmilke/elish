from trace import *
p.parse_data_directories(directories=[1])
imports={i.address-p.OPTIONAL_HEADER.ImageBase:i.name for d in p.DIRECTORY_ENTRY_IMPORT for i in d.imports}
for a,n in imports.items():
    if n and (b"Event" in n or b"Wait" in n):print(hex(a),n)
for i in cs.disasm(b[0x112000:0x114400],0x112000):
    if "0x34]" in i.op_str and i.mnemonic.startswith("st"):print(hex(i.address),i.mnemonic,i.op_str)
