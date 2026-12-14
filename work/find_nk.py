import struct

with open(r"C:\elish-pc\work\SYSTEM", "rb") as f:
    data = f.read()

# Let's search for packed offset of 0xC9640C or nearby
for off_candidate in range(0xC96400, 0xC96420, 4):
    p = struct.pack('<I', off_candidate)
    idx = 0
    while True:
        idx = data.find(p, idx)
        if idx == -1: break
        # check if near an nk
        for nk_back in range(0x28, 0x34):
            nk_cand = idx - nk_back
            if nk_cand >= 4 and data[nk_cand:nk_cand+2] == b'nk':
                name_len = struct.unpack_from('<H', data, nk_cand + 0x48)[0]
                name = data[nk_cand+0x4c : nk_cand+0x4c+name_len].decode('latin1', 'ignore')
                parent_off = struct.unpack_from('<I', data, nk_cand + 0x10)[0]
                
                # trace parent
                curr = parent_off
                path = [name]
                while curr != 0 and curr != 0xffffffff:
                    p_pos = 0x1000 + curr
                    p_cell = data[p_pos+4 : p_pos + 0x100]
                    if p_cell[:2] == b'nk':
                        plen = struct.unpack_from('<H', p_cell, 0x48)[0]
                        pname = p_cell[0x4c : 0x4c + plen].decode('latin1', 'ignore')
                        path.append(pname)
                        curr = struct.unpack_from('<I', p_cell, 0x10)[0]
                    else:
                        break
                print(f"FOUND KEY: {' \\ '.join(reversed(path))}")
        idx += 4
