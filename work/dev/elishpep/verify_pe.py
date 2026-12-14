#!/usr/bin/env python3
"""
verify_pe.py — Offline PE32+ ARM64 kernel driver verifier for elishpep.

Inspects out\\elishpep.unsigned.sys (and optional sibling .pdb / .map) using
only Python standard library modules (struct, hashlib, subprocess, pathlib).

Checks:
  - PE32+ header validity (MZ, PE\\0\\0)
  - Machine == 0xAA64 (IMAGE_FILE_MACHINE_ARM64)
  - Magic == 0x20B (PE32+)
  - Subsystem == 1 (IMAGE_SUBSYSTEM_NATIVE)
  - Non-zero PE checksum matching standard ImageHlp CheckSumMappedFile algorithm
  - Certificate Table (DataDirectory[4]) RVA == 0 and Size == 0 (unsigned)
  - Import Directory: ONLY ntoskrnl.exe and HAL.dll imported (case-insensitive)
  - PoFxRegisterPluginEx specifically imported from ntoskrnl.exe
  - Optional PDB public symbol check via llvm-pdbutil.exe:
      g_ElishPepConfig, g_ElishPepCounters, g_ElishPepDomains,
      g_ElishPepCpus, g_ElishPepTsens, ElishPepPpmRegister
  - Prints SHA1 and SHA256 digests and exits 0 on PASS, 1 on any failure.
"""

import argparse
import hashlib
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple


DEFAULT_SYS = Path(r"C:\elish-pc\work\dev\elishpep\out\elishpep.unsigned.sys")

IMAGE_FILE_MACHINE_ARM64 = 0xAA64
IMAGE_NT_OPTIONAL_HDR64_MAGIC = 0x20B
IMAGE_SUBSYSTEM_NATIVE = 1

ALLOWED_IMPORT_DLLS = {"ntoskrnl.exe", "hal.dll"}
REQUIRED_NTOS_IMPORT = "PoFxRegisterPluginEx"

REQUIRED_PDB_SYMBOLS = [
    "g_ElishPepConfig",
    "g_ElishPepCounters",
    "g_ElishPepDomains",
    "g_ElishPepCpus",
    "g_ElishPepTsens",
    "ElishPepPpmRegister",
]


def compute_pe_checksum(data: bytes, checksum_offset: int) -> int:
    """Compute standard Windows PE checksum (ImageHlp CheckSumMappedFile)."""
    csum = 0
    n = len(data)
    limit = n - (n & 1)

    for off in range(0, limit, 2):
        if off == checksum_offset or off == checksum_offset + 2:
            continue
        word = data[off] | (data[off + 1] << 8)
        csum += word
        csum = (csum & 0xFFFF) + (csum >> 16)

    if n & 1:
        csum += data[-1]
        csum = (csum & 0xFFFF) + (csum >> 16)

    csum = (csum & 0xFFFF) + (csum >> 16)
    return (csum + n) & 0xFFFFFFFF


def read_cstr(data: bytes, offset: int) -> str:
    """Read a NUL-terminated ASCII string from data at offset."""
    if offset < 0 or offset >= len(data):
        raise ValueError(f"String offset 0x{offset:X} out of bounds")
    end = data.find(b"\x00", offset)
    if end == -1:
        end = len(data)
    return data[offset:end].decode("ascii", errors="replace")


class Section:
    def __init__(self, name: str, vsize: int, va: int, raw_size: int, raw_ptr: int, chars: int):
        self.name = name
        self.vsize = vsize
        self.va = va
        self.raw_size = raw_size
        self.raw_ptr = raw_ptr
        self.chars = chars


def rva_to_offset(rva: int, sections: List[Section]) -> Optional[int]:
    """Translate an RVA to a file offset using the PE section table."""
    for sec in sections:
        span = max(sec.vsize, sec.raw_size)
        if sec.va <= rva < sec.va + span:
            delta = rva - sec.va
            if delta < sec.raw_size:
                return sec.raw_ptr + delta
            return None
    return None


