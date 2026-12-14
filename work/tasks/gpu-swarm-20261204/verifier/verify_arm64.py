"""Read-only ARM64 and PE checks for the two Wave 1 candidates."""

from hashlib import sha256
from pathlib import Path
from struct import iter_unpack

import pefile
from capstone import CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN, Cs


DEV = Path(__file__).resolve().parents[3] / "dev"
DISASM = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)


def load_image(path, expected_hash):
    data = (DEV / path).read_bytes()
    digest = sha256(data).hexdigest()
    assert digest == expected_hash, (path, digest)
    pe = pefile.PE(data=data)
    assert pe.FILE_HEADER.Machine == 0xAA64
    assert pe.OPTIONAL_HEADER.CheckSum == pe.generate_checksum()
    security = pe.OPTIONAL_HEADER.DATA_DIRECTORY[4]
    assert (security.VirtualAddress, security.Size) == (0, 0)
    print(f"{path}: sha256={digest} checksum=0x{pe.OPTIONAL_HEADER.CheckSum:x}")
    return data, pe


def instructions(pe, first, end):
    insns = {i.address: i for i in DISASM.disasm(pe.get_data(first, end - first), first)}
    assert list(insns) == list(range(first, end, 4)), (hex(first), hex(end))
    return insns


def check_instructions(pe, expected):
    for rva, mnemonic, operands in expected:
        i = instructions(pe, rva, rva + 4)[rva]
        assert (i.mnemonic, i.op_str) == (mnemonic, operands), (hex(rva), i.mnemonic, i.op_str)


def direct_branches_to(pe, target):
    branches = []
    for section in pe.sections:
        if not section.Characteristics & 0x20000000:  # IMAGE_SCN_MEM_EXECUTE
            continue
        words = iter_unpack("<I", section.get_data())
        for index, (word,) in enumerate(words):
            if word & 0x7C000000 != 0x14000000:  # B or BL
                continue
            immediate = word & 0x03FFFFFF
            if immediate & 0x02000000:
                immediate -= 0x04000000
            address = section.VirtualAddress + index * 4
            if address + immediate * 4 == target:
                branches.append(address)
    return branches


def verify_renderkm(base_data, base, candidate_data, candidate):
    assert len(base_data) == len(candidate_data) == 2905088
    diff = {i: (before, after) for i, (before, after)
            in enumerate(zip(base_data, candidate_data)) if before != after}
    assert base.OPTIONAL_HEADER.get_field_absolute_offset("CheckSum") == 0x150
    assert diff == {0x150: (0x57, 0x97), 0x2460F8: (0x22, 0x42), 0x246450: (0x22, 0x42)}

    for rva, offset in ((0x2DA0F8, 0x2460F8), (0x2DA450, 0x246450)):
        for pe, raw, register in ((base, "22008052", "#1"), (candidate, "42008052", "#2")):
            assert pe.get_section_by_rva(rva).Name.rstrip(b"\0") == b"PAGE"
            assert pe.get_offset_from_rva(rva) == offset
            assert pe.get_data(rva, 4).hex() == raw
            check_instructions(pe, [(rva, "mov", f"w2, {register}")])

    checks = []
    for mask_rva, eq_rva, call_rva in ((0x2DA0C8, 0x2DA0D8, 0x2DA100), (0x2DA424, 0x2DA430, 0x2DA458)):
        checks.extend([
            (mask_rva, "mov", "w9, #5"),
            (mask_rva + 4, "ldrsh", "w8, [x0, #0xa]"),
            (mask_rva + 8, "tst", "w8, w9"),
            (eq_rva, "b.eq", f"#0x{eq_rva + 12:x}"),
            (eq_rva + 4, "ldr", "x0, [x0, #0x18]"),
            (eq_rva + 8, "b", f"#0x{call_rva + 4:x}"),
            (call_rva, "blr", "x8"),
        ])
    for adrp_rva in (0x2DA0E8, 0x2DA43C):
        checks.extend([(adrp_rva, "adrp", "x8, #0x14a000"), (adrp_rva + 4, "ldr", "x8, [x8, #0x340]")])
    check_instructions(base, checks)
    imports = {(dll.dll, imp.name, imp.address - base.OPTIONAL_HEADER.ImageBase)
               for dll in base.DIRECTORY_ENTRY_IMPORT for imp in dll.imports}
    assert (b"ntoskrnl.exe", b"MmMapLockedPagesSpecifyCache", 0x14A340) in imports
    print("RenderKm: exact file diff, two cache arguments, IAT and bypass branches verified")


