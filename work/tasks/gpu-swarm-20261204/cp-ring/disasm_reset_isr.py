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

# 1. DxgkDdiResetEngine inner function 0x2c4498
disasm(0x2c4498, 0x2c4a00, "ResetEngine inner (0x2c4498..0x2c4a00)")

# 2. DxgkDdiInterruptRoutine 0x014100..0x014420
disasm(0x014100, 0x014420, "DxgkDdiInterruptRoutine (0x014100..0x014420)")

# 3. 0x0187e0..0x018940 (Graphics Engine vtable +0xd8, calls 0x01d2f0)
disasm(0x0187e0, 0x018940, "Engine vtable +0xd8 (0x0187e0..0x018940)")

# 4. Also check 0x014420..0x014700 or 0x297600..0x297b20? No, let's check 0x284050 and 0x2a14d0 (SubmitCommandVirtual / PreemptCommand?)
disasm(0x284050, 0x284260, "0x284050 (sp+0x4f0)")
disasm(0x2a14d0, 0x2a1680, "0x2a14d0 (sp+0x4a0)")
