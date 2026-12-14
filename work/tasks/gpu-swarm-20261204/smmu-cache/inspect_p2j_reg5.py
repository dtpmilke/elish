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

print("=== 0x26ef98 (called at 0x26e654) ===")
dis(0x26ef98, 70)

print("\n=== 0x26ee70 (called at 0x26f894) ===")
dis(0x26ee70, 50)

print("\n=== 0x26f9b8 (called at 0x26f93c) ===")
dis(0x26f9b8, 70)

print("\n=== 0x270240 (called at 0x2700a4 & 0x2701e0) ===")
dis(0x270240, 60)
