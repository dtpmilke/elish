# pass 3: diff target tables, disasm context windows, adrp xref of 1bbe88/1bbe98
import struct, json, re

SYS = "C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys"
DIS = "C:/elish-pc/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt"
OUT = "C:/elish-pc/work/tasks/gpu-65a001-dispatch/tables/evidence3.json"

data = open(SYS, "rb").read()
sections = [(".text",0x2000,0x147dfc,0x600),(".rdata",0x14a000,0x53254,0x148400),
 (".data",0x19e000,0xb91a8,0x19b800),("PAGE",0x25e000,0xf7714,0x1ca000)]
def rva2off(rva):
    for n,va,vs,ro in sections:
        if va <= rva < va + vs:
            return ro + (rva - va), n
    return None, None

ev = {}
# table A 0x1b0c10 len to next ptr target 0x1b0ff0 (0x3e0), table B 0x1b0ff0 len 0x3e0 too
offA,_ = rva2off(0x1b0c10); offB,_ = rva2off(0x1b0ff0)
A = data[offA:offA+0x3e0]; B = data[offB:offB+0x3e0]
diffs = [i for i in range(0x3e0) if A[i] != B[i]]
ev["table_diff"] = {"len": 0x3e0, "num_diff_bytes": len(diffs), "first_diffs": diffs[:32]}
print("table A(1b0c10) vs B(1b0ff0): %d differing bytes of 0x3e0" % len(diffs))
for i in diffs[:10]:
    print("  off 0x%x: A=%02x B=%02x" % (i, A[i], B[i]))

# entry structure check: stride 0x20 {qword key, ptr data, dword count, ptr name(rdata)}
def parse(base_rva, buf, n=0x19):
    rows = []
    for i in range(n):
        o = i*0x20
        if o+0x20 > len(buf): break
        key = struct.unpack_from("<Q", buf, o)[0]
        p1  = struct.unpack_from("<Q", buf, o+8)[0]
        cnt = struct.unpack_from("<I", buf, o+16)[0]
        p2  = struct.unpack_from("<Q", buf, o+24)[0]
        rows.append({"i": i, "key": hex(key), "p1": hex(p1), "cnt": cnt, "p2": hex(p2)})
    return rows
ev["A_entries"] = parse(0x1b0c10, A)
ev["B_entries"] = parse(0x1b0ff0, B)
samed = all(ev["A_entries"][i] == ev["B_entries"][i] for i in range(min(len(ev["A_entries"]),len(ev["B_entries"]))))
print("entries parsed identical:", samed, "nA", len(ev["A_entries"]), "nB", len(ev["B_entries"]))
# first dword of each table is 0? qword at +0 = 0x0e00000000 both
# try reading rdata strings at p2 of entry0
def cstr_at_rva(rva, maxlen=64):
    off, sec = rva2off(rva)
    if off is None: return None
    end = data.find(b"\x00", off, off+maxlen)
    return data[off:end].decode("ascii", "replace")
IB = 0x140000000
ev["A0_name"] = cstr_at_rva(ev["A_entries"][0]["p2"] and int(ev["A_entries"][0]["p2"],16)-IB)
print("A entry0:", ev["A_entries"][0], "name:", ev["A0_name"])

# ---- disasm ----
lines = open(DIS, "r", errors="replace").read().splitlines()
def find_addr(addr):
    tok = "%x:" % addr
    for i, l in enumerate(lines):
        if tok in l[:20]:
            return i
    return None
def window(addr, before=12, after=12):
    i = find_addr(addr)
    if i is None: return ["<addr 0x%x not found>" % addr]
    return lines[max(0,i-before):i+after+1]

ev["ctx_writer"]  = window(0x2bb098, 20, 4)
ev["ctx_reader"]  = window(0x2adc3c, 8, 16)
ev["chip_lit_1"]  = window(0x2b54fc, 8, 4)
ev["chip_lit_4"]  = window(0x2b882c, 8, 4)
ev["fn_2ac3c0"]   = window(0x2ac3c0, 0, 90)

# adrp/add xref to 0x1bbe88 or 0x1bbe98: look for '1bb' adrp pages or '#0xe88'/'#0xe98'
adrp_hits = [l for l in lines if re.search(r"adrp.*0x1401bb000", l)]
add_hits  = [l for l in lines if re.search(r"#0xe88\b|#0xe98\b", l)]
ev["adrp_1bb"] = adrp_hits[:20]
ev["add_e88_e98"] = add_hits[:20]
print("\nadrp 0x1401bb000 hits:", len(adrp_hits))
for h in adrp_hits[:10]: print("  " + h)
print("add #0xe88/#0xe98 hits:", len(add_hits))
for h in add_hits[:10]: print("  " + h)

# search any textual mention of table addresses as computed comments
c = [l for l in lines if "1401bbe8" in l]
ev["va_mentions"] = c[:20]
print("mentions of 1401bbe8x:", len(c))
for h in c[:10]: print("  " + h)

json.dump(ev, open(OUT, "w"), indent=1)
print("\n--- ctx writer window ---"); [print(l) for l in ev["ctx_writer"]]
print("\n--- chip lit1 window ---"); [print(l) for l in ev["chip_lit_1"]]
print("\n--- fn 2ac3c0 head ---"); [print(l) for l in ev["fn_2ac3c0"][:60]]
