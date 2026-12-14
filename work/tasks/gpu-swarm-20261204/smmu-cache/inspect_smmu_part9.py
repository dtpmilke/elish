import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

SMMU_PATH = r"c:\elish-pc\work\dev\smmu-hupcf\qcsmmu8250-hupcf.unsigned.sys"
data = open(SMMU_PATH, "rb").read()
pe = pefile.PE(data=data, fast_load=False)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def dis(start_rva, count):
    off = pe.get_offset_from_rva(start_rva)
    for i in range(count):
        rva = start_rva + i*4
        ins = list(md.disasm(data[off+i*4:off+i*4+4], rva))
        if ins:
            print(f"  {rva:#08x}: {ins[0].bytes.hex()}  {ins[0].mnemonic:<8} {ins[0].op_str}")

call_sites = [0x02ac1c, 0x02b458, 0x02ba0c, 0x02fc9c, 0x02fd78, 0x030184, 0x030954, 0x030ce8, 0x031d18]
for cs in call_sites:
    print(f"\n=== CALL SITE {cs:#08x} ===")
    dis(cs - 12*4, 14)

# Search for 0x33760 in pointer tables or adr/adrp
print("\n=== REFS TO 0x033760 / 0x02bd28 ===")
img_base = pe.OPTIONAL_HEADER.ImageBase
for val in (img_base + 0x033760, img_base + 0x02bd28):
    pat = struct.pack("<Q", val)
    idx = 0
    while True:
        idx = data.find(pat, idx)
        if idx == -1: break
        print(f"  ptr {val:#x} at rva {pe.get_rva_from_offset(idx):#08x}")
        idx += 1

# Also check adr/adrp+add for 0x33760 in code
for sec in pe.sections:
    if not (sec.Characteristics & 0x20000000): continue
    raw = data[sec.PointerToRawData:sec.PointerToRawData + sec.SizeOfRawData]
    base = sec.VirtualAddress
    for off in range(0, len(raw)-3, 4):
        rva = base + off
        ins = list(md.disasm(raw[off:off+4], rva))
        if ins and ins[0].mnemonic == "adr" and "#0x33760" in ins[0].op_str:
            print(f"  adr {rva:#08x}: {ins[0].op_str}")
        if ins and ins[0].mnemonic == "adrp" and "#0x33000" in ins[0].op_str:
            nxt = list(md.disasm(raw[off+4:off+8], rva+4))
            if nxt and "0x760" in nxt[0].op_str:
                print(f"  adrp+add {rva:#08x}: {nxt[0].mnemonic} {nxt[0].op_str}")
