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

print("=== 0x2686c0..0x268740 (CacheType at 0x268738) ===")
dis(0x2686c0, 32)

print("\n=== 0x26363c..0x2636b0 & 0x263000..0x263100 (DXGK_ALLOCATIONINFO.Cached) ===")
dis(0x26363c, 30)
print("  --- top of 0x263000 func ---")
dis(0x262ff0, 36)

print("\n=== REFS TO GraphicsPerProcessPT (0x342fd0) & GraphicsGlobalPT (0x342fa8) ===")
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
        elif i.mnemonic == "add" and "#" in i.op_str:
            parts = [x.strip() for x in i.op_str.split(",")]
            if len(parts) == 3 and parts[1] in pages and (rva - pages[parts[1]][0]) <= 32:
                try:
                    t = pages[parts[1]][1] + int(parts[2].lstrip("#"), 0)
                    if t in (0x342fd0, 0x342fa8):
                        print(f"  {rva:#08x}: {t:#x}")
                except ValueError: pass
        if i.mnemonic in ("b", "ret", "br", "blr"): pages.clear()

print("\n=== SITE 3 CALLER (0x2a45b0..0x2a46f0) ===")
dis(0x2a45b0, 48)
