#!/usr/bin/env python3
"""build_p1f.py - p1f = p1d + ZAP load moved AFTER ME_INIT+idle (kgsl order: ME_INIT -> idle -> ZAP (PAS) -> SET_SECURE_MODE 0).
Patches: A) 0x2b4ee4 bl 0x2b9068 -> mov w0,#1 ; B) p1d patches 0x2b4588, 0x2b45d8 ; C) cave @0x355720 (192 B) calls 0x2b9068 after 1st idle.
Offline, unsigned. Input: signed p1c (cert stripped). Output: qcdxkm8250-s4a-p1f.unsigned.sys (secdir empty, PE CheckSum set)."""
import hashlib, struct, sys, os
D = os.path.dirname(os.path.abspath(__file__))
SRC = r"C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1c.sys"
SRC_SHA = "52ad1a141e7b3409f662d7148b90b241e48d2328"
P1C_UNS = r"C:\elish-pc\work\dev\gpu-qcdx-p1c\out\qcdxkm8250-s4a-p1c.unsigned.sys"   # cross-check only
P1C_UNS_SHA = "64d18f2be7de0dc33b9e1720515bcf82cdd01b70"
OUT = os.path.join(D, "qcdxkm8250-s4a-p1f.unsigned.sys")
import struct as _s
def bl(at,tgt):
    off=(tgt-at)//4; assert -(1<<25)<=off<(1<<25)
    return _s.pack("<I",0x94000000|(off&0x3ffffff))
BASE_RVA = 0                       # file offsets via section table
PAGE_RVA, CAVE_RVA = 0x25e000, 0x355720
PATCH1_RVA, PATCH1_OLD, PATCH1_NEW = 0x2b4588, "5ca6f597", "e00301aa"   # bl 0x1def8 -> mov x0,x1   (as p1f)
PATCH2_RVA, PATCH2_OLD = 0x2b45d8, "b6a2f597"     # bl 0x1d0b0 -> bl cave   (as p1f)
PATCHA_RVA, PATCHA_OLD, PATCHA_NEW = 0x2b4ee4, "61100094", "20008052"      # bl 0x2b9068 (ZAP load) -> mov w0,#1
# cave template: bl placeholders (0x94000000) at BLS offsets are filled from targets via bl()
CAVE_TMPL = bytes.fromhex(open(os.path.join(D, "cave_code.hex")).read().strip()); assert len(CAVE_TMPL) == 192
BLS = {0x10:0x1d0b0, 0x30:0x2b9068, 0x4c:0x1d3a8, 0x5c:0x1aa68, 0x8c:0x1d3e0, 0x94:0x1a910, 0xa0:0x1d0b0}
CAVE = bytearray(CAVE_TMPL)
for k,t in BLS.items():
    assert CAVE[k:k+4] == bytes.fromhex("00000094"), "placeholder at %#x" % k
    CAVE[k:k+4] = bl(CAVE_RVA+k, t)
CAVE = bytes(CAVE)
def u16(d,o): return struct.unpack_from("<H",d,o)[0]
def u32(d,o): return struct.unpack_from("<I",d,o)[0]
def sections(d):
    lf=u32(d,0x3c); ns=u16(d,lf+6); so=lf+24+u16(d,lf+20)
    return [(d[so+40*i:so+40*i+8].rstrip(b"\0"),so+40*i)+struct.unpack_from("<IIII",d,so+40*i+8) for i in range(ns)]
def rva2off(d,rva):
    for n,h,vs,va,rs,ro in sections(d):
        if va<=rva<va+rs: return ro+rva-va
    sys.exit("rva %#x" % rva)
def pe_checksum(d):
    lf=u32(d,0x3c); ck=lf+24+64
    b=bytearray(d); b[ck:ck+4]=b"\0"*4
    if len(b)%2: b.append(0)
    s=0
    for i in range(0,len(b),2):
        s+=b[i]|(b[i+1]<<8); s=(s&0xffff)+(s>>16)
    s=(s&0xffff)+(s>>16)
    return (s+len(d))&0xffffffff