def parse_imports(
    data: bytes,
    import_rva: int,
    import_size: int,
    sections: List[Section],
) -> Dict[str, List[str]]:
    """Parse PE32+ Import Directory -> {dll_name: [func_names...]}."""
    imports: Dict[str, List[str]] = {}
    if import_rva == 0 or import_size == 0:
        return imports

    desc_off = rva_to_offset(import_rva, sections)
    if desc_off is None:
        raise ValueError(f"Import Directory RVA 0x{import_rva:X} does not map to file")

    while desc_off + 20 <= len(data):
        orig_first_thunk, _tstamp, _fwd, name_rva, first_thunk = struct.unpack_from(
            "<IIIII", data, desc_off
        )
        desc_off += 20

        if orig_first_thunk == 0 and name_rva == 0 and first_thunk == 0:
            break

        name_off = rva_to_offset(name_rva, sections)
        if name_off is None:
            raise ValueError(f"Import DLL name RVA 0x{name_rva:X} does not map to file")
        dll_name = read_cstr(data, name_off)

        thunk_rva = orig_first_thunk if orig_first_thunk != 0 else first_thunk
        thunk_off = rva_to_offset(thunk_rva, sections)
        if thunk_off is None:
            raise ValueError(f"Import thunk RVA 0x{thunk_rva:X} for {dll_name} does not map")

        funcs: List[str] = []
        while thunk_off + 8 <= len(data):
            (entry,) = struct.unpack_from("<Q", data, thunk_off)
            thunk_off += 8
            if entry == 0:
                break
            if entry & (1 << 63):
                ordinal = entry & 0xFFFF
                funcs.append(f"#{ordinal}")
            else:
                ibn_rva = entry & 0x7FFFFFFF
                ibn_off = rva_to_offset(ibn_rva, sections)
                if ibn_off is None or ibn_off + 2 >= len(data):
                    raise ValueError(f"IMAGE_IMPORT_BY_NAME RVA 0x{ibn_rva:X} invalid")
                funcs.append(read_cstr(data, ibn_off + 2))

        imports.setdefault(dll_name, []).extend(funcs)

    return imports


def find_llvm_pdbutil() -> Optional[str]:
    found = shutil.which("llvm-pdbutil")
    if found:
        return found
    for candidate in (
        r"C:\Program Files\LLVM\bin\llvm-pdbutil.exe",
        r"C:\Program Files (x86)\LLVM\bin\llvm-pdbutil.exe",
    ):
        if os.path.isfile(candidate):
            return candidate
    return None


