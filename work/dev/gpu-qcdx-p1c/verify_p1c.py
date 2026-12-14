#!/usr/bin/env python3
import struct, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = os.path.dirname(os.path.abspath(__file__))
B = open(r"C:\elish-pc\work\dev\gpu-qcdx-p1b\out\qcdxkm8250-s4a-p1b.unsigned.sys","rb").read()
S = open(r"C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1b.sys","rb").read()
C = open(os.path.join(D,"out","qcdxkm8250-s4a-p1c.unsigned.sys"),"rb").read()
FW = open(r"C:\elish-pc\work\dev\d6-gpu\a650_sqe.fw","rb").read()
ok = True
def chk(c, m):
    global ok; print(("OK   " if c else "FAIL ") + m); ok &= bool(c)
def ranges(a, b):
    r=[]; i=0
    while i<len(a):
        if a[i]!=b[i]:
            j=i
            while j<len(a) and a[j]!=b[j]: j+=1
            r.append((i,j)); i=j
        else: i+=1
    return r
u32=lambda d,o:struct.unpack_from("<I",d,o)[0]
O=0x19bd80; L=0x26de*4
chk(len(B)==len(C), "size equal p1b %d" % len(C))
rg = ranges(B, C)
print("  %d byte-runs; first/last in slot: [%#x,%#x]" % (len(rg), rg[1][0], rg[-1][1]))
for a,b in rg:
    if a<O: print("  diff [%#x,%#x) PE checksum" % (a,b))
print("  summary ranges: PE checksum [0x150,0x154); slot [%#x,%#x) (changed bytes within: [%#x,%#x))" % (O,O+L,rg[1][0],rg[-1][1]))
chk(all((a>=O and b<=O+L) or (a>=0x150 and b<=0x154) for a,b in rg), "all diffs inside slot or checksum")
chk(struct.unpack_from("<4I",C,O)==(0x016dd093,0x01001e63,0x88020001,0xa8020080), "slot head 016dd093 01001e63 88020001 a8020080")
chk(C[O:O+31628]==FW[4:], "slot[0:31628]==fw[4:]")
chk(C[O+31628:O+L]==b"\0"*(L-31628), "slot tail zeros")
chk(C[0x2256c9]==B[0x2256c9] and C[0x2256c8:0x2256cc]==B[0x2256c8:0x2256cc], "ME_INIT mask word as p1b (byte 0x2256c9=%#x)" % C[0x2256c9])
chk(C[0x225818:0x22581c]==B[0x225818:0x22581c], "header 0x225818 = %08x" % u32(C,0x225818))
lf=u32(C,0x3c)
chk(struct.unpack_from("<II",C,0x1a0)==(0,0), "security dir empty")
# PE checksum independent
b=bytearray(C); b[0x150:0x154]=b"\0"*4
s=0
for i in range(0,len(b),2):
    s+=b[i]|(b[i+1]<<8); s=(s&0xffff)+(s>>16)
s=((s&0xffff)+(s>>16)+len(b))&0xffffffff
chk(s==u32(C,0x150), "PE checksum %#x" % s)
bb=bytearray(B); bb[0x150:0x154]=b"\0"*4
s=0
for i in range(0,len(bb),2):
    s+=bb[i]|(bb[i+1]<<8); s=(s&0xffff)+(s>>16)
s=((s&0xffff)+(s>>16)+len(bb))&0xffffffff
chk(s==u32(B,0x150), "same method reproduces p1b unsigned checksum %#x" % u32(B,0x150))
# signed vs unsigned p1b
rs = ranges(B, S[:len(B)])
print("  signed p1b vs unsigned p1b (first %d bytes) diffs:" % len(B), [(hex(a),hex(b)) for a,b in rs][:10], "signed size", len(S))
print("RESULT", "PASS" if ok else "FAIL"); sys.exit(0 if ok else 1)
