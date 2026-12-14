"""Prepare the local r9 -> r10 switch package with the exact r9 rollback image."""
from hashlib import sha1, sha256
import json

from plan import DIGEST, HERE, IMAGE, image

R9 = HERE.parent / 'hfi1r9'
R9_SHA256 = 'b8c2e307f09e26a35fca7690f8d31b6a4d575e8dd78000c1c3f264a5ecc7dced'
PACKAGE = HERE / 'package/hfi1r10'


def replace(data, old, new, count):
    if data.count(old) != count:
        raise ValueError(f'unexpected template at {old!r}')
    return data.replace(old, new)


def build():
    image()
    old = (R9 / 'candidate/qcdxkm8250.signed.sys').read_bytes()
    if sha256(old).hexdigest() != R9_SHA256:
        raise ValueError('r9 rollback image mismatch')
    new = IMAGE.read_bytes()
    if sha256(new).hexdigest() != DIGEST:
        raise ValueError('r10 package image mismatch')
    old_sha1 = sha1(old).hexdigest().upper().encode()
    new_sha1 = sha1(new).hexdigest().upper().encode()
    tmpl = R9 / 'live/hfi1r9'
    files = {name: (tmpl/name).read_bytes() for name in
             ('switch.ps1','autostart-prep.ps1','apply.ps1','rollback.ps1','end.ps1','arm-control.ps1')}
    original = files.copy()
    switch = replace(files['switch.ps1'], old_sha1, new_sha1, 1)
    switch = replace(switch, b'1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931', old_sha1, 1)
    files['switch.ps1'] = switch.replace(b'$p1x',b'$r9').replace(b'$fwt3',b'$r10').replace(b'hfi1r9-',b'hfi1r10-')
    prep = replace(files['autostart-prep.ps1'], old_sha1, new_sha1, 1)
    prep = replace(prep,'# FWT2 завершён: безопасная база p1x'.encode(),b'# signed r10 retry fix',1)
    files['autostart-prep.ps1'] = prep.replace(b'p1x $h',b'r10 $h')
    for name in ('apply.ps1','rollback.ps1'):
        for dependency in (('switch.ps1','autostart-prep.ps1') if name=='apply.ps1' else ('switch.ps1',)):
            files[name] = replace(files[name],sha256(original[dependency]).hexdigest().encode(),
                                  sha256(files[dependency]).hexdigest().encode(),1)
    files['rollback.ps1'] = replace(files['rollback.ps1'],b"'p1x.sys'",b"'qcdxkm8250.r9.sys'",1)
    files['qcdxkm8250.r9.sys'] = old
    files['qcdxkm8250.signed.sys'] = new
    PACKAGE.mkdir(parents=True,exist_ok=True)
    for name,data in files.items():
        (PACKAGE/name).write_bytes(data)
    launcher = (R9/'service.ps1').read_bytes()
    launcher = replace(launcher,b'live/hfi1r9',b'package/hfi1r10',1)
    launcher = replace(launcher,b'C:/elish/pkg/hfi1r9',b'C:/elish/pkg/hfi1r10',1)
    (HERE/'service.ps1').write_bytes(launcher)
    report=dict(source_sha256=R9_SHA256, driver_sha256=DIGEST,
                files={name:sha256(data).hexdigest() for name,data in files.items()})
    (PACKAGE.parent/'manifest.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return report


if __name__=='__main__':
    print(json.dumps(build(),indent=2))
