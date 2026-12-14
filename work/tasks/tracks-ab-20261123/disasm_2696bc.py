import capstone

with open(r"C:\elish-pc\work\releases\gpu-p2e-stable\qcdxkm8250.sys", "rb") as f:
    data = f.read()

# file offset 0x1d5650 to 0x1d5720
start = 0x1D5650
end = 0x1D5720
chunk = data[start:end]

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
for insn in md.disasm(chunk, 0x269650):
    print(f"0x{insn.address:x}: {insn.bytes.hex()}  {insn.mnemonic} {insn.op_str}")
