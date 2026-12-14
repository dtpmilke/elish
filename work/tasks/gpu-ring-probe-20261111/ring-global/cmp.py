import struct,hashlib
A='C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys'
B='C:/elish-pc/work/dev/gpu-qcdx-p2/qcdxkm8250-s4a.base.sys'
a=open(A,'rb').read();b=open(B,'rb').read()
print(hashlib.sha1(a).hexdigest(),len(a),hashlib.sha1(b).hexdigest(),len(b))
def secs(d):
    pe=struct.unpack_from('<I',d,0x3c)[0]
    n=struct.unpack_from('<H',d,pe+6)[0];so=struct.unpack_from('<H',d,pe+20)[0]
    o=pe+24+so;r=[]
    for i in range(n):
        nm=d[o:o+8].rstrip(b'\0').decode();vs,va,rs,ro=struct.unpack_from('<IIII',d,o+8);r.append((nm,va,vs,ro,rs));o+=40
    return r
sa=secs(a);sb=secs(b)
print(sa);print(sb);print(sa==sb)
def rva(off):
    for nm,va,vs,ro,rs in sa:
        if ro<=off<ro+rs: return nm,va+off-ro
    return 'hdr',off
n=min(len(a),len(b));i=0;rng=[]
while i<n:
    if a[i]!=b[i]:
        j=i
        while j<n and (a[j]!=b[j] or (j+1<n and a[j+1]!=b[j+1] and False)): j+=1
        rng.append((i,j));i=j
    else:i+=1
# merge close
m=[]
for s,e in rng:
    if m and s-m[-1][1]<16: m[-1]=(m[-1][0],e)
    else:m.append((s,e))
for s,e in m:
    nm,r=rva(s);print(hex(s),hex(e),e-s,nm,hex(r),a[s:e][:16].hex(),b[s:e][:16].hex())
print(len(m))
# ring global
nm,va,vs,ro,rs=[x for x in sa if x[0]=='.data'][0] if any(x[0]=='.data' for x in sa) else (0,)*5
for nm,va,vs,ro,rs in sa:
    if va<=0x1c6b80<va+rs:
        o=ro+0x1c6b80-va;print('glob in',nm,hex(o),a[o:o+8].hex(),b[o:o+8].hex())
