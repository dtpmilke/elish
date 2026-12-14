from parse_bcd_hive import RegistryHive
import struct

hive = RegistryHive(r"C:\elish-pc\work\BCD_pulled")

# Elements node cell at 0x1138
cell = hive.get_cell(0x1138)
sig = cell[:2]
flags, timestamp, access_bits, parent_off, num_subkeys = struct.unpack_from('<HIQII', cell, 2)
subkeys_off = struct.unpack_from('<I', cell, 0x1c)[0]
print(f"Elements cell: sig={sig}, num_subkeys={num_subkeys}, subkeys_off=0x{subkeys_off:x}")

sk_cell = hive.get_cell(subkeys_off)
sk_sig = sk_cell[:2]
sk_count = struct.unpack_from('<H', sk_cell, 2)[0]
print(f"Subkeys list: sig={sk_sig}, count={sk_count}")
for i in range(sk_count):
    if sk_sig in (b'lf', b'lh'):
        child_off, child_hash = struct.unpack_from('<II', sk_cell, 4 + i*8)
        child_nk = hive.parse_nk(child_off)
        print(f"  [{i}] child_off=0x{child_off:x}, hash=0x{child_hash:x}, name={child_nk['name']}")
