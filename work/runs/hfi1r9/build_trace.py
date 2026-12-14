"""Build only the local, unsigned A650 queue-trace candidate from pinned inputs."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import pefile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_MCLASS, CS_MODE_THUMB

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "work/tasks/gmu-fwt1-20261117"))
from build_fwt3_control import FW_HASH, SOURCE_HASH, branch
from firmware_layout import parse_blocks, address_to_offset

TRACE = 0x9e00
LLVM = Path("C:/Program Files/LLVM/bin")
SITES = {
    "irq": (0x1c84, "04480068"),
    "indices": (0x6616, "4ff4fa78"),
    "length": (0x6628, "0888c0f30720"),
    "discard": (0x6636, "bb620324"),
    "copied": (0x666a, "00212846"),
    "result": (0x6676, "9cb14445"),
}
DESTINATIONS = dict(journal=0x22a4, irq_next=0x1c88, indices_next=0x661a,
                    length_next=0x662e, discard_next=0x663a, copied_next=0x666e,
                    result_success=0x66a0, result_error=0x667a)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def assemble():
    with tempfile.TemporaryDirectory() as directory:
        def run(tool, *args):
            return subprocess.check_output([LLVM / tool, *args], cwd=directory, text=True)
        run("clang.exe", "--target=armv7m-none-eabi", "-c", HERE / "queue_trace.S", "-o", "trace.o")
        symbols = [f"--defsym={name}={address | 1:#x}" for name, address in DESTINATIONS.items()]
        run("ld.lld.exe", "--image-base=0", f"-Ttext={TRACE:#x}", *symbols, "-e", "irq",
            "trace.o", "-o", "trace.elf")
        run("llvm-objcopy.exe", "-O", "binary", "--only-section=.text", "trace.elf", "trace.bin")
        labels = {}
        for line in run("llvm-nm.exe", "-n", "trace.elf").splitlines():
            fields = line.split()
            if len(fields) == 3 and fields[2] in SITES:
                labels[fields[2]] = int(fields[0], 16) & ~1
        return (Path(directory) / "trace.bin").read_bytes(), labels


def main():
    stock = (ROOT / "work/dev/d6-gpu/a650_gmu.bin").read_bytes()
    source = (ROOT / "work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys").read_bytes()
    require((sha(stock), sha(source)) == (FW_HASH, SOURCE_HASH), "source hash mismatch")
    payload, labels = assemble()
    blocks = parse_blocks(stock)
    code = next(b for b in blocks if b.address == 0x4000 and b.size)
    extent = next(b.value for b in blocks if b.address == code.address and not b.size)
    end = code.payload + code.size
    padding = TRACE - code.address - code.size
    require(padding >= 0 and TRACE + len(payload) <= code.address + extent, "code extent")
    patched = bytearray(stock[:end] + bytes(padding) + payload + stock[end:])
    struct.pack_into("<I", patched, code.header + 4, TRACE + len(payload) - code.address)
    mapped = parse_blocks(patched)
    disasm = Cs(CS_ARCH_ARM, CS_MODE_MCLASS | CS_MODE_THUMB)
    for name, (address, expected) in SITES.items():
        expected = bytes.fromhex(expected)
        offset = address_to_offset(mapped, address, len(expected))
        require(patched[offset:offset + len(expected)] == expected, f"{name} original bytes")
        jump = branch(address, labels[name])
        op = next(disasm.disasm(jump, address))
        require((op.mnemonic, op.op_str) == ("b.w", f"#{labels[name]:#x}"), f"{name} target")
        patched[offset:offset + len(expected)] = jump + bytes.fromhex("00bf") * ((len(expected)-4)//2)
    pe = pefile.PE(data=source)
    slot = pe.get_offset_from_rva(0x171790)
    capacity = 0x32ed * 4
    length = pe.get_offset_from_rva(0x2bbc24)
    require(source[slot:slot+len(stock)] == stock and not any(source[slot+len(stock):slot+capacity]),
            "embedded firmware slot mismatch")
    require(not pe.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size and len(patched) <= capacity
            and len(patched) % 4 == 0 and source[length:length+4] == bytes.fromhex("77128552"),
            "PE input layout mismatch")
    image = bytearray(source)
    image[slot:slot+len(patched)] = patched
    struct.pack_into("<I", image, length, 0x52800017 | ((len(patched)//4) << 5))
    checksum = pe.OPTIONAL_HEADER.get_field_absolute_offset("CheckSum")
    struct.pack_into("<I", image, checksum, pefile.PE(data=image).generate_checksum())
    require(pefile.PE(data=image).verify_checksum(), "PE checksum")
    out = HERE / "candidate"
    out.mkdir(exist_ok=True)
    (out / "a650_gmu.bin").write_bytes(patched)
    (out / "qcdxkm8250.unsigned.sys").write_bytes(image)
    manifest = dict(status="offline unsigned candidate", stock_firmware=FW_HASH, source_driver=SOURCE_HASH,
                    firmware_sha256=sha(patched), driver_sha256=sha(image), firmware_bytes=len(patched),
                    sites={name: dict(pc=hex(pc), observer=hex(labels[name])) for name, (pc, _) in SITES.items()})
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
