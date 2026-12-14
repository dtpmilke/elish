import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

P2J_PATH = r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys"
data = open(P2J_PATH, "rb").read()
pe = pefile.PE(data=data, fast_load=False)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

for rva in (0x342690, 0x3426a0, 0x342838, 0x342b20, 0x3436a0, 0x343950, 0x343b30, 0x34f3e8):
    off = pe.get_offset_from_rva(rva)
    print(f"  {rva:#08x} (file {off:#08x}): bytes={data[off:off+28].hex()}  ascii={data[off:off+28]!r}")

def dis(start_rva, count):
    off = pe.get_offset_from_rva(start_rva)
    for i in range(count):
        rva = start_rva + i*4
        ins = list(md.disasm(data[off+i*4:off+i*4+4], rva))
        if ins:
            print(f"  {rva:#08x}: {ins[0].bytes.hex()}  {ins[0].mnemonic:<8} {ins[0].op_str}")

print("\n=== 0x26a350..0x26a3b0 & 0x288f00..0x288f50 & 0x29a780..0x29a7d0 (#0x3fc0) ===")
dis(0x26a350, 22)
print("  ---")
dis(0x288f00, 22)
print("  ---")
dis(0x29a780, 22)

print("\n=== 0x2c52d0..0x2c5350 & 0x2ee1a0..0x2ee390 (writes #0x1290?) ===")
dis(0x2c52d0, 28)
print("  ---")
dis(0x2ee1a0, 50)

print("\n=== 0x263450..0x263560 (DxgkDdiCreateAllocation? uses #0x1290 & #0x1938) ===")
dis(0x263450, 56)
