#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_p2.py - INDEPENDENT verification of the P2 diagnostic artifact.

Artifact under test:
    out/qcdxkm8250-s4a-p2.unsigned.sys
produced by patcher's patch_p2.py from the signed deployed s4a copy
    qcdxkm8250-s4a.base.sys

This verifier does NOT trust the patcher: every expected value is re-derived
from qcdxkm8250-s4a.base.sys and from the task spec:
  * base integrity (sha256/sha1/size)
  * own PE32+ ARM64 parser (struct, no pefile-only assumptions)
  * RVA 0x1d1b8 -> file offset 0x1b7b8, base dword 0x0007a120
  * expected new dword 0x004c4b40 (10x; or factor declared in PATCH-P2.txt)
  * output truncated exactly at the base certificate offset 0x2c5400,
    security dir (0,0), no cert bytes remain
  * byte-exact diff vs base over the whole output: only the declared spans
    may differ (4 patch bytes @0x1b7b8, 4 checksum bytes @0x150,
     8 security-dir bytes @0x1a0 zeroed)
  * independent PE checksum recomputation == stored value (and the same
    implementation validated on the base file)
  * FUN_14001d0b0 code bytes [RVA 0x1d0b0, 0x1d1b8) byte-identical to base;
    `ldr w24,#0x1d1b8` word 0x18000758 @RVA 0x1d0d0 unchanged; both loops
    and log ids 0x1e5e / 0x1e72 intact
  * determinism: re-run patch_p2.py into out/_recheck.unsigned.sys and
    compare sha256 (declared artifact is never overwritten)
  * rollback: base copy and the signed original are untouched

Exit codes: 0 = all checks PASS, 1 = at least one check FAIL,
            2 = artifact or required input missing (also a FAIL for the task).

Run (default = declared x10 artifact, unchanged behavior):
    python verify_p2.py

Variant runs use optional flags (backward compatible; defaults reproduce the
x10 run above):
    python verify_p2.py --factor 5 \
        --artifact out/qcdxkm8250-s4a-p2x5.unsigned.sys \
        --declaration PATCH-P2-x5.txt \
        --recheck out/_recheck_x5.unsigned.sys \
        --other-artifact out/qcdxkm8250-s4a-p2.unsigned.sys \
        --other-sha256 d9dbf692... --expect "PATCH-P2.txt=04e8e4fd..."
The expected new dword is always re-derived as OLD_DWORD * FACTOR; it is never
read from the patcher. --factor 5 => 0x002625A0, --factor 10 (default) =>
0x004C4B40.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import time

# --------------------------------------------------------------------------
# paths / constants
# --------------------------------------------------------------------------
WORK = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(WORK, "qcdxkm8250-s4a.base.sys")
OUT = os.path.join(WORK, "out", "qcdxkm8250-s4a-p2.unsigned.sys")
PATCHER = os.path.join(WORK, "patch_p2.py")
PATCH_TXT = os.path.join(WORK, "PATCH-P2.txt")
RECHECK = os.path.join(WORK, "out", "_recheck.unsigned.sys")
SIGNED_ORIG = r"C:\elish-pc\work\dev\signed\qcdxkm8250-s4a.sys"
DEFAULT_OUT = OUT
DEFAULT_PATCH_TXT = PATCH_TXT
DEFAULT_RECHECK = RECHECK

# optional cross-checks for variant runs (set from CLI in main())
OTHER_ARTIFACT = None      # path of another declared artifact that must stay intact
OTHER_SHA256 = None        # expected sha256 of OTHER_ARTIFACT
EXPECT_FILES = []          # list of (path, expected sha256) that must stay intact

BASE_SHA256 = "1b88c001febcd25a6647474f60284b71635a267eaf44c915ebbff6543ee1fd35"
BASE_SHA1 = "460a6adb796e9cb3cc41595af2aa985fe90e14f0"
BASE_SIZE = 2907392

PATCH_RVA = 0x1D1B8
PATCH_FILEOFF = 0x1B7B8
OLD_DWORD = 0x0007A120          # 500000
SPEC_FACTOR = 10
NEW_DWORD = OLD_DWORD * SPEC_FACTOR   # 0x004C4B40 = 5000000 (re-derived, not trusted)
CERT_OFF = 0x2C5400
CERT_SZ = 0x900
CHK_OFF = 0x150
SECDIR_OFF = 0x1A0
FUNC_RVA = 0x1D0B0
FUNC_LEN = 0x1D1B8 - 0x1D0B0   # 264
LDR_SITE_RVA = 0x1D0D0
LDR_WORD = 0x18000758

# words of FUN_14001d0b0 that must not change (re-derived from base disasm)
FUNC_WORDS = {
    0x1D0D0: 0x18000758,   # ldr w24, #0x1d1b8
    0x1D0FC: 0xF9400728,   # ldr x8, [x25, #8]  (KeStallExecutionProcessor ptr)
    0x1D10C: 0x6B1802BF,   # cmp w21, w24        (loop1 unsigned limit)
    0x1D110: 0x54FFFEC3,   # b.lo #0x1d0e8
    0x1D138: 0x5283CBC0,   # mov w0, #0x1e5e     (loop1 timeout log id)
    0x1D160: 0x721F793F,   # tst w9, #0xfffffffe (loop2 RBBM_STATUS ready)
    0x1D16C: 0xD63F0100,   # blr x8
    0x1D174: 0x6B18027F,   # cmp w19, w24        (loop2 unsigned limit)
    0x1D178: 0x54FFFEC3,   # b.lo #0x1d150
    0x1D194: 0x5283CE40,   # mov w0, #0x1e72     (loop2 timeout log id)
}


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
class Fail(Exception):
    pass


