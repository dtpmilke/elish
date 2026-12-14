import sys,struct
d=open(sys.argv[1],'rb').read()
pe=struct.unpack_from('<I',d,0x3c)[0];ns=struct.unpack_from('<H',d,pe+6)[0];so=struct.unpack_from('<H',d,pe+20)[0]
secs=[]
for i in range(ns):
    o=pe+24+so+40*i;n=d[o:o+8].rstrip(b'\0').decode();vs,va,rs,ra=struct.unpack_from('<IIII',d,o+8);ch=struct.unpack_from('<I',d,o+36)[0];secs.append((n,va,vs,ra,rs,ch))
def f2o(rva):
    for n,va,vs,ra,rs,ch in secs:
        if va<=rva<va+rs: return ra+rva-va
pd=[s for s in secs if s[0]=='.pdata'][0]
# pdata ARM64: begin rva, unwind data; packed if flag bits
fr=[]
po=pd[3]
for k in range(pd[2]//8):
    b,u=struct.unpack_from('<II',d,po+8*k)
    if b==0: continue
    if u&3: ln=((u>>2)&0x7ff)*4
    else:
        x=struct.unpack_from('<I',d,f2o(u))[0]; ln=(x&0x3ffff)*4
    fr.append((b,b+ln))
fr.sort()
import bisect
starts=[a for a,b in fr]
def infunc(r):
    i=bisect.bisect_right(starts,r)-1
    return i>=0 and fr[i][0]<=r<fr[i][1]
minlen=int(sys.argv[2],0)
for n,va,vs,ra,rs,ch in secs:
    if not ch&0x20000000 or n=='INIT': continue
    L=min(vs,rs); i=0
    while i<L:
        if d[ra+i]==0:
            j=i
            while j<L and d[ra+j]==0: j+=1
            s=(i+3)&~3
            if j-s>=minlen:
                cov=sum(infunc(va+x) for x in range(s,j,4))
                print(n,hex(va+s),hex(j-s),'in-func-words',cov)
            i=j
        else: i+=1
