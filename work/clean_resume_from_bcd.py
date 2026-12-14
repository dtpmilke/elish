import struct
import shutil

def remove_resume_object(src_path, dst_path):
    with open(src_path, 'rb') as f:
        data = bytearray(f.read())

    assert data[:4] == b'regf', "Not regf"

    # Find root cell offset
    root_off = struct.unpack_from('<I', data, 0x24)[0]

    def get_cell(offset):
        pos = 0x1000 + offset
        size = struct.unpack_from('<i', data, pos)[0]
        cell_size = -size if size < 0 else size
        return pos, cell_size

    # Let's inspect Elements node at 0x1138
    pos_elem, size_elem = get_cell(0x1138)
    cell_elem = data[pos_elem+4 : pos_elem+size_elem]
    sig_elem = cell_elem[:2]
    assert sig_elem == b'nk'

    # Check num_subkeys at 0x14 in nk
    num_subkeys = struct.unpack_from('<I', cell_elem, 0x14)[0]
    subkeys_off = struct.unpack_from('<I', cell_elem, 0x1c)[0]
    print(f"Elements: num_subkeys={num_subkeys}, subkeys_off=0x{subkeys_off:x}")

    # Subkeys cell
    pos_sk, size_sk = get_cell(subkeys_off)
    sk_cell = data[pos_sk+4 : pos_sk+size_sk]
    sk_sig = sk_cell[:2]
    sk_count = struct.unpack_from('<H', sk_cell, 2)[0]
    print(f"Subkey list: sig={sk_sig}, count={sk_count}")

    # Find index of 23000006
    target_idx = None
    for i in range(sk_count):
        child_off, child_hash = struct.unpack_from('<II', sk_cell, 4 + i*8)
        pos_child, size_child = get_cell(child_off)
        child_cell = data[pos_child+4 : pos_child+size_child]
        name_len = struct.unpack_from('<H', child_cell, 0x48)[0]
        name = child_cell[0x4c : 0x4c + name_len].decode('latin1', 'ignore')
        print(f"  [{i}] name={name} off=0x{child_off:x}")
        if name == '23000006':
            target_idx = i

    assert target_idx is not None, "23000006 not found!"
    print(f"Removing entry at index {target_idx} (23000006)...")

    # In nk: decrement num_subkeys
    struct.pack_into('<I', data, pos_elem + 4 + 0x14, num_subkeys - 1)

    # In lf/lh list: decrement count
    struct.pack_into('<H', data, pos_sk + 4 + 2, sk_count - 1)

    # Shift subsequent elements back by 8 bytes
    for i in range(target_idx + 1, sk_count):
        src_pos = pos_sk + 4 + 4 + i * 8
        dst_pos = pos_sk + 4 + 4 + (i - 1) * 8
        data[dst_pos : dst_pos + 8] = data[src_pos : src_pos + 8]

    # Zero out last 8 bytes
    last_pos = pos_sk + 4 + 4 + (sk_count - 1) * 8
    data[last_pos : last_pos + 8] = b'\x00' * 8

    # Recalculate regf header checksum (xor of first 0x1fc bytes in 4-byte uints)
    checksum = 0
    for i in range(0, 0x1fc, 4):
        val = struct.unpack_from('<I', data, i)[0]
        checksum ^= val
    struct.pack_into('<I', data, 0x1fc, checksum)
    print(f"Updated header checksum: 0x{checksum:08x}")

    with open(dst_path, 'wb') as f:
        f.write(data)
    print(f"Successfully saved cleaned BCD to {dst_path}")

remove_resume_object(r"C:\elish-pc\work\BCD_pulled", r"C:\elish-pc\work\BCD_clean")
