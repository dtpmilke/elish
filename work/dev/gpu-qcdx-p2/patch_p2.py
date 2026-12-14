#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
patch_p2.py - P2 diagnostic patch for qcdxkm8250-s4a.sys (unsigned build).

Task: T2 on the G3 board. Produce an UNSIGNED diagnostic variant of the
deployed, signed qcdxkm8250-s4a.sys in which the single inline timeout
literal DAT_14001d1b8 (RVA 0x1d1b8, .text, file offset 0x1b7b8) is changed
from 500000 (0x0007a120) to 5000000 (0x004c4b40), i.e. x10.

  FUN_14001d0b0 (RVA 0x1d0b0) loads this dword exactly once via a PC-relative
  literal load at RVA 0x1d0d0 (`ldr w24, #0x1d1b8`, word 0x18000758) and uses
  the same iteration limit w24 for BOTH wait loops:
    loop1: CP_RB_RPTR [GPU+0x2018] vs expected [x19,#8]; timeout log id 0x1e5e
    loop2: RBBM_STATUS [GPU+0x840], `tst w9,#0xfffffffe`; timeout log id 0x1e72
  Each iteration calls KeStallExecutionProcessor(1) through [0x14a008], so the
  literal is a loop-iteration count ~= microseconds: 500000 = ~0.5 s nominal,
  5000000 = ~5.0 s nominal [H, nominal].  NO code byte is modified; only the
  4-byte literal dword.

The Authenticode certificate overlay is removed exactly like the previous
patches (security directory zeroed, file truncated at the certificate start,
which is the end of the last raw section) and the PE CheckSum is recomputed;
the result has no signature.  The base file and the signed original are only
read, never written.

Run (from this directory):
    python patch_p2.py                      # default: x10 -> out/qcdxkm8250-s4a-p2.unsigned.sys
    python patch_p2.py --factor 5           # other multiplier of the base value
    python patch_p2.py --value 2500000      # explicit new dword value
    python patch_p2.py --out out/_recheck.unsigned.sys   # write a temp output only
                                                        # (PATCH-P2.txt / p2-record.json
                                                        # are NOT rewritten in this mode)

This script writes only below its own directory (the task workspace):
patch_p2.py, PATCH-P2.txt, out/*.  It never signs anything and touches no
device.  Deterministic: no timestamps, no environment-dependent values.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys

# ---------------------------------------------------------------------------
# constants (all values re-verified below; any mismatch is a hard failure)
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE_DIR, "qcdxkm8250-s4a.base.sys")
OUT_DIR = os.path.join(BASE_DIR, "out")
DEFAULT_OUT = os.path.join(OUT_DIR, "qcdxkm8250-s4a-p2.unsigned.sys")
PATCH_TXT = os.path.join(BASE_DIR, "PATCH-P2.txt")
RECORD_JSON = os.path.join(OUT_DIR, "p2-record.json")

EXPECTED_SHA256 = "1b88c001febcd25a6647474f60284b71635a267eaf44c915ebbff6543ee1fd35"
EXPECTED_SHA1 = "460a6adb796e9cb3cc41595af2aa985fe90e14f0"
EXPECTED_SIZE = 2907392          # 0x2c5d00
IMAGE_BASE = 0x140000000
EXPECTED_E_LFANEW = 0xF8
EXPECTED_NSEC = 10
EXPECTED_OPT_SIZE = 0xF0
EXPECTED_CKS_FILEOFF = 0x150
EXPECTED_SEC_DIR_FILEOFF = 0x1A0
EXPECTED_TEXT_VA = 0x2000
EXPECTED_TEXT_RAW = 0x600
EXPECTED_TEXT_RAW_SIZE = 0x147E00

FUNC_RVA = 0x1D0B0
FUNC_SIZE = 264                  # 0x108 bytes, 66 AArch64 instructions, ends with `ret`
FUNC_END_RVA = FUNC_RVA + FUNC_SIZE  # 0x1d1b8 == DAT_RVA (literal follows the ret)
FUNC_CODE_SHA256 = "3c1d90525347686d14b9a61c63d614f56a9384f12628e7556ea11301a03acb70"
FUNC_CODE_HEX = (
    "f353bca9f55b01a9f76302a9f91b00f9fd7bbea9fd030091f40300aa936649f9"
    "58070018930300b4760a40b915008052970240f9790900b0e81a60b9680600b9"
    "690640b93f01166b60020054280740f92000805200013fd6b5060011bf02186b"
    "c3feff54880240f9084148b9e81300b9e11340b9665680524556805224568052"
    "03568052e2558052c0cb8352f9cdff9717000014940240f913008052750900b0"
    "884248b920008052e81300b9e91340b93f791f72e0010054a80640f900013fd6"
    "730600117f02186bc3feff54e11340b906578052e5568052c4568052a3568052"
    "8256805240ce8352e2cdff9700008052fd7bc2a8f91b40f9f76342a9f55b41a9"
    "f353c4a8c0035fd6"
)

DAT_RVA = 0x1D1B8
DAT_OLD = 0x0007A120             # 500000
DAT_OLD_BYTES = b"\x20\xa1\x07\x00"
DAT_FILEOFF = 0x1B7B8            # expected mapping result (cross-check only)
DAT_NEXT_DWORD = 0x00000000      # padding right after the literal (established fact)
DEFAULT_FACTOR = 10
EXPECTED_XREF_RVA = 0x1D0D0      # `ldr w24, #0x1d1b8`
EXPECTED_XREF_WORD = 0x18000758

# Words inside FUN_14001d0b0 that prove the loop structure on the SOURCE file.
EXPECTED_FUNC_WORDS = {
    0x1D0D0: 0x18000758,   # ldr   w24, #0x1d1b8        <- the one and only literal load
    0x1D0E8: 0xB9601AE8,   # ldr   w8, [x23, #0x2018]   <- loop1: CP_RB_RPTR
    0x1D108: 0x110006B5,   # add   w21, w21, #1         <- loop1 iteration counter
    0x1D10C: 0x6B1802BF,   # cmp   w21, w24             <- loop1 unsigned compare
    0x1D110: 0x54FFFEC3,   # b.lo  #0x1d0e8             <- loop1 back edge
    0x1D138: 0x5283CBC0,   # mov   w0, #0x1e5e           <- loop1 timeout log id
    0x1D150: 0xB9484288,   # ldr   w8, [x20, #0x840]    <- loop2: RBBM_STATUS
    0x1D160: 0x721F793F,   # tst   w9, #0xfffffffe      <- loop2 ready test bits 1..31
    0x1D170: 0x11000673,   # add   w19, w19, #1         <- loop2 iteration counter
    0x1D174: 0x6B18027F,   # cmp   w19, w24             <- loop2 unsigned compare
    0x1D178: 0x54FFFEC3,   # b.lo  #0x1d150             <- loop2 back edge
    0x1D194: 0x5283CE40,   # mov   w0, #0x1e72           <- loop2 timeout log id
    0x1D1B4: 0xD65F03C0,   # ret                        <- last instruction before literal
}
LOOP1_LOG_ID = 0x1E5E
LOOP2_LOG_ID = 0x1E72
LOOP_LOG_ID_RVAS = {0x1D138: LOOP1_LOG_ID, 0x1D194: LOOP2_LOG_ID}

CERT_OFF_EXPECTED = 0x2C5400     # == end of last raw section (.reloc)
CERT_SIZE_EXPECTED = 0x900       # 2304
MAX_SAFE_VALUE = 0x7FFFFFFF      # loop counter is compared unsigned; keep < 2^31


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
class Fail(Exception):
    pass


def check(cond, msg):
    if not cond:
        raise Fail(msg)


def u16(d, o):
    return struct.unpack_from("<H", d, o)[0]


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def u64(d, o):
    return struct.unpack_from("<Q", d, o)[0]


def hx(b):
    return " ".join(f"{x:02x}" for x in b)


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def sha1(b):
    return hashlib.sha1(b).hexdigest()


# ---------------------------------------------------------------------------
# PE parsing (self-contained, struct only; pefile used only for CheckSum)
# ---------------------------------------------------------------------------
class PE:
    def __init__(self, data, label="<memory>"):
        self.data = bytes(data)
        self.label = label
        check(len(self.data) >= 0x40, f"{label}: file too short")
        check(self.data[:2] == b"MZ", f"{label}: no MZ signature")
        self.e_lfanew = u32(self.data, 0x3C)
        check(self.data[self.e_lfanew:self.e_lfanew + 4] == b"PE\0\0",
              f"{label}: no PE signature at {self.e_lfanew:#x}")
        coff = self.e_lfanew + 4
        self.machine = u16(self.data, coff)
        self.nsec = u16(self.data, coff + 2)
        self.opt_size = u16(self.data, coff + 16)
        self.opt = coff + 20
        self.magic = u16(self.data, self.opt)
        check(self.machine == 0xAA64,
              f"{label}: machine {self.machine:#x} != ARM64 0xaa64")
        check(self.magic == 0x20B, f"{label}: magic {self.magic:#x} != PE32+ 0x20b")
        self.image_base = u64(self.data, self.opt + 24)
        check(self.image_base == IMAGE_BASE,
              f"{label}: ImageBase {self.image_base:#x} != {IMAGE_BASE:#x}")
        self.entry = u32(self.data, self.opt + 16)
        self.size_image = u32(self.data, self.opt + 56)
        self.size_headers = u32(self.data, self.opt + 60)
        self.cks_off = self.opt + 64
        self.cks = u32(self.data, self.cks_off)
        self.ndirs = u32(self.data, self.opt + 108)
        check(self.ndirs >= 6, f"{label}: too few data directories ({self.ndirs})")
        self.sec_dir_off = self.opt + 112 + 4 * 8      # DataDirectory[4] = security
        self.sec_off, self.sec_size = struct.unpack_from(
            "<II", self.data, self.sec_dir_off)
        self.secs = []
        so = self.opt + self.opt_size
        for k in range(self.nsec):
            o = so + 40 * k
            name = self.data[o:o + 8].rstrip(b"\0").decode("latin1")
            vs = u32(self.data, o + 8)
            va = u32(self.data, o + 12)
            rs = u32(self.data, o + 16)
            ro = u32(self.data, o + 20)
            self.secs.append(dict(name=name, vs=vs, va=va, rs=rs, ro=ro))

    def sec_named(self, name):
        for s in self.secs:
            if s["name"] == name:
                return s
        return None

    def rva2off(self, rva, n=1):
        """Map an RVA to a file offset via the section table (no hardcoding)."""
        for s in self.secs:
            if s["va"] <= rva and (rva - s["va"]) + n <= s["rs"]:
                check(rva - s["va"] < max(s["vs"], n) or n <= s["rs"],
                      f"RVA {rva:#x} outside raw data of section {s['name']}")
                return s["ro"] + (rva - s["va"])
        return None

    def checksum(self, data=None):
        """Standard PE image checksum (independent implementation)."""
        d = bytearray(self.data if data is None else data)
        orig_len = len(d)
        check(len(d) >= self.cks_off + 4, "checksum: file too short")
        struct.pack_into("<I", d, self.cks_off, 0)
        if len(d) % 2:
            d += b"\0"
        s = 0
        for i in range(0, len(d), 2):
            s += d[i] | (d[i + 1] << 8)
            s = (s & 0xFFFF) + (s >> 16)
        s = (s & 0xFFFF) + (s >> 16)
        return (s + orig_len) & 0xFFFFFFFF


# ---------------------------------------------------------------------------
# AArch64 helpers for the reference scan (no capstone needed for hard checks)
# ---------------------------------------------------------------------------
def decode_literal_load(w):
    """Return (opc, v, rt, simm19) for load-literal encodings, else None."""
    if (w & 0x3B000000) != 0x18000000:   # opc(31:30) 011(V)(00) => load literal
        return None
    opc = (w >> 30) & 0x3
    v = (w >> 26) & 0x1
    rt = w & 0x1F
    imm19 = (w >> 5) & 0x7FFFF
    if imm19 & (1 << 18):
        imm19 -= 1 << 19
    return opc, v, rt, imm19


def scan_literal_xrefs(pe, target_rva, mask):
    """Every load-literal instruction in every raw section whose target is
    target_rva (mask is applied to the source word)."""
    hits = []
    for s in pe.secs:
        if s["rs"] == 0:
            continue
        off = s["ro"]
        end = s["ro"] + s["rs"]
        for fo in range(off, end - 3, 4):
            w = u32(pe.data, fo)
            d = decode_literal_load(w)
            if not d:
                continue
            rva = s["va"] + (fo - s["ro"])
            if rva + d[3] * 4 == target_rva:
                hits.append(dict(rva=rva, word=w, opc=d[0], v=d[1], rt=d[2],
                                 section=s["name"], source="%08x" % w))
    return hits


def decode_adrp(w, pc_rva):
    if (w & 0x9F00001F) != 0x90000000:
        return None
    rd = w & 0x1F
    imm = (((w >> 5) & 0x7FFFF) << 2) | ((w >> 29) & 0x3)
    if imm & (1 << 20):
        imm -= 1 << 21
    return rd, (pc_rva & ~0xFFF) + (imm << 12)


def decode_add_imm(w):
    if (w & 0x7F000000) != 0x11000000:
        return None
    return w & 0x1F, (w >> 5) & 0x1F, (w >> 10) & 0xFFF, (w >> 22) & 0x3


def scan_adrp_add_refs(pe, target_rva):
    """Find ADRP+ADD pairs that construct target_rva (expect: none)."""
    hits = []
    for s in pe.secs:
        if s["rs"] == 0:
            continue
        end_rva = s["va"] + min(s["vs"] or s["rs"], s["rs"])
        for rva in range(s["va"], max(s["va"], end_rva - 16), 4):
            fo = s["ro"] + (rva - s["va"])
            a = decode_adrp(u32(pe.data, fo), rva)
            if not a:
                continue
            rd, page = a
            for j in range(1, 5):
                if rva + 4 * j + 4 > end_rva:
                    break
                ad = decode_add_imm(u32(pe.data, fo + 4 * j))
                if ad and ad[0] == rd and ad[1] == rd and ad[2] == target_rva - page:
                    hits.append(dict(rva=rva, add_rva=rva + 4 * j,
                                     page=page, imm=ad[2]))
    return hits


# ---------------------------------------------------------------------------
# argument parsing
# ---------------------------------------------------------------------------
def parse_args(argv):
    ap = argparse.ArgumentParser(
        description="P2 diagnostic patch: qcdxkm8250-s4a timeout literal "
                    "DAT_14001d1b8 (unsigned build)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--factor", type=int, default=None,
                   help=f"new value = old * FACTOR (default {DEFAULT_FACTOR})")
    g.add_argument("--value", type=int, default=None,
                   help="explicit new dword value (decimal or 0x...)")
    ap.add_argument("--out", default=DEFAULT_OUT,
                    help="output file (default: out/qcdxkm8250-s4a-p2.unsigned.sys); "
                         "a non-default path is treated as a temporary check build "
                         "and PATCH-P2.txt is not rewritten")
    return ap.parse_args(argv)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main(argv=None):
    args = parse_args(argv)
    if args.value is not None:
        new_val = args.value
        factor_txt = "explicit --value %d" % new_val
    else:
        factor = DEFAULT_FACTOR if args.factor is None else args.factor
        new_val = DAT_OLD * factor
        factor_txt = "x%d" % factor
    check(factor_txt, "internal")
    check(new_val != DAT_OLD, f"new value {new_val} equals old {DAT_OLD}; nothing to do")
    check(0 < new_val <= MAX_SAFE_VALUE,
          f"new value {new_val} outside safe range 1..{MAX_SAFE_VALUE} "
          f"(unsigned loop compare; keep < 2^31)")
    if args.factor is not None:
        check(args.factor > 0, f"--factor must be positive, got {args.factor}")
        check(args.factor != 1, "--factor 1 would not change the value")

    # -- output path must stay inside the task workspace --------------------
    out_path = args.out
    if not os.path.isabs(out_path):
        out_path = os.path.normpath(os.path.join(BASE_DIR, out_path))
    out_path = os.path.abspath(out_path)
    try:
        real_base = os.path.realpath(BASE_DIR)
        real_out = os.path.realpath(out_path)
        check(os.path.commonpath([real_base, real_out]) == real_base,
              f"refusing to write outside the workspace: {out_path}")
        check(real_out != os.path.realpath(SRC), "refusing to overwrite the base file")
    except ValueError:
        raise Fail(f"refusing to write outside the workspace: {out_path}")
    is_declared_run = (os.path.normcase(out_path) == os.path.normcase(DEFAULT_OUT))

    print("=" * 78)
    print("P2 patch: qcdxkm8250-s4a.sys -> qcdxkm8250-s4a-p2.unsigned.sys (unsigned)")
    print("=" * 78)

    # ---------------- [1] source identity ----------------
    print("\n[1] source identity / integrity")
    check(os.path.isfile(SRC), f"source not found: {SRC}")
    src = open(SRC, "rb").read()
    src_sha256 = sha256(src)
    src_sha1 = sha1(src)
    print(f"    file   : {SRC}")
    print(f"    size   : {len(src)} ({len(src):#x})")
    print(f"    sha256 : {src_sha256}")
    print(f"    sha1   : {src_sha1}")
    check(len(src) == EXPECTED_SIZE,
          f"source size {len(src)} != expected {EXPECTED_SIZE}")
    check(src_sha256 == EXPECTED_SHA256,
          f"source sha256 {src_sha256} != expected {EXPECTED_SHA256}")
    check(src_sha1 == EXPECTED_SHA1,
          f"source sha1 {src_sha1} != expected {EXPECTED_SHA1}")
    print("    PASS: base sha256/sha1/size match the declared signed s4a copy")

    # ---------------- [2] PE / section layout ----------------
    print("\n[2] PE32+ ARM64 layout")
    pe = PE(src, "source")
    check(pe.e_lfanew == EXPECTED_E_LFANEW,
          f"e_lfanew {pe.e_lfanew:#x} != {EXPECTED_E_LFANEW:#x}")
    check(pe.nsec == EXPECTED_NSEC, f"NumberOfSections {pe.nsec} != {EXPECTED_NSEC}")
    check(pe.opt_size == EXPECTED_OPT_SIZE,
          f"SizeOfOptionalHeader {pe.opt_size:#x} != {EXPECTED_OPT_SIZE:#x}")
    check(pe.cks_off == EXPECTED_CKS_FILEOFF,
          f"CheckSum field file offset {pe.cks_off:#x} != {EXPECTED_CKS_FILEOFF:#x}")
    check(pe.sec_dir_off == EXPECTED_SEC_DIR_FILEOFF,
          f"security dir file offset {pe.sec_dir_off:#x} != {EXPECTED_SEC_DIR_FILEOFF:#x}")
    check(pe.image_base == IMAGE_BASE,
          f"ImageBase {pe.image_base:#x} != {IMAGE_BASE:#x}")
    txt = pe.sec_named(".text")
    check(txt is not None, "no .text section")
    check((txt["va"], txt["ro"], txt["rs"]) ==
          (EXPECTED_TEXT_VA, EXPECTED_TEXT_RAW, EXPECTED_TEXT_RAW_SIZE),
          f".text layout {(txt['va'], txt['ro'], txt['rs'])} != expected "
          f"{(EXPECTED_TEXT_VA, EXPECTED_TEXT_RAW, EXPECTED_TEXT_RAW_SIZE)}")
    print(f"    machine ARM64 (0xaa64), PE32+ (0x20b), ImageBase 0x{pe.image_base:x}, "
          f"{pe.nsec} sections")
    print(f"    CheckSum field @ file 0x{pe.cks_off:x}, "
          f"security dir @ file 0x{pe.sec_dir_off:x}")
    print(f"    .text: RVA 0x{txt['va']:x} raw 0x{txt['ro']:x} size 0x{txt['rs']:x}")

    # ---------------- [3] FUN_14001d0b0 verification (source only) ----------------
    print("\n[3] FUN_14001d0b0 verification on SOURCE (must be untouched)")
    func_off = pe.rva2off(FUNC_RVA, FUNC_SIZE)
    check(func_off is not None, f"RVA {FUNC_RVA:#x} not in a raw section")
    code = src[func_off:func_off + FUNC_SIZE]
    check(len(code) == FUNC_SIZE, "short function read")
    code_sha = sha256(code)
    print(f"    RVA 0x{FUNC_RVA:x}..0x{FUNC_END_RVA:x} (file 0x{func_off:x}.."
          f"0x{func_off + FUNC_SIZE:x}), {FUNC_SIZE} bytes")
    print(f"    code sha256: {code_sha}")
    check(code_sha == FUNC_CODE_SHA256,
          f"function code sha256 {code_sha} != expected {FUNC_CODE_SHA256}")
    check(code.hex() == FUNC_CODE_HEX,
          "function code bytes do not match the exact expected 264-byte image")
    print("    PASS: exact 264-byte function code matches")
    for rva, word in sorted(EXPECTED_FUNC_WORDS.items()):
        got = u32(src, pe.rva2off(rva, 4))
        check(got == word,
              f"word at RVA {rva:#x} is {got:#010x}, expected {word:#010x}")
    print(f"    PASS: key words (ldr w24 literal, loop1 RPTR, tst 0xfffffffe, "
          f"log ids 0x{LOOP1_LOG_ID:x}/0x{LOOP2_LOG_ID:x}, back edges, ret)")
    w1 = u32(src, pe.rva2off(0x1D10C, 4))   # cmp w21, w24
    w2 = u32(src, pe.rva2off(0x1D174, 4))   # cmp w19, w24
    check((w1 >> 16) & 0x1F == 24 and (w2 >> 16) & 0x1F == 24,
          "loop compare/counter structure sanity failed (Rm must be w24)")
    # both loops consume the same w24 loaded once at 0x1d0d0
    check(u32(src, pe.rva2off(0x1D10C, 4)) == 0x6B1802BF and
          u32(src, pe.rva2off(0x1D174, 4)) == 0x6B18027F,
          "both loops must compare against w24 (limit from the patched literal)")
    print("    PASS: both loops (0x1d0e8 log 0x1e5e / 0x1d150 log 0x1e72) use w24")

    # ---------------- [4] literal location, xref uniqueness, old value ----------------
    print("\n[4] DAT_14001d1b8 location / references / current value")
    dat_off = pe.rva2off(DAT_RVA, 4)
    check(dat_off is not None, f"RVA {DAT_RVA:#x} not in a raw section")
    check(txt["va"] <= DAT_RVA < txt["va"] + txt["rs"],
          f"RVA {DAT_RVA:#x} is not inside .text")
    check(FUNC_END_RVA == DAT_RVA,
          f"literal RVA {DAT_RVA:#x} does not immediately follow the function "
          f"end {FUNC_END_RVA:#x}")
    print(f"    RVA 0x{DAT_RVA:x} (VA 0x{IMAGE_BASE + DAT_RVA:x}) -> file offset "
          f"0x{dat_off:x} (expected 0x{DAT_FILEOFF:x})")
    check(dat_off == DAT_FILEOFF,
          f"mapped file offset 0x{dat_off:x} != established 0x{DAT_FILEOFF:x}")
    old_dword = u32(src, dat_off)
    old_bytes = src[dat_off:dat_off + 4]
    print(f"    dword: 0x{old_dword:08x} ({old_dword})  bytes: {hx(old_bytes)}")
    check(old_dword == DAT_OLD,
          f"literal value 0x{old_dword:x} != expected 0x{DAT_OLD:x}")
    check(old_bytes == DAT_OLD_BYTES,
          f"literal bytes {old_bytes.hex()} != {DAT_OLD_BYTES.hex()}")
    check(u32(src, dat_off + 4) == DAT_NEXT_DWORD,
          "unexpected non-zero dword after the literal")
    xrefs = scan_literal_xrefs(pe, DAT_RVA, None)
    print(f"    load-literal xrefs to RVA 0x{DAT_RVA:x}: {len(xrefs)}")
    for h in xrefs:
        print(f"      RVA 0x{h['rva']:x} word 0x{h['word']:08x} "
              f"(opc={h['opc']}, V={h['v']}, Rt=w{h['rt']}) in {h['section']}")
    check(len(xrefs) == 1 and xrefs[0]["rva"] == EXPECTED_XREF_RVA and
          xrefs[0]["word"] == EXPECTED_XREF_WORD,
          f"expected exactly one LDR-literal xref at 0x{EXPECTED_XREF_RVA:x} "
          f"(word 0x{EXPECTED_XREF_WORD:08x}); got {xrefs}")
    print(f"    PASS: exactly one literal load: ldr w24, #0x{DAT_RVA:x} @ "
          f"RVA 0x{EXPECTED_XREF_RVA:x}")
    adrps = scan_adrp_add_refs(pe, DAT_RVA)
    print(f"    ADRP+ADD references to RVA 0x{DAT_RVA:x}: {len(adrps)} (expected 0)")
    check(not adrps, f"unexpected ADRP+ADD references: {adrps}")
    print("    PASS: the literal is referenced only by that single LDR")

    # ---------------- [5] apply the single 4-byte literal patch ----------------
    print("\n[5] apply patch (4-byte literal only; NO code bytes touched)")
    new_bytes = struct.pack("<I", new_val)
    print(f"    RVA 0x{DAT_RVA:x} (file 0x{dat_off:x}): "
          f"{hx(old_bytes)} -> {hx(new_bytes)}  "
          f"(0x{old_dword:x} -> 0x{new_val:x}, {factor_txt})")
    if args.value is not None:
        nominal_old_ms = DAT_OLD / 1000.0
        nominal_new_ms = new_val / 1000.0
    else:
        nominal_old_ms = DAT_OLD / 1000.0
        nominal_new_ms = (DAT_OLD * (args.factor or DEFAULT_FACTOR)) / 1000.0
    print(f"    nominal loop time ~ {nominal_old_ms:g} ms -> {nominal_new_ms:g} ms "
          f"[H, assuming 1 us per KeStallExecutionProcessor(1)]")
    out = bytearray(src)
    out[dat_off:dat_off + 4] = new_bytes

    # ---------------- [6] strip Authenticode certificate ----------------
    print("\n[6] strip Authenticode certificate")
    last_end = max(s["ro"] + s["rs"] for s in pe.secs)
    print(f"    security dir: cert file offset 0x{pe.sec_off:x}, size 0x{pe.sec_size:x}, "
          f"end 0x{pe.sec_off + pe.sec_size:x}; file 0x{len(src):x}")
    check(pe.sec_off != 0 and pe.sec_size != 0,
          "source has no Authenticode certificate (security directory is empty)")
    check(pe.sec_off == CERT_OFF_EXPECTED,
          f"certificate starts at 0x{pe.sec_off:x}, expected 0x{CERT_OFF_EXPECTED:x}")
    check(pe.sec_size == CERT_SIZE_EXPECTED,
          f"certificate size 0x{pe.sec_size:x}, expected 0x{CERT_SIZE_EXPECTED:x}")
    check(pe.sec_off == last_end,
          f"certificate start 0x{pe.sec_off:x} != last raw section end 0x{last_end:x}")
    check(pe.sec_off + pe.sec_size == len(src),
          "certificate is not the last thing in the file; refusing to truncate blindly")
    old_sec_dir = src[pe.sec_dir_off:pe.sec_dir_off + 8]
    out[pe.sec_dir_off:pe.sec_dir_off + 8] = b"\0" * 8
    new_len = pe.sec_off
    out = out[:new_len]
    print(f"    security dir 0x{pe.sec_dir_off:x}: {hx(old_sec_dir)} -> "
          f"{'00 ' * 8}".rstrip())
    print(f"    certificate bytes 0x{pe.sec_off:x}..0x{pe.sec_off + pe.sec_size:x} "
          f"({pe.sec_size} bytes) removed; output truncated to 0x{new_len:x} ({new_len})")
    check(len(out) == CERT_OFF_EXPECTED,
          f"output size {len(out)} != 0x{CERT_OFF_EXPECTED:x}")
    check(len(out) <= pe.sec_off, "output larger than certificate start")

    # ---------------- [7] PE CheckSum (pefile) ----------------
    print("\n[7] PE CheckSum")
    import pefile  # local import: only needed here
    old_cks = pe.cks
    ope = pefile.PE(data=bytes(out), fast_load=True)
    new_cks = ope.generate_checksum()
    ope.OPTIONAL_HEADER.CheckSum = new_cks
    buf = ope.write()
    check(isinstance(buf, (bytes, bytearray)), "pefile.write() returned no data")
    buf = bytes(buf)
    check(len(buf) == len(out),
          f"pefile.write() length {len(buf)} != {len(out)}")
    # pefile may only rewrite the CheckSum field; anything else is a bug/refusal.
    pdiff = [i for i in range(len(out)) if out[i] != buf[i]]
    check(all(pe.cks_off <= i < pe.cks_off + 4 for i in pdiff),
          "pefile.write() changed bytes outside the CheckSum field: "
          + ", ".join(f"0x{i:x}" for i in pdiff[:20]))
    out = bytearray(buf)
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(out)
    print(f"    CheckSum field @ file 0x{pe.cks_off:x}: 0x{old_cks:08x} -> 0x{new_cks:08x}")
    own_cks = PE(out, "output").checksum()
    check(own_cks == new_cks,
          f"independent checksum {own_cks:#x} != pefile checksum {new_cks:#x}")
    print(f"    PASS: independent recomputation 0x{own_cks:08x} == pefile checksum")

    # ---------------- [8] self-check the written artifact ----------------
    print("\n[8] self-check: output vs base, byte-exact")
    written = open(out_path, "rb").read()
    check(written == bytes(out), "written file differs from the built buffer")
    wpe = PE(written, "output")
    check(wpe.machine == 0xAA64 and wpe.magic == 0x20B,
          "output is not PE32+ ARM64")
    check(len(written) == CERT_OFF_EXPECTED,
          f"output size {len(written)} != 0x{CERT_OFF_EXPECTED:x}")
    check(written[wpe.cks_off:wpe.cks_off + 4] == struct.pack("<I", new_cks),
          "output stores a different checksum")
    check(written[wpe.sec_dir_off:wpe.sec_dir_off + 8] == b"\0" * 8,
          "output security directory is not zero")
    check(wpe.sec_off == 0 and wpe.sec_size == 0,
          f"output security dir not (0,0): {(wpe.sec_off, wpe.sec_size)}")
    check(len(written) <= 0x2C5400, "certificate bytes still present")
    # only declared bytes may differ, and only over [0, cert_off)
    allowed = {}
    for k in range(4):
        allowed[dat_off + k] = ("literal", old_bytes[k], new_bytes[k])
    for k in range(4):
        allowed[pe.cks_off + k] = ("checksum", src[pe.cks_off + k], written[pe.cks_off + k])
    for k in range(8):
        allowed[pe.sec_dir_off + k] = ("security-dir", src[pe.sec_dir_off + k], 0)
    unexpected = []
    diff_offsets = []
    for i in range(len(written)):
        if src[i] != written[i]:
            diff_offsets.append(i)
            if i not in allowed or allowed[i][1] != src[i] or allowed[i][2] != written[i]:
                unexpected.append(i)
    check(not unexpected,
          "unexpected differing bytes at file offsets: "
          + ", ".join(f"0x{o:x}" for o in unexpected[:40]))
    check(diff_offsets, "output is byte-identical to base (patch did not apply)")
    for i in range(dat_off, dat_off + 4):
        check(written[i] == new_bytes[i - dat_off], "literal not written")
    print(f"    total differing bytes vs base: {len(diff_offsets)}")
    for i in diff_offsets:
        print(f"      0x{i:07x}: {src[i]:02x} -> {written[i]:02x}"
              + (f"  ({allowed[i][0]})" if i in allowed else "  (UNEXPECTED)"))
    print(f"    PASS: differences limited to the 4-byte literal, the 4-byte PE "
          f"checksum and the zeroed 8-byte security directory")
    # function code must still be byte-identical
    wfunc = written[wpe.rva2off(FUNC_RVA, FUNC_SIZE):][:FUNC_SIZE]
    check(wfunc == code, "function code changed in the output")
    check(written[wpe.rva2off(EXPECTED_XREF_RVA, 4):
                  wpe.rva2off(EXPECTED_XREF_RVA, 4) + 4] ==
          src[pe.rva2off(EXPECTED_XREF_RVA, 4):pe.rva2off(EXPECTED_XREF_RVA, 4) + 4],
          "LDR-literal instruction changed in the output")
    print("    PASS: FUN_14001d0b0 code + ldr w24 instruction byte-identical to base")
    # new literal value at mapped output offset
    check(u32(written, wpe.rva2off(DAT_RVA, 4)) == new_val,
          "output literal value mismatch")
    # source untouched
    check(sha256(open(SRC, "rb").read()) == EXPECTED_SHA256,
          "base file changed during the run")
    print("    PASS: base file still unchanged after the run")

    # ---------------- [9] report ----------------
    print("\n[9] patch record")
    out_sha256 = sha256(written)
    out_sha1 = sha1(written)
    rel_out = os.path.relpath(out_path, BASE_DIR).replace("\\", "/")
    print(f"    output      : {out_path}")
    print(f"    size        : {len(written)} ({len(written):#x})")
    print(f"    sha256      : {out_sha256}")
    print(f"    sha1        : {out_sha1}")
    if args.value is not None:
        print(f"    patch       : RVA 0x{DAT_RVA:x} / file 0x{dat_off:x} "
              f"{old_bytes.hex()} -> {new_bytes.hex()} (explicit value)")
    else:
        print(f"    patch       : RVA 0x{DAT_RVA:x} / file 0x{dat_off:x} "
              f"{old_bytes.hex()} -> {new_bytes.hex()} (x{new_val / DAT_OLD:g})")
    print(f"    PE checksum : 0x{old_cks:08x} -> 0x{new_cks:08x} @ file 0x{pe.cks_off:x}")
    print(f"    cert removed: 0x{pe.sec_off:x}..0x{pe.sec_off + pe.sec_size:x} "
          f"({pe.sec_size} bytes)")
    print(f"    code patched: NONE (FUN_14001d0b0 264-byte code intact; only the "
          f"inline literal changed)")

    record = dict(
        tool="patch_p2.py",
        task="T2",
        base_file="qcdxkm8250-s4a.base.sys",
        base_sha256=src_sha256,
        base_sha1=src_sha1,
        base_size=len(src),
        output_file=rel_out,
        output_path=out_path,
        output_sha256=out_sha256,
        output_sha1=out_sha1,
        output_size=len(written),
        patch=dict(
            data_symbol="DAT_14001d1b8",
            rva=DAT_RVA,
            file_offset=dat_off,
            old_u32=old_dword,
            new_u32=new_val,
            old_bytes=old_bytes.hex(),
            new_bytes=new_bytes.hex(),
            factor=(new_val / DAT_OLD),
            factor_arg=(args.factor if args.factor is not None else
                        (DEFAULT_FACTOR if args.value is None else None)),
            nominal_old_ms=nominal_old_ms,
            nominal_new_ms=nominal_new_ms,
            xref_count=1,
            xref_rva=EXPECTED_XREF_RVA,
            xref_word="0x%08x" % EXPECTED_XREF_WORD,
            loop1_log_id=LOOP1_LOG_ID,
            loop2_log_id=LOOP2_LOG_ID,
        ),
        pe_checksum=dict(old="0x%08x" % old_cks, new="0x%08x" % new_cks,
                         file_offset=pe.cks_off),
        security_directory=dict(file_offset=pe.sec_dir_off,
                                old="0x%016x" % struct.unpack_from("<Q", old_sec_dir, 0)[0],
                                new="0x0000000000000000"),
        cert_stripped=dict(file_offset=pe.sec_off, size=pe.sec_size,
                           end=pe.sec_off + pe.sec_size),
        function=dict(rva=FUNC_RVA, size=FUNC_SIZE, sha256=FUNC_CODE_SHA256,
                      code_patched=False),
        diff_vs_base=dict(offsets=[int(i) for i in diff_offsets],
                          count=len(diff_offsets),
                          allowed_only=True),
        self_check="PASS",
        rollback=("restore the previously signed s4a "
                  "C:/elish-pc/work/dev/signed/qcdxkm8250-s4a.sys "
                  "(sha256 %s); this artifact is unsigned and NOT installed"
                  % EXPECTED_SHA256),
    )
    json_line = json.dumps(record, sort_keys=True)
    print(f"\nPATCH_JSON: {json_line}")

    if is_declared_run:
        txt = build_patch_txt(record, src_sha256, src_sha1, out_sha256, out_sha1,
                              old_bytes, new_bytes, old_cks, new_cks, pe,
                              dat_off, lower=LOOP1_LOG_ID, lower2=LOOP2_LOG_ID)
        with open(PATCH_TXT, "w", encoding="utf-8", newline="\n") as f:
            f.write(txt)
        os.makedirs(OUT_DIR, exist_ok=True)
        with open(RECORD_JSON, "w", encoding="utf-8", newline="\n") as f:
            json.dump(record, f, indent=2, sort_keys=True)
            f.write("\n")
        print(f"\nrecord written: {PATCH_TXT}")
        print(f"record written: {RECORD_JSON}")
    else:
        print("\ncustom --out: PATCH-P2.txt / p2-record.json are NOT rewritten "
              "(declared artifact kept intact)")
    print("\nOK")
    return 0


def build_patch_txt(record, src_sha256, src_sha1, out_sha256, out_sha1,
                    old_bytes, new_bytes, old_cks, new_cks, pe, dat_off,
                    lower, lower2):
    p = record["patch"]
    rel_out = record["output_file"]
    return f"""PATCH-P2 - qcdxkm8250-s4a diagnostic timeout patch (UNSIGNED)
generated by patch_p2.py (deterministic; no timestamp)

BASE (signed deployed s4a, read-only source)
  file        : qcdxkm8250-s4a.base.sys
  size        : {record['base_size']} (0x{record['base_size']:x})
  sha256      : {src_sha256}
  sha1        : {src_sha1}

OUTPUT (unsigned, certificate removed)
  file        : {rel_out}
  size        : {record['output_size']} (0x{record['output_size']:x})
  sha256      : {out_sha256}
  sha1        : {out_sha1}

PATCH (exactly one 4-byte dword; NO code bytes modified)
  data        : DAT_14001d1b8  (inline literal in .text, not .data)
  RVA         : 0x{record['patch']['rva']:x}
  file offset : 0x{dat_off:x}
  old bytes   : {hx(old_bytes)}   (0x{record['patch']['old_u32']:08x} = {record['patch']['old_u32']})
  new bytes   : {hx(new_bytes)}   (0x{record['patch']['new_u32']:08x} = {record['patch']['new_u32']})
  factor      : x{record['patch']['factor']:g}  ({record['patch']['factor_arg']})
  nominal     : ~{p['nominal_old_ms']:g} ms -> ~{p['nominal_new_ms']:g} ms  [H]
  semantics   : loop-iteration limit N; each iteration calls
                KeStallExecutionProcessor(1), so nominal ~N microseconds
  xref        : exactly 1 load-literal: `ldr w24, #0x1d1b8` at RVA 0x{p['xref_rva']:x}
                (word 0x18000758)
  loops       : loop1 CP_RB_RPTR [GPU+0x2018] + log id 0x{lower:x} (RVA 0x1d138)
                loop2 RBBM_STATUS [GPU+0x840] + tst 0xfffffffe + log id 0x{lower2:x}
                (RVA 0x1d194); BOTH compare the counter against the SAME w24
  scope       : BOTH wait loops of FUN_14001d0b0 (RVA 0x1d0b0) now use the x10
                limit; FUN_14001d0b0 code (264 bytes) is byte-identical to base
  function sha256 (base, and in output): 0x{FUNC_CODE_SHA256}

CERTIFICATE STRIPPING
  Authenticode cert file range : 0x{pe.sec_off:x}..0x{pe.sec_off + pe.sec_size:x} ({pe.sec_size} bytes) REMOVED
  security directory           : file 0x{pe.sec_dir_off:x} zeroed (0,0)
  output truncated at          : 0x{pe.sec_off:x} (end of last raw section)
  result                       : unsigned image (no Authenticode signature)

PE CHECKSUM
  field file offset : 0x{pe.cks_off:x}
  old -> new        : 0x{old_cks:08x} -> 0x{new_cks:08x}

SELF-CHECK
  PASS - output is PE32+ ARM64; size 0x{record['output_size']:x}; security dir (0,0);
  PE checksum validates (independent recomputation == pefile == stored);
  byte-exact diff vs base is only: 4-byte literal + 4-byte PE checksum +
  8-byte zeroed security directory ({record['diff_vs_base']['count']} differing bytes total);
  function code and the ldr w24 instruction are unchanged.

ROLLBACK
  This artifact is NOT installed and NOT signed. To roll back, keep using the
  previously signed s4a: C:/elish-pc/work/dev/signed/qcdxkm8250-s4a.sys
  (sha256 {EXPECTED_SHA256}).

json: {json.dumps(record, sort_keys=True)}
"""


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as e:
        print(f"\nFAIL: {e}", file=sys.stderr)
        sys.exit(1)
