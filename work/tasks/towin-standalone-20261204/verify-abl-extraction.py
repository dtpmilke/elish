"""Reproduce the LinuxLoader extraction from the verified elish ABL image."""

from hashlib import sha256
import lzma
from pathlib import Path
import struct
from uuid import UUID


TASK = Path(__file__).resolve().parent
IMAGE = TASK.parents[2] / "data/elish-port/dump/full/abl_a.img"
ABL_SHA256 = "4f35f73e066c573513b93aefefb403140d2351dd563c77112c3674253c3f5077"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def section(data, offset, expected_type):
    header = data[offset:offset + 4]
    end = offset + int.from_bytes(header[:3], "little")
    require(len(header) == 4 and header[3] == expected_type and offset + 4 < end <= len(data),
            f"Unexpected EFI section at {offset:#x}")
    return data[offset + 4:end]


def main():
    source = IMAGE.read_bytes()
    require(sha256(source).hexdigest() == ABL_SHA256, "ABL image fails the device hash check")
    require(source[0x3028:0x302c] == b"_FVH", "Outer firmware volume missing")
    guided = section(source, 0x3060, 0x02)
    require(UUID(bytes_le=guided[:16]) == UUID("ee4e5898-3914-4259-9d6e-dc7bd79403cf"),
            "Unexpected firmware compression format")
    data_offset = int.from_bytes(guided[16:18], "little")
    require(4 + 20 <= data_offset < len(guided) + 4, "Invalid compression data offset")
    unpacked = lzma.decompress(guided[data_offset - 4:], format=lzma.FORMAT_ALONE)
    require(unpacked[0x30:0x34] == b"_FVH", "Inner firmware volume missing")
    require(UUID(bytes_le=unpacked[0x80:0x90]) == UUID("f536d559-459f-48fa-8bbc-43b554ecae8d"),
            "Unexpected LinuxLoader file GUID")
    label = section(unpacked, 0x98, 0x15).decode("utf-16-le").rstrip("\x00")
    require(label == "LinuxLoader", "Unexpected executable label")
    loader = section(unpacked, 0xb4, 0x10)
    pe_offset, = struct.unpack_from("<I", loader, 0x3c)
    require(loader[:2] == b"MZ" and loader[pe_offset:pe_offset + 6] == b"PE\x00\x00\x64\xaa",
            "Unexpected executable format or machine")
    for data, filename in ((unpacked, "abl-elish-a-unpacked.bin"),
                           (loader, "abl-elish-a-000000b8.efi")):
        require(data == (TASK / filename).read_bytes(), f"Extracted bytes differ from {filename}")
        print(f"{sha256(data).hexdigest()}  {filename} ({len(data)} bytes)")
    print(f"{ABL_SHA256}  {IMAGE.name} ({len(source)} bytes)")


if __name__ == "__main__":
    main()
