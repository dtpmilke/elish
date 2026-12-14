#!/usr/bin/env python3
# Reproducibility script for T1 research (task-1). READ-ONLY on inputs.
# Scans base S4A unsigned image + signed original:
#   E1 literal site / unique value+iref
#   E2 all MOVZ #0x56F occurrences
#   E3 exact word 0x9100D020 + all ADD x0,xN,#imm
#   PE layout, base-vs-signed diff, independent PE checksum
# Usage: python notes\scan_p1b.py
import struct, hashlib

BASE = r"C:\elish-pc\work\dev\d6-gpu-s4\out\qcdxkm8250.s4a-unsigned.sys"
SIGN = r"C:\elish-pc\work\dev\signed\qcdxkm8250-s4a.sys"


class PE:
    def __init__(self, d):
        self.d = d
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        self.pe = pe
        self.machine, self.nsec = struct.unpack_from("<HH", d, pe + 4)
        self.opt = pe + 24
        self.optsz = struct.unpack_from("<H", d, pe + 20)[0]
        self.magic = struct.unpack_from("<H", d, self.opt)[0]
        self.cks_off = self.opt + 64
        self.cks = struct.unpack_from("<I", d, self.cks_off)[0]
        self.secdir_off = self.opt + 112 + 32   # data dir entry #4
        self.cert_off, self.cert_sz = struct.unpack_from("<II", d, self.secdir_off)
        self.sizeimage = struct.unpack_from("<I", d, self.opt + 56)[0]
        self.soh = struct.unpack_from("<I", d, self.opt + 60)[0]
        self.sec = []
        s = self.opt + self.optsz
        for i in range(self.nsec):
            o = s + 40 * i
            name = d[o:o + 8].rstrip(b"\0").decode("latin1")
            vs, va, rs, ra = struct.unpack_from("<4I", d, o + 8)
            self.sec.append((name, va, vs, ra, rs))

    def off(self, rva):
        for name, va, vs, ra, rs in self.sec:
            if va <= rva < va + vs:
                return ra + (rva - va)
        raise KeyError(hex(rva))

    def sec_of(self, rva):
        for name, va, vs, ra, rs in self.sec:
            if va <= rva < va + vs:
                return name
        return "?"

    def raw_end(self):
        return max(ra + rs for _, _, _, ra, rs in self.sec)


def hx(b):
    return " ".join("%02x" % x for x in b)


def merge_ranges(offs):
    out = []
    for o in offs:
        if out and o == out[-1][1] + 1:
            out[-1][1] = o
        else:
            out.append([o, o])
    return [tuple(x) for x in out]


def word_hits(d, mask, val):
    n = len(d) // 4
    hits = []
    for i in range(n):
        w = struct.unpack_from("<I", d, i * 4)[0]
        if (w & mask) == val:
            hits.append((i * 4, w))
    return hits


def checksum(data, cks_off):
    d = bytearray(data)
    d[cks_off:cks_off + 4] = b"\0\0\0\0"
    n = len(d)
    if n % 2:
        d += b"\0"
    s = 0
    for i in range(0, len(d), 2):
        s += d[i] | (d[i + 1] << 8)
        s = (s & 0xFFFF) + (s >> 16)
    s = (s & 0xFFFF) + (s >> 16)
    return (s + n) & 0xFFFFFFFF


def se(imm, bits):
    return imm - (1 << bits) if imm & (1 << (bits - 1)) else imm


