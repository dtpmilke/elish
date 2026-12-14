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

print("=== CALLERS OF 0x270058 AND 0x286088 ===")
for s in pe.sections:
    if not (s.Characteristics & 0x20000000): continue
    raw = data[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
    base = s.VirtualAddress
    for off in range(0, len(raw)-3, 4):
        rva = base + off
        ins = list(md.disasm(raw[off:off+4], rva))
        if ins and ins[0].mnemonic == "bl":
            tgt = int(ins[0].op_str.lstrip("#"), 0)
            if tgt in (0x270058, 0x286088):
                print(f"  {rva:#08x} -> bl {tgt:#08x}")

print("\n=== 0x26f0ac..0x26f160 & 0x2760..0x2800 ===")
dis(0x26f0ac, 42)
print("  --- 0x2760 ---")
dis(0x2760, 40)

print("\n=== 0x261980..0x261aa0 & 0x261bc0..0x261cc0 (EnableSystemCache) ===")
dis(0x261980, 65)
print("  ---")
dis(0x261bc0, 65)
