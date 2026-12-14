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

# 1. WPP Control GUIDs around 0x195b00..0x195c00
print("=== WPP / Data GUIDs 0x195af0..0x195bf0 ===")
off = pe.get_offset_from_rva(0x195af0)
for pos in range(0, 0x100, 16):
    chunk = dp[off+pos:off+pos+16]
    g = uuid.UUID(bytes_le=chunk)
    print(f"  0x{0x195af0+pos:06x}: {{{g}}} raw={chunk.hex()}")

# 2. Disassemble 0x017dc0..0x018400 (callers of 0x1228, 0x1258, 0x1230)
disasm(0x017dc0, 0x018400, "GPU Preempt/Reset callers (0x017dc0..0x018400)")

# 3. Check 0x013eb0..0x013f00 (literals in 0x132e8) and search for "DxgkInitialize"
for needle in [b'DxgkInitialize', b'DxgkCb', b'WdLog', b'qcdx']:
    idx = 0
    hits = []
    while True:
        idx = dp.find(needle, idx)
        if idx == -1: break
        s = dp[idx:idx+48].split(b'\x00', 1)[0]
        hits.append((f"0x{pe.get_rva_from_offset(idx):06x}", s.decode('latin1', errors='replace')))
        idx += 1
        if len(hits) >= 15: break
    print(f"\nSearch {needle}: {hits}")

# 4. Find callers of 0x017dc0..0x018400 or check 0x0133bc..0x013800
disasm(0x0133c0, 0x013680, "0x0132e8 continuation (0x0133c0..0x013680)")
