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

def dis_range(data, pe, start_rva, end_rva, limit=250):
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

# --- PART A: Q1 remaining ---
q1_extra = []
for title, s, e in [
    ("0x017ec0..0x018020 (Preempt node0 wrapper)", 0x017ec0, 0x018020),
    ("0x2a0810..0x2a0940 (DxgkDdiResetEngine)", 0x2a0810, 0x2a0940),
    ("0x01aff8..0x01b320 (RBBM_INT_0_STATUS handler)", 0x01aff8, 0x01b320),
    ("0x01d2e0..0x01d520 (RB0 +0x1268 / reset)", 0x01d2e0, 0x01d520),
    ("0x2b3e80..0x2b4620 (Caller of 0x01d0b0)", 0x2b3e80, 0x2b4620),
    ("0x2b6de0..0x2b7000 (Called at end of 0x2b7210)", 0x2b6de0, 0x2b7000),
    ("0x29efe0..0x29f240 (RestartFromTimeout case 0)", 0x29efe0, 0x29f240),
    ("0x2c7780..0x2c7980 (RestartFromTimeout case 2)", 0x2c7780, 0x2c7980),
]:
    q1_extra.append(f"=== {title} ===")
    q1_extra.extend(dis_range(dp, pe_p, s, e, limit=300))
    q1_extra.append("")

# Find all STR x*, [x*, #0x300] in PAGE (or anywhere) to locate engine+0x300 object type
q1_extra.append("=== STR to +0x300 in .text and PAGE ===")
for sec in pe_p.sections:
    if not (sec.Characteristics & 0x20000000):
        continue
    va = sec.VirtualAddress
    raw_ptr = sec.PointerToRawData
    sz = min(sec.Misc_VirtualSize, sec.SizeOfRawData)
    chunk = dp[raw_ptr:raw_ptr+sz]
    for off in range(0, len(chunk) - 3, 4):
        w = struct.unpack_from("<I", chunk, off)[0]
        # STR Xt, [Xn, #0x300]: 64-bit unsigned offset 0x300/8 = 0x60 -> imm12=0x60
        # 0xF9000000 | (0x60 << 10) = 0xF9018000, mask 0xFFFFFC00
        if (w & 0xFFFFFC00) == 0xF9018000:
            q1_extra.append(f"  0x{va+off:06x}: {w:08x} (STR +0x300)")

# Also find all BL callers of 0x2b3e80..0x2b45d8
def find_bl(rva_target):
    res = []
    for sec in pe_p.sections:
        if not (sec.Characteristics & 0x20000000): continue
        va = sec.VirtualAddress; raw_ptr = sec.PointerToRawData; sz = min(sec.Misc_VirtualSize, sec.SizeOfRawData)
        chunk = dp[raw_ptr:raw_ptr+sz]
        for off in range(0, len(chunk)-3, 4):
            w = struct.unpack_from("<I", chunk, off)[0]
            if (w & 0xFC000000) == 0x94000000:
                imm26 = w & 0x03FFFFFF
                if imm26 & 0x02000000: imm26 -= 0x04000000
                pc = va + off
                if pc + (imm26 << 2) == rva_target:
                    res.append(pc)
    return res

for t in [0x2b3e80, 0x2b3f00, 0x2b4000, 0x01c9b0, 0x01cb80, 0x01b320]:
    pass

with open(f"{OUT_DIR}\\q1_extra.txt", "w") as f:
    f.write("\n".join(q1_extra))

