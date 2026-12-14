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

# Disassemble 0x013700..0x013ec0 (DriverEntry / DxgkInitialize setup)
disasm(0x013700, 0x013ea0, "0x0132e8 DxgkInitialize setup (0x013700..0x013ea0)")

# Find pointers / ADRP+ADD to 0x017ec0, 0x017f80, 0x018270, 0x018330
targets = {0x017ec0, 0x017f80, 0x018270, 0x018330}
print("\n=== References to 0x017ec0/0x017f80/0x018270/0x018330 ===")
for t in sorted(targets):
    pat = struct.pack('<Q', pe.OPTIONAL_HEADER.ImageBase + t)
    i = dp.find(pat)
    if i != -1:
        print(f"  8-byte ptr to 0x{t:06x} at rva=0x{pe.get_rva_from_offset(i):06x}")

for sec in pe.sections:
    sname = sec.Name.rstrip(b'\x00').decode('latin1', errors='replace')
    if sname not in ('.text', 'PAGE', 'INIT'): continue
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
            if page == 0x017000 or page == 0x018000:
                ins2 = struct.unpack('<I', dp[base+rel+4:base+rel+8])[0]
                if (ins2 & 0xffc00000) == 0x91000000 and ((ins2 >> 5) & 0x1f) == rd:
                    imm12 = (ins2 >> 10) & 0xfff
                    if page + imm12 in targets:
                        print(f"  ADRP+ADD to 0x{page+imm12:06x} at RVA 0x{pc:06x} ({sname})")
        # Also BL
        if (ins1 & 0xfc000000) in (0x94000000, 0x14000000):
            imm26 = ins1 & 0x3ffffff
            if imm26 & (1 << 25): imm26 -= (1 << 26)
            pc = rva0 + rel
            if pc + (imm26 << 2) in targets:
                print(f"  B/BL to 0x{pc+(imm26<<2):06x} at RVA 0x{pc:06x} ({sname})")
