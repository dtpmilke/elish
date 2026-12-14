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

print("=== WHERE 0x47fc0 IS INITIALIZED / USED ===")
for sec in pe.sections:
    if not (sec.Characteristics & 0x20000000): continue
    raw = data[sec.PointerToRawData:sec.PointerToRawData + sec.SizeOfRawData]
    base = sec.VirtualAddress
    pages = {}
    for off in range(0, len(raw)-3, 4):
        rva = base + off
        ins = list(md.disasm(raw[off:off+4], rva))
        if not ins:
            pages.clear(); continue
        i = ins[0]
        if i.mnemonic == "adrp":
            reg, imm = [x.strip() for x in i.op_str.split(",")]
            pages[reg] = (rva, int(imm.lstrip("#"), 0))
        elif "0xfc0" in i.op_str:
            for reg, (prva, pval) in pages.items():
                if pval == 0x47000 and reg in i.op_str and (rva - prva) <= 16:
                    print(f"  {rva:#08x}: {i.mnemonic} {i.op_str}")
        if i.mnemonic in ("b", "bl", "ret", "br", "blr"):
            pages.clear()

print("\n=== 0x008348 (reads [x0]?) & 0x009fb0 ===")
dis(0x008348, 20)
print("\n=== 0x0264f0..0x0265e4 (chipset check) & 0x03ecb0..0x03ed20 ===")
dis(0x03ec78, 30)
