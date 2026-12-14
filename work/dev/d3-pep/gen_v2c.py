# v2c = v2b-min + Lucid blob: TEST_CTL_U 0x2->0, TEST_CTL_U1 0x20->0, USER_CTL_U1 0xd0->0 (как живой disp_cc_pll0 от XBL, kd 2026-11-05 16:12)
import struct, sys, pefile
src, dst = 'qcpep8250.v2b-min.unsigned.sys', 'qcpep8250.v2c.unsigned.sys'
pe = pefile.PE(src)
edits = [(0x1716a4, 0x2, 0), (0x1716a8, 0x20, 0), (0x1716b8, 0xd0, 0)]
d = bytearray(open(src, 'rb').read())
for rva, old, new in edits:
    off = pe.get_offset_from_rva(rva); cur = struct.unpack_from('<I', d, off)[0]
    assert cur == old, (hex(rva), hex(cur)); struct.pack_into('<I', d, off, new); print(hex(rva), hex(off), hex(old), '->', hex(new))
pe2 = pefile.PE(data=bytes(d)); cs = pe2.generate_checksum(); struct.pack_into('<I', d, pe2.OPTIONAL_HEADER.get_file_offset() + 0x40, cs)
open(dst, 'wb').write(d); print('checksum', hex(cs))
