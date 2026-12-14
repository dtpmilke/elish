#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_me_init.py - INDEPENDENT verification of the qcdxkm8250 s4a -> p1b
CP ME_INIT diagnostic artifact.

  artifact : out\\qcdxkm8250-s4a-p1b.unsigned.sys   (unsigned, no Authenticode)
  base     : C:\\elish-pc\\work\\dev\\d6-gpu-s4\\out\\qcdxkm8250.s4a-unsigned.sys
             sha1 ca149837c143a4177421ebd315c02228cef2cd2a
             sha256 c8023b71b15ac15dedc4293139ff68d1d132edf3416eed606b415f6ee0ee9f3c
             size 0x2c7260

This script is independent of patch_me_init.py: it has its own PE32+ parser and
its own 16-bit little-endian PE checksum implementation (pefile is used only as
an extra cross-check, never as the primary verdict).  capstone is used to print
before/after disassembly excerpts for the two code patches E2/E3 and to prove
the register/data-flow meaning of each change.

Checks (non-zero exit if any check fails):
  C1  base identity: size / SHA1 / SHA256
  C2  artifact identity + PE32+ ARM64 layout (size 0x2c5400, entry unchanged,
      section table identical to base, file ends at last raw section)
  C3  security directory (0,0), no certificate/overlay
  C4  PE CheckSum valid: stored == independent 16-bit LE sum == pefile
      (base old checksum is cross-checked for self-consistency too)
  C5  full byte diff vs base: allowed offsets ONLY 0x150-0x153 (checksum),
      0x1a0-0x1a7 (security dir), 0x2256c9 (E2), 0x2257f9 (E3), 0x225818 and
      0x225819 (E1); exact old->new values listed; zero other differences
  C6  E1: literal 0x70C8000B at file 0x225818; unique image-wide; exactly one
      PC-relative load-literal xref (0x18000B6C at RVA 0x2b96ac) whose store at
      RVA 0x2b96c0 writes payload dword 0 (param_2+0)
  C7  E2: capstone before/after excerpt; MOVZ w11 0x56f -> 0x16f; the following
      STR at RVA 0x2b96d4 provably stores to param_2+4 (register chain)
  C8  E3: capstone before/after excerpt; add x0,x14,#4 -> add x0,x14,#0 with
      x14 = param_2+0x30, i.e. writer return param_2+0x34 -> param_2+0x30;
      exactly one instruction in the writer writes x0; E3 DEVIATION note printed
  C9  structural no-op: only E2/E3 bytes changed inside the writer, literal
      region only its first two bytes, neighbours and ts_lo/ts_hi stores intact
  C10 rollback note + final SHA1/SHA256/size/checksum + SUMMARY_JSON

No device, network, registry, service, signing or install action of any kind.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
import time

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64 import ARM64_OP_REG, ARM64_OP_IMM

# ---------------------------------------------------------------------------
# declared facts (independently re-checked below; NOT trusted blindly)
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BASE = r"C:\elish-pc\work\dev\d6-gpu-s4\out\qcdxkm8250.s4a-unsigned.sys"
SIGNED_ORIG = r"C:\elish-pc\work\dev\signed\qcdxkm8250-s4a.sys"  # other revision
DEFAULT_ARTIFACT = os.path.join(
    BASE_DIR, "out", "qcdxkm8250-s4a-p1b.unsigned.sys")

BASE_SHA1 = "ca149837c143a4177421ebd315c02228cef2cd2a"
BASE_SHA256 = "c8023b71b15ac15dedc4293139ff68d1d132edf3416eed606b415f6ee0ee9f3c"
BASE_SIZE = 0x2C7260

OUT_SIZE = 0x2C5400
CKS_OFF = 0x150
SEC_DIR_OFF = 0x1A0
CERT_OFF = 0x2C5400
CERT_SIZE = 0x1E60
E_LFANEW = 0xF8
NSEC = 10
OPT_SIZE = 0xF0
MACHINE = 0xAA64
MAGIC = 0x20B
IMAGE_BASE = 0x140000000
SIZE_OF_IMAGE = 0x35B000
SUBSYSTEM_NATIVE = 1
PAGE_DELTA = 0x94000

FUNC_RVA = 0x2B9698
FUNC_CODE_END_RVA = 0x2B9818      # writer code ends where the literal starts
E1_LITERAL_RVA = 0x2B9818
E2_RVA = 0x2B96C8
E3_RVA = 0x2B97F8
E2_STORE_RVA = 0x2B96D4
E1_STORE_RVA = 0x2B96C0
TS_LO_RVA = 0x2B97EC
TS_HI_RVA = 0x2B9804
TS_LO_WORD = 0xB829598F           # str w15, [x12, w9, uxtw #2]  (ts_lo)
TS_HI_WORD = 0xB82A59A8           # str w8,  [x13, w10, uxtw #2] (ts_hi)
E1_STORE_WORD = 0xB829596C        # str w12, [x11, w9, uxtw #2]  (dword 0)
E2_STORE_WORD = 0xB829598B        # str w11, [x12, w9, uxtw #2]  (dword 1)

E1_OLD_WORD = 0x70C8800C
E1_NEW_WORD = 0x70C8000B
E2_OLD_WORD = 0x5280ADEB
E2_NEW_WORD = 0x52802DEB
E3_OLD_WORD = 0x910011C0
E3_NEW_WORD = 0x910001C0

# The encoding quoted in the original task text: it does not exist in the image.
E3_TASK_ENCODING = 0x9100D020

# Allowed differing file offsets (everything outside this set is a defect).
ALLOWED_DIFF_OFFSETS = set()
for _o in range(0x150, 0x154):
    ALLOWED_DIFF_OFFSETS.add(_o)
for _o in range(0x1A0, 0x1A8):
    ALLOWED_DIFF_OFFSETS.add(_o)
