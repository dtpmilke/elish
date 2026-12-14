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

pe_s = pefile.PE(data=ds, fast_load=True)
pe_p = pefile.PE(data=dp, fast_load=True)

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = True

def rva_to_off(pe, rva):
    return pe.get_offset_from_rva(rva)

def dis_range(data, pe, start_rva, end_rva, limit=120):
    off = rva_to_off(pe, start_rva)
    size = end_rva - start_rva
    lines = []
    for i, ins in enumerate(md.disasm(data[off:off+size], start_rva)):
        if i >= limit:
            lines.append(f"  ... truncated at {limit} insns ...")
            break
        raw = int.from_bytes(ins.bytes, "little")
        lines.append(f"  0x{ins.address:06x}: {raw:08x}  {ins.mnemonic:8s} {ins.op_str}")
    return lines

def find_bl_callers(data, pe, target_rva):
    callers = []
    for sec in pe.sections:
        if not (sec.Characteristics & 0x20000000):
            continue
        va = sec.VirtualAddress
        raw_ptr = sec.PointerToRawData
        sz = min(sec.Misc_VirtualSize, sec.SizeOfRawData)
        chunk = data[raw_ptr:raw_ptr+sz]
        for off in range(0, len(chunk) - 3, 4):
            w = struct.unpack_from("<I", chunk, off)[0]
            if (w & 0xFC000000) == 0x94000000:  # BL
                imm26 = w & 0x03FFFFFF
                if imm26 & 0x02000000:
                    imm26 -= 0x04000000
                pc = va + off
                if pc + (imm26 << 2) == target_rva:
                    callers.append(pc)
    return callers

def find_adrp_add_refs(data, pe, target_rva):
    target_page = target_rva & ~0xFFF
    target_off = target_rva & 0xFFF
    refs = []
    for sec in pe.sections:
        if not (sec.Characteristics & 0x20000000):
            continue
        va = sec.VirtualAddress
        raw_ptr = sec.PointerToRawData
        sz = min(sec.Misc_VirtualSize, sec.SizeOfRawData)
        chunk = data[raw_ptr:raw_ptr+sz]
        for off in range(0, len(chunk) - 7, 4):
            w0 = struct.unpack_from("<I", chunk, off)[0]
            if (w0 & 0x9F000000) == 0x90000000:  # ADRP
                immlo = (w0 >> 29) & 3
                immhi = (w0 >> 5) & 0x7FFFF
                imm = (immhi << 2) | immlo
                if imm & 0x100000:
                    imm -= 0x200000
                pc = va + off
                page = (pc & ~0xFFF) + (imm << 12)
                if page == target_page:
                    rd = w0 & 0x1F
                    # check next 4 instructions for ADD xd, xd, #target_off
                    for k in range(1, 5):
                        if off + 4*k + 4 > len(chunk):
                            break
                        wk = struct.unpack_from("<I", chunk, off + 4*k)[0]
                        if (wk & 0xFFC00000) == 0x91000000:
                            rn = (wk >> 5) & 0x1F
                            imm12 = (wk >> 10) & 0xFFF
                            if rn == rd and imm12 == target_off:
                                refs.append(pc)
    return refs

# 1. Q1 functions
q1_lines = []
q1_ranges = [
    ("0x0067b0 (vtable+0x1a8)", 0x0067b0, 0x006820),
    ("0x2c4498 (ResetEngine inner)", 0x2c4498, 0x2c4650),
    ("0x297dd0 (ResetFromTimeout)", 0x297dd0, 0x298190),
    ("0x298190 (RestartFromTimeout)", 0x298190, 0x298480),
    ("0x298480 (QueryCurrentFence)", 0x298480, 0x298600),
    ("0x014100 (InterruptRoutine)", 0x014100, 0x014700),
    ("0x014d30 (DpcRoutine)", 0x014d30, 0x0150e0),
    ("0x01d0b0..0x01d6a8 (RB0 wait/reset helpers)", 0x01d0b0, 0x01d6a8),
]
for title, s, e in q1_ranges:
    q1_lines.append(f"=== {title} ===")
    q1_lines.extend(dis_range(dp, pe_p, s, e, limit=250))
    q1_lines.append("")

q1_lines.append("=== BL callers ===")
for sym, rva in [("0x01cd10 (Preempt)", 0x01cd10), ("0x01d0b0 (WaitRB_RBBM)", 0x01d0b0),
                 ("0x01d1c0", 0x01d1c0), ("0x01d1d0", 0x01d1d0), ("0x01d2c8", 0x01d2c8),
                 ("0x01d450", 0x01d450), ("0x01df98 (p1w budget)", 0x01df98), ("0x01dfb8 (p1w emit)", 0x01dfb8)]:
    q1_lines.append(f"  {sym}: BL={ [hex(x) for x in find_bl_callers(dp, pe_p, rva)] }, ADRP+ADD={ [hex(x) for x in find_adrp_add_refs(dp, pe_p, rva)] }")

# Check vtables in .rdata referencing 0x01d0b0 or 0x2c4498 or 0x01cd10
rdata_sec = [s for s in pe_p.sections if s.Name.rstrip(b"\x00") == b".rdata"][0]
rdata_va = rdata_sec.VirtualAddress
rdata_raw = rdata_sec.PointerToRawData
rdata_sz = min(rdata_sec.Misc_VirtualSize, rdata_sec.SizeOfRawData)
image_base = pe_p.OPTIONAL_HEADER.ImageBase
q1_lines.append("\n=== .rdata pointers to 0x01d0b0 / 0x01cd10 / 0x01df98 / 0x01dfb8 / 0x2c4498 ===")
targets = {image_base + r: r for r in [0x01d0b0, 0x01cd10, 0x01df98, 0x01dfb8, 0x2c4498, 0x297dd0, 0x298190]}
for off in range(0, rdata_sz - 7, 8):
    val = struct.unpack_from("<Q", dp, rdata_raw + off)[0]
    if val in targets:
        q1_lines.append(f"  .rdata 0x{rdata_va + off:06x} -> 0x{targets[val]:06x}")

with open(f"{OUT_DIR}\\q1_details.txt", "w") as f:
    f.write("\n".join(q1_lines))

print(f"Wrote q1_details.txt ({len(q1_lines)} lines)")
