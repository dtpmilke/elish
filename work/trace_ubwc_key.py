import struct

with open(r"C:\elish-pc\work\SYSTEM", "rb") as f:
    data = f.read()

# Value list is at file offset 0xC97424 (cell header at 0xC97420 or 0xC97424)
# Let's inspect bytes around 0xC97420
print("Bytes at 0xC97410..0xC97440:")
print(data[0xC97410:0xC97450].hex())

# Let's find all nk records in the entire hive and see which one has values_off pointing to this list!
target_offsets = [0xC97424 - 0x1000, 0xC97428 - 0x1000, 0xC97420 - 0x1000]

# Scan all cells for 'nk'
pos = 0x1000
while pos < len(data):
    size = struct.unpack_from('<i', data, pos)[0]
    if size == 0:
        pos += 4096
        continue
    cell_len = -size if size < 0 else size
    cell_data = data[pos+4 : pos+cell_len]
    if len(cell_data) >= 0x50 and cell_data[:2] == b'nk':
        num_vals = struct.unpack_from('<I', cell_data, 0x24)[0]
        vals_off = struct.unpack_from('<I', cell_data, 0x28)[0]
        if vals_off in target_offsets:
            name_len = struct.unpack_from('<H', cell_data, 0x48)[0]
            name = cell_data[0x4c : 0x4c + name_len].decode('latin1', 'ignore')
            parent_off = struct.unpack_from('<I', cell_data, 0x10)[0]
            print(f"MATCH! Key name='{name}', vals_off=0x{vals_off:X}, parent_off=0x{parent_off:X}, file_pos=0x{pos:X}")
            
            # Trace parent chain
            curr_parent = parent_off
            path = [name]
            while curr_parent != 0 and curr_parent != 0xffffffff:
                p_pos = 0x1000 + curr_parent
                p_cell = data[p_pos+4 : p_pos + 0x100]
                if p_cell[:2] == b'nk':
                    p_name_len = struct.unpack_from('<H', p_cell, 0x48)[0]
                    p_name = p_cell[0x4c : 0x4c + p_name_len].decode('latin1', 'ignore')
                    path.append(p_name)
                    curr_parent = struct.unpack_from('<I', p_cell, 0x10)[0]
                else:
                    break
            print("Full Path:", " \\ ".join(reversed(path)))
    pos += cell_len
