import pefile
import struct
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

P2J = Path(r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys")
STOCK = Path(r"c:\elish-pc\data\xe\elish-windows\blobs\drivers-ref\gpu\qcdxkm8250.sys")
pe = pefile.PE(str(P2J))
dp = P2J.read_bytes()
ds = STOCK.read_bytes()
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def disasm(data, rva_start, rva_end, label):
    off = pe.get_offset_from_rva(rva_start)
    size = rva_end - rva_start
    print(f"\n=== {label} (0x{rva_start:06x}..0x{rva_end:06x}) ===")
    for pos in range(0, size, 4):
        w = data[off+pos:off+pos+4]
        ins = list(md.disasm(w, rva_start + pos))
        if ins:
            i = ins[0]
            print(f"  0x{i.address:06x}: {w.hex():8s}  {i.mnemonic:8s} {i.op_str}")
        else:
            print(f"  0x{rva_start+pos:06x}: {w.hex():8s}  .word 0x{struct.unpack('<I', w)[0]:08x}")

disasm(dp, 0x2aec00, 0x2aef40, "P2J Engine/Node DDI registration (0x2aec00..0x2aef40)")
disasm(ds, 0x2aee60, 0x2aeec0, "STOCK around 0x2aee94")
disasm(dp, 0x014d30, 0x015100, "DxgkDdiInterruptRoutine (0x014d30..0x015100)")
disasm(dp, 0x294f20, 0x295180, "DxgkDdiDpcRoutine (0x294f20..0x295180)")
disasm(dp, 0x297dc0, 0x298180, "ResetFromTimeout / ResetEngine area (0x297dc0..0x298180)")
