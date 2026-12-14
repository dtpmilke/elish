import struct

with open(r"C:\elish-pc\work\SYSTEM", "rb") as f:
    data = f.read()

# NK at 0x250F8
nk_pos = 0x250F8
# cell starts at nk_pos
cell_data = data[nk_pos+4 : nk_pos+0x100]
num_vals = struct.unpack_from('<I', cell_data, 0x24)[0]
vals_off = struct.unpack_from('<I', cell_data, 0x28)[0]
print(f"Key 0003 has {num_vals} values at offset 0x{vals_off:X}")

vlist_pos = 0x1000 + vals_off
for i in range(num_vals):
    vo = struct.unpack_from('<I', data, vlist_pos + 4 + i*4)[0]
    vpos = 0x1000 + vo
    if data[vpos+4:vpos+6] == b'vk':
        nlen, dlen = struct.unpack_from('<HI', data, vpos+6)
        doff, vtype = struct.unpack_from('<II', data, vpos+12)
        vname = data[vpos+0x18 : vpos+0x18+nlen].decode('latin1', 'ignore') if nlen > 0 else '(default)'
        
        # Data
        if dlen & 0x80000000:
            rlen = dlen & 0x7fffffff
            vbytes = data[vpos+12 : vpos+12+rlen]
        else:
            dpos = 0x1000 + doff
            vbytes = data[dpos+4 : dpos+4+dlen]
            
        val_display = ""
        if vtype in (1, 2):
            try: val_display = vbytes.decode('utf-16le').strip('\x00')
            except: val_display = vbytes.decode('latin1', 'ignore')
        elif vtype == 4:
            val_display = str(struct.unpack('<I', vbytes[:4])[0]) if len(vbytes) >= 4 else vbytes.hex()
        else:
            val_display = vbytes.hex()
            
        print(f"  {vname} (Type={vtype}) = {val_display}")
