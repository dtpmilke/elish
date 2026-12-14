import struct

with open(r"C:\elish-pc\work\SYSTEM", "rb") as f:
    data = f.read()

idx = 0xF73FF
print(data[idx-0x60 : idx+0x100])
# Let's search for '0' as child key of REV_0D1E
for back in range(0x10, 0x100):
    cand = idx - back
    if data[cand:cand+2] == b'nk':
        print(f"NK at 0x{cand:X}")
        nlen = struct.unpack_from('<H', data, cand+0x48+4)[0]
        kname = data[cand+0x4c+4 : cand+0x4c+4+nlen].decode('latin1', 'ignore')
        print(f"Key name: '{kname}'")