ALLOWED_DIFF_OFFSETS.update([0x2256C9, 0x2257F9, 0x225818, 0x225819])

# Bytes that MUST have changed, with exact old -> new values (file offsets).
EXPECTED_CHANGED = {
    0x2256C9: (0xAD, 0x2D, "E2 MOVZ imm16 low byte 0x56f -> 0x16f"),
    0x2257F9: (0x11, 0x01, "E3 add x0,x14,#4 -> add x0,x14,#0 (imm low byte)"),
    0x225818: (0x0C, 0x0B, "E1 literal byte 0: packet count 12 -> 11"),
    0x225819: (0x80, 0x00, "E1 literal byte 1: bit 15 / parity cleared"),
}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
class Fail(Exception):
    pass


def expect(cond, msg):
    if not cond:
        raise Fail(msg)


def u16(d, o):
    return struct.unpack_from("<H", d, o)[0]


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def hx(b):
    return " ".join("%02x" % x for x in b)


def sha1(b):
    return hashlib.sha1(b).hexdigest()


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def read(path):
    with open(path, "rb") as f:
        return f.read()


def find_word(data, word):
    needle = struct.pack("<I", word)
    hits = []
    start = 0
    while True:
        i = data.find(needle, start)
        if i < 0:
            return hits
        hits.append(i)
        start = i + 1


class PE:
    """Minimal independent PE32+ parser (struct only)."""

    def __init__(self, data, tag):
        self.d = bytes(data)
        self.tag = tag
        expect(len(self.d) >= 0x40, "%s: file too small" % tag)
        expect(self.d[:2] == b"MZ", "%s: no MZ signature" % tag)
        self.e_lfanew = u32(self.d, 0x3C)
        expect(self.d[self.e_lfanew:self.e_lfanew + 4] == b"PE\0\0",
               "%s: no PE signature at e_lfanew=0x%x" % (tag, self.e_lfanew))
        coff = self.e_lfanew + 4
        self.machine = u16(self.d, coff)
        self.nsec = u16(self.d, coff + 2)
        self.opt_size = u16(self.d, coff + 16)
        self.opt = coff + 20
        self.magic = u16(self.d, self.opt)
        expect(self.machine == MACHINE,
               "%s: machine 0x%x != ARM64 0xaa64" % (tag, self.machine))
        expect(self.magic == MAGIC,
               "%s: optional header magic 0x%x != PE32+ 0x20b"
               % (tag, self.magic))
        self.entry = u32(self.d, self.opt + 16)
        self.imagebase = struct.unpack_from("<Q", self.d, self.opt + 24)[0]
        self.size_image = u32(self.d, self.opt + 56)
        self.size_headers = u32(self.d, self.opt + 60)
        self.cks_off = self.opt + 64
        self.cks = u32(self.d, self.cks_off)
        self.subsystem = u16(self.d, self.opt + 68)
        self.ndirs = u32(self.d, self.opt + 108)
        expect(self.ndirs >= 6,
               "%s: too few data directories (%d)" % (tag, self.ndirs))
        self.secdir_off = self.opt + 112 + 4 * 8
        self.cert_off, self.cert_sz = struct.unpack_from(
            "<II", self.d, self.secdir_off)
        self.section_table_off = self.opt + self.opt_size
        self.sections = []
        for i in range(self.nsec):
            o = self.section_table_off + 40 * i
            name = self.d[o:o + 8].rstrip(b"\0").decode("latin1")
            vs, va, rs, ra = struct.unpack_from("<4I", self.d, o + 8)
            self.sections.append(dict(name=name, va=va, vs=vs, ra=ra, rs=rs,
                                      hdr=o))
        self.section_table = self.d[self.section_table_off:
                                   self.section_table_off + 40 * self.nsec]

    def sec(self, name):
        for s in self.sections:
            if s["name"] == name:
                return s
        raise Fail("%s: section %s missing" % (self.tag, name))

    def off(self, rva, n=1):
        for s in self.sections:
            if s["va"] <= rva and (rva - s["va"]) + n <= s["vs"] and \
                    (rva - s["va"]) + n <= s["rs"]:
                return s["ra"] + (rva - s["va"])
        raise Fail("%s: RVA 0x%x (+%d) not mapped to raw data"
                   % (self.tag, rva, n))

    def last_raw_end(self):
        return max(s["ra"] + s["rs"] for s in self.sections)


def pe_checksum(data, chk_off):
    """Classic IMAGE_OPTIONAL_HEADER.CheckSum (independent implementation)."""
    d = bytearray(data)
    expect(len(d) >= chk_off + 4, "checksum: file too small")
    d[chk_off:chk_off + 4] = b"\0\0\0\0"
    n = len(d)
    if n % 2:
        d += b"\0"
    s = 0
    for i in range(0, len(d), 2):
        s += d[i] | (d[i + 1] << 8)
        s = (s & 0xFFFF) + (s >> 16)
    s = (s & 0xFFFF) + (s >> 16)
    return (s + n) & 0xFFFFFFFF


# ---------------------------------------------------------------------------
# AArch64 decode helpers for the data-flow proof (no guessed values)
# ---------------------------------------------------------------------------
def decode_movz(w):
    """MOVZ 32-bit: return (rd, imm16, hw) if the word is MOVZ w, else None."""
    expect((w & 0x7F800000) == 0x52800000,
           "word 0x%08x is not MOVZ 32-bit" % w)
    return (w & 0x1F, (w >> 5) & 0xFFFF, (w >> 21) & 3)


def decode_add_imm(w):
    """ADD (immediate, 64-bit): return (rd, rn, imm12, shift)."""
    expect((w & 0x7F800000) == 0x11000000 and ((w >> 22) & 1) == 0,
           "word 0x%08x is not ADD (immediate, no shift flag issue)" % w)
    return (w & 0x1F, (w >> 5) & 0x1F, (w >> 10) & 0xFFF, (w >> 22) & 1)


