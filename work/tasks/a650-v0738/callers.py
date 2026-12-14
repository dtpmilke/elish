from trace import p,b,struct,sys
from bisect import bisect_right
sec=next(s for s in p.sections if s.Name.startswith(b".pdata"))
f=[v for v,t in struct.iter_unpack("<II",sec.get_data()[:sec.Misc_VirtualSize]) if v]
def parent(a):return f[bisect_right(f,a)-1]
targets=[int(x,16) for x in sys.argv[1:]]
for a in targets:print(hex(a),"parent",hex(parent(a)))
for s in p.sections:
    if not s.Characteristics&0x20000000:continue
    for a in range(s.VirtualAddress,s.VirtualAddress+s.Misc_VirtualSize-3,4):
        w=struct.unpack_from("<I",b,a)[0]
        if w>>26 not in (5,37):continue
        t=(a+(w<<2))&0xffffffc
        if t in targets:print(hex(t),"<-",hex(a),hex(parent(a)))
