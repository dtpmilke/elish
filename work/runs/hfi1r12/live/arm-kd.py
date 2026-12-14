from pathlib import Path
import json
import sys
import uuid

out = Path(__file__).resolve().parent
sys.path.insert(0, str(out.parents[1]/'hfi1r11'))
import flip
from observe import Session, numbers
from plan import Point, module_base, rows

s = Session(out/'kd', Path('C:/kd'))
pe = flip.verify()
base = module_base(s.send('r pc')['Output'], s.send('lmvm qcdxkm8250')['Output'], pe)
callback, = numbers(s.send('.printf "R12CB %p", dxgkrnl!DxgNotifyInterruptCB; .echo')['Output'], 'R12CB',1)
owner = uuid.uuid4().hex
points = flip.make_points(base,owner)
points.append(Point(29,base+0x146b0,f'.printf "R12-MPO_IRQ adapter=%p thread=%p frame=%p owner={owner}", @x20,@$thread,@sp; .echo; gc'))
if rows(s.send('bl')['Output']) or callback < 0xffff800000000000:
    raise RuntimeError('unexpected entry state')
for p in points:
    word, = numbers(s.send(f'.printf "R12WORD %x", dwo(0x{p.address:x}); .echo')['Output'],'R12WORD',1)
    if word.to_bytes(4,'little') != pe.get_data(p.address-base,4):
        raise RuntimeError(f'probe mismatch {p.address-base:x}')
installed=[]
try:
    for p in points:
        s.send(p.install())
        installed.append(p)
    listing=s.send('bl')['Output']
    if not all(p.matches(listing) for p in points) or len(rows(listing)) != len(points):
        raise RuntimeError('breakpoint verification failed')
except Exception:
    listing=s.send('bl')['Output']
    for p in installed:
        if p.matches(listing):
            s.send(f'bc {p.number}')
    raise
meta=dict(base=hex(base),callback=hex(callback),owner=owner,session=s.pin,ids=[p.number for p in points])
(out/'meta.json').write_text(json.dumps(meta,indent=2))
meta['cursor']=s.send('g')['LogPos']
(out/'meta.json').write_text(json.dumps(meta,indent=2))
