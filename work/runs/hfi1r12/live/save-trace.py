from pathlib import Path
import json
import os

root=Path(__file__).resolve().parent
meta=json.loads((root/'meta.json').read_text())
st=json.loads(Path('C:/kd/status.json').read_text(encoding='utf-8-sig'))
gen,offset,birth=map(int,meta['cursor'].split(':'))
identity=[st[k] for k in ('BootId','WrapperPid','WrapperStartTicks','KdPid')]
if identity!=meta['session'] or st['LogGen']!=gen:
    raise RuntimeError('session changed')
with Path('C:/kd/out.log').open('rb') as f:
    stat=os.fstat(f.fileno())
    if stat.st_birthtime_ns//100+621355968000000000!=birth or stat.st_size<offset:
        raise RuntimeError('log changed')
    f.seek(offset)
    (root/'trace.log').write_bytes(f.read())
