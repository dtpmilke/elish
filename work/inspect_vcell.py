import struct

with open(r"C:\elish-pc\work\SYSTEM", "rb") as f:
    data = f.read()

# Let's read backwards from 0xC973F0 to find the beginning of this value list cell
pos = 0xC973F0
while pos > 0xC97000:
    # A cell starts with a 4-byte size (negative for allocated)
    size = struct.unpack_from('<i', data, pos)[0]
    if size < 0 and -size > 20 and -size < 500:
        # Check if 0xC97400 is inside this cell
        if pos + (-size) >= 0xC97428:
            print(f"Possible cell header at 0x{pos:X}, size={-size}")
            # Cell offset relative to 0x1000
            cell_off = pos - 0x1000
            print(f"Cell offset: 0x{cell_off:X}")
            
            # Read all value offsets in this cell
            val_offsets = []
            for i in range(pos + 4, pos + (-size), 4):
                v_off = struct.unpack_from('<I', data, i)[0]
                if v_off < len(data) - 0x1000:
                    val_offsets.append(v_off)
                    
            print(f"Found {len(val_offsets)} value offsets in cell:")
            for vo in val_offsets:
                vpos = 0x1000 + vo
                if data[vpos+4:vpos+6] == b'vk':
                    nlen = struct.unpack_from('<H', data, vpos+6)[0]
                    vname = data[vpos+0x18 : vpos+0x18+nlen].decode('latin1', 'ignore') if nlen > 0 else '(default)'
                    print(f"  Value: '{vname}' (vk at 0x{vpos:X})")
            
            # Now search for references to cell_off in the hive!
            p = struct.pack('<I', cell_off)
            ref = 0
            while True:
                ref = data.find(p, ref)
                if ref == -1: break
                print(f"  --> Referenced at 0x{ref:X}")
                # check if inside an nk
                for back in range(0x18, 0x38, 4):
                    nk_cand = ref - back
                    if data[nk_cand+4:nk_cand+6] == b'nk':
                        nl = struct.unpack_from('<H', data, nk_cand+0x4c)[0]
                        kname = data[nk_cand+0x50 : nk_cand+0x50+nl].decode('latin1', 'ignore')
                        print(f"    --> NK Key Name: '{kname}' at 0x{nk_cand:X}")
                ref += 4
            break
    pos -= 4
