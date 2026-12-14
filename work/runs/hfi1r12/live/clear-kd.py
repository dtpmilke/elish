from pathlib import Path
import sys
import json
out=Path(__file__).resolve().parent
sys.path.insert(0,str(out.parents[1]/'hfi1r11'))
import flip
from observe import Session
from plan import rows
m=json.loads((out/'meta.json').read_text())
folder=out/'clear'
folder.mkdir(exist_ok=False)
s=Session(folder,Path('C:/kd'))
if list(s.pin)!=m['session']: raise RuntimeError('session mismatch')
listing=rows(s.send('bl')['Output'])
base=int(m['base'],16)
addrs={p.number:p.address for p in flip.make_points(base,m['owner'])}
addrs[29]=base+0x146b0
if set(listing)!=set(addrs):raise RuntimeError('inventory changed')
for i,(_,line) in listing.items():
    if m['owner'] not in line or int(line.split()[0].replace(chr(96),''),16)!=addrs[i]:
        raise RuntimeError('ownership changed')
s.send('bc '+' '.join(map(str,sorted(addrs))))
if rows(s.send('bl')['Output']):raise RuntimeError('cleanup incomplete')
s.send('g')
