import struct
import binascii

class RegistryHive:
    def __init__(self, filename):
        with open(filename, 'rb') as f:
            self.data = f.read()
        assert self.data[:4] == b'regf', "Not a valid registry hive"
        self.root_cell_offset = struct.unpack_from('<I', self.data, 0x24)[0]

    def get_cell(self, offset):
        # offsets are relative to 0x1000 (after the 4096-byte regf header)
        pos = 0x1000 + offset
        size = struct.unpack_from('<i', self.data, pos)[0]
        # size is negative for allocated cells
        cell_size = -size if size < 0 else size
        return self.data[pos+4 : pos+cell_size]

    def parse_nk(self, offset):
        cell = self.get_cell(offset)
        sig = cell[:2]
        if sig != b'nk':
            return None
        flags, timestamp, access_bits, parent_off, num_subkeys = struct.unpack_from('<HIQII', cell, 2)
        name_len, class_len = struct.unpack_from('<HH', cell, 0x48)
        name = cell[0x4c : 0x4c + name_len].decode('latin1', 'ignore')
        
        # Subkeys list
        subkeys_off = struct.unpack_from('<I', cell, 0x1c)[0]
        subkeys = []
        if num_subkeys > 0 and subkeys_off != 0xffffffff:
            subkeys = self.parse_subkeys_list(subkeys_off, num_subkeys)

        # Values list
        num_values = struct.unpack_from('<I', cell, 0x24)[0]
        values_off = struct.unpack_from('<I', cell, 0x28)[0]
        values = []
        if num_values > 0 and values_off != 0xffffffff:
            values = self.parse_values_list(values_off, num_values)

        return {'name': name, 'subkeys': subkeys, 'values': values, 'offset': offset}

    def parse_subkeys_list(self, offset, count):
        cell = self.get_cell(offset)
        sig = cell[:2]
        subkeys = []
        if sig in (b'lf', b'lh'):
            num_elements = struct.unpack_from('<H', cell, 2)[0]
            for i in range(num_elements):
                child_off = struct.unpack_from('<I', cell, 4 + i*8)[0]
                subkeys.append(child_off)
        elif sig == b'ri':
            num_elements = struct.unpack_from('<H', cell, 2)[0]
            for i in range(num_elements):
                list_off = struct.unpack_from('<I', cell, 4 + i*4)[0]
                subkeys.extend(self.parse_subkeys_list(list_off, 0))
        elif sig == b'li':
            num_elements = struct.unpack_from('<H', cell, 2)[0]
            for i in range(num_elements):
                child_off = struct.unpack_from('<I', cell, 4 + i*4)[0]
                subkeys.append(child_off)
        return subkeys

    def parse_values_list(self, offset, count):
        cell = self.get_cell(offset)
        values = []
        for i in range(count):
            val_off = struct.unpack_from('<I', cell, i*4)[0]
            val_cell = self.get_cell(val_off)
            if val_cell[:2] == b'vk':
                name_len, data_len = struct.unpack_from('<HI', val_cell, 2)
                data_off, val_type, flags = struct.unpack_from('<IIH', val_cell, 8)
                val_name = val_cell[0x14 : 0x14 + name_len].decode('latin1', 'ignore') if name_len > 0 else '(default)'
                # Data
                if data_len & 0x80000000:
                    real_len = data_len & 0x7fffffff
                    val_data = val_cell[8 : 8 + real_len]
                else:
                    data_cell = self.get_cell(data_off)
                    val_data = data_cell[:data_len]
                values.append({'name': val_name, 'type': val_type, 'data': val_data})
        return values

if __name__ == '__main__':
    hive = RegistryHive(r"C:\elish-pc\work\BCD_pulled")
    root = hive.parse_nk(hive.root_cell_offset)
    print(f"Root: {root['name']}, Subkeys: {len(root['subkeys'])}")

    def walk(nk_offset, path=""):
        node = hive.parse_nk(nk_offset)
        p = f"{path}\\{node['name']}" if path else node['name']
        
        # Check if this node has values
        for v in node['values']:
            d = v['data']
            # Try decode utf16le
            s = ""
            try:
                s = d.decode('utf-16le').strip('\x00')
            except:
                pass
            if len(s) > 0 and all(32 <= ord(c) < 127 for c in s):
                print(f"{p} -> {v['name']} = '{s}'")
            elif len(d) > 0 and len(d) <= 16:
                print(f"{p} -> {v['name']} = (hex) {d.hex()}")
            elif 'Elements' in p:
                elem_id = node['name']
                if elem_id == '23000003': # DefaultObject
                    print(f"{p} [DefaultObject] -> {s or d.hex()}")
                elif elem_id == '24000001': # DisplayOrder
                    print(f"{p} [DisplayOrder] -> len={len(d)} data={d.hex()}")
                elif elem_id == '11000001': # Description
                    print(f"{p} [Description] -> '{s}'")
                elif elem_id == '12000004': # ApplicationPath
                    print(f"{p} [Path] -> '{s}'")

        for sk_off in node['subkeys']:
            walk(sk_off, p)

    walk(hive.root_cell_offset)