def main():
    bd = open(BASE, "rb").read()
    sd = open(SIGN, "rb").read()
    b, s = PE(bd), PE(sd)

    print("=" * 78)
    print("0) INPUT IDENTITY")
    for tag, d in (("base  ", bd), ("signed", sd)):
        print("  %s len=0x%x sha1=%s sha256=%s" % (
            tag, len(d),
            hashlib.sha1(d).hexdigest(), hashlib.sha256(d).hexdigest()))
    print("  base   machine=0x%x nsec=%d magic=0x%x checksum=0x%08x secdir=(0x%x,0x%x) raw_end=0x%x"
          % (b.machine, b.nsec, b.magic, b.cks, b.cert_off, b.cert_sz, b.raw_end()))
    print("  signed machine=0x%x nsec=%d magic=0x%x checksum=0x%08x secdir=(0x%x,0x%x) raw_end=0x%x"
          % (s.machine, s.nsec, s.magic, s.cks, s.cert_off, s.cert_sz, s.raw_end()))
    print("  base checksum field @file 0x%x; calc=0x%08x  match=%s"
          % (b.cks_off, checksum(bd, b.cks_off), checksum(bd, b.cks_off) == b.cks))
    print("  signed checksum field @file 0x%x; calc=0x%08x  match=%s"
          % (s.cks_off, checksum(sd, s.cks_off), checksum(sd, s.cks_off) == s.cks))
    print("  sections (name va vs rawptr rawsz end):")
    for name, va, vs, ra, rs in b.sec:
        print("    %-8s va=0x%08x vs=0x%08x rawptr=0x%08x rawsz=0x%08x end=0x%08x"
              % (name, va, vs, ra, rs, ra + rs))
    print("  overlay: base[0x%x]=%s ; signed[0x%x]=%s"
          % (b.raw_end(), hx(bd[b.raw_end():b.raw_end() + 12]),
             s.raw_end(), hx(sd[s.raw_end():s.raw_end() + 12])))

    print("=" * 78)
    print("0b) BASE vs SIGNED diff in common mapped region [0, raw_end)")
    lim = min(b.raw_end(), s.raw_end(), len(bd), len(sd))
    diffs = [i for i in range(lim) if bd[i] != sd[i]]
    print("  common region len=0x%x, differing bytes=%d" % (lim, len(diffs)))
    for lo, hi in merge_ranges(diffs):
        print("    file 0x%x..0x%x (%d bytes): base=%s signed=%s"
              % (lo, hi, hi - lo + 1,
                 hx(bd[lo:hi + 1][:24]) + ("..." if hi - lo + 1 > 24 else ""),
                 hx(sd[lo:hi + 1][:24]) + ("..." if hi - lo + 1 > 24 else "")))
    print("  full-file first diff base/signed: ",
          next((i for i in range(min(len(bd), len(sd))) if bd[i] != sd[i]), None))

    print("=" * 78)
    print("1) E1: literal at RVA 0x2b9818 / file 0x225818")
    e1 = 0x225818
    for tag, d, p in (("base  ", bd, b), ("signed", sd, s)):
        w = struct.unpack_from("<I", d, e1)[0]
        print("  %s file 0x%x (rva 0x%x, sec %s) bytes=%s word=0x%08x"
              % (tag, e1, 0x2b9818, p.sec_of(0x2b9818), hx(d[e1:e1 + 4]), w))
    print("  decode type7(old 0x70C8800C): type=%d op=0x%x parity(op)=%d count=%d parity(count)=%d"
          % ((0x70C8800C >> 28) & 0xF, (0x70C8800C >> 16) & 0x7F,
             (0x70C8800C >> 23) & 1, 0x70C8800C & 0x7FFF, (0x70C8800C >> 15) & 1))
    print("  decode type7(new 0x70C8000B): type=%d op=0x%x parity(op)=%d count=%d parity(count)=%d"
          % ((0x70C8000B >> 28) & 0xF, (0x70C8000B >> 16) & 0x7F,
             (0x70C8000B >> 23) & 1, 0x70C8000B & 0x7FFF, (0x70C8000B >> 15) & 1))
    for tag, d in (("base  ", bd), ("signed", sd)):
        h = word_hits(d, 0xFFFFFFFF, 0x70C8800C)
        print("  %s occurrences of word 0x70C8800C: %d -> %s"
              % (tag, len(h), [(hex(o), hex(w)) for o, w in h]))
    # all LDR-literal words whose target == 0x2b9818 (file->rva via sections)
    for tag, d, p in (("base  ", bd, b), ("signed", sd, s)):
        hits = []
        for i in range(len(d) // 4):
            f = i * 4
            rva = None
            for name, va, vs, ra, rs in p.sec:
                if ra <= f < ra + rs:
                    rva = va + (f - ra)
                    break
            if rva is None:
                continue
            w = struct.unpack_from("<I", d, f)[0]
            if (w & 0x3F000000) != 0x18000000:
                continue
            imm19 = (w >> 5) & 0x7FFFF
            tgt = rva + se(imm19, 19) * 4
            if tgt == 0x2b9818:
                hits.append((rva, f, w))
        print("  %s LDR-literal xrefs to RVA 0x2b9818: %d -> %s"
              % (tag, len(hits), [(hex(a), hex(f), hex(w)) for a, f, w in hits]))
    # ADRP page 0x2b9000 (+ following ADD #imm) refs to 0x2b9818
    for tag, d, p in (("base  ", bd, b), ("signed", sd, s)):
        adrps = []
        for i in range(len(d) // 4):
            f = i * 4
            rva = None
            for name, va, vs, ra, rs in p.sec:
                if ra <= f < ra + rs:
                    rva = va + (f - ra)
                    break
            if rva is None:
                continue
            w = struct.unpack_from("<I", d, f)[0]
            if (w & 0x9F000000) != 0x90000000:
                continue
            immlo = (w >> 29) & 3
            immhi = (w >> 5) & 0x7FFFF
            imm = immlo | (immhi << 2)
            imm = se(imm, 21)
            tgt = (rva & ~0xFFF) + imm * 4096
            adrps.append((rva, f, w, tgt))
        near = [x for x in adrps if x[3] == 0x2b9000]
        print("  %s ADRP with page 0x2b9000: %d -> %s"
              % (tag, len(near), [(hex(a), hex(f), hex(w)) for a, f, w, t in near]))
    # BL callers of writer
    for tag, d, p in (("base  ", bd, b), ("signed", sd, s)):
        callers = []
        for i in range(len(d) // 4):
            f = i * 4
            rva = None
            for name, va, vs, ra, rs in p.sec:
                if ra <= f < ra + rs:
                    rva = va + (f - ra)
                    break
            if rva is None:
                continue
            w = struct.unpack_from("<I", d, f)[0]
            if (w & 0xFC000000) != 0x94000000:
                continue
            imm = se(w & 0x3FFFFFF, 26)
            if rva + imm * 4 == 0x2b9698:
                callers.append((rva, f, w))
        print("  %s BL callers of RVA 0x2b9698: %d -> %s"
              % (tag, len(callers), [(hex(a), hex(f), hex(w)) for a, f, w in callers]))

    print("=" * 78)
    print("2) E2: MOVZ #0x56F occurrences (imm16 in bits20:5, hw=0)")
    for tag, d, p in (("base  ", bd, b), ("signed", sd, s)):
        for label, mask, val in (("MOVZ w,#0x56f", 0xFFFFFFE0, 0x5280ADE0),
                                 ("MOVZ x,#0x56f", 0xFFFFFFE0, 0xD280ADE0)):
            hits = word_hits(d, mask, val)
            print("  %s %s: %d hit(s)" % (tag, label, len(hits)))
            for f, w in hits:
                rd = w & 0x1F
                # map file off -> rva (try each section)
                rvas = [ra and (va + (f - ra)) for name, va, vs, ra, rs in p.sec
                        if ra <= f < ra + rs]
                print("    file 0x%06x rva %s sec=%s word=0x%08x Rd=w%d bytes=%s"
                      % (f, [hex(x) for x in rvas],
                         ",".join(p.sec_of(x) for x in rvas),
                         w, rd, hx(d[f:f + 4])))
    print("  writer range RVA 0x2b9698..0x2b9814 / file 0x225698..0x225814")
    for tag, d, p in (("base  ", bd, b), ("signed", sd, s)):
        hits = [(f, w) for f, w in word_hits(d, 0xFFFFFFE0, 0x5280ADE0)
                if 0x225698 <= f <= 0x225814]
        print("  %s MOVZ w,#0x56f inside writer range: %d -> %s"
              % (tag, len(hits), [(hex(f), hex(w), "Rd=w%d" % (w & 0x1F)) for f, w in hits]))

    print("=" * 78)
    print("3) E3: exact word 0x9100D020 (add x0,x1,#0x34)")
    for tag, d in (("base  ", bd), ("signed", sd)):
        hits = word_hits(d, 0xFFFFFFFF, 0x9100D020)
        raw = d.find(bytes.fromhex("20d00091"))
        print("  %s word-scan hits: %d ; raw-byte find: %s"
              % (tag, len(hits), hex(raw) if raw >= 0 else "none"))
    print("  all ADD x0,xN,#imm (64-bit, sh=0) at 4-byte aligned offsets:")
    for tag, d, p in (("base  ", bd, b), ("signed", sd, s)):
        print("   --", tag)
        for i in range(len(d) // 4):
            w = struct.unpack_from("<I", d, i * 4)[0]
            if (w & 0xFFC0001F) != 0x91000000:
                continue
            f = i * 4
            rvas = [va + (f - ra) for name, va, vs, ra, rs in p.sec if ra <= f < ra + rs]
            if not rvas:
                continue
            rva = rvas[0]
            imm = (w >> 10) & 0xFFF
            if 0x2b9600 <= rva <= 0x2b9850 or imm in (0x30, 0x34):
                print("    file 0x%06x rva 0x%x sec=%s word=0x%08x add x0,x%d,#0x%x"
                      % (f, rva, p.sec_of(rva), w, (w >> 5) & 0x1F, imm))

    print("=" * 78)
    print("4) writer decode: every instruction writing x0/w0 inside FUN_1402b9698")
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = False
    for ins in md.disasm(bd[b.off(0x2b9698):b.off(0x2b9818)], 0x2b9698):
        first = ins.op_str.split(",")[0].strip()
        if first in ("x0", "w0"):
            print("    rva 0x%x file 0x%x  %s %s   <-- writes x0/w0"
                  % (ins.address, b.off(ins.address), ins.mnemonic, ins.op_str))

    print("=" * 78)
    print("5) proposed new words: capstone decode + byte diff vs old")
    for tag, f, old, new in (
            ("E2 @rva 0x2b96c8/file 0x2256c8", 0x2256C8, 0x5280ADEB, 0x52802DEB),
            ("E3 @rva 0x2b97f8/file 0x2257f8", 0x2257F8, 0x910011C0, 0x910001C0)):
        o_b = struct.pack("<I", old)
        n_b = struct.pack("<I", new)
        do = [(hex(f + i), "%02x" % o_b[i], "%02x" % n_b[i])
              for i in range(4) if o_b[i] != n_b[i]]
        print("  %s old=%s new=%s changed=%s"
              % (tag, hx(o_b), hx(n_b), do))
        for w in (old, new):
            dd = list(md.disasm(struct.pack("<I", w), 0))
            print("     0x%08x -> %s" % (w, (dd[0].mnemonic + " " + dd[0].op_str) if dd else "?"))
    o_b = bd[0x225818:0x22581C]
    n_b = bytes.fromhex("0b00c870")
    print("  E1 @rva 0x2b9818/file 0x225818 old=%s new=%s changed=%s"
          % (hx(o_b), hx(n_b),
             [(hex(0x225818 + i), "%02x" % o_b[i], "%02x" % n_b[i])
              for i in range(4) if o_b[i] != n_b[i]]))
    print("  expected non-PE diff offsets: 0x2256c9 (E2), 0x2257f9 (E3), "
          "0x225818+0x225819 (E1)")


main()
