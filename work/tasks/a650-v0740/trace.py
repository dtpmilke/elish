import sys,struct,re
from pathlib import Path
tasks=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(tasks/"a650-pep-id"))
from inspect_pep import load,cs,pages
p,b,h=load("qcpep")
assert h=="167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648"
def window(a,e):
    for i in cs.disasm(b[a:e],a): print(hex(i.address),i.mnemonic,i.op_str)
def uses(addr):
    for s in p.sections:
        if not s.Characteristics&0x20000000:continue
        for a in range(s.VirtualAddress,s.VirtualAddress+s.Misc_VirtualSize-3,4):
            if pages(b,a) and pages(b,a)[0]==addr&~4095:
                reg=pages(b,a)[1]
                for i in cs.disasm(b[a+4:a+28],a+4):
                    if f"[x{reg}, #{hex(addr%4096)}]" in i.op_str:
                        print("ref",hex(i.address),i.mnemonic,i.op_str)
                    if i.op_str.startswith(f"x{reg},") and i.mnemonic!="str":break
if __name__=="__main__":
    print(h, [hex(x) for x in struct.unpack_from("<III",b,0xc7a64)], b[0xc7a64:0xc7a70])
    if len(sys.argv)>1:
        for arg in sys.argv[1:]:window(*(int(x,16) for x in arg.split("-")))
    else:
        window(0x44d8,0x4550)
        window(0x391b0,0x391f0)
        uses(0x1ca8e0)
