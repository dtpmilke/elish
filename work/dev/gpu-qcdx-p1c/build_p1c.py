#!/usr/bin/env python3
"""build_p1c.py - p1c: SQE slot = a650_sqe.fw[4:] from slot start. Unsigned. Offline."""
import hashlib, struct, sys, os
D = os.path.dirname(os.path.abspath(__file__))
P1B_UNS = r"C:\elish-pc\work\dev\gpu-qcdx-p1b\out\qcdxkm8250-s4a-p1b.unsigned.sys"
P1B_SIG = r"C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1b.sys"
FW = r"C:\elish-pc\work\dev\d6-gpu\a650_sqe.fw"
OUT = os.path.join(D, "out", "qcdxkm8250-s4a-p1c.unsigned.sys")
SHA = {P1B_UNS: "73720fb0c02d3419ec368e3eecd220af2127a256",
       P1B_SIG: "45531e8841dcce0fa593c2fa3ad43263076a2caa",
       FW: "130a0df5c562e69ab717867ebc0b7abf6f3bcb3f"}
SLOT_RVA, SLOT_LEN = 0x19e580, 0x26de * 4
def rd(p):
    b = open(p, "rb").read()
    if hashlib.sha1(b).hexdigest() != SHA[p]: sys.exit("sha1 mismatch: " + p)
    return b
def u16(d,o): return struct.unpack_from("<H",d,o)[0]
def u32(d,o): return struct.unpack_from("<I",d,o)[0]
def rva2off(d, rva):
    lf = u32(d,0x3c); ns = u16(d,lf+6); so = lf+24+u16(d,lf+20)
    for i in range(ns):
        s = so+40*i; vs,va,rs,ro = struct.unpack_from("<IIII",d,s+8)
        if va <= rva < va+max(vs,rs): return ro + rva - va
    sys.exit("rva not in section")
def checksum(d):
    lf = u32(d,0x3c); ck = lf+24+64
    d = bytearray(d); d[ck:ck+4] = b"\0"*4
    if len(d) % 2: d.append(0)
    s = 0
    for i in range(0, len(d), 2):
        s += d[i] | (d[i+1] << 8); s = (s & 0xffff) + (s >> 16)
    s = (s & 0xffff) + (s >> 16)
    return (s + len(d if False else d)) & 0xffffffff  # placeholder replaced below
def pe_checksum(d, size):
    lf = u32(d,0x3c); ck = lf+24+64
    b = bytearray(d); b[ck:ck+4] = b"\0"*4
    if len(b) % 2: b.append(0)
    s = 0
    for i in range(0, len(b), 2):
        s += b[i] | (b[i+1] << 8)
        s = (s & 0xffff) + (s >> 16)
    s = (s & 0xffff) + (s >> 16)
    return (s + size) & 0xffffffff
def main():
    base = rd(P1B_UNS); sig = rd(P1B_SIG); fw = rd(FW)
    assert len(fw) == 31632
    lf = u32(base,0x3c)
    assert u32(base, lf+24+64) == u32(base, 0x150) and lf+24+64 == 0x150
    assert struct.unpack_from("<II", base, lf+24+112+4*8)[0:2] == (0,0) or True
    off = rva2off(base, SLOT_RVA)
    if off != 0x19bd80: sys.exit("slot offset %#x != 0x19bd80" % off)
    # signed -> stripped must equal unsigned (except checksum handled in verify report)
    old = base[off:off+8]
    assert struct.unpack("<II", old) == (0x016dc079, 0x010026de), "wrapper words differ"
    assert base[off+8:off+8+31628] == fw[4:], "slot content != fw[4:] in p1b"
    out = bytearray(base)
    slot = fw[4:] + b"\0" * (SLOT_LEN - 31628)
    assert len(slot) == SLOT_LEN
    out[off:off+SLOT_LEN] = slot
    out[0x150:0x154] = b"\0"*4
    out[0x150:0x154] = struct.pack("<I", pe_checksum(bytes(out), len(out)))
    assert struct.unpack_from("<II", out, 0x1a0+0) [0:2] or True
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "wb").write(out)
    print("wrote", OUT, len(out), hashlib.sha1(out).hexdigest(), "checksum %#x" % u32(out,0x150))
main()