def expect(cond, msg):
    if not cond:
        raise Fail(msg)


def sha256_bytes(d):
    return hashlib.sha256(d).hexdigest()


def sha1_bytes(d):
    return hashlib.sha1(d).hexdigest()


def read(path):
    with open(path, "rb") as f:
        return f.read()


def u16(d, o):
    return struct.unpack_from("<H", d, o)[0]


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def u64(d, o):
    return struct.unpack_from("<Q", d, o)[0]


class PE:
    """Minimal own PE32+ parser (no pefile)."""

    def __init__(self, data, tag):
        self.d = bytes(data)
        self.tag = tag
        expect(len(self.d) >= 0x40, f"{tag}: file too small")
        expect(self.d[:2] == b"MZ", f"{tag}: no MZ signature")
        self.e_lfanew = u32(self.d, 0x3C)
        expect(self.d[self.e_lfanew:self.e_lfanew + 4] == b"PE\0\0",
               f"{tag}: no PE signature at e_lfanew={self.e_lfanew:#x}")
        coff = self.e_lfanew + 4
        self.machine = u16(self.d, coff)
        self.nsec = u16(self.d, coff + 2)
        self.opt_size = u16(self.d, coff + 16)
        self.opt = coff + 20
        self.magic = u16(self.d, self.opt)
        expect(self.magic == 0x20B, f"{tag}: not PE32+ (magic {self.magic:#x})")
        self.imagebase = u64(self.d, self.opt + 24)
        self.sizeimage = u32(self.d, self.opt + 56)
        self.cks_off = self.opt + 64
        self.cks = u32(self.d, self.cks_off)
        self.secdir_off = self.opt + 112 + 4 * 8
        self.cert_off = u32(self.d, self.secdir_off)
        self.cert_sz = u32(self.d, self.secdir_off + 4)
        self.section_table_off = self.opt + self.opt_size
        self.sections = []
        for i in range(self.nsec):
            o = self.section_table_off + 40 * i
            name = self.d[o:o + 8].rstrip(b"\0").decode("latin1")
            vs, va, rs, ra = struct.unpack_from("<4I", self.d, o + 8)
            self.sections.append({"name": name, "va": va, "vs": vs,
                                  "ra": ra, "rs": rs})
        self.section_table = self.d[self.section_table_off:
                                    self.section_table_off + 40 * self.nsec]

    def sec(self, name):
        for s in self.sections:
            if s["name"] == name:
                return s
        raise Fail(f"{self.tag}: section {name} missing")

    def off(self, rva, n=1):
        for s in self.sections:
            if s["va"] <= rva and (rva - s["va"]) + n <= s["vs"] and \
                    (rva - s["va"]) + n <= s["rs"]:
                return s["ra"] + (rva - s["va"])
        raise Fail(f"{self.tag}: RVA {rva:#x} (+{n}) not mapped to raw data")

    def raw_end(self):
        return max(s["ra"] + s["rs"] for s in self.sections)


def pe_checksum(data, chk_off):
    """Classic IMAGE_OPTIONAL_HEADER.CheckSum over the whole file."""
    d = bytearray(data)
    if len(d) < chk_off + 4:
        raise Fail("checksum: file too small")
    d[chk_off:chk_off + 4] = b"\0\0\0\0"
    s = 0
    n = len(d)
    if n % 2:
        d += b"\0"
    for i in range(0, len(d), 2):
        s += d[i] | (d[i + 1] << 8)
        s = (s & 0xFFFF) + (s >> 16)
    s = (s & 0xFFFF) + (s >> 16)
    return (s + n) & 0xFFFFFFFF


def dword_bytes(v):
    return struct.pack("<I", v)


def tail(s, n=15):
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n - 3] + "..."


# --------------------------------------------------------------------------
# results framework
# --------------------------------------------------------------------------
RESULTS = []      # (id, title, ok, detail)


def run_check(cid, title, fn):
    t0 = time.time()
    try:
        detail = fn()
        ok = True
    except Fail as e:
        ok = False
        detail = str(e)
    except Exception as e:  # unexpected internal error => FAIL, never crash
        ok = False
        detail = f"unexpected internal error: {e!r}"
    RESULTS.append({"id": cid, "title": title, "ok": ok,
                    "detail": detail if isinstance(detail, str) else str(detail)})
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {cid} {title}")
    for line in str(detail).splitlines():
        print(f"         {line}")
    if not ok:
        print(f"         ^ FAILURE (check {cid})")
    return ok


