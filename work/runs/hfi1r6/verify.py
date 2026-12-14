import hashlib,json
from pathlib import Path
r=Path(__file__).resolve().parent
c=r/'capture'
out=json.loads((c/'result.json').read_text())
assert out['status']=='COMPLETE' and out['accepted_steps']==list(range(1,10))
sizes={'H':7168,'waiter':56,'hfi-q118':144,'hfi-q120obj':256,'hfi-qdata':12288,'gmu-log':16384}
assert len(out['blobs'])==len(sizes) and {x['name'] for x in out['blobs']}==set(sizes)
import psutil
pins=json.loads((r/'runtime.json').read_text())
cwd=Path(psutil.Process(pins['kd_pid']).cwd())
for row in out['blobs']:
    name=row['name']
    archive=Path(row['path'])
    data=archive.read_bytes()
    assert len(data)==sizes[name]==row['bytes'] and data==(cwd/archive.name).read_bytes()
    assert hashlib.sha256(data).hexdigest()==row['sha256']
anchor=json.loads((c/'anchor.json').read_text())
for i in range(1,10):
    for phase in ['pre','post']:
        state=json.loads((c/f'{i:02d}-{phase}.json').read_text())
        assert state['stopped'] and not state['pending'] and state['history_proven']
        for key in ['boot_id','session','module_incarnation','break_since']:
            assert anchor[key]==state[key]
print(json.dumps(out['blobs'],indent=2))


