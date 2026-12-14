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

print("=== 0x2633b0..0x2634a0 (DXGK_ALLOCATIONINFO.Flags?) ===")
dis(0x2633b0, 58)

print("\n=== 0x2635a0..0x263650 ===")
dis(0x2635a0, 44)

print("\n=== 0x268700..0x268750 (MmMapLockedPagesSpecifyCache at 0x268738) ===")
dis(0x268700, 20)

print("\n=== 0x015a80..0x015b48 & 0x0154d0..0x015520 (Adapter+0x4728 2MB pool) ===")
dis(0x015a80, 44)
print("  --- 0x0154d0 ---")
dis(0x0154d0, 20)

print("\n=== 0x2a49f0..0x2a4a80 (Site 3 transfer helper) ===")
dis(0x2a49f0, 36)

print("\n=== CHECK GraphicsPerProcessPT / GraphicsGlobalPT / Cached in p2j ===")
for pat in (b"GraphicsPerProcessPT", b"GraphicsGlobalPT", b"EnablePtCaching", b"HUPCF"):
    idx = data.find(pat)
    print(f"  {pat!r}: {'FOUND at ' + hex(pe.get_rva_from_offset(idx)) if idx != -1 else 'NOT FOUND'}")
