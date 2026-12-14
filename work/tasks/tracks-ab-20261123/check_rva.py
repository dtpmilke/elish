import struct

with open(r"C:\elish-pc\work\releases\gpu-p2e-stable\qcdxkm8250.sys", "rb") as f:
    data = f.read()

# RVA 0x2afb30: file offset = 0x2afb30 - 0x94000 (PAGE section diff)?
# Let's find sections
pe_offset = struct.unpack_from("<I", data, 0x3c)[0]
num_sections = struct.unpack_from("<H", data, pe_offset + 6)[0]
opt_hdr_size = struct.unpack_from("<H", data, pe_offset + 0x14)[0]
sec_hdr_start = pe_offset + 0x18 + opt_hdr_size

def rva_to_file(rva):
    for i in range(num_sections):
        s_base = sec_hdr_start + i * 40
        name = data[s_base:s_base+8].rstrip(b"\x00").decode("latin1")
        vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", data, s_base + 8)
        if vaddr <= rva < vaddr + vsize:
            return raw_ptr + (rva - vaddr), name
    return None, None

fo, sec = rva_to_file(0x2afb30)
print(f"RVA 0x2afb30 -> file 0x{fo:x} in section {sec}")
if fo:
    print("Bytes at 0x2afb30:", data[fo:fo+64].hex())
