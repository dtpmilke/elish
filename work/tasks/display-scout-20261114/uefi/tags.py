from dx import *
import re
# find records: name[28] len u16 type u32 dest u64 size u32 => 46 bytes
recs=[]
start=None
for o in range(0x3e000,0x4c000-46):
    nm=B[o:o+28]
    if not nm or not (65<=nm[0]<=122): continue
    n=nm.split(b'\0')[0]
    if len(n)<3 or not re.fullmatch(rb'[A-Za-z0-9_.]+',n): continue
    if any(nm[len(n):]): continue
    ln=struct.unpack_from('<H',B,o+28)[0]
    if ln!=len(n): continue
    ty=struct.unpack_from('<I',B,o+30)[0]
    dst=struct.unpack_from('<Q',B,o+34)[0]
    sz=struct.unpack_from('<I',B,o+42)[0]
    if ty not in (1,2,3,4,5,6,7,8): continue
    recs.append((o,n.decode(),ty,dst,sz))
import pickle; pickle.dump(recs,open('tags.pkl','wb'))
if __name__=='__main__':
    print(len(recs))
    for r in recs: print(hex(r[0]),r[1],r[2],hex(r[3]),r[4])
