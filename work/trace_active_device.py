import struct

with open(r"C:\elish-pc\work\SYSTEM", "rb") as f:
    data = f.read()

# vk at 0x24C99C (offset to Driver)
# vk cell offset relative to 0x1000:
vk_off = 0x24C99C - 0x1000
# Search for packed vk_off in value lists
p = struct.pack('<I', vk_off)
idx = data.find(p)
print(f"Value list at 0x{idx:X}")

# Scan for nk pointing to this vlist
vl_off = idx - 0x1000 - 4
print(f"vl_off: 0x{vl_off:X}")
p2 = struct.pack('<I', vl_off)
nks = []
pos = 0x1000
while pos < len(data):
    size = struct.unpack_from('<i', data, pos)[0]
    if size == 0: pos += 4096; continue
    cl = -size if size < 0 else size
    cd = data[pos+4 : pos+cl]
    if len(cd) >= 0x50 and cd[:2] == b'nk':
        voff = struct.unpack_from('<I', cd, 0x28)[0]
        if voff == vl_off or voff == vl_off + 4:
            nl = struct.unpack_from('<H', cd, 0x48)[0]
            name = cd[0x4c : 0x4c + nl].decode('latin1', 'ignore')
            poff = struct.unpack_from('<I', cd, 0x10)[0]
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
            print("ACTIVE DEVICE USING 0003:", " \\ ".join(reversed(path)))
    pos += cl
