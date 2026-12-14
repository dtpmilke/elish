#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_qa.py - builder-qa INDEPENDENT verification of
    out/qcdxkm8250-s4a-p1b.unsigned.sys
produced by the developer's patch_me_init.py from the read-only base
    C:/elish-pc/work/dev/d6-gpu-s4/out/qcdxkm8250.s4a-unsigned.sys

This tool is written from scratch for QA (no code imported from T2 scripts):
own PE32+ parser, own import/delay-import parser, own 16-bit LE PE checksum,
own exact-diff whitelist and capstone disassembly/data-flow proofs.
pefile is used only as an extra cross-check (never as the verdict).

Checks (grouped by the T3 task items):
  Q3  PE integrity (ARM64, PE32+, native, ImageBase, entry, SizeOfImage,
      section table identical, last raw end, exact file size, secdir (0,0),
      no certificate/overlay)
  Q4  imports + delay imports: list, unchanged vs base, flag extra DLLs
  Q5  PE CheckSum: independent recompute == stored @0x150 == pefile
  Q6  exact diff vs base: EXACTLY the 11 expected differing bytes
      (0x150,0x151,0x152 checksum; 0x1a1,0x1a2,0x1a4,0x1a5 secdir zeroed;
       0x2256c9 E2; 0x2257f9 E3; 0x225818,0x225819 E1) - zero others
  Q7  capstone proofs: E1 literal load/store; E2 mov #0x16f -> str param_2+4;
      E3 add x0,x14,#0 -> return param_2+0x30; ts_lo/ts_hi stores unchanged
      and still target param_2+0x2c / param_2+0x30; header parity math;
      E3 task-text word 0x9100D020 absent from base, signed original, output
  Q8  structural no-op / kernel-checklist evidence: every non-PAGE section
      byte-identical; PAGE differences only inside the whitelist; entry,
      pdata/reloc/INIT/import dirs unchanged; ring reservation
      add w23,w9,#0xd @RVA 0x2b42f8 unchanged
  Q9  reported values (sha1/sha256/size/checksum) match Lead/developer claim
  Q10 base + signed original still untouched