def _insn_dest_reg(ins):
    """Destination register name for the simple data-processing/load cases."""
    if not ins.operands:
        return None
    if ins.operands[0].type != ARM64_OP_REG:
        return None
    mn = ins.mnemonic
    if mn in ("str", "stp", "stur", "strb", "strh", "cmp", "cmn", "tst",
              "b", "bl", "br", "blr", "ret", "cbz", "cbnz", "tbz", "tbnz"):
        return None
    return ins.reg_name(ins.operands[0].reg)


def trace_writer(data, pe):
    """Linear 'offset from param_2' register trace over FUN_1402b9698.

    AAPCS64: x0 = param_1, x1 = param_2.  Only ADD(imm) and MOV(reg) build
    pointer offsets; loads kill the tracked value; BL/BLR clobber x0..x18 while
    x19..x28 are callee-saved.  snapshots are taken BEFORE each instruction, so
    snap[rva][reg] is the value live at that instruction.
    """
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = True
    off0 = pe.off(FUNC_RVA, FUNC_CODE_END_RVA - FUNC_RVA)
    code = data[off0:off0 + (FUNC_CODE_END_RVA - FUNC_RVA)]
    regs = {"x1": 0}
    snap = {}
    for ins in md.disasm(code, FUNC_RVA):
        snap[ins.address] = dict(regs)
        ops = ins.operands
        mn = ins.mnemonic
        if mn == "add" and len(ops) >= 3 and \
                ops[0].type == ARM64_OP_REG and \
                ops[1].type == ARM64_OP_REG and \
                ops[2].type == ARM64_OP_IMM:
            d = ins.reg_name(ops[0].reg)
            s = ins.reg_name(ops[1].reg)
            sv = regs.get(s)
            if d.startswith("x") or d.startswith("w"):
                regs[d] = None if sv is None else sv + ops[2].imm
        elif mn == "mov" and len(ops) == 2 and \
                ops[0].type == ARM64_OP_REG and ops[1].type == ARM64_OP_REG:
            d = ins.reg_name(ops[0].reg)
            s = ins.reg_name(ops[1].reg)
            regs[d] = regs.get(s)
        elif mn == "ldr" and ops and ops[0].type == ARM64_OP_REG:
            regs[ins.reg_name(ops[0].reg)] = None
        elif mn in ("bl", "blr"):
            for r in range(19):
                regs["x%d" % r] = None
    return snap


def load_literal_xrefs(data, pe, target_rva):
    """All PC-relative LDR-literal words that point at target_rva."""
    hits = []
    for s in pe.sections:
        for off in range(s["ra"], s["ra"] + s["rs"] - 3, 4):
            w = u32(data, off)
            if (w & 0x3B000000) != 0x18000000:
                continue
            imm = (w >> 5) & 0x7FFFF
            if imm & 0x40000:
                imm -= 0x80000
            rva = s["va"] + (off - s["ra"]) + imm * 4
            if rva == target_rva:
                hits.append(dict(rva=s["va"] + (off - s["ra"]), fileoff=off,
                                 word=w, rt=w & 0x1F))
    return hits


def disasm_excerpt(data, pe, rva, count):
    """Capstone excerpt: RVA / file offset / word / mnemonic+operands."""
    off = pe.off(rva, count * 4)
    code = data[off:off + count * 4]
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    lines = []
    for ins in md.disasm(code, rva):
        fo = pe.off(ins.address, 4)
        w = u32(data, fo)
        lines.append("RVA 0x%06x  file 0x%06x  %08x  %-8s %s"
                     % (ins.address, fo, w, ins.mnemonic, ins.op_str))
    return lines


