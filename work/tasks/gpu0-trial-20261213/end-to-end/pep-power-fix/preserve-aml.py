from pathlib import Path
import hashlib,struct
P=Path(__file__).resolve().parent
R=Path(r'C:\elish-pc')
orig=(R/'work/tasks/clean-install-20261206/gpu-ssh/live-SSD3.aml').read_bytes()
built=(P/'SSDT-ELSHGPU-power-candidate.aml').read_bytes()
key=b'\\\x2e_SB_MMU1'
def checksum(x):
 return x[:4]==b'SSDT' and len(x)==struct.unpack_from('<I',x,4)[0] and sum(x)%256==0
def pkg(buf,pos):
 b=buf[pos]; n=b>>6
 val=b& (0xf if n else 0x3f)
 for i in range(n):val|=buf[pos+1+i]<<(4+8*i)
 assert val>n+1
 return pos+n+1,pos+val
def scope(x):
 hits=[]
 for j in range(36,len(x)-len(key)):
  if x[j]!=0x10:continue
  try:t,e=pkg(x,j+1)
  except (AssertionError,IndexError):continue
  if e<=len(x) and x[t:t+len(key)]==key and b'CXGD' in x[t:e] and b'PS0R' in x[t:e]:
   hits.append((j,t,e))
 assert len(hits)==1,hits
 return hits[0]
def method(s,name):
 found=[]
 for k in range(len(s)):
  if s[k]!=0x14: continue
  try:t,e=pkg(s,k+1)
  except (AssertionError,IndexError):continue
  if e<=len(s) and s[t:t+4]==name: found.append((k,e))
 assert len(found)==1,found
 return found[0]
assert checksum(orig) and checksum(built)
o,t,e=scope(orig)
bo,bt,be=scope(built)
x0,x1=method(orig[t:e],b'_PS0')
y0,y1=method(built[bt:be],b'_PS0')
u0,u1=method(built[bt:be],b'XPS0')
assert u0==y1 and orig[t:t+x0]==built[bt:bt+y0]
assert orig[t+x1:e]==built[bt+u1:be], 'post-_PS0 method data changed'
out=bytearray(orig[:o]+built[bo:be]+orig[e:])
struct.pack_into('<I',out,4,len(out))
out[9]=0
out[9]=(-sum(out))&255
assert checksum(out)
so,st,se=scope(out)
assert out[36:so]==orig[36:o] and out[se:]==orig[e:]
assert built[bo:be]==out[so:se]
(P/'ELSHGPU-E190-mmu1-only.offline.aml').write_bytes(out)
print('MMU1 only; every byte in other AML regions preserved')
print('SHA256='+hashlib.sha256(out).hexdigest())

