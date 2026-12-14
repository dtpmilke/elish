import pefile
import struct
import uuid
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

P2J = Path(r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys")
pe = pefile.PE(str(P2J))
dp = P2J.read_bytes()
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def disasm(rva_start, rva_end, label):
    off = pe.get_offset_from_rva(rva_start)
    size = rva_end - rva_start
    print(f"\n=== {label} (0x{rva_start:06x}..0x{rva_end:06x}) ===")
    for ins in md.disasm(dp[off:off+size], rva_start):
        print(f"  0x{ins.address:06x}: {ins.bytes.hex():8s}  {ins.mnemonic:8s} {ins.op_str}")

# Check dxgkrnl imports
print("=== dxgkrnl.sys / Watchdog imports ===")
for entry in pe.DIRECTORY_ENTRY_IMPORT:
    dll = entry.dll.decode('latin1', errors='replace')
    if 'dxg' in dll.lower() or 'wd' in dll.lower():
        for imp in entry.imports:
            name = imp.name.decode('latin1', errors='replace') if imp.name else f"ord_{imp.ordinal}"
            rva_iat = imp.address - pe.OPTIONAL_HEADER.ImageBase
            print(f"  {dll:16s} IAT=0x{rva_iat:06x} {name}")

# Find references to DxgkInitialize and IoWMIRegistrationControl
def find_iat_refs(target_rva, label):
    print(f"\n=== IAT refs to 0x{target_rva:06x} ({label}) ===")
    page_target = target_rva & ~0xfff
    for sec in pe.sections:
        sname = sec.Name.rstrip(b'\x00').decode('latin1', errors='replace')
        if sname not in ('.text', 'PAGE', 'INIT'):
            continue
        base = sec.PointerToRawData
        rva0 = sec.VirtualAddress
        for rel in range(0, sec.SizeOfRawData - 4, 4):
            ins1 = struct.unpack('<I', dp[base+rel:base+rel+4])[0]
            if (ins1 & 0x9f000000) == 0x90000000:
                pc = rva0 + rel
                rd = ins1 & 0x1f
                immlo = (ins1 >> 29) & 3
                immhi = (ins1 >> 5) & 0x7ffff
                imm = (immhi << 2) | immlo
                if imm & (1 << 20): imm -= (1 << 21)
                page = (pc & ~0xfff) + (imm << 12)
                if page == page_target:
                    ins2 = struct.unpack('<I', dp[base+rel+4:base+rel+8])[0]
                    if (ins2 & 0xffc00000) == 0xf9400000 and ((ins2 >> 5) & 0x1f) == rd:
                        imm12 = ((ins2 >> 10) & 0xfff) << 3
                        if page + imm12 == target_rva:
                            print(f"  RVA 0x{pc:06x} ({sname})")

find_iat_refs(0x14a2d0, "IoWMIRegistrationControl")

# Disassemble EntryPoint (0x1335f0) and around 0x357000 (INIT)
disasm(0x1335f0, 0x133720, "EntryPoint / GsDriverEntry")
disasm(0x357000, 0x357300, "INIT section start (DriverEntry?)")

# Disassemble ETW registration sites: 0x00bfa8, 0x02f6a8, and check 0x010580
disasm(0x00bf60, 0x00c040, "EtwRegister site 1 (0x00bfa8)")
disasm(0x02f660, 0x02f740, "EtwRegister site 2 (0x02f6a8)")
disasm(0x010550, 0x010620, "0x010580 check")
