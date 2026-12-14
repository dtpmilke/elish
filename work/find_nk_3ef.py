import struct

with open(r"C:\elish-pc\work\SYSTEM", "rb") as f:
    data = f.read()

for p in range(0x3EF000, 0x3EF200):
    if data[p:p+2] == b'nk':
        print(f"Found nk at 0x{p:X}")
        cell_data = data[p:p+0x100]
        nl = struct.unpack_from('<H', cell_data, 0x48)[0]
        name = cell_data[0x4c : 0x4c + nl].decode('latin1', 'ignore')
        poff = struct.unpack_from('<I', cell_data, 0x10)[0]
        curr = poff
        path = [name]
        while curr != 0 and curr != 0xffffffff:
            pp = 0x1000 + curr
            pcell = data[pp+4 : pp+0x100]
            if pcell[:2] == b'nk':
                pl = struct.unpack_from('<H', pcell, 0x48)[0]
                pn = pcell[0x4c : 0x4c + pl].decode('latin1', 'ignore')
                path.append(pn)
                curr = struct.unpack_from('<I', pcell, 0x10)[0]
            else: break
        print("DEVICE PATH:", " \\ ".join(reversed(path)))
