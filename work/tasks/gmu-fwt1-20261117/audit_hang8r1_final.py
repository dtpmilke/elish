"""Verify saved final-run artifacts only; no device/KD/transport access."""
from pathlib import Path
import hashlib,json,sys
root=Path(__file__).resolve().parents[3]
walk=root/'work/runs/hang8r1-20261118-walk'
m=json.loads((walk/'manifest.json').read_text())
sys.path.insert(0,str(Path(__file__).resolve().parent/'buffer-review/HANG8'))
from depth1 import parse_pm4
result={'status':m['status'],'transport_calls':m['transport_calls'],'pages':[],'children':[]}
for p in m['pages']:
    data=(walk/('page-%x.bin'%p['pa'])).read_bytes()
    assert len(data)==4096 and hashlib.sha256(data).hexdigest()==p['sha256']
    result['pages'].append({'pa':hex(p['pa']),'bytes':len(data),'sha256':p['sha256']})
for c in m['depth1']['children']:
    data=(walk/c['file']).read_bytes()
    assert len(data)==c['bytes']==c['words']*4 and hashlib.sha256(data).hexdigest()==c['sha256']
    packets=parse_pm4(data,False)
    result['children'].append({'va':hex(c['va']),'bytes':len(data),'packets':len(packets),'sha256':c['sha256']})
assert m['status']=='completed' and len(result['pages'])==6 and len(result['children'])==2
print(json.dumps(result,indent=2))
