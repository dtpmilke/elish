import struct, uuid
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

STOCK_PATH = r"c:\elish-pc\data\xe\elish-windows\blobs\drivers-ref\gpu\qcdxkm8250.sys"
P2J_PATH = r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys"
SQE_PATH = r"c:\elish-pc\work\dev\d6-gpu\a650_sqe.fw"
OUT_DIR = r"c:\elish-pc\work\tasks\gpu-swarm-20261204\cp-ring"

with open(STOCK_PATH, "rb") as f: ds = f.read()
with open(P2J_PATH, "rb") as f: dp = f.read()
with open(SQE_PATH, "rb") as f: sqe = f.read()

pe_p = pefile.PE(data=dp, fast_load=True)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def dis(s, e, limit=150):
    off = pe_p.get_offset_from_rva(s)
    lines = []
    for i, ins in enumerate(md.disasm(dp[off:off+(e-s)], s)):
        if i >= limit: lines.append("  ... trunc ..."); break
        raw = int.from_bytes(ins.bytes, "little")
        lines.append(f"  0x{ins.address:06x}: {raw:08x}  {ins.mnemonic:8s} {ins.op_str}")
    return lines

out = []
for title, s, e in [
    ("0x2c0560..0x2c0740 (engine+0x300 object init)", 0x2c0560, 0x2c0740),
    ("0x2b8b00..0x2b8cd0 (caller of 0x01dfa0)", 0x2b8b00, 0x2b8cd0),
    ("0x27ef38..0x27f080 (called by ResetFromTimeout)", 0x27ef38, 0x27f080),
    ("0x2c6198..0x2c62c0 (called by ResetFromTimeout)", 0x2c6198, 0x2c62c0),
    ("0x2c64b8..0x2c6620 (called by ResetFromTimeout)", 0x2c64b8, 0x2c6620),
]:
    out.append(f"=== {title} ===")
    out.extend(dis(s, e))
    out.append("")

# Find what 0x2c05b4 passes to and what object has vtable+0x1a8
# Search for ADRP+ADD refs to 0x191a10 region (0x191a00..0x191a30) and 0x1b6ee0 region (0x1b6ed0..0x1b6f00)
out.append("=== Code refs to 0x191a00..0x191a20 and 0x1b6ed0..0x1b6f00 ===")
for target_base in [0x191a00, 0x191780, 0x1b6ed0, 0x1b6ee0]:
    tpage = target_base & ~0xFFF
    toff = target_base & 0xFFF
    hits = []
    for sec in pe_p.sections:
        if not (sec.Characteristics & 0x20000000): continue
        va = sec.VirtualAddress; raw = sec.PointerToRawData; sz = min(sec.Misc_VirtualSize, sec.SizeOfRawData)
        c = dp[raw:raw+sz]
        for o in range(0, len(c)-7, 4):
            w0 = struct.unpack_from("<I", c, o)[0]
            if (w0 & 0x9F000000) == 0x90000000:
                immlo = (w0>>29)&3; immhi = (w0>>5)&0x7FFFF; imm = (immhi<<2)|immlo
                if imm & 0x100000: imm -= 0x200000
                pc = va + o
                if ((pc & ~0xFFF) + (imm<<12)) == tpage:
                    rd = w0 & 0x1F
                    for k in range(1, 6):
                        if o+4*k+4 > len(c): break
                        wk = struct.unpack_from("<I", c, o+4*k)[0]
                        if (wk & 0xFFC00000) == 0x91000000 and ((wk>>5)&0x1F)==rd and abs(((wk>>10)&0xFFF)-toff) < 0x30:
                            hits.append(f"0x{pc:06x}->0x{tpage+((wk>>10)&0xFFF):06x}")
    out.append(f"  0x{target_base:06x}: {hits[:10]}")

# SQE jump table entries for key opcodes
jt_off = 4 + struct.unpack_from("<I", sqe, 4)[0] * 4
# Wait: earlier summary said jt = 0x1e63 at word index 1 from off_sqe (so sqe word index 2)
jt_word_idx = struct.unpack_from("<I", sqe, 8)[0] & 0xFFFF
out.append(f"\n=== SQE header words[0..5]: {[hex(struct.unpack_from('<I', sqe, i*4)[0]) for i in range(6)]} ===")
jt_byte_off = 4 + jt_word_idx * 4
for op in [0x13, 0x26, 0x3d, 0x3e, 0x3f, 0x43, 0x46, 0x48, 0x53, 0x55, 0x5f]:
    pc_val = struct.unpack_from("<I", sqe, jt_byte_off + op*4)[0] & 0xFFFF
    out.append(f"  SQE op 0x{op:02x}: PC=0x{pc_val:04x}")

# Also decode GUIDs at 0x194a98, 0x194ad8, 0x1968e0, 0x195a10, 0x194ac8, 0x194ab8, 0x196130, 0x195b10, 0x195b70, 0x195bc0
out.append("\n=== All ETW / WPP Provider GUIDs ===")
for name, rva in [
    ("EtwReg1 (0x08b154)", 0x1968e0),
    ("EtwReg2 (0x291e78)", 0x195a10),
    ("EtwReg3 (0x29a598)", 0x194ac8),
    ("EtwReg4 (0x2d4c2c)", 0x194ab8),
    ("EtwReg5 (0x2dcb50)", 0x196130),
    ("McGen1 guid_ptr (0x19e2a0)", 0x194a98),
    ("McGen2 guid_ptr (0x19e2f0)", 0x194ad8),
    ("WPP1 (0x2933xx)", 0x195b10),
    ("WPP2 (0x2933xx)", 0x195b70),
    ("WPP3 (0x2933xx)", 0x195bc0),
]:
    o = pe_p.get_offset_from_rva(rva)
    g = str(uuid.UUID(bytes_le=dp[o:o+16]))
    out.append(f"  {name:30s} @ 0x{rva:06x}: {{{g}}}")

with open(f"{OUT_DIR}\\final_check.txt", "w") as f:
    f.write("\n".join(out))
print(f"Wrote final_check.txt ({len(out)} lines)")
