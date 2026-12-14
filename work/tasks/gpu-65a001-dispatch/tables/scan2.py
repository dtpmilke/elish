# pass 2: dump table targets + scan disasm for xref/chip-id/ctx+14b0/2ac3c0
import struct, json, re

SYS = "C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys"
DIS = "C:/elish-pc/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt"
OUT = "C:/elish-pc/work/tasks/gpu-65a001-dispatch/tables/evidence2.json"

data = open(SYS, "rb").read()
sections = [("DxKmdAto",0x1000,0xcc,0x400),(".text",0x2000,0x147dfc,0x600),
 (".rdata",0x14a000,0x53254,0x148400),(".data",0x19e000,0xb91a8,0x19b800),
 (".pdata",0x258000,0x5f88,0x1c4000),("PAGE",0x25e000,0xf7714,0x1ca000),
 ("PAGEDATA",0x356000,0xe2c,0x2c1800),("INIT",0x357000,0x1550,0x2c2800),
 (".rsrc",0x359000,0x508,0x2c3e00),(".reloc",0x35a000,0xfcc,0x2c4400)]
IB = 0x140000000

def rva2off(rva):
    for n,va,vs,ro in sections:
        if va <= rva < va + vs:
            return ro + (rva - va), n
    return None, None

def dump(rva, n):
    off, sec = rva2off(rva)
    b = data[off:off+n]
    return {"rva": rva, "section": sec, "fileoff": off, "hex": b.hex()}

def qwords(hexs):
    b = bytes.fromhex(hexs)
    return [struct.unpack_from("<Q", b, i)[0] for i in range(0, len(b)-7, 8)]
def dwords(hexs):
    b = bytes.fromhex(hexs)
    return [struct.unpack_from("<I", b, i)[0] for i in range(0, len(b)-3, 4)]

ev = {}
# raw window around 1bbe60..1bbee0
w = dump(0x1bbe60, 0x90)
ev["window_1bbe60"] = {**w, "qwords": [hex(q) for q in qwords(w["hex"])],
                        "dwords": [hex(d) for d in dwords(w["hex"])]}
# targets of pointers found
for r in (0x1b0c10, 0x1b0ff0):
    d = dump(r, 0x60)
    ev["target_%x" % r] = {**d, "qwords": [hex(q) for q in qwords(d["hex"])],
                            "dwords": [hex(x) for x in dwords(d["hex"])]}
# classify target qwords
def cls(q):
    if q == 0: return "zero"
    rva = q - IB
    off, sec = rva2off(rva)
    if sec: return "VA->%s+0x%x" % (sec, rva)
    return "data"
for k in list(ev):
    if k.startswith("target_") or k.startswith("window"):
        ev[k]["qword_class"] = [cls(q) for q in qwords(ev[k]["hex"])]

# ---- disasm scan ----
pats = {
  "tbl_1bbe88": re.compile(r"1bbe88", re.I),
  "tbl_1bbe98": re.compile(r"1bbe98", re.I),
  "chip_65a001": re.compile(r"65a001", re.I),
  "ctx_14b0": re.compile(r"#0x14b0|\+0x14b0|, 0x14b0|0x14b0\]", re.I),
  "fn_2ac3c0": re.compile(r"2ac3c0", re.I),
  "tbl_hi_1bbe": re.compile(r"#0x1bbe|, 0x1bbe", re.I),
}
hits = {k: [] for k in pats}
MAX = 40
with open(DIS, "r", errors="replace") as f:
    for ln, line in enumerate(f, 1):
        for k, p in pats.items():
            if len(hits[k]) < MAX and p.search(line):
                hits[k].append("%d|%s" % (ln, line.rstrip()[:200]))
ev["disasm_hits"] = hits

json.dump(ev, open(OUT, "w"), indent=1)

print("=== window 1bbe60 (section .data) ===")
for i, (q, c) in enumerate(zip(ev["window_1bbe60"]["qwords"], ev["window_1bbe60"]["qword_class"])):
    print("  +0x%02x (rva 0x%x): 0x%016s  %s" % (i*8, 0x1bbe60+i*8, q, c))
print("\n=== targets ===")
for r in (0x1b0c10, 0x1b0ff0):
    t = ev["target_%x" % r]
    print("target 0x%x sec=%s:" % (r, t["section"]))
    for i, (q, c) in enumerate(zip(t["qwords"], t["qword_class"])):
        print("  +0x%02x: 0x%016s  %s" % (i*8, q, c))
print("\n=== disasm hits ===")
for k, v in hits.items():
    print("## %s (%d hits shown)" % (k, len(v)))
    for h in v[:15]:
        print("  " + h)
