#!/usr/bin/env python3
# id-normalization/analyze2.py - пулы 2b5c4x, контекст записи 2aee44, условия fn 2b4xxx, тело caller 2b5c90.
import re, struct, json
ROOT = "C:/elish-pc"
DIS = ROOT + "/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt"
SYS = ROOT + "/work/dev/signed/qcdxkm8250-s4a-p1c.sys"
idx = {}; order = []
rx = re.compile(r"^([0-9a-f]{8,}):\s+([0-9a-f]+)\s+\t(\S+)\s*(.*)")
for line in open(DIS, encoding="utf-8", errors="replace"):
    m = rx.match(line)
    if m:
        a = int(m.group(1), 16); idx[a] = (m.group(3), m.group(4)); order.append(a)
order.sort()

def body(lo, hi):
    return [f"{a:x}: {idx[a][0]} {idx[a][1]}" for a in order if lo <= a <= hi]

def fn_start(a):
    for x in reversed(order):
        if x >= a:
            continue
        i, o = idx[x]
        if (i == "stp" and "sp, #-" in o and "]!" in o) or (i == "sub" and o.startswith("sp, sp")):
            return x
    return None

def pool(vas):
    out = {}
    with open(SYS, "rb") as f:
        for va in vas:
            f.seek(va - 0x140000000 - 0x94000)
            out[hex(va)] = hex(struct.unpack("<I", f.read(4))[0])
    return out

res = {}
res["pools"] = pool([0x1402b5c38, 0x1402b5c3c, 0x1402b5c40, 0x1402b5c48, 0x1402b5c4c,
                     0x1402b5c50, 0x1402b5c54, 0x1402b5c58, 0x1402b5c5c, 0x1402b5c60,
                     0x1402b5c64, 0x1402b5c68, 0x1402b5c6c, 0x1402b5c70, 0x1402b5c74])
s = fn_start(0x1402aee44)
res["fn_2aee44_start"] = hex(s)
res["w2aee44_win"] = body(max(s, 0x1402aee44 - 0x120), 0x1402aee44 + 0x30)
hits = []
blrx = re.compile(r"^([0-9a-f]+): [0-9a-f]+\s+\tbl\t0x([0-9a-f]+)")
for line in open(DIS, encoding="utf-8", errors="replace"):
    m = blrx.match(line)
    if m and int(m.group(2), 16) == s:
        hits.append(hex(int(m.group(1), 16)))
res["xref_2aee44_fn"] = hits
res["caller_2b5c90"] = body(0x1402b5c90, 0x1402b5cd8)
res["caller_2b5c90_pre_writer"] = body(0x1402b62e0, 0x1402b63a0)
for site in (0x1402b4c20, 0x1402b4d4c, 0x1402b4348, 0x1402b4d80, 0x1402b4f28, 0x1402b52b0):
    res["win_" + hex(site)] = body(site - 0x30, site + 0x70)
json.dump(res, open(ROOT + "/work/tasks/gpu-65a001-dispatch/id-normalization/evidence2.json", "w",
                    encoding="utf-8"), indent=1, ensure_ascii=False)
print("pools", json.dumps(res["pools"], indent=0))
print("start2aee44", res["fn_2aee44_start"], "xref", res["xref_2aee44_fn"])
print("=== w2aee44_win"); print("\n".join(res["w2aee44_win"]))
print("=== caller_2b5c90"); print("\n".join(res["caller_2b5c90"]))
print("=== caller_pre_writer"); print("\n".join(res["caller_2b5c90_pre_writer"]))
