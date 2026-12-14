"""Verify the pinned bdfsid prefix and report its ARM64 entry requirements."""

import argparse
from hashlib import sha256
from pathlib import Path
import struct
import zlib


PREFIX_SIZE = 2_000_896
IMAGE_SHA256 = "b635aaca79b5c25d79bf10758851a70a8eb2db7f74bc019fd1e0731e71d3fec2"
BOOTSHIM_SIZE = 0x70
FV_SIZE = 0x300000
FD_BASE = 0x9FC00000


def expect(condition, message):
    if not condition:
        raise ValueError(message)


def inspect(path):
    with path.open("rb") as source:
        prefix = source.read(PREFIX_SIZE)
    expect(len(prefix) == PREFIX_SIZE, "truncated image prefix")
    expect(sha256(prefix).hexdigest() == IMAGE_SHA256, "unexpected image SHA-256")
    expect(prefix[:8] == b"ANDROID!", "missing Android image magic")
    kernel_size, _, _, _, _, _, _, page_size, version = struct.unpack_from("<9I", prefix, 8)
    expect((page_size, version) == (2048, 1), "unexpected Android image geometry")
    expect(page_size + kernel_size <= PREFIX_SIZE, "kernel exceeds the pinned prefix")

    expected_size = BOOTSHIM_SIZE + FV_SIZE
    decompressor = zlib.decompressobj(wbits=31)
    raw = decompressor.decompress(prefix[page_size:page_size + kernel_size], expected_size + 1)
    expect(decompressor.eof and len(raw) == expected_size, "unexpected BootShim/FV size")
    dtb = decompressor.unused_data
    expect(len(dtb) >= 40, "missing device tree")
    dtb_magic, dtb_size = struct.unpack_from(">II", dtb)
    expect((dtb_magic, dtb_size) == (0xD00DFEED, len(dtb)), "unexpected device tree geometry")
    expect(raw[:8] == bytes.fromhex("810300100f000014"), "unexpected BootShim entry")
    expect(raw[0x38:0x3C] == b"ARM\x64", "missing ARM64 Image magic")
    expect(struct.unpack_from("<Q", raw, 8)[0] == FD_BASE, "unexpected ARM64 load address")
    expect(raw[BOOTSHIM_SIZE + 0x28:BOOTSHIM_SIZE + 0x2C] == b"_FVH",
           "missing raw firmware volume")
    print(f"IMAGE_SHA256={IMAGE_SHA256}")
    print(f"ANDROID_HEADER_VERSION={version} PAGE_SIZE={page_size} KERNEL_SIZE={kernel_size}")
    print(f"BOOTSHIM_SIZE=0x{BOOTSHIM_SIZE:x} FV_SIZE=0x{FV_SIZE:x} FD_BASE=0x{FD_BASE:x}")
    print(f"FV_SHA256={sha256(raw[BOOTSHIM_SIZE:]).hexdigest()} DTB_SIZE={dtb_size}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="bdfsid or a complete offline copy of boot_b")
    args = parser.parse_args()
    try:
        inspect(args.image)
    except (ValueError, OSError, zlib.error) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
