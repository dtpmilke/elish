from power import decode,compare,here,UUID,struct,json

model=json.loads((here/'pmcl.json').read_text())
sample=json.loads((here/'gpu.json').read_text())['snapshots'][0]['components']
rows=[]
for c in sample:
    i=c['index']
    desc=struct.pack('<QIIII',1,i,c['type'],c['type_id'],c['count'])
    desc+=UUID(c['guid']).bytes_le+(c['name']+chr(0)).encode('utf-16-le')
    rows.append((0,0,222,desc+struct.pack('<IIQ',c['flags'],c['current'],c['tolerance'])))
    for f,l,r,p in c['states']:
        rows.append((0,0,223,struct.pack('<QIIIQQ',1,i,f,p,l,r)))

def verify(r):
    data=decode(r)
    if len(data)!=1:
        raise ValueError('wrong snapshot count')
    compare(data[0]['components'],model)

verify(rows)
bad=[rows[:-1],rows[1:],rows[:1]+rows[2:],rows[:2]+rows[1:]]
for n,offset in [(0,24),(0,40),(1,0),(1,16),(1,20),(1,28)]:
    altered=rows.copy()
    t,v,e,b=altered[n]
    altered[n]=(t,v,e,b[:offset]+bytes([b[offset]^1])+b[offset+1:])
    bad.append(altered)
bad.append([(0,1,222,rows[0][3])]+rows[1:])
for r in bad:
    try:
        verify(r)
    except ValueError:
        continue
    raise AssertionError('invalid trace accepted')
print('PASS',len(bad),'malformed ETW inputs rejected')
