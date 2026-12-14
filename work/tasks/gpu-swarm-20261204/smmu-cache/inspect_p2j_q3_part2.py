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

print("=== SITE 4 & 5: DxgkDdiRenderKm (0x2da0a0..0x2da130 & 0x2da400..0x2da490) ===")
dis(0x2da0a0, 38)
print("  ---")
dis(0x2da400, 38)

print("\n=== SITE 1 USES (#0x4728 / #0x4730) & 0x287af8..0x287c40 ===")
dis(0x287af8, 45)
print("  -- refs to #0x4728 / #0x4730 --")
for s in pe.sections:
    if not (s.Characteristics & 0x20000000): continue
    raw = data[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
    base = s.VirtualAddress
    for off in range(0, len(raw)-3, 4):
        rva = base + off
        ins = list(md.disasm(raw[off:off+4], rva))
        if ins and ("#0x4728" in ins[0].op_str or "#0x4730" in ins[0].op_str):
            print(f"  {rva:#08x}: {ins[0].mnemonic} {ins[0].op_str}")

print("\n=== SITE 2 CONTEXT (0x291df0..0x291f20 & 0x292040..0x292100) ===")
dis(0x291df0, 50)
print("  ---")
dis(0x292040, 30)

print("\n=== SITE 3 CONTEXT (0x2a46f0..0x2a4838) ===")
dis(0x2a46f0, 58)
