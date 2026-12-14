from pathlib import Path
import struct,json,hashlib
D=Path(__file__).resolve().parent
files=[D.parent/'esp-readback-20261108'/n for n in ['ESP-BCD','ESP-BCD.LOG','ESP-BCD.LOG1','ESP-BCD.LOG2']]+[D.parent/'bcd-local-fix-20261108'/n for n in ['BCD.fixed','BCD.fixed.LOG','BCD.fixed.LOG1','BCD.fixed.LOG2']]
result=[]
for p in files:
    b=p.read_bytes();r={'path':str(p),'size':len(b),'sha256':hashlib.sha256(b).hexdigest(),'signature':b[:4].hex()}
    if b[:4]==b'regf' and len(b)>=512:
        r.update(seq1=struct.unpack_from('<I',b,4)[0],seq2=struct.unpack_from('<I',b,8)[0],file_type=struct.unpack_from('<I',b,28)[0],hbins_size=struct.unpack_from('<I',b,40)[0])
    result.append(r)
(D/'hive-headers.json').write_text(json.dumps(result,indent=2),encoding='utf8');print(json.dumps(result,indent=2))
