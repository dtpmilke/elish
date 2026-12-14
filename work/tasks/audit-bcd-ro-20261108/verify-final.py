from pathlib import Path
import json,hashlib,re,struct
r=Path('C:/elish-pc'); d=r/'work/tasks/audit-bcd-ro-20261108'; a=r/'work/runs/hive-20261108-afterboot';b=r/'work/runs/boot2-20261108/out2'
j=json.loads((d/'coordinator-verification.json').read_text(encoding='utf8'));cur=j['bcd'][str(a/'BCD')]
guid='{69680f4d-d8d9-11f1-a795-000000005aad}'
print('DEBUG_OBJECT_EXISTS',any(k.startswith('\\Objects\\'+guid+'\\') for k in cur))
for k,v in cur.items():
 if k.endswith(('\\250000e0\\Element','\\16000009\\Element')):print('POLICY',k,v)
t=(b/'ntbtlog.txt').read_bytes().decode('utf-16',errors='replace')
print('LAST_NTBTLOG_DATES',re.findall(r'(?m)^.*\b\d{1,2}\s+\d{1,2}\s+20\d{2}\s+\d{2}:\d{2}:\d{2}\.\d+.*$',t)[-3:])
for p in [a/'SYSTEM.after',a/'SYSTEM.v2',b/'SYSTEM.boot2']:
 raw=p.read_bytes();print('HIVE_HEADER',str(p), 'sequence',struct.unpack_from('<II',raw,4),'lastwritten',raw[12:20].hex())
for p in [a/'BCD',a/'BCD.before-bootseq']:
 expected=next(x['sha256'] for x in j['files'] if x['path']==str(p));assert hashlib.sha256(p.read_bytes()).hexdigest()==expected
print('BCD_HASHES_STILL_UNCHANGED',True)
print('ORIGINAL_VALUE_DIFF_COUNT',len(j['diff']))
