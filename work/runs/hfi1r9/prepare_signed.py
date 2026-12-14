"""Bind r9 deployment, rollback and queue capture to the signed test image."""
from pathlib import Path
import json
import shutil
import hashlib

import pefile
from check_candidate import audit, check

R = Path(__file__).resolve().parent
T = R.parents[1] / 'tasks/gmu-fwt1-20261117'
PACKAGE = R / 'live' / 'hfi1r9'
SIGNED = R / 'candidate/qcdxkm8250.signed.sys'
SIGNED_SHA = 'b8c2e307f09e26a35fca7690f8d31b6a4d575e8dd78000c1c3f264a5ecc7dced'


def verify():
    audit()
    src = (R / 'candidate/qcdxkm8250.unsigned.sys').read_bytes()
    data = SIGNED.read_bytes()
    pe = pefile.PE(data=data)
    cert = pe.OPTIONAL_HEADER.DATA_DIRECTORY[4]
    check(hashlib.sha256(data).hexdigest() == SIGNED_SHA and pe.verify_checksum(), 'signed PE identity')
    check(cert.VirtualAddress >= len(src) and cert.VirtualAddress+cert.Size == len(data)
          and not any(data[len(src):cert.VirtualAddress]), 'certificate extent')
    stripped = bytearray(data[:len(src)])
    for offset, size in [(cert.get_file_offset(), 8), (pe.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum'), 4)]:
        stripped[offset:offset+size] = src[offset:offset+size]
    check(stripped == src, 'signature-only comparison')
    return hashlib.sha1(data).hexdigest().upper()


def main():
    sha1 = verify()
    PACKAGE.mkdir(parents=True, exist_ok=True)
    template = T / 'fwt4-journal'
    old = 'F928E9904AA48FDECD2010069BFD94B99619A8F9'
    replacements = {old: sha1, 'fwt4-journal-stage': 'hfi1r9-stage', 'qcdxkm8250-fwt4-journal-': 'qcdxkm8250-hfi1r9-'}
    for name in ['switch.ps1', 'autostart-prep.ps1', 'apply.ps1', 'rollback.ps1', 'end.ps1', 'arm-control.ps1']:
        source = (template/name).read_bytes()
        output = source
        for search, replace in replacements.items():
            output = output.replace(search.encode(), replace.encode())
        (PACKAGE/name).write_bytes(output)
        replacements[hashlib.sha256(source).hexdigest()] = hashlib.sha256(output).hexdigest()
    shutil.copyfile(SIGNED, PACKAGE/'qcdxkm8250.signed.sys')
    base = R.parents[1]/'dev/signed/qcdxkm8250-s4a-p1x.sys'
    check(hashlib.sha256(base.read_bytes()).hexdigest() == '00c52ca3325deba86d59d3c76eb35e342872a5ccae65a4576801c991c670e507', 'rollback image')
    shutil.copyfile(base, PACKAGE/'p1x.sys')
    pins = dict(driver_sha1=sha1, driver_sha256=SIGNED_SHA, signature_only=True,
                firmware_sha256=json.loads((R/'candidate/manifest.json').read_text())['firmware_sha256'])
    (PACKAGE.parent/'signed-pins.json').write_text(json.dumps(pins, indent=2))
    print(json.dumps(pins))


if __name__ == '__main__':
    main()
