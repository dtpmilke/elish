#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
patch_me_init.py - qcdxkm8250 s4a -> p1b unsigned CP ME_INIT diagnostic image.

TASK
  Produce out\\qcdxkm8250-s4a-p1b.unsigned.sys: an UNSIGNED diagnostic variant of
  the Windows ARM64 GPU driver image qcdxkm8250 (Adreno A650 / kgsl) in which the
  CP ME_INIT packet written by FUN_1402b9698 (RVA 0x2b9698) matches the kgsl A650
  format.  Three tiny edits only:

    E1  RVA 0x2b9818 / file 0x225818  data literal 0x70C8800C -> 0x70C8000B
        (type-7 CP packet header: packet count 12 -> 11 in the low nibble,
         bit 15 / parity flag cleared; 2 changed bytes)
    E2  RVA 0x2b96c8 / file 0x2256c8  0x5280ADEB `mov w11,#0x56f` ->
        0x52802DEB `mov w11,#0x16f` (payload dword 1 mask field; 1 byte)
    E3  RVA 0x2b97f8 / file 0x2257f8  0x910011C0 `add x0,x14,#4` ->
        0x910001C0 `add x0,x14,#0` (writer return param_2+0x34 -> +0x30; 1 byte)

  Then the Authenticode overlay is removed (zero the 8-byte security directory at
  file 0x1a0, truncate at the certificate start 0x2c5400 = end of the last raw
  section) and the PE CheckSum at file 0x150 is recomputed with
  pefile.PE.generate_checksum() plus an independent 16-bit little-endian sum
  cross-check (same project method as gpu-qcdx-p2\\patch_p2.py).

E3 DEVIATION - DOCUMENTED, NOT SILENT
  The literal encoding quoted in the original task text / source analyses,
  0x9100D020 (`add x0,x1,#0x34`), DOES NOT EXIST anywhere in this image: the word
  has 0 occurrences in the base image and 0 in the signed original s4a (this
  script re-scans and proves the 0-hit count before writing).  The real return
  value of the writer is set by exactly ONE instruction, `add x0,x14,#4`
  (word 0x910011C0) at RVA 0x2b97f8 / file 0x2257f8, where x14 = param_2+0x30
  (proven by the linear add-chain from param_2 = x1, see notes/research.md 3.3
  and the capstone evidence printed by verify_me_init.py).  Changing it to
  `add x0,x14,#0` (0x910001C0) returns param_2+0x30 - exactly the requested
  semantics - and is the minimal correct change (1 byte at file 0x2257f9).
  This is intentional and must be repeated in REPORT.md; it is never silently
  substituted for the nonexistent encoding.

SAFETY / DETERMINISM
  * The base image and the signed original are only READ, never written.
  * Refuses (exit 2, no output written) unless the base size/SHA1/SHA256 match the
    declared constants and every old byte/word at every patch site matches.
  * Deterministic/idempotent: the output bytes are a pure function of the base
    bytes and the constants below; re-running produces byte-identical output.
  * No device, network, registry, service, signing or install action of any kind.

Usage (from this directory):
    python patch_me_init.py
    python patch_me_init.py --base <copy> --out out\\_test.unsigned.sys
    python patch_me_init.py --help
