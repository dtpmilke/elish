import struct

with open(r"C:\elish-pc\work\SYSTEM", "rb") as f:
    data = f.read()

sk_pos = 0x239D0 # 0002
cell_data = data[sk_pos+4 : sk_pos+0x100]
num_vals = struct.unpack_from('<I', cell_data, 0x24)[0]
vlist_off = struct.unpack_from('<I', cell_data, 0x28)[0]
print(f"Key 0002 has {num_vals} values:")
if num_vals > 0 and vlist_off != 0xffffffff:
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
