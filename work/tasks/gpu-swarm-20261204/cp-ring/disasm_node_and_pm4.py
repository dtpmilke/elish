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

disasm(0x29a8b0, 0x29aa40, "Node/Engine init 0x29a8b0..0x29aa40")
disasm(0x01d6a8, 0x01d808, "PM4 helper 0x01d6a8 (IB?)")
disasm(0x01dd60, 0x01def8, "PM4 helper 0x01dd60 (IB2?)")
disasm(0x01e3a8, 0x01e560, "PM4 helpers 0x01e3a8 (WFI/opcode?) & 0x01e440 & 0x01e500")

# Print exact 32-bit literal words in 0x01df94..0x01df9c, 0x01e088..0x01e094, 0x01ccf0..0x01cd0c, 0x01e218..0x01e238
print("\n=== PM4 Literal Pool Words ===")
for rva in [0x01df94, 0x01df98, 0x01df9c, 0x01e088, 0x01e08c, 0x01ccf0, 0x01ccf4, 0x01ccf8, 0x01ccfc, 0x01cd00, 0x01cd04, 0x01cd08, 0x01e218, 0x01e21c, 0x01e220, 0x01e224, 0x01e228, 0x01e22c, 0x01e230, 0x01e234]:
    off = pe.get_offset_from_rva(rva)
    val = struct.unpack('<I', dp[off:off+4])[0]
    print(f"  0x{rva:06x}: 0x{val:08x}")
