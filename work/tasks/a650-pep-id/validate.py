"""Pinned, static cross-check only. No driver execution or interface calls."""
import sys
from inspect_pep import tasks,load,cs,refs,UUID,ids
sys.path.insert(0,str(tasks/"a650-provider"))
from check import paths,Registry,ParseException,value

def verify(ok, label):
    if not ok:
        raise ValueError(label)
    print("PASS",label)

pe,b,digest=load("QCDX")
print("QCDX",digest)
pep,p,digest=load("qcpep")
print("qcpep",digest)
def op(at):
    _,_,mnemonic,args=next(cs.disasm_lite(b[at:at+4],at))
    return mnemonic+" "+args

def checks(label,items):
    for at,expected in items.items():
        if op(at)!=expected:
            raise ValueError((hex(at),expected,op(at)))
    verify(True,label+" "+", ".join(hex(i) for i in items))

name=r"\Callback\PEPLTVRGFXRestrictionCB".encode("utf-16le")+bytes(2)
for image,data,site in [(pe,b,0x2b9d64),(pep,p,0x22f77c)]:
    target=data.index(name)
    verify((site,site+4,target) in list(refs(image,data,[target])),f"LTVR name at {site:#x}")
target=b.index(UUID(ids[0]).bytes_le)
verify((0x2b98f0,0x2b98f8,target) in list(refs(pe,b,[target])),"QCDX PEP class 55beca03")
pe.parse_data_directories(directories=[1])
imports={i.address-pe.OPTIONAL_HEADER.ImageBase:i.name for d in pe.DIRECTORY_ENTRY_IMPORT for i in d.imports}
for at,label in [(0x14a408,b"ExCreateCallback"),(0x14a400,b"ExRegisterCallback"),(0x14a330,b"KeSetEvent")]:
    verify(imports[at]==label,label.decode())
checks("initial state", {0x2b9864:"mov x22, #0x1410",0x2b98f4:"add x2, x20, x22",
    0x2b99b0:"ldr x1, [x20, #0x1410]",0x2b9a14:"cmp w1, #1",
    0x2b9a40:"ldrb w8, [sp, #0x24]",0x2b9a44:"str w8, [x20, #0x1420]"})
checks("registration and changed state", {0x2b9da4:"ldr x8, [x8, #0x408]",
    0x2b9dec:"adrp x8, #0x2b9000",0x2b9df0:"add x1, x8, #0xb60",
    0x2b9dfc:"ldr x8, [x8, #0x400]",0x2b9e00:"mov x2, x20",
    0x2b9e50:"ldr x1, [x20, #0x1410]",0x2b9b6c:"cmp w8, #1",
    0x2b9b98:"ldrb w9, [x1, #4]",0x2b9bac:"str w9, [x0, #0x1420]",
    0x2b9bb8:"ldr x8, [x8, #0x330]"})
verify(b[0x2b9a60:0x2b9a64]==b[0x2b9f18:0x2b9f1c],"matching request selector")
checks("index selection and HFI vote", {0x2bda48:"ldr w8, [x21, #0x1420]",
    0x2bda50:"ccmp w19, #2, #4, ne",0x2bda54:"b.eq #0x2bda64",
    0x2bda58:"ldr w8, [x21, #0x19f0]",0x2bda5c:"cmp w22, w8",
    0x2bda60:"csel w22, w8, w22, ls",0x2bdc70:"mov w8, #0x41e",
    0x2bdc74:"str w22, [sp, #0x50]"})
checks("caller continues", {0x2b4de8:"bl #0x2b9820",0x2b4dec:"ldr w8, [x21, #0x15c8]",
    0x2b4df0:"tbnz w8, #1, #0x2b4dfc"})
for path in paths:
    try:
        hive=Registry.Registry(str(path))
        csid=hive.open("Select").value("Current").value()
        params=hive.open(f"ControlSet{csid:03d}"+r"\Services\qcpep\Parameters")
        print(path.relative_to(tasks),"EnableLTVR",value(params,"EnableLTVR"))
    except (ParseException,Registry.RegistryKeyNotFoundException) as exc:
        print(path.relative_to(tasks),type(exc).__name__)
