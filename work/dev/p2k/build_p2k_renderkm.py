from hashlib import sha256
from pathlib import Path
import struct

import pefile

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "p2j" / "qcdxkm8250-s4a-p2j.unsigned.sys"
OUT = HERE / "qcdxkm8250-s4a-p2k-renderkm.unsigned.sys"
EXPECTED_SHA256 = "b6ed5d8c98aeaa13d4f2d28ce4ae9ca76e04c0dc919521dbf90b757497479f93"
SITES = {
    # w2 is MEMORY_CACHING_TYPE for MmMapLockedPagesSpecifyCache.
    0x2DA0F8: bytes.fromhex("22008052"),
    0x2DA450: bytes.fromhex("22008052"),
}
WRITE_COMBINED = bytes.fromhex("42008052")  # mov w2, #2

def main():
    original = SOURCE.read_bytes()
    if sha256(original).hexdigest() != EXPECTED_SHA256:
        raise ValueError(f"Unrecognized unsigned p2j image: {SOURCE}")

    before = pefile.PE(data=original, fast_load=False)
    if before.FILE_HEADER.Machine != 0xAA64:
        raise ValueError("Expected an ARM64 PE")
    if before.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size:
        raise ValueError("Expected unsigned PE input")
    import_slot = before.OPTIONAL_HEADER.ImageBase + 0x14A340
    if not any(
        item.address == import_slot and item.name == b"MmMapLockedPagesSpecifyCache"
        for lib in before.DIRECTORY_ENTRY_IMPORT
        if lib.dll.lower() == b"ntoskrnl.exe"
        for item in lib.imports
    ):
        raise ValueError("Unexpected map-cache import slot")

    image = bytearray(original)
    expected_changes = set()
    for rva, old in SITES.items():
        section = before.get_section_by_rva(rva)
        if section is None or section.Name.rstrip(b"\0") != b"PAGE":
            raise ValueError(f"Unexpected section at RVA {rva:#x}")
        offset = before.get_offset_from_rva(rva)
        if image[offset:offset + 4] != old:
            raise ValueError(f"Unexpected instruction at RVA {rva:#x}")
        image[offset:offset + 4] = WRITE_COMBINED
        expected_changes.update(offset + idx for idx, (a, b) in enumerate(zip(old, WRITE_COMBINED)) if a != b)
        print(f"RVA {rva:#x}, file {offset:#x}: {old.hex()} -> {WRITE_COMBINED.hex()}")

    checksum_offset = before.OPTIONAL_HEADER.get_field_absolute_offset("CheckSum")
    after = pefile.PE(data=bytes(image), fast_load=True)
    checksum = after.generate_checksum()
    struct.pack_into("<I", image, checksum_offset, checksum)
    actual_changes = {idx for idx, (old, new) in enumerate(zip(original, image)) if old != new}
    checksum_bytes = set(range(checksum_offset, checksum_offset + 4))
    if actual_changes - checksum_bytes != expected_changes or len(image) != len(original):
        raise ValueError("Unexpected differences outside the two instructions and CheckSum")
    verify = pefile.PE(data=bytes(image), fast_load=True)
    if not verify.verify_checksum():
        raise ValueError("Output PE checksum did not verify")
    if OUT.exists():
        if OUT.read_bytes() != image:
            raise FileExistsError(f"Different artifact already exists: {OUT}")
    else:
        with OUT.open("xb") as target:
            target.write(image)
    print(f"PE checksum: {checksum:#x}")
    print(f"SHA256 {sha256(image).hexdigest()} {OUT}")

if __name__ == "__main__":
    main()
