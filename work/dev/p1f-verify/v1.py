import struct,hashlib
U="C:/elish-pc/work/dev/gpu-qcdx-p1c/out/qcdxkm8250-s4a-p1c.unsigned.sys"
S="C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys"
P="C:/elish-pc/work/dev/p1f/qcdxkm8250-s4a-p1f.unsigned.sys"
u=open(U,'rb').read();p=open(P,'rb').read();s=open(S,'rb').read()
for n,d in(("p1c-uns",u),("p1c-signed",s),("p1d",p)):print(n,len(d),hashlib.sha1(d).hexdigest())
def u16(d,o):return struct.unpack_from("<H",d,o)[0]
def u32(d,o):return struct.unpack_from("<I",d,o)[0]
def hdr(d):
    lf=u32(d,0x3c);ns=u16(d,lf+6);so=lf+24+u16(d,lf+20);opt=lf+24
    print(" magic",hex(u16(d,opt)),"imgbase",hex(struct.unpack_from("<Q",d,opt+24)[0]),"secalign",hex(u32(d,opt+32)),"filealign",hex(u32(d,opt+36)),"SizeOfImage",hex(u32(d,opt+56)),"SizeOfHeaders",hex(u32(d,opt+60)),"cksum",hex(u32(d,opt+64)),"dllchar",hex(u16(d,opt+70)))
    dd=opt+112
    for i in range(16):
        r,sz=struct.unpack_from("<II",d,dd+8*i)
        if r or sz:print("  dd",i,hex(r),hex(sz))
    for i in range(ns):
        h=so+40*i;print("  sec",d[h:h+8].rstrip(b"\0"),"VS",hex(u32(d,h+8)),"VA",hex(u32(d,h+12)),"RS",hex(u32(d,h+16)),"RO",hex(u32(d,h+20)),"ch",hex(u32(d,h+36)))
print("p1d");hdr(p);print("p1c-uns");hdr(u)
d=[i for i in range(min(len(u),len(p))) if u[i]!=p[i]]
r=[];
for i in d:
    if r and i-r[-1][1]<=1:r[-1][1]=i
    else:r.append([i,i])
print("sizes",len(u),len(p));print([(hex(a),hex(b)) for a,b in r])