Read-only: this script never writes anything except stdout.
Exit: 0 = all PASS, 1 = any FAIL, 2 = missing input.
"""

from __future__ import annotations

import hashlib
import os
import struct
import sys

import capstone
import pefile

BASE = r"C:\elish-pc\work\dev\d6-gpu-s4\out\qcdxkm8250.s4a-unsigned.sys"
SIGNED = r"C:\elish-pc\work\dev\signed\qcdxkm8250-s4a.sys"
WORK = r"C:\elish-pc\work\dev\gpu-qcdx-p1b"
OUT = os.path.join(WORK, "out", "qcdxkm8250-s4a-p1b.unsigned.sys")

BASE_SHA1 = "ca149837c143a4177421ebd315c02228cef2cd2a"
BASE_SHA256 = "c8023b71b15ac15dedc4293139ff68d1d132edf3416eed606b415f6ee0ee9f3c"
BASE_SIZE = 0x2C7260
SIGNED_SHA1 = "460a6adb796e9cb3cc41595af2aa985fe90e14f0"
SIGNED_SHA256 = "1b88c001febcd25a6647474f60284b71635a267eaf44c915ebbff6543ee1fd35"
SIGNED_SIZE = 0x2C5D00

# values reported by the developer / Lead for the T2 artifact (checked, not trusted)
REPORTED_SHA1 = "73720fb0c02d3419ec368e3eecd220af2127a256"
REPORTED_SHA256 = "cd0fc0399b2178587bb4192bc79ea78d89889cfc0c5fdcd5b1e967b44a3bf717"
REPORTED_SIZE = 0x2C5400
REPORTED_CKS = 0x002D39EA

OUT_SIZE = 0x2C5400
CKS_OFF = 0x150
SEC_DIR_OFF = 0x1A0
CERT_OFF = 0x2C5400
CERT_SIZE = 0x1E60

# expected exact diff bytes (file offset -> (old, new, why))
EXPECTED_DIFF = {
    0x150: (0xDB, 0xEA, "PE CheckSum byte0"),
    0x151: (0xD1, 0x39, "PE CheckSum byte1"),
    0x152: (0x2C, 0x2D, "PE CheckSum byte2"),
    0x1A1: (0x54, 0x00, "security dir: cert offset high bytes zeroed"),
    0x1A2: (0x2C, 0x00, "security dir: cert offset high bytes zeroed"),
    0x1A4: (0x60, 0x00, "security dir: cert size low byte zeroed"),
    0x1A5: (0x1E, 0x00, "security dir: cert size high byte zeroed"),
    0x2256C9: (0xAD, 0x2D, "E2 mov w11,#0x56f -> #0x16f (imm16 low byte)"),
    0x2257F9: (0x11, 0x01, "E3 add x0,x14,#4 -> #0 (imm12 low byte)"),
    0x225818: (0x0C, 0x0B, "E1 ME_INIT header literal 0x70C8800C -> 0x70C8000B"),
    0x225819: (0x80, 0x00, "E1 ME_INIT header literal parity bit15 cleared"),
}

E1_OFF, E2_OFF, E3_OFF = 0x225818, 0x2256C8, 0x2257F8
E1_RVA, E2_RVA, E3_RVA = 0x2B9818, 0x2B96C8, 0x2B97F8
FUNC_RVA, FUNC_END_RVA = 0x2B9698, 0x2B9818  # code only; 0x2b9818 is the data literal
TS_LO_RVA, TS_HI_RVA = 0x2B97EC, 0x2B9804
E1_STORE_RVA, E2_STORE_RVA = 0x2B96C0, 0x2B96D4
RING_RES_RVA = 0x2B42F8
E3_TASK_ENCODING = 0x9100D020
PAGE_DELTA = 0x94000

EXPECTED_DLLS = {"ntoskrnl.exe", "hal.dll"}  # task-text expectation; extras = prep finding


class Fail(Exception):
    pass


def check(cond, msg):
    if not cond:
        raise Fail(msg)


def sha1(d):
    return hashlib.sha1(d).hexdigest()


def sha256(d):
    return hashlib.sha256(d).hexdigest()


def u16(d, o):
    return struct.unpack_from("<H", d, o)[0]


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def u64(d, o):
    return struct.unpack_from("<Q", d, o)[0]


def hx(b):
    return " ".join("%02x" % x for x in b)


class PE:
    """Own minimal PE32+ parser (struct only)."""

    def __init__(self, d, tag):
        self.d = bytes(d)
        self.tag = tag
        check(len(self.d) >= 0x40, tag + ": too small")
        check(self.d[:2] == b"MZ", tag + ": no MZ")
        self.e_lfanew = u32(self.d, 0x3C)
        check(self.d[self.e_lfanew:self.e_lfanew + 4] == b"PE\0\0",
              tag + ": no PE sig")
        coff = self.e_lfanew + 4
        self.machine = u16(self.d, coff)
        self.nsec = u16(self.d, coff + 2)
        self.ts = u32(self.d, coff + 4)
        self.opt_size = u16(self.d, coff + 16)
        self.chars = u16(self.d, coff + 18)
        self.opt = coff + 20
        self.magic = u16(self.d, self.opt)
        self.entry = u32(self.d, self.opt + 16)
        self.imagebase = u64(self.d, self.opt + 24)
        self.sizeimage = u32(self.d, self.opt + 56)
        self.sizeheaders = u32(self.d, self.opt + 60)
        self.cks_off = self.opt + 64
        self.cks = u32(self.d, self.cks_off)
        self.subsystem = u16(self.d, self.opt + 68)
        self.dllchars = u16(self.d, self.opt + 70)
        self.ndirs = u32(self.d, self.opt + 108)
        self.dirs = []
        for i in range(self.ndirs):
            o = self.opt + 112 + 8 * i
            self.dirs.append((u32(self.d, o), u32(self.d, o + 4)))
        self.sec_dir_off = self.opt + 112 + 8 * 4
        so = self.opt + self.opt_size
        self.section_table_off = so
        self.section_table = self.d[so:so + 40 * self.nsec]
        self.sections = []
        for i in range(self.nsec):
            o = so + 40 * i
            name = self.d[o:o + 8].rstrip(b"\0").decode("latin1")
            vs, va, rs, ra = struct.unpack_from("<4I", self.d, o + 8)
            ch = u32(self.d, o + 36)
            self.sections.append({"name": name, "vs": vs, "va": va,
                                  "rs": rs, "ra": ra, "chars": ch,
                                  "hdr_off": o})

    def off(self, rva, n=1):
        for s in self.sections:
            if s["va"] <= rva and (rva - s["va"]) + n <= s["vs"] and \
                    (rva - s["va"]) + n <= s["rs"]:
                return s["ra"] + (rva - s["va"])
        raise Fail("%s: RVA %#x (+%d) not mapped" % (self.tag, rva, n))

    def raw_end(self):
        return max(s["ra"] + s["rs"] for s in self.sections)

    def sec(self, name):
        for s in self.sections:
            if s["name"] == name:
                return s
        raise Fail("%s: section %s missing" % (self.tag, name))


def pe_checksum(data, chk_off):
    """Classic PE CheckSum: zero field, 16-bit LE sum, end-around carry,
    fold, plus file size (mod 2^32)."""
    d = bytearray(data)
    if len(d) < chk_off + 4:
        raise Fail("checksum: file too small")
    d[chk_off:chk_off + 4] = b"\0\0\0\0"
    s = 0
    n = len(d)
    if n % 2:
        d.append(0)
    for i in range(0, len(d), 2):
        s += d[i] | (d[i + 1] << 8)
        s = (s & 0xFFFF) + (s >> 16)
    s = (s & 0xFFFF) + (s >> 16)
    return (s + n) & 0xFFFFFFFF


def parse_imports(pe):
    """Own import + delay-import + bound-import parser.
    Returns dict with lists of (dll, [name/ordinal]) and raw descriptor facts."""
    d = pe.d
    res = {"import": [], "delay": [], "bound": [], "delay_raw": [],
           "bound_raw": [], "import_dir": pe.dirs[1] if len(pe.dirs) > 1 else (0, 0),
           "delay_dir": pe.dirs[13] if len(pe.dirs) > 13 else (0, 0),
           "bound_dir": pe.dirs[11] if len(pe.dirs) > 11 else (0, 0)}

    def rva2off(rva):
        try:
            return pe.off(rva, 1)
        except Fail:
            return None

    def cstr(off):
        if off is None:
            return None
        e = d.find(b"\0", off)
        check(e >= 0, pe.tag + ": unterminated string")
        return d[off:e].decode("latin1")

    # ---- import descriptors ----
    irva, isz = res["import_dir"]
    if irva:
        off = rva2off(irva)
        check(off is not None, pe.tag + ": import dir not mapped")
        i = 0
        while True:
            base = off + 20 * i
            check(base + 20 <= len(d), pe.tag + ": import descriptor overrun")
            oft, ts, fc, name_rva, ft = struct.unpack_from("<IIIII", d, base)
            if (oft, ts, fc, name_rva, ft) == (0, 0, 0, 0, 0):
                break
            dll = cstr(rva2off(name_rva))
            check(dll is not None, pe.tag + ": bad import DLL name rva")
            thunk_rva = oft if oft else ft
            toff = rva2off(thunk_rva)
            check(toff is not None, pe.tag + ": bad thunk rva")
            names = []
            j = 0
            while True:
                t = u64(d, toff + 8 * j)
                if t == 0:
                    break
                if t & (1 << 63):
                    names.append("ord#%d" % (t & 0xFFFF))
                else:
                    n_off = rva2off(t & 0x7FFFFFFF)
                    names.append(cstr(n_off + 2))
                j += 1
                check(j < 4096, pe.tag + ": thunk runaway")
            res["import"].append({"dll": dll, "names": names,
                                  "oft": oft, "ft": ft, "name_rva": name_rva})
            i += 1
            check(i < 64, pe.tag + ": too many import descriptors")
    # ---- delay import descriptors (ImgDelayDescr, 32 bytes) ----
    drva, dsz = res["delay_dir"]
    if drva:
        off = rva2off(drva)
        check(off is not None, pe.tag + ": delay import dir not mapped")
        i = 0
        while True:
            base = off + 32 * i
            check(base + 32 <= len(d), pe.tag + ": delay descriptor overrun")
            vals = struct.unpack_from("<8I", d, base)
            if all(v == 0 for v in vals):
                break
            attrs, name_rva, hmod, iat, int_rva, b_iat, u_iat, ts = vals
            dll = cstr(rva2off(name_rva))
            res["delay_raw"].append({"attrs": attrs, "name_rva": name_rva,
                                     "iat": iat, "int": int_rva, "name": dll})
            res["delay"].append(dll)
            i += 1
            check(i < 64, pe.tag + ": too many delay descriptors")
    # ---- bound import descriptors (IMAGE_BOUND_IMPORT_DESCRIPTOR, 8 bytes) ----
    brva, bsz = res["bound_dir"]
    if brva:
        off = rva2off(brva)
        if off is not None:
            i = 0
            while True:
                base = off + 8 * i
                if base + 8 > len(d):
                    break
                ts, name_off = struct.unpack_from("<IH", d, base)
                if ts == 0 and name_off == 0:
                    break
                res["bound"].append(cstr(off + name_off))
                i += 1
                check(i < 64, pe.tag + ": too many bound descriptors")
    return res


def refs_to_literal(d, pe, target_rva):
    """All AArch64 LDR-literal (W) instructions in raw sections targeting target_rva."""
    hits = []
    for s in pe.sections:
        raw = d[s["ra"]:s["ra"] + s["rs"]]
        base_rva = s["va"]
        for i in range(0, len(raw) - 3, 4):
            w = struct.unpack_from("<I", raw, i)[0]
            if (w & 0xFF000000) != 0x18000000:
                continue
            imm19 = (w >> 5) & 0x7FFFF
            if imm19 & (1 << 18):
                imm19 -= 1 << 19
            rva = base_rva + i
            if rva + (imm19 << 2) == target_rva:
                rd = w & 0x1F
                hits.append((rva, w, rd))
    return hits


def word_offsets(d, word):
    return [i for i in range(0, len(d) - 3, 4)
            if struct.unpack_from("<I", d, i)[0] == word]


def all_offsets(d, word):
    return [i for i in range(0, len(d) - 3)
            if struct.unpack_from("<I", d, i)[0] == word]


def decode_movz(w):
    check((w & 0x7F800000) == 0x52800000, "not MOVZ(32): %#x" % w)
    rd = w & 0x1F
    imm16 = (w >> 5) & 0xFFFF
    hw = (w >> 21) & 3
    return rd, imm16, hw


def decode_add_imm(w):
    check((w & 0x7F000000) == 0x11000000, "not ADD(imm32): %#x" % w)
    rd = w & 0x1F
    rn = (w >> 5) & 0x1F
    imm12 = (w >> 10) & 0xFFF
    sh = (w >> 22) & 1
    return rd, rn, imm12, sh


# capstone setup
CS = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
CS.detail = True


def disasm(d, pe, rva, count):
    off = pe.off(rva)
    code = d[off:off + 4 * count]
    return list(CS.disasm(code, rva))


def insn_by_addr(d, pe, rva, end_rva):
    out = {}
    n = (end_rva - rva) // 4
    for i in disasm(d, pe, rva, n):
        out[i.address] = i
    return out


def reg_name(ins, idx):
    return ins.reg_name(ins.operands[idx].reg)


def imm_val(ins, idx):
    return ins.operands[idx].imm


RESULTS = []


def run_check(cid, title, fn):
    try:
        detail = fn()
        ok = True
    except Fail as e:
        ok, detail = False, str(e)
    except Exception as e:  # keep going, report as FAIL
        ok, detail = False, "unexpected error: %r" % (e,)
    RESULTS.append({"id": cid, "title": title, "ok": ok, "detail": detail})
    print("[%s] %s %s" % ("PASS" if ok else "FAIL", cid, title))
    for line in str(detail).splitlines():
        print("       " + line)
    return ok


def main():
    print("=" * 78)
    print("verify_qa.py - builder-qa independent verification (own parser/checks)")
    print("=" * 78)
    for p in (BASE, SIGNED, OUT):
        check(os.path.isfile(p), "missing input: " + p)
    base = open(BASE, "rb").read()
    sgn = open(SIGNED, "rb").read()
    out = open(OUT, "rb").read()
    bp = PE(base, "base")
    op = PE(out, "out")

    # ---------------- Q3 PE integrity --------------------------------
    def q3():
        check(op.machine == 0xAA64, "machine %#x != 0xaa64" % op.machine)
        check(op.magic == 0x20B, "magic %#x != 0x20b" % op.magic)
        check(op.subsystem == 1, "subsystem %d != native(1)" % op.subsystem)
        check(op.imagebase == 0x140000000, "ImageBase %#x" % op.imagebase)
        check(op.entry == bp.entry,
              "entry %#x != base %#x" % (op.entry, bp.entry))
        check(op.entry == 0x1335F0, "entry %#x != 0x1335f0" % op.entry)
        check(op.sizeimage == 0x35B000, "SizeOfImage %#x" % op.sizeimage)
        check(op.sizeimage == bp.sizeimage, "SizeOfImage changed vs base")
        check(op.sizeheaders == 0x400, "SizeOfHeaders %#x" % op.sizeheaders)
        check(op.e_lfanew == 0xF8, "e_lfanew %#x" % op.e_lfanew)
        check(op.nsec == 10 == bp.nsec, "NumberOfSections %d" % op.nsec)
        check(op.opt_size == 0xF0, "SizeOfOptionalHeader %#x" % op.opt_size)
        check(op.dllchars == 0x4160,
              "DllCharacteristics %#x != 0x4160" % op.dllchars)
        check(op.chars == bp.chars, "COFF Characteristics changed")
        check(op.section_table == bp.section_table,
              "section table bytes differ from base")
        for s in op.sections:
            b = bp.sec(s["name"])
            check((s["va"], s["vs"], s["ra"], s["rs"]) ==
                  (b["va"], b["vs"], b["ra"], b["rs"]),
                  "section %s layout differs" % s["name"])
        check(op.raw_end() == CERT_OFF,
              "last raw section end %#x != 0x2c5400" % op.raw_end())
        check(len(out) == OUT_SIZE,
              "file size %#x != 0x2c5400" % len(out))
        check(len(out) == op.raw_end(),
              "file size %#x != last raw end %#x (overlay present)"
              % (len(out), op.raw_end()))
        check(op.dirs[4] == (0, 0),
              "output security dir %r != (0,0)" % (op.dirs[4],))
        check(out[SEC_DIR_OFF:SEC_DIR_OFF + 8] == b"\0" * 8,
              "security dir bytes not zero")
        check(op.cks_off == CKS_OFF, "checksum field off %#x" % op.cks_off)
        # no certificate/overlay bytes can remain: the base cert started at 0x2c5400
        check(len(out) <= CERT_OFF, "output contains bytes at/after cert start")
        check(op.sec(".reloc")["ra"] + op.sec(".reloc")["rs"] == len(out),
              ".reloc does not end exactly at EOF")
        return "\n".join([
            "machine=0xaa64 magic=0x20b subsystem=1 ImageBase=0x140000000",
            "entry=0x%x (== base, unchanged) SizeOfImage=0x%x nsec=%d"
            % (op.entry, op.sizeimage, op.nsec),
            "section table (10*40=400 bytes) identical to base; section VAs/"
            "sizes/raw pointers identical",
            "last raw section .reloc ends 0x%x == file size 0x%x == 0x2c5400"
            % (op.raw_end(), len(out)),
            "security dir (0,0), 8 zero bytes @0x1a0, no cert/overlay",
        ])

    # ---------------- Q4 imports / delay imports ---------------------
    def q4():
        bi = parse_imports(bp)
        oi = parse_imports(op)
        bmap = {e["dll"]: e["names"] for e in bi["import"]}
        omap = {e["dll"]: e["names"] for e in oi["import"]}
        check(bmap == omap, "import DLL/function set changed vs base")
        check(bi["delay_dir"] == (0, 0) and (0, 0) == oi["delay_dir"],
              "delay import directory changed/appeared: base %r out %r"
              % (bi["delay_dir"], oi["delay_dir"]))
        check(len(bi["delay"]) == 0 == len(oi["delay"]),
              "delay imports present")
        check(len(bi["bound"]) == 0 == len(oi["bound"]),
              "bound imports present")
        total = sum(len(v) for v in omap.values())
        dlls = sorted(omap)
        extra = [d for d in dlls if d.lower() not in EXPECTED_DLLS]
        lines = ["import directory unchanged vs base; %d DLLs, %d functions total"
                 % (len(dlls), total)]
        for dll in dlls:
            lines.append("  %-12s %3d functions  (first: %s)"
                         % (dll, len(omap[dll]), ", ".join(omap[dll][:3])))
        lines.append("delay imports: none (dir file off 0x%x size 0x%x); "
                     "bound imports: none (dir file off 0x%x size 0x%x)"
                     % (bi["delay_dir"][0], bi["delay_dir"][1],
                        bi["bound_dir"][0], bi["bound_dir"][1]))
        if extra:
            lines.append("NOTE (pre-existing, not a regression): base already "
                         "imports %s beyond the task-text 'only "
                         "ntoskrnl.exe/HAL.dll' premise" % ", ".join(extra))
        return "\n".join(lines)

    # ---------------- Q5 checksum ------------------------------------
    def q5():
        b_stored = bp.cks
        b_calc = pe_checksum(base, bp.cks_off)
        check(b_stored == b_calc,
              "base stored %#x != recompute %#x (method broken)" % (b_stored, b_calc))
        s_calc = pe_checksum(sgn, PE(sgn, "signed").cks_off)
        s_stored = PE(sgn, "signed").cks
        check(s_stored == s_calc, "signed original checksum not self-consistent")
        o_stored = op.cks
        o_calc = pe_checksum(out, op.cks_off)
        check(o_stored == o_calc,
              "output stored %#x != independent recompute %#x"
              % (o_stored, o_calc))
        check(o_stored == u32(out, CKS_OFF), "checksum field offset mismatch")
        check(o_stored != b_stored, "checksum did not change")
        pf = pefile.PE(data=out, fast_load=True)
        pf_calc = pf.generate_checksum()
        pf.close()
        check(pf_calc == o_stored,
              "pefile.generate_checksum %#x != stored %#x"
              % (pf_calc, o_stored))
        return "\n".join([
            "independent 16-bit LE method validated on base: stored %#010x == "
            "recompute %#010x (incl. 0x1e60 overlay)" % (b_stored, b_calc),
            "and on signed original: stored %#010x == recompute %#010x"
            % (s_stored, s_calc),
            "output: stored @0x150 %#010x == own recompute %#010x == "
            "pefile.generate_checksum %#010x (base was %#010x)"
            % (o_stored, o_calc, pf_calc, b_stored),
        ])

    # ---------------- Q6 exact diff whitelist ------------------------
    def q6():
        check(len(out) == OUT_SIZE, "output size %#x" % len(out))
        diffs = [i for i in range(OUT_SIZE) if base[i] != out[i]]
        problems = []
        for i in diffs:
            if i not in EXPECTED_DIFF:
                problems.append("unexpected diff @%#x: %02x -> %02x"
                                % (i, base[i], out[i]))
            else:
                eo, en, why = EXPECTED_DIFF[i]
                if (base[i], out[i]) != (eo, en):
                    problems.append("wrong value @%#x: %02x -> %02x, want "
                                    "%02x -> %02x" % (i, base[i], out[i], eo, en))
        missing = [i for i in EXPECTED_DIFF if i not in diffs]
        if missing:
            problems.append("expected diffs missing: %s"
                            % ", ".join("%#x" % i for i in missing))
        if diffs:
            check(not problems, "; ".join(problems))
        check(len(diffs) == len(EXPECTED_DIFF),
              "diff count %d != expected %d" % (len(diffs), len(EXPECTED_DIFF)))
        # explicit neighbourhood invariants around each patch site
        check(out[E1_OFF:E1_OFF + 4] == bytes.fromhex("0b00c870"),
              "E1 new bytes wrong")
        check(base[E1_OFF:E1_OFF + 4] == bytes.fromhex("0c80c870"),
              "E1 old bytes wrong in base")
        check(out[E1_OFF + 4:E1_OFF + 8] == base[E1_OFF + 4:E1_OFF + 8] ==
              b"\0\0\0\0", "E1 padding dword changed")
        check(out[E2_OFF:E2_OFF + 4] == bytes.fromhex("eb2d8052"), "E2 new bytes")
        check(base[E2_OFF:E2_OFF + 4] == bytes.fromhex("ebad8052"), "E2 old bytes")
        check(out[E3_OFF:E3_OFF + 4] == bytes.fromhex("c0010091"), "E3 new bytes")
        check(base[E3_OFF:E3_OFF + 4] == bytes.fromhex("c0110091"), "E3 old bytes")
        lines = ["diff vs base over [0,0x2c5400): %d differing bytes" % len(diffs)]
        for i in diffs:
            eo, en, why = EXPECTED_DIFF[i]
            lines.append("  @%#08x: %02x -> %02x  %s" % (i, eo, en, why))
        lines.append("all expected old->new values match; ZERO differences "
                     "outside the whitelist; base tail 0x2c5400..0x2c7260 "
                     "absent from output")
        return "\n".join(lines)

    # ---------------- Q7 capstone proofs ------------------------------
    def q7():
        lines = []
        ins = insn_by_addr(out, op, FUNC_RVA, FUNC_END_RVA)
        bi = insn_by_addr(base, bp, FUNC_RVA, FUNC_END_RVA)
        check(len(ins) == (FUNC_END_RVA - FUNC_RVA) // 4 == len(bi),
              "writer not fully disassembled")
        # E1 literal load target + store of dword 0
        w_ldr = u32(out, op.off(0x2B96AC))
        check(w_ldr == 0x18000B6C, "ldr literal word %#x" % w_ldr)
        check(w_ldr == u32(base, bp.off(0x2B96AC)), "ldr literal word changed")
        imm19 = (w_ldr >> 5) & 0x7FFFF
        if imm19 & (1 << 18):
            imm19 -= 1 << 19
        tgt = 0x2B96AC + (imm19 << 2)
        check(tgt == E1_RVA,
              "ldr literal target %#x != E1 RVA 0x2b9818" % tgt)
        xrefs = refs_to_literal(out, op, E1_RVA)
        check(len(xrefs) == 1 and xrefs[0][0] == 0x2B96AC,
              "literal 0x2b9818 xrefs not unique: %r" % (xrefs,))
        st = ins[E1_STORE_RVA]
        check("str" in st.mnemonic and "x11" in st.op_str and "w9" in st.op_str,
              "E1 store insn changed: %s %s" % (st.mnemonic, st.op_str))
        check(u32(out, op.off(E1_STORE_RVA)) == 0xB829596C,
              "E1 store word changed")
        check(u32(out, E1_OFF) == 0x70C8000B,
              "E1 data literal not 0x70C8000B in output")
        check(u32(base, E1_OFF) == 0x70C8800C,
              "E1 data literal not 0x70C8800C in base")
        nop_off = op.off(0x2B9814)
        check(u32(out, nop_off) == u32(base, bp.off(0x2B9814)) == 0xD503201F,
              "nop before E1 literal changed")
        # register data-flow: x1 = param_2 = 0 relative; x13 = x1+4; x14 = x13+4
        reg = {"x1": 0, "x13": 4, "x14": 8}
        check(bi[0x2B96B0].mnemonic == "add" and "x13, x1, #4" in bi[0x2B96B0].op_str,
              "0x2b96b0 not add x13,x1,#4")
        check(bi[0x2B96B4].mnemonic == "add" and "x14, x13, #4" in bi[0x2B96B4].op_str,
              "0x2b96b4 not add x14,x13,#4")
        # E2
        e2b = ins[E2_RVA]
        check(e2b.mnemonic == "mov" and e2b.op_str == "w11, #0x16f",
              "E2 insn in output is '%s %s', expected mov w11,#0x16f"
              % (e2b.mnemonic, e2b.op_str))
        e2o = bi[E2_RVA]
        check(e2o.mnemonic == "mov" and e2o.op_str == "w11, #0x56f",
              "E2 base insn not mov w11,#0x56f: %s %s"
              % (e2o.mnemonic, e2o.op_str))
        rd_o, imm_o, hw_o = decode_movz(u32(base, bp.off(E2_RVA)))
        rd_n, imm_n, hw_n = decode_movz(u32(out, op.off(E2_RVA)))
        check((rd_o, imm_o, hw_o) == (11, 0x56F, 0), "E2 old MOVZ fields")
        check((rd_n, imm_n, hw_n) == (11, 0x16F, 0), "E2 new MOVZ fields")
        check((imm_o ^ imm_n) == 0x400, "E2 mask delta %#x != bit10 0x400"
              % (imm_o ^ imm_n))
        # store chain for E2: x13 = x1+4; str w11,[x12,w9,uxtw#2] with
        # w9 = asr((x13 - x12),2) => address = x13 = param_2+4
        s = ins[E2_STORE_RVA]
        check(s.mnemonic == "str" and "w11" in s.op_str and "x12" in s.op_str,
              "E2 store insn: %s %s" % (s.mnemonic, s.op_str))
        check(ins[0x2B96C4].mnemonic == "ldr" and
              "x12, [x19, #0x12d8]" in ins[0x2B96C4].op_str,
              "E2 store base reg chain changed")
        check(ins[0x2B96CC].mnemonic == "sub" and
              "x8, x13, x12" in ins[0x2B96CC].op_str, "E2 index chain changed")
        check(ins[0x2B96D0].mnemonic == "asr" and
              "x9, x8, #2" in ins[0x2B96D0].op_str, "E2 index chain changed")
        # E3 linear add chain: track x13/x14/x15/x20 offsets from param_2
        chain = {
            0x2B96B0: ("x13", "x1", 4), 0x2B96B4: ("x14", "x13", 4),
            0x2B96E0: ("x13", "x14", 4), 0x2B9708: ("x13", "x13", 4),
            0x2B970C: ("x14", "x13", 4), 0x2B9720: ("x13", "x14", 4),
            0x2B9734: ("x14", "x13", 4), 0x2B9738: ("x15", "x14", 4),
            0x2B9760: ("x14", "x15", 4), 0x2B9778: ("x13", "x14", 4),
            0x2B9780: ("x20", "x13", 4), 0x2B97DC: ("x14", "x20", 4),
        }
        for a, (dst, src, imm) in chain.items():
            i = ins[a]
            check(i.mnemonic == "add" and ("%s, %s, #%d" % (dst, src, imm))
                  in i.op_str,
                  "add chain @%#x: '%s %s', expected add %s,%s,#%d"
                  % (a, i.mnemonic, i.op_str, dst, src, imm))
            check(a in bi and bi[a].bytes == i.bytes, "chain word changed @%#x" % a)
            reg[dst] = reg[src] + imm
        check(reg["x20"] == 0x2C, "x20 offset %#x != 0x2c" % reg["x20"])
        check(reg["x14"] == 0x30, "x14 offset %#x != 0x30" % reg["x14"])
        # ts_lo store target = x20 (index from x20-x12) => param_2+0x2c
        tl = ins[TS_LO_RVA]
        check(tl.mnemonic == "str" and "w15" in tl.op_str and "x12" in tl.op_str,
              "ts_lo store insn changed: %s %s" % (tl.mnemonic, tl.op_str))
        check(u32(out, op.off(TS_LO_RVA)) == u32(base, bp.off(TS_LO_RVA)) ==
              0xB829598F, "ts_lo store word changed")
        # ts_hi store target = x14 => param_2+0x30
        th = ins[TS_HI_RVA]
        check(th.mnemonic == "str" and "w8" in th.op_str and "x13" in th.op_str,
              "ts_hi store insn changed: %s %s" % (th.mnemonic, th.op_str))
        check(u32(out, op.off(TS_HI_RVA)) == u32(base, bp.off(TS_HI_RVA)) ==
              0xB82A59A8, "ts_hi store word changed")
        # E3 return instruction: add x0, x14, #imm (base 4, out 0)
        e3b = bi[E3_RVA]
        e3n = ins[E3_RVA]
        rd, rn, imm, sh = decode_add_imm(u32(base, bp.off(E3_RVA)))
        check((rd, rn, imm, sh) == (0, 14, 4, 0), "E3 old ADD fields")
        rd, rn, imm, sh = decode_add_imm(u32(out, op.off(E3_RVA)))
        check((rd, rn, imm, sh) == (0, 14, 0, 0), "E3 new ADD fields")
        e3_imm_new = imm
        check(e3b.mnemonic == "add" and e3b.op_str == "x0, x14, #4",
              "E3 base insn: %s %s" % (e3b.mnemonic, e3b.op_str))
        check(e3n.mnemonic == "add" and e3n.op_str == "x0, x14, #0",
              "E3 output insn: %s %s" % (e3n.mnemonic, e3n.op_str))
        ret_off = reg["x14"] + imm
        check(ret_off == 0x30, "patched return offset %#x != 0x30" % ret_off)
        check(reg["x14"] + 4 == 0x34, "base return offset %#x != 0x34"
              % (reg["x14"] + 4))
        # only E2 and E3 words differ inside the writer
        changed = [a for a in ins if ins[a].bytes != bi[a].bytes]
        check(sorted(changed) == [E2_RVA, E3_RVA],
              "writer words changed at %s, expected only E2/E3"
              % ", ".join("%#x" % a for a in changed))
        # epilogue and neighbours unchanged
        for a in (0x2B9808, 0x2B980C, 0x2B9810):
            check(ins[a].bytes == bi[a].bytes, "epilogue word changed @%#x" % a)
        # E1/E2/E3 word uniqueness / counts
        base_e1 = word_offsets(base, 0x70C8800C)
        out_e1 = word_offsets(out, 0x70C8000B)
        check(base_e1 == [E1_OFF] and out_e1 == [E1_OFF],
              "E1 header word not unique at 0x225818")
        check(len(word_offsets(base, 0x5280ADEB)) == 1,
              "E2 old word 0x5280adeb not unique in base")
        check(word_offsets(out, 0x5280ADEB) == [], "E2 old word still in output")
        check(word_offsets(out, 0x52802DEB) == [E2_OFF],
              "E2 new word not exactly at 0x2256c8")
        b3o = len(word_offsets(base, 0x910011C0))
        o3o = len(word_offsets(out, 0x910011C0))
        b3n = len(word_offsets(base, 0x910001C0))
        o3n = len(word_offsets(out, 0x910001C0))
        check(o3o == b3o - 1, "E3 old word count %d -> %d" % (b3o, o3o))
        check(o3n == b3n + 1, "E3 new word count %d -> %d" % (b3n, o3n))
        check(u32(out, E3_OFF) == 0x910001C0, "E3 site word")
        # header parity arithmetic
        def parity_bit(n):
            return 1 if (bin(n).count("1") % 2 == 0) else 0

        def decode_hdr(w):
            return {"type": (w >> 28) & 0xF, "op": (w >> 16) & 0x7F,
                    "op_par": (w >> 23) & 1, "count": w & 0xFFF,
                    "cnt_par": (w >> 15) & 1}

        hold = decode_hdr(0x70C8800C)
        hnew = decode_hdr(0x70C8000B)
        check(hold["type"] == 7 and hnew["type"] == 7, "type != 7")
        check(hold["op"] == 0x48 == hnew["op"], "op != 0x48")
        check(hold["count"] == 12 and hnew["count"] == 11, "count field")
        check(hold["op_par"] == parity_bit(0x48) == 1, "op parity bit")
        check(hold["cnt_par"] == parity_bit(12) == 1, "old count parity bit")
        check(hnew["cnt_par"] == parity_bit(11) == 0, "new count parity bit")
        check((hnew["count"] + 1) * 4 == 0x30,
              "new packet %d dw != writer advance 0x30" % (hnew["count"] + 1))
        check((hold["count"] + 1) * 4 == 0x34,
              "old packet %d dw != writer advance 0x34" % (hold["count"] + 1))
        # E3 phantom literal absent everywhere (aligned + unaligned)
        for tag, blob in (("base", base), ("signed", sgn), ("output", out)):
            al = word_offsets(blob, E3_TASK_ENCODING)
            un = all_offsets(blob, E3_TASK_ENCODING)
            check(not al and not un,
                  "phantom word 0x9100D020 found in %s at %r"
                  % (tag, al or un))
        # ring reservation word unchanged
        check(u32(out, RING_RES_RVA - PAGE_DELTA) ==
              u32(base, RING_RES_RVA - PAGE_DELTA) == 0x11003537,
              "ring reservation word @RVA 0x2b42f8 changed")
        rd, rn, imm, sh = decode_add_imm(u32(out, RING_RES_RVA - PAGE_DELTA))
        check((rd, rn, imm) == (23, 9, 0xD),
              "ring reservation is not add w23,w9,#0xd")
        lines += [
            "E1: ldr w12,#0x2b9818 @RVA 0x2b96ac (unique literal xref), "
            "str w12 -> param_2+0 (dword 0); word 0x70C8800C -> 0x70C8000B",
            "E2: 0x2b96c8 %s -> %s; base fields (Rd=%d,imm16=%#x,hw=%d) -> "
            "(Rd=%d,imm16=%#x,hw=%d); str w11 @0x2b96d4 target = param_2+4 "
            "(dword 1); bit10 (0x400) cleared"
            % ("'%s %s'" % (e2o.mnemonic, e2o.op_str),
               "'%s %s'" % (e2b.mnemonic, e2b.op_str),
               rd_o, imm_o, hw_o, rd_n, imm_n, hw_n),
            "E3: 0x2b97f8 %s -> %s (ADD imm12 %d -> %d, Rn=x14, Rd=x0)"
            % ("'%s %s'" % (e3b.mnemonic, e3b.op_str),
               "'%s %s'" % (e3n.mnemonic, e3n.op_str), 4, e3_imm_new),
            "    add-chain: x20=param_2+0x%x, x14=param_2+0x%x; BASE return "
            "x14+4 = param_2+0x34, PATCHED return x14+0 = param_2+0x30"
            % (reg["x20"], reg["x14"]),
            "ts_lo store @0x2b97ec word 0x%08x targets param_2+0x2c "
            "(via x20); ts_hi store @0x2b9804 word 0x%08x targets param_2+0x30 "
            "(via x14); both words IDENTICAL to base"
            % (u32(out, op.off(TS_LO_RVA)), u32(out, op.off(TS_HI_RVA))),
            "writer instruction words: only 0x2b96c8 (E2) and 0x2b97f8 (E3) "
            "differ base vs output; epilogue/ret/ldp/nop intact",
            "E1 header: type7 op=0x48 count 12->11, bit15 parity 1->0 -> "
            "0x70C8800C -> 0x70C8000B; packet dw = count+1: 13 -> 12 "
            "(0x34 -> 0x30, matches writer advance)",
            "phantom task-text word 0x9100D020: 0 aligned+0 unaligned hits in "
            "base, signed original and output (E3 DEVIATION confirmed)",
            "ring reservation add w23,w9,#0xd @RVA 0x2b42f8 word 0x11003537 "
            "unchanged (WPTR 0x25 / meta computed elsewhere untouched)",
        ]
        return "\n".join(lines)

    # ---------------- Q8 structural no-op / kernel checklist ----------
    def q8():
        lines = []
        for s in op.sections:
            raw_out = out[s["ra"]:s["ra"] + s["rs"]]
            raw_base = base[s["ra"]:s["ra"] + s["rs"]]
            if s["name"] == "PAGE":
                diffs = [s["ra"] + i for i in range(len(raw_out))
                         if raw_out[i] != raw_base[i]]
                bad = [d for d in diffs if d not in EXPECTED_DIFF]
                check(not bad, "PAGE unexpected diffs: %r" % bad[:10])
                lines.append("PAGE: %d differing byte(s), all inside the "
                             "declared whitelist" % len(diffs))
            else:
                check(raw_out == raw_base,
                      "section %s is NOT byte-identical to base" % s["name"])
                lines.append("section %-9s raw 0x%06x..0x%06x byte-identical"
                             % (s["name"], s["ra"], s["ra"] + s["rs"]))
        # key PE data directories unchanged (exception/pdata, reloc, import,
        # resource, load config, debug)
        for idx, nm in ((1, "IMPORT"), (2, "RESOURCE"), (3, "EXCEPTION/pdata"),
                        (5, "BASERELOC"), (6, "DEBUG"), (10, "LOAD_CONFIG"),
                        (12, "IAT")):
            check(op.dirs[idx] == bp.dirs[idx],
                  "data directory %s changed: %r -> %r"
                  % (nm, bp.dirs[idx], op.dirs[idx]))
            lines.append("dir[%2d] %-14s %r unchanged" % (idx, nm, op.dirs[idx]))
        check(op.entry == bp.entry, "entry changed")
        check(op.sizeimage == bp.sizeimage, "SizeOfImage changed")
        check(op.ts == bp.ts, "TimeDateStamp changed")
        lines.append("entry %#x, SizeOfImage %#x, TimeDateStamp %#x unchanged"
                     % (op.entry, op.sizeimage, op.ts))
        lines.append("=> no code was added/removed; no control-flow, IRQL, "
                     "lock, alloc, SEH, MMIO or log-format change possible "
                     "outside the declared bytes")
        return "\n".join(lines)

    # ---------------- Q9 reported values -----------------------------
    def q9():
        o_sha1, o_sha256 = sha1(out), sha256(out)
        check(o_sha1 == REPORTED_SHA1,
              "sha1 %s != reported %s" % (o_sha1, REPORTED_SHA1))
        check(o_sha256 == REPORTED_SHA256,
              "sha256 %s != reported %s" % (o_sha256, REPORTED_SHA256))
        check(len(out) == REPORTED_SIZE, "size %#x != reported %#x"
              % (len(out), REPORTED_SIZE))
        check(op.cks == REPORTED_CKS, "checksum %#x != reported %#x"
              % (op.cks, REPORTED_CKS))
        return "\n".join([
            "artifact sha1   = %s  (== reported)" % o_sha1,
            "artifact sha256 = %s  (== reported)" % o_sha256,
            "artifact size   = %#x (%d)  (== reported)"
            % (len(out), len(out)),
            "artifact checksum @0x150 = %#010x  (== reported)" % op.cks,
        ])

    # ---------------- Q10 base / signed untouched --------------------
    def q10():
        b = open(BASE, "rb").read()
        s = open(SIGNED, "rb").read()
        check(len(b) == BASE_SIZE and sha1(b) == BASE_SHA1 and
              sha256(b) == BASE_SHA256, "BASE IMAGE CHANGED")
        check(len(s) == SIGNED_SIZE and sha1(s) == SIGNED_SHA1 and
              sha256(s) == SIGNED_SHA256, "SIGNED ORIGINAL CHANGED")
        return "\n".join([
            "base   %s" % BASE,
            "       size %#x sha1 %s sha256 %s (unchanged)" % (len(b), sha1(b), sha256(b)),
            "signed %s" % SIGNED,
            "       size %#x sha1 %s sha256 %s (unchanged)" % (len(s), sha1(s), sha256(s)),
        ])

    checks = [
        ("Q3", "PE integrity (ARM64/PE32+/native/sections/entry/size/no cert)", q3),
        ("Q4", "imports + delay imports unchanged; inventory flagged", q4),
        ("Q5", "PE CheckSum: independent == stored == pefile", q5),
        ("Q6", "exact diff vs base: exactly the 11 expected bytes, zero others", q6),
        ("Q7", "capstone E1/E2/E3 proofs + ts stores + header + ring facts", q7),
        ("Q8", "structural no-op: all non-PAGE sections identical, dirs intact", q8),
        ("Q9", "reported sha1/sha256/size/checksum match", q9),
        ("Q10", "base and signed original untouched", q10),
    ]
    for cid, title, fn in checks:
        run_check(cid, title, fn)

    print("=" * 78)
    all_ok = all(r["ok"] for r in RESULTS)
    print("QA VERDICT: %s (%d checks, %d pass, %d fail)"
          % ("PASS" if all_ok else "FAIL", len(RESULTS),
             sum(1 for r in RESULTS if r["ok"]),
             sum(1 for r in RESULTS if not r["ok"])))
    print("artifact sha1   : %s" % sha1(out))
    print("artifact sha256 : %s" % sha256(out))
    print("artifact size   : %#x (%d)" % (len(out), len(out)))
    print("artifact cks    : %#010x" % op.cks)
    print("=" * 78)
    return 0 if all_ok else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as e:
        print("FATAL: %s" % e, file=sys.stderr)
        sys.exit(2)
