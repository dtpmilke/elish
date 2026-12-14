"""Print bitfield layouts for named A6xx registers (kernel register XMLs).

Usage: python regbits.py <dir-with-xml> RBBM_STATUS CP_STATUS_1 ...
"""
import sys
import os
import re
import xml.etree.ElementTree as ET

NS = "{http://nouveau.freedesktop.org/}"
FILES = ["a6xx_gmu.xml", "a6xx.xml", "adreno_common.xml"]


def load(d):
    regs, bits = {}, {}
    for f in FILES:
        p = os.path.join(d, f)
        if not os.path.exists(p):
            continue
        root = ET.parse(p).getroot()
        for dom in root.iter(NS + "domain"):
            for el in dom:
                tag = el.tag.replace(NS, "")
                if tag in ("reg32", "reg64") and el.get("name") and el.get("offset"):
                    regs[el.get("name")] = (int(el.get("offset"), 0) * 4, el.get("type"), el.get("variants") or "")
                elif tag == "bitset" and el.get("name"):
                    fl = []
                    for bf in el:
                        if bf.tag.replace(NS, "") != "bitfield":
                            continue
                        pos = bf.get("pos")
                        lo, hi = bf.get("low"), bf.get("high")
                        if pos is not None:
                            lo = hi = pos
                        fl.append((int(hi, 0), int(lo, 0), bf.get("name")))
                    bits[el.get("name")] = sorted(fl, reverse=True)
    return regs, bits


def main():
    d = sys.argv[1]
    regs, bits = load(d)
    for name in sys.argv[2:]:
        hit = [k for k in regs if k == name] or [k for k in regs if name.upper() in k]
        for k in hit[:6]:
            byte, typ, var = regs[k]
            if var and re.match(r"^A(7XX|8XX)", var):
                continue
            print("== %s byte=0x%06x word=0x%05x type=%s var=%s" % (k, byte, byte // 4, typ, var))
            if typ and typ in bits:
                for hi, lo, nm in bits[typ]:
                    print("     [%d:%d] %s" % (hi, lo, nm))
            if not hit:
                print("   (no bitfield type)")


if __name__ == "__main__":
    main()
