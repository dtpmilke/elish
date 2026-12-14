import sys,pickle; sys.path.insert(0,'.')
from pex import *
rs=[s for s in SECS if s[0]=='.reloc'][0]
o=rs[4]; end=o+rs[2]
PR={}  # code target -> [data loc rva]
n=0
while o<end:
    pg,sz=struct.unpack_from('<II',B,o)
    if sz==0: break
    for k in range((sz-8)//2):
        e=struct.unpack_from('<H',B,o+8+2*k)[0]
        t=e>>12; off=e&0xfff
        if t==10:  # DIR64
            loc=pg+off
            try:
                v=struct.unpack_from('<Q',B,r2o(loc))[0]
            except Exception: continue
            rva=v-IMGBASE
            if sec_of(rva) in ('.text','PAGE','INIT'):
                PR.setdefault(rva,[]).append(loc); n+=1
    o+=sz
pickle.dump(PR,open('pr.pkl','wb'))
print(n,len(PR))
