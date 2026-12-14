import capstone
import struct

with open(r"C:\elish-pc\work\releases\gpu-p2e-stable\qcdxkm8250.sys", "rb") as f:
    data = f.read()

# Let's search directly in PAGE section raw bytes: 0x1ca000 to 0x1ca000 + 0xf7800
page_raw = data[0x1ca000 : 0x1ca000 + 0xf7800]
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)

count = 0
for insn in md.disasm(page_raw, 0x25e000):
    count += 1
    if insn.address == 0x263620:
        print("Found 0x263620:", insn.mnemonic, insn.op_str)
    if insn.mnemonic == 'orr' and ('#4' in insn.op_str or '#0x80' in insn.op_str):
        print(f"0x{insn.address:x}: {insn.bytes.hex()} {insn.mnemonic} {insn.op_str}")

print(f"Disassembled {count} instructions in PAGE")
