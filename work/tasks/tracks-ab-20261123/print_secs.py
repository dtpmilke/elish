import struct

with open(r"C:\elish-pc\work\releases\gpu-p2e-stable\qcdxkm8250.sys", "rb") as f:
    data = f.read()

pe_offset = struct.unpack_from("<I", data, 0x3c)[0]
num_sections = struct.unpack_from("<H", data, pe_offset + 6)[0]
opt_hdr_size = struct.unpack_from("<H", data, pe_offset + 0x14)[0]
sec_hdr_start = pe_offset + 0x18 + opt_hdr_size

for i in range(num_sections):
    s_base = sec_hdr_start + i * 40
    name = data[s_base:s_base+8].rstrip(b"\x00").decode("latin1")
    vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", data, s_base + 8)
    print(f"Sec {i}: {name:8s} RVA: 0x{vaddr:08x}-0x{vaddr+vsize:08x} (raw: 0x{raw_ptr:08x}, size 0x{raw_size:08x})")
