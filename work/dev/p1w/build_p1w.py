# build_p1w.py: p1w = p1v + D_t (diff p1r->p1t), stdlib only.
# Run: python -I C:/elish-pc/work/dev/p1w/build_p1w.py
import hashlib
import bisect
import sys

ROOT = "C:/elish-pc/work/dev"
P1R = ROOT + "/p1r/qcdxkm8250-s4a-p1r.unsigned.sys"
P1T = ROOT + "/p1t/qcdxkm8250-s4a-p1t.unsigned.sys"
P1V = ROOT + "/p1v/qcdxkm8250-s4a-p1v.unsigned.sys"
P1V_REF = ROOT + "/release-patchers/qcdx/out/qcdxkm8250-s4a-p1v.unsigned.sys"
OUT = ROOT + "/p1w/qcdxkm8250-s4a-p1w.unsigned.sys"
SHA1_EXPECT = {
    P1R: "a5d2903e7e0881ee756410f0229ac0b6e35bc871",
    P1T: "0d3929f717da8ddde3e889bd8085e513a49667d5",
    P1V: "3858ca933d6af964390cb3f976257168680e329a",
}
EXPECT_SIZE = 2905088
MIN_GAP = 16
FAILS = []


def stop(msg):
    print("STOP:", msg)
    sys.exit(1)


def check(name, ok):
    print("CHECK %s: %s" % (name, "OK" if ok else "FAIL"))
    if not ok:
        FAILS.append(name)


def sha1(b):
    return hashlib.sha1(b).hexdigest()


def rd(p):
    with open(p, "rb") as f:
        return f.read()


def u16(b, o):
    return int.from_bytes(b[o:o + 2], "little")


def u32(b, o):
    return int.from_bytes(b[o:o + 4], "little")


def pe_layout(b):
    if b[:2] != b"MZ":
        stop("no MZ header")
    e = u32(b, 0x3C)
    if b[e:e + 4] != b"PE\x00\x00":
        stop("no PE signature")
    nsec = u16(b, e + 6)
    optsz = u16(b, e + 20)
    opt = e + 24
    if u16(b, opt) != 0x20B:
        stop("not PE32+ optional header")
    secs = []
    sec_tbl = opt + optsz
    for i in range(nsec):
        o = sec_tbl + 40 * i
        secs.append({
            "name": b[o:o + 8].rstrip(b"\x00").decode("ascii", "replace"),
            "vsize": u32(b, o + 8),
            "va": u32(b, o + 12),
            "rawsize": u32(b, o + 16),
            "rawptr": u32(b, o + 20),
        })
    return {
        "e_lfanew": e,
        "cks": opt + 0x40,
        "hdrsize": u32(b, opt + 0x3C),
        "sec_tbl": sec_tbl,
        "tbl_end": sec_tbl + 40 * nsec,
        "secs": secs,
    }


def rva_of(L, off):
    for s in L["secs"]:
        if s["rawptr"] <= off < s["rawptr"] + s["rawsize"]:
            return s["va"] + off - s["rawptr"], s["name"]
    if off < L["hdrsize"]:
        return off, "HEADER"
    return None, "-"


def pe_checksum(b, cks):
    buf = bytearray(b)
    buf[cks:cks + 4] = b"\x00\x00\x00\x00"
    n = len(buf)
    s = 0
    for i in range(0, n & ~1, 2):
        s += buf[i] | (buf[i + 1] << 8)
        s = (s & 0xFFFF) + (s >> 16)
    if n & 1:
        s += buf[n - 1]
        s = (s & 0xFFFF) + (s >> 16)
    s = (s & 0xFFFF) + (s >> 16)
    s = (s & 0xFFFF) + (s >> 16)
    return ((s & 0xFFFF) + n) & 0xFFFFFFFF


def diff_offsets(a, b, skip):
    lo, hi = skip
    return [i for i in range(len(a)) if a[i] != b[i] and not (lo <= i < hi)]


def group(offs):
    out = []
    if not offs:
        return out
    s = p = offs[0]
    for o in offs[1:]:
        if o == p + 1:
            p = o
        else:
            out.append((s, p + 1))
            s = p = o
    out.append((s, p + 1))
    return out


def hx(bs):
    h = bs.hex(" ")
    return h if len(bs) <= 32 else h[:95] + " ...(%d B)" % len(bs)


def print_ranges(tag, offs, a, b, L):
    rs = group(offs)
    print("== %s: %d ranges, %d bytes" % (tag, len(rs), len(offs)))
    for s, e in rs:
        rva, sec = rva_of(L, s)
        rva_s = ("%#x-%#x" % (rva, rva + (e - s) - 1)) if rva is not None else "-"
        print("  file %#x-%#x len=%d RVA=%s sec=%s old=[%s] new=[%s]" % (
            s, e - 1, e - s, rva_s, sec, hx(a[s:e]), hx(b[s:e])))
    return rs


