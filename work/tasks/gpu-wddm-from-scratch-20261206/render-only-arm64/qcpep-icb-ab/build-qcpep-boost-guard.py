"""Build unsigned variants which handle a missing CPU boost table."""

import hashlib
import struct
from pathlib import Path

import capstone
import pefile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
HOOK = 0xF3E84
RESUME = 0xF3E88
FAILURE = 0xF3F30
SOURCES = {
    "lpi": "167ca99636e9a955d2249e423009c1787026bdb756ebd1bd289ea3041a06d648",
    "merged": "1efb8e22ba9c9f6e360868a6662062668b8663d987b012645b0d843a27e48a13",
}


def align(value, boundary):
    return (value + boundary - 1) & -boundary


def branch(source, target):
    displacement = target - source
    assert displacement % 4 == 0 and -(1 << 27) <= displacement < 1 << 27
    return 0x14000000 | ((displacement >> 2) & 0x03FFFFFF)


def build(name, digest):
    source = ROOT / f"work/dev/signed/qcpep8250-{name}.sys"
    original = source.read_bytes()
    assert hashlib.sha256(original).hexdigest() == digest
    pe = pefile.PE(data=original, fast_load=True)
    cert = pe.OPTIONAL_HEADER.DATA_DIRECTORY[4]
    raw_end = max(s.PointerToRawData + s.SizeOfRawData for s in pe.sections)
    assert cert.VirtualAddress == raw_end
    image = bytearray(original[:raw_end])
    decoder = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    instructions = list(decoder.disasm(pe.get_data(HOOK, 12), HOOK))
    assert [(i.mnemonic, i.op_str) for i in instructions] == [
        ("mov", "x9, #0x60"), ("madd", "x8, x19, x9, x23"), ("ldr", "x9, [x8, #8]"),
    ]
    fail = next(decoder.disasm(pe.get_data(FAILURE, 4), FAILURE))
    assert (fail.mnemonic, fail.op_str) == ("mov", "w0, #-0x3fffffff")
    offset = pe.get_offset_from_rva(HOOK)
    cave = pe.OPTIONAL_HEADER.SizeOfImage
    displaced, = struct.unpack_from("<I", image, offset)
    struct.pack_into("<I", image, offset, branch(HOOK, cave))
    code = struct.pack(
        "<4I", 0xB5000057, branch(cave + 4, FAILURE), displaced, branch(cave + 12, RESUME)
    )
    section = pe.sections[-1].get_file_offset() + 40
    raw_size = align(len(code), pe.OPTIONAL_HEADER.FileAlignment)
    assert section + 40 <= pe.OPTIONAL_HEADER.SizeOfHeaders
    assert image[section:section + 40] == bytes(40)
    struct.pack_into(
        "<8s6I2HI", image, section, b".boostg", len(code), cave,
        raw_size, raw_end, 0, 0, 0, 0, 0x60000020,
    )
    struct.pack_into(
        "<H", image, pe.FILE_HEADER.get_field_absolute_offset("NumberOfSections"),
        pe.FILE_HEADER.NumberOfSections + 1,
    )
    for field, value in {
        "CheckSum": 0,
        "SizeOfCode": pe.OPTIONAL_HEADER.SizeOfCode + raw_size,
        "SizeOfImage": align(cave + len(code), pe.OPTIONAL_HEADER.SectionAlignment),
    }.items():
        struct.pack_into("<I", image, pe.OPTIONAL_HEADER.get_field_absolute_offset(field), value)
    struct.pack_into("<II", image, cert.get_file_offset(), 0, 0)
    image.extend(code.ljust(raw_size, b"\0"))
    candidate = pefile.PE(data=bytes(image), fast_load=True)
    checksum = candidate.generate_checksum()
    struct.pack_into("<I", image, pe.OPTIONAL_HEADER.get_field_absolute_offset("CheckSum"), checksum)
    out = HERE / f"qcpep8250-{name}-boost-guard.unsigned.sys"
    out.write_bytes(image)
    print(f"{out.name} SHA256={hashlib.sha256(image).hexdigest()}")


if __name__ == "__main__":
    for name, digest in SOURCES.items():
        build(name, digest)
