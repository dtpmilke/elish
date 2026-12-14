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

print("=== 0x02c23c..0x02c320 (stores pt_obj+0x38?) ===")
dis(0x02c23c, 45)

print("\n=== 0x006ec0..0x006f60 & 0x0071b0..0x007240 (dispatch to 0x033760) ===")
dis(0x006ec0, 40)
print("  ---")
dis(0x0071b0, 36)

print("\n=== 0x016100..0x016270 (PTE write + dirty flag in 0x015e58) ===")
dis(0x016100, 65)
