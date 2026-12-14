#!/usr/bin/env python3
"""Decode the _CRS resource template of the GPU0 (QCOM253A) device from the
elish DSDT dump.

Layout used for Memory32Fixed (ACPI 6.x):
  0x86 | Length(2 = 0x0009) | Information(1) | BaseAddress(4) | RangeLength(4)

Also decodes ExtendedInterrupt (0x89) and QWordMemory (0x8A) so the whole
aperture list comes out. Prints each descriptor with its absolute file offset.
"""
import struct

PATH = r"C:/elish-pc/work/acpi-live-20261105/DSDT.aml"
START = 0x45afa          # first 0x86 of GPU0's ABUF template
END = 0x45c2a            # just past the last descriptor (0x79 = EndTag)


def main():
    buf = open(PATH, "rb").read()
    i, n = START, 0
    print(f"{'#':>2} {'kind':18s} {'off':>8} {'base':>12} {'length':>10}  end")
    while i < END:
        op = buf[i]
        if op == 0x86:
            info = buf[i + 3]
            base, length = struct.unpack_from("<II", buf, i + 4)
            print(f"{n:2d} {'Memory32Fixed':18s} 0x{i:06x} 0x{base:010x} 0x{length:08x}  0x{base+length:010x}"
                  f"   info=0x{info:02x}")
            i += 12
            n += 1
        elif op == 0x89:
            ln = struct.unpack_from("<H", buf, i + 1)[0]
            flags = buf[i + 3]
            cnt = buf[i + 4]
            irqs = struct.unpack_from("<" + "I" * cnt, buf, i + 5)
            print(f"{n:2d} {'ExtInterrupt':18s} 0x{i:06x} {'-':>12} {'-':>10}  "
                  f"irq={[hex(x) for x in irqs]} flags=0x{flags:02x} (len={ln})")
            i += 3 + ln
            n += 1
        elif op == 0x8A:
            ln = struct.unpack_from("<H", buf, i + 1)[0]
            flags = buf[i + 3]
            gran, mn, mx, tr, length = struct.unpack_from("<QQQQQ", buf, i + 4)
            print(f"{n:2d} {'QWordMemory':18s} 0x{i:06x} 0x{mn:010x} 0x{length:08x}  0x{mn+length:010x}"
                  f"   flags=0x{flags:02x}")
            i += 3 + ln
            n += 1
        elif op == 0x79:      # EndTag
            print(f"      EndTag at 0x{i:06x}")
            break
        else:
            print(f"      unknown op 0x{op:02x} at 0x{i:06x} -- stop")
            break

    # Which GMU-related offsets does the largest aperture cover?
    print("\nGMU offsets relative to the GPU aperture base (Linux a6xx layout):")
    for name, off in [("GMU_CM3_SYSRESET", 0x07E000), ("SPTPRAC", 0x06A200),
                      ("GMU_AO / RSCC", 0x08EC30), ("HFI", 0x07E600),
                      ("GPU_CC", 0x090000)]:
        print(f"  {name:18s} +0x{off:06x}")


if __name__ == "__main__":
    main()
