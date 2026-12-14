import struct, uuid
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

STOCK_PATH = r"c:\elish-pc\data\xe\elish-windows\blobs\drivers-ref\gpu\qcdxkm8250.sys"
P2J_PATH = r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys"
OUT_DIR = r"c:\elish-pc\work\tasks\gpu-swarm-20261204\cp-ring"

with open(STOCK_PATH, "rb") as f: ds = f.read()
with open(P2J_PATH, "rb") as f: dp = f.read()
pe_p = pefile.PE(data=dp, fast_load=True)
pe_s = pefile.PE(data=ds, fast_load=True)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def dis(data, pe, s, e, limit=200):
    off = pe.get_offset_from_rva(s)
    lines = []
    for i, ins in enumerate(md.disasm(data[off:off+(e-s)], s)):
        if i >= limit: lines.append("  ... trunc ..."); break
        raw = int.from_bytes(ins.bytes, "little")
        lines.append(f"  0x{ins.address:06x}: {raw:08x}  {ins.mnemonic:8s} {ins.op_str}")
    return lines

def find_bl(rva_target):
    hits = []
    for sec in pe_p.sections:
        if not (sec.Characteristics & 0x20000000): continue
        va = sec.VirtualAddress; raw = sec.PointerToRawData; sz = min(sec.Misc_VirtualSize, sec.SizeOfRawData)
        c = dp[raw:raw+sz]
        for o in range(0, len(c)-3, 4):
            w = struct.unpack_from("<I", c, o)[0]
            if (w & 0xFC000000) == 0x94000000:
                imm = w & 0x03FFFFFF
                if imm & 0x02000000: imm -= 0x04000000
                pc = va + o
                if pc + (imm << 2) == rva_target:
                    hits.append(pc)
    return hits

out = []

# 1. Callers of 0x01dfa0 (p1w budget helper) and 0x01def8 (caller wrapper?)
out.append("=== Callers of 0x01dfa0, 0x01def8, 0x01dfb8, 0x01e098 ===")
for sym, rva in [("0x01dfa0", 0x01dfa0), ("0x01def8", 0x01def8), ("0x01dfb8", 0x01dfb8), ("0x01e098", 0x01e098)]:
    out.append(f"  {sym}: {[hex(x) for x in find_bl(rva)]}")

# 2. Disassemble 0x01dd60..0x01dfa0 (AllocRingSpace / 0x01def8) and 0x01c580..0x01c700 (ctx switch flag)
for title, s, e in [
    ("0x01dd60..0x01dfa0 (ring alloc & 0x01def8)", 0x01dd60, 0x01dfa0),
    ("0x01c540..0x01c700 (SubmitCommand ctx-switch check)", 0x01c540, 0x01c700),
    ("0x01e214..0x01e238 literals", 0x01e214, 0x01e238),
    ("0x2b6f60..0x2b7210 (rest of registry init)", 0x2b6f60, 0x2b7210),
    ("0x2b9698..0x2b9820 (boot/init PM4 0x48)", 0x2b9698, 0x2b9820),
    ("0x2b9a68..0x2b9b58 (P2J cave patch)", 0x2b9a68, 0x2b9b58),
    ("0x355720..0x3557c0 (All s4a/p2j caves in PAGE)", 0x355720, 0x3557c0),
    ("0x262ee0..0x2631b0 (0x26316c cave caller)", 0x262ee0, 0x2631b0),
    ("0x0cee80..0x0cefb0 (A6xx hw config func)", 0x0cee80, 0x0cefb0),
    ("0x2c0e38..0x2c1000 & 0x2c1640..0x2c18e8", 0x2c0e38, 0x2c1000),
]:
    out.append(f"\n=== {title} ===")
    out.extend(dis(dp, pe_p, s, e, limit=220))

# Literals at 0x01e218..0x01e238
out.append("\n=== Literals 0x01e218..0x01e238 & 0x01ccf8..0x01cd08 ===")
for rva in list(range(0x01e218, 0x01e238, 4)) + list(range(0x01ccf8, 0x01cd08, 4)) + [0x2b4608]:
    o = pe_p.get_offset_from_rva(rva)
    out.append(f"  0x{rva:06x}: 0x{struct.unpack_from('<I', dp, o)[0]:08x}")

# 3. Check what writes to engine+0x300 (search for 0x300 in ADD or STP in PAGE)
out.append("\n=== Search +0x300 references in 0x2bf000..0x2c6000 ===")
off_s = pe_p.get_offset_from_rva(0x2bf000)
off_e = pe_p.get_offset_from_rva(0x2c6000)
for o in range(off_s, off_e, 4):
    w = struct.unpack_from("<I", dp, o)[0]
    rva = 0x2bf000 + (o - off_s)
    # ADD Xd, Xn, #0x300 -> 0x910c0000 mask 0xFFFFFC00
    if (w & 0xFFFFFC00) == 0x910c0000 or (w & 0xFFE0FC00) == 0xD2806000 or (w & 0xFFFFFC00) == 0xF9018000 or (w & 0xFFFFFC00) == 0xF9418000:
        ins = next(md.disasm(dp[o:o+4], rva), None)
        if ins:
            out.append(f"  0x{rva:06x}: {ins.mnemonic} {ins.op_str}")

# 4. Inspect strings/data at 0x191a10, 0x1b6ee0, 0x1bbeb0, 0x171790, 0x343d08..0x343dc0
out.append("\n=== Data / Strings Inspection ===")
o = pe_p.get_offset_from_rva(0x343cd0)
out.append("0x343cd0..0x343e50 ascii/utf16:")
chunk = dp[o:o+0x200]
cur = 0
for part in chunk.split(b"\x00"):
    if len(part) >= 3 and all(32 <= b < 127 for b in part):
        out.append(f"  0x{0x343cd0+cur:06x}: {part.decode()}")
    cur += len(part) + 1

for rva, sz in [(0x191a00, 32), (0x1b6ed0, 48), (0x1bbeb0, 96)]:
    o = pe_p.get_offset_from_rva(rva)
    out.append(f"  0x{rva:06x} stock: {ds[o:o+sz].hex()}")
    out.append(f"  0x{rva:06x} p2j  : {dp[o:o+sz].hex()}")

# 5. ETW MCGEN / TraceLogging GUIDs & Metadata at 0x19e2a0, 0x19e2f0, 0x19e340, 0x195030, 0x195440, 0x195760, 0x194b08, 0x196140
out.append("\n=== ETW / TraceLogging Structs ===")
for rva in [0x19e2a0, 0x19e2f0, 0x19e340]:
    o = pe_p.get_offset_from_rva(rva)
    q0, q1, q2 = struct.unpack_from("<QQQ", dp, o)
    out.append(f"  MCGEN/TL ctx 0x{rva:06x}: handle=0x{q0:x}, meta_ptr=0x{struct.unpack_from('<Q', dp, o+0x30)[0]:x}, guid_ptr=0x{struct.unpack_from('<Q', dp, o+0x38)[0]:x}")
for rva in [0x195760, 0x195030, 0x195440, 0x194b08, 0x196140, 0x195a40]:
    o = pe_p.get_offset_from_rva(rva)
    raw = dp[o:o+80]
    g = str(uuid.UUID(bytes_le=raw[:16]))
    asc = "".join(chr(b) if 32<=b<127 else "." for b in raw[16:])
    out.append(f"  0x{rva:06x}: first16_guid={g}, +16..80={asc}")

with open(f"{OUT_DIR}\\loose_ends.txt", "w") as f:
    f.write("\n".join(out))
print(f"Wrote loose_ends.txt ({len(out)} lines)")
