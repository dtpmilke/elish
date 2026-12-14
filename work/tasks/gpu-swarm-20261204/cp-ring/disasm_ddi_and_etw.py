import pefile
import struct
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

# 1. DxgkDdi registration around 0x2b72b4
disasm(0x2b7080, 0x2b7540, "DRIVER_INITIALIZATION_DATA registration")

# 2. Check all imports for WMI/ETW/Tracing
print("\n=== All ntoskrnl/hal/dxgkrnl imports mentioning trace/etw/wmi/log ===")
for entry in pe.DIRECTORY_ENTRY_IMPORT:
    dll = entry.dll.decode('latin1', errors='replace')
    for imp in entry.imports:
        name = imp.name.decode('latin1', errors='replace') if imp.name else ""
        if any(w in name.lower() for w in ['etw', 'wmi', 'trace', 'log', 'dbg', 'perf']):
            rva_iat = imp.address - pe.OPTIONAL_HEADER.ImageBase
            print(f"  {dll:16s} IAT=0x{rva_iat:06x} {name}")

# 3. Find callers/stubs jumping to EtwRegister IAT (0x14a278) and EtwWriteTransfer (0x14a338)
# On ARM64 MSVC, calls to imports go through ADRP+LDR x16/x17 + BR x16/x17 or direct ADRP+LDR in function
def find_iat_refs(target_rva, label):
    print(f"\n=== References to IAT RVA 0x{target_rva:06x} ({label}) ===")
    page_target = target_rva & ~0xfff
    off_target = target_rva & 0xfff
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
                if imm & (1 << 20):
                    imm -= (1 << 21)
                page = (pc & ~0xfff) + (imm << 12)
                if page == page_target:
                    ins2 = struct.unpack('<I', dp[base+rel+4:base+rel+8])[0]
                    # LDR (unsigned offset) 64-bit: 0xf9400000 mask 0xffc00000
                    if (ins2 & 0xffc00000) == 0xf9400000 and ((ins2 >> 5) & 0x1f) == rd:
                        imm12 = ((ins2 >> 10) & 0xfff) << 3
                        if page + imm12 == target_rva:
                            print(f"  ADRP+LDR at RVA 0x{pc:06x} ({sname})")

find_iat_refs(0x14a278, "EtwRegister")
find_iat_refs(0x14a4a0, "EtwWrite")
find_iat_refs(0x14a338, "EtwWriteTransfer")
