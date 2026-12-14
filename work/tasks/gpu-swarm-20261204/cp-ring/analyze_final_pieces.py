import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

P2J_PATH = r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys"
OUT_DIR = r"c:\elish-pc\work\tasks\gpu-swarm-20261204\cp-ring"

with open(P2J_PATH, "rb") as f: dp = f.read()
pe_p = pefile.PE(data=dp, fast_load=True)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def dis(s, e, limit=200):
    off = pe_p.get_offset_from_rva(s)
    lines = []
    for i, ins in enumerate(md.disasm(dp[off:off+(e-s)], s)):
        if i >= limit: lines.append("  ... trunc ..."); break
        raw = int.from_bytes(ins.bytes, "little")
        lines.append(f"  0x{ins.address:06x}: {raw:08x}  {ins.mnemonic:8s} {ins.op_str}")
    return lines

out = []
for title, s, e in [
    ("0x2c14e0..0x2c1700 (engine+0x300 init)", 0x2c14e0, 0x2c1700),
    ("0x0153e0..0x015540 (DxgkDdiPreemptCommand)", 0x0153e0, 0x015540),
    ("0x01ab68..0x01ac80 (RBBM_INT bit1 error handler)", 0x01ab68, 0x01ac80),
    ("0x01b314..0x01b4a0 (RBBM_INT tail)", 0x01b314, 0x01b4a0),
    ("0x01ba00..0x01bbc4 (RBBM_INT error tail)", 0x01ba00, 0x01bbc4),
    ("0x01c820..0x01ca00 (Submit/ContextSwitch caller)", 0x01c820, 0x01ca00),
    ("0x01e098..0x01e238 (Non-ctx-switch / FlushTLBOnEverySubmit)", 0x01e098, 0x01e238),
    ("0x2b3e80..0x2b4160 (Caller of 0x01d0b0 start)", 0x2b3e80, 0x2b4160),
    ("0x004c08..0x004cd0 (ETW writer)", 0x004c08, 0x004cd0),
    ("0x08b140..0x08b1b0 (ETW reg 1)", 0x08b140, 0x08b1b0),
    ("0x291e60..0x291ee0 (ETW reg 2)", 0x291e60, 0x291ee0),
    ("0x29a580..0x29a610 (ETW reg 3)", 0x29a580, 0x29a610),
    ("0x2d4c10..0x2d4ca0 (ETW reg 4)", 0x2d4c10, 0x2d4ca0),
    ("0x2dcb30..0x2dcbd0 (ETW reg 5)", 0x2dcb30, 0x2dcbd0),
]:
    out.append(f"=== {title} ===")
    out.extend(dis(s, e))
    out.append("")

# Check DDI table stores in 0x013900..0x013dc0 specifically for sp+0x150, +0x160, +0x170, +0x3f8, +0x400, etc.
out.append("=== DDI table stores in 0x0138c4..0x013db8 (sp+0x50 base) ===")
for line in dis(0x0138c4, 0x013db8, limit=400):
    if "adrp" in line or "add" in line or "stp" in line or "str" in line:
        out.append(line)

# Check data at 0x19e340 (MCGEN/TraceLogging struct)
off_340 = pe_p.get_offset_from_rva(0x19e340)
out.append("\n=== Data at 0x19e340 (64 bytes) ===")
for i in range(0, 64, 8):
    q = struct.unpack_from("<Q", dp, off_340 + i)[0]
    out.append(f"  +0x{i:02x}: 0x{q:016x}")

# Check literal at 0x01d2d8, 0x1bbc0, 0x2b6e10 strings (0x343cd0..0x343d20)
for sym, rva in [("0x01d2d8", 0x01d2d8), ("0x01bbc0", 0x01bbc0), ("0x01d1b8", 0x01d1b8)]:
    o = pe_p.get_offset_from_rva(rva)
    out.append(f"Literal {sym}: 0x{struct.unpack_from('<I', dp, o)[0]:08x}")

for rva in [0x343cd0, 0x343ce0, 0x343ce8, 0x343cf8, 0x343d08]:
    o = pe_p.get_offset_from_rva(rva)
    chunk = dp[o:o+64]
    # try utf-16le or ascii
    s16 = chunk.decode("utf-16le", errors="ignore").split("\x00")[0]
    out.append(f"String 0x{rva:06x}: {s16!r} | raw={chunk[:24].hex()}")

with open(f"{OUT_DIR}\\final_pieces.txt", "w") as f:
    f.write("\n".join(out))
print(f"Wrote final_pieces.txt ({len(out)} lines)")
