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

def find_bl_callers(target_rva, label):
    print(f"\n=== Callers of 0x{target_rva:06x} ({label}) ===")
    for sec in pe.sections:
        sname = sec.Name.rstrip(b'\x00').decode('latin1', errors='replace')
        if sname not in ('.text', 'PAGE', 'INIT'):
            continue
        base = sec.PointerToRawData
        rva0 = sec.VirtualAddress
        for rel in range(0, sec.SizeOfRawData, 4):
            ins = struct.unpack('<I', dp[base+rel:base+rel+4])[0]
            if (ins & 0xfc000000) in (0x94000000, 0x14000000): # BL or B
                imm26 = ins & 0x3ffffff
                if imm26 & (1 << 25): imm26 -= (1 << 26)
                pc = rva0 + rel
                if pc + (imm26 << 2) == target_rva:
                    op = "BL" if (ins & 0xfc000000) == 0x94000000 else "B"
                    print(f"  {op} at RVA 0x{pc:06x} ({sname})")

find_bl_callers(0x00bf98, "McGenEventRegister")
find_bl_callers(0x00bfb8, "McGenEventUnregister")
find_bl_callers(0x2b7210, "DdiTableSetup")

disasm(0x02f68c, 0x02f750, "EtwRegister site 2 (0x02f68c..0x02f750)")
disasm(0x133810, 0x1339a0, "DriverEntry helpers (0x133810..0x1339a0)")
disasm(0x293180, 0x293250, "WPP/WMI site 1 (0x2931b8)")
disasm(0x294cc0, 0x294de0, "WPP/WMI site 2 (0x294d24)")

# Also dump data around 0x19e340, and check strings for WPP/ETW/DxgkInitialize
for rva, label in [(0x19e300, "0x19e300"), (0x1c6b00, "0x1c6b00")]:
    try:
        off = pe.get_offset_from_rva(rva)
        print(f"\n=== Raw hex at RVA 0x{rva:06x} ({label}) ===")
        for row in range(0, 128, 16):
            chunk = dp[off+row:off+row+16]
            g = uuid.UUID(bytes_le=chunk)
            print(f"  0x{rva+row:06x}: {chunk.hex()}  guid={{{g}}}")
    except Exception as e:
        print(f"  0x{rva:06x}: {e}")