def verify_pdb_symbols(pdb_path: Path, pdbutil: str) -> Tuple[bool, List[str]]:
    """Run llvm-pdbutil dump -publics and check for required public symbols."""
    proc = subprocess.run(
        [pdbutil, "dump", "-publics", str(pdb_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"llvm-pdbutil failed (rc={proc.returncode}): {proc.stderr.strip()}"
        )

    output = proc.stdout
    missing: List[str] = []
    for sym in REQUIRED_PDB_SYMBOLS:
        # Match exact symbol token (either `sym` or `_sym` / backtick-delimited)
        if f"`{sym}`" not in output and f" {sym}" not in output and f"\t{sym}" not in output:
            missing.append(sym)
    return (len(missing) == 0, missing)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify elishpep ARM64 PE32+ driver binary")
    parser.add_argument(
        "sys_path",
        nargs="?",
        default=str(DEFAULT_SYS),
        help=f"Path to .sys binary (default: {DEFAULT_SYS})",
    )
    parser.add_argument(
        "--pdb",
        default=None,
        help="Optional path to .pdb file (auto-detected next to .sys if omitted)",
    )
    parser.add_argument(
        "--map",
        default=None,
        help="Optional path to .map file (auto-detected next to .sys if omitted)",
    )
    args = parser.parse_args()

    sys_path = Path(args.sys_path)
    if not sys_path.is_file():
        print(f"ERROR: binary not found: {sys_path}", file=sys.stderr)
        return 1

    data = sys_path.read_bytes()
    sha1 = hashlib.sha1(data).hexdigest()
    sha256 = hashlib.sha256(data).hexdigest()

    print(f"File:   {sys_path}")
    print(f"Size:   {len(data)} bytes")
    print(f"SHA1:   {sha1}")
    print(f"SHA256: {sha256}")
    print("-" * 64)

    failures: List[str] = []

    def check(ok: bool, msg: str) -> None:
        tag = "PASS" if ok else "FAIL"
        print(f"[{tag}] {msg}")
        if not ok:
            failures.append(msg)

    # 1. DOS header & PE signature
    if len(data) < 0x40 or data[0:2] != b"MZ":
        check(False, "DOS MZ signature invalid")
        return 1

    (e_lfanew,) = struct.unpack_from("<I", data, 0x3C)
    if e_lfanew + 24 > len(data) or data[e_lfanew : e_lfanew + 4] != b"PE\x00\x00":
        check(False, f"PE\\0\\0 signature invalid at 0x{e_lfanew:X}")
        return 1

    # 2. COFF File Header (20 bytes)
    coff_off = e_lfanew + 4
    (
        machine,
        num_sections,
        _time_date_stamp,
        _ptr_symtab,
        _num_syms,
        size_opt_hdr,
        characteristics,
    ) = struct.unpack_from("<HHIIIHH", data, coff_off)

    check(
        machine == IMAGE_FILE_MACHINE_ARM64,
        f"Machine == 0x{machine:04X} (expected 0xAA64 ARM64)",
    )

    # 3. Optional Header (PE32+)
    opt_off = coff_off + 20
    if opt_off + size_opt_hdr > len(data) or size_opt_hdr < 112:
        check(False, f"Optional header truncated (size={size_opt_hdr})")
        return 1

    (magic,) = struct.unpack_from("<H", data, opt_off)
    check(
        magic == IMAGE_NT_OPTIONAL_HDR64_MAGIC,
        f"OptionalHeader.Magic == 0x{magic:04X} (expected 0x020B PE32+)",
    )

    checksum_off = opt_off + 64
    (header_checksum, subsystem, _dll_chars) = struct.unpack_from("<IHH", data, checksum_off)
    check(
        subsystem == IMAGE_SUBSYSTEM_NATIVE,
        f"Subsystem == {subsystem} (expected 1 IMAGE_SUBSYSTEM_NATIVE)",
    )

    computed_checksum = compute_pe_checksum(data, checksum_off)
    check(
        header_checksum != 0 and header_checksum == computed_checksum,
        f"PE CheckSum == 0x{header_checksum:08X} (computed 0x{computed_checksum:08X}, non-zero)",
    )

    (num_rva_and_sizes,) = struct.unpack_from("<I", data, opt_off + 108)
    dd_off = opt_off + 112
    data_dirs: List[Tuple[int, int]] = []
    for i in range(min(num_rva_and_sizes, 16)):
        if dd_off + (i + 1) * 8 <= opt_off + size_opt_hdr:
            data_dirs.append(struct.unpack_from("<II", data, dd_off + i * 8))

    # 4. Certificate Table (DataDirectory[4]) must be 0/0 (unsigned)
    if len(data_dirs) > 4:
        cert_rva, cert_size = data_dirs[4]
        check(
            cert_rva == 0 and cert_size == 0,
            f"Certificate Table (DataDirectory[4]) RVA=0x{cert_rva:X}, Size={cert_size} (expected 0/0 unsigned)",
        )
    else:
        check(False, "DataDirectory[4] missing")

    # 5. Parse Section Headers
    sec_off = opt_off + size_opt_hdr
    sections: List[Section] = []
    for i in range(num_sections):
        off = sec_off + i * 40
        if off + 40 > len(data):
            break
        raw_name = data[off : off + 8]
        name = raw_name.split(b"\x00", 1)[0].decode("ascii", errors="replace")
        vsize, va, raw_size, raw_ptr, _rel, _ln, _nrel, _nln, schars = struct.unpack_from(
            "<IIIIIIHHI", data, off + 8
        )
        sections.append(Section(name, vsize, va, raw_size, raw_ptr, schars))

    # 6. Import Directory (DataDirectory[1])
    if len(data_dirs) > 1:
        imp_rva, imp_size = data_dirs[1]
        try:
            imports = parse_imports(data, imp_rva, imp_size, sections)
        except ValueError as exc:
            check(False, f"Import Directory parse error: {exc}")
            imports = {}

        imported_dlls = list(imports.keys())
        imported_lower = {d.lower() for d in imported_dlls}
        unexpected = sorted(imported_lower - ALLOWED_IMPORT_DLLS)

        check(
            len(imported_dlls) > 0 and len(unexpected) == 0 and "ntoskrnl.exe" in imported_lower,
            f"Imported DLLs == {imported_dlls} (allowed: ntoskrnl.exe, HAL.dll only)",
        )

        ntos_funcs: List[str] = []
        for dll, funcs in imports.items():
            if dll.lower() == "ntoskrnl.exe":
                ntos_funcs.extend(funcs)

        check(
            REQUIRED_NTOS_IMPORT in ntos_funcs,
            f"{REQUIRED_NTOS_IMPORT} imported from ntoskrnl.exe ({len(ntos_funcs)} total ntoskrnl imports)",
        )
    else:
        check(False, "Import Directory (DataDirectory[1]) missing")

    # 7. Optional PDB public symbol check via llvm-pdbutil
    pdb_path: Optional[Path] = None
    if args.pdb:
        pdb_path = Path(args.pdb)
    else:
        for candidate in (
            sys_path.with_name("elishpep.pdb"),
            sys_path.with_suffix(".pdb"),
        ):
            if candidate.is_file():
                pdb_path = candidate
                break

    pdbutil = find_llvm_pdbutil()
    if pdb_path and pdb_path.is_file():
        if pdbutil:
            try:
                ok, missing = verify_pdb_symbols(pdb_path, pdbutil)
                check(
                    ok,
                    f"PDB public symbols in {pdb_path.name} (missing: {missing if missing else 'none'})",
                )
            except RuntimeError as exc:
                check(False, f"PDB check error: {exc}")
        else:
            print(f"[INFO] llvm-pdbutil.exe not found; skipping PDB check for {pdb_path}")
    else:
        print("[INFO] No .pdb file found; skipping PDB symbol check")

    # Optional .map presence info
    map_path = Path(args.map) if args.map else sys_path.with_name("elishpep.map")
    if map_path.is_file():
        print(f"[INFO] Map file present: {map_path} ({map_path.stat().st_size} bytes)")

    print("-" * 64)
    if failures:
        print(f"RESULT: FAIL ({len(failures)} check(s) failed)")
        return 1

    print("RESULT: PASS (all checks passed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
