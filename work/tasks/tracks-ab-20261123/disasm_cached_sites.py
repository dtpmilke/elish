import capstone

with open(r"C:\elish-pc\work\releases\gpu-p2e-stable\qcdxkm8250.sys", "rb") as f:
    data = f.read()

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)

sites = [0x26400c, 0x267358, 0x2696bc, 0x28bd18, 0x29e79c, 0x29e81c]

for target_rva in sites:
    # PAGE section: raw_ptr = 0x1ca000, vaddr = 0x25e000
    foff = 0x1ca000 + (target_rva - 0x25e000)
    chunk = data[foff - 32 : foff + 48]
    print(f"\n================ Target RVA 0x{target_rva:x} (file 0x{foff:x}) ================")
    for insn in md.disasm(chunk, target_rva - 32):
        prefix = "==>" if insn.address == target_rva else "   "
        print(f"{prefix} 0x{insn.address:x}: {insn.bytes.hex()}  {insn.mnemonic} {insn.op_str}")
