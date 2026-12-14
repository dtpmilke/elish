import capstone
import struct

with open(r"C:\elish-pc\work\releases\gpu-p2e-stable\qcdxkm8250.sys", "rb") as f:
    data = f.read()

# PE sections
pe_offset = struct.unpack_from("<I", data, 0x3c)[0]
num_sections = struct.unpack_from("<H", data, pe_offset + 6)[0]
opt_hdr_size = struct.unpack_from("<H", data, pe_offset + 0x14)[0]
sec_hdr_start = pe_offset + 0x18 + opt_hdr_size

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)

for i in range(num_sections):
    s_base = sec_hdr_start + i * 40
    name = data[s_base:s_base+8].rstrip(b"\x00").decode("latin1")
    vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", data, s_base + 8)
    if name not in [".text", "PAGE"]:
        continue
    sec_data = data[raw_ptr:raw_ptr+raw_size]
    print(f"Scanning section {name} (RVA 0x{vaddr:x}, size 0x{raw_size:x})...")
    
    # disassemble and look for 'orr ..., #4' or 'orr ..., #0x80' or similar bit manipulation on flags
    for insn in md.disasm(sec_data, vaddr):
        # Look for orr with immediate 4
        if insn.mnemonic == 'orr' and '#4' in insn.op_str and not '#40' in insn.op_str:
            print(f"  [0x{insn.address:x}] (file 0x{raw_ptr + (insn.address - vaddr):x}): {insn.mnemonic} {insn.op_str}")
        elif insn.mnemonic == 'orr' and '#0x80' in insn.op_str:
            print(f"  [0x{insn.address:x}] (file 0x{raw_ptr + (insn.address - vaddr):x}): {insn.mnemonic} {insn.op_str}")
