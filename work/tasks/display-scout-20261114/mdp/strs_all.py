import sys,re
sys.path.insert(0,'C:/elish-pc/work/tasks/display-scout-20261114/mdp')
from pex import *
out=[]
for n,va,vsz,rsz,rp,ch in SECS:
    d=B[rp:rp+min(vsz,rsz)]
    for m in re.finditer(rb'(?:[\x20-\x7e]\x00){5,}',d):
        s=m.group().decode('utf-16le')
        out.append((va+m.start(),'W',s))
    for m in re.finditer(rb'[\x20-\x7e]{6,}',d):
        out.append((va+m.start(),'A',m.group().decode('ascii')))
with open('C:/elish-pc/work/tasks/display-scout-20261114/mdp/strings_p1k.txt','w',encoding='utf-8') as f:
    for a,k,s in sorted(out): f.write('%x %s %s %s\n'%(a,k,sec_of(a),s))
print(len(out))
