"""Read-only Windows reference inventory; filenames do not establish GPU support."""
from pathlib import Path
import hashlib
import json
import pefile

here=Path(__file__).resolve().parent
root=here.parents[2]
paths=[
    root/'data/xe/elish-gpu/ref/qcdxkm8250.sys',
    root/'data/xe/elish-gpu/ref/hana-8150/Drivers/Graphics/DXKM/qcdxkm8150.sys',
    root/'data/xe/elish-gpu/ref/hana-8150/Drivers/Graphics/DXKM/qcdxkmrs38150.sys',
    root/'data/xe/elish-gpu/ref/hana-8150/Drivers/Graphics/DXKM/qcdxkmrs48150.sys',
    root/'data/xe/elish-gpu/ref/hana-8150/Drivers/Graphics/DXKM/qcdxkmrs58150.sys',
    root/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys',
]
rows=[]
for path in paths:
    data=path.read_bytes()
    pe=pefile.PE(data=data)
    versions=[]
    for group in getattr(pe,'FileInfo',[]):
        for entry in group:
            if getattr(entry,'Key',b'')==b'StringFileInfo':
                for table in entry.StringTable:
                    versions.append({k.decode(errors='replace'):v.decode(errors='replace') for k,v in table.entries.items()})
    rows.append({'file':str(path.relative_to(root)),'size':len(data),'sha1':hashlib.sha1(data).hexdigest(),
                 'sha256':hashlib.sha256(data).hexdigest(),'machine':hex(pe.FILE_HEADER.Machine),
                 'version_resources':versions})
print(json.dumps({'references':rows,
 '8250_named_equals_8150_named':paths[0].read_bytes()==paths[1].read_bytes(),
 'limits':['Static inventory only; a filename does not prove native A650 support.',
           'Working A640 runtime is a user-supplied reference, not a live A640 trace in this session.',
           'p1x is modified Windows reference, not a native A650 source implementation.']},indent=2))
