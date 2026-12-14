import sys,re
sys.path.insert(0,'.')
from gen import PE
p=PE(sys.argv[1]); out=sys.argv[2]
b=p.B
def rva(off):
    for n,va,vsz,rsz,rp,ch in p.secs:
        if rp<=off<rp+rsz: return va+off-rp,n
    return None,None
res=[]
for m in re.finditer(rb'[\x20-\x7e]{4,}',b):
    r,n=rva(m.start())
    if r is not None: res.append((r,'A',n,m.group().decode()))
for m in re.finditer(rb'(?:[\x20-\x7e]\x00){4,}',b):
    r,n=rva(m.start())
    if r is not None: res.append((r,'W',n,m.group().decode('utf-16le')))
res.sort()
open(out,'w',encoding='utf-8').write('\n'.join('%x %s %s %s'%r for r in res))
print(len(res),[(n,hex(va),hex(rp)) for n,va,vsz,rsz,rp,ch in p.secs])
