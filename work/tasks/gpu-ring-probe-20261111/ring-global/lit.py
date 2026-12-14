import struct,re
d=open('C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys','rb').read()
secs=[('.rdata',1351680,1344512,340992),('.data',1695744,1685504,165888),('PAGE',2482176,1875968,1013760),('.text',8192,1536,1342976)]
for nm,va,ro,rs in secs:
    for o in range(ro,ro+rs-7,4 if nm!='.text' else 4):
        v=struct.unpack_from('<Q',d,o)[0]
        if 0x1401c6b7c<=v<0x1401c6c80: print('lit',nm,hex(va+o-ro),hex(v))
# part5
dis={}
rx=re.compile(r'^\s*([0-9a-f]+):\s+[0-9a-f]{8}\s+(.*)$')
want=set()
import subprocess
recs=[0x2b5468,0x188b8,0x2b6144,0x2b63c4,0x2b9ac0,0x2acc4c,0x2acc8c,0x29c6d8,0x2941ec,0x2947f8]
need={0x140000000+r-4 for r in recs}
for ln in open('C:/elish-pc/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt',encoding='utf-8',errors='replace'):
    m=rx.match(ln)
    if m and int(m.group(1),16) in need: print(ln.strip()[:100])
# wrapper callers count
cnt={}
for ln in open('C:/elish-pc/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt',encoding='utf-8',errors='replace'):
    m=re.search(r'\sbl?\s+0x1400109(20|60|a0)\b',ln)
    if m: cnt[m.group(1)]=cnt.get(m.group(1),0)+1
print(cnt)
