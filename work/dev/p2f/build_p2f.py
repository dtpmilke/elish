import struct, hashlib
from pathlib import Path

SRC = Path(r"C:\elish-pc\work\dev\p2e\qcdxkm8250-s4a-p2e.unsigned.sys")
DST = Path(r"C:\elish-pc\work\dev\p2f\qcdxkm8250-s4a-p2f.unsigned.sys")

PATCHES = [
    ("BacklightNotify_SkipBit23", 0x0e1050, bytes.fromhex("c90ab836"), bytes.fromhex("1f2003d5")),
    ("GetBrightness3_CopyTarget", 0x22b6c4, bytes.fromhex("888947f9"), bytes.fromhex("ca0200b9")),
    ("GetBrightness3_StatusOk",   0x22b6c8, bytes.fromhex("e9220d9b"), bytes.fromhex("13008052")),
    ("GetBrightness3_RetBranch",  0x22b6cc, bytes.fromhex("348141f9"), bytes.fromhex("25000014")),
]

def calc_pe_checksum(data: bytearray, pe_offset: int) -> int:
    chk_off = pe_offset + 0x58
    saved = bytes(data[chk_off:chk_off+4])
    data[chk_off:chk_off+4] = b"\x00\x00\x00\x00"
    chk = 0
    for i in range(0, len(data), 4):
        chunk = data[i:i+4]
        if len(chunk) < 4:
            chunk = chunk.ljust(4, b"\x00")
        chk += struct.unpack("<I", chunk)[0]
        chk = (chk & 0xffffffff) + (chk >> 32)
    chk = (chk & 0xffff) + (chk >> 16)
    chk = (chk + (chk >> 16)) & 0xffff
    chk += len(data)
    chk &= 0xffffffff
    data[chk_off:chk_off+4] = saved
    return chk

data = bytearray(SRC.read_bytes())
for name, off, old, new in PATCHES:
    assert data[off:off+4] == old, f"{name} mismatch: {data[off:off+4].hex()} != {old.hex()}"
    data[off:off+4] = new
    print(f"[OK] {name} @ 0x{off:06x}")

pe = struct.unpack("<I", data[0x3c:0x40])[0]
chk = calc_pe_checksum(data, pe)
data[pe+0x58:pe+0x5c] = struct.pack("<I", chk)
DST.write_bytes(data)
print(f"Wrote {DST} SHA1={hashlib.sha1(data).hexdigest()} chk=0x{chk:08x}")
