import struct

with open(r"C:\elish-pc\work\SYSTEM", "rb") as f:
    data = f.read()

# NK at 0x250F8
nk_cand = 0x250F8
parent_off = struct.unpack_from('<I', data, nk_cand + 0x10 + 4)[0]

curr = parent_off
path = ['0003']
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

print("Full path to 0003:", " \\ ".join(reversed(path)))
