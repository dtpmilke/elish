#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
patch_qcpep_lpi.py — prepare an unsigned qcpep8250.sys that delivers LPI
processor notifications (0x22..0x28, plus 0x01) to qcpep while leaving
EnableProcessorManagement=0 and suppressing the SM8150 perf/domain paths.

Source : C:\\elish-pc\\work\\dev\\d3-pep\\qcpep8250.src1216.sys
         (sha1 1216D3CA2B8ABAF065079C6F3CFB5E0F239CE965, signed)
Output : <script dir>\\out\\qcpep8250-lpi.unsigned.sys
         (signature directory zeroed, certificate overlay removed,
          PE checksum recomputed; no Authenticode signature)

Patches
-------
A. RVA 0x215624:  a0 00 00 54  (b.eq 0x140215638)  ->  1f 20 03 d5 (nop)
   With EnableProcessorManagement=0 the original branch stored NULL into
   PEP_INFORMATION.AcceptProcessorNotification ([sp+0x90]).  The fall-through
   stores 0x14007FAB0.  NOP makes the fall-through unconditional.

B. RVA 0x187250 notification table, 16-byte entries
   {ULONG id; ULONG reserved; ULONG64 handler}.  Handlers of non-LPI
   notifications are set to zero, which the dispatcher at 0x7FAB0 treats as
   "not handled" (it checks for NULL before calling; returns 0).

   Each handler qword has an IMAGE_REL_BASED_DIR64 base relocation.  Simply
   zeroing the qword would be unsafe if the image is relocated: the loader
   would add the load delta to 0 and the dispatcher would call a bogus
   pointer.  For every zeroed handler this script also changes the matching
   relocation entry to IMAGE_REL_BASED_ABSOLUTE (0), so the zero survives
   relocation.

C. RVA 0x80B54 in the 0x01 (QUERY_CAPABILITIES) handler:
   60 15 00 54 (b.eq 0x80E00)  ->  ab 00 00 14 (b 0x80E00).
   This forces the capability-only path and skips 0xEC670.  With DisablePCE=0
   (INF and last captured live registry) the original branch falls into
   0xEC670 -> 0xEA8F8 -> 0xEA278 -> 0xEA1D0 -> 0xE9C68 -> 0xF3AE8, i.e. the
   same accessor that faulted at qcpep+0xF3B18.  The 0x01 table handler itself
   is not removed.

D. PE checksum is recomputed.  The Authenticode certificate overlay
   (security directory) is removed exactly as in the previous qcpep patches:
   security directory zeroed, file truncated at the certificate start (which
   is the end of the last raw section).

The literal two-patch variant (without C) is also written to
<out>/qcpep8250-lpi-literal.unsigned.sys for comparison; it is safe only when
DisablePCE=1 (or the value is absent, default 1).

Run (from this directory):
    python -I patch_qcpep_lpi.py

Nothing outside this directory is written; the source file is only read.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys

# ---------------------------------------------------------------------------
# constants
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SRC = r"C:\elish-pc\work\dev\d3-pep\qcpep8250.src1216.sys"
OUT_DIR = os.path.join(BASE_DIR, "out")
OUT = os.path.join(OUT_DIR, "qcpep8250-lpi.unsigned.sys")
OUT_LITERAL = os.path.join(OUT_DIR, "qcpep8250-lpi-literal.unsigned.sys")

EXPECTED_SHA1 = "1216D3CA2B8ABAF065079C6F3CFB5E0F239CE965"
IMAGE_BASE = 0x140000000

NOP_RVA = 0x215624
NOP_OLD = bytes.fromhex("a0 00 00 54")
NOP_NEW = bytes.fromhex("1f 20 03 d5")

# Safety gate for the 0x01 (QUERY_CAPABILITIES) handler.  With DisablePCE=0
# (the value in the current INF and the last captured live registry) the
# handler falls into 0xEC670 -> 0xEA8F8 -> 0xEA278 -> 0xEA1D0 -> 0xE9C68 ->
# 0xF3AE8, i.e. the same perf/domain accessor that faulted at 0xF3B18.
# 0x80B54 is `b.eq 0x80E00` (skip that block when [0x18343F] == 0).  Forcing
# the branch makes 0x01 capabilities-only regardless of DisablePCE.
GATE_RVA = 0x80B54
GATE_OLD = bytes.fromhex("60 15 00 54")   # b.eq 0x140080e00
GATE_NEW = bytes.fromhex("ab 00 00 14")   # b    0x140080e00

TABLE_RVA = 0x187250
TABLE_ENTRIES = 0x2C

# Notification IDs whose handlers stay in place.
KEEP_IDS = [0x01] + list(range(0x22, 0x29))
# Notification IDs whose handlers are removed (all are perf/park/domain/
# feedback paths and none is an LPI notification).
ZERO_IDS = [0x09, 0x0A, 0x0B, 0x0C, 0x0E, 0x11,
            0x17, 0x18, 0x19, 0x1A,
            0x1F, 0x20, 0x21,
            0x29, 0x2A, 0x2B]

