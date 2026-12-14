"""Verify signed retention candidate and derive the previously reviewed gates."""
from pathlib import Path
import hashlib
import json
import pefile

here=Path(__file__).resolve().parent
out=here/'retention-candidate'
a=(out/'qcdxkm8250.unsigned.sys').read_bytes()
b=(out/'qcdxkm8250.signed.sys').read_bytes()
assert hashlib.sha256(a).hexdigest()=='3c010c9c48591a48c682d1e8101ef82c9cba2b989c04b5ede4211b7c897e5942'
pa,pb=pefile.PE(data=a),pefile.PE(data=b)
checksum=pa.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum')
security=pa.OPTIONAL_HEADER.DATA_DIRECTORY[4].get_file_offset()
cert=pb.OPTIONAL_HEADER.DATA_DIRECTORY[4]
assert cert.VirtualAddress>=len(a) and cert.VirtualAddress+cert.Size==len(b)
assert not any(b[len(a):cert.VirtualAddress])
assert all(checksum<=i<checksum+4 or security<=i<security+8 for i,(x,y) in enumerate(zip(a,b)) if x!=y)
assert pb.verify_checksum()
signed_sha1=hashlib.sha1(b).hexdigest().upper()
assert signed_sha1=='15126214522C035B7BA9B92EEED19BCB45112DF9'
switch=(here/'fwt3-control/switch-control.ps1').read_text(encoding='utf-8-sig')
switch=switch.replace('61797B942C3531C1FDF5C52AB63B87F846BC2CEE',signed_sha1).replace('fwt3-','ret1-')
(out/'switch.ps1').write_text(switch,encoding='utf-8-sig')
prep=(here/'fwt3-control/fwt3-autostart-prep.ps1').read_text(encoding='utf-8-sig')
prep=prep.replace('61797B942C3531C1FDF5C52AB63B87F846BC2CEE',signed_sha1)
(out/'autostart-prep.ps1').write_text(prep,encoding='utf-8-sig')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
switch_hash,prep_hash=sha(out/'switch.ps1'),sha(out/'autostart-prep.ps1')
for file in ['arm-control.ps1','apply.ps1','rollback.ps1','end.ps1']:
    text=(here/'fwt4-control'/file).read_text(encoding='utf-8-sig')
    text=text.replace('364e656ede4a3f3963985d3831302f8ff0e6b5c7115f1d348dd4157cb8428001',switch_hash)
    text=text.replace('17b3b61eefd776ca8a0c54728b3f677b6c906bc0be40905cd88dc39426f2cdc0',prep_hash)
    (out/file).write_text(text,encoding='utf-8-sig')
manifest={'signed_sha1':signed_sha1,'signed_sha256':hashlib.sha256(b).hexdigest(),
          'signature_only_diff':True,'switch_sha256':switch_hash,'prep_sha256':prep_hash,
          'unsigned_sha256':hashlib.sha256(a).hexdigest()}
(out/'SIGNED.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest,indent=2))
