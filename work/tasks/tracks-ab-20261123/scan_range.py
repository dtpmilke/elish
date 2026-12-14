import capstone

with open(r"C:\elish-pc\work\releases\gpu-p2e-stable\qcdxkm8250.sys", "rb") as f:
    data = f.read()

# file offset 0x1cf000 to 0x1d1000 (RVA 0x263000 to 0x265000)
start_rva = 0x263000
end_rva = 0x265000
start_file = 0x1ca000 + (start_rva - 0x25e000)
end_file = 0x1ca000 + (end_rva - 0x25e000)

chunk = data[start_file:end_file]
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)

print(f"Scanning RVA 0x{start_rva:x} to 0x{end_rva:x} (file 0x{start_file:x} to 0x{end_file:x})...")
for off in range(0, len(chunk) - 4, 4):
    addr = start_rva + off
    insns = list(md.disasm(chunk[off:off+4], addr))
    if not insns:
        continue
    insn = insns[0]
    if insn.mnemonic == 'orr' and any(k in insn.op_str for k in ['#4', '#0x4', '#0x80']):
        foff = start_file + off
        print(f"  0x{addr:06x} (file 0x{foff:06x}): {insn.bytes.hex()}  {insn.mnemonic} {insn.op_str}")