# Expected source handlers, so a wrong source file / wrong table is caught.
EXPECTED_HANDLERS = {
    0x01: 0x140080AE0,
    0x09: 0x1400ED5D0,
    0x0A: 0x1400ED300,
    0x0B: 0x1400ECAE0,
    0x0C: 0x1400ECB20,
    0x0E: 0x1400EEE60,
    0x11: 0x140080E80,
    0x17: 0x140035D30,
    0x18: 0x14002A750,
    0x19: 0x14002AA10,
    0x1A: 0x14002AB90,
    0x1F: 0x1400ED870,
    0x20: 0x1400ED780,
    0x21: 0x1400ED8F0,
    0x22: 0x14007FEB0,
    0x23: 0x14007FEE0,
    0x24: 0x1400801D0,
    0x25: 0x140080750,
    0x26: 0x140080920,
    0x27: 0x140080450,
    0x28: 0x1400805D0,
    0x29: 0x1400ED9A0,
    0x2A: 0x1400EDBE0,
    0x2B: 0x1400EDCF0,
}

# Notification names for the report / console (WDK pep_x.h).
NOTIFY_NAME = {
    0x01: "PEP_NOTIFY_PPM_QUERY_CAPABILITIES",
    0x09: "PEP_NOTIFY_PPM_QUERY_FEEDBACK_COUNTERS",
    0x0A: "PEP_NOTIFY_PPM_FEEDBACK_READ",
    0x0B: "PEP_NOTIFY_PPM_QUERY_PERF_CAPABILITIES",
    0x0C: "PEP_NOTIFY_PPM_PERF_CONSTRAINTS",
    0x0E: "PEP_NOTIFY_PPM_PARK_SELECTION",
    0x11: "PEP_NOTIFY_PPM_QUERY_LP_SETTINGS",
    0x17: "PEP_NOTIFY_PPM_QUERY_PLATFORM_STATE_RESIDENCIES",
    0x18: "PEP_NOTIFY_PPM_QUERY_VETO_REASONS",
    0x19: "PEP_NOTIFY_PPM_QUERY_VETO_REASON",
    0x1A: "PEP_NOTIFY_PPM_ENUMERATE_BOOT_VETOES",
    0x1F: "PEP_NOTIFY_PPM_PARK_SELECTION_V2",
    0x20: "PEP_NOTIFY_PPM_PARK_MASK",
    0x21: "PEP_NOTIFY_PPM_PERF_CHECK_COMPLETE",
    0x22: "PEP_NOTIFY_PPM_LPI_SUPPORTED",
    0x23: "PEP_NOTIFY_PPM_LPI_PROCESSOR_STATES",
    0x24: "PEP_NOTIFY_PPM_LPI_COORDINATED_STATES",
    0x25: "PEP_NOTIFY_PPM_LPI_PRE_EXECUTE",
    0x26: "PEP_NOTIFY_PPM_LPI_COMPLETE",
    0x27: "PEP_NOTIFY_PPM_ENTER_SYSTEM_STATE",
    0x28: "PEP_NOTIFY_PPM_RESUME_FROM_SYSTEM_STATE",
    0x29: "PEP_NOTIFY_PPM_QUERY_DISCRETE_PERF_STATES",
    0x2A: "PEP_NOTIFY_PPM_QUERY_DOMAIN_INFO",
    0x2B: "PEP_NOTIFY_PPM_PERF_SET_STATE",
}

DISASM_RE = re.compile(r"^\s*([0-9a-fA-F]+):\s+([0-9a-fA-F]{8})\s+(\S+)\s*(.*)$")


# ---------------------------------------------------------------------------
# small helpers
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


def va(rva):
    return IMAGE_BASE + rva


def rva_of_va(address):
    return address - IMAGE_BASE


