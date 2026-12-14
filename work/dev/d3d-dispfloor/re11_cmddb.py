# -*- coding: utf-8 -*-
"""re11: парсер cmd-db из aop_a.img — aux_data BCM (unit/width/vcd)."""
import struct

IMG = open("aop_a.img", "rb").read()
BASE = 0x1e4e0  # из отчётов d3c

MAGIC = bytes([0xdb, 0x30, 0x03, 0x0c])
# поиск magic на всякий случай
idx = IMG.find(MAGIC)
print("magic found at 0x%x (BASE=0x%x)" % (idx, BASE))
base = idx - 4  # magic — второй dword

ver, magic = struct.unpack_from("<II", IMG, base)
print("version=%d magic=%08x" % (ver, magic))

# rsc_hdr[8] начинается с base+8, каждый 16 байт
rsc_off = base + 8
names = {0: "?", 1: "CLK", 2: "BUS", 3: "MEM", 4: "CLK_LITE", 5: "?5"}
for k in range(8):
    slv, hoff, doff, cnt, ver2, _ = struct.unpack_from("<HHHHHH", IMG, rsc_off + 16*k)
    print("rsc[%d]: slv_id=%d hdr_off=0x%x data_off=0x%x cnt=%d ver=%d" % (k, slv, hoff, doff, cnt, ver2))

# entry_header: id[8], priority[2] (2x4B), addr(4), len(2), offset(2) = 24 байта
# BCM aux data: unit, width, vcd, reserved (4x4B = 16)
# записи начинаются от base + header_len... Actually header_offset от КОНЦА cmd_db_header.
# cmd_db_header размер: 4+4+8*16+4+4 = 144 = 0x90
HDR_LEN = 4 + 4 + 8*16 + 4 + 4
print("hdr_len =", HDR_LEN)

for k in range(8):
    slv, hoff, doff, cnt, ver2, _ = struct.unpack_from("<HHHHHH", IMG, rsc_off + 16*k)
    if cnt == 0:
        continue
    print("\n== slv_id=%d entries (cnt=%d) hdr@0x%x data@0x%x ==" % (slv, cnt, base + HDR_LEN + hoff, base + HDR_LEN + doff))
    for e in range(cnt):
        eo = base + HDR_LEN + hoff + 24*e
        eid = IMG[eo:eo+8].split(b"\x00")[0].decode("ascii", "replace")
        p0, p1, addr, ln, off = struct.unpack_from("<IIIHH", IMG, eo + 8)
        # aux data
        aux = b""
        if ln and ln <= 64:
            do = base + HDR_LEN + doff + off
            aux = IMG[do:do+ln]
        auxs = " ".join("%08x" % struct.unpack_from("<I", aux, i)[0] for i in range(0, len(aux), 4))
        print("  %-8s addr=0x%08x len=%d off=0x%x aux=[%s]" % (eid, addr, ln, off, auxs))
