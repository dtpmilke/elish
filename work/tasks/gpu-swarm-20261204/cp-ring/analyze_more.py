import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

STOCK_PATH = r"c:\elish-pc\data\xe\elish-windows\blobs\drivers-ref\gpu\qcdxkm8250.sys"
P2J_PATH = r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys"
OUT_DIR = r"c:\elish-pc\work\tasks\gpu-swarm-20261204\cp-ring"

with open(STOCK_PATH, "rb") as f:
    ds = f.read()
with open(P2J_PATH, "rb") as f:
    dp = f.read()

pe_p = pefile.PE(data=dp, fast_load=True)
pe_s = pefile.PE(data=ds, fast_load=True)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def dis_range(data, pe, start_rva, end_rva, limit=300):
    off = pe.get_offset_from_rva(start_rva)
    size = end_rva - start_rva
    lines = []
    for i, ins in enumerate(md.disasm(data[off:off+size], start_rva)):
        if i >= limit:
            lines.append("  ... truncated ...")
            break
        raw = int.from_bytes(ins.bytes, "little")
        lines.append(f"  0x{ins.address:06x}: {raw:08x}  {ins.mnemonic:8s} {ins.op_str}")
    return lines

out = []

# 1. Where does 0x2b72b4 / 0x2b72d4 / 0x2b72fc live, and what calls 0x2b45d8?
for title, s, e in [
    ("0x2b7200..0x2b7420 (vtable/fnptrs init)", 0x2b7200, 0x2b7420),
    ("0x2b4500..0x2b4700 (caller of 0x01d0b0)", 0x2b4500, 0x2b4700),
    ("0x2c02c0..0x2c0560 (engine array init +0x300?)", 0x2c02c0, 0x2c0560),
    ("0x2c0cc0..0x2c0ea0 (+0xf10 ref 2)", 0x2c0cc0, 0x2c0ea0),
    ("0x2c1780..0x2c1950 (+0xf10 ref 3)", 0x2c1780, 0x2c1950),
    ("0x015f00..0x016300 (ISR GPU irq handler)", 0x015f00, 0x016300),
    ("0x01d1c0..0x01d6a8 (RB0 / reset / GPU helpers)", 0x01d1c0, 0x01d6a8),
    ("0x016670..0x016800 (ISR irq bit0 helper)", 0x016670, 0x016800),
]:
    out.append(f"=== {title} ===")
    out.extend(dis_range(dp, pe_p, s, e, limit=300))
    out.append("")

# 2. Search ALL references (ADRP+ADD within 12 insns, or ADR) to 0x01df98, 0x01dfb8, 0x01d1c0, 0x01d1d0, 0x01d2c8, 0x01d450
targets = [0x01df98, 0x01dfb8, 0x01d1c0, 0x01d1d0, 0x01d2c8, 0x01d450, 0x01cd10, 0x01d0b0]
out.append("=== Broad ADRP+ADD (<=12 insns) & ADR refs ===")
tpages = {t & ~0xFFF: t for t in targets}
for sec in pe_p.sections:
    if not (sec.Characteristics & 0x20000000):
        continue
    va = sec.VirtualAddress
    raw_ptr = sec.PointerToRawData
    sz = min(sec.Misc_VirtualSize, sec.SizeOfRawData)
    chunk = dp[raw_ptr:raw_ptr+sz]
    for off in range(0, len(chunk) - 7, 4):
        w0 = struct.unpack_from("<I", chunk, off)[0]
        pc = va + off
        # ADRP
        if (w0 & 0x9F000000) == 0x90000000:
            immlo = (w0 >> 29) & 3
            immhi = (w0 >> 5) & 0x7FFFF
            imm = (immhi << 2) | immlo
            if imm & 0x100000: imm -= 0x200000
            page = (pc & ~0xFFF) + (imm << 12)
            for t in targets:
                if page == (t & ~0xFFF):
                    rd = w0 & 0x1F
                    toff = t & 0xFFF
                    for k in range(1, 13):
                        if off + 4*k + 4 > len(chunk): break
                        wk = struct.unpack_from("<I", chunk, off + 4*k)[0]
                        if (wk & 0xFFC00000) == 0x91000000:
                            rn = (wk >> 5) & 0x1F
                            imm12 = (wk >> 10) & 0xFFF
                            if rn == rd and imm12 == toff:
                                out.append(f"  0x{pc:06x} -> 0x{t:06x} (ADRP+ADD+{k*4})")
        # ADR
        elif (w0 & 0x9F000000) == 0x10000000:
            immlo = (w0 >> 29) & 3
            immhi = (w0 >> 5) & 0x7FFFF
            imm = (immhi << 2) | immlo
            if imm & 0x100000: imm -= 0x200000
            if pc + imm in targets:
                out.append(f"  0x{pc:06x} -> 0x{pc+imm:06x} (ADR)")

with open(f"{OUT_DIR}\\q1_more.txt", "w") as f:
    f.write("\n".join(out))
print(f"Wrote q1_more.txt ({len(out)} lines)")