"""

from __future__ import annotations

import argparse
import hashlib
import os
import struct
import sys

# ---------------------------------------------------------------------------
# constants (all re-verified at run time; any mismatch is a hard refusal)
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BASE = r"C:\elish-pc\work\dev\d6-gpu-s4\out\qcdxkm8250.s4a-unsigned.sys"
OUT_DIR = os.path.join(BASE_DIR, "out")
DEFAULT_OUT = os.path.join(OUT_DIR, "qcdxkm8250-s4a-p1b.unsigned.sys")

EXPECTED_SHA1 = "ca149837c143a4177421ebd315c02228cef2cd2a"
EXPECTED_SHA256 = "c8023b71b15ac15dedc4293139ff68d1d132edf3416eed606b415f6ee0ee9f3c"
EXPECTED_SIZE = 0x2C7260

# PE32+ ARM64 layout of this exact base build
E_LFANEW = 0xF8
NSEC = 10
OPT_SIZE = 0xF0
MACHINE = 0xAA64
MAGIC = 0x20B
IMAGE_BASE = 0x140000000
SIZE_OF_IMAGE = 0x35B000
SIZE_OF_HEADERS = 0x400
SUBSYSTEM_NATIVE = 1

CKS_OFF = 0x150          # file offset of the PE CheckSum field
SEC_DIR_OFF = 0x1A0      # file offset of DataDirectory[4] (security / cert)
CERT_OFF = 0x2C5400      # certificate start == end of last raw section (.reloc)
CERT_SIZE = 0x1E60       # Authenticode WIN_CERTIFICATE size in this base build
OUT_SIZE = 0x2C5400      # output length after stripping the overlay
PAGE_DELTA = 0x94000     # PAGE section rule: file offset = RVA - 0x94000

# Literal encoding quoted in the task text for E3; absent from the image (0 hits).
E3_TASK_ENCODING = 0x9100D020

PATCHES = [
    {
        "id": "E1",
        "rva": 0x2B9818,
        "off": 0x225818,
        "old": b"\x0c\x80\xc8\x70",
        "new": b"\x0b\x00\xc8\x70",
        "desc": "CP ME_INIT header literal DAT_1402b9818: 0x70C8800C -> "
                "0x70C8000B (type-7 header; packet count 12 -> 11 in the low "
                "nibble; bit 15 / parity flag cleared)",
    },
    {
        "id": "E2",
        "rva": 0x2B96C8,
        "off": 0x2256C8,
        "old": b"\xeb\xad\x80\x52",
        "new": b"\xeb\x2d\x80\x52",
        "desc": "mov w11,#0x56f -> mov w11,#0x16f (payload dword 1 / param_2+4 "
                "mask field; STR at RVA 0x2b96d4 proves the store target)",
    },
    {
        "id": "E3",
        "rva": 0x2B97F8,
        "off": 0x2257F8,
        "old": b"\xc0\x11\x00\x91",
        "new": b"\xc0\x01\x00\x91",
        "desc": "add x0,x14,#4 -> add x0,x14,#0 (writer return value: "
                "param_2+0x34 -> param_2+0x30; x14 = param_2+0x30)",
    },
]

# sanity: every patch entry describes a same-length, actually-changing edit
for _p in PATCHES:
    assert len(_p["old"]) == len(_p["new"]) and _p["old"] != _p["new"], _p["id"]
    assert _p["off"] == _p["rva"] - PAGE_DELTA, _p["id"]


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
    return " ".join("%02x" % x for x in b)


def sha1(b):
    return hashlib.sha1(b).hexdigest()


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def find_word(data, word):
    """Return all file offsets of the little-endian 32-bit word in data."""
    needle = struct.pack("<I", word)
    hits = []
    start = 0
    while True:
        i = data.find(needle, start)
        if i < 0:
            return hits
        hits.append(i)
        start = i + 1


# ---------------------------------------------------------------------------
# minimal self-contained PE32+ parser (struct only)
# ---------------------------------------------------------------------------
class PE:
    def __init__(self, data, label="<memory>"):
        self.data = bytes(data)
        self.label = label
        check(len(self.data) >= 0x40, "%s: file too short" % label)
        check(self.data[:2] == b"MZ", "%s: no MZ signature" % label)
        self.e_lfanew = u32(self.data, 0x3C)
        check(self.data[self.e_lfanew:self.e_lfanew + 4] == b"PE\0\0",
              "%s: no PE signature at 0x%x" % (label, self.e_lfanew))
        coff = self.e_lfanew + 4
        self.machine = u16(self.data, coff)
        self.nsec = u16(self.data, coff + 2)
        self.opt_size = u16(self.data, coff + 16)
        self.opt = coff + 20
        self.magic = u16(self.data, self.opt)
        check(self.machine == MACHINE,
              "%s: machine 0x%x != ARM64 0xaa64" % (label, self.machine))
        check(self.magic == MAGIC,
              "%s: optional header magic 0x%x != PE32+ 0x20b" % (label, self.magic))
        self.entry = u32(self.data, self.opt + 16)
        self.image_base = u64(self.data, self.opt + 24)
        self.size_image = u32(self.data, self.opt + 56)
        self.size_headers = u32(self.data, self.opt + 60)
        self.cks_off = self.opt + 64
        self.cks = u32(self.data, self.cks_off)
        self.subsystem = u16(self.data, self.opt + 68)
        self.ndirs = u32(self.data, self.opt + 108)
        check(self.ndirs >= 6,
              "%s: too few data directories (%d)" % (label, self.ndirs))
        self.sec_dir_off = self.opt + 112 + 4 * 8   # DataDirectory[4]
        self.sec_off, self.sec_size = struct.unpack_from(
            "<II", self.data, self.sec_dir_off)
        self.secs = []
        so = self.opt + self.opt_size
        for k in range(self.nsec):
            o = so + 40 * k
            name = self.data[o:o + 8].rstrip(b"\0").decode("latin1")
            vs, va, rs, ro = struct.unpack_from("<4I", self.data, o + 8)
            ch = u32(self.data, o + 36)
            self.secs.append(dict(name=name, vs=vs, va=va, rs=rs, ro=ro,
                                  chars=ch, hdr_off=o))

    def sec_named(self, name):
        for s in self.secs:
            if s["name"] == name:
                return s
        return None

    def rva2off(self, rva, n=1):
        for s in self.secs:
            if s["va"] <= rva and (rva - s["va"]) + n <= s["rs"]:
                return s["ro"] + (rva - s["va"])
        return None

    def last_raw_end(self):
        return max(s["ro"] + s["rs"] for s in self.secs)

    def checksum(self, data=None):
        """Standard PE image checksum (independent 16-bit LE sum)."""
        d = bytearray(self.data if data is None else data)
        check(len(d) >= self.cks_off + 4, "checksum: file too short")
        struct.pack_into("<I", d, self.cks_off, 0)
        if len(d) % 2:
            d += b"\0"
        s = 0
        for i in range(0, len(d), 2):
            s += d[i] | (d[i + 1] << 8)
            s = (s & 0xFFFF) + (s >> 16)
        s = (s & 0xFFFF) + (s >> 16)
        return (s + len(d)) & 0xFFFFFFFF


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def parse_args(argv):
    ap = argparse.ArgumentParser(
        description="qcdxkm8250 s4a -> p1b CP ME_INIT diagnostic byte patch "
                    "(unsigned output; no signing/install/device actions).")
    ap.add_argument("--base", default=DEFAULT_BASE,
                    help="read-only base image (default: the declared s4a "
                         "unsigned build)")
    ap.add_argument("--out", default=DEFAULT_OUT,
                    help="output path, must stay inside this workspace "
                         "(default: out/qcdxkm8250-s4a-p1b.unsigned.sys)")
    return ap.parse_args(argv)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main(argv=None):
    args = parse_args(argv)

    base_path = os.path.abspath(args.base)
    out_path = args.out
    if not os.path.isabs(out_path):
        out_path = os.path.join(BASE_DIR, out_path)
    out_path = os.path.normpath(os.path.abspath(out_path))

    # -- path guards: output inside the workspace, never the base itself ----
    real_ws = os.path.realpath(BASE_DIR)
    real_out = os.path.realpath(out_path)
    try:
        inside = os.path.commonpath([real_ws, real_out]) == real_ws
    except ValueError:
        inside = False
    check(inside, "refusing to write outside the workspace: %s" % out_path)
    check(os.path.normcase(real_out) != os.path.normcase(
        os.path.realpath(base_path)), "refusing to overwrite the base image")
    check(not os.path.isdir(out_path), "output path is a directory: %s" % out_path)

    print("=" * 78)
    print("patch_me_init.py - qcdxkm8250 s4a -> p1b CP ME_INIT diagnostic patch")
    print("=" * 78)

    # ---------------- [1] source identity / integrity ---------------------
    print("\n[1] source identity / integrity (base is READ-ONLY)")
    check(os.path.isfile(base_path), "base image not found: %s" % base_path)
    src = open(base_path, "rb").read()
    src_sha1 = sha1(src)
    src_sha256 = sha256(src)
    print("    file   : %s" % base_path)
    print("    size   : 0x%x (%d)" % (len(src), len(src)))
    print("    sha1   : %s" % src_sha1)
    print("    sha256 : %s" % src_sha256)
    check(len(src) == EXPECTED_SIZE,
          "base size 0x%x != expected 0x%x" % (len(src), EXPECTED_SIZE))
    check(src_sha1 == EXPECTED_SHA1,
          "base sha1 %s != expected %s" % (src_sha1, EXPECTED_SHA1))
    check(src_sha256 == EXPECTED_SHA256,
          "base sha256 %s != expected %s" % (src_sha256, EXPECTED_SHA256))
    print("    PASS: base sha1/sha256/size match the declared s4a build")

    # ---------------- [2] PE / section layout -----------------------------
    print("\n[2] PE32+ ARM64 layout")
    pe = PE(src, "base")
    check(pe.e_lfanew == E_LFANEW,
          "e_lfanew 0x%x != 0x%x" % (pe.e_lfanew, E_LFANEW))
    check(pe.nsec == NSEC, "NumberOfSections %d != %d" % (pe.nsec, NSEC))
    check(pe.opt_size == OPT_SIZE,
          "SizeOfOptionalHeader 0x%x != 0x%x" % (pe.opt_size, OPT_SIZE))
    check(pe.image_base == IMAGE_BASE,
          "ImageBase 0x%x != 0x%x" % (pe.image_base, IMAGE_BASE))
    check(pe.size_image == SIZE_OF_IMAGE,
          "SizeOfImage 0x%x != 0x%x" % (pe.size_image, SIZE_OF_IMAGE))
    check(pe.size_headers == SIZE_OF_HEADERS,
          "SizeOfHeaders 0x%x != 0x%x" % (pe.size_headers, SIZE_OF_HEADERS))
    check(pe.subsystem == SUBSYSTEM_NATIVE,
          "Subsystem %d != native (1)" % pe.subsystem)
    check(pe.cks_off == CKS_OFF,
          "CheckSum field file offset 0x%x != 0x%x" % (pe.cks_off, CKS_OFF))
    check(pe.sec_dir_off == SEC_DIR_OFF,
          "security dir file offset 0x%x != 0x%x"
          % (pe.sec_dir_off, SEC_DIR_OFF))
    page = pe.sec_named("PAGE")
    check(page is not None, "no PAGE section")
    print("    machine ARM64 (0xaa64), PE32+ (0x20b), subsystem native (1)")
    print("    ImageBase 0x%x, SizeOfImage 0x%x, %d sections, e_lfanew 0x%x"
          % (pe.image_base, pe.size_image, pe.nsec, pe.e_lfanew))
    print("    CheckSum field @ file 0x%x (current 0x%08x), security dir @ file 0x%x"
          % (pe.cks_off, pe.cks, pe.sec_dir_off))
    print("    PAGE section: RVA 0x%x raw 0x%x size 0x%x -> file = RVA - 0x%x"
          % (page["va"], page["ro"], page["rs"], PAGE_DELTA))

    # ---------------- [3] patch sites: map RVA + verify every old byte -----
    print("\n[3] patch sites: RVA mapping + old bytes/words on the base")
    for p in PATCHES:
        off = pe.rva2off(p["rva"], len(p["old"]))
        check(off is not None, "%s: RVA 0x%x not in raw section data"
              % (p["id"], p["rva"]))
        check(off == p["off"],
              "%s: RVA 0x%x maps to file 0x%x, expected 0x%x"
              % (p["id"], p["rva"], off, p["off"]))
        got = src[p["off"]:p["off"] + len(p["old"])]
        check(got == p["old"],
              "%s: old bytes at file 0x%x are [%s], expected [%s]"
              % (p["id"], p["off"], hx(got), hx(p["old"])))
        w_old = u32(src, p["off"])
        w_new = struct.unpack("<I", p["new"])[0]
        check(w_old == struct.unpack("<I", p["old"])[0],
              "%s: old word mismatch at file 0x%x" % (p["id"], p["off"]))
        hits = find_word(src, w_old)
        print("    %s RVA 0x%06x / file 0x%06x: 0x%08x (%s) -> 0x%08x (%s)"
              % (p["id"], p["rva"], p["off"], w_old, hx(p["old"]),
                 w_new, hx(p["new"])))
        print("        %s" % p["desc"])
        print("        old word occurrences in base image: %d%s"
              % (len(hits), "" if len(hits) == 1 else " (checked by context/offset)"))
    # E1: the literal is 8 bytes; the second dword is padding and must stay 0.
    check(u32(src, PATCHES[0]["off"] + 4) == 0,
          "E1: second dword of the literal is not zero padding")
    # E2 word must be unique image-wide (the 10 other MOVZ #0x56f use other Rd).
    check(len(find_word(src, 0x5280ADEB)) == 1,
          "E2: word 0x5280ADEB is not unique in the base image")
    # E1 word must be unique image-wide too.
    check(len(find_word(src, 0x70C8800C)) == 1,
          "E1: word 0x70C8800C is not unique in the base image")
    # E3 deviation evidence: the task-text encoding does not exist.
    miss = find_word(src, E3_TASK_ENCODING)
    check(not miss,
          "E3 deviation note invalid: word 0x%08x unexpectedly present at %s"
          % (E3_TASK_ENCODING, [hex(x) for x in miss]))
    print("    PASS: all three old byte sequences/words match the base at the exact "
          "expected file offsets")
    print("    E3 DEVIATION (documented, not silent): task-text word 0x%08x "
          "(%s) has 0 hits" % (E3_TASK_ENCODING,
                               hx(struct.pack("<I", E3_TASK_ENCODING))))
    print("        in this base image; the real writer return instruction is "
          "0x910011C0 `add x0,x14,#4`")
    print("        at RVA 0x2b97f8 / file 0x2257f8 (x14 = param_2+0x30), patched "
          "to 0x910001C0 `add x0,x14,#0`")

    # ---------------- [4] certificate / truncation preconditions ----------
    print("\n[4] Authenticode overlay / truncation preconditions")
    last_end = pe.last_raw_end()
    old_sec_dir = src[pe.sec_dir_off:pe.sec_dir_off + 8]
    print("    security dir: cert file offset 0x%x, size 0x%x, end 0x%x; "
          "file size 0x%x" % (pe.sec_off, pe.sec_size,
                              pe.sec_off + pe.sec_size, len(src)))
    print("    last raw section end (max RawPtr+RawSize): 0x%x" % last_end)
    check(pe.sec_off != 0 and pe.sec_size != 0,
          "base has no Authenticode certificate (security directory is empty)")
    check((pe.sec_off, pe.sec_size) == (CERT_OFF, CERT_SIZE),
          "certificate (0x%x, 0x%x) != expected (0x%x, 0x%x)"
          % (pe.sec_off, pe.sec_size, CERT_OFF, CERT_SIZE))
    check(pe.sec_off == last_end,
          "certificate start 0x%x != last raw section end 0x%x"
          % (pe.sec_off, last_end))
    check(pe.sec_off + pe.sec_size == len(src),
          "certificate is not the last thing in the file; refusing to "
          "truncate blindly")
    print("    sec-dir bytes @ file 0x%x: [%s] -> will be zeroed (0,0)"
          % (pe.sec_dir_off, hx(old_sec_dir)))
    print("    PASS: certificate 0x%x..0x%x is the trailing overlay; output will "
          "be truncated to 0x%x" % (pe.sec_off, pe.sec_off + pe.sec_size, OUT_SIZE))

    # ---------------- [5] build the patched image (no file written yet) ---
    print("\n[5] build patched image in memory")
    out = bytearray(src)
    for p in PATCHES:
        out[p["off"]:p["off"] + len(p["new"])] = p["new"]
    out[SEC_DIR_OFF:SEC_DIR_OFF + 8] = b"\0" * 8
    out = out[:OUT_SIZE]
    check(len(out) == OUT_SIZE,
          "built output size 0x%x != 0x%x" % (len(out), OUT_SIZE))
    print("    applied E1/E2/E3, zeroed security directory, truncated to 0x%x"
          % OUT_SIZE)

    # ---------------- [6] PE CheckSum (pefile + independent cross-check) --
    print("\n[6] PE CheckSum")
    import pefile  # local import: only needed here
    old_cks = pe.cks
    base_own = PE(src, "base").checksum()
    check(base_own == old_cks,
          "base stored checksum 0x%08x is not self-consistent (recomputed "
          "0x%08x)" % (old_cks, base_own))
    ope = pefile.PE(data=bytes(out), fast_load=True)
    new_cks = ope.generate_checksum()
    ope.OPTIONAL_HEADER.CheckSum = new_cks
    buf = ope.write()
    check(isinstance(buf, (bytes, bytearray)), "pefile.write() returned no data")
    buf = bytes(buf)
    check(len(buf) == len(out),
          "pefile.write() length 0x%x != 0x%x" % (len(buf), len(out)))
    pdiff = [i for i in range(len(out)) if out[i] != buf[i]]
    check(all(CKS_OFF <= i < CKS_OFF + 4 for i in pdiff),
          "pefile.write() changed bytes outside the CheckSum field: %s"
          % [hex(i) for i in pdiff[:20]])
    out = bytearray(buf)
    own_cks = PE(out, "output").checksum()
    check(own_cks == new_cks,
          "independent checksum 0x%08x != pefile checksum 0x%08x"
          % (own_cks, new_cks))
    check(u32(out, CKS_OFF) == new_cks,
          "output does not store the new checksum")
    print("    CheckSum field @ file 0x%x: 0x%08x -> 0x%08x"
          % (CKS_OFF, old_cks, new_cks))
    print("    PASS: pefile.generate_checksum == independent 16-bit LE sum "
          "== stored field; pefile.write() touched only 0x150..0x153")

    # ---------------- [7] write the artifact (atomic, idempotent) ---------
    print("\n[7] write output")
    out_bytes = bytes(out)
    new_sha1 = sha1(out_bytes)
    new_sha256 = sha256(out_bytes)
    existed = os.path.isfile(out_path)
    old_bytes_on_disk = open(out_path, "rb").read() if existed else None
    idempotent = existed and old_bytes_on_disk == out_bytes
    if idempotent:
        print("    info: output already exists with byte-identical content; "
              "no rewrite needed (idempotent)")
    else:
        out_dir = os.path.dirname(out_path)
        check(out_dir, "cannot determine output directory for %s" % out_path)
        os.makedirs(out_dir, exist_ok=True)
        tmp_path = out_path + ".tmp"
        try:
            with open(tmp_path, "wb") as f:
                f.write(out_bytes)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, out_path)
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
        print("    wrote %s" % out_path)
    print("    output size   : 0x%x (%d)" % (len(out_bytes), len(out_bytes)))
    print("    output sha1   : %s" % new_sha1)
    print("    output sha256 : %s" % new_sha256)

    # ---------------- [8] self-check the written artifact -----------------
    print("\n[8] self-check: written artifact vs base, byte-exact (whitelist)")
    written = open(out_path, "rb").read()
    check(written == out_bytes, "written file differs from the built buffer")
    wpe = PE(written, "output")
    check(len(written) == OUT_SIZE,
          "output size 0x%x != 0x%x" % (len(written), OUT_SIZE))
    check(wpe.machine == MACHINE and wpe.magic == MAGIC,
          "output is not PE32+ ARM64")
    check(wpe.cks_off == CKS_OFF and wpe.sec_dir_off == SEC_DIR_OFF,
          "output header offsets changed unexpectedly")
    check(u32(written, CKS_OFF) == new_cks,
          "output stores a different checksum than computed")
    check(written[SEC_DIR_OFF:SEC_DIR_OFF + 8] == b"\0" * 8,
          "output security directory is not zero")
    check(wpe.sec_off == 0 and wpe.sec_size == 0,
          "output security dir not (0,0): (%d, %d)"
          % (wpe.sec_off, wpe.sec_size))
    check(len(written) == wpe.last_raw_end(),
          "output has an overlay beyond the last raw section end")
    allowed = {}
    for p in PATCHES:
        for k in range(len(p["new"])):
            allowed[p["off"] + k] = (p["id"] + " patch", src[p["off"] + k],
                                     p["new"][k])
    for k in range(4):
        allowed[CKS_OFF + k] = ("PE CheckSum", src[CKS_OFF + k],
                                written[CKS_OFF + k])
    for k in range(8):
        allowed[SEC_DIR_OFF + k] = ("security dir zeroed", src[SEC_DIR_OFF + k], 0)
    diffs = []
    unexpected = []
    for i in range(len(written)):
        if src[i] != written[i]:
            diffs.append(i)
            if i not in allowed:
                unexpected.append(i)
            else:
                label, exp_old, exp_new = allowed[i]
                if src[i] != exp_old or written[i] != exp_new:
                    unexpected.append(i)
    check(not unexpected,
          "unexpected differing bytes at file offsets: %s"
          % ", ".join("0x%x" % o for o in unexpected[:40]))
    check(bool(diffs), "output is byte-identical to base (patch did not apply)")
    for p in PATCHES:
        check(written[p["off"]:p["off"] + len(p["new"])] == p["new"],
              "%s: patched bytes not present at file 0x%x"
              % (p["id"], p["off"]))
    print("    differing bytes vs base: %d (all inside the declared whitelist)"
          % len(diffs))
    for i in diffs:
        print("      0x%07x: %02x -> %02x  (%s)"
              % (i, src[i], written[i], allowed[i][0]))
    check(sha1(open(base_path, "rb").read()) == src_sha1,
          "base image changed during the run")
    print("    PASS: base image still unchanged after the run (sha1 %s)"
          % src_sha1)

    # ---------------- [9] summary -----------------------------------------
    print("\n[9] summary")
    print("    base   : %s" % base_path)
    print("    output : %s" % out_path)
    print("    E1 file 0x225818: 0C 80 C8 70 -> 0B 00 C8 70 (0x70C8800C -> "
          "0x70C8000B)")
    print("    E2 file 0x2256c8: EB AD 80 52 -> EB 2D 80 52 (0x5280ADEB -> "
          "0x52802DEB)")
    print("    E3 file 0x2257f8: C0 11 00 91 -> C0 01 00 91 (0x910011C0 -> "
          "0x910001C0)  [task-text 0x9100D020 absent; documented deviation]")
    print("    sec dir @0x1a0 zeroed; file truncated 0x%x -> 0x%x; checksum "
          "0x%08x -> 0x%08x" % (EXPECTED_SIZE, OUT_SIZE, old_cks, new_cks))
    print("    output sha1   : %s" % new_sha1)
    print("    output sha256 : %s" % new_sha256)
    print("    artifact is UNSIGNED; this tool does not sign, install, flash or "
          "run anything.")
    print("\nPASS: patch_me_init.py completed, output self-checked.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as e:
        print("\nFAIL/REFUSED: %s" % e, file=sys.stderr)
        print("No new output was written (an existing byte-identical output, if "
              "any, is left as is).", file=sys.stderr)
        sys.exit(2)
