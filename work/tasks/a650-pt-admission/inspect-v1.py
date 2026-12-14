"""Review pinned provider call edges. No pointers are used at runtime."""
from pathlib import Path
import runpy,struct,bisect,re
v=runpy.run_path(str(Path(__file__).with_name("verify-completion.py")))["v"]
b=v["b"]
d=b.OPTIONAL_HEADER.DATA_DIRECTORY[3]
starts=sorted(r for r,_ in struct.iter_unpack("<II",b.get_data(d.VirtualAddress,d.Size)) if r)
def enclosing(pc):return starts[bisect.bisect_right(starts,pc)-1]
slots={}
for pc in range(0x7134,0x7350,4):
    row=list(v["code"](b,pc,pc+12))
    if len(row)!=3:continue
    s=" ".join(i.mnemonic+" "+i.op_str for i in row)
    m=re.fullmatch(r"adrp x8, #(0x\w+) add x8, x8, #(0x\w+) str x8, \[sp, #(0x\w+)\]",s)
    if m:
        page,delta,off=map(lambda x:int(x,16),m.groups())
        slots[off-0x1f8]=page+delta
edges={}
for sec in b.sections:
    if not sec.Characteristics & 0x20000000:continue
    data=sec.get_data()
    for off in range(0,len(data)-3,4):
        w=struct.unpack_from('<I',data,off)[0]
        pc=sec.VirtualAddress+off
        if w>>26!=0x25 or pc<starts[0]:continue
        dest=pc+(((w&0x3ffffff)^0x2000000)-0x2000000)*4
        edges.setdefault(dest,[]).append((pc,enclosing(pc)))
def callers(fn):
    return [(hex(pc),hex(src)) for pc,src in edges.get(fn,[])]
for target in (0x12d50,0x12da8,0x12e00,0x1aba8,0x27340):
    print(hex(target),callers(target))
print("Slots",len(slots))
for k,fn in sorted(slots.items()):
    direct=[dst for dst,ls in edges.items() if dst!=0x1f60 and any(src==fn for pc,src in ls)]
    print(f"{k:03x} {fn:05x}",*(hex(x) for x in direct))
assert set(slots)==set(range(0x28,0x198,8))-{0x168}
assert slots[0x188]==0x35700 and slots[0x98]==0x33630
assert set(edges[0x1aba8])=={(0x27588,0x27340)}
assert set(edges[0x27340])=={(0x2baa8,0x2b690),(0x30228,0x2feb0),
                           (0x30d8c,0x30a88),(0x35794,0x35700)}
v["verify"](b,{
0x27efc:"add x9, x8, #0x38",0x27f00:"ldr w8, [sp, #0x1c]",0x27f04:"str w8, [x9]",
0x27f0c:"orr w9, w8, #1",0x27f24:"and w9, w8, #0xfffffffe",
0x2ba94:"add x8, x8, #0x38",0x2ba9c:"tbz w8, #1, #0x2bb28",
0x2baa8:"bl #0x27340",0x1ac9c:"tbz w8, #1, #0x1acc8",
0x356f0:"mov w0, #0",0x356f4:"ret ",0x35844:"ldr w0, #0x35850",0x3584c:"ret "})
print("PASS 45 registration patterns. No +168 registration in this block.")
print("PASS +98 conditional internal sync uses bit 1. Initial zero creation flags do not set this bit.")
print("Only immediate BL sites checked. No independent CB3 completion observer established.")
# Reverse reachability for immediate BL only. Leaf helpers without .pdata
# and shared tails can be misattributed; use this for triage, not ABI proof.
def upstream(target):
    seen=set()
    todo=[target]
    while todo:
        node=todo.pop()
        if node in seen:continue
        seen.add(node)
        todo.extend(src for _,src in edges.get(node,[]))
    return sorted(hex(off) for off,entry in slots.items() if entry in seen)
for target in (0x12e00,0x12da8,0x27340,0x1aba8):
    print("Candidates by direct calls",hex(target),upstream(target))
