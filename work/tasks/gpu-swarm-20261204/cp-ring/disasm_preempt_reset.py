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
    for pos in range(0, size, 4):
        w = dp[off+pos:off+pos+4]
        ins = list(md.disasm(w, rva_start + pos))
        if ins:
            i = ins[0]
            print(f"  0x{i.address:06x}: {w.hex():8s}  {i.mnemonic:8s} {i.op_str}")
        else:
            print(f"  0x{rva_start+pos:06x}: {w.hex():8s}  .word 0x{struct.unpack('<I', w)[0]:08x}")

# 1. Check table at 0x14d4f8 (and 0x14d4d0..0x14d580)
print("=== Table around 0x14d4f8 ===")
off = pe.get_offset_from_rva(0x14d4c0)
for pos in range(0, 0xc0, 8):
    val = struct.unpack('<Q', dp[off+pos:off+pos+8])[0]
    if val >= pe.OPTIONAL_HEADER.ImageBase and val < pe.OPTIONAL_HEADER.ImageBase + 0x360000:
        print(f"  0x{0x14d4c0+pos:06x}: ptr 0x{val - pe.OPTIONAL_HEADER.ImageBase:06x}")
    else:
        print(f"  0x{0x14d4c0+pos:06x}: 0x{val:016x}")

# 2. Disassemble 0x01cd10..0x01d350 (PreemptCommand + ResetEngine + neighbors)
disasm(0x01cd10, 0x01d350, "0x01cd10..0x01d350 (PreemptCommand & ResetEngine?)")

# 3. Check callers of 0x02f690: 0x2d4c2c, 0x2dcb50
disasm(0x2d4bc0, 0x2d4c80, "0x02f690 caller 1 (0x2d4c2c)")
disasm(0x2dcb00, 0x2dcba0, "0x02f690 caller 2 (0x2dcb50)")

# 4. Check WPP registration callers of 0x293118 and data at 0x1c6cb0
print("\n=== Data at 0x1c6c90..0x1c6d20 ===")
off_w = pe.get_offset_from_rva(0x1c6c90)
for row in range(0, 0x90, 16):
    chunk = dp[off_w+row:off_w+row+16]
    print(f"  0x{0x1c6c90+row:06x}: {chunk.hex()}")

# Check callers of 0x293118
print("\n=== Callers of 0x293118 ===")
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
            if pc + (imm26 << 2) == 0x293118:
                print(f"  0x{pc:06x} ({sname})")
