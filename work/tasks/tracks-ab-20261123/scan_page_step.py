import capstone
import struct

with open(r"C:\elish-pc\work\releases\gpu-p2e-stable\qcdxkm8250.sys", "rb") as f:
    data = f.read()

page_raw = data[0x1ca000 : 0x1ca000 + 0xf7800]
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)

matches = []
for off in range(0, len(page_raw) - 4, 4):
    addr = 0x25e000 + off
    insns = list(md.disasm(page_raw[off:off+4], addr))
    if not insns:
        continue
    insn = insns[0]
    # Check for orr with #4 or #0x4 or #0x80
    if insn.mnemonic == 'orr' and any(x in insn.op_str for x in ['#4', '#0x4', '#0x80']):
        matches.append((addr, 0x1ca000 + off, insn.bytes.hex(), f"{insn.mnemonic} {insn.op_str}"))

print(f"Found {len(matches)} matching instructions:")
for addr, foff, bhex, dis in matches:
    print(f"  0x{addr:06x} (file 0x{foff:06x}): {bhex}  {dis}")
