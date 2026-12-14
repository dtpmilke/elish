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

# Find ALL MmMapLockedPagesSpecifyCache (0x14a340) & MmAllocatePagesForMdlEx (0x14a368) refs
print("=== ALL MmMapLockedPagesSpecifyCache (0x14a340) & MmAllocatePagesForMdlEx (0x14a368) ===")
for s in pe.sections:
    if not (s.Characteristics & 0x20000000): continue
    raw = data[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
    base = s.VirtualAddress
    pages = {}
    for off in range(0, len(raw)-3, 4):
        rva = base + off
        ins = list(md.disasm(raw[off:off+4], rva))
        if not ins: pages.clear(); continue
        i = ins[0]
        if i.mnemonic == "adrp":
            reg, imm = [x.strip() for x in i.op_str.split(",")]
            pages[reg] = (rva, int(imm.lstrip("#"), 0))
        elif i.mnemonic == "ldr" and ("#0x340]" in i.op_str or "#0x368]" in i.op_str):
            for reg, (prva, pval) in pages.items():
                if pval == 0x14a000 and f"[{reg}," in i.op_str and (rva - prva) <= 24:
                    fn = "MmMapLockedPagesSpecifyCache" if "#0x340]" in i.op_str else "MmAllocatePagesForMdlEx"
                    print(f"  {rva:#08x}: {fn}")
        if i.mnemonic in ("b", "bl", "ret", "br", "blr"):
            pages.clear()

print("\n=== SITE 1: 0x2879e0..0x287b00 ([Adapter+0x4728]) ===")
dis(0x2879e0, 72)

print("\n=== SITE 2: 0x291f20..0x292040 ([ctx+0x88]) ===")
dis(0x291f20, 72)

print("\n=== SITE 3: 0x2a4830..0x2a48e0 (paging/transfer) ===")
dis(0x2a4830, 44)
