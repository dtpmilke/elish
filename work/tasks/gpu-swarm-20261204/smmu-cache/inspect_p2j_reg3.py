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
        else:
            w = struct.unpack_from("<I", data, off+i*4)[0]
            print(f"  {rva:#08x}: {w:#010x}  .word")

print("=== 0x293750..0x293820 (calls 0x26e470? sets Adapter+0x46e0) ===")
dis(0x293750, 50)

print("\n=== 0x26f778 (loads [x22+0x18]) ===")
dis(0x26f778, 80)

print("\n=== 0x286088 (called by 0x270058 at 0x270188) ===")
dis(0x286088, 60)

# Find refs to 0x342838 anywhere (even adrp+add up to 100 bytes apart or ptrs)
print("\n=== REFS TO 0x342838 & 0x343xxx ===")
for s in pe.sections:
    if not (s.Characteristics & 0x20000000): continue
    raw = data[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
    base = s.VirtualAddress
    for off in range(0, len(raw)-3, 4):
        rva = base + off
        ins = list(md.disasm(raw[off:off+4], rva))
        if ins and ins[0].mnemonic == "add" and "#0x838" in ins[0].op_str:
            print(f"  [add #0x838] {rva:#08x}: {ins[0].op_str}")
        if ins and ins[0].mnemonic == "bl" and int(ins[0].op_str.lstrip("#"), 0) == 0x26e470:
            print(f"  [bl 0x26e470] {rva:#08x}")
