#!/usr/bin/env python3
"""Scan a compiled ACPI DSDT for the QCOM253A device node and list the
memory resources (_CRS) declared inside it.

Why: the GPU driver maps whatever _CRS declares. We need to know whether the
mapped range covers the GMU block (GPU base + 0x6a000 .. +0x8ec30), because the
A2 debugger script reads GMU/RSCC registers through the driver's mapping base.

AML descriptors handled:
  0x86 Memory32Fixed        : 86 09 00 00 <base u32> <len u32>
  0x85 Memory32             : 85 <len byte> <min u32> <max u32> <align u32> <len u32>
  0x8A QWordMemory          : 8A <len byte> <flags> <gran u64> <min u64> <max u64>
                              <trans u64> <len u64> ...
  0x87 DWordSpace / 0x88 WordSpace: skipped (I/O, not memory)

Output: every memory descriptor found within N bytes after each 'QCOM253A'
occurrence, with absolute file offset.
"""
import sys, struct

NAME = b"QCOM253A"
WINDOW = 8192          # bytes after the name to scan
LOOKBEHIND = 64        # AML stores _HID before _CRS; keep a small margin


def find_all(buf, needle):
    out, i = [], buf.find(needle)
    while i != -1:
        out.append(i)
        i = buf.find(needle, i + 1)
    return out


def decode(buf, start, end):
    hits = []
    i = start
    while i < end - 4:
        op = buf[i]
        if op == 0x86 and buf[i + 1] == 0x09 and buf[i + 2] == 0x00 and buf[i + 3] == 0x00:
            base, length = struct.unpack_from("<II", buf, i + 4)
            hits.append(("Memory32Fixed", i, base, length))
            i += 12
            continue
        if op == 0x8A:
            ln = buf[i + 1]
            if 20 <= ln <= 60 and i + ln <= end:
                body = buf[i + 2:i + 1 + ln]
                try:
                    _flags = body[0]
                    gran, mn, mx, tr, length = struct.unpack_from("<QQQQQ", body, 1)
                    hits.append(("QWordMemory", i, mn, length))
                    i += 1 + ln
                    continue
                except struct.error:
                    pass
        if op == 0x85:
            ln = buf[i + 1]
            if ln >= 17 and i + 1 + ln <= end:
                body = buf[i + 2:i + 1 + ln]
                mn, mx, al, length = struct.unpack_from("<IIII", body, 0)
                hits.append(("Memory32", i, mn, length))
                i += 1 + ln
                continue
        i += 1
    return hits


def main(path):
    buf = open(path, "rb").read()
    print(f"file: {path}  size: {len(buf)}")
    names = find_all(buf, NAME)
    print(f"'QCOM253A' occurrences: {len(names)} at {[hex(x) for x in names]}")
    if not names:
        # fall back: show every memory descriptor in the whole DSDT
        print("\nno QCOM253A -> dumping all memory descriptors (base >= 0x30000000)")
        for kind, off, base, length in decode(buf, 0, len(buf)):
            if base >= 0x30000000:
                print(f"  {kind:14s} off=0x{off:06x} base=0x{base:09x} len=0x{length:x} end=0x{base+length:09x}")
        return
    seen = set()
    for n in names:
        lo = max(0, n - LOOKBEHIND)
        hi = min(len(buf), n + WINDOW)
        print(f"\n--- window 0x{lo:06x}..0x{hi:06x} (name at 0x{n:06x}) ---")
        for kind, off, base, length in decode(buf, lo, hi):
            key = (kind, base, length)
            print(f"  {kind:14s} off=0x{off:06x} base=0x{base:09x} len=0x{length:x} end=0x{base+length:09x}")
            seen.add(key)
    print("\n--- verdict for A2 ---")
    GPU_BASE = 0x03D00000
    need = [0x07E000, 0x06A200, 0x08EC30]   # GMU / SPTPRAC / AO blocks (offset from GPU base)
    for kind, base, length in sorted(seen, key=lambda x: x[1]):
        cover = [hex(o) for o in need if base <= GPU_BASE + o < base + length]
        print(f"  {kind} 0x{base:09x}..0x{base+length:09x} covers_offsets={cover if cover else 'none'}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else r"C:/elish-pc/work/acpi-live-20261105/DSDT.aml")
