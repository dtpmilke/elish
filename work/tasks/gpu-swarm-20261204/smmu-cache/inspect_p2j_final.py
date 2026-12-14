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

print("=== CHECK CacheType (w2/w4) AFTER ldr x8, [x8, #0x340/#0x368] ===")
sites = [0x0036a8, 0x268738, 0x29e180, 0x29e280, 0x29e2d0, 0x29e4bc, 0x2ab984, 0x2abb7c, 0x3062ec, 0x306468, 0x308d58, 0x30f13c, 0x30f2b8, 0x3110a0]
for site in sites:
    off = pe.get_offset_from_rva(site)
    line = []
    for k in range(-2, 7):
        r = site + k*4
        ins = list(md.disasm(data[off+k*4:off+k*4+4], r))
        if ins:
            if ins[0].op_str.startswith(("w2,", "w4,")) or ins[0].mnemonic == "blr":
                line.append(f"{r:#x}:{ins[0].mnemonic} {ins[0].op_str}")
    print(f"  {site:#08x}: " + " | ".join(line))

print("\n=== 0x009750..0x009800 & 0x015b10..0x015b60 (uses of Adapter+0x4728) ===")
dis(0x009750, 28)
print("  ---")
dis(0x015b10, 20)

print("\n=== REFS TO 0x1c6b70..0x1c6c90 (Site 2 [ctx+0x88]) ===")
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
        elif i.mnemonic in ("add", "ldr", "str") and "#" in i.op_str:
            for reg, (prva, pval) in pages.items():
                if pval == 0x1c6000 and reg in i.op_str and (rva - prva) <= 32:
                    if any(h in i.op_str for h in ("0xb70", "0xbf8", "0xc30", "0xb80")):
                        print(f"  {rva:#08x}: {i.mnemonic} {i.op_str}")
        if i.mnemonic in ("b", "bl", "ret", "br", "blr"):
            pages.clear()

print("\n=== 0x263530..0x263650 & 0x263800..0x264020 (DXGK_ALLOCATIONINFO.Cached?) ===")
dis(0x263530, 35)
print("  --- check #0x124 / #0x128 / #0x12c writes in 0x263100..0x264100 ---")
raw = data[pe.get_offset_from_rva(0x263100):pe.get_offset_from_rva(0x264100)]
for off in range(0, len(raw)-3, 4):
    rva = 0x263100 + off
    ins = list(md.disasm(raw[off:off+4], rva))
    if ins and any(k in ins[0].op_str for k in ("#0x124", "#0x128", "#0x12c", "#0x130", "#0x120")):
        print(f"  {rva:#08x}: {ins[0].mnemonic} {ins[0].op_str}")
