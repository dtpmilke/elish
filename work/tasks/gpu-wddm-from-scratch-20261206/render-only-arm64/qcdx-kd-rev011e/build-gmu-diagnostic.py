"""Build a one-shot ETW diagnostic from the pinned Adreno p2j image."""

import hashlib
import struct
from pathlib import Path

import capstone
import pefile


ROOT = Path(__file__).resolve().parent
EXPECTED = "30d72e11dc727bf30cd55786f6908720338bcea988383e924cee0f9b446f26b6"
RETURN = 0x2BD0D4
ZERO = 0x2BC9AC
CALLER_SUCCESS = 0x2B4E38
CALLER_FAILURE = 0x2B4E18
CAVE = 0x35B000
MARKER = 0xE1A1


def branch(source, target, opcode=0x14000000):
    offset = target - source
    assert offset % 4 == 0 and -(1 << 27) <= offset < 1 << 27
    return opcode | ((offset >> 2) & 0x03FFFFFF)


def retarget(instruction, source, target):
    offset = target - source
    assert offset % 4 == 0 and -(1 << 20) <= offset < 1 << 20
    assert instruction & 0x7E000000 == 0x34000000
    return (instruction & ~0x00FFFFE0) | (((offset >> 2) & 0x7FFFF) << 5)


def movz(reg, value, shift=0):
    return 0x52800000 | ((shift // 16) << 21) | (value << 5) | reg


def align(value, alignment):
    return (value + alignment - 1) & -alignment


def main():
    original = (ROOT / "diagnostic-backup/qcdxkm8250.sys").read_bytes()
    assert hashlib.sha256(original).hexdigest() == EXPECTED
    pe = pefile.PE(data=original, fast_load=True)
    cert = pe.OPTIONAL_HEADER.DATA_DIRECTORY[4]
    raw_end = max(s.PointerToRawData + s.SizeOfRawData for s in pe.sections)
    assert cert.VirtualAddress == raw_end
    assert pe.OPTIONAL_HEADER.SizeOfImage == CAVE
    data = bytearray(original[:raw_end])
    decoder = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    hooks = []
    for inst in decoder.disasm(pe.get_data(0x2BC680, 0xA74), 0x2BC680):
        if inst.address in (0x2BC9B0, 0x2BD0C0):
            continue
        if inst.op_str.split(", ")[-1] in (f"#{RETURN:#x}", f"#{ZERO:#x}"):
            assert inst.mnemonic in ("b", "cbz", "cbnz")
            hooks.append(inst.address)
    # The 0x73E logger reaches the zeroing block by falling through.
    hooks.append(ZERO)
    assert len(hooks) == 25
    hooks.sort()

    def put(rva, value):
        struct.pack_into("<I", data, pe.get_offset_from_rva(rva), value)

    cave = bytearray()

    def emit(*values):
        cave.extend(struct.pack(f"<{len(values)}I", *values))

    for index, source in enumerate(hooks, 1):
        thunk = CAVE + len(cave)
        inst = struct.unpack_from("<I", original, pe.get_offset_from_rva(source))[0]
        if inst & 0x7E000000 == 0x34000000:
            put(source, retarget(inst, source, thunk))
        else:
            assert source == ZERO or inst & 0xFC000000 == 0x14000000
            put(source, branch(source, thunk))
        emit(movz(19, MARKER, 16), 0x72800013 | (index << 5), branch(thunk + 8, RETURN))

    dispatch = CAVE + len(cave)
    # Preserve the original zero/nonzero decision for untagged results.
    emit(retarget(0x34000017, dispatch, CALLER_FAILURE))
    emit(movz(8, MARKER, 16), 0x4A170108, 0x53107D08)  # EOR and LSR #16
    emit(retarget(0x34000008, dispatch + 16, CALLER_FAILURE))
    emit(branch(dispatch + 20, CALLER_SUCCESS))
    put(0x2B4E14, branch(0x2B4E14, dispatch))

    # Existing QCDX event 2423, with the diagnostic tag in payload word 2.
    # The emitter runs in the original unwind-covered caller. Reset the
    # Boolean before the existing cleanup and return.
    for address, value in {
        0x2B4E18: movz(0, 0x18),
        0x2B4E1C: movz(1, 0),
        0x2B4E20: 0x2A1703E2,  # MOV W2,W23
        0x2B4E24: movz(3, 0),
        0x2B4E28: movz(4, 0),
        0x2B4E2C: branch(0x2B4E2C, 0xDAE20, 0x94000000),
        0x2B4E30: movz(23, 0),
    }.items():
        put(address, value)

    section = pe.sections[-1].get_file_offset() + 40
    raw_size = align(len(cave), pe.OPTIONAL_HEADER.FileAlignment)
    assert section + 40 <= pe.OPTIONAL_HEADER.SizeOfHeaders
    assert data[section:section + 40] == bytes(40)
    struct.pack_into(
        "<8s6I2HI", data, section, b".gmudiag", len(cave), CAVE,
        raw_size, raw_end, 0, 0, 0, 0, 0x60000020,
    )
    struct.pack_into("<H", data, pe.FILE_HEADER.get_field_absolute_offset("NumberOfSections"), 11)
    for field, value in {
        "SizeOfImage": align(CAVE + len(cave), pe.OPTIONAL_HEADER.SectionAlignment),
        "SizeOfCode": pe.OPTIONAL_HEADER.SizeOfCode + raw_size,
        "CheckSum": 0,
    }.items():
        struct.pack_into("<I", data, pe.OPTIONAL_HEADER.get_field_absolute_offset(field), value)
    struct.pack_into("<II", data, cert.get_file_offset(), 0, 0)
    data.extend(cave)
    data.extend(bytes(raw_size - len(cave)))

    candidate = pefile.PE(data=bytes(data), fast_load=True)
    checksum = candidate.generate_checksum()
    struct.pack_into("<I", data, candidate.OPTIONAL_HEADER.get_field_absolute_offset("CheckSum"), checksum)
    (ROOT / "qcdx-gmu-diagnostic.unsigned.sys").write_bytes(data)
    (ROOT / "qcdx-gmu-etw-tags.tsv").write_text(
        "marker\tbranch_rva\n"
        + "".join(f"e1a1{number:04x}\t0x{source:x}\n" for number, source in enumerate(hooks, 1)),
        encoding="ascii",
    )
    print(hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
