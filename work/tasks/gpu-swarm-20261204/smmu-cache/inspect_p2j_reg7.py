import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

P2J_PATH = r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys"
data = open(P2J_PATH, "rb").read()
pe = pefile.PE(data=data, fast_load=False)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def dis(start_rva, count):
    off = pe.get_offset_from_rva(start_rva)
    for i in range(count):
        rva = start_rva + i*4
        ins = list(md.disasm(data[off+i*4:off+i*4+4], rva))
        if ins:
            print(f"  {rva:#08x}: {ins[0].bytes.hex()}  {ins[0].mnemonic:<8} {ins[0].op_str}")

print("=== 0x261540..0x261630 & 0x261b40..0x261bc8 (x25 & [sp+0x70] setup) ===")
dis(0x261540, 32)
print("  ---")
dis(0x261b40, 32)

print("\n=== 0x286860..0x286ae0 (callers of 0x270058 & 0x286088) ===")
dis(0x286860, 140)

print("\n=== 0x2ac850..0x2ac920 (EnableSysCacheForGpuhtw) ===")
dis(0x2ac850, 44)

print("\n=== 0x2aef10..0x2aefa0 (GmemSize) ===")
dis(0x2aef10, 36)

print("\n=== 0x2af170..0x2af220 (FlushTLBOnEverySubmit) ===")
dis(0x2af170, 38)

print("\n=== 0x2fc7a0..0x2fc830 (EnableSystemCache 2) ===")
dis(0x2fc7a0, 36)
