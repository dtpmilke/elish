import struct
P="C:/elish-pc/work/dev/p1d/qcdxkm8250-s4a-p1d.unsigned.sys"
U="C:/elish-pc/work/dev/gpu-qcdx-p1c/out/qcdxkm8250-s4a-p1c.unsigned.sys"
p=open(P,'rb').read();u=open(U,'rb').read()
print("p1c@0x2b4588",u[0x220588:0x22058c].hex(),"p1c@0x2b45d8",u[0x2205d8:0x2205dc].hex())
w=struct.unpack_from("<I",u,0x220588)[0];print("p1c bl tgt",hex(0x2b4588+((w&0x3ffffff)<<2 if not w&0x2000000 else -((~w+1)&0x3ffffff)*4)))
print("cave in p1c all zero:",all(x==0 for x in u[0x2c1720:0x2c17b8]), "p1c pad to RawEnd zero:",all(x==0 for x in u[0x2c1714:0x2c1800]), "p1d tail after cave zero:",all(x==0 for x in p[0x2c17b8:0x2c1800]))
def cks(d):
    b=bytearray(d);b[0x150:0x154]=b"\0"*4
    if len(b)%2:b.append(0)
    s=0
    for i in range(0,len(b),2):
        s+=b[i]|(b[i+1]<<8);s=(s&0xffff)+(s>>16)
    s=(s&0xffff)+(s>>16);return (s+len(d))&0xffffffff
print("cksum calc",hex(cks(p)),"hdr",hex(struct.unpack_from("<I",p,0x150)[0]),"p1c-uns calc",hex(cks(u)),hex(struct.unpack_from("<I",u,0x150)[0]))
o=0x197b50-0x14a000+0x148400;d=p[o:o+0x138]
for off,nm in((0x58,"cookie"),(0x70,"GuardCFCheckPtr"),(0x78,"GuardCFDispatchPtr"),(0x80,"GFIDS tbl"),(0x88,"GFIDS cnt"),(0x90,"GuardFlags")):
    print(nm,hex(struct.unpack_from("<Q",d,off)[0]))
# BTI/PAC counts in code
import re
t=p[0x600:0x600+0x147e00]
for nm,pat in(("bti c",0xd503245f),("bti j",0xd503249f),("bti jc",0xd50324df),("paciasp",0xd503233f),("autiasp",0xd50323bf)):
    print(nm,sum(1 for i in range(0,len(t),4) if struct.unpack_from("<I",t,i)[0]==pat))
pg=p[0x1ca000:0x1ca000+0xf7800]
for nm,pat in(("bti c",0xd503245f),("bti jc",0xd50324df),("paciasp",0xd503233f)):
    print("PAGE",nm,sum(1 for i in range(0,len(pg),4) if struct.unpack_from("<I",pg,i)[0]==pat))
for t in (0x1d0b0,0x1d3a8,0x1aa68,0x1d3e0,0x1a910):
    print(hex(t),"first insn",hex(struct.unpack_from("<I",p,0x600+t-0x2000)[0]))
