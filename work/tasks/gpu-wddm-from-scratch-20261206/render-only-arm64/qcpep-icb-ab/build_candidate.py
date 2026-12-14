"""Reproduce the installed LPI body with only the nine archived ICB name edits."""

import hashlib
import runpy
import struct
from pathlib import Path

import pefile


ROOT = Path(__file__).resolve().parents[5]
OUT = Path(__file__).with_name("qcpep8250-lpi-icb-names.unsigned.sys")
SIGNED = ROOT / "work/dev/signed/qcpep8250-lpi.sys"
UNSIGNED = ROOT / "work/dev/qcpep-lpi/out/qcpep8250-lpi.unsigned.sys"
REFERENCE = ROOT / "work/dev/qcpep-icb/qcpep8250.icb3-b2.unsigned.sys"
RECIPE = ROOT / "work/dev/release-patchers/qcpep/patch_qcpep_chain.py"
SECURITY = pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_SECURITY"]


def pinned(path: Path, expected: str) -> bytes:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"{path.name}: unexpected SHA-256")
    return data


def signing_normalized(data: bytes, image: pefile.PE, prefix: int) -> bytearray:
    normalized = bytearray(data[:prefix])
    checksum = image.OPTIONAL_HEADER.get_field_absolute_offset("CheckSum")
    certificate = image.OPTIONAL_HEADER.DATA_DIRECTORY[SECURITY].get_file_offset()
    struct.pack_into("<I", normalized, checksum, 0)
    struct.pack_into("<II", normalized, certificate, 0, 0)
    return normalized


def main() -> None:
    signed = pinned(SIGNED, "167ca99636e9a955d2249e423009c1787026bdb756ebd1bd289ea3041a06d648")
    baseline = pinned(UNSIGNED, "241e110eec18095c09d59a3177bc08cdd0611d8e602f115ba64c73478ec325ba")
    reference = pinned(REFERENCE, "dfeff7d89830bcca9a01728135a6398f2f43ae3c47f2cb93a9355a7bc271d696")
    signed_pe = pefile.PE(data=signed)
    baseline_pe = pefile.PE(data=baseline)
    reference_pe = pefile.PE(data=reference)
    signature = signed_pe.OPTIONAL_HEADER.DATA_DIRECTORY[SECURITY]
    if (signature.VirtualAddress < len(baseline)
        or signature.VirtualAddress - len(baseline) > 7
        or any(signed[len(baseline):signature.VirtualAddress])
        or not signature.Size):
        raise ValueError("Unexpected signing layout")
    if signing_normalized(signed, signed_pe, len(baseline)) != signing_normalized(
        baseline, baseline_pe, len(baseline)
    ):
        raise ValueError("The unsigned LPI body differs from the installed signed image")

    edits = [edit for edit in runpy.run_path(str(RECIPE))["ICB_PATCHES"] if edit[3].startswith("icb3: ")]
    if len(edits) != 9:
        raise ValueError("Expected nine archived BCM name edits")
    output = bytearray(baseline)
    expected = set()
    for rva, old_hex, new_hex, name in edits:
        old, new = bytes.fromhex(old_hex), bytes.fromhex(new_hex)
        offset = baseline_pe.get_offset_from_rva(rva)
        section = baseline_pe.get_section_by_rva(rva)
        if section.Name.rstrip(b"\0") != b".rdata" or len(old) != len(new):
            raise ValueError(f"{name}: not a fixed-size read-only data edit")
        if baseline[offset:offset + len(old)] != old or reference_pe.get_data(rva, len(new)) != new:
            raise ValueError(f"{name}: baseline or archived candidate bytes differ")
        output[offset:offset + len(new)] = new
        expected.update(offset + i for i, pair in enumerate(zip(old, new)) if pair[0] != pair[1])
        print(f"{rva:08X} {name} {old.hex()} -> {new.hex()}")

    pe = pefile.PE(data=bytes(output))
    checksum_offset = pe.OPTIONAL_HEADER.get_field_absolute_offset("CheckSum")
    struct.pack_into("<I", output, checksum_offset, pe.generate_checksum())
    actual = {i for i, pair in enumerate(zip(baseline, output)) if pair[0] != pair[1]}
    if actual - set(range(checksum_offset, checksum_offset + 4)) != expected:
        raise ValueError("Unexpected candidate changes")
    result = pefile.PE(data=bytes(output))
    if not result.verify_checksum() or any(
        (result.OPTIONAL_HEADER.DATA_DIRECTORY[SECURITY].VirtualAddress,
         result.OPTIONAL_HEADER.DATA_DIRECTORY[SECURITY].Size)
    ):
        raise ValueError("Candidate checksum or certificate directory is invalid")

    if OUT.exists():
        if OUT.read_bytes() != output:
            raise FileExistsError(OUT)
    else:
        with OUT.open("xb") as file:
            file.write(output)
    print(f"PASS: {len(expected)} data bytes plus PE checksum; SHA256={hashlib.sha256(output).hexdigest()}")


if __name__ == "__main__":
    main()
