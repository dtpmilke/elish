import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

P2J_PATH = r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys"
SQE_PATH = r"c:\elish-pc\work\dev\d6-gpu\a650_sqe.fw"
OUT_DIR = r"c:\elish-pc\work\tasks\gpu-swarm-20261204\cp-ring"

with open(P2J_PATH, "rb") as f: dp = f.read()
with open(SQE_PATH, "rb") as f: sqe = f.read()

pe_p = pefile.PE(data=dp, fast_load=True)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def dis(s, e, limit=200):
    off = pe_p.get_offset_from_rva(s)
    lines = []
    for i, ins in enumerate(md.disasm(dp[off:off+(e-s)], s)):
        if i >= limit: break
        raw = int.from_bytes(ins.bytes, "little")
        lines.append(f"  0x{ins.address:06x}: {raw:08x}  {ins.mnemonic:8s} {ins.op_str}")
    return lines

out = []
out.append("=== 0x2c8b00..0x2c8cc0 (engine+0x300 factory) ===")
out.extend(dis(0x2c8b00, 0x2c8cc0))

out.append("\n=== 0x2b8b90..0x2b8d20 (caller of 0x01dfa0) ===")
out.extend(dis(0x2b8b90, 0x2b8d20))

# Find vtable created inside 0x2c8b00 or callees (let's check .rdata pointers to vtables with +0x1a8 == something in PAGE/.text)
# Also disassemble 0x2c0e38..0x2c0f80 (start of func containing 0x2c13a0..0x2c14f8) and 0x2b4040..0x2b4160
out.append("\n=== 0x2b4040..0x2b4140 (start of func calling 0x01d0b0) ===")
out.extend(dis(0x2b4040, 0x2b4140))

# Check what 0x2c8b00 calls -> let's inspect 0x2c8b00 targets in next step if needed, or follow BLs inside script!
# Quick AFUC disassembler for SQE ranges
OPS = {
    0x00: "nop", 0x01: "add", 0x02: "addhi", 0x03: "sub", 0x04: "subhi",
    0x05: "and", 0x06: "or", 0x07: "xor", 0x08: "not", 0x09: "shl",
    0x0a: "ushr", 0x0b: "ishr", 0x0c: "rot", 0x0d: "min", 0x0e: "max",
    0x0f: "mul8", 0x10: "movi", 0x11: "setbit", 0x12: "clrbit", 0x14: "ubfx",
    0x15: "bfi", 0x20: "cwrite", 0x21: "cread", 0x22: "load", 0x23: "store",
    0x30: "brnei", 0x31: "breqi", 0x32: "brneb", 0x33: "breqb",
    0x34: "ret", 0x35: "call", 0x36: "win", 0x38: "waitin", 0x3c: "preemptleave6",
}
def dec_afuc(pc_start, count):
    res = []
    for pc in range(pc_start, pc_start + count):
        off = 4 + pc * 4
        if off + 4 > len(sqe): break
        ins = struct.unpack_from("<I", sqe, off)[0]
        opc = (ins >> 27) & 0x1f
        # Wait: A6xx AFUC opcode is top 5 bits [31:27] or [31:26]? Let's check decode_sqe093_bounded or print raw + fields!
        # Actually in A6xx (v1): [31:27]=opc? Wait: earlier summary said BRNEI=0x30..WIN=0x36 (6 bits!! [31:26] or [31:27]?)
        # In afuc.h: 0x30..0x38 requires 6 bits [31:26]! Let's check both opc6 and raw!
        opc6 = (ins >> 26) & 0x3f
        name = OPS.get(opc6, f"op_{opc6:02x}")
        res.append(f"  {pc:04x}: {ins:08x}  ({name})")
    return res

out.append("\n=== SQE AFUC raw+op6 ===")
for label, pc0, n in [
    ("op 0x48 (PC 0x0074)", 0x0074, 24),
    ("op 0x46 (PC 0x0127)", 0x0127, 20),
    ("helper 0x0292", 0x0292, 24),
    ("op 0x5f (PC 0x044e)", 0x044e, 24),
    ("op 0x3e (PC 0x06bd)", 0x06bd, 24),
    ("op 0x55 (PC 0x0827)", 0x0827, 24),
]:
    out.append(f"--- {label} ---")
    out.extend(dec_afuc(pc0, n))

# Also extract TraceLogging provider names from 0x194b08, 0x195030, 0x195440, 0x195760, 0x196140, 0x195a40
# Look at 0x19e340+0x30 = 0x1401e6f80, wait: what is at 0x1e6f80? Let's check 0x194a98..0x196900 for provider metadata!
out.append("\n=== TraceLogging Metadata / Provider Names near 0x194a00..0x196a00 ===")
for rva in [0x195760, 0x194a98, 0x194ad8, 0x1968e0, 0x195a10, 0x194ac8, 0x194ab8, 0x196130]:
    o = pe_p.get_offset_from_rva(rva)
    # dump 64 bytes around it
    chunk = dp[o:o+96]
    asc = "".join(chr(b) if 32<=b<127 else "." for b in chunk)
    out.append(f"  0x{rva:06x}: {asc}")

with open(f"{OUT_DIR}\\final_micro.txt", "w") as f:
    f.write("\n".join(out))
print(f"Wrote final_micro.txt ({len(out)} lines)")