def main():
    s=open(SRC,"rb").read()
    if hashlib.sha1(s).hexdigest()!=SRC_SHA: sys.exit("src sha1 mismatch")
    lf=u32(s,0x3c); sd=lf+24+112+4*8
    cert_off,cert_len=struct.unpack_from("<II",s,sd)
    d=bytearray(s[:cert_off]); d[sd:sd+8]=b"\0"*8           # strip Authenticode, empty security dir
    if os.path.exists(P1C_UNS):
        u=open(P1C_UNS,"rb").read()
        if hashlib.sha1(u).hexdigest()==P1C_UNS_SHA:
            t=bytearray(d); ck=lf+24+64; t[ck:ck+4]=u[ck:ck+4]
            diff=[i for i in range(len(u)) if u[i]!=d[i]]
            assert all(ck<=i<ck+4 for i in diff), "stripped p1c differs from unsigned p1c beyond CheckSum: %s" % diff[:8]
            print("stripped signed p1c == unsigned p1c except CheckSum (%d diff bytes)" % len(diff))
    # sections
    secs={n:(h,vs,va,rs,ro) for n,h,vs,va,rs,ro in sections(bytes(d))}
    h,vs,va,rs,ro=secs[b"PAGE"]; assert va==PAGE_RVA
    cave_off=ro+CAVE_RVA-va
    assert CAVE_RVA>=va+vs, "cave must start at/after old VirtualSize (zero pad)"
    assert CAVE_RVA+len(CAVE)<=va+rs, "cave exceeds raw size"
    assert all(x==0 for x in d[ro+vs:ro+rs]), "pad not zero"
    new_vs=CAVE_RVA+len(CAVE)-va
    # patch1
    o1=rva2off(d,PATCH1_RVA); assert d[o1:o1+4]==bytes.fromhex(PATCH1_OLD)
    assert bl(PATCH1_RVA,0x1def8)==bytes.fromhex(PATCH1_OLD)
    d[o1:o1+4]=bytes.fromhex(PATCH1_NEW)
    # patch2
    o2=rva2off(d,PATCH2_RVA); assert d[o2:o2+4]==bytes.fromhex(PATCH2_OLD)
    assert bl(PATCH2_RVA,0x1d0b0)==bytes.fromhex(PATCH2_OLD)
    d[o2:o2+4]=bl(PATCH2_RVA,CAVE_RVA)
    # patch A: ZAP load call in hw-init -> mov w0,#1 (success branch cbnz w0 @0x2b4ee8)
    oA=rva2off(d,PATCHA_RVA); assert d[oA:oA+4]==bytes.fromhex(PATCHA_OLD)
    assert bl(PATCHA_RVA,0x2b9068)==bytes.fromhex(PATCHA_OLD)
    assert d[oA+4:oA+8]==bytes.fromhex("c0010035"), "cbnz w0,0x2b4f20 expected after patch A"
    d[oA:oA+4]=bytes.fromhex(PATCHA_NEW)
    # cave (bl words already derived from targets above; re-check)
    for k,t in BLS.items(): assert CAVE[k:k+4]==bl(CAVE_RVA+k,t),"cave bl at %#x"%k
    assert all(x==0 for x in d[cave_off:cave_off+len(CAVE)])
    d[cave_off:cave_off+len(CAVE)]=CAVE
    # PAGE VirtualSize covers cave (header field at +8)
    struct.pack_into("<I",d,h+8,new_vs)
    ck=lf+24+64; d[ck:ck+4]=struct.pack("<I",pe_checksum(bytes(d)))
    open(OUT,"wb").write(d)
    diff=[i for i in range(len(d)) if d[i]!=s[i]]
    print("wrote",OUT,len(d),hashlib.sha1(d).hexdigest(),"checksum %#x"%u32(d,ck))
    print("patchA off %#x"%oA); print("cave file off %#x, patch1 off %#x, patch2 off %#x, PAGE VS %#x -> %#x"%(cave_off,o1,o2,vs,new_vs))
main()
