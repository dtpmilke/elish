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

# 1. Check where +0x1a8 vtable is populated
disasm(dp, 0x2aeb80, 0x2aec10, "Prologue before 0x2aec00")
disasm(dp, 0x2f7c80, 0x2f7dc0, "STR +0x1a8 at 0x2f7d5c")
disasm(dp, 0x32e780, 0x32ebb0, "STR +0x1a8 at 0x32e89c/0x32eb54")

# Also check STR +0x300 in PAGE to find who assigns [node + 0x300]
print("\n=== STR xM, [xN, #0x300] in PAGE ===")
for sec in pe.sections:
    sname = sec.Name.rstrip(b'\x00').decode('latin1', errors='replace')
    if sname != 'PAGE': continue
    base = sec.PointerToRawData
    rva0 = sec.VirtualAddress
    for rel in range(0, sec.SizeOfRawData, 4):
        ins = struct.unpack('<I', dp[base+rel:base+rel+4])[0]
        if (ins & 0xffc00000) == 0xf9000000:
            imm12 = ((ins >> 10) & 0xfff) << 3
            if imm12 == 0x300:
                print(f"  0x{rva0+rel:06x}: STR +0x300")
