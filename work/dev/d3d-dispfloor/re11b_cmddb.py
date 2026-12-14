# -*- coding: utf-8 -*-
"""re11b: поиск cmd-db по magic с валидацией, дамп BCM aux_data."""
import struct

IMG = open("aop_a.img", "rb").read()
MAGIC = bytes([0xdb, 0x30, 0x03, 0x0c])
HDR_LEN = 144

def try_base(base):
    ver, magic = struct.unpack_from("<II", IMG, base)
    if magic != 0x0c0330db:
        return False
    rsc_off = base + 8
    total = 0
    for k in range(8):
        if rsc_off + 16*(k+1) > len(IMG):
            return False
        slv, hoff, doff, cnt, ver2, _ = struct.unpack_from("<HHHHHH", IMG, rsc_off + 16*k)
        if slv > 16 or cnt > 64:
            return False
        total += cnt
    return total > 10

idx = 0
found = None
while True:
    idx = IMG.find(MAGIC, idx)
    if idx < 0:
        break
    base = idx - 4
    if try_base(base):
        found = base
        print("valid cmd-db header at 0x%x" % base)
    else:
        print("magic at 0x%x but header invalid" % idx)
    idx += 1

if found is None:
    print("NOT FOUND")
    raise SystemExit(1)

base = found
rsc_off = base + 8
for k in range(8):
    slv, hoff, doff, cnt, ver2, _ = struct.unpack_from("<HHHHHH", IMG, rsc_off + 16*k)
    if cnt == 0:
        continue
    print("\n== slv_id=%d cnt=%d hdr@0x%x data@0x%x ==" % (slv, cnt, base + HDR_LEN + hoff, base + HDR_LEN + doff))
    for e in range(cnt):
        eo = base + HDR_LEN + hoff + 24*e
        if eo + 24 > len(IMG):
            print("  truncated")
            break
        eid = IMG[eo:eo+8].split(b"\x00")[0].decode("ascii", "replace")
        p0, p1, addr, ln, off = struct.unpack_from("<IIIHH", IMG, eo + 8)
        do = base + HDR_LEN + doff + off
        aux = IMG[do:do+ln] if ln and do + ln <= len(IMG) else b""
        auxs = " ".join("%08x" % struct.unpack_from("<I", aux, i)[0] for i in range(0, len(aux) - 3, 4))
        print("  %-8s addr=0x%08x len=%d prio=%d/%d aux=[%s]" % (eid, addr, ln, p0, p1, auxs))
