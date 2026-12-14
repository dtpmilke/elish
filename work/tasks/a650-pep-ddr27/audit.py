import sys, re, struct
from pathlib import Path
from uuid import UUID
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/"a650-pep-id"))
from inspect_pep import load, refs, ids, cs
p,b,h=load("qcpep")
assert h=="167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648"
print("qcpep",h)
for name in ("QCDX","qcsmmu"):
    _,data,digest=load(name)
    print(name,digest)
    print("classes",[(i,hex(data.index(UUID(i).bytes_le))) for i in ids if UUID(i).bytes_le in data])
for uid in ids:
    a=b.index(UUID(uid).bytes_le)
    print(uid,hex(a),[(hex(x),hex(y)) for x,y,_ in refs(p,b,[a])])
for m in re.finditer(rb"[ -~]{4,}",b):
    if re.search(rb"icb|bandwidth|rpmh|/ddr|/bus/|ebi1|gfx3d",m[0],re.I):
        print(hex(m.start()),m[0][:120].decode())
def window(start,end):
    for i in cs.disasm(b[start:end],start):
        print(hex(i.address),i.mnemonic,i.op_str)
if len(sys.argv)>1: window(*[int(x,16) for x in sys.argv[1:]])
