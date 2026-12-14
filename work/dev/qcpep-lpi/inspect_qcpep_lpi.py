#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""inspect_qcpep_lpi.py — read-only inspection of qcpep8250.src1216.sys.

Prints PE layout, the two patch sites, the notification table at RVA 0x187250,
and disassembly around the patch sites.  Stdlib only; llvm-objdump is used for
the disassembly check.  Run:  python -I inspect_qcpep_lpi.py
"""
import hashlib
import os
import struct
import subprocess
import sys

SRC = r"C:\elish-pc\work\dev\d3-pep\qcpep8250.src1216.sys"
EXPECTED_SHA1 = "1216D3CA2B8ABAF065079C6F3CFB5E0F239CE965"
IMAGE_BASE = 0x140000000
TABLE_RVA = 0x187250
NOP_RVA = 0x215624
KEPT_IDS = [0x01] + list(range(0x22, 0x29))
ZERO_IDS = [0x09, 0x0A, 0x0B, 0x0C, 0x0E, 0x11,
            0x17, 0x18, 0x19, 0x1A,
            0x1F, 0x20, 0x21,
            0x29, 0x2A, 0x2B]


def u16(d, o):
    return struct.unpack_from("<H", d, o)[0]


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def u64(d, o):
    return struct.unpack_from("<Q", d, o)[0]


class PE:
    def __init__(self, path):
        self.path = path
        self.data = open(path, "rb").read()
        self.e_lfanew = u32(self.data, 0x3C)
        assert self.data[self.e_lfanew:self.e_lfanew + 4] == b"PE\0\0"
        coff = self.e_lfanew + 4
        self.machine = u16(self.data, coff)
        self.nsec = u16(self.data, coff + 2)
        self.opt = coff + 20
        self.magic = u16(self.data, self.opt)
        self.image_base = u64(self.data, self.opt + 24)
        self.entry = u32(self.data, self.opt + 16)
        self.size_image = u32(self.data, self.opt + 56)
        self.cks_off = self.opt + 64
        self.cks = u32(self.data, self.cks_off)
        ndirs = u32(self.data, self.opt + 108)
        self.ndirs = ndirs
        self.sec_dir_off = self.opt + 112 + 4 * 8
        self.sec_off, self.sec_size = struct.unpack_from("<II", self.data, self.sec_dir_off)
        self.secs = []
        so = self.opt + u16(self.data, coff + 16)
        for k in range(self.nsec):
            o = so + 40 * k
            name = self.data[o:o + 8].rstrip(b"\0").decode("latin1")
            vs = u32(self.data, o + 8)
            va = u32(self.data, o + 12)
            rs = u32(self.data, o + 16)
            ro = u32(self.data, o + 20)
            self.secs.append(dict(name=name, vs=vs, va=va, rs=rs, ro=ro))

    def rva2off(self, rva, n=1):
        for s in self.secs:
            if s["va"] <= rva and (rva - s["va"]) + n <= s["rs"]:
                return s["ro"] + (rva - s["va"])
        return None

    def sec_of(self, rva):
        for s in self.secs:
            if s["va"] <= rva < s["va"] + max(s["vs"], s["rs"]):
                return s
        return None

    def va(self, rva):
        return self.image_base + rva

    def checksum(self, data=None):
        d = bytearray(self.data if data is None else data)
        struct.pack_into("<I", d, self.cks_off, 0)
        if len(d) % 2:
            d += b"\0"
        s = 0
        for i in range(0, len(d), 2):
            s += d[i] | (d[i + 1] << 8)
            s = (s & 0xFFFF) + (s >> 16)
        s = (s & 0xFFFF) + (s >> 16)
        return (s + len(data if data is not None else self.data)) & 0xFFFFFFFF


def disasm(path, start_va, stop_va):
    exe = "llvm-objdump"
    try:
        out = subprocess.run(
            [exe, "-d", "--triple=aarch64-windows",
             f"--start-address={start_va:#x}", f"--stop-address={stop_va:#x}", path],
            capture_output=True, text=True, check=True)
    except Exception as e:  # noqa: BLE001
        return f"llvm-objdump failed: {e}"
    lines = [ln for ln in out.stdout.splitlines()
             if ln.startswith(" ") or (ln and ln[0].isdigit() and ":" in ln)]
    return "\n".join(lines)


def main():
    print(f"file: {SRC}")
    print(f"size: {os.path.getsize(SRC)} ({os.path.getsize(SRC):#x})")
    h = hashlib.sha1(open(SRC, "rb").read()).hexdigest()
    print(f"sha1: {h.upper()}  expected: {EXPECTED_SHA1}  match={h.upper() == EXPECTED_SHA1}")
    pe = PE(SRC)
    print(f"machine: {pe.machine:#x} (0xaa64=ARM64)  magic: {pe.magic:#x} (0x20b=PE32+)")
    print(f"ImageBase: {pe.image_base:#x}  EntryPoint RVA: {pe.entry:#x}  SizeOfImage: {pe.size_image:#x}")
    print(f"stored CheckSum: {pe.cks:#010x}  computed: {pe.checksum():#010x}  match={pe.cks == pe.checksum()}")
    print(f"Security dir: file-off {pe.sec_off:#x} size {pe.sec_size:#x}  file-size {len(pe.data):#x}  "
          f"cert-end {pe.sec_off + pe.sec_size:#x}")
    print("sections:")
    for s in pe.secs:
        print(f"  {s['name']:10} RVA {s['va']:#010x} VS {s['vs']:#08x} raw {s['ro']:#010x} RS {s['rs']:#08x} "
              f"raw-end {s['ro'] + s['rs']:#010x}")

    print("\n== patch site A ==")
    for rva in (0x2155F0, 0x215624, 0x215628, 0x215638, 0x215644):
        off = pe.rva2off(rva, 4)
        print(f"RVA {rva:#x} -> file {off:#x}  bytes {pe.data[off:off + 4].hex(' ')}")
    print(disasm(SRC, pe.va(0x2155F0), pe.va(0x215660)))

    print("\n== notification table ==")
    off = pe.rva2off(TABLE_RVA, 0x2C * 16)
    print(f"table RVA {TABLE_RVA:#x} -> file off {off:#x} (0x2C*16={0x2C * 16} bytes)")
    print(f"{'id':>4} {'entry_rva':>10} {'entry_off':>10} {'id_field':>8} {'reserved':>8} {'handler':>18} {'handler_rva':>12}")
    for nid in range(0x2C):
        er = TABLE_RVA + nid * 16
        eo = pe.rva2off(er, 16)
        eid, res, handler = struct.unpack_from("<IIQ", pe.data, eo)
        hrva = handler - pe.image_base if pe.va(0) <= handler < pe.va(pe.size_image) else None
        mark = ""
        if nid in ZERO_IDS:
            mark = "  ZERO"
        elif nid in KEPT_IDS:
            mark = "  KEEP"
        print(f"{nid:#04x} {er:#10x} {eo:#10x} {eid:#8x} {res:#8x} {handler:#018x} "
              f"{(hrva if hrva is not None else -1):#12x}{mark}")

    print("\n== handler code for LPI ids (first bytes) ==")
    for nid in range(0x22, 0x29):
        eo = pe.rva2off(TABLE_RVA + nid * 16, 16)
        handler = u64(pe.data, eo + 8)
        hrva = handler - pe.image_base
        ho = pe.rva2off(hrva, 4)
        print(f"id {nid:#x}: handler {handler:#x} rva {hrva:#x} file {ho:#x} bytes {pe.data[ho:ho + 4].hex(' ')}")


if __name__ == "__main__":
    sys.exit(main())
