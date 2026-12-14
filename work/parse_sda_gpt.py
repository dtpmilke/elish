import struct
import uuid

with open(r"C:\elish-pc\work\sda_gpt.bin", 'rb') as f:
    data = f.read()

# Sector size 4096 (UFS)
sec = 4096
hdr = data[sec : sec+92]
sig = hdr[:8]
print("GPT Signature:", sig)
part_lba, num_parts, part_size = struct.unpack_from('<QII', hdr, 72)
print(f"part_lba={part_lba}, num_parts={num_parts}, part_size={part_size}")

parts_data = data[part_lba*sec :]
for i in range(num_parts):
    entry = parts_data[i*part_size : (i+1)*part_size]
    if len(entry) < 128:
        break
    type_guid = entry[:16]
    part_guid = entry[16:32]
    if type_guid == b'\x00'*16:
        continue
    name = entry[56:128].decode('utf-16le').replace('\x00', '')
    
    # Format GUID like Windows/EFI
    # Little-endian for first 3 parts
    p1, p2, p3 = struct.unpack_from('<IHH', part_guid, 0)
    p4 = part_guid[8:16]
    guid_str = f"{{{p1:08x}-{p2:04x}-{p3:04x}-{p4[:2].hex()}-{p4[2:].hex()}}}"
    
    # Raw hex
    raw_hex = part_guid.hex()
    print(f"Part {i+1}: '{name}' -> GUID: {guid_str} (raw hex: {raw_hex})")