def verify_ring(base, p1w):
    for start, end in ((0x1BFE0, 0x1CD04), (0x1D390, 0x1D3E0), (0x1D810, 0x1D820),
                       (0x1DE20, 0x1DE28), (0x1DE70, 0x1DE78), (0x1DFA0, 0x1E098), (0x2B8B98, 0x2B8C88)):
        assert base.get_data(start, end - start) == p1w.get_data(start, end - start), hex(start)
    assert direct_branches_to(base, 0x1DFA0) == [0x2B8BD4]
    assert direct_branches_to(base, 0x1DFB8) == [0x1C918]
    assert direct_branches_to(base, 0x2B8B98) == [0x2B5E6C]
    check_instructions(base, [
        (0x1DFA0, "ldr", "x8, [x0, #0x1378]"), (0x1DFA4, "mov", "w10, #0xa"),
        (0x1DFA8, "mov", "w9, #0xe"), (0x1DFAC, "cmp", "x8, #0"),
        (0x1DFB0, "csel", "w0, w10, w9, eq"),
        (0x1DE20, "mov", "w0, #2"), (0x1E090, "mov", "w0, #0xc"), (0x1DE70, "mov", "w0, #3"),
        (0x2B8BD8, "mov", "w14, w0"), (0x2B8C08, "sub", "w9, w8, w13"),
        (0x2B8C0C, "sub", "w10, w9, w14"), (0x2B8C40, "udiv", "w8, w12, w10"),
        (0x2B8C48, "str", "w9, [x19, #0x288]"), (0x1C6EC, "ldr", "x9, [x21, #0x1378]"),
        (0x1C6FC, "add", "w10, w22, #0x12"), (0x1C704, "add", "w8, w22, #0x16"),
        (0x1C710, "csel", "w22, w10, w8, eq"), (0x1C774, "str", "w22, [sp, #0x18]"),
        (0x1C790, "bl", "#0x1aa68"), (0x1C7C0, "ldr", "w8, [sp, #0x18]"),
        (0x1C7D8, "add", "x9, x22, w8, uxtw #2"),
        (0x1C8CC, "add", "x1, x13, #4"), (0x1DFBC, "mov", "x0, x1"),
        (0x1E034, "ldr", "x8, [x7, #0x1378]"), (0x1E038, "cbz", "x8, #0x1e084"),
        (0x1E084, "ret", ""), (0x1C944, "add", "x13, x0, #4"),
        (0x1C948, "sub", "x8, x0, x11"), (0x1C958, "add", "x0, x13, #4"),
    ])
    stores = [a for a, i in instructions(base, 0x1DFB8, 0x1E088).items()
              if i.mnemonic == "str" and i.op_str.endswith(", [x0], #4")]
    assert len([a for a in stores if a < 0x1E038]) == 13 and len(stores) == 17
    before = [i for i in instructions(base, 0x1C8B8, 0x1C910).values() if i.mnemonic == "str" and "uxtw" in i.op_str]
    after = [i for i in instructions(base, 0x1C940, 0x1C96C).values() if i.mnemonic == "str" and "uxtw" in i.op_str]
    assert len(before) == 3 and len(after) == 2
    actual = [len(before) + count + len(after) for count in (13, 17)]
    assert actual == [18, 22]
    margins = [2 + 12 + d + 3 - count for d in (10, 14) for count in actual]
    assert margins == [9, 5, 13, 9]
    print(f"p1w/p2j: emitter 13/17 DWORD, reserve {actual}, model margins {margins}")


def main():
    base_data, base = load_image(
        "p2j/qcdxkm8250-s4a-p2j.unsigned.sys", "b6ed5d8c98aeaa13d4f2d28ce4ae9ca76e04c0dc919521dbf90b757497479f93")
    candidate_data, candidate = load_image(
        "p2k/qcdxkm8250-s4a-p2k-renderkm.unsigned.sys", "0b22759ab5c7efe3fdbbf725aab0f97d01109cdcffa9fca4f9c0d9f55310ce42")
    _, p1w = load_image(
        "p1w/qcdxkm8250-s4a-p1w.unsigned.sys", "3cb61ea18bd0c402cd99645e73819c22200d79c232785fcd6a11fce0494d0c9a")
    verify_renderkm(base_data, base, candidate_data, candidate)
    verify_ring(base, p1w)


if __name__ == "__main__":
    main()
