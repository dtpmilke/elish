"""Verify signature-only changes and derive strict existing deployment recipes."""
from pathlib import Path
import hashlib
import json
import pefile

here = Path(__file__).resolve().parent
root = here.parents[2]
sha1 = lambda b: hashlib.sha1(b).hexdigest().upper()
sha256 = lambda b: hashlib.sha256(b).hexdigest()
reports = {}
for variant in ['control', 'journal']:
    directory = here / ('fwt4-' + variant)
    before = (directory/'qcdxkm8250.unsigned.sys').read_bytes()
    after = (directory/'qcdxkm8250.signed.sys').read_bytes()
    unsigned = pefile.PE(data=before)
    signed = pefile.PE(data=after)
    checksum = unsigned.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum')
    security = unsigned.OPTIONAL_HEADER.DATA_DIRECTORY[4].get_file_offset()
    assert unsigned.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size == 0
    cert = signed.OPTIONAL_HEADER.DATA_DIRECTORY[4]
    assert cert.VirtualAddress >= len(before) and cert.VirtualAddress+cert.Size == len(after)
    assert not any(after[len(before):cert.VirtualAddress])
    changes = [i for i,(a,b) in enumerate(zip(before,after)) if a != b]
    assert all(checksum <= i < checksum+4 or security <= i < security+8 for i in changes)
    assert signed.verify_checksum()
    expected = sha1(after)
    switch = (here/'fwt3-control/switch-control.ps1').read_text(encoding='utf-8-sig')
    assert switch.count("$fwt3 = '61797B942C3531C1FDF5C52AB63B87F846BC2CEE'") == 1
    switch = switch.replace('61797B942C3531C1FDF5C52AB63B87F846BC2CEE', expected).replace('fwt3-', 'fwt4-'+variant+'-')
    (directory/'switch.ps1').write_text(switch, encoding='utf-8-sig')
    prep = (here/'fwt3-control/fwt3-autostart-prep.ps1').read_text(encoding='utf-8-sig')
    assert prep.count("$SHA_DRV = '61797B942C3531C1FDF5C52AB63B87F846BC2CEE'") == 1
    prep = prep.replace('61797B942C3531C1FDF5C52AB63B87F846BC2CEE', expected)
    (directory/'autostart-prep.ps1').write_text(prep, encoding='utf-8-sig')
    arm = (here/'fwt3-control/arm-control.ps1').read_text(encoding='utf-8-sig')
    arm = arm.replace('fwt3-autostart-prep.ps1', 'autostart-prep.ps1')
    (directory/'arm-control.ps1').write_text(arm, encoding='utf-8-sig')
    reports[variant] = {
        'signed_sha1': expected, 'signed_sha256': sha256(after), 'unsigned_sha256': sha256(before),
        'signature_only_diff': True, 'changed_original_bytes': len(changes),
        'certificate_offset': cert.VirtualAddress, 'certificate_size': cert.Size,
        'switch_sha256': sha256((directory/'switch.ps1').read_bytes()),
        'prep_sha256': sha256((directory/'autostart-prep.ps1').read_bytes()),
    }
(here/'FWT4-SIGNED.json').write_text(json.dumps(reports,indent=2)+'\n')
print(json.dumps(reports,indent=2))
