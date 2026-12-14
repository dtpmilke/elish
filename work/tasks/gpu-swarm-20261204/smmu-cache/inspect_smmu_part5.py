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
        else:
            w = struct.unpack_from("<I", data, off+i*4)[0]
            print(f"  {rva:#08x}: {w:#010x}  .word")

print("=== 0x0210f8..0x021290 (MAIR0 / MAIR1) ===")
dis(0x0210f8, 102)

print("\n=== 0x017420..0x017720 & 0x017a80..0x017bd0 (TCR / ACTLR / TTBR0 / SCTLR) ===")
dis(0x017420, 110)
print("  ---")
dis(0x017a80, 85)

print("\n=== 0x023480..0x023640 (CBA2R / CBAR) ===")
dis(0x023480, 110)
