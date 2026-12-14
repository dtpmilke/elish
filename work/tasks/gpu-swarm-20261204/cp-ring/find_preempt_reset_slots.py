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
    for pos in range(0, size, 4):
        w = dp[off+pos:off+pos+4]
        ins = list(md.disasm(w, rva_start + pos))
        if ins:
            i = ins[0]
            print(f"  0x{i.address:06x}: {w.hex():8s}  {i.mnemonic:8s} {i.op_str}")
        else:
            print(f"  0x{rva_start+pos:06x}: {w.hex():8s}  .word 0x{struct.unpack('<I', w)[0]:08x}")

# Check who calls 0x2aec00
print("=== Callers of 0x2aec00 ===")
for sec in pe.sections:
    sname = sec.Name.rstrip(b'\x00').decode('latin1', errors='replace')
    if sname not in ('.text', 'PAGE', 'INIT'): continue
    base = sec.PointerToRawData
    rva0 = sec.VirtualAddress
    for rel in range(0, sec.SizeOfRawData, 4):
        ins = struct.unpack('<I', dp[base+rel:base+rel+4])[0]
        if (ins & 0xfc000000) in (0x94000000, 0x14000000):
            imm26 = ins & 0x3ffffff
            if imm26 & (1 << 25): imm26 -= (1 << 26)
            pc = rva0 + rel
            if pc + (imm26 << 2) == 0x2aec00:
                print(f"  0x{pc:06x} ({sname})")

# Check 0x298480..0x298600 (DxgkDdiPreemptCommand? sp+0x170 -> +0x120)
# Wait: check 0x0154d0..0x015580, 0x298480..0x298600, 0x2985e0..0x298700, 0x298ff0..0x299100
# Let's check DRIVER_INITIALIZATION_DATA offsets around +0xd0..+0x180 and +0x3a8..+0x4c0:
# +0x0d0 (sp+0x120) = 0x0150e0 (SubmitCommand)
# +0x0d8 (sp+0x128) = 0x0153e0 (Patch)
# +0x0e0 (sp+0x130) = 0x27b610 (CreateAllocation)
# +0x0e8 (sp+0x138) = 0x294d80 (OpenAllocation -> not supported)
# +0x0f0 (sp+0x140) = 0x297b20 (DestroyAllocation)
# +0x0f8 (sp+0x148) = 0x297d30 (DescribeAllocation / Notify...)
# +0x100 (sp+0x150) = 0x297dd0 (ResetFromTimeout)
# +0x108 (sp+0x158) = 0x294d80 (RestartFromTimeout? wait: sp+0x158 is 0x294d80? No! Let's check 0x0154d0 and 0x298480!)
# +0x110 (sp+0x160) = 0x298190 (GetStandardAllocationDriverData)
# +0x118 (sp+0x168) = 0x0154d0 (AcquireSwizzlingRange? No, 0x0154d0)
# +0x120 (sp+0x170) = 0x298480 (PreemptCommand!! Look at 0x298480 in ddi_handlers_raw.txt lines 679-718: ldr w8, [x20, #4] (NodeOrdinal), ldr x19, [x21, #0x6b8]!)

# Let's check who sets [x21+0x6b8], [x21+0x6a8], etc.! That's in 0x293xxx / 0x294xxx / 0x2aec00 caller!
disasm(0x0154d0, 0x0155a0, "0x0154d0 (sp+0x168)")
disasm(0x2a0910, 0x2a0a20, "0x2a0910 (sp+0x400)")
disasm(0x2af200, 0x2af380, "0x2aec00 end")

# Find instructions storing to [reg, #0x1a8] or [reg, #0x6b8] or [reg, #0x6a8]
print("\n=== STR xM, [xN, #0x1a8] or #0x6b8 or #0x6a8 ===")
for sec in pe.sections:
    sname = sec.Name.rstrip(b'\x00').decode('latin1', errors='replace')
    if sname not in ('.text', 'PAGE', 'INIT'): continue
    base = sec.PointerToRawData
    rva0 = sec.VirtualAddress
    for rel in range(0, sec.SizeOfRawData, 4):
        ins = struct.unpack('<I', dp[base+rel:base+rel+4])[0]
        if (ins & 0xffc00000) == 0xf9000000:
            imm12 = ((ins >> 10) & 0xfff) << 3
            if imm12 in (0x1a8, 0x6b8, 0x6a8):
                print(f"  0x{rva0+rel:06x} ({sname}): STR +0x{imm12:x}")