# --- PART B: Q2 PM4 Parity & 0x01df98 refs & 0x01e440/0x01e500/0x01ccfc ---
q2_lines = []
def pm4_t7_check(hdr):
    # Type 7: bits [31:28] == 7
    # bits [27:23] = 0? No: let's check bit layout:
    # Type 7 header:
    # [31:28] = 0x7
    # [27] = 0 (type7) or parity? Wait: let's extract fields using odd-parity formula from 0x01a9c4!
    # Look at 0x01a9c4..0x01a9f8:
    #   w12 = dword_count (payload dwords)
    #   w15 = w12+1 -> count_bits = w12 & 0x7FFF
    #   opcode = ...
    # Let's compute odd parity of 15-bit count (bits 0..14) and 7-bit opcode (bits 16..22)!
    typ = (hdr >> 28) & 0xF
    cnt = hdr & 0x7FFF
    cnt_p = (hdr >> 15) & 1
    op = (hdr >> 16) & 0x7F
    op_p = (hdr >> 23) & 1
    zero24_27 = (hdr >> 24) & 0xF
    odd_p_cnt = 1 ^ (bin(cnt).count("1") & 1)
    odd_p_op = 1 ^ (bin(op).count("1") & 1)
    return {
        "hdr": f"0x{hdr:08x}",
        "type": typ,
        "op": f"0x{op:02x}",
        "op_p": op_p,
        "expected_op_p": odd_p_op,
        "op_p_ok": op_p == odd_p_op,
        "cnt": cnt,
        "cnt_p": cnt_p,
        "expected_cnt_p": odd_p_cnt,
        "cnt_p_ok": cnt_p == odd_p_cnt,
        "bits24_27": f"0x{zero24_27:x}"
    }

q2_lines.append("=== PM4 Type-7 Header & Parity Verification ===")
test_hdrs = [
    ("0x01c8b8/0x01c940 CP_5F (0x5f, cnt=1)", 0x70df0001),
    ("0x01c8e8/0x01dff0 CP_WAIT_FOR_IDLE (0x26, cnt=0)", 0x70268000),
    ("0x01dfb8/0x01dfe0 CP_WAIT_FOR_ME (0x13, cnt=0)", 0x70138000),
    ("0x01dfc4 CP_SMMU_TABLE_UPDATE (0x53, cnt=3)", 0x70d38003),
    ("0x01e010 CP_SET_DRAW_STATE (0x43, cnt=3)", 0x70438003),
    ("0x01e040 CP_EVENT_WRITE (0x46, cnt=1)", 0x70468001),
    ("0x01e08c CP_MEM_WRITE (0x3e, cnt=3)", 0x703e8003),
    ("0x01e440/0x01cb14 CP_55 (0x55, cnt=3)", 0x70d58003),
    ("0x01aa60 (from 0x01aa14) CP_INDIRECT_BUFFER?", struct.unpack_from("<I", dp, pe_p.get_offset_from_rva(0x01aa60))[0]),
    ("0x01c974 literal", struct.unpack_from("<I", dp, pe_p.get_offset_from_rva(0x01c974))[0]),
    ("0x01e090 literal", struct.unpack_from("<I", dp, pe_p.get_offset_from_rva(0x01e090))[0]),
    ("0x01e094 literal", struct.unpack_from("<I", dp, pe_p.get_offset_from_rva(0x01e094))[0]),
    ("0x2b4610 literal", struct.unpack_from("<I", dp, pe_p.get_offset_from_rva(0x2b4610))[0]),
]
for name, h in test_hdrs:
    q2_lines.append(f"  {name}: {pm4_t7_check(h)}")

q2_lines.append("\n=== 0x01df98 ADRP (any offset) & .rdata / .data pointers ===")
image_base = pe_p.OPTIONAL_HEADER.ImageBase
target_va = image_base + 0x01df98
for sec in pe_p.sections:
    va = sec.VirtualAddress; raw_ptr = sec.PointerToRawData; sz = min(sec.Misc_VirtualSize, sec.SizeOfRawData)
    chunk = dp[raw_ptr:raw_ptr+sz]
    for off in range(0, len(chunk)-7, 8):
        val = struct.unpack_from("<Q", chunk, off)[0]
        if val == target_va:
            q2_lines.append(f"  Data ptr in {sec.Name.decode(errors='ignore')} 0x{va+off:06x} -> 0x01df98")