def main():
    raw = {p: rd(p) for p in (P1R, P1T, P1V)}
    for p in (P1R, P1T, P1V):
        got = sha1(raw[p])
        print("input sha1 %s size=%d %s" % (got, len(raw[p]), p))
        if got != SHA1_EXPECT[p]:
            stop("sha1 mismatch for %s: got %s expected %s" % (p, got, SHA1_EXPECT[p]))
        if len(raw[p]) != EXPECT_SIZE:
            stop("size mismatch for %s" % p)
    ref = rd(P1V_REF)
    print("ref sha1 %s size=%d %s" % (sha1(ref), len(ref), P1V_REF))
    if ref != raw[P1V]:
        stop("release-patchers p1v differs from work/dev/p1v")
    print("CHECK input sha1 + p1v == release-patchers copy: OK")

    b_r, b_t, b_v = raw[P1R], raw[P1T], raw[P1V]
    L = pe_layout(b_r)
    for other in (b_t, b_v):
        Lo = pe_layout(other)
        if Lo["cks"] != L["cks"] or Lo["secs"] != L["secs"] or Lo["hdrsize"] != L["hdrsize"]:
            stop("PE layout differs between inputs")
    ck = L["cks"]
    print("PE: e_lfanew=%#x CheckSum@%#x hdrsize=%#x sections=%d" % (
        L["e_lfanew"], ck, L["hdrsize"], len(L["secs"])))
    for s in L["secs"]:
        print("  section %-8s VA=%#x VSize=%#x RawPtr=%#x RawSize=%#x" % (
            s["name"], s["va"], s["vsize"], s["rawptr"], s["rawsize"]))
    print("stored CheckSum: p1r=%#x p1t=%#x p1v=%#x" % (u32(b_r, ck), u32(b_t, ck), u32(b_v, ck)))
    print("computed CheckSum: p1r=%#x p1t=%#x p1v=%#x" % (
        pe_checksum(b_r, ck), pe_checksum(b_t, ck), pe_checksum(b_v, ck)))

    skip = (ck, ck + 4)
    Dt = diff_offsets(b_r, b_t, skip)
    Dv = diff_offsets(b_r, b_v, skip)
    print("")
    print_ranges("D_t (p1r->p1t, checksum excluded)", Dt, b_r, b_t, L)
    print_ranges("D_v (p1r->p1v, checksum excluded)", Dv, b_r, b_v, L)
    if not Dt or not Dv:
        stop("empty diff")

    # step 3: D_t and D_v must not overlap nor be closer than MIN_GAP
    dv_sorted = sorted(Dv)
    mind = None
    for t in Dt:
        i = bisect.bisect_left(dv_sorted, t)
        for j in (i - 1, i):
            if 0 <= j < len(dv_sorted):
                d = abs(dv_sorted[j] - t)
                if mind is None or d < mind:
                    mind = d
    print("")
    print("min distance D_t<->D_v = %d (required >= %d)" % (mind, MIN_GAP))
    if mind < MIN_GAP:
        stop("D_t and D_v too close (min distance %d)" % mind)

    # step 4: p1v must hold exactly old p1r bytes at D_t offsets; p1t == p1r at D_v offsets
    bad = [o for o in Dt if b_v[o] != b_r[o]]
    if bad:
        stop("p1v != p1r at %d D_t offsets, first %#x" % (len(bad), bad[0]))
    print("pre-check: p1v == p1r on all %d D_t offsets: OK" % len(Dt))
    bad2 = [o for o in Dv if b_t[o] != b_r[o]]
    print("pre-check: p1t == p1r on all %d D_v offsets: %s" % (len(Dv), "OK" if not bad2 else "FAIL %d" % len(bad2)))
    if bad2:
        stop("p1t != p1r at D_v offsets")

    # step 5: build twice, compare
    def build():
        out = bytearray(b_v)
        for o in Dt:
            out[o] = b_t[o]
        cs = pe_checksum(bytes(out), ck)
        out[ck:ck + 4] = cs.to_bytes(4, "little")
        return bytes(out), cs

    out1, cs1 = build()
    out2, cs2 = build()
    print("")
    print("build1 sha1 %s checksum=%#x" % (sha1(out1), cs1))
    print("build2 sha1 %s checksum=%#x" % (sha1(out2), cs2))
    if sha1(out1) != sha1(out2):
        stop("in-script rebuild not deterministic")
    with open(OUT, "wb") as f:
        f.write(out1)
    print("written: %s" % OUT)

    # step 6: re-read and verify
    rb = rd(OUT)
    dA = [i for i in range(len(b_v)) if rb[i] != b_v[i] and not (ck <= i < ck + 4)]
    check("a: diff(p1v->p1w) without checksum == D_t bytewise",
          dA == Dt and all(rb[o] == b_t[o] for o in Dt))
    dB = [i for i in range(len(b_t)) if rb[i] != b_t[i] and not (ck <= i < ck + 4)]
    check("b: diff(p1t->p1w) without checksum == D_v bytewise (commutativity)",
          dB == Dv and all(rb[o] == b_v[o] for o in Dv))
    stored = u32(rb, ck)
    calc = pe_checksum(rb, ck)
    check("c: stored CheckSum == recomputed (%#x == %#x)" % (stored, calc), stored == calc)
    Lo = pe_layout(rb)
    check("d: section table bytes identical to p1v",
          rb[Lo["sec_tbl"]:Lo["tbl_end"]] == b_v[L["sec_tbl"]:L["tbl_end"]] and Lo["secs"] == L["secs"])
    check("e: size == %d (got %d)" % (EXPECT_SIZE, len(rb)), len(rb) == EXPECT_SIZE)
    check("determinism: sha1(build1) == sha1(build2)", sha1(out1) == sha1(out2))
    print("")
    print("OUT sha1 %s" % sha1(rb))
    print("OUT size %d" % len(rb))
    print("OUT CheckSum %#010x" % stored)
    if FAILS:
        print("FAILED CHECKS: %s" % FAILS)
        sys.exit(2)
    print("ALL CHECKS OK")


if __name__ == "__main__":
    main()
