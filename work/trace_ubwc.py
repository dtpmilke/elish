import sys
import struct

with open(r"C:\elish-pc\work\SYSTEM", "rb") as f:
    data = f.read()

idx = 0
while True:
    idx = data.find(b"UBWCEnable", idx)
    if idx == -1:
        break
    print(f"Found 'UBWCEnable' at file offset 0x{idx:X}")
    # A vk cell usually begins before the name
    # Let's inspect bytes around idx
    start = max(0, idx - 0x20)
    end = min(len(data), idx + 0x40)
    print("  Bytes:", data[start:end].hex())
    
    # Check if this is a vk cell
    # vk record format:
    # 0x00: 'vk' (2 bytes)
    # 0x02: name length (uint16)
    # 0x04: data length (uint32)
    # 0x08: data offset (uint32)
    # 0x0c: data type (uint32)
    # 0x10: flags (uint16)
    # 0x12: spare (uint16)
    # 0x14: name
    for back in range(0x14, 0x30):
        vk_pos = idx - back
        if vk_pos >= 4 and data[vk_pos:vk_pos+2] == b'vk':
            # vk cell found
            cell_size = struct.unpack_from('<i', data, vk_pos - 4)[0]
            name_len, data_len = struct.unpack_from('<HI', data, vk_pos + 2)
            data_off, val_type = struct.unpack_from('<II', data, vk_pos + 8)
            print(f"  Valid vk record at 0x{vk_pos:X}!")
            print(f"    NameLen: {name_len}, DataLen: {data_len}, DataOff: 0x{data_off:X}, ValType: {val_type}")
            # If data_len has high bit set, data is stored in data_off
            if data_len & 0x80000000:
                real_len = data_len & 0x7fffffff
                val_bytes = data[vk_pos+8 : vk_pos+8+real_len]
                print(f"    Inline Data: {val_bytes.hex()}")
                if val_type == 4:
                    val_int = struct.unpack('<I', val_bytes[:4])[0]
                    print(f"    DWORD Value: {val_int}")
            else:
                data_pos = 0x1000 + data_off
                val_bytes = data[data_pos+4 : data_pos+4+data_len]
                print(f"    Cell Data: {val_bytes.hex()}")
                if val_type == 4:
                    val_int = struct.unpack('<I', val_bytes[:4])[0]
                    print(f"    DWORD Value: {val_int}")
                    
            # Let's find who references this vk record
            # vk cell offset relative to 0x1000
            vk_cell_off = (vk_pos - 4) - 0x1000
            print(f"  vk_cell_off: 0x{vk_cell_off:X}")
            ref_idx = 0
            packed_off = struct.pack('<I', vk_cell_off)
            while True:
                ref_idx = data.find(packed_off, ref_idx)
                if ref_idx == -1:
                    break
                print(f"  Referenced in value list at file offset 0x{ref_idx:X}")
                # Value list cell is at ref_idx
                # Let's see who references the value list
                vlist_cell_off = ref_idx - 0x1000
                vlist_packed = struct.pack('<I', vlist_cell_off)
                nk_ref = 0
                while True:
                    nk_ref = data.find(vlist_packed, nk_ref)
                    if nk_ref == -1:
                        break
                    # An nk cell has values_off at 0x28 (or cell_pos + 0x2c)
                    # Let's check if there is 'nk' at nk_ref - 0x28
                    nk_candidate = nk_ref - 0x28
                    if data[nk_candidate:nk_candidate+2] == b'nk':
                        name_len = struct.unpack_from('<H', data, nk_candidate + 0x48)[0]
                        nk_name = data[nk_candidate+0x4c : nk_candidate+0x4c+name_len].decode('latin1', 'ignore')
                        print(f"    --> Found in NK Key: '{nk_name}' at 0x{nk_candidate:X}!")
                    nk_ref += 4
                ref_idx += 4
                
    idx += 10
