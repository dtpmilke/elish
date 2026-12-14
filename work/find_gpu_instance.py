import struct

with open(r"C:\elish-pc\work\SYSTEM", "rb") as f:
    data = f.read()

# Let's search for "REV_0D1E\\0"
idx = data.find(b"REV_0D1E\\0")
print("Found REV_0D1E\\0 at 0x%X" % idx)

# Find nk
for back in range(0x40, 0x80):
    cand = idx - back
    if data[cand:cand+2] == b'nk':
        print(f"NK at 0x{cand:X}")
        num_vals = struct.unpack_from('<I', data, cand + 0x24 + 4)[0]
        vlist_off = struct.unpack_from('<I', data, cand + 0x28 + 4)[0]
        print(f"Num vals: {num_vals}, vlist_off: 0x{vlist_off:X}")
        vl_pos = 0x1000 + vlist_off
        for i in range(num_vals):
            vo = struct.unpack_from('<I', data, vl_pos + 4 + i*4)[0]
            vp = 0x1000 + vo
            if data[vp+4:vp+6] == b'vk':
                nl, dl = struct.unpack_from('<HI', data, vp+6)
                do, vt = struct.unpack_from('<II', data, vp+12)
                vn = data[vp+0x18 : vp+0x18+nl].decode('latin1', 'ignore') if nl > 0 else ''
                if dl & 0x80000000:
                    b = data[vp+12:vp+12+(dl&0x7fffffff)]
                else:
                    b = data[0x1000+do+4 : 0x1000+do+4+dl]
                if vt in (1, 2):
                    vdisp = b.decode('utf-16le', 'ignore').strip('\x00')
                elif vt == 4:
                    vdisp = str(struct.unpack('<I', b[:4])[0]) if len(b) >= 4 else b.hex()
                else:
                    vdisp = b.hex()
                print(f"  {vn} = {vdisp}")
