"""Build the r10 retry fix from the pinned, unsigned r9 ARM64 driver."""
import hashlib
import json
from pathlib import Path
import struct

import pefile
from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "hfi1r9/candidate/qcdxkm8250.unsigned.sys"
SOURCE_SHA256 = "756f28e54dbcdc7a4f7fe7f8e3137c5a67fab58fb44dcfd5cca7c4a69c96d016"
OUT = HERE / "candidate"
UNSIGNED = OUT / "qcdxkm8250.unsigned.sys"
PATCH_RVA = 0xf40ac
OLD = bytes.fromhex("00040051 e01b00b9 ca170034")
NEW = bytes.fromhex("0a180034 00040051 e01b00b9")


def build():
    source = SOURCE.read_bytes()
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("r9 unsigned source hash mismatch")
    pe = pefile.PE(data=source, fast_load=True)
    cert = pe.OPTIONAL_HEADER.DATA_DIRECTORY[4]
    if pe.FILE_HEADER.Machine != 0xaa64 or cert.VirtualAddress or cert.Size or not pe.verify_checksum():
        raise ValueError("r9 unsigned PE identity mismatch")
    image = bytearray(source)
    patch = pe.get_offset_from_rva(PATCH_RVA)
    if image[patch:patch + len(OLD)] != OLD:
        raise ValueError("r9 retry code mismatch")
    image[patch:patch + len(OLD)] = NEW
    checksum = pe.OPTIONAL_HEADER.get_field_absolute_offset("CheckSum")
    struct.pack_into("<I", image, checksum, pefile.PE(data=image, fast_load=True).generate_checksum())
    result = pefile.PE(data=image, fast_load=True)
    if not result.verify_checksum():
        raise ValueError("r10 PE checksum mismatch")

    # Check the complete retry block, including both of its original successors.
    start = 0xf40a4
    expected = [
        ("ldr", "w0, [sp, #0x18]"),
        ("mov", "w10, w0"),
        ("cbz", "w10, #0xf43ac"),
        ("sub", "w0, w0, #1"),
        ("str", "w0, [sp, #0x18]"),
        ("ldr", "x8, [sp, #0x98]"),
        ("b", "#0xf3fd8"),
    ]
    decoded = Cs(CS_ARCH_ARM64, CS_MODE_ARM).disasm(result.get_data(start, 4*len(expected)), start)
    if [(i.mnemonic, i.op_str) for i in decoded] != expected:
        raise ValueError("r10 retry block or successor mismatch")
    restored = image.copy()
    restored[patch:patch + len(OLD)] = OLD
    restored[checksum:checksum + 4] = source[checksum:checksum + 4]
    if restored != source:
        raise ValueError("bytes outside the retry patch and checksum changed")

    manifest = {
        "status": "offline unsigned candidate",
        "source": SOURCE.name,
        "source_sha256": SOURCE_SHA256,
        "driver_sha256": hashlib.sha256(image).hexdigest(),
        "driver_bytes": len(image),
        "pe_checksum": hex(result.OPTIONAL_HEADER.CheckSum),
        "retry_rva": hex(PATCH_RVA),
        "before": OLD.hex(),
        "after": NEW.hex(),
    }
    OUT.mkdir(exist_ok=True)
    UNSIGNED.write_bytes(image)
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
