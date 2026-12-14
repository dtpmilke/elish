import pefile, struct, capstone

pe_path = r"C:\elish-pc\data\xe\elish-sensors\pep\qcpep8250.icb3-slpi.signed.sys"
with open(pe_path, "rb") as f:
    data = f.read()

pe = pefile.PE(pe_path)
text_sec = pe.sections[0]
raw_start = text_sec.PointerToRawData
raw_end = raw_start + text_sec.SizeOfRawData
text_bytes = data[raw_start:raw_end]
text_rva = text_sec.VirtualAddress

target_rva = 0x1674a4
target_page = target_rva & ~0xfff
target_off = target_rva & 0xfff

print(f"Target RVA: {hex(target_rva)}, page: {hex(target_page)}, offset: {hex(target_off)}")

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
md.detail = True

# Disassemble and look for adrp targeting target_page
dis = list(md.disasm(text_bytes, text_rva))
print(f"Total instructions in .text: {len(dis)}")

for i in range(len(dis)):
    insn = dis[i]
    if insn.mnemonic == 'adrp':
        # operand 1 is immediate page
        val = insn.operands[1].imm
        if val == target_page:
            print(f"Match at {hex(insn.address)}: {insn.mnemonic} {insn.op_str}")
            # print surrounding 10 instructions
            for j in range(max(0, i-2), min(len(dis), i+15)):
                cur = dis[j]
                print(f"  {hex(cur.address)}: {cur.mnemonic} {cur.op_str}")
            print("-" * 50)
