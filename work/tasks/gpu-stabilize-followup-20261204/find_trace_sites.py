from pathlib import Path
from struct import unpack_from
from uuid import UUID

import pefile
from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs


ROOT = Path(__file__).resolve().parents[3]
IMAGE = ROOT / "work/dev/p2j/qcdxkm8250-s4a-p2j.unsigned.sys"
GUIDS = (
    "90e295fa-3deb-350a-fe79-acfa9e7b03e1",
    "7bd40cf9-628e-3285-6f03-d062aab50cbc",
    "be491bba-e5b9-4ec1-bbc3-d439deb7df48",
)


def signed_21(bits):
    return bits - (1 << 21) if bits & (1 << 20) else bits


def candidates(pe, target):
    for section in pe.sections:
        if not section.Characteristics & 0x20000000:
            continue
        raw = section.get_data()
        for offset in range(0, len(raw) - 4, 4):
            word, = unpack_from("<I", raw, offset)
            kind = word & 0x9F000000
            if kind not in (0x10000000, 0x90000000):
                continue
            pc = section.VirtualAddress + offset
            immediate = signed_21(((word >> 3) & 0x1FFFFC) | ((word >> 29) & 3))
            if kind == 0x10000000 and pc + immediate == target:
                yield pc
            if kind != 0x90000000 or (pc & ~0xFFF) + immediate * 4096 != target & ~0xFFF:
                continue
            register = word & 31
            for off in range(offset + 4, min(offset + 48, len(raw)), 4):
                add, = unpack_from("<I", raw, off)
                if add & 0xFFC00000 == 0x91000000 and (add >> 5) & 31 == register and (add >> 10) & 0xFFF == target & 0xFFF:
                    yield section.VirtualAddress + off


if __name__ == "__main__":
    image = IMAGE.read_bytes()
    pe = pefile.PE(data=image, fast_load=True)
    decoder = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    for guid in GUIDS:
        target = pe.get_rva_from_offset(image.index(UUID(guid).bytes_le))
        print(f"{guid} RVA {target:#x}")
        for site in sorted(set(candidates(pe, target))):
            print(f"  Candidate reference {site:#x}")
            for instr in decoder.disasm(pe.get_data(site - 20, 48), site - 20):
                print(f"    {instr.address:08x}  {instr.mnemonic:5s}  {instr.op_str}")
