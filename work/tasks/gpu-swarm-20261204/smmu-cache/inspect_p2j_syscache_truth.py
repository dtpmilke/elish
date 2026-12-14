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

print("=== 0x2618e0..0x261980 (loop setup for EnableSystemCache) ===")
dis(0x2618e0, 42)

print("\n=== 0x26fe50 (tokenizer for SectionStr) ===")
dis(0x26fe50, 45)

print("\n=== 0x263200..0x263450 (top of 0x2634d4 func) ===")
dis(0x263200, 90)

print("\n=== 0x2c52f0..0x2c5340 & 0x2b7380..0x2b73c0 ===")
dis(0x2c52f0, 22)
print("  ---")
dis(0x2b7380, 20)
