#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Parse/patch ACPI _LPI packages in a DSDT AML image.

Only the StateFlags integer byte is changed; PkgLength and table length stay
identical, so the only other changed byte is the DSDT header checksum.
"""
import argparse
import hashlib
import json
import os
import sys

CPU_BY_PREFIX = {
    "KryoSilver0": ("CPU0", 0),
    "KryoSilver1": ("CPU1", 1),
    "KryoSilver2": ("CPU2", 2),
    "KryoSilver3": ("CPU3", 3),
    "KryoGold0": ("CPU4", 4),
    "KryoGold1": ("CPU5", 5),
    "KryoGold2": ("CPU6", 6),
    "KryoPrime0": ("CPU7", 7),
}

# Profile -> states to force Flags=1 (C1 is already 1 and is never touched).
# C2 stays 0 in all three variants: it is absent from Qualcomm's MTP profile.
PROFILES = {
    "S1": {"D2", "C3"},
    "S2": {"D2", "C3", "C4", "D4"},
    "S3": {"C3", "C4", "D4", "DRIPS"},
}


def u8(d, o):
    if o >= len(d):
        raise ValueError("read past end at 0x%X" % o)
    return d[o]


def pkglen(d, o):
    """Return (value, offset_after_pkglength)."""
    b = u8(d, o)
    n = b >> 6
    if n == 0:
        return b & 0x3F, o + 1
    v = b & 0x0F
    for k in range(n):
        v |= u8(d, o + 1 + k) << (4 + 8 * k)
    return v, o + 1 + n


def integer(d, o):
    """Decode an AML integer object. Return (value, offset_after)."""
    op = u8(d, o)
    if op == 0x00:
        return 0, o + 1
    if op == 0x01:
        return 1, o + 1
    if op == 0xFF:
        return -1, o + 1
    sizes = {0x0A: 1, 0x0B: 2, 0x0C: 4, 0x0E: 8}
    if op not in sizes:
        raise ValueError("not an integer at 0x%X: 0x%02X" % (o, op))
    sz = sizes[op]
    return int.from_bytes(d[o + 1:o + 1 + sz], "little"), o + 1 + sz


def skip_buffer(d, o):
    """Skip BufferOp 0x11 (PkgLength + payload). Return offset after."""
    if u8(d, o) != 0x11:
        raise ValueError("expected Buffer at 0x%X, got 0x%02X" % (o, u8(d, o)))
    ln, after = pkglen(d, o + 1)
    end = o + 1 + ln
    if end > len(d):
        raise ValueError("buffer past end at 0x%X" % o)
    return end


def find_devices(d):
    """Best-effort scan of DeviceOp (0x5B 0x82) with a valid NameSeg."""
    devs = []
    i = 0
    while True:
        i = d.find(b"\x5b\x82", i)
        if i < 0:
            break
        try:
            ln, after = pkglen(d, i + 2)
            name_off = after
            seg = d[name_off:name_off + 4]
            ok = len(seg) == 4 and all(
                0x41 <= c <= 0x5A or 0x30 <= c <= 0x39 or c == 0x5F for c in seg
            )
            end = i + 2 + ln
            if ok and end <= len(d) and name_off < end:
                devs.append((i, end, seg.decode("ascii")))
        except (ValueError, IndexError):
            pass
        i += 2
    return devs


def container_for(devs, off):
    cand = [x for x in devs if x[0] < off < x[1]]
    if not cand:
        return "?"
    op, end, name = min(cand, key=lambda x: x[1] - x[0])
    return name


def parse_lpi(d, off, devs):
    if d[off:off + 6] != b"\x08_LPI\x12":
        raise ValueError("no Name(_LPI, Package) at 0x%X" % off)
    op = off + 5
    if u8(d, op) != 0x12:
        raise ValueError("_LPI is not a Package at 0x%X" % off)
    ln, p = pkglen(d, op + 1)
    end = op + 1 + ln
    p += 1  # NumElements
    rev, p = integer(d, p)
    level, p = integer(d, p)
    count, p = integer(d, p)
    states = []
    for _ in range(count):
        if u8(d, p) != 0x12:
            raise ValueError("state is not a Package at 0x%X" % p)
        ln2, q = pkglen(d, p + 1)
        send = p + 1 + ln2
        q += 1  # NumElements
        min_res, q = integer(d, q)
        wake, q = integer(d, q)
        flags_off = q
        flags, q = integer(d, q)
        arch, q = integer(d, q)
        res_freq, q = integer(d, q)
        parent, q = integer(d, q)
        entry_off = q
        if u8(d, q) == 0x11:
            q = skip_buffer(d, q)
            entry_kind = "buffer"
            entry_hex = bytes(d[entry_off:q]).hex()
        else:
            entry, q = integer(d, q)
            entry_kind = "integer"
            entry_hex = "0x%X" % entry
        q = skip_buffer(d, q)  # residency counter GAS
        q = skip_buffer(d, q)  # usage counter GAS
        if u8(d, q) != 0x0D:
            raise ValueError("state name is not a String at 0x%X" % q)
        z = d.index(0, q + 1)
        if z >= send:
            raise ValueError("state name crosses package at 0x%X" % q)
        name = d[q + 1:z].decode("ascii")
        states.append({
            "name": name,
            "container": container_for(devs, off),
            "container_off": off,
            "state_off": p,
            "state_end": send,
            "min_residency": min_res,
            "wake_latency": wake,
            "flags": flags,
            "flags_off": flags_off,
            "arch_flags": arch,
            "res_cnt_freq": res_freq,
            "parent": parent,
            "entry_kind": entry_kind,
            "entry": entry_hex,
            "entry_off": entry_off,
        })
        p = send
    if p != end:
        raise ValueError("package walk ended at 0x%X, expected 0x%X" % (p, end))
    return {
        "lpi_off": off,
        "revision": rev,
        "level_id": level,
        "count": count,
        "states": states,
    }


def find_lpis(d):
    devs = find_devices(d)
    out = []
    i = 0
    while True:
        i = d.find(b"\x08_LPI\x12", i)
        if i < 0:
            break
        out.append(parse_lpi(d, i, devs))
        i += 5
    return out


def profile_flags(lpis, profile):
    """Return set of (state_name, flags_off) to enable for a profile."""
    want = PROFILES[profile]
    todo = []
    for lpi in lpis:
        for st in lpi["states"]:
            name = st["name"]
            short = name.rsplit(".", 1)[-1]
            if short in want and st["flags"] == 0:
                todo.append(st)
    return todo


def checksum(d):
    d = bytearray(d)
    d[9] = 0
    d[9] = (-sum(d)) & 0xFF
    return d


def dump(aml, as_json=None):
    d = open(aml, "rb").read()
    lpis = find_lpis(d)
    print("file: %s" % aml)
    print("size: %d  sha1: %s" % (len(d), hashlib.sha1(d).hexdigest()))
    print("header length: %d  checksum: 0x%02X  sum: 0x%02X" % (
        int.from_bytes(d[4:8], "little"), d[9], sum(d) & 0xFF))
    print("_LPI packages: %d  states: %d" % (
        len(lpis), sum(x["count"] for x in lpis)))
    print()
    print("%-6s %-18s %8s %8s %5s %5s %6s %-8s %-12s" % (
        "cont", "state", "min_us", "wake_us", "flags", "arch", "parent",
        "entry", "flags_off"))
    for lpi in lpis:
        for st in lpi["states"]:
            entry = st["entry"] if st["entry_kind"] == "integer" else "buffer"
            print("%-6s %-18s %8d %8d %5d %5d %6d %-8s 0x%06X" % (
                st["container"], st["name"], st["min_residency"],
                st["wake_latency"], st["flags"], st["arch_flags"],
                st["parent"], entry, st["flags_off"]))
        print()
    if as_json:
        with open(as_json, "w", encoding="utf-8") as f:
            json.dump(lpis, f, indent=2, ensure_ascii=False)
        print("json: %s" % as_json)


def build(src, outdir):
    d0 = open(src, "rb").read()
    lpis = find_lpis(d0)
    names = [st["name"] for lpi in lpis for st in lpi["states"]]
    expected = 35
    if len(names) != expected:
        raise SystemExit("expected %d states, found %d" % (expected, len(names)))
    os.makedirs(outdir, exist_ok=True)
    base = os.path.join(outdir, "d2-zf0-ur20-lpi-base.aml")
    open(base, "wb").write(d0)
    print("base: %s  sha1=%s" % (base, hashlib.sha1(d0).hexdigest()))
    for profile in ("S1", "S2", "S3"):
        d = bytearray(d0)
        todo = profile_flags(lpis, profile)
        # Sanity: every target state must be encoded as a single-byte ZeroOp.
        for st in todo:
            if d[st["flags_off"]] != 0x00:
                raise SystemExit("%s: Flags at 0x%X is 0x%02X, not ZeroOp" % (
                    st["name"], st["flags_off"], d[st["flags_off"]]))
            d[st["flags_off"]] = 0x01
        # Recompute only the header checksum.
        d[9] = 0
        d[9] = (-sum(d)) & 0xFF
        dst = os.path.join(outdir, "d2-zf0-ur20-lpi-%s.aml" % profile)
        open(dst, "wb").write(d)
        changed = []
        for i, (a, b) in enumerate(zip(d0, d)):
            if a != b:
                changed.append((i, a, b))
        print("\n%s: %s" % (profile, dst))
        print("  sha1=%s size=%d checksum=0x%02X sum=0x%02X" % (
            hashlib.sha1(d).hexdigest(), len(d), d[9], sum(d) & 0xFF))
        print("  enabled: %s" % ", ".join(sorted({st["name"] for st in todo})))
        print("  changed bytes: %d (flags=%d + checksum=1)" % (
            len(changed), len(todo)))
        for off, a, b in changed:
            label = "checksum"
            for st in todo:
                if st["flags_off"] == off:
                    label = st["name"]
                    break
            print("    0x%06X: 0x%02X -> 0x%02X  %s" % (off, a, b, label))


def verify(aml, profile):
    """Compare one profile against the base bytes and print a compact summary."""
    d0 = open(os.path.join(os.path.dirname(aml), "d2-zf0-ur20-lpi-base.aml"), "rb").read()
    d = open(aml, "rb").read()
    lpis = find_lpis(d0)
    diff = [(i, a, b) for i, (a, b) in enumerate(zip(d0, d)) if a != b]
    flags = {}
    for lpi in lpis:
        for st in lpi["states"]:
            flags[st["name"]] = d[st["flags_off"]]
    print("%s: diff bytes=%d flags: %s" % (
        profile, len(diff),
        " ".join("%s=%d" % (k, v) for k, v in flags.items() if k.startswith(("platform", "L3")))))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("dump")
    p.add_argument("aml")
    p.add_argument("--json")
    p = sub.add_parser("build")
    p.add_argument("src")
    p.add_argument("outdir")
    p = sub.add_parser("verify")
    p.add_argument("aml")
    args = ap.parse_args()
    if args.cmd == "dump":
        dump(args.aml, args.json)
    elif args.cmd == "build":
        build(args.src, args.outdir)
    elif args.cmd == "verify":
        verify(args.aml, os.path.basename(args.aml))


if __name__ == "__main__":
    main()
