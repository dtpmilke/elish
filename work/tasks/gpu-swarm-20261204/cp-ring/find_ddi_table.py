import pefile
import struct
import uuid
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

P2J = Path(r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys")
pe = pefile.PE(str(P2J))
dp = P2J.read_bytes()
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

print("=== ALL IMPORTED DLLs ===")
for entry in pe.DIRECTORY_ENTRY_IMPORT:
    dll = entry.dll.decode('latin1', errors='replace')
    print(f"  {dll}: {len(entry.imports)} imports")

print("\n=== ETW GUIDs at 0x194ab8 and 0x196130 ===")
for rva, name in [(0x194ab8, "0x2d4c2c"), (0x196130, "0x2dcb50")]:
    off = pe.get_offset_from_rva(rva)
    g = uuid.UUID(bytes_le=dp[off:off+16])
    print(f"  0x{rva:06x} ({name}): {{{g}}} raw={dp[off:off+16].hex()}")

def disasm(rva_start, rva_end, label):
    off = pe.get_offset_from_rva(rva_start)
    size = rva_end - rva_start
    print(f"\n=== {label} (0x{rva_start:06x}..0x{rva_end:06x}) ===")
    for pos in range(0, size, 4):
        w = dp[off+pos:off+pos+4]
        ins = list(md.disasm(w, rva_start + pos))
        if ins:
            i = ins[0]
            print(f"  0x{i.address:06x}: {w.hex():8s}  {i.mnemonic:8s} {i.op_str}")
        else:
            print(f"  0x{rva_start+pos:06x}: {w.hex():8s}  .word 0x{struct.unpack('<I', w)[0]:08x}")

disasm(0x0132e8, 0x0133c0, "0x0132e8 (called from DriverEntry 0x1336ec)")
disasm(0x134574, 0x134680, "0x134574 (called from DriverEntry 0x1336ac)")
disasm(0x293360, 0x293450, "WPP caller 0x2933ec")

# Find instructions that access [xN, #0x1228], [xN, #0x1230], [xN, #0x1240], [xN, #0x1258], [xN, #0x12c0]
targets = {0x1228, 0x1230, 0x1240, 0x1258, 0x12c0}
print("\n=== LDR xM, [xN, #offset] for 0x1228/1230/1240/1258/12c0 ===")
for sec in pe.sections:
    sname = sec.Name.rstrip(b'\x00').decode('latin1', errors='replace')
    if sname not in ('.text', 'PAGE', 'INIT'): continue
    base = sec.PointerToRawData
    rva0 = sec.VirtualAddress
    for rel in range(0, sec.SizeOfRawData, 4):
        ins = struct.unpack('<I', dp[base+rel:base+rel+4])[0]
        if (ins & 0xffc00000) == 0xf9400000:
            imm12 = ((ins >> 10) & 0xfff) << 3
            if imm12 in targets:
                pc = rva0 + rel
                print(f"  0x{pc:06x} ({sname}): offset 0x{imm12:x}")

# Also search for references to 0x297e94 (ResetFromTimeout) nearby functions
# Let's check ADRP+ADD to pages 0x297000 or 0x298000 or 0x296000 in PAGE/INIT
print("\n=== 8-byte pointers to 0x297xxx / 0x298xxx in .rdata/.data ===")
for sec in pe.sections:
    sname = sec.Name.rstrip(b'\x00').decode('latin1', errors='replace')
    if sname not in ('.rdata', '.data'): continue
    base = sec.PointerToRawData
    rva0 = sec.VirtualAddress
    for rel in range(0, sec.SizeOfRawData - 7, 8):
        val = struct.unpack('<Q', dp[base+rel:base+rel+8])[0]
        r = val - pe.OPTIONAL_HEADER.ImageBase
        if 0x297000 <= r <= 0x299000:
            print(f"  0x{rva0+rel:06x} ({sname}): ptr 0x{r:06x}")
