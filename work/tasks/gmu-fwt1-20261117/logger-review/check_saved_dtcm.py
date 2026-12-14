from pathlib import Path
import struct,hashlib,json
root=Path(__file__).resolve().parents[4];out=[]
for tag in ('ret1-20261118','fwt4a-20261118','fwt4b-post-20261118','fwt3c-20261118'):
 p=root/'work/runs'/f'{tag}-ring-hfi-l0.bin'
 if not p.exists():continue
 b=p.read_bytes();assert len(b)==0x2800
 rows=[]
 for o in range(0,len(b),40):
  v=struct.unpack_from('<10I',b,o)
  if v[-1] in (0x77c,0x783,0x497,0x2012,0x202d):rows.append({'offset':hex(o),'words':[hex(x) for x in v]})
 print(tag,hashlib.sha256(b).hexdigest(),'hits',json.dumps(rows))
 out.append({'tag':tag,'sha256':hashlib.sha256(b).hexdigest(),'hits':rows})
(Path(__file__).resolve().parent/'saved-dtcm-rows.json').write_text(json.dumps(out,indent=2)+'\n')
