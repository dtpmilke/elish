"""Compare the known good-enough pre-clean chain with the current E190 chain."""
from pathlib import Path
import hashlib, runpy, pefile
r=Path(r'C:\elish-pc')
w=r/'work'
old=w/'tasks/clean-install-20261206/driver-backup'
current=w/'dev/signed'
files={
 'PRE_CLEAN_PEP':(next(old.glob('qcpep.*/qcpep8250.sys')),'698b8b7fb17f59640358e8b8f7244c244ec31eb6a57628bc44584fd368381178'),
 'CURRENT_PEP':(current/'qcpep8250-lpi.sys','167ca99636e9a955d2249e423009c1787026bdb756ebd1bd289ea3041a06d648'),
 'MERGED_PEP':(current/'qcpep8250-merged.sys','1efb8e22ba9c9f6e360868a6662062668b8663d987b012645b0d843a27e48a13'),
 'QCDX':(next(old.glob('qcdx*/qcdxkm8250.sys')),'30d72e11dc727bf30cd55786f6908720338bcea988383e924cee0f9b446f26b6'),
 'QCSMMU':(next(old.glob('qcsmmu*/qcsmmu8250.sys')),'9324e50e1a5980b27134da1c60dc4d4bd2add34fca1f8f2a5073a862fd8674ad'),
}
mem={}
for name,(path,digest) in files.items():
 data=path.read_bytes()
 assert hashlib.sha256(data).hexdigest()==digest, name
 print(name,digest)
 if 'PEP' in name:mem[name]=pefile.PE(data=data,fast_load=True).get_memory_mapped_image()
for a,b,n in [('CURRENT_PEP','PRE_CLEAN_PEP',121),('CURRENT_PEP','MERGED_PEP',19),('PRE_CLEAN_PEP','MERGED_PEP',102)]:
 x,y=mem[a],mem[b]
 assert len(x)==len(y)
 diffs=[i for i,(u,v) in enumerate(zip(x,y)) if i>=0x1000 and u!=v]
 assert len(diffs)==n,(a,b,len(diffs))
 print(f'{a} -> {b}: mapped-image changed bytes outside PE header={n}')
for n,addr in [('ICB_B2',0x12f0b0),('ICB_QOS',0x1315b8),('GEM_NOC_BASE',0x1c5bf8)]:
 x,y,z=(mem[k][addr:addr+(8 if n=='GEM_NOC_BASE' else 4)] for k in ('CURRENT_PEP','PRE_CLEAN_PEP','MERGED_PEP'))
 assert x!=y and y==z
 print(n,x.hex(),y.hex())
m=runpy.run_path(str(w/'tasks/a650-v07/uefi-power/check.py'))
f=m['images']; orig=m['IMAGE']
_,a=f()
f.__globals__.update(IMAGE=orig.with_name(orig.stem+'-bdfsid.img'),SHA256='b635aaca79b5c25d79bf10758851a70a8eb2db7f74bc019fd1e0731e71d3fec2')
_,b=f()
sa=list(m['sections'](a)); sb=list(m['sections'](b))
assert len(sa)==len(sb)==110
changed=[]
for i,j in zip(sa,sb):
 assert i[:4]==j[:4]
 if a[i[2]+24:i[3]]!=b[j[2]+24:j[3]]:changed.append(i[0])
assert changed==['SmBiosTableDxe','PcieInitDxe'],changed
print('Inner firmware differences:',','.join(changed))
print('PASS: AcpiTables, display, clocks and other FFS file bodies unchanged.')

