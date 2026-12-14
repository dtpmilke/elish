"""Read-only decode of the first FWT3 HFI timeout; format as in FWT2."""
import hashlib
import pathlib
import struct

root = pathlib.Path(__file__).resolve().parents[2] / 'runs'
prefix = 'fwt3c-20261118-'
blobs = {}
for name in ['H', 'hfi-q118', 'hfi-qdata', 'gmu-log']:
    data = (root / (prefix + name + '.bin')).read_bytes()
    blobs[name] = data
    print(name, 'bytes=', len(data), 'sha256=', hashlib.sha256(data).hexdigest())
u32 = lambda data, offset: struct.unpack_from('<I', data, offset)[0]
for offset in [0x196c, 0x1970, 0x15c8, 0x1a30, 0x1a34, 0x1a38]:
    print('H', hex(offset), hex(u32(blobs['H'], offset)))
q = blobs['hfi-qdata']
for n in range(3):
    header = struct.unpack_from('<12I', blobs['hfi-q118'], n * 0x30)
    read, write = header[10:12]
    assert read < 0x400 and write < 0x400
    print('QUEUE', n, 'read=', hex(read), 'write=', hex(write), 'pending_dw=', (write-read) % 0x400)
    if n == 0:
        assert (write-read) % 4 == 0
        for delta in range(0, (write-read) % 0x400, 4):
            index = (read+delta) % 0x400
            words = [u32(q, ((index+j) % 0x400)*4) for j in range(4)]
            print('UNREAD', hex(index), 'seq=', hex(words[0] >> 20), *(f'{w:08x}' for w in words))
print('Q2_nonzero_words', sum(u32(q, o) != 0 for o in range(0x2000, 0x3000, 4)))
g = blobs['gmu-log']
records = [(o//16, *struct.unpack_from('<4I', g, o)) for o in range(0, len(g), 16) if any(g[o:o+16])]
print('GMU_records', len(records))
for row in records[-24:]:
    print('GMU', row[0], *(f'{w:08x}' for w in row[1:]))
