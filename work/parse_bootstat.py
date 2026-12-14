import struct

with open(r"C:\elish-pc\work\BOOTSTAT_after_boot.DAT", 'rb') as f:
    data = f.read()

print(f"BOOTSTAT.DAT size: {len(data)}")
print("First 128 bytes hex:")
print(data[:128].hex())

# BOOTSTAT format:
# Header: 4 bytes sig 'BOOT' or similar, version, etc.
sig = data[:4]
print(f"Signature: {sig}")
# Search for non-zero structures or strings
for i in range(0, min(len(data), 4096), 16):
    chunk = data[i:i+16]
    if any(b != 0 for b in chunk):
        print(f"  0x{i:04x}: {chunk.hex()} | {chunk}")
