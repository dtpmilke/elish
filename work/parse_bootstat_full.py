import struct

with open(r"C:\elish-pc\work\BOOTSTAT.DAT", 'rb') as f:
    data = f.read()

print("BOOTSTAT length:", len(data))
# Unpack DWORDs in first 128 bytes
for i in range(0, 128, 4):
    val = struct.unpack_from('<I', data, i)[0]
    print(f"offset 0x{i:02x}: 0x{val:08x} ({val})")