# Check ADRP #0x1d000 + ADD #0xf98 anywhere in function (up to 30 insns)
for sec in pe_p.sections:
    if not (sec.Characteristics & 0x20000000): continue
    va = sec.VirtualAddress; raw_ptr = sec.PointerToRawData; sz = min(sec.Misc_VirtualSize, sec.SizeOfRawData)
    chunk = dp[raw_ptr:raw_ptr+sz]
    for off in range(0, len(chunk)-3, 4):
        w0 = struct.unpack_from("<I", chunk, off)[0]
        if (w0 & 0x9F000000) == 0x90000000:
            immlo = (w0 >> 29) & 3; immhi = (w0 >> 5) & 0x7FFFF
            imm = (immhi << 2) | immlo
            if imm & 0x100000: imm -= 0x200000
            pc = va + off
            if ((pc & ~0xFFF) + (imm << 12)) == 0x1d000:
                rd = w0 & 0x1F
                for k in range(1, 30):
                    if off+4*k+4 > len(chunk): break
                    wk = struct.unpack_from("<I", chunk, off+4*k)[0]
                    if (wk & 0xFFC00000) == 0x91000000 and ((wk>>5)&0x1F) == rd and ((wk>>10)&0xFFF) == 0xf98:
                        q2_lines.append(f"  Code ADRP+ADD 0x{pc:06x}..0x{pc+4*k:06x} -> 0x01df98")

q2_lines.append("\n=== 0x01cb00..0x01cc80 and 0x01e3f0..0x01e620 (CP_55 callers & 0x01e098 context) ===")
q2_lines.extend(dis_range(dp, pe_p, 0x01c6e0, 0x01c780, limit=80))
q2_lines.append("---")
q2_lines.extend(dis_range(dp, pe_p, 0x01cc00, 0x01cd10, limit=80))
q2_lines.append("---")
q2_lines.extend(dis_range(dp, pe_p, 0x01e3f0, 0x01e620, limit=150))

with open(f"{OUT_DIR}\\q2_extra.txt", "w") as f:
    f.write("\n".join(q2_lines))

# --- PART C: Q4 ETW / WPP check (0x010580, 0x00f478, 0x010920, .rsrc) ---
q4_lines = []
for title, s, e in [
    ("0x010580 (ETW/WPP?)", 0x010580, 0x010920),
    ("0x00f478 (ETW/WPP?)", 0x00f478, 0x00f5e0),
    ("0x010920 (QC log)", 0x010920, 0x010ae0),
    ("0x00e918 (QC log 2)", 0x00e918, 0x00ea50),
    ("0x00ec10 (QC log 3)", 0x00ec10, 0x00ed50),
]:
    q4_lines.append(f"=== {title} ===")
    q4_lines.extend(dis_range(dp, pe_p, s, e, limit=160))
    q4_lines.append("")

# Check .rsrc directory for WEVT_TEMPLATE / MOF
if hasattr(pe_p, "DIRECTORY_ENTRY_RESOURCE"):
    pass
pe_full = pefile.PE(data=dp)
q4_lines.append("=== PE Resource Types ===")
if hasattr(pe_full, "DIRECTORY_ENTRY_RESOURCE"):
    for entry in pe_full.DIRECTORY_ENTRY_RESOURCE.entries:
        tname = entry.name.string.decode(errors="ignore") if entry.name else pefile.RESOURCE_TYPE.get(entry.id, f"ID_{entry.id}")
        q4_lines.append(f"  Resource Type: {tname} (id={entry.id})")
        if hasattr(entry, "directory"):
            for e2 in entry.directory.entries:
                n2 = e2.name.string.decode(errors="ignore") if e2.name else f"id={e2.id}"
                q4_lines.append(f"    -> {n2}")

# Also search for "WEVT" or "CRIM" in .rdata / .rsrc
for tag in [b"WEVT", b"CRIM", b"ETW", b"WPP"]:
    idx = dp.find(tag)
    hits = []
    while idx != -1 and len(hits) < 10:
        hits.append(hex(idx))
        idx = dp.find(tag, idx + 1)
    q4_lines.append(f"Tag {tag!r}: {hits}")

with open(f"{OUT_DIR}\\q4_extra.txt", "w") as f:
    f.write("\n".join(q4_lines))

print(f"Done: q1_extra={len(q1_extra)} lines, q2_extra={len(q2_lines)} lines, q4_extra={len(q4_lines)} lines")
