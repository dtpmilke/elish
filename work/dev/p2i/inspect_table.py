import pefile, struct

pe = pefile.PE(r"C:\elish-pc\work\releases\gpu-p2e-stable\qcdxkm8250-s4a-p2e.unsigned.sys")
data = pe.get_memory_mapped_image()

start = 0x25baa0
for i in range(start, start + 0x100, 16):
    chunk = data[i:i+16]
    u = struct.unpack("<4I", chunk)
    hex_u = [hex(x) for x in u]
    print(f"{hex(i)}: {chunk.hex()} | {hex_u}")
