# pass 4: writer fn full head, reader context, literal pools values
import struct, json

SYS = "C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys"
DIS = "C:/elish-pc/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt"
OUT = "C:/elish-pc/work/tasks/gpu-65a001-dispatch/tables/evidence4.json"

data = open(SYS, "rb").read()
sections = [(".text",0x2000,0x147dfc,0x600),(".rdata",0x14a000,0x53254,0x148400),
 (".data",0x19e000,0xb91a8,0x19b800),("PAGE",0x25e000,0xf7714,0x1ca000)]
def rva2off(rva):
    for n,va,vs,ro in sections:
        if va <= rva < va + vs: return ro + (rva - va), n
    return None, None
def d32(rva):
    off,_ = rva2off(rva); return struct.unpack_from("<I", data, off)[0]

lines = open(DIS, "r", errors="replace").read().splitlines()
def find_addr(addr):
    tok = "%x:" % addr
    for i, l in enumerate(lines):
        if l.startswith("140") and tok in l[:16]: return i
    # fallback: substring in left part
    for i, l in enumerate(lines):
        if tok in l[:20]: return i
    return None
def window(addr, b=10, a=10):
    i = find_addr(addr)
    if i is None: return ["<not found 0x%x>" % addr]
    return lines[max(0,i-b):i+a+1]

ev = {}
# literal loaded in fn 2ac3c0 at 0x2ac404 from 0x2accc8
ev["lit_2accc8"] = hex(d32(0x2accc8))
# literal pool at 0x2b54f8 (chip ids) - dump 8 dwords
ev["chip_pool_2b54f8"] = [hex(d32(0x2b54f8 + 4*i)) for i in range(8)]
# head of writer function: find function start before 0x2bb064 (search backwards for stp x29,x30)
i = find_addr(0x2bb098)
start = None
for j in range(i, max(0, i-400), -1):
    if "stp\tx29, x30" in lines[j] or "stp x29, x30" in lines[j]:
        start = j; break
ev["writer_fn"] = lines[start:i+6] if start is not None else ["start not found"]
ev["writer_fn_start_line"] = lines[start] if start is not None else None
# reader context
ev["reader_ctx"] = window(0x2adc3c, 14, 20)
# find function containing reader: search backward from reader for stp
ir = find_addr(0x2adc3c)
rstart = None
for j in range(ir, max(0, ir-6000), -1):
    if "stp\tx29, x30" in lines[j] or "stp x29, x30" in lines[j]:
        rstart = j; break
ev["reader_fn_start"] = lines[rstart] if rstart is not None else None
ev["reader_fn_head"] = lines[rstart:rstart+40] if rstart is not None else []

# find all ldr literal referencing 0x2b54fc (chip 65a001 literal) in fn ending 0x2b54f0
# ldr wN, 0x...<...0x2b54fc>
import re
refs = [l for l in lines if "0x1402b54fc" in l and "ldr" in l]
ev["chip65a001_ldr_refs"] = refs[:10]

# does writer fn also reference 0x1bbe88 (add x?, x21, #0xe88)?
ev["writer_refs_e88"] = [l for l in ev["writer_fn"] if "#0xe88" in l]

json.dump(ev, open(OUT, "w"), indent=1)
print("lit_2accc8 =", ev["lit_2accc8"])
print("chip pool @2b54f8:", ev["chip_pool_2b54f8"])
print("chip65a001 ldr refs:", ev["chip65a001_ldr_refs"])
print("writer fn start:", ev["writer_fn_start_line"])
print("writer refs e88:", ev["writer_refs_e88"])
print("--- writer fn full ---")
for l in ev["writer_fn"]: print(l)
print("--- reader fn start:", ev["reader_fn_start"])
print("--- reader ctx ---")
for l in ev["reader_ctx"]: print(l)
