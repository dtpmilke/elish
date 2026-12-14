# offline PE analysis: sections, table bytes at RVA 0x1bbe88/0x1bbe98, disasm xref scan
import struct, re, json, hashlib, sys

SYS = "C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys"
DIS = "C:/elish-pc/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt"
OUT = "C:/elish-pc/work/tasks/gpu-65a001-dispatch/tables/evidence.json"

data = open(SYS, "rb").read()
sha1 = hashlib.sha1(data).hexdigest()

pe_off = struct.unpack_from("<I", data, 0x3C)[0]
assert data[pe_off:pe_off+4] == b"PE\x00\x00"
nsec = struct.unpack_from("<H", data, pe_off+6)[0]
opt_off = pe_off + 24
magic = struct.unpack_from("<H", data, opt_off)[0]
image_base = struct.unpack_from("<Q", data, opt_off+24)[0]  # PE32+
sec_off = opt_off + struct.unpack_from("<H", data, pe_off+20)[0]

sections = []
for i in range(nsec):
    s = data[sec_off+i*40: sec_off+(i+1)*40]
    name = s[0:8].rstrip(b"\x00").decode("ascii", "replace")
    vsize, vaddr, rawsize, rawoff = struct.unpack_from("<IIII", s, 8)
    sections.append({"name": name, "vaddr": vaddr, "vsize": vsize,
                     "rawoff": rawoff, "rawsize": rawsize})

def rva2off(rva):
    for s in sections:
        if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["rawsize"]):
            return s["rawoff"] + (rva - s["vaddr"]), s["name"]
    return None, None

def dump(rva, n=0x40):
    off, sec = rva2off(rva)
    b = data[off:off+n]
    qwords = []
    for j in range(0, n, 8):
        if j+8 <= len(b):
            qwords.append(struct.unpack_from("<Q", b, j)[0])
    return {"rva": rva, "section": sec, "fileoff": off, "hex": b.hex(), "qwords": qwords}

ev = {"sha1": sha1, "image_base": image_base, "sections": sections,
      "tables": {"1bbe88": dump(0x1bbe88), "1bbe98": dump(0x1bbe98)}}

# also dump a wider window around both
ev["window"] = dump(0x1bbe70, 0x80)

# classify qwords: are they image pointers (VA inside image)?
def sec_of_rva(rva):
    for s in sections:
        if s["vaddr"] <= rva < s["vaddr"] + s["vsize"]:
            return s["name"]
    return None
for t in ("1bbe88", "1bbe98"):
    cls = []
    for q in ev["tables"][t]["qwords"]:
        if q == 0:
            cls.append("zero")
        elif image_base <= q < image_base + max(s["vaddr"]+s["vsize"] for s in sections):
            cls.append("VA->" + str(sec_of_rva(q - image_base)) + "+0x%x" % (q - image_base))
        else:
            cls.append("data")
    ev["tables"][t]["qword_class"] = cls

json.dump(ev, open(OUT, "w"), indent=1)
print("sha1", sha1)
print("image_base 0x%x" % image_base)
for s in sections:
    print("SEC %-8s VA 0x%08x vsize 0x%x raw 0x%x rsize 0x%x" % (s["name"], s["vaddr"], s["vsize"], s["rawoff"], s["rawsize"]))
for t in ("1bbe88", "1bbe98"):
    d = ev["tables"][t]
    print("\nTABLE %s sec=%s fileoff=0x%x" % (t, d["section"], d["fileoff"]))
    for i, (q, c) in enumerate(zip(d["qwords"], d["qword_class"])):
        print("  +0x%02x: 0x%016x  %s" % (i*8, q, c))
