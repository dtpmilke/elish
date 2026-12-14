"""Assemble and verify the local one-shot r9 -> signed r16 -> r9 driver package."""
import argparse
import hashlib
import json
from pathlib import Path

import pefile

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "hfi1r10/package"
PACKAGE = HERE / "package/hfi1r16"
UNSIGNED = "841a4c3f43841db1bc83c6f9c861e1b7a86a12e357861267b70dd6e634d07959"
SIGNED = "dde785bc8eb26de4a57b6856cf3c8a87af8cfd9630a3d047ea0515c3f9878ee1"
ROLLBACK = "b8c2e307f09e26a35fca7690f8d31b6a4d575e8dd78000c1c3f264a5ecc7dced"
BASE_MANIFEST = "52b95d45d5472d22a6eafd363946a249b8b140000a5bf47a9fd11b473f134e6a"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, expected):
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError(f"Digest mismatch: {path}")
    return data


def verify_signed():
    unsigned = checked(HERE/"candidate/qcdxkm8250.unsigned.sys", UNSIGNED)
    signed = checked(HERE/"candidate/qcdxkm8250.signed.sys", SIGNED)
    pe = pefile.PE(data=signed, fast_load=True)
    cert = pe.OPTIONAL_HEADER.DATA_DIRECTORY[4]
    if (pe.FILE_HEADER.Machine != 0xaa64 or not pe.verify_checksum() or cert.Size < 8
            or cert.VirtualAddress < len(unsigned) or cert.VirtualAddress+cert.Size != len(signed)
            or any(signed[len(unsigned):cert.VirtualAddress])):
        raise ValueError("Invalid signed ARM64 image")
    restored = bytearray(signed[:len(unsigned)])
    for off,length in [(cert.get_file_offset(),8),(pe.OPTIONAL_HEADER.get_field_absolute_offset("CheckSum"),4)]:
        restored[off:off+length] = unsigned[off:off+length]
    if restored != unsigned:
        raise ValueError("Signing changed the executable image")
    return signed


def new_files():
    base = json.loads(checked(BASE/"manifest.json", BASE_MANIFEST))
    original = {name: checked(BASE/"hfi1r10"/name, sha) for name,sha in base["files"].items()}
    files = original.copy()
    signed = verify_signed()
    rollback = files["qcdxkm8250.r9.sys"]
    if digest(rollback) != ROLLBACK:
        raise ValueError("Rollback image mismatch")
    sha1 = hashlib.sha1(signed).hexdigest().upper().encode()
    previous = hashlib.sha1(original["qcdxkm8250.signed.sys"]).hexdigest().upper().encode()
    files["qcdxkm8250.signed.sys"] = signed
    switch = files["switch.ps1"].replace(previous,sha1).replace(b"$r10",b"$r16").replace(b"hfi1r10-",b"hfi1r16-")
    check = b"    if ((Get-FileHash -LiteralPath $Path -Algorithm SHA1)"
    switch_check = (f"    $sha256 = if ($Hash -eq $r9) {{ '{ROLLBACK}' }} else {{ '{SIGNED}' }}\n"
                    "    if ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -ne $sha256) { throw \"SHA256 mismatch: $Path\" }\n").encode()
    files["switch.ps1"] = switch.replace(check, switch_check+check)
    prep = files["autostart-prep.ps1"].replace(previous,sha1).replace(b"r10 ",b"r16 ")
    check = b"$h = (Get-FileHash -Algorithm SHA1"
    prep_check = f"if ((Get-FileHash -Algorithm SHA256 -LiteralPath $sys).Hash -ne '{SIGNED}') {{ throw 'Installed r16 SHA256 mismatch' }}\n".encode()
    files["autostart-prep.ps1"] = prep.replace(check,prep_check+check)
    for name in ("apply.ps1","rollback.ps1"):
        for dep in ("switch.ps1","autostart-prep.ps1"):
            files[name] = files[name].replace(digest(original[dep]).encode(),digest(files[dep]).encode())
    prep_hash = digest(files["autostart-prep.ps1"])
    guard = f"if ((Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'autostart-prep.ps1') -Algorithm SHA256).Hash -ne '{prep_hash}') {{ throw 'Prep script changed' }}".encode()
    for name in ("arm-control.ps1","rollback.ps1","end.ps1"):
        line = files[name].splitlines(keepends=True)[0]
        files[name] = files[name].replace(line,line+guard+b"\n",1)
    return files


def build(verify_only):
    files = new_files()
    manifests = dict(signed_sha256=SIGNED, rollback_sha256=ROLLBACK, signature_only=True,
                     files={name:digest(data) for name,data in files.items()})
    manifest = PACKAGE.parent/"manifest.json"
    if verify_only:
        if set(f.name for f in PACKAGE.iterdir()) != set(files) or json.loads(manifest.read_bytes()) != manifests:
            raise ValueError("Package inventory or manifest mismatch")
        for name,data in files.items():
            checked(PACKAGE/name,digest(data))
    else:
        PACKAGE.mkdir(parents=True,exist_ok=True)
        for name,data in files.items():
            (PACKAGE/name).write_bytes(data)
        manifest.write_text(json.dumps(manifests,indent=2)+"\n",encoding="utf-8")
    return manifests


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--verify-only",action="store_true")
    print(json.dumps(build(cli.parse_args().verify_only),indent=2))
