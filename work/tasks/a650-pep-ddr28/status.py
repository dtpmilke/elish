from trace import uses
uses(0x1d4e70)
from inspect_pep import refs
from trace import p,b,struct
print("add",list(refs(p,b,[0x1d4e70])))
print("pointer",b.find(struct.pack("<Q",p.OPTIONAL_HEADER.ImageBase+0x1d4e70)))
