"""Pin the archived host-side evidence, never load the binaries as code."""
from pathlib import Path
from hashlib import sha256
from uuid import UUID
import struct, sys, re
if not __debug__:
    raise RuntimeError("Run without -O")
tasks=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(tasks/"a650-pep-id"))
from inspect_pep import load,cs,refs
p,b,h=load("qcpep")
assert h=="167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648"
print("qcpep",h)
drivers={}
for name in ("QCDX","qcsmmu"):
    _,drivers[name],digest=load(name)
    print(name,digest)
calls=set()
for sec in p.sections:
    if not sec.Characteristics & 0x20000000:continue
    for pc in range(sec.VirtualAddress,sec.VirtualAddress+sec.Misc_VirtualSize-3,4):
        w=struct.unpack_from("<I",b,pc)[0]
        if w>>26==37:
            dst=pc+(((w&0x3ffffff)^0x2000000)-0x2000000)*4
            if dst in (0x4fb38,0x4fc08):calls.add((pc,dst))
sites={0x5117c:0x178d90,0x51388:0x16e0d0,0x515a0:0x178010,0x517a8:0x178d70,
       0x51894:0x16e0f0,0x51930:0x178da0,0x21bc88:0x1788c0}
assert calls=={pair for pc in sites for pair in [(pc,0x4fb38),(pc+12,0x4fc08)]}
found=set()
for pc,t in sites.items():
    assert any(pc-32<=x<y<pc and z==t for x,y,z in refs(p,b,[t]))
    uid=b[t:t+16]
    consumers=[name for name,image in drivers.items() if uid in image]
    if "QCDX" in consumers:found.add(t)
    print(hex(pc),UUID(bytes_le=uid),consumers)
assert found=={0x178d90,0x178da0,0x1788c0}
for at,word in [(0x1edf14,0x51000509),(0x1edf1c,0x1ac92108),(0x1edf4c,0x540008a0),
                (0x1ee09c,0x71001d1f),(0x1ee0e0,0x71001d1f),(0x1ee580,1000000)]:
    assert struct.unpack_from("<I",b,at)[0]==word,hex(at)
for idx,label in [(6,b"BUSARB"),(7,b"BUSARBMB")]:
    r=struct.unpack_from("<Q",b,0x1c0500+8*idx)[0]-p.OPTIONAL_HEADER.ImageBase
    assert b[r:r+len(label)+1]==label+b"\0"
for file,digest in [("live-SSD3.dsl","1943B6D6A7FB959F225A7E83CFFB885BF21455D1DCA5439F87411DB4376A7D96"),
                    ("live-dsdt.dsl","ED7B29FB9A4A94FCADCC03740E24F54D6F15C1DA9EF7DA7C2E472EB6C15FE56A")]:
    raw=(tasks/"clean-install-20261206/gpu-ssh"/file).read_bytes()
    assert sha256(raw).hexdigest().upper()==digest
    text=raw.decode("utf-8-sig")
    hits=list(re.finditer(r'"BUSARB",\s*Package \(0x05\)\s*{\s*0x03,\s*"ICBID_MASTER_GFX3D",\s*"ICBID_SLAVE_EBI1",\s*(One|Zero),\s*Zero\s*}',text))
    assert len(hits)==2
    for i,m in enumerate(hits):
        state=re.findall(r'"FSTATE",\s*(One|Zero),',text[:m.start()])[-1]
        assert state==("Zero","One")[i] and m[1]==("One","Zero")[i]
    print(file,digest,"BUSARB type=4 F0=(1,0) F1=(0,0)")
print("PASS static evidence only; no DDR receipt or unit inferred")
