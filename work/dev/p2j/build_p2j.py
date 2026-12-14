import struct, hashlib
from pathlib import Path

SRC = Path(r"C:\elish-pc\work\dev\p2e\qcdxkm8250-s4a-p2e.unsigned.sys")
DST = Path(r"C:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys")

PATCHES = [
    # 1. Backlight init: allow QCDXDL_EVT_INIT to register callback and display
    ("BacklightInit_SkipBit23",           0x0aeb80, bytes.fromhex("6801b836"), bytes.fromhex("1f2003d5")),
    # 2. Backlight notify: allow QCDXDL_BACKLIGHT_CHANGE notification on brightness change
    ("BacklightNotify_SkipBit23",         0x0e1050, bytes.fromhex("c90ab836"), bytes.fromhex("1f2003d5")),
    # 3. QueryInterface2: always return DXGK_BRIGHTNESS_INTERFACE_2 table to Dxgkrnl
    ("QueryInterface2_AlwaysSupported",   0x1d5ab4, bytes.fromhex("29010037"), bytes.fromhex("09000014")),
    # 4. SetBrightnessState2: return STATUS_SUCCESS instead of failing on absent PMIC
    ("SetBrightnessState2_StatusOk",      0x22b158, bytes.fromhex("60023fd6f303002a"), bytes.fromhex("1300805210000014")),
    # 5. GetBrightness2: bypass failing I2C backend read and return STATUS_SUCCESS
    ("GetBrightness2_StatusOk",           0x22b284, bytes.fromhex("60023fd6"), bytes.fromhex("13008052")),
    ("GetBrightness2_RetBranch",          0x22b288, bytes.fromhex("f303002a"), bytes.fromhex("0e000014")),
    # 6. GetBacklightReduction: return 100% Backlight ratio instead of zero
    ("GetBacklightReduction_Ratio",       0x22b2cc, bytes.fromhex("89020035bf0600b9"), bytes.fromhex("a90600b913000014")),
    # 7. SetBrightness2: return STATUS_SUCCESS instead of failing on absent PMIC I2C backend
    ("SetBrightness2_StatusOk",           0x22b3dc, bytes.fromhex("60023fd6f303002a"), bytes.fromhex("1300805210000014")),
    # 8. SetBrightness3: return STATUS_SUCCESS instead of failing on absent PMIC I2C backend
    ("SetBrightness3_StatusOk",           0x22b5dc, bytes.fromhex("60023fd6f303002a"), bytes.fromhex("1300805210000014")),
    # 9. GetBrightness3: return valid millinits synced with percentage instead of failing / returning 0
    ("GetBrightness3_SyncPercent",        0x22b6bc,
     bytes.fromhex("2a5d42b9aa0200b9888947f9e9220d9b348141f9880240f9138140f948f4fff008c942f9"),
     bytes.fromhex("2a5d42b98a0000352a4549390b7182524a7d0b1baa0200b9ca0200b91300805221000014")),
    # 10. Child 0 Output Tech: set D3DKMDT_VOT_INTERNAL (0x80000000) instead of HDMI (5)
    ("Child0_InternalVideoOutputTech",    0x2c1748, bytes.fromhex("b1008052"), bytes.fromhex("1100b052")),
    # 11. Child 0 Output Tech: always store VOT_INTERNAL into [x20, #4]
    ("Child0_InternalVideoOutputTech_Str",0x2c1760, bytes.fromhex("570000353efefc17"), bytes.fromhex("1f2003d51f2003d5")),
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
    length = len(old)
    actual = bytes(data[off:off+length])
    assert actual == old, f"Patch {name} failed: expected {old.hex()} at {hex(off)}, got {actual.hex()}"
    data[off:off+length] = new
    print(f"Applied {name} at {hex(off)}")

pe_off = struct.unpack("<I", data[0x3c:0x40])[0]
new_chk = calc_pe_checksum(data, pe_off)
struct.pack_into("<I", data, pe_off + 0x58, new_chk)

DST.write_bytes(data)
sha1 = hashlib.sha1(data).hexdigest().upper()
print(f"p2j built successfully!")
print(f"File: {DST}")
print(f"PE Checksum: {hex(new_chk)}")
print(f"SHA1: {sha1}")