# ---------------------------------------------------------------------------
# PE parsing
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
        check(self.machine == 0xAA64, f"{label}: machine {self.machine:#x} != ARM64 0xaa64")
        check(self.magic == 0x20B, f"{label}: magic {self.magic:#x} != PE32+ 0x20b")
        self.image_base = u64(self.data, self.opt + 24)
        check(self.image_base == IMAGE_BASE,
              f"{label}: ImageBase {self.image_base:#x} != {IMAGE_BASE:#x}")
        self.entry = u32(self.data, self.opt + 16)
        self.size_image = u32(self.data, self.opt + 56)
        self.cks_off = self.opt + 64
        self.cks = u32(self.data, self.cks_off)
        self.ndirs = u32(self.data, self.opt + 108)
        check(self.ndirs >= 6, f"{label}: too few data directories ({self.ndirs})")
        self.sec_dir_off = self.opt + 112 + 4 * 8
        self.sec_off, self.sec_size = struct.unpack_from("<II", self.data, self.sec_dir_off)
        self.secs = []
        so = self.opt + self.opt_size
        for k in range(self.nsec):
            o = so + 40 * k
            name = self.data[o:o + 8].rstrip(b"\0").decode("latin1")
            vs = u32(self.data, o + 8)
            vaddr = u32(self.data, o + 12)
            rs = u32(self.data, o + 16)
            ro = u32(self.data, o + 20)
            self.secs.append(dict(name=name, vs=vs, va=vaddr, rs=rs, ro=ro))

    def rva2off(self, rva, n=1):
        for s in self.secs:
            if s["va"] <= rva and (rva - s["va"]) + n <= s["rs"]:
                check(rva - s["va"] < s["vs"] or n <= s["rs"],
                      f"RVA {rva:#x} outside VirtualSize of {s['name']}")
                return s["ro"] + (rva - s["va"])
        return None

    def off2rva(self, off):
        for s in self.secs:
            if s["ro"] <= off < s["ro"] + s["rs"]:
                return s["va"] + (off - s["ro"])
        return None

    def sec_of(self, rva):
        for s in self.secs:
            if s["va"] <= rva < s["va"] + max(s["vs"], s["rs"]):
                return s
        return None

    def checksum(self, data=None):
        d = bytearray(self.data if data is None else data)
        orig_len = len(d)
        if len(d) < self.cks_off + 4:
            raise Fail("checksum: file too short")
        struct.pack_into("<I", d, self.cks_off, 0)
        if len(d) % 2:
            d += b"\0"
        s = 0
        for i in range(0, len(d), 2):
            s += d[i] | (d[i + 1] << 8)
            s = (s & 0xFFFF) + (s >> 16)
        s = (s & 0xFFFF) + (s >> 16)
        return (s + orig_len) & 0xFFFFFFFF

    def relocs(self):
        """Return (directory RVA/size, list of (rva, type, entry_file_offset))."""
        rva, size = struct.unpack_from("<II", self.data, self.opt + 112 + 5 * 8)
        if rva == 0 or size == 0:
            return (rva, size), []
        off = self.rva2off(rva, size)
        check(off is not None, f"reloc directory RVA {rva:#x} is not in a raw section")
        end = off + size
        out = []
        o = off
        while o < end:
            check(o + 8 <= end, "reloc: truncated block header")
            page, block_size = struct.unpack_from("<II", self.data, o)
            check(block_size >= 8 and block_size % 4 == 0,
                  f"reloc: bad block size {block_size:#x} at {o:#x}")
            check(o + block_size <= end, "reloc: block past directory")
            n = (block_size - 8) // 2
            for k in range(n):
                eo = o + 8 + 2 * k
                word = u16(self.data, eo)
                typ = word >> 12
                roff = word & 0x0FFF
                out.append((page + roff, typ, eo))
            o += block_size
        return (rva, size), out


# ---------------------------------------------------------------------------
# disassembly
# ---------------------------------------------------------------------------
def find_objdump():
    for cand in (shutil.which("llvm-objdump"),
                 r"C:\Program Files\LLVM\bin\llvm-objdump.exe"):
        if cand and os.path.isfile(cand):
            return cand
    raise Fail("llvm-objdump not found (PATH or C:\\Program Files\\LLVM\\bin)")


OBJDUMP = None


