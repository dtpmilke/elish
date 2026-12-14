import struct
P="C:/elish-pc/work/dev/p1f/qcdxkm8250-s4a-p1f.unsigned.sys"
U="C:/elish-pc/work/dev/gpu-qcdx-p1c/out/qcdxkm8250-s4a-p1c.unsigned.sys"
S="C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys"
p=open(P,'rb').read();u=open(U,'rb').read();s=open(S,'rb').read()
print("signed[:len(u)] vs uns diffs:",[hex(i) for i in range(len(u)) if s[i]!=u[i]][:20])
lf=struct.unpack_from("<I",p,0x3c)[0];print("lf",hex(lf),"secdir",struct.unpack_from("<II",p,lf+24+112+32), "signed secdir",struct.unpack_from("<II",s,lf+24+112+32))
# relocs
RR,RS=0x35a000,0xfcc;off=0x2c4400
lo,hi=0x355720,0x355780
pos=0;hit=[];near=[]
while pos<RS:
    pg,bs=struct.unpack_from("<II",p,off+pos)
    if bs==0:break
    for i in range((bs-8)//2):
        e=struct.unpack_from("<H",p,off+pos+8+2*i)[0]
        if e>>12==0: continue
        a=pg+(e&0xfff)
        if lo-0x40<=a<hi+0x40: near.append((hex(a),e>>12))
        if lo<=a<hi: hit.append(hex(a))
    pos+=bs
print("reloc hits in cave",hit,"near",near)
# pdata
pd=0x258000;po=0x1c4000
for i in range(0x5f88//8):
    b,x=struct.unpack_from("<II",p,po+8*i)
    if b>=0x355000 and b<0x356000 or (b<=0x355780 and 0x355780<=b+0): print("pdata",hex(b),hex(x))
last=max(struct.unpack_from("<I",p,po+8*i)[0] for i in range(0x5f88//8));print("max pdata begin",hex(last))
# load config
o=0x197b50-0x14a000+0x148400
d=p[o:o+0x138]
sz=struct.unpack_from("<I",d,0)[0];print("lc size",hex(sz))
for off,nm in((0x58,"CfgCheckPtr"),(0x60,"CfgDispatch"),(0x68,"GFIDtable"),(0x70,"GFIDcount"),(0x78,"GuardFlags")):
    print(nm,hex(struct.unpack_from("<Q" if off<0x70 else "<Q",d,off)[0]))
