import json
import sys
from pathlib import Path
out=Path(__file__).resolve().parent
sys.path.insert(0,str(out.parents[1]/'hfi1r11'))
import flip
from plan import Point, rows
from observe import Session
m=json.loads((out/'meta.json').read_text())
d=out/'gate'
d.mkdir(exist_ok=False)
s=Session(d,Path('C:/kd'))
if list(s.pin)!=m['session']: raise RuntimeError('session changed')
base=int(m['base'],16)
points=flip.make_points(base,m['owner'])
listing=s.send('bl')['Output']
if set(rows(listing))!=set(m['ids']) or not all(p.matches(listing) for p in points): raise RuntimeError('unexpected inventory')
for p in points:
    body=p.body.removesuffix('; gc')
    if p.number==22:
        body += '; r @$t18=@x9; be 26 27 28 29'
    elif p.number==26:
        body += '; r @$t19=@x8'
    elif p.number==28:
        body += '; .if ((dwo(@sp+0x98) == 0xa) & (@$t18 == @$t19)) { bd 26 27 28 29 }'
    else:
        continue
    replacement=Point(p.number,p.address,body+'; gc')
    s.send(f'bc {p.number}')
    s.send(replacement.install())
    if not replacement.matches(s.send('bl')['Output']): raise RuntimeError('conditional probe not verified')
s.send('bd 26 27 28 29')
s.send('bl')
s.send('g')
