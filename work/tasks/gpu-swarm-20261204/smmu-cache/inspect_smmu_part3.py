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

print("=== 0x02c170..0x02c240 ===")
dis(0x02c170, 52)

print("\n=== 0x026e50..0x026f20 ===")
dis(0x026e50, 52)

print("\n=== 0x013838..0x0139c4 ===")
dis(0x013838, 60)

print("\n=== 0x012800..0x012978 (TCR/TCR2/MAIR0) ===")
dis(0x012800, 65)
