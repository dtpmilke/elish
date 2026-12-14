"""Build a name -> BYTE offset table for Adreno A6xx (a650) registers.

Source: Linux kernel register XMLs (word-indexed, GPU-space absolute):
  drivers/gpu/drm/msm/registers/adreno/a6xx.xml
  drivers/gpu/drm/msm/registers/adreno/a6xx_gmu.xml
byte offset in the GPU register space (base 0x03D00000) = word_index * 4.

Usage:
  python regtable.py <dir-with-xml> [name-substring ...]
"""
import sys
import os
import re
import xml.etree.ElementTree as ET

NS = "{http://nouveau.freedesktop.org/}"
# domains/files that live in GPU register space
FILES = ["a6xx_gmu.xml", "a6xx.xml"]


def parse(path):
    out = {}
    root = ET.parse(path).getroot()
    for dom in root.iter(NS + "domain"):
        for el in dom:
            tag = el.tag.replace(NS, "")
            if tag not in ("reg32", "reg64"):
                continue
            name = el.get("name")
            off = el.get("offset")
            variants = el.get("variants") or ""
            if off is None or name is None:
                continue
            # keep A6xx-compatible entries only
            if variants and not re.search(r"A6XX", variants):
                continue
            if variants and re.match(r"^A(7XX|8XX)", variants):
                continue
            word = int(off, 0)
            out[name] = (word * 4, word, tag)
    return out


def main():
    d = sys.argv[1]
    pats = [p.lower() for p in sys.argv[2:]]
    table = {}
    for f in FILES:
        p = os.path.join(d, f)
        if os.path.exists(p):
            table.update(parse(p))
    items = sorted(table.items(), key=lambda kv: kv[1][0])
    shown = 0
    for name, (byte, word, tag) in items:
        if pats and not any(p in name.lower() for p in pats):
            continue
        # offset relative to GMU block base 0x6A000, if inside it
        rel = ""
        if 0x6A000 <= byte < 0x9A000:
            rel = " gmu_rel=0x%05x" % (byte - 0x6A000)
        print("%-46s byte=0x%06x word=0x%05x%s" % (name, byte, word, rel))
        shown += 1
    print("--- %d shown of %d parsed" % (shown, len(table)))


if __name__ == "__main__":
    main()
