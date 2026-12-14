import struct

with open(r"C:\elish-pc\work\SYSTEM", "rb") as f:
    data = f.read()

# Find the parent of 0003: {4d36e968-e325-11ce-bfc1-08002be10318}
# Let's inspect subkeys of that class key
parent_pos = 0x1000 + 0x24C60 # let's find the class key cell
# Or search for b'{4d36e968-e325-11ce-bfc1-08002be10318}'
idx = data.find(b'{4d36e968-e325-11ce-bfc1-08002be10318}')
print("Found class GUID at:", hex(idx))
# Find nk record for this key
for back in range(0x40, 0x60):
    cand = idx - back
    if data[cand:cand+2] == b'nk':
        print(f"Class nk at 0x{cand:X}")
        # parse subkeys
        n_sub = struct.unpack_from('<I', data, cand + 0x14 + 4)[0]
        sub_off = struct.unpack_from('<I', data, cand + 0x18 + 4)[0]
        print(f"Num subkeys: {n_sub}, subkeys_off: 0x{sub_off:X}")
        # Parse subkeys list
        spos = 0x1000 + sub_off
        sig = data[spos+4:spos+6]
        print("Sig:", sig)
        cnt = struct.unpack_from('<H', data, spos+6)[0]
        for i in range(cnt):
            sk_off = struct.unpack_from('<I', data, spos + 8 + i*8)[0] if sig in (b'lf', b'lh') else struct.unpack_from('<I', data, spos + 8 + i*4)[0]
            sk_pos = 0x1000 + sk_off
            nl = struct.unpack_from('<H', data, sk_pos + 6 + 0x44)[0]
            sname = data[sk_pos + 6 + 0x48 : sk_pos + 6 + 0x48 + nl].decode('latin1', 'ignore')
            print(f"  Subkey: '{sname}' at 0x{sk_pos:X}")