def disasm(path, start_rva, end_rva):
    """Return {rva: (raw_hex, mnemonic, operands)} for a small VA range."""
    global OBJDUMP
    if OBJDUMP is None:
        OBJDUMP = find_objdump()
    cmd = [OBJDUMP, "-d", "--triple=aarch64-windows",
           f"--start-address={va(start_rva):#x}",
           f"--stop-address={va(end_rva):#x}", path]
    p = subprocess.run(cmd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    check(p.returncode == 0, f"llvm-objdump failed: {p.stderr.strip()}")
    out = {}
    for line in p.stdout.splitlines():
        m = DISASM_RE.match(line)
        if not m:
            continue
        addr = int(m.group(1), 16)
        if not (va(start_rva) <= addr < va(end_rva)):
            continue
        out[addr - IMAGE_BASE] = (m.group(2).lower(), m.group(3), m.group(4).strip())
    check(out, f"llvm-objdump produced no instructions for {start_rva:#x}..{end_rva:#x}")
    return out


def expect(dis, rva, mnemonic, *ops_substrings):
    check(rva in dis, f"disasm: no instruction at RVA {rva:#x}")
    raw, mn, ops = dis[rva]
    check(mn == mnemonic, f"disasm RVA {rva:#x}: mnemonic {mn!r} != {mnemonic!r} (ops {ops!r})")
    for sub in ops_substrings:
        check(sub.lower() in ops.lower(),
              f"disasm RVA {rva:#x}: {ops!r} does not contain {sub!r}")
    return raw, mn, ops


def disasm_text(path, start_rva, end_rva):
    global OBJDUMP
    if OBJDUMP is None:
        OBJDUMP = find_objdump()
    cmd = [OBJDUMP, "-d", "--triple=aarch64-windows",
           f"--start-address={va(start_rva):#x}",
           f"--stop-address={va(end_rva):#x}", path]
    p = subprocess.run(cmd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    check(p.returncode == 0, f"llvm-objdump failed: {p.stderr.strip()}")
    return p.stdout


# ---------------------------------------------------------------------------
# AArch64 decoding for whole-image reference scans
# ---------------------------------------------------------------------------
def decode_adrp(w, pc_rva):
    if (w & 0x9F000000) != 0x90000000:
        return None
    rd = w & 0x1F
    immlo = (w >> 29) & 0x3
    immhi = (w >> 5) & 0x7FFFF
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= 1 << 21
    return rd, (pc_rva & ~0xFFF) + (imm << 12)


def decode_add_imm(w):
    if (w & 0x7F000000) != 0x11000000:
        return None
    rd = w & 0x1F
    rn = (w >> 5) & 0x1F
    imm12 = (w >> 10) & 0xFFF
    shift = (w >> 22) & 0x3
    if shift != 0:
        return None
    return rd, rn, imm12


def scan_adrp(pe):
    """Return list of (rva, rd, target) for every ADRP in code sections."""
    out = []
    for s in pe.secs:
        if s["name"] not in (".text", "PAGE", "INIT"):
            continue
        for rva in range(s["va"], s["va"] + s["vs"], 4):
            off = pe.rva2off(rva, 4)
            w = u32(pe.data, off)
            d = decode_adrp(w, rva)
            if d:
                out.append((rva, d[0], d[1]))
    return out


def scan_adrp_add(pe, page, imm):
    """Return list of ADD RVAs where ADRP page + ADD imm builds page+imm."""
    out = []
    for s in pe.secs:
        if s["name"] not in (".text", "PAGE", "INIT"):
            continue
        end = s["va"] + s["vs"]
        for rva in range(s["va"], end, 4):
            off = pe.rva2off(rva, 4)
            d = decode_adrp(u32(pe.data, off), rva)
            if not d or d[1] != page:
                continue
            rd = d[0]
            for j in range(1, 5):
                rva2 = rva + 4 * j
                if rva2 + 4 > end:
                    break
                off2 = pe.rva2off(rva2, 4)
                a = decode_add_imm(u32(pe.data, off2))
                if a and a[0] == rd and a[1] == rd and a[2] == imm:
                    out.append(rva2)
    return out


# ---------------------------------------------------------------------------
# patch helpers
# ---------------------------------------------------------------------------
def read_table(pe):
    off = pe.rva2off(TABLE_RVA, TABLE_ENTRIES * 16)
    check(off is not None, f"table RVA {TABLE_RVA:#x} is not in a raw section")
    rows = []
    for nid in range(TABLE_ENTRIES):
        er = TABLE_RVA + nid * 16
        eo = off + nid * 16
        eid, res, handler = struct.unpack_from("<IIQ", pe.data, eo)
        rows.append(dict(id=nid, entry_rva=er, entry_off=eo,
                         id_field=eid, reserved=res, handler=handler))
    return rows


def table_text(rows):
    lines = [f"{'id':>4}  {'entry_rva':>10}  {'entry_off':>10}  {'id_field':>8}  "
             f"{'reserved':>8}  {'handler':>18}  handler_rva  note"]
    for r in rows:
        h = r["handler"]
        hrva = h - IMAGE_BASE if IMAGE_BASE <= h < IMAGE_BASE + 0x240000 else None
        note = "KEEP" if r["id"] in KEEP_IDS else ("ZERO" if r["id"] in ZERO_IDS else "")
        lines.append(f"{r['id']:#04x}  {r['entry_rva']:#10x}  {r['entry_off']:#10x}  "
                     f"{r['id_field']:#8x}  {r['reserved']:#8x}  {h:#018x}  "
                     f"{(hrva if hrva is not None else -1):#12x}  {note}")
    return "\n".join(lines)


def reloc_text(pe, relocs):
    lines = [f"{'rva':>10}  {'type':>4}  {'entry_off':>10}  note"]
    for rva, typ, eo in relocs:
        if TABLE_RVA <= rva < TABLE_RVA + TABLE_ENTRIES * 16:
            note = "handler qword" if (rva - TABLE_RVA) % 16 == 8 else "table"
            lines.append(f"{rva:#10x}  {typ:#4x}  {eo:#10x}  {note}")
    return "\n".join(lines)


def diff_ranges(old, new):
    """Yield (offset, old_bytes, new_bytes) of maximal differing runs."""
    n = min(len(old), len(new))
    i = 0
    while i < n:
        if old[i] != new[i]:
            j = i + 1
            while j < n and old[j] != new[j]:
                j += 1
            yield i, old[i:j], new[i:j]
            i = j
        else:
            i += 1


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    print("=" * 78)
    print("qcpep-lpi patch: qcpep8250.sys")
    print("=" * 78)

    check(os.path.isfile(SRC), f"source not found: {SRC}")
    os.makedirs(OUT_DIR, exist_ok=True)
    src = open(SRC, "rb").read()
    src_sha1 = hashlib.sha1(src).hexdigest().upper()
    print(f"source : {SRC}")
    print(f"size   : {len(src)} ({len(src):#x})")
    print(f"sha1   : {src_sha1}")
    check(src_sha1 == EXPECTED_SHA1,
          f"source sha1 {src_sha1} != expected {EXPECTED_SHA1}")

    pe = PE(src, "source")
    print(f"machine: {pe.machine:#x} (ARM64)  ImageBase: {pe.image_base:#x}")
    print(f"checksum stored {pe.cks:#010x}  computed {pe.checksum():#010x}")
    check(pe.cks == pe.checksum(), "source PE checksum does not validate")
    print(f"security dir: file off {pe.sec_off:#x} size {pe.sec_size:#x}; "
          f"cert end {pe.sec_off + pe.sec_size:#x}; file {len(src):#x}")
    check(pe.sec_off != 0 and pe.sec_size != 0, "source has no Authenticode certificate")
    last_end = max(s["ro"] + s["rs"] for s in pe.secs)
    check(pe.sec_off == last_end,
          f"certificate starts at {pe.sec_off:#x}, last raw section ends at {last_end:#x}")
    check(pe.sec_off + pe.sec_size == len(src),
          "certificate is not the last thing in the file; refusing to truncate blindly")

    # ---------------- patch A: NOP the EPM branch ----------------
    print("\n[A] RVA 0x215624: b.eq (EPM==0 -> NULL callback) -> nop")
    nop_off = pe.rva2off(NOP_RVA, 4)
    check(nop_off is not None, f"RVA {NOP_RVA:#x} is not in a raw section")
    cur = src[nop_off:nop_off + 4]
    check(cur == NOP_OLD, f"RVA {NOP_RVA:#x}: bytes {hx(cur)} != {hx(NOP_OLD)}")

    before = disasm(SRC, 0x215580, 0x215670)
    expect(before, 0x2155A0, "strh", "#0x80")      # PEP_INFORMATION.Version = 2
    expect(before, 0x2155A8, "strh", "#0x82")      # PEP_INFORMATION.Size = 0x20
    expect(before, 0x2155B4, "str", "#0x88")       # AcceptDeviceNotification
    expect(before, 0x215604, "str", "#0x6c")       # default EPM = 1
    expect(before, 0x215618, "bl", "0x1400dd970")  # registry read
    expect(before, 0x21561C, "ldr", "#0x6c")       # read EPM
    expect(before, 0x215620, "cmp", "#0x0")
    expect(before, 0x215624, "b.eq", "0x140215638")
    expect(before, 0x215628, "adrp", "0x14007f000")
    expect(before, 0x21562C, "add", "#0xab0")      # 0x14007FAB0
    expect(before, 0x215630, "str", "#0x78")
    expect(before, 0x215634, "b", "0x140215640")
    expect(before, 0x215638, "mov", "#0x0")
    expect(before, 0x21563C, "str", "#0x78")
    expect(before, 0x215640, "ldr", "#0x78")
    expect(before, 0x215644, "str", "#0x90")       # PEP_INFORMATION+0x10
    expect(before, 0x215660, "add", "sp, #0x80")   # PEP_INFORMATION base
    expect(before, 0x21566C, "blr", "x8")          # PepSetInformation/PepRegister

    # Exactly one ADRP to the 0x14007F000 page in the whole image.
    adrps = scan_adrp(pe)
    cb_refs = [r for r, rd, t in adrps if t == 0x7F000]
    print(f"    ADRP refs to 0x14007F000 page: {[hex(x) for x in cb_refs]}")
    check(cb_refs == [0x215628],
          f"expected exactly one ADRP to 0x14007F000 at 0x215628, got {cb_refs}")

    # The dispatcher must be the only place that builds table base 0x187250.
    table_refs = scan_adrp_add(pe, 0x187000, 0x250)
    print(f"    ADRP+ADD refs to table 0x187250: {[hex(x) for x in table_refs]}")
    check(table_refs == [0x7FAF4, 0x7FB28, 0x7FC98],
          f"unexpected table base references: {[hex(x) for x in table_refs]}")

    # ---------------- dispatcher safety ----------------
    print("\n[B] dispatcher 0x7FAB0: NULL handler must return 0 without a call")
    disp = disasm(SRC, 0x7FAE0, 0x7FD00)
    expect(disp, 0x7FAE8, "mov", "#0x10")          # id * 16
    expect(disp, 0x7FAEC, "mul")
    expect(disp, 0x7FAF0, "adrp", "0x140187000")
    expect(disp, 0x7FAF4, "add", "#0x250")
    expect(disp, 0x7FAF8, "add", "x9")
    expect(disp, 0x7FAFC, "add", "#0x8")
    expect(disp, 0x7FB00, "ldr")
    expect(disp, 0x7FB04, "cmp", "#0x0")           # handler == NULL?
    expect(disp, 0x7FB08, "b.ne", "0x14007fb14")
    expect(disp, 0x7FB0C, "mov", "#0x0")           # return 0
    expect(disp, 0x7FB10, "b", "0x14007fcd0")
    expect(disp, 0x7FB30, "ldr", "w9")
    expect(disp, 0x7FB38, "cmp", "w8, w9")
    expect(disp, 0x7FB3C, "b.eq", "0x14007fc84")
    expect(disp, 0x7FCA4, "ldr", "x8")
    expect(disp, 0x7FCB8, "blr", "x8")
    expect(disp, 0x7FCCC, "mov", "#0x1")           # handled -> TRUE

    # ---------------- table checks ----------------
    print("\n[C] notification table 0x187250")
    rows = read_table(pe)
    for r in rows:
        check(r["id_field"] == r["id"],
              f"table id {r['id']:#x}: id_field {r['id_field']:#x} mismatch")
        if r["id"] in EXPECTED_HANDLERS:
            check(r["handler"] == EXPECTED_HANDLERS[r["id"]],
                  f"table id {r['id']:#x}: handler {r['handler']:#x} != "
                  f"expected {EXPECTED_HANDLERS[r['id']]:#x}")
        else:
            check(r["handler"] == 0,
                  f"table id {r['id']:#x}: unexpected handler {r['handler']:#x}")
    print(f"    entries checked: {len(rows)}; "
          f"keep {len(KEEP_IDS)}, zero {len(ZERO_IDS)}")

    # ---------------- relocations ----------------
    print("\n[D] base relocations for handler qwords")
    (rel_rva, rel_size), relocs = pe.relocs()
    print(f"    .reloc dir RVA {rel_rva:#x} size {rel_size:#x}; entries {len(relocs)}")
    rel_by_rva = {}
    for rva, typ, eo in relocs:
        # A block may contain IMAGE_REL_BASED_ABSOLUTE padding at page+0.
        # Keep the meaningful (non-zero) entry if the RVA is duplicated.
        if rva not in rel_by_rva or (rel_by_rva[rva][0] == 0 and typ != 0):
            rel_by_rva[rva] = (typ, eo)

    zero_relocs = {}
    for nid in ZERO_IDS:
        hrva = TABLE_RVA + nid * 16 + 8
        check(hrva in rel_by_rva, f"id {nid:#x}: no relocation for handler qword {hrva:#x}")
        typ, eo = rel_by_rva[hrva]
        check(typ == 0xA, f"id {nid:#x}: relocation type {typ:#x} != DIR64 (0xa)")
        zero_relocs[nid] = eo
    for nid in KEEP_IDS:
        hrva = TABLE_RVA + nid * 16 + 8
        check(hrva in rel_by_rva, f"kept id {nid:#x}: no relocation for {hrva:#x}")
        typ, _ = rel_by_rva[hrva]
        check(typ == 0xA, f"kept id {nid:#x}: relocation type {typ:#x} != DIR64")

    # ---------------- build output ----------------
    print("\n[E] applying patches")
    out = bytearray(src)

    # A: NOP
    out[nop_off:nop_off + 4] = NOP_NEW
    print(f"    0x{NOP_RVA:06x} (file 0x{nop_off:06x}): {hx(NOP_OLD)} -> {hx(NOP_NEW)}")

    # B1: zero handlers
    changes = []
    changes.append(dict(file_off=nop_off, rva=NOP_RVA, old=NOP_OLD, new=NOP_NEW,
                        desc="b.eq -> nop (always install AcceptProcessorNotification)"))
    for nid in ZERO_IDS:
        r = rows[nid]
        ho = r["entry_off"] + 8
        old = u64(out, ho)
        check(old == EXPECTED_HANDLERS[nid], f"id {nid:#x}: handler changed before patch")
        out[ho:ho + 8] = b"\0" * 8
        changes.append(dict(file_off=ho, rva=r["entry_rva"] + 8,
                            old=struct.pack("<Q", old), new=b"\0" * 8,
                            desc=f"table id {nid:#x} handler -> NULL"))
        print(f"    table id {nid:#x} handler 0x{old:016x} -> 0 "
              f"(RVA 0x{r['entry_rva']+8:06x}, file 0x{ho:06x})")

    # B2: mark the corresponding DIR64 relocations ABSOLUTE
    for nid in ZERO_IDS:
        eo = zero_relocs[nid]
        oldw = u16(out, eo)
        check((oldw >> 12) == 0xA, f"id {nid:#x}: reloc word {oldw:#06x} is not DIR64")
        neww = oldw & 0x0FFF
        struct.pack_into("<H", out, eo, neww)
        changes.append(dict(file_off=eo, rva=rows[nid]["entry_rva"] + 8,
                            old=struct.pack("<H", oldw), new=struct.pack("<H", neww),
                            desc=f"table id {nid:#x} relocation DIR64 -> ABSOLUTE"))
        print(f"    reloc id {nid:#x}: 0x{oldw:04x} -> 0x{neww:04x} (file 0x{eo:06x})")

    # C: strip signature and truncate at certificate start
    check(pe.sec_off == last_end, "internal: cert start changed")
    new_len = pe.sec_off
    check(new_len <= len(out), "internal: cert start > file size")
    out = out[:new_len]
    old_sec = src[pe.sec_dir_off:pe.sec_dir_off + 8]
    out[pe.sec_dir_off:pe.sec_dir_off + 8] = b"\0" * 8
    changes.append(dict(file_off=pe.sec_dir_off, rva=None,
                        old=old_sec, new=b"\0" * 8,
                        desc="Security directory (file offset/size) -> 0"))
    print(f"    certificate {pe.sec_off:#x}..{pe.sec_off+pe.sec_size:#x} removed; "
          f"security dir zeroed at file 0x{pe.sec_dir_off:x}")

    # C2: safety gate in the 0x01 handler.  Keep a literal copy first.
    lit = bytearray(out)
    lit_cks = PE(lit, "literal").checksum()
    struct.pack_into("<I", lit, pe.cks_off, lit_cks)
    with open(OUT_LITERAL, "wb") as f:
        f.write(lit)
    print(f"    literal variant: {OUT_LITERAL}  checksum 0x{lit_cks:08x}")

    gate_off = pe.rva2off(GATE_RVA, 4)
    check(gate_off is not None, f"gate RVA {GATE_RVA:#x} is not in a raw section")
    check(out[gate_off:gate_off + 4] == GATE_OLD,
          f"gate RVA {GATE_RVA:#x}: bytes {hx(out[gate_off:gate_off+4])} != {hx(GATE_OLD)}")
    out[gate_off:gate_off + 4] = GATE_NEW
    changes.append(dict(file_off=gate_off, rva=GATE_RVA,
                        old=GATE_OLD, new=GATE_NEW,
                        desc="0x01 handler: force capability-only path "
                             "(b.eq -> b 0x80E00; skips EC670 perf/domain init)"))
    print(f"    0x01 gate 0x{GATE_RVA:06x} (file 0x{gate_off:06x}): "
          f"{hx(GATE_OLD)} -> {hx(GATE_NEW)}")

    # D: checksum (after all code/data patches and truncation)
    old_cks = u32(out, pe.cks_off)
    new_cks = PE(out, "unsigned").checksum()
    struct.pack_into("<I", out, pe.cks_off, new_cks)
    changes.append(dict(file_off=pe.cks_off, rva=None,
                        old=struct.pack("<I", old_cks), new=struct.pack("<I", new_cks),
                        desc="PE CheckSum"))
    print(f"    PE CheckSum 0x{old_cks:08x} -> 0x{new_cks:08x}")

    # ---------------- verify output ----------------
    print("\n[F] verifying output")
    ope = PE(out, "output")
    check(len(out) == new_len, "output length mismatch")
    check(ope.cks == ope.checksum(), "output PE checksum does not validate")
    check(ope.sec_off == 0 and ope.sec_size == 0, "output security directory is not zero")
    check(open(SRC, "rb").read() == src, "source file changed during run")

    out_rows = read_table(ope)
    for nid in ZERO_IDS:
        check(out_rows[nid]["handler"] == 0, f"output id {nid:#x}: handler not zero")
    for nid in KEEP_IDS:
        check(out_rows[nid]["handler"] == EXPECTED_HANDLERS[nid],
              f"output id {nid:#x}: kept handler changed")
    print("    table: zeroed ids are 0; LPI ids and 0x01 are unchanged")

    (orel_rva, orel_size), orel = ope.relocs()
    orel_map = {r: (t, eo) for r, t, eo in orel if TABLE_RVA <= r < TABLE_RVA + TABLE_ENTRIES * 16}
    for nid in ZERO_IDS:
        hrva = TABLE_RVA + nid * 16 + 8
        check(orel_map[hrva][0] == 0, f"output id {nid:#x}: relocation not ABSOLUTE")
    for nid in KEEP_IDS:
        hrva = TABLE_RVA + nid * 16 + 8
        check(orel_map[hrva][0] == 0xA, f"output id {nid:#x}: kept reloc not DIR64")
    print("    relocations: zeroed qwords are ABSOLUTE; kept qwords remain DIR64")

    after = None
    # Disassemble a temporary copy before writing the final output.
    tmp = os.path.join(OUT_DIR, "_verify_tmp.sys")
    with open(tmp, "wb") as f:
        f.write(out)
    try:
        after = disasm(tmp, 0x215580, 0x215670)
        expect(after, 0x215624, "nop")
        expect(after, 0x215628, "adrp", "0x14007f000")
        expect(after, 0x21562C, "add", "#0xab0")
        expect(after, 0x215644, "str", "#0x90")
        expect(after, 0x215660, "add", "sp, #0x80")
        expect(after, 0x21566C, "blr", "x8")
        gate_dis = disasm(tmp, 0x80B40, 0x80B70)
        expect(gate_dis, 0x80B50, "cmp", "#0x0")
        expect(gate_dis, 0x80B54, "b", "0x140080e00")
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    print("    disassembly: 0x215624 is nop; 0x14007FAB0 still reaches PEP_INFORMATION+0x10")
    print("    disassembly: 0x01 handler 0x80B54 is unconditional b 0x80E00 "
          "(capability-only path)")

    # diff: only the intended offsets may differ
    expected = {}
    for c in changes:
        for k in range(len(c["old"])):
            off = c["file_off"] + k
            check(off not in expected, f"overlapping planned change at file 0x{off:x}")
            expected[off] = (c["old"][k], c["new"][k])

    unexpected = []
    for i in range(new_len):
        if i >= len(src):
            unexpected.append((i, None, out[i]))
            continue
        if src[i] == out[i]:
            continue
        if i in expected and expected[i] == (src[i], out[i]):
            continue
        # The checksum field was planned, but its old value is read after the
        # other patches; accept any change inside the planned checksum range.
        if pe.cks_off <= i < pe.cks_off + 4:
            continue
        unexpected.append((i, src[i], out[i]))
    check(not unexpected,
          "unexpected differences: " + ", ".join(f"0x{o:x}" for o, _, _ in unexpected[:20]))

    # ---------------- write artifacts ----------------
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(OUT, "wb") as f:
        f.write(out)
    out_sha1 = hashlib.sha1(out).hexdigest().upper()
    print(f"\noutput : {OUT}")
    print(f"size   : {len(out)} ({len(out):#x})")
    print(f"sha1   : {out_sha1}")

    # cross-check with pefile if available
    try:
        import pefile  # type: ignore
        pf = pefile.PE(data=bytes(out))
        pf_cks = pf.generate_checksum()
        check(pf_cks == new_cks, f"pefile checksum {pf_cks:#x} != {new_cks:#x}")
        print(f"pefile checksum: 0x{pf_cks:08x} (match)")
    except ImportError:
        print("pefile not installed; cross-check skipped")
    except Exception as e:  # noqa: BLE001
        print(f"pefile cross-check failed: {e}")
        raise

    # artifacts
    with open(os.path.join(OUT_DIR, "changes.txt"), "w", encoding="utf-8") as f:
        f.write(f"source: {SRC}\n")
        f.write(f"source sha1: {src_sha1}\n")
        f.write(f"output: {OUT}\n")
        f.write(f"output sha1: {out_sha1}\n")
        f.write(f"output size: {len(out)} ({len(out):#x})\n")
        f.write(f"0x01 safety gate: ENABLED (0x{GATE_RVA:x})\n")
        f.write(f"literal variant (no gate): {OUT_LITERAL}\n")
        f.write("\nfile_off   rva        size  old -> new  description\n")
        for c in changes:
            rva_s = f"{c['rva']:#010x}" if c["rva"] is not None else "        - "
            f.write(f"0x{c['file_off']:08x} {rva_s} {len(c['old']):4d}  "
                    f"{hx(c['old'])} -> {hx(c['new'])}  {c['desc']}\n")
        f.write(f"\ncertificate overlay removed: 0x{pe.sec_off:x}..0x{pe.sec_off+pe.sec_size:x} "
                f"({pe.sec_size} bytes)\n")

    with open(os.path.join(OUT_DIR, "table_before.txt"), "w", encoding="utf-8") as f:
        f.write(table_text(rows) + "\n")
    with open(os.path.join(OUT_DIR, "table_after.txt"), "w", encoding="utf-8") as f:
        f.write(table_text(out_rows) + "\n")
    with open(os.path.join(OUT_DIR, "reloc_before.txt"), "w", encoding="utf-8") as f:
        f.write(reloc_text(pe, relocs) + "\n")
    with open(os.path.join(OUT_DIR, "reloc_after.txt"), "w", encoding="utf-8") as f:
        f.write(reloc_text(ope, orel) + "\n")
    with open(os.path.join(OUT_DIR, "disasm_before_2155e0.txt"), "w", encoding="utf-8") as f:
        f.write(disasm_text(SRC, 0x215580, 0x215670))
    with open(os.path.join(OUT_DIR, "disasm_after_2155e0.txt"), "w", encoding="utf-8") as f:
        f.write(disasm_text(OUT, 0x215580, 0x215670))
    with open(os.path.join(OUT_DIR, "disasm_dispatcher.txt"), "w", encoding="utf-8") as f:
        f.write(disasm_text(SRC, 0x7FAE0, 0x7FD00))
    with open(os.path.join(OUT_DIR, "disasm_gate_01.txt"), "w", encoding="utf-8") as f:
        f.write(disasm_text(OUT, 0x80B40, 0x80B70))

    summary = {
        "source": SRC,
        "source_sha1": src_sha1,
        "output": OUT,
        "output_sha1": out_sha1,
        "output_size": len(out),
        "pe_checksum": new_cks,
        "nop_rva": NOP_RVA,
        "zero_ids": ZERO_IDS,
        "keep_ids": KEEP_IDS,
        "gate_01": True,
        "gate_rva": GATE_RVA,
        "literal_output": OUT_LITERAL,
        "changes": [
            dict(file_off=c["file_off"], rva=c["rva"],
                 old=c["old"].hex(), new=c["new"].hex(), desc=c["desc"])
            for c in changes
        ],
        "cert_removed": [pe.sec_off, pe.sec_size],
    }
    with open(os.path.join(OUT_DIR, "patch.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    with open(os.path.join(OUT_DIR, "qcpep8250-lpi.unsigned.sys.sha1"), "w",
              encoding="ascii") as f:
        f.write(f"{out_sha1}  qcpep8250-lpi.unsigned.sys\n")
    lit_sha1 = hashlib.sha1(open(OUT_LITERAL, "rb").read()).hexdigest().upper()
    with open(os.path.join(OUT_DIR, "qcpep8250-lpi-literal.unsigned.sys.sha1"), "w",
              encoding="ascii") as f:
        f.write(f"{lit_sha1}  qcpep8250-lpi-literal.unsigned.sys\n")
    print(f"\nliteral variant (no 0x01 gate): {OUT_LITERAL}")
    print(f"literal sha1: {lit_sha1}")

    print(f"\nchanges written to {os.path.join(OUT_DIR, 'changes.txt')}")
    print(f"table dumps: table_before.txt / table_after.txt")
    print(f"reloc dumps: reloc_before.txt / reloc_after.txt")
    print(f"disasm     : disasm_before_2155e0.txt / disasm_after_2155e0.txt / "
          f"disasm_dispatcher.txt / disasm_gate_01.txt")
    print("\nOK")


if __name__ == "__main__":
    try:
        main()
    except Fail as e:
        print(f"\nFAIL: {e}", file=sys.stderr)
        sys.exit(1)
