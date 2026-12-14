# Disassemble ARM64 around RVA 0x263600 using capstone if available, or print hex
import struct

with open(r"C:\elish-pc\work\releases\gpu-p2e-stable\qcdxkm8250.sys", "rb") as f:
    data = f.read()

# file offset is 0x1CF618 for RVA 0x263618
start = 0x1CF5E0
end = 0x1CF680
chunk = data[start:end]

try:
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    for insn in md.disasm(chunk, 0x2635E0):
        print(f"0x{insn.address:x}: {insn.bytes.hex()}  {insn.mnemonic} {insn.op_str}")
except ImportError:
    print("Capstone not installed, dumping 32-bit hex words:")
    for i in range(0, len(chunk), 4):
        w = struct.unpack_from("<I", chunk, i)[0]
        print(f"0x{0x2635E0 + i:x}: {w:08x}")