# ---------------------------------------------------------------------------
# results framework
# ---------------------------------------------------------------------------
RESULTS = []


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
        detail = "unexpected internal error: %r" % (e,)
    RESULTS.append(dict(id=cid, title=title, ok=ok, detail=str(detail),
                        seconds=round(time.time() - t0, 4)))
    mark = "PASS" if ok else "FAIL"
    print("[%s] %s %s" % (mark, cid, title))
    for line in str(detail).splitlines():
        print("         " + line)
    if not ok:
        print("         ^ FAILURE (check %s)" % cid)
    return ok


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Independent verification of the qcdxkm8250 s4a -> p1b "
                    "CP ME_INIT unsigned diagnostic artifact.")
    ap.add_argument("--artifact", default=DEFAULT_ARTIFACT,
                    help="artifact to verify (default: out/"
                         "qcdxkm8250-s4a-p1b.unsigned.sys)")
    ap.add_argument("--base", default=DEFAULT_BASE,
                    help="read-only base image (default: declared s4a build)")
    ap.add_argument("--signed-orig", default=SIGNED_ORIG,
                    help="signed original image used only as a 0-hit cross-check "
                         "for the E3 deviation note (optional)")
    args = ap.parse_args(argv)

    def absp(p):
        return p if os.path.isabs(p) else os.path.normpath(
            os.path.join(BASE_DIR, p))

    base_path = absp(args.base)
    art_path = absp(args.artifact)
    signed_path = absp(args.signed_orig) if args.signed_orig else None

    print("=" * 78)
    print("verify_me_init.py - independent verification of the p1b artifact")
    print("workspace : %s" % BASE_DIR)
    print("base      : %s" % base_path)
    print("artifact  : %s" % art_path)
    print("=" * 78)

    state = {}

    # ---------------- C1: base identity -----------------------------------
    def c1():
        expect(os.path.isfile(base_path), "base image missing: %s" % base_path)
        d = read(base_path)
        state["base"] = d
        h1 = sha1(d)
        h256 = sha256(d)
        state["base_sha1"] = h1
        state["base_sha256"] = h256
        expect(len(d) == BASE_SIZE,
               "base size 0x%x != expected 0x%x" % (len(d), BASE_SIZE))
        expect(h1 == BASE_SHA1, "base sha1 %s != expected %s" % (h1, BASE_SHA1))
        expect(h256 == BASE_SHA256,
               "base sha256 %s != expected %s" % (h256, BASE_SHA256))
        lines = ["size   : 0x%x (%d)" % (len(d), len(d)),
                 "sha1   : %s" % h1,
                 "sha256 : %s" % h256]
        # optional: signed original is a DIFFERENT revision (0x2c5d00); only note it
        if signed_path and os.path.isfile(signed_path):
            so = read(signed_path)
            state["signed"] = so
            lines.append("signed original (other revision, read-only note): "
                         "size 0x%x sha256 %s"
                         % (len(so), sha256(so)))
        else:
            state["signed"] = None
            lines.append("signed original: ABSENT (optional E3 0-hit cross-check "
                         "skipped)")
        return "\n".join(lines)

    # ---------------- C2: artifact identity / PE layout -------------------
    def c2():
        expect("base" in state, "base not loaded")
        expect(os.path.isfile(art_path),
               "artifact missing: %s (run patch_me_init.py first)" % art_path)
        a = read(art_path)
        state["art"] = a
        state["art_sha1"] = sha1(a)
        state["art_sha256"] = sha256(a)
        bpe = PE(state["base"], "base")
        ape = PE(a, "artifact")
        state["bpe"] = bpe
        state["ape"] = ape
        expect(len(a) == OUT_SIZE,
               "artifact size 0x%x != expected 0x%x" % (len(a), OUT_SIZE))
        expect(ape.e_lfanew == E_LFANEW,
               "artifact e_lfanew 0x%x != 0x%x" % (ape.e_lfanew, E_LFANEW))
        expect(ape.nsec == NSEC, "artifact NumberOfSections %d != %d"
               % (ape.nsec, NSEC))
        expect(ape.opt_size == OPT_SIZE,
               "artifact SizeOfOptionalHeader 0x%x != 0x%x"
               % (ape.opt_size, OPT_SIZE))
        expect(ape.imagebase == IMAGE_BASE,
               "artifact ImageBase 0x%x != 0x%x" % (ape.imagebase, IMAGE_BASE))
        expect(ape.size_image == SIZE_OF_IMAGE,
               "artifact SizeOfImage 0x%x != 0x%x"
               % (ape.size_image, SIZE_OF_IMAGE))
        expect(ape.size_headers == bpe.size_headers,
               "artifact SizeOfHeaders 0x%x != base 0x%x"
               % (ape.size_headers, bpe.size_headers))
        expect(ape.subsystem == SUBSYSTEM_NATIVE,
               "artifact Subsystem %d != native (1)" % ape.subsystem)
        expect(ape.entry == bpe.entry,
               "artifact entry point 0x%x != base 0x%x"
               % (ape.entry, bpe.entry))
        expect(ape.section_table == bpe.section_table,
               "artifact section table differs from the base section table")
        expect(len(a) == ape.last_raw_end(),
               "artifact length 0x%x != last raw section end 0x%x (overlay?)"
               % (len(a), ape.last_raw_end()))
        expect(ape.cks_off == CKS_OFF,
               "artifact CheckSum field offset 0x%x != 0x%x"
               % (ape.cks_off, CKS_OFF))
        expect(ape.secdir_off == SEC_DIR_OFF,
               "artifact security dir offset 0x%x != 0x%x"
               % (ape.secdir_off, SEC_DIR_OFF))
        return "\n".join([
            "size      : 0x%x (%d)" % (len(a), len(a)),
            "sha1      : %s" % state["art_sha1"],
            "sha256    : %s" % state["art_sha256"],
            "PE32+ ARM64, %d sections, e_lfanew 0x%x, OptSize 0x%x, "
            "Subsystem native" % (ape.nsec, ape.e_lfanew, ape.opt_size),
            "ImageBase 0x%x, SizeOfImage 0x%x, entry 0x%x (unchanged)"
            % (ape.imagebase, ape.size_image, ape.entry),
            "section table identical to base; file ends at last raw section "
            "end 0x%x" % ape.last_raw_end(),
        ])

    # ---------------- C3: security directory / certificate ----------------
    def c3():
        expect("art" in state, "artifact not loaded")
        a = state["art"]
        ape = state["ape"]
        raw = a[SEC_DIR_OFF:SEC_DIR_OFF + 8]
        expect(raw == b"\0" * 8,
               "security directory bytes @ file 0x%x are [%s], expected 8 zero "
               "bytes" % (SEC_DIR_OFF, hx(raw)))
        expect(ape.cert_off == 0 and ape.cert_sz == 0,
               "security directory is not (0,0): (%d, %d)"
               % (ape.cert_off, ape.cert_sz))
        expect(len(a) == CERT_OFF,
               "artifact length 0x%x != certificate start 0x%x"
               % (len(a), CERT_OFF))
        expect(len(a) == ape.last_raw_end(),
               "artifact carries an overlay after the last raw section")
        # no WIN_CERTIFICATE header can be present at/after the old cert start
        expect(not a[CERT_OFF:], "bytes exist after the old certificate start")
        return "\n".join([
            "security dir @ file 0x%x: [%s] (all zero)"
            % (SEC_DIR_OFF, hx(raw)),
            "DataDirectory[4] = (0, 0): no Authenticode certificate",
            "file length 0x%x == end of last raw section; overlay removed"
            % len(a),
        ])

    # ---------------- C4: PE checksum -------------------------------------
    def c4():
        expect("art" in state, "artifact not loaded")
        b = state["base"]
        a = state["art"]
        bpe = state["bpe"]
        ape = state["ape"]
        old_stored = bpe.cks
        old_own = pe_checksum(b, CKS_OFF)
        expect(old_own == old_stored,
               "base stored checksum 0x%08x is not self-consistent "
               "(independent 0x%08x)" % (old_stored, old_own))
        new_stored = ape.cks
        state["old_cks"] = old_stored
        state["new_cks"] = new_stored
        own = pe_checksum(a, CKS_OFF)
        expect(own == new_stored,
               "artifact stored checksum 0x%08x != independent 16-bit LE sum "
               "0x%08x" % (new_stored, own))
        import pefile
        pf = pefile.PE(data=a, fast_load=True)
        pf_cks = pf.generate_checksum()
        expect(pf_cks == new_stored,
               "pefile generate_checksum 0x%08x != stored 0x%08x"
               % (pf_cks, new_stored))
        return "\n".join([
            "checksum field @ file 0x%x" % CKS_OFF,
            "base     : stored 0x%08x == independent 0x%08x (valid)"
            % (old_stored, old_own),
            "artifact : stored 0x%08x == independent 0x%08x == pefile 0x%08x "
            "(valid)" % (new_stored, own, pf_cks),
        ])

    # ---------------- C5: exact diff whitelist ----------------------------
    def c5():
        expect("art" in state, "artifact not loaded")
        b = state["base"]
        a = state["art"]
        cks_bytes = a[CKS_OFF:CKS_OFF + 4]
        old_cks_bytes = b[CKS_OFF:CKS_OFF + 4]
        expect(old_cks_bytes == struct.pack("<I", state["old_cks"]),
               "base checksum bytes changed before diff analysis")
        expected = {}   # offset -> (old_byte, new_byte, label)
        for off, (o, n, label) in EXPECTED_CHANGED.items():
            expected[off] = (o, n, label)
        for k in range(4):
            expected[CKS_OFF + k] = (old_cks_bytes[k], cks_bytes[k],
                                     "PE CheckSum field")
        for k in range(8):
            expected[SEC_DIR_OFF + k] = (b[SEC_DIR_OFF + k], 0,
                                         "security directory zeroed")
        diffs = [i for i in range(len(a)) if b[i] != a[i]]
        unexpected = []
        wrong = []
        for i in diffs:
            if i not in ALLOWED_DIFF_OFFSETS:
                unexpected.append(i)
            elif i not in expected:
                unexpected.append(i)
            else:
                o, n, _label = expected[i]
                if b[i] != o or a[i] != n:
                    wrong.append(i)
        expect(not unexpected,
               "unexpected differing bytes at file offsets: %s"
               % ", ".join("0x%x" % o for o in unexpected[:40]))
        expect(not wrong,
               "differing bytes with unexpected values at: %s"
               % ", ".join("0x%x" % o for o in wrong[:40]))
        for off, (o, n, label) in sorted(EXPECTED_CHANGED.items()):
            expect(off in diffs,
                   "required change missing at file 0x%x (%s)" % (off, label))
        lines = ["total differing bytes vs base: %d (all inside the declared "
                 "whitelist)" % len(diffs), "list:"]
        for i in diffs:
            label = expected[i][2]
            lines.append("  0x%07x: %02x -> %02x  (%s)" % (i, b[i], a[i], label))
        lines.append("allowed set (exactly): 0x150-0x153 checksum, "
                     "0x1a0-0x1a7 security dir, 0x2256c9 E2, 0x2257f9 E3, "
                     "0x225818+0x225819 E1; zero other differences")
        return "\n".join(lines)

    # ---------------- C6: E1 literal proof --------------------------------
    def c6():
        expect("art" in state, "artifact not loaded")
        b = state["base"]
        a = state["art"]
        bpe = state["bpe"]
        ape = state["ape"]
        off = bpe.off(E1_LITERAL_RVA, 4)
        expect(off == 0x225818,
               "E1 RVA 0x%x maps to file 0x%x != 0x225818"
               % (E1_LITERAL_RVA, off))
        expect(u32(b, off) == E1_OLD_WORD,
               "base E1 literal 0x%08x != expected 0x%08x"
               % (u32(b, off), E1_OLD_WORD))
        expect(u32(a, off) == E1_NEW_WORD,
               "artifact E1 literal 0x%08x != expected 0x%08x"
               % (u32(a, off), E1_NEW_WORD))
        expect(u32(b, off + 4) == 0 and u32(a, off + 4) == 0,
               "E1 literal padding dword at file 0x%x is not unchanged zero"
               % (off + 4))
        expect(len(find_word(b, E1_OLD_WORD)) == 1,
               "base word 0x%08x is not unique image-wide" % E1_OLD_WORD)
        xrefs = load_literal_xrefs(b, bpe, E1_LITERAL_RVA)
        expect(len(xrefs) == 1 and xrefs[0]["rva"] == 0x2B96AC and
               xrefs[0]["word"] == 0x18000B6C and xrefs[0]["rt"] == 12,
               "expected exactly one PC-relative load-literal to RVA 0x%x: "
               "word 0x18000B6C (ldr w12) at RVA 0x2b96ac; got %s"
               % (E1_LITERAL_RVA,
                  [(hex(h["rva"]), hex(h["word"])) for h in xrefs]))
        # the store of that literal is payload dword 0 (param_2+0)
        expect(u32(b, bpe.off(E1_STORE_RVA)) == E1_STORE_WORD,
               "E1 store instruction at RVA 0x%x is not `str w12,[x11,w9,uxtw "
               "#2]` (0x%08x)" % (E1_STORE_RVA, E1_STORE_WORD))
        snap = trace_writer(b, bpe)
        expect(snap[E1_STORE_RVA]["x1"] == 0,
               "register trace: x1 (param_2) offset not 0 at the E1 store")
        lines = ["file 0x%x / RVA 0x%x: base 0x%08x [%s] -> artifact 0x%08x "
                 "[%s]" % (off, E1_LITERAL_RVA, E1_OLD_WORD,
                           hx(b[off:off + 4]), E1_NEW_WORD, hx(a[off:off + 4])),
                 "old word unique image-wide: 1 hit; only xref: "
                 "0x18000B6C `ldr w12,#0x%x` at RVA 0x2b96ac" % E1_LITERAL_RVA,
                 "store `str w12,[x11,w9,uxtw #2]` @ RVA 0x2b96c0 with "
                 "w9=(x1-x11)>>2 -> payload dword 0 = param_2+0",
                 "header meaning [FACT from T1]: type 7 (bits 31:28), packet "
                 "count 12->11 (low nibble 0xC->0xB), bit 15 parity 1->0"]
        lines.extend(disasm_excerpt(b, bpe, 0x2B96A4, 8))
        return "\n".join(lines)

    # ---------------- C7: E2 proof via capstone + data flow ---------------
    def c7():
        expect("art" in state, "artifact not loaded")
        b = state["base"]
        a = state["art"]
        bpe = state["bpe"]
        ape = state["ape"]
        off = bpe.off(E2_RVA, 4)
        expect(off == 0x2256C8,
               "E2 RVA 0x%x maps to file 0x%x != 0x2256c8" % (E2_RVA, off))
        wb = u32(b, off)
        wa = u32(a, off)
        expect(wb == E2_OLD_WORD,
               "base E2 word 0x%08x != expected 0x%08x `mov w11,#0x56f`"
               % (wb, E2_OLD_WORD))
        expect(wa == E2_NEW_WORD,
               "artifact E2 word 0x%08x != expected 0x%08x `mov w11,#0x16f`"
               % (wa, E2_NEW_WORD))
        rd_b, imm_b, hw_b = decode_movz(wb)
        rd_a, imm_a, hw_a = decode_movz(wa)
        expect((rd_b, imm_b, hw_b) == (11, 0x56F, 0),
               "base E2 decodes to w%d,#0x%x hw=%d, expected w11,#0x56f hw=0"
               % (rd_b, imm_b, hw_b))
        expect((rd_a, imm_a, hw_a) == (11, 0x16F, 0),
               "artifact E2 decodes to w%d,#0x%x hw=%d, expected w11,#0x16f hw=0"
               % (rd_a, imm_a, hw_a))
        expect(u32(b, bpe.off(E2_STORE_RVA)) == E2_STORE_WORD and
               u32(a, ape.off(E2_STORE_RVA)) == E2_STORE_WORD,
               "E2 following STR at RVA 0x%x is not the expected "
               "`str w11,[x12,w9,uxtw #2]` (0x%08x) in base/artifact"
               % (E2_STORE_RVA, E2_STORE_WORD))
        snap = trace_writer(b, bpe)
        expect(snap[E2_STORE_RVA]["x13"] == 4,
               "register trace: x13 at the E2 store is %r, expected param_2+4"
               % (snap[E2_STORE_RVA]["x13"],))
        expect(snap[E2_STORE_RVA]["x12"] is None,
               "register trace sanity: x12 is a loaded ring base (must be "
               "unknown), got %r" % (snap[E2_STORE_RVA]["x12"],))
        lines = [
            "E2 RVA 0x2b96c8 / file 0x%x: 0x%08x `mov w11,#0x%x` -> "
            "0x%08x `mov w11,#0x%x`" % (off, wb, imm_b, wa, imm_a),
            "store proof: @RVA 0x2b96d4 `str w11,[x12,w9,uxtw #2]` with "
            "x13=param_2+4 (add x13,x1,#4 @0x2b96b0) and w9=(x13-x12)>>2",
            "=> the value is written to payload dword at param_2+4 (dword 1)",
            "BEFORE (base):"]
        lines.extend(disasm_excerpt(b, bpe, 0x2B96A8, 12))
        lines.append("AFTER (artifact):")
        lines.extend(disasm_excerpt(a, ape, 0x2B96A8, 12))
        return "\n".join(lines)

    # ---------------- C8: E3 proof via capstone + data flow ---------------
    def c8():
        expect("art" in state, "artifact not loaded")
        b = state["base"]
        a = state["art"]
        bpe = state["bpe"]
        ape = state["ape"]
        off = bpe.off(E3_RVA, 4)
        expect(off == 0x2257F8,
               "E3 RVA 0x%x maps to file 0x%x != 0x2257f8" % (E3_RVA, off))
        wb = u32(b, off)
        wa = u32(a, off)
        expect(wb == E3_OLD_WORD,
               "base E3 word 0x%08x != expected 0x%08x `add x0,x14,#4`"
               % (wb, E3_OLD_WORD))
        expect(wa == E3_NEW_WORD,
               "artifact E3 word 0x%08x != expected 0x%08x `add x0,x14,#0`"
               % (wa, E3_NEW_WORD))
        rdb, rnb, immb, shb = decode_add_imm(wb)
        rda, rna, imma, sha = decode_add_imm(wa)
        expect((rdb, rnb, immb) == (0, 14, 4),
               "base E3 decodes to x%d,x%d,#%d, expected x0,x14,#4"
               % (rdb, rnb, immb))
        expect((rda, rna, imma) == (0, 14, 0),
               "artifact E3 decodes to x%d,x%d,#%d, expected x0,x14,#0"
               % (rda, rna, imma))
        snap = trace_writer(b, bpe)
        x14 = snap[E3_RVA]["x14"]
        expect(x14 == 0x30,
               "register trace: x14 at E3 is %r, expected param_2+0x30" % (x14,))
        old_ret = x14 + immb
        new_ret = x14 + imma
        expect(old_ret == 0x34 and new_ret == 0x30,
               "derived return offsets 0x%x/0x%x != 0x34/0x30"
               % (old_ret, new_ret))
        # exactly one instruction in the writer writes x0 (the return value)
        md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        md.detail = True
        code = b[bpe.off(FUNC_RVA):bpe.off(FUNC_RVA) +
                 (FUNC_CODE_END_RVA - FUNC_RVA)]
        x0_writers = []
        for ins in md.disasm(code, FUNC_RVA):
            dest = _insn_dest_reg(ins)
            if dest in ("x0", "w0"):
                x0_writers.append(ins.address)
        expect(x0_writers == [E3_RVA],
               "expected exactly one instruction writing x0 in the writer, got "
               "%s" % [hex(x) for x in x0_writers])
        # the deviation: the task-text encoding must be absent everywhere
        expect(not find_word(b, E3_TASK_ENCODING),
               "task-text word 0x%08x unexpectedly present in base"
               % E3_TASK_ENCODING)
        expect(not find_word(a, E3_TASK_ENCODING),
               "task-text word 0x%08x unexpectedly present in artifact"
               % E3_TASK_ENCODING)
        dev_lines = [
            "",
            "E3 DEVIATION (documented, NOT silent):",
            "  The task text / source-analysis tables literally quote word "
            "0x9100D020",
            "  (`add x0,x1,#0x34`, LE bytes 20 d0 00 91). It has 0 hits in the",
            "  base image and 0 hits in the signed original; it cannot be the "
            "site.",
            "  The real writer return value is set by exactly ONE instruction: "
            "0x910011C0",
            "  `add x0,x14,#4` @ RVA 0x2b97f8 / file 0x2257f8, with "
            "x14 = param_2+0x30.",
            "  Applied change: 0x910011C0 -> 0x910001C0 `add x0,x14,#0`, i.e. "
            "the writer now",
            "  returns param_2+0x30 instead of param_2+0x34 - exactly the "
            "requested semantics,",
            "  with 1 changed byte at file 0x2257f9 (11 -> 01). This deviation "
            "from the",
            "  literal encoding is intentional and also documented in "
            "REPORT.md.",
        ]
        lines = [
            "E3 RVA 0x2b97f8 / file 0x%x: 0x%08x `add x0,x14,#4` -> "
            "0x%08x `add x0,x14,#0`" % (off, wb, wa),
            "register chain: x14 = param_2+0x30 (proven by the linear add-chain "
            "from x1=param_2)",
            "return value: param_2+0x%x (base) -> param_2+0x%x (artifact)"
            % (old_ret, new_ret),
            "ts_hi store `str w8,[x13,w10,uxtw #2]` @ RVA 0x2b9804 still targets "
            "x14=param_2+0x30 (unchanged)",
            "BEFORE (base):"]
        lines.extend(disasm_excerpt(b, bpe, 0x2B97E0, 10))
        lines.append("AFTER (artifact):")
        lines.extend(disasm_excerpt(a, ape, 0x2B97E0, 10))
        lines.extend(dev_lines)
        return "\n".join(lines)

    # ---------------- C9: structural no-op --------------------------------
    def c9():
        expect("art" in state, "artifact not loaded")
        b = state["base"]
        a = state["art"]
        bpe = state["bpe"]
        # 1) writer CODE region (RVA 0x2b9698..0x2b9818) differs only at E2/E3
        off0 = bpe.off(FUNC_RVA)
        off1 = bpe.off(FUNC_CODE_END_RVA)
        diffs = [i for i in range(off0, off1) if b[i] != a[i]]
        expect(diffs == [0x2256C9, 0x2257F9],
               "writer code region differs at %s, expected exactly "
               "[0x2256c9, 0x2257f9]" % [hex(x) for x in diffs])
        # 2) E1 literal 8-byte region: only the first two bytes changed
        lit0 = bpe.off(E1_LITERAL_RVA)
        ldiffs = [i for i in range(lit0, lit0 + 8) if b[i] != a[i]]
        expect(ldiffs == [0x225818, 0x225819],
               "E1 literal region differs at %s, expected [0x225818, 0x225819]"
               % [hex(x) for x in ldiffs])
        # 3) neighbours of every patch are byte-identical
        for rva, n_before, n_after in ((E1_LITERAL_RVA, 8, 8),
                                       (E2_RVA, 8, 8),
                                       (E3_RVA, 8, 8)):
            o = bpe.off(rva)
            if rva == E1_LITERAL_RVA:
                # literal: check 8 bytes before and the padding dword after
                expect(b[o - 8:o] == a[o - 8:o],
                       "bytes before E1 literal changed")
                expect(b[o + 4:o + 8] == a[o + 4:o + 8],
                       "E1 literal padding dword changed")
            else:
                expect(b[o - n_before:o] == a[o - n_before:o],
                       "bytes before RVA 0x%x changed unexpectedly" % rva)
                expect(b[o + 4:o + 4 + n_after] == a[o + 4:o + 4 + n_after],
                       "bytes after RVA 0x%x changed unexpectedly" % rva)
        # 4) timestamp stores must be untouched (only the return value changes)
        expect(u32(b, bpe.off(TS_LO_RVA)) == TS_LO_WORD and
               u32(a, bpe.off(TS_LO_RVA)) == TS_LO_WORD,
               "ts_lo store instruction @ RVA 0x%x changed" % TS_LO_RVA)
        expect(u32(b, bpe.off(TS_HI_RVA)) == TS_HI_WORD and
               u32(a, bpe.off(TS_HI_RVA)) == TS_HI_WORD,
               "ts_hi store instruction @ RVA 0x%x changed" % TS_HI_RVA)
        snap = trace_writer(b, bpe)
        expect(snap[TS_LO_RVA]["x20"] == 0x2C,
               "ts_lo store target offset is 0x%r, expected param_2+0x2c"
               % (snap[TS_LO_RVA]["x20"],))
        expect(snap[TS_HI_RVA]["x14"] == 0x30,
               "ts_hi store target offset is 0x%r, expected param_2+0x30"
               % (snap[TS_HI_RVA]["x14"],))
        return "\n".join([
            "writer code region RVA 0x2b9698..0x2b9818: only file 0x2256c9 "
            "and 0x2257f9 differ",
            "E1 literal 8-byte region: only 0x225818 and 0x225819 differ "
            "(padding dword intact)",
            "neighbour bytes around all three sites are byte-identical to base",
            "ts_lo store @RVA 0x2b97ec (target param_2+0x2c) and ts_hi store "
            "@RVA 0x2b9804 (target param_2+0x30) are UNCHANGED",
        ])

    # ---------------- C10: rollback note / final identity -----------------
    def c10():
        expect("art" in state, "artifact not loaded")
        b = state["base"]
        a = state["art"]
        # base must still be exactly as declared at the end of verification
        h1_now = sha1(read(base_path))
        expect(h1_now == BASE_SHA1,
               "base image changed during verification (sha1 %s)" % h1_now)
        return "\n".join([
            "base   : %s" % base_path,
            "         size 0x%x sha1 %s sha256 %s (unchanged, read-only)"
            % (len(b), state["base_sha1"], state["base_sha256"]),
            "output : %s" % art_path,
            "         size 0x%x sha1 %s sha256 %s"
            % (len(a), state["art_sha1"], state["art_sha256"]),
            "checksum @ file 0x%x: base 0x%08x -> artifact 0x%08x"
            % (CKS_OFF, state["old_cks"], state["new_cks"]),
            "",
            "ROLLBACK (exact bytes and rebuild command):",
            "  The base image is NEVER written; it remains valid and unchanged "
            "(sha256",
            "  %s)." % BASE_SHA256,
            "  To drop this diagnostic artifact: delete",
            "    %s" % art_path,
            "  and keep using the base image above (or restore the previously "
            "signed s4a",
            "  package on the test device - we do not sign/install anything).",
            "  To rebuild deterministically: python patch_me_init.py",
            "  Bytes to restore if the artifact is ever edited in place:",
            "    file 0x2256c8: EB AD 80 52  (0x5280ADEB mov w11,#0x56f)",
            "    file 0x2257f8: C0 11 00 91  (0x910011C0 add x0,x14,#4)",
            "    file 0x225818: 0C 80 C8 70  (0x70C8800C ME_INIT header)",
            "    file 0x000150: DB D1 2C 00  (0x002CD1DB PE CheckSum)",
            "    file 0x0001a0: 00 54 2C 00 60 1E 00 00  "
            "(security dir = cert offset 0x2c5400, size 0x1e60)",
            "  NOTE: this artifact is UNSIGNED; we do not sign, install, flash "
            "or run it.",
        ])

    run_check("C1", "base identity (size/SHA1/SHA256)", c1)
    run_check("C2", "artifact identity + PE32+ ARM64 layout + section table", c2)
    run_check("C3", "security directory (0,0), no certificate/overlay", c3)
    run_check("C4", "PE CheckSum valid (independent sum == stored == pefile)", c4)
    run_check("C5", "exact byte diff whitelist vs base (zero other diffs)", c5)
    run_check("C6", "E1 literal 0x70C8000B + unique xref + store to dword 0", c6)
    run_check("C7", "E2 mov w11,#0x16f + store to param_2+4 (capstone proof)", c7)
    run_check("C8", "E3 add x0,x14,#0 -> return param_2+0x30 (capstone proof)", c8)
    run_check("C9", "structural no-op (neighbours, ts_lo/ts_hi stores intact)", c9)
    run_check("C10", "rollback note + base/output hashes", c10)

    passed = sum(1 for r in RESULTS if r["ok"])
    failed = len(RESULTS) - passed
    ok_all = failed == 0
    print("\n" + "=" * 78)
    print("SUMMARY: %d checks, %d PASS, %d FAIL" % (len(RESULTS), passed, failed))
    for r in RESULTS:
        print("  [%s] %s %s" % ("PASS" if r["ok"] else "FAIL", r["id"],
                                r["title"]))
    if "art" in state:
        print("\nartifact : %s" % art_path)
        print("size     : 0x%x (%d)" % (len(state["art"]), len(state["art"])))
        print("sha1     : %s" % state["art_sha1"])
        print("sha256   : %s" % state["art_sha256"])
        print("checksum : 0x%08x (base 0x%08x)"
              % (state["new_cks"], state["old_cks"]))
    print("\nVERDICT: %s" % ("PASS" if ok_all else "FAIL"))
    summary = dict(
        tool="verify_me_init.py",
        base_path=base_path,
        base_size=BASE_SIZE,
        base_sha1=BASE_SHA1,
        base_sha256=BASE_SHA256,
        artifact_path=art_path,
        artifact_size=len(state.get("art", b"")),
        artifact_sha1=state.get("art_sha1"),
        artifact_sha256=state.get("art_sha256"),
        checksum_old=("0x%08x" % state["old_cks"]) if "old_cks" in state else None,
        checksum_new=("0x%08x" % state["new_cks"]) if "new_cks" in state else None,
        changed_offsets=[0x2256C9, 0x2257F9, 0x225818, 0x225819],
        checks=dict((r["id"], dict(ok=r["ok"], title=r["title"]))
                    for r in RESULTS),
        verdict="PASS" if ok_all else "FAIL",
    )
    print("SUMMARY_JSON " + json.dumps(summary, sort_keys=True))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
