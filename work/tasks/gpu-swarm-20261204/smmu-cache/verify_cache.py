from hashlib import sha256
from pathlib import Path

from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs
import pefile


ROOT = Path(__file__).resolve().parents[4]
DECODER = Cs(CS_ARCH_ARM64, CS_MODE_ARM)


def open_image(relative_path, expected_hash):
    data = (ROOT / relative_path).read_bytes()
    digest = sha256(data).hexdigest()
    if digest != expected_hash:
        raise ValueError(f"Unexpected SHA-256 for {relative_path}: {digest}")
    print(f"{relative_path}: {digest}")
    return pefile.PE(data=data)


def show(pe, start, end):
    instructions = list(DECODER.disasm(pe.get_data(start, end - start), start))
    if len(instructions) * 4 != end - start:
        raise ValueError(f"Incomplete instruction range {start:#x}–{end:#x}")
    for insn in instructions:
        print(f"{insn.address:08x} {insn.bytes.hex()} {insn.mnemonic} {insn.op_str}")


def main():
    p2j = open_image(
        "work/dev/p2j/qcdxkm8250-s4a-p2j.unsigned.sys",
        "b6ed5d8c98aeaa13d4f2d28ce4ae9ca76e04c0dc919521dbf90b757497479f93",
    )
    for rva in (0x3426A0, 0x342838, 0x3428B8, 0x343950, 0x343B30):
        name = p2j.get_data(rva, 80).split(b"\0", 1)[0].decode("ascii")
        print(f"{rva:08x} {name!r}")

    for start, end in (
        (0x2619E4, 0x261A00), (0x2AC864, 0x2AC8A8), (0x2AF188, 0x2AF1B4),
        (0x270094, 0x2700B0), (0x2701B4, 0x2701E4),
        (0x2634D4, 0x263530), (0x263480, 0x263498), (0x263618, 0x26363C),
        (0x287A44, 0x287A5C), (0x287AB0, 0x287ACC),
        (0x291F88, 0x291FA0), (0x291FF4, 0x292010), (0x2A4880, 0x2A489C),
        (0x2DA0C4, 0x2DA104), (0x2DA420, 0x2DA45C),
    ):
        show(p2j, start, end)

    smmu_baseline = open_image(
        "work/pulled_gpu/qcsmmu8250.xblfix.signed.sys",
        "b5788a9514580e0dcfcb97a1dcddcd9b3140fad21d098667d6093d4cc3e55e7c",
    )
    show(smmu_baseline, 0xA784, 0xA788)
    smmu_hupcf = open_image(
        "work/dev/smmu-hupcf/qcsmmu8250-hupcf.unsigned.sys",
        "7f5d34e8259ddb5cb0a2953603ba96f46a777f1b15c4979232850cabbb6ab8d6",
    )
    for start, end in (
        (0xA784, 0xA788), (0x26638, 0x26678), (0x2C170, 0x2C1C0),
        (0x13A94, 0x13AB4), (0x177E8, 0x1786C),
    ):
        show(smmu_hupcf, start, end)


if __name__ == "__main__":
    main()
