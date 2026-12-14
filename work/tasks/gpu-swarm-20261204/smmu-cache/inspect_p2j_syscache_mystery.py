import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

P2J_PATH = r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys"
data = open(P2J_PATH, "rb").read()
pe = pefile.PE(data=data, fast_load=False)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def read_ascii(rva):
    off = pe.get_offset_from_rva(rva)
    end = data.find(b'\x00', off, off+200)
    return data[off:end].decode('ascii', 'replace')

# Check literal at 0x262250
off_lit = pe.get_offset_from_rva(0x262250)
print(f"Literal at 0x262250: bytes={data[off_lit:off_lit+16].hex()} ascii={data[off_lit:off_lit+16]!r}")

# Check literal at 0x3426a0 vs surrounding strings
for r in range(0x342680, 0x3426d0, 8):
    print(f"  {r:#08x}: {read_ascii(r)!r}")

def dis(start_rva, count):
    off = pe.get_offset_from_rva(start_rva)
    for i in range(count):
        rva = start_rva + i*4
        ins = list(md.disasm(data[off+i*4:off+i*4+4], rva))
        if ins:
            print(f"  {rva:#08x}: {ins[0].bytes.hex()}  {ins[0].mnemonic:<8} {ins[0].op_str}")

print("\n=== 0x2ee0a0..0x2ee200 & 0x2ee290..0x2ee390 (sets [x20+0x1290]) ===")
dis(0x2ee0a0, 50)
print("  ---")
dis(0x2ee290, 42)

print("\n=== ALL REFS TO 0x1938 IN PAGE & .text ===")
for s in pe.sections:
    if not (s.Characteristics & 0x20000000): continue
    raw = data[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
    base = s.VirtualAddress
    for off in range(0, len(raw)-3, 4):
        rva = base + off
        ins = list(md.disasm(raw[off:off+4], rva))
        if ins and "#0x1938" in ins[0].op_str:
            print(f"  {rva:#08x}: {ins[0].mnemonic} {ins[0].op_str}")

print("\n=== 0x013360..0x013430 (w3 to 0x286088?) ===")
dis(0x013360, 40)
