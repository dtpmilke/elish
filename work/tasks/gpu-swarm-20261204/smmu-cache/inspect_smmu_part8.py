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

print("=== 0x017948..0x017ae0 (rest of TCR in 0x017188) ===")
dis(0x017948, 80)

print("\n=== 0x015e58..0x015ed0 (where [sp+0x10] comes from) ===")
dis(0x015e58, 30)

print("\n=== 0x01a5f0..0x01a668 (where [sp+0x14] comes from) ===")
dis(0x01a5f0, 30)

print("\n=== 0x02bd28..0x02bde0 (top of PT create) ===")
dis(0x02bd28, 45)
