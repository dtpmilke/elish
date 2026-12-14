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

print("=== #0x4728 / #0x4730 REFS ===")
for s in pe.sections:
    if not (s.Characteristics & 0x20000000): continue
    raw = data[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
    base = s.VirtualAddress
    for off in range(0, len(raw)-3, 4):
        rva = base + off
        ins = list(md.disasm(raw[off:off+4], rva))
        if ins and ("#0x4728" in ins[0].op_str or "#0x4730" in ins[0].op_str):
            print(f"  {rva:#08x}: {ins[0].mnemonic} {ins[0].op_str}")

print("\n=== 0x088898 (first 40 insns) ===")
dis(0x088898, 40)

print("\n=== CALLERS OF 0x291df0 (Site 2) ===")
for s in pe.sections:
    if not (s.Characteristics & 0x20000000): continue
    raw = data[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
    base = s.VirtualAddress
    for off in range(0, len(raw)-3, 4):
        rva = base + off
        ins = list(md.disasm(raw[off:off+4], rva))
        if ins and ins[0].mnemonic == "bl" and ins[0].op_str == "#0x291df0":
            print(f"  {rva:#08x} -> bl 0x291df0")

print("\n=== CHECK CacheType AT ALL OTHER MmMapLockedPagesSpecifyCache / MmAllocatePagesForMdlEx SITES ===")
sites = [0x0036a8, 0x265bfc, 0x268738, 0x26c36c, 0x29e180, 0x29e280, 0x29e2d0, 0x29e484, 0x29e4bc, 0x2ab488, 0x2ab984, 0x2abb7c, 0x2d7674, 0x2f2024, 0x3062ec, 0x306468, 0x308d58, 0x30f13c, 0x30f2b8, 0x3110a0]
for site in sites:
    print(f"-- {site:#08x} --")
    dis(site - 16, 8)