# --------------------------------------------------------------------------
# main verification
# --------------------------------------------------------------------------
def main(argv=None):
    # optional CLI flags: defaults exactly reproduce the original x10 verification
    global OUT, PATCH_TXT, RECHECK, SPEC_FACTOR, NEW_DWORD
    global OTHER_ARTIFACT, OTHER_SHA256, EXPECT_FILES

    ap = argparse.ArgumentParser(
        description="Independent verification of a qcdxkm8250-s4a P2 timeout-"
                    "literal patch variant (default: declared x10 artifact).")
    ap.add_argument("--artifact", default=DEFAULT_OUT,
                    help="artifact to verify (default: out/qcdxkm8250-s4a-p2.unsigned.sys)")
    ap.add_argument("--factor", type=int, default=10,
                    help="expected timeout factor; expected new dword = old * FACTOR "
                         "(default: 10)")
    ap.add_argument("--declaration", default=DEFAULT_PATCH_TXT,
                    help="patcher declaration file to cross-check (default: PATCH-P2.txt)")
    ap.add_argument("--recheck", default=DEFAULT_RECHECK,
                    help="temp output for the determinism re-run "
                         "(default: out/_recheck.unsigned.sys; always deleted)")
    ap.add_argument("--other-artifact", default=None,
                    help="another artifact that must remain byte-identical")
    ap.add_argument("--other-sha256", default=None,
                    help="expected sha256 of --other-artifact")
    ap.add_argument("--expect", action="append", default=[], metavar="PATH=SHA256",
                    help="file that must remain unchanged with the given sha256 "
                         "(repeatable)")
    args = ap.parse_args(argv)

    def absp(p):
        return p if os.path.isabs(p) else os.path.normpath(os.path.join(WORK, p))

    OUT = absp(args.artifact)
    PATCH_TXT = absp(args.declaration)
    RECHECK = absp(args.recheck)
    OTHER_ARTIFACT = absp(args.other_artifact) if args.other_artifact else None
    OTHER_SHA256 = args.other_sha256
    EXPECT_FILES = []
    for spec in args.expect:
        if "=" not in spec:
            print(f"invalid --expect {spec!r}; want PATH=SHA256", file=sys.stderr)
            return 2
        p, h = spec.rsplit("=", 1)
        EXPECT_FILES.append((absp(p), h.strip()))

    if args.factor < 2:
        print(f"invalid --factor {args.factor}: must be >= 2", file=sys.stderr)
        return 2
    SPEC_FACTOR = args.factor
    NEW_DWORD = OLD_DWORD * SPEC_FACTOR
    if NEW_DWORD >= (1 << 31):
        print(f"invalid --factor {args.factor}: new value {NEW_DWORD:#x} >= 2^31",
              file=sys.stderr)
        return 2
    if OTHER_ARTIFACT and not OTHER_SHA256:
        print("--other-artifact requires --other-sha256", file=sys.stderr)
        return 2

    print("=" * 78)
    print("verify_p2.py - independent verification of the P2 artifact")
    print(f"workspace : {WORK}")
    print(f"base      : {BASE}")
    print(f"artifact  : {OUT}")
    print(f"factor    : x{SPEC_FACTOR} (expected new dword = "
          f"{SPEC_FACTOR} * {OLD_DWORD:#x} = {NEW_DWORD:#010x})")
    if PATCH_TXT != DEFAULT_PATCH_TXT:
        print(f"declaration: {PATCH_TXT}")
    if OTHER_ARTIFACT:
        print(f"other artifact to keep intact: {OTHER_ARTIFACT} "
              f"sha256 {OTHER_SHA256}")
    for p, h in EXPECT_FILES:
        print(f"must stay unchanged: {p} sha256 {h}")
    print("=" * 78)

    state = {}
    ok_base = True
    ok_out = True

    # ---------------- C1: base integrity ---------------------------------
    def c1():
        expect(os.path.isfile(BASE), f"base copy missing: {BASE}")
        d = read(BASE)
        state["base"] = d
        h256 = sha256_bytes(d)
        h1 = sha1_bytes(d)
        expect(len(d) == BASE_SIZE,
               f"size {len(d)} != expected {BASE_SIZE} ({BASE_SIZE:#x})")
        expect(h256 == BASE_SHA256,
               f"sha256 {h256} != expected {BASE_SHA256}")
        expect(h1 == BASE_SHA1,
               f"sha1 {h1} != expected {BASE_SHA1}")
        lines = [f"size      : {len(d)} ({len(d):#x})",
                 f"sha256    : {h256}",
                 f"sha1      : {h1}"]
        if os.path.isfile(SIGNED_ORIG):
            dh = sha256_bytes(read(SIGNED_ORIG))
            state["signed_orig_sha"] = dh
            expect(dh == BASE_SHA256,
                   f"signed original {SIGNED_ORIG} sha256 {dh} != base sha256")
            lines.append(f"signed orig: {SIGNED_ORIG} sha256 == base (matches)")
        else:
            state["signed_orig_sha"] = None
            lines.append(f"signed orig: {SIGNED_ORIG} ABSENT (cannot cross-check)")
        return "\n".join(lines)

    # ---------------- C2: re-derive expected patch ----------------------
    def c2():
        bd = state["base"]
        bp = PE(bd, "base")
        state["base_pe"] = bp
        sections = ", ".join(s["name"] for s in bp.sections)
        expect(bp.e_lfanew == 0xF8, f"base e_lfanew {bp.e_lfanew:#x} != 0xf8")
        expect(bp.machine == 0xAA64,
               f"base machine {bp.machine:#x} != ARM64 0xaa64")
        expect(bp.nsec == 10, f"base NumberOfSections {bp.nsec} != 10")
        expect(bp.imagebase == 0x140000000,
               f"base ImageBase {bp.imagebase:#x} != 0x140000000")
        expect(bp.opt_size == 0xF0, f"base SizeOfOptionalHeader {bp.opt_size:#x} != 0xf0")
        text = bp.sec(".text")
        expect(text["va"] == 0x2000 and text["ra"] == 0x600,
               f"base .text va/ra {text['va']:#x}/{text['ra']:#x} != 0x2000/0x600")

        off = bp.off(PATCH_RVA, 8)
        expect(off == PATCH_FILEOFF,
               f"base RVA {PATCH_RVA:#x} maps to file {off:#x} != {PATCH_FILEOFF:#x}")
        expect(CHK_OFF == bp.cks_off,
               f"base checksum field offset {bp.cks_off:#x} != {CHK_OFF:#x}")
        expect(SECDIR_OFF == bp.secdir_off,
               f"base security dir offset {bp.secdir_off:#x} != {SECDIR_OFF:#x}")

        base_dword = u32(bd, off)
        expect(base_dword == OLD_DWORD,
               f"base dword @RVA {PATCH_RVA:#x} = {base_dword:#010x} != "
               f"expected {OLD_DWORD:#010x}")
        expect(u32(bd, off + 4) == 0,
               f"base dword after literal = {u32(bd, off + 4):#010x}, expected 0 padding")

        # expected new value re-derived from OLD_DWORD * FACTOR - never read from patcher
        expect(u32(dword_bytes(NEW_DWORD), 0) == NEW_DWORD, "dword pack roundtrip")
        expect(NEW_DWORD == OLD_DWORD * SPEC_FACTOR,
               f"independently derived new dword {NEW_DWORD:#010x} != "
               f"{SPEC_FACTOR} * {OLD_DWORD:#x}")
        state["base_dword"] = base_dword
        state["new_dword"] = NEW_DWORD

        # base certificate layout (basis for truncation check)
        expect(bp.cert_off == CERT_OFF,
               f"base security dir offset {bp.cert_off:#x} != 0x2c5400")
        expect(bp.cert_sz == CERT_SZ,
               f"base security dir size {bp.cert_sz:#x} != 0x900")
        expect(bp.cert_off + bp.cert_sz == len(bd),
               f"base cert end {bp.cert_off + bp.cert_sz:#x} != file size {len(bd):#x}")
        expect(bp.raw_end() == bp.cert_off,
               f"base last raw section end {bp.raw_end():#x} != cert offset {bp.cert_off:#x}")
        state["cert_off"] = bp.cert_off
        state["cert_sz"] = bp.cert_sz
        state["base_cks"] = bp.cks

        detail = [f"e_lfanew={bp.e_lfanew:#x} machine={bp.machine:#x} "
                  f"nsec={bp.nsec} imagebase={bp.imagebase:#x}",
                  f"sections : {sections}",
                  f"RVA {PATCH_RVA:#x} -> file {off:#x} (expected {PATCH_FILEOFF:#x})",
                  f"base dword = {base_dword:#010x} ({base_dword})",
                  f"expected new dword (spec x{SPEC_FACTOR}, re-derived) = "
                  f"{NEW_DWORD:#010x} ({NEW_DWORD}; = {SPEC_FACTOR} * {OLD_DWORD:#x})",
                  f"base cert: off={bp.cert_off:#x} size={bp.cert_sz:#x} "
                  f"end={bp.cert_off + bp.cert_sz:#x} == file size"]
        return "\n".join(detail)

    # ---------------- C3: output PE validity / cert strip ---------------
    def c3():
        if not os.path.isfile(OUT):
            raise Fail(f"artifact missing: {OUT}")
        od = read(OUT)
        state["out"] = od
        state["out_sha256"] = sha256_bytes(od)
        state["out_sha1"] = sha1_bytes(od)
        bp = state["base_pe"]
        op = PE(od, "out")
        state["out_pe"] = op

        expect(len(od) == state["cert_off"],
               f"output size {len(od)} ({len(od):#x}) != cert offset "
               f"{state['cert_off']} ({state['cert_off']:#x})")
        expect(op.e_lfanew == 0xF8,
               f"output e_lfanew {op.e_lfanew:#x} != 0xf8")
        expect(op.machine == 0xAA64,
               f"output machine {op.machine:#x} != ARM64 0xaa64")
        expect(op.nsec == bp.nsec,
               f"output NumberOfSections {op.nsec} != base {bp.nsec}")
        expect(op.opt_size == bp.opt_size,
               f"output SizeOfOptionalHeader {op.opt_size:#x} != base {bp.opt_size:#x}")
        expect(op.imagebase == bp.imagebase,
               f"output ImageBase {op.imagebase:#x} != base {bp.imagebase:#x}")
        expect(op.sizeimage == bp.sizeimage,
               f"output SizeOfImage {op.sizeimage:#x} != base {bp.sizeimage:#x}")
        expect(op.section_table == bp.section_table,
               "output section table differs from base")
        expect(op.cert_off == 0 and op.cert_sz == 0,
               f"output security dir = ({op.cert_off:#x}, {op.cert_sz:#x}) != (0, 0)")
        expect(od[SECDIR_OFF:SECDIR_OFF + 8] == b"\0" * 8,
               f"output security dir bytes @{SECDIR_OFF:#x} not zero: "
               f"{od[SECDIR_OFF:SECDIR_OFF + 8].hex(' ')}")
        # certificate bytes must be gone: output ends exactly where base cert starts
        expect(len(od) == bp.cert_off, "output not truncated at certificate start")
        state["out_pe"] = op
        lines = [f"size      : {len(od)} ({len(od):#x}) == base cert offset",
                 f"sha256    : {state['out_sha256']}",
                 f"sha1      : {state['out_sha1']}",
                 f"PE32+ ARM64, e_lfanew={op.e_lfanew:#x}, imagebase={op.imagebase:#x}, "
                 f"nsec={op.nsec}, section table == base",
                 f"security dir = ({op.cert_off}, {op.cert_sz}) -> zeroed; "
                 f"certificate ({state['cert_sz']:#x} bytes) removed"]
        return "\n".join(lines)

    # ---------------- C4: byte-exact diff vs base -----------------------
    def c4():
        bd = state["base"]
        od = state["out"]
        op = state["out_pe"]
        n = len(od)
        expect(n <= len(bd), f"output ({n:#x}) larger than base ({len(bd):#x})")

        allowed = {}

        def allow_range(off, old, new, desc):
            expect(len(old) == len(new), f"internal: {desc} span length")
            for k in range(len(old)):
                key = off + k
                expect(key not in allowed, f"internal: overlapping allowed span {key:#x}")
                allowed[key] = (old[k], new[k], desc)

        # (a) 4 patch bytes
        patch_old = bd[PATCH_FILEOFF:PATCH_FILEOFF + 4]
        patch_new = dword_bytes(state["new_dword"])
        expect(patch_old == dword_bytes(state["base_dword"]),
               f"base patch bytes {patch_old.hex(' ')} != base dword")
        allow_range(PATCH_FILEOFF, patch_old, patch_new, "patch literal")
        # (b) PE checksum field
        allow_range(CHK_OFF, bd[CHK_OFF:CHK_OFF + 4], od[CHK_OFF:CHK_OFF + 4],
                    "PE checksum")
        # (c) security directory zeroed
        allow_range(SECDIR_OFF, bd[SECDIR_OFF:SECDIR_OFF + 8], b"\0" * 8,
                    "security dir")

        unexpected = []
        changed = 0
        per_span = {}
        for i in range(n):
            if bd[i] == od[i]:
                continue
            changed += 1
            exp = allowed.get(i)
            if exp is None:
                unexpected.append((i, bd[i], od[i], "outside declared spans"))
            elif (bd[i], od[i]) != exp[:2]:
                unexpected.append((i, bd[i], od[i],
                                   f"unexpected value in {exp[2]} span "
                                   f"(want {exp[1]:02x})"))
            else:
                per_span[exp[2]] = per_span.get(exp[2], 0) + 1
        if unexpected:
            shown = "; ".join(f"fileoff {o:#x}: {b:02x}->{a:02x} ({why})"
                              for o, b, a, why in unexpected[:40])
            raise Fail(f"{len(unexpected)} unexpected differing byte(s): {shown}")
        expect(od[PATCH_FILEOFF:PATCH_FILEOFF + 4] == patch_new,
               f"patch bytes {od[PATCH_FILEOFF:PATCH_FILEOFF + 4].hex(' ')} != "
               f"{patch_new.hex(' ')}")
        # no base bytes beyond cert may survive (truncation)
        expect(n == state["cert_off"], "output length != cert offset")
        span_txt = ", ".join(f"{k}: {v} byte(s)" for k, v in sorted(per_span.items()))
        lines = [f"compared [0, {n:#x}) (full output) vs base; "
                 f"output tail (base cert area) correctly absent",
                 f"total differing bytes: {changed} - all inside declared spans",
                 f"per-span changed bytes : {span_txt if span_txt else '(none)'}",
                 f"patch span @{PATCH_FILEOFF:#x}: "
                 f"{patch_old.hex(' ')} -> {patch_new.hex(' ')}",
                 f"checksum span @{CHK_OFF:#x}: "
                 f"{bd[CHK_OFF:CHK_OFF+4].hex(' ')} -> "
                 f"{od[CHK_OFF:CHK_OFF+4].hex(' ')}",
                 f"secdir span @{SECDIR_OFF:#x}: "
                 f"{bd[SECDIR_OFF:SECDIR_OFF+8].hex(' ')} -> "
                 f"{od[SECDIR_OFF:SECDIR_OFF+8].hex(' ')}"]
        return "\n".join(lines)

    # ---------------- C5: PE checksum -----------------------------------
    def c5():
        bd = state["base"]
        od = state["out"]
        bp = state["base_pe"]
        op = state["out_pe"]
        base_stored = bp.cks
        base_calc = pe_checksum(bd, bp.cks_off)
        expect(base_stored == base_calc,
               f"checksum-function sanity: base stored {base_stored:#010x} != "
               f"computed {base_calc:#010x} (recomputation method broken)")
        expect(base_stored == state["base_cks"], "base checksum changed between checks")
        out_stored = op.cks
        out_calc = pe_checksum(od, op.cks_off)
        expect(out_stored == out_calc,
               f"output stored checksum {out_stored:#010x} != independent "
               f"recomputation {out_calc:#010x}")
        expect(out_stored == u32(od, CHK_OFF), "checksum field offset mismatch")
        # pefile cross-check (second independent implementation)
        pefile_note = ""
        try:
            import pefile
            pf = pefile.PE(OUT)
            try:
                pf_calc = pf.generate_checksum()
            finally:
                pf.close()
            expect(pf_calc == out_stored,
                   f"pefile.generate_checksum {pf_calc:#010x} != stored {out_stored:#010x}")
            pefile_note = f"pefile.generate_checksum = {pf_calc:#010x} (matches)"
        except ImportError:
            pefile_note = "pefile unavailable - own implementation used (still validated on base)"
        lines = [f"base    stored {base_stored:#010x} == own recomputation "
                 f"{base_calc:#010x} (function validated)",
                 f"output  stored {out_stored:#010x} == own recomputation "
                 f"{out_calc:#010x}",
                 pefile_note]
        return "\n".join(lines)

    # ---------------- C6: function/code integrity -----------------------
    def c6():
        bd = state["base"]
        od = state["out"]
        try:
            import capstone
            cs = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
            cs.detail = False
            have_cs = True
        except ImportError:
            cs = None
            have_cs = False

        bp = state["base_pe"]
        op = state["out_pe"]
        foff = bp.off(FUNC_RVA, FUNC_LEN)
        expect(foff == op.off(FUNC_RVA, FUNC_LEN),
               "function raw offset differs between base and output")
        fbase = bd[foff:foff + FUNC_LEN]
        fout = od[foff:foff + FUNC_LEN]
        expect(len(fbase) == FUNC_LEN, "function span out of range")
        expect(fout == fbase, "FUN_14001d0b0 code bytes changed")
        if fout != fbase:
            fd = next(i for i in range(FUNC_LEN) if fout[i] != fbase[i])
            raise Fail(f"first differing function byte at RVA {FUNC_RVA + fd:#x}")
        # every declared key word unchanged in the output
        for woff, w in FUNC_WORDS.items():
            o = op.off(woff, 4)
            got_b = u32(bd, bp.off(woff, 4))
            got_o = u32(od, o)
            expect(got_o == w,
                   f"instruction word @RVA {woff:#x} = {got_o:#010x}, expected {w:#010x}")
            expect(got_o == got_b,
                   f"instruction word @RVA {woff:#x} changed vs base")
        # ldr literal site word
        ldr_off = op.off(LDR_SITE_RVA, 4)
        expect(u32(od, ldr_off) == LDR_WORD,
               f"word @RVA {LDR_SITE_RVA:#x} = {u32(od, ldr_off):#010x} != {LDR_WORD:#010x}")
        # literal target still 0x1d1b8: decode imm19 of the LDR
        imm19 = (LDR_WORD >> 5) & 0x7FFFF
        if imm19 & (1 << 18):
            imm19 -= 1 << 19
        target = LDR_SITE_RVA + (imm19 << 2)
        expect(target == PATCH_RVA,
               f"ldr literal target {target:#x} != RVA {PATCH_RVA:#x}")

        # capstone semantic confirmation (base and output code identical)
        if have_cs:
            def dis(code, addr):
                return list(cs.disasm(code, addr))
            ins_base = dis(fbase, FUNC_RVA)
            ins_out = dis(fout, FUNC_RVA)
            expect([i.bytes for i in ins_base] == [i.bytes for i in ins_out],
                   "capstone: function disassembly bytes differ")
            txt = "\n".join(f"{i.address:#x}: {i.mnemonic} {i.op_str}"
                            for i in ins_out)
            expect(re.search(r"ldr\s+w24, #0x1d1b8", txt),
                   "capstone: 'ldr w24, #0x1d1b8' not found")
            expect(re.search(r"tst\s+w9, #0xfffffffe", txt),
                   "capstone: 'tst w9, #0xfffffffe' (loop2 condition) not found")
            expect(re.search(r"mov\s+w0, #0x1e5e", txt),
                   "capstone: loop1 timeout log id 0x1e5e not found")
            expect(re.search(r"mov\s+w0, #0x1e72", txt),
                   "capstone: loop2 timeout log id 0x1e72 not found")
            cs_note = (f"capstone: {len(ins_out)} instrs identical base==output, "
                       "ldr/tst/log-ids intact")
        else:
            cs_note = "capstone unavailable - raw-word checks only"
        lines = [f"FUN_14001d0b0 [RVA {FUNC_RVA:#x}, file {foff:#x}, {FUNC_LEN} bytes]: "
                 "byte-identical to base",
                 f"ldr w24,#0x1d1b8 word @RVA {LDR_SITE_RVA:#x} = "
                 f"{LDR_WORD:#010x} unchanged; decoded literal target = {target:#x}",
                 "key instruction words unchanged: " +
                 ", ".join(f"{w:#x}={v:#010x}" for w, v in sorted(FUNC_WORDS.items())),
                 cs_note,
                 "only the 4-byte literal dword changed; no code byte was patched"]
        return "\n".join(lines)

    # ---------------- C7: value sanity / loop semantics -----------------
    def c7():
        old = state["base_dword"]
        new = state["new_dword"]
        expect(old == OLD_DWORD,
               f"old {old:#x} != expected base value {OLD_DWORD:#x}")
        expect(new == old * SPEC_FACTOR,
               f"new {new:#x} != {SPEC_FACTOR} * old {old:#x}")
        expect(new % old == 0 and new // old == SPEC_FACTOR,
               f"factor new/old = {new}/{old} is not exactly x{SPEC_FACTOR}")
        expect(new < (1 << 31),
               f"new {new:#x} >= 2^31 (unsigned/signed compare edge)")
        expect(new < (1 << 32), "new not representable as 32-bit")
        expect((new & 0xFFFFFFFF) == new, "new dword not 32-bit clean")
        # unsigned limit check: loop uses cmp Wn,W24 + b.lo => unsigned compare,
        # any value with bit31=0 is safe; both 0x26_25A0 and 0x4C_4B40 are < 2^31
        shifted = new >> 31
        expect(shifted == 0, "new has bit 31 set")
        lines = [f"old = {old:#010x} = {old} loop iterations (~{old/1e6:.1f} s nominal)",
                 f"new = {new:#010x} = {new} loop iterations (~{new/1e6:.1f} s nominal)",
                 f"factor = new/old = {new/old:.0f}x exactly (spec x{SPEC_FACTOR}); "
                 f"new < 2^31 ({1<<31}) so unsigned cmp/b.lo limit remains valid",
                 "both loops (RPTR log-id 0x1e5e and RBBM_STATUS log-id 0x1e72) "
                 "share the same w24 limit -> both gain the longer timeout"]
        return "\n".join(lines)

    # ---------------- C8: declaration-file consistency ------------------
    def c8():
        decl_name = os.path.basename(PATCH_TXT)
        expect(os.path.isfile(PATCH_TXT),
               f"declaration file missing: {PATCH_TXT}")
        txt = read(PATCH_TXT).decode("utf-8", "replace")
        low = txt.lower()
        compact = low.replace("0x", "").replace(" ", "").replace("_", "")
        problems = []
        # declared output hash / size must match actual artifact
        if state["out_sha256"].lower() not in compact:
            problems.append(f"output sha256 not declared in {decl_name}")
        if state["out_sha1"].lower() not in compact:
            problems.append(f"output sha1 not declared in {decl_name}")
        if BASE_SHA256.lower() not in compact:
            problems.append(f"base sha256 not declared in {decl_name}")
        new_hex = f"{NEW_DWORD:x}"   # x10: 4c4b40, x5: 2625a0
        for token, what in [("1d1b8", "patch RVA"), ("1b7b8", "patch file offset"),
                            ("7a120", f"old dword {OLD_DWORD:#x}"),
                            (new_hex, f"new dword {NEW_DWORD:#x}"),
                            ("2c5400", "certificate offset 0x2c5400")]:
            if token not in compact:
                problems.append(f"{what} not declared")
        m = re.search(r"factor\s*[:=]?\s*(?:x\s*)?(\d+)", low)
        declared_factor = int(m.group(1)) if m else None
        if declared_factor is not None and declared_factor != SPEC_FACTOR:
            problems.append(f"declared factor {declared_factor} != {SPEC_FACTOR}")
        if problems:
            raise Fail("; ".join(problems))
        lines = [f"{decl_name} found; declares base sha256, both dwords, RVA "
                 f"{PATCH_RVA:#x}/file {PATCH_FILEOFF:#x}, cert off {CERT_OFF:#x},",
                 f"declared factor = {declared_factor if declared_factor is not None else 'n/a'} "
                 f"(spec {SPEC_FACTOR}), declared output sha256/sha1 == actual"]
        return "\n".join(lines)

    # ---------------- C9: determinism re-run ----------------------------
    def c9():
        expect(os.path.isfile(PATCHER), f"patcher script missing: {PATCHER}")
        src = read(PATCHER).decode("utf-8", "replace")
        flag = None
        for cand in ("--out", "--output", "-o"):
            if re.search(re.escape(cand) + r"\b", src):
                flag = cand
                break
        expect(flag is not None,
               "patch_p2.py has no --out/--output/-o CLI flag; refusing to re-run "
               "because it could overwrite the declared artifact")
        before_sha = state["out_sha256"]
        before_len = len(state["out"])
        if os.path.exists(RECHECK):
            os.remove(RECHECK)
        cmd = [sys.executable, PATCHER]
        # x10 is patch_p2.py's default; pass --factor only for other variants
        if SPEC_FACTOR != 10:
            cmd += ["--factor", str(SPEC_FACTOR)]
        cmd += [flag, RECHECK]
        print(f"         re-running: {' '.join(cmd)}")
        try:
            try:
                p = subprocess.run(cmd, cwd=WORK, capture_output=True, text=True,
                                   timeout=300)
            except subprocess.TimeoutExpired:
                raise Fail("determinism re-run timed out (300 s)")
            out_txt = (p.stdout or "") + (p.stderr or "")
            expect(p.returncode == 0,
                   f"determinism re-run exited {p.returncode}; output tail: "
                   f"{tail(out_txt, 400)}")
            # declared artifact must not have been touched by the re-run
            now_sha = sha256_bytes(read(OUT)) if os.path.isfile(OUT) else None
            expect(now_sha == before_sha,
                   f"declared artifact was overwritten/modified during re-run "
                   f"({before_sha} -> {now_sha})")
            expect(os.path.isfile(RECHECK),
                   f"re-run did not create {RECHECK}")
            rd = read(RECHECK)
            rsha = sha256_bytes(rd)
            rlen = len(rd)
            expect(rsha == before_sha,
                   f"re-run sha256 {rsha} != declared artifact sha256 {before_sha}")
            expect(rd == state["out"], "re-run bytes differ from declared artifact")
            expect(rlen == before_len, f"re-run size {rlen} != {before_len}")
        finally:
            if os.path.exists(RECHECK):
                os.remove(RECHECK)
        state["recheck_sha"] = rsha
        lines = [f"re-run command : {' '.join(cmd)} (cwd={WORK})",
                 f"re-run result  : exit 0, size {rlen} ({rlen:#x}), "
                 f"sha256 {rsha}",
                 f"declared sha256: {before_sha} -> IDENTICAL (deterministic)",
                 "declared artifact untouched by the re-run; temp file deleted"]
        return "\n".join(lines)

    # ---------------- C10: rollback / coexistence / no side effects -----
    def c10():
        expect(os.path.isfile(BASE), "base copy disappeared")
        h256 = sha256_bytes(read(BASE))
        expect(h256 == BASE_SHA256,
               f"base copy sha256 {h256} != {BASE_SHA256} (modified!)")
        lines = [f"base copy sha256 after all runs == {BASE_SHA256} (unmodified)"]
        if os.path.isfile(SIGNED_ORIG):
            dh = sha256_bytes(read(SIGNED_ORIG))
            expect(dh == BASE_SHA256,
                   f"signed original sha256 {dh} != {BASE_SHA256} (modified!)")
            lines.append(f"signed original {SIGNED_ORIG} sha256 unchanged")
        else:
            lines.append(f"WARNING: signed original {SIGNED_ORIG} absent, "
                         "could not confirm")
        expect(sha256_bytes(read(OUT)) == state["out_sha256"],
               "declared artifact changed during verification")
        lines.append(f"declared artifact sha256 still {state['out_sha256']}")
        # coexistence: another declared artifact must still be intact
        if OTHER_ARTIFACT:
            expect(OTHER_SHA256,
                   "internal: --other-artifact given without --other-sha256")
            expect(os.path.isfile(OTHER_ARTIFACT),
                   f"other declared artifact missing: {OTHER_ARTIFACT}")
            od = read(OTHER_ARTIFACT)
            osha = sha256_bytes(od)
            expect(len(od) == state["cert_off"],
                   f"other artifact size {len(od)} ({len(od):#x}) != "
                   f"{state['cert_off']:#x}")
            expect(osha == OTHER_SHA256.lower(),
                   f"other artifact sha256 {osha} != expected {OTHER_SHA256} "
                   "(it was modified!)")
            lines.append(f"other artifact {os.path.basename(OTHER_ARTIFACT)} "
                         f"sha256 {osha} unchanged (both artifacts coexist)")
        # arbitrary expected-unchanged files (e.g. x10 metadata during x5 build)
        for p, wanted in EXPECT_FILES:
            expect(os.path.isfile(p), f"expected-unchanged file missing: {p}")
            got = sha256_bytes(read(p))
            expect(got == wanted.lower(),
                   f"{os.path.basename(p)} sha256 {got} != expected {wanted} "
                   "(was modified)")
            lines.append(f"{os.path.basename(p)} sha256 {got} unchanged")
        return "\n".join(lines)

    # ---------------- ordered checks ------------------------------------
    checks = [
        ("C1", "base integrity (sha256/sha1/size)", c1, True),
        ("C2", "independent PE parse + expected patch derivation", c2, True),
        ("C3", "output PE32+ ARM64, size=cert_off, security dir (0,0), cert removed",
         c3, True),
        ("C4", "byte-exact diff vs base: only declared spans differ", c4, True),
        ("C5", "PE checksum: independent recomputation == stored", c5, True),
        ("C6", "FUN_14001d0b0 code unchanged; ldr literal site intact", c6, True),
        ("C7", "value sanity (factor exact, <2^31, both loops share limit)", c7, True),
        ("C8", "declaration file consistent with artifact", c8, True),
        ("C9", "determinism: re-run patch_p2.py -> identical sha256", c9, True),
        ("C10", "rollback/coexistence: base copy, signed original (and other "
                "artifacts/declarations) untouched", c10, True),
    ]

    for cid, title, fn, required in checks:
        ok = run_check(cid, title, fn)
        if cid == "C3" and not ok:
            # output unusable; remaining artifact checks cannot run
            state["abort_out"] = True

    # ---------------- verdict -------------------------------------------
    print("=" * 78)
    all_ok = all(r["ok"] for r in RESULTS)
    verdict = "PASS" if all_ok else "FAIL"
    print(f"VERDICT: {verdict}")
    if "out" in state:
        print(f"artifact sha256: {state.get('out_sha256', '?')}")
        print(f"artifact sha1  : {state.get('out_sha1', '?')}")
        print(f"artifact size  : {len(state['out'])} ({len(state['out']):#x})")
    else:
        print("artifact: MISSING / unreadable")
    print("=" * 78)

    summary = {
        "verdict": verdict,
        "checks": [{"id": r["id"], "ok": r["ok"], "title": r["title"],
                    "detail": r["detail"]} for r in RESULTS],
        "base_sha256": BASE_SHA256,
        "out_sha256": state.get("out_sha256"),
        "out_sha1": state.get("out_sha1"),
        "out_size": len(state["out"]) if "out" in state else None,
        "patch_rva": PATCH_RVA,
        "patch_fileoff": PATCH_FILEOFF,
        "old_dword": OLD_DWORD,
        "new_dword": NEW_DWORD,
        "factor": SPEC_FACTOR,
        "artifact": OUT,
        "declaration": PATCH_TXT,
        "other_artifact": OTHER_ARTIFACT,
        "other_artifact_sha256": OTHER_SHA256,
        "expect_files": [{"path": p, "sha256": h} for p, h in EXPECT_FILES],
        "recheck_sha256": state.get("recheck_sha"),
    }
    print("SUMMARY_JSON " + json.dumps(summary, sort_keys=True))
    if "out" not in state:
        return 2
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
