import pefile
import struct
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

P2J = Path(r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys")
STOCK = Path(r"c:\elish-pc\data\xe\elish-windows\blobs\drivers-ref\gpu\qcdxkm8250.sys")

pe = pefile.PE(str(P2J))
dp = P2J.read_bytes()
ds = STOCK.read_bytes()

print("=== IMPORTS (ETW / WPP / Dxgk / Ex / Ke) ===")
for entry in pe.DIRECTORY_ENTRY_IMPORT:
    dll = entry.dll.decode('latin1', errors='replace')
    for imp in entry.imports:
        name = imp.name.decode('latin1', errors='replace') if imp.name else f"ord_{imp.ordinal}"
        if any(k in name.lower() for k in ['etw', 'wpp', 'trace', 'dxgk', 'preempt', 'reset', 'interrupt', 'dpct']):
            rva_iat = imp.address - pe.OPTIONAL_HEADER.ImageBase
            print(f"  {dll:16s} IAT_RVA=0x{rva_iat:06x} {name}")

print("\n=== Searching for DriverEntry (EP=0x1335f0) and DRIVER_INITIALIZATION_DATA ===")
# Disassemble around EntryPoint and also find references to 0x01cd10 (DxgkDdiPreemptCommand)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def disasm_range(data, pe_obj, rva_start, rva_end, label=""):
    off = pe_obj.get_offset_from_rva(rva_start)
    size = rva_end - rva_start
    print(f"\n--- {label} (0x{rva_start:06x}..0x{rva_end:06x}) ---")
    for ins in md.disasm(data[off:off+size], rva_start):
        print(f"  0x{ins.address:06x}: {ins.bytes.hex():8s}  {ins.mnemonic:8s} {ins.op_str}")

# Find where 0x14001cd10 (VA of PreemptCommand) or ADRP+ADD to 0x01cd10 appears
target_va = pe.OPTIONAL_HEADER.ImageBase + 0x01cd10
print(f"Searching pointer 0x{target_va:x} in binary...")
pat = struct.pack('<Q', target_va)
idx = 0
while True:
    idx = dp.find(pat, idx)
    if idx == -1:
        break
    rva = pe.get_rva_from_offset(idx)
    print(f"  Found 8-byte ptr to 0x1cd10 at off=0x{idx:06x} rva=0x{rva:06x}")
    idx += 8

# Search ADRP+ADD/ADR referencing 0x01cd10 in code sections
for sec in pe.sections:
    sname = sec.Name.rstrip(b'\x00').decode('latin1', errors='replace')
    if sname not in ('.text', 'PAGE', 'INIT'):
        continue
    base = sec.PointerToRawData
    rva0 = sec.VirtualAddress
    for rel in range(0, sec.SizeOfRawData - 4, 4):
        ins1 = struct.unpack('<I', dp[base+rel:base+rel+4])[0]
        # ADRP: op=1, bit31=1, bits28:24=10000 -> (ins & 0x9f000000) == 0x90000000
        if (ins1 & 0x9f000000) == 0x90000000:
            pc = rva0 + rel
            rd = ins1 & 0x1f
            immlo = (ins1 >> 29) & 3
            immhi = (ins1 >> 5) & 0x7ffff
            imm = (immhi << 2) | immlo
            if imm & (1 << 20):
                imm -= (1 << 21)
            page = (pc & ~0xfff) + (imm << 12)
            if page == (0x01cd10 & ~0xfff):
                ins2 = struct.unpack('<I', dp[base+rel+4:base+rel+8])[0]
                # ADD imm12: (ins2 & 0xffc00000) == 0x91000000
                if (ins2 & 0xffc00000) == 0x91000000 and ((ins2 >> 5) & 0x1f) == rd:
                    imm12 = (ins2 >> 10) & 0xfff
                    if page + imm12 == 0x01cd10:
                        print(f"  Found ADRP+ADD to 0x01cd10 at RVA 0x{pc:06x} ({sname})")
