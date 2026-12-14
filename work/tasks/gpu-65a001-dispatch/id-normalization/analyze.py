#!/usr/bin/env python3
# id-normalization/analyze.py — статический анализ записей ctx+0x1130 и условий 0x65a001.
# Только чтение disasm + дамп literal pool из .sys. Устройств не касается.
import re, struct, json, sys

ROOT = "C:/elish-pc"
DIS = ROOT + "/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt"
SYS = ROOT + "/work/dev/signed/qcdxkm8250-s4a-p1c.sys"

# --- индекс дизасма: addr -> text, и список (line, addr) ---
idx = {}
order = []
rx = re.compile(r"^([0-9a-f]{8,}):\s+([0-9a-f]+)\s+\t(\S+)\s*(.*)")
for line in open(DIS, encoding="utf-8", errors="replace"):
    m = rx.match(line)
    if m:
        a = int(m.group(1), 16)
        idx[a] = (m.group(3), m.group(4))
        order.append(a)
order.sort()

def body(lo, hi):
    return [(a, idx[a]) for a in order if lo <= a <= hi]

def find_fn_start(addr):
    # вверх до stp x..., [sp, #-...]! или sub sp, sp
    for a in reversed(order):
        if a >= addr:
            continue
        ins, ops = idx[a]
        if ins == "stp" and "sp, #-" in ops and "]!" in ops:
            return a
        if ins == "sub" and ops.startswith("sp, sp"):
            return a
    return None

def find_fn_end(addr, limit=0x2000):
    for a in order:
        if a < addr:
            continue
        if a - addr > limit:
            return a
        ins, ops = idx[a]
        if ins == "ret":
            return a
    return None

def litpool(va_list):
    """Дамп dwords из .sys: PAGE VA base 0x25e000(raw 0x1ca000) -> RVA->file = r-0x94000."""
    out = {}
    with open(SYS, "rb") as f:
        for va in va_list:
            rva = va - 0x140000000
            off = rva - 0x94000
            f.seek(off)
            out[hex(va)] = [hex(x) for x in struct.unpack("<4I", f.read(16))]
    return out

res = {}

# 1. fn 0x2b55d8: полное тело + backward-trace w11/w27/w10/w25 к сайтам str
s = 0x1402b55d8
e = find_fn_end(s, 0x800)
res["fn_2b55d8"] = dict(end=hex(e), text=[f"{a:x}: {idx[a][0]} {idx[a][1]}" for a, _ in body(s, e)])

# 2. fn, содержащая 2aee44
s2 = find_fn_start(0x1402aee44)
e2 = find_fn_end(0x1402aee44, 0x4000)
res["fn_of_2aee44"] = dict(start=hex(s2), end=hex(e2),
    text=[f"{a:x}: {idx[a][0]} {idx[a][1]}" for a, _ in body(max(s2, 0x1402aee44 - 0x600), 0x1402aee44 + 0x40)])

# 3. вызывающие: bl на 2b55d8, 2bafc8, fn_of_2aee44 — уже известны адреса bl-сайтов; найти их функции
callers = {}
for site, tgt in [(0x1402b5cc4, 0x1402b55d8), (0x1402b635c, 0x1402bafc8)]:
    fs = find_fn_start(site)
    fe = find_fn_end(site, 0x4000)
    callers[hex(tgt)] = dict(bl_site=hex(site), caller_fn=hex(fs), caller_end=hex(fe))
res["callers"] = callers
# bl на fn_of_2aee44 и на caller_fn'ы
targets = {s2: "fn_2aee44", int(callers["0x1402b55d8"]["caller_fn"], 16): "caller_2b55d8",
           int(callers["0x1402bafc8"]["caller_fn"], 16): "caller_2bafc8", 0x1402b55d8: "fn_2b55d8",
           0x1402bafc8: "writer_2bafc8"}
blx = re.compile(r"^([0-9a-f]+): [0-9a-f]+\s+\tbl\t0x([0-9a-f]+)")
res["xrefs"] = {hex(t): [] for t in targets}
for line in open(DIS, encoding="utf-8", errors="replace"):
    m = blx.match(line)
    if m:
        t = int(m.group(2), 16)
        if t in targets:
            res["xrefs"][hex(t)].append(hex(int(m.group(1), 16)))

# 4. тело caller'а writer'а 2bafc8 вокруг bl-сайта (условия вызова)
cf = int(callers["0x1402bafc8"]["caller_fn"], 16)
ce = int(callers["0x1402bafc8"]["caller_end"], 16)
res["caller_2bafc8_body"] = [f"{a:x}: {idx[a][0]} {idx[a][1]}" for a, _ in body(max(cf, 0x1402b635c - 0x500), 0x1402b635c + 0x60)]

# 5. тело caller'а 2b55d8 вокруг bl-сайта
cf2 = int(callers["0x1402b55d8"]["caller_fn"], 16)
res["caller_2b55d8_body"] = [f"{a:x}: {idx[a][0]} {idx[a][1]}" for a, _ in body(max(cf2, 0x1402b5cc4 - 0x300), 0x1402b5cc4 + 0x60)]

# 6. читатели [x21+0x1130] в 0x2b4xxx (другой dispatch): окно вокруг каждого ldr + cmp
for site in (0x1402b4348, 0x1402b4d80, 0x1402b4f28, 0x1402b52b0):
    fs = find_fn_start(site)
    res.setdefault("readers_2b4", {})[hex(site)] = dict(fn=hex(fs),
        text=[f"{a:x}: {idx[a][0]} {idx[a][1]}" for a, _ in body(site - 0x40, site + 0x80)])

# 7. literal pools
res["pools"] = litpool([0x1402b55c8, 0x1402b54f8, 0x1402bb0b0])

out = ROOT + "/work/tasks/gpu-65a001-dispatch/id-normalization/evidence.json"
json.dump(res, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("OK", out)
print(json.dumps({k: (v if k in ("pools", "xrefs", "callers") else "...")
                  for k, v in res.items()}, indent=1, ensure_ascii=False)[:1500])
