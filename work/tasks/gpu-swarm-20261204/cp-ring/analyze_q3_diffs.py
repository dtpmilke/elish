import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

STOCK_PATH = r"c:\elish-pc\data\xe\elish-windows\blobs\drivers-ref\gpu\qcdxkm8250.sys"
P2J_PATH = r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys"
PATCHER_PATH = r"c:\elish-pc\release\display\patch_adreno650.py"
OUT_DIR = r"c:\elish-pc\work\tasks\gpu-swarm-20261204\cp-ring"

with open(STOCK_PATH, "rb") as f: ds = f.read()
with open(P2J_PATH, "rb") as f: dp = f.read()

pe_p = pefile.PE(data=dp, fast_load=True)
pe_s = pefile.PE(data=ds, fast_load=True)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

# Load patch_adreno650.py patch ranges
import importlib.util
spec = importlib.util.spec_from_file_location("patcher", PATCHER_PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

covered = set()
for p in mod.PATCHES:
    off, new = p["file_off"], p["new"]
    for b in range(off, off + len(new)):
        covered.add(b)

def dis_ctx(data, pe, rva, before=8, after=12):
    start = max(rva - before*4, pe.sections[0].VirtualAddress)
    off = pe.get_offset_from_rva(start)
    sz = (before + after + 1) * 4
    lines = []
    for ins in md.disasm(data[off:off+sz], start):
        raw = int.from_bytes(ins.bytes, "little")
        mark = ">>>" if ins.address == rva else "   "
        lines.append(f"  {mark} 0x{ins.address:06x}: {raw:08x}  {ins.mnemonic:8s} {ins.op_str}")
    return lines

def find_func_start(data, pe, rva):
    off = pe.get_offset_from_rva(rva)
    # scan backwards up to 0x2000 bytes for stp x29, x30 or stp x19, x20 or udf #0
    for back in range(4, 0x2000, 4):
        if off - back < 4: break
        prev = struct.unpack_from("<I", data, off - back - 4)[0]
        cur = struct.unpack_from("<I", data, off - back)[0]
        if prev == 0x00000000 or prev == 0xD65F03C0 or prev == 0xD503201F:
            if (cur & 0xFFC003E0) in (0xA98003E0,) or (cur & 0xFF000000) in (0xA9000000, 0xF8000000, 0xD10003FF) or cur == 0xD503237F:
                return rva - back
    return None

def find_bl_to(rva):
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
                if pc + (imm << 2) == rva:
                    hits.append(pc)
    return hits

out = []

# 1. Code sections (.text, PAGE)
for sec_p in pe_p.sections:
    sname = sec_p.Name.rstrip(b"\x00").decode(errors="ignore")
    if sname not in (".text", "PAGE"):
        continue
    sec_s = [s for s in pe_s.sections if s.Name.rstrip(b"\x00") == sec_p.Name.rstrip(b"\x00")][0]
    va = sec_p.VirtualAddress
    rp = sec_p.PointerToRawData
    rs = sec_s.PointerToRawData
    sz = min(sec_p.Misc_VirtualSize, sec_p.SizeOfRawData, sec_s.Misc_VirtualSize, sec_s.SizeOfRawData)
    diffs = []
    for o in range(0, sz - 3, 4):
        ws = struct.unpack_from("<I", ds, rs + o)[0]
        wp = struct.unpack_from("<I", dp, rp + o)[0]
        if ws != wp:
            # check if all 4 bytes covered
            if all((rp + o + k) in covered for k in range(4)):
                continue
            diffs.append((va + o, rp + o, ws, wp))
    out.append(f"=== SECTION {sname}: {len(diffs)} unlisted 32-bit word diffs ===")
    # cluster diffs within 0x60 bytes
    clusters = []
    for item in diffs:
        if not clusters or item[0] - clusters[-1][-1][0] > 0x60:
            clusters.append([item])
        else:
            clusters[-1].append(item)
    for cl in clusters:
        r0 = cl[0][0]; r1 = cl[-1][0]
        fstart = find_func_start(dp, pe_p, r0)
        callers = find_bl_to(fstart) if fstart else []
        out.append(f"\n--- Cluster 0x{r0:06x}..0x{r1:06x} ({len(cl)} words), func~={hex(fstart) if fstart else '?'}, callers={[hex(x) for x in callers[:8]]} ---")
        for rva, off, ws, wp in cl:
            i_s = next(md.disasm(struct.pack("<I", ws), rva), None)
            i_p = next(md.disasm(struct.pack("<I", wp), rva), None)
            ms = f"{i_s.mnemonic} {i_s.op_str}" if i_s else f".word 0x{ws:08x}"
            mp = f"{i_p.mnemonic} {i_p.op_str}" if i_p else f".word 0x{wp:08x}"
            out.append(f"  DIFF RVA 0x{rva:06x} (off 0x{off:06x}): {ws:08x} -> {wp:08x} | {ms:30s} -> {mp}")
        # Context in p2j and stock around cluster
        ctx_start = max(r0 - 0x20, va)
        ctx_end = min(r1 + 0x38, va + sz)
        out.append("  [Stock ctx]:")
        for ins in md.disasm(ds[rs + (ctx_start - va):rs + (ctx_end - va)], ctx_start):
            raw = int.from_bytes(ins.bytes, "little")
            mark = "*" if any(ins.address == d[0] for d in cl) else " "
            out.append(f"   {mark}0x{ins.address:06x}: {raw:08x}  {ins.mnemonic:8s} {ins.op_str}")
        out.append("  [P2J ctx]:")
        for ins in md.disasm(dp[rp + (ctx_start - va):rp + (ctx_end - va)], ctx_start):
            raw = int.from_bytes(ins.bytes, "little")
            mark = "*" if any(ins.address == d[0] for d in cl) else " "
            out.append(f"   {mark}0x{ins.address:06x}: {raw:08x}  {ins.mnemonic:8s} {ins.op_str}")

# 2. Data sections (.rdata, .data) unlisted diffs
for sec_p in pe_p.sections:
    sname = sec_p.Name.rstrip(b"\x00").decode(errors="ignore")
    if sname not in (".rdata", ".data"):
        continue
    sec_s = [s for s in pe_s.sections if s.Name.rstrip(b"\x00") == sec_p.Name.rstrip(b"\x00")][0]
    va = sec_p.VirtualAddress; rp = sec_p.PointerToRawData; rs = sec_s.PointerToRawData
    sz = min(sec_p.Misc_VirtualSize, sec_p.SizeOfRawData, sec_s.Misc_VirtualSize, sec_s.SizeOfRawData)
    regions = []
    in_reg = False; reg_s = 0
    for o in range(sz):
        if ds[rs+o] != dp[rp+o] and ((rp+o) not in covered):
            if not in_reg:
                in_reg = True; reg_s = o
        else:
            if in_reg:
                regions.append((reg_s, o))
                in_reg = False
    if in_reg:
        regions.append((reg_s, sz))
    # coalesce within 16 bytes
    coal = []
    for s_o, e_o in regions:
        if not coal or s_o - coal[-1][1] > 16:
            coal.append([s_o, e_o])
        else:
            coal[-1][1] = e_o
    out.append(f"\n=== SECTION {sname}: {len(coal)} coalesced uncovered diff regions ===")
    for s_o, e_o in coal:
        rva = va + s_o
        length = e_o - s_o
        s_hex = ds[rs+s_o : rs+min(e_o, s_o+64)].hex()
        p_hex = dp[rp+s_o : rp+min(e_o, s_o+64)].hex()
        # Check printable ASCII
        s_asc = "".join(chr(b) if 32 <= b < 127 else "." for b in ds[rs+s_o : rs+min(e_o, s_o+64)])
        p_asc = "".join(chr(b) if 32 <= b < 127 else "." for b in dp[rp+s_o : rp+min(e_o, s_o+64)])
        out.append(f"  RVA 0x{rva:06x}..0x{va+e_o:06x} (off 0x{rp+s_o:06x}, len={length}):")
        out.append(f"    stock: {s_hex} | {s_asc}")
        out.append(f"    p2j  : {p_hex} | {p_asc}")
        # Check ADRP+ADD / .rdata refs to first 4 bytes of region
        target_page = rva & ~0xFFF; target_off = rva & 0xFFF
        code_refs = []
        for csec in pe_p.sections:
            if not (csec.Characteristics & 0x20000000): continue
            cva = csec.VirtualAddress; crp = csec.PointerToRawData; csz = min(csec.Misc_VirtualSize, csec.SizeOfRawData)
            cchunk = dp[crp:crp+csz]
            for co in range(0, len(cchunk)-7, 4):
                w0 = struct.unpack_from("<I", cchunk, co)[0]
                if (w0 & 0x9F000000) == 0x90000000:
                    immlo = (w0>>29)&3; immhi = (w0>>5)&0x7FFFF
                    imm = (immhi<<2)|immlo
                    if imm & 0x100000: imm -= 0x200000
                    pc = cva + co
                    if ((pc & ~0xFFF) + (imm<<12)) == target_page:
                        rd = w0 & 0x1F
                        for k in range(1, 6):
                            if co+4*k+4 > len(cchunk): break
                            wk = struct.unpack_from("<I", cchunk, co+4*k)[0]
                            if (wk & 0xFFC00000) == 0x91000000 and ((wk>>5)&0x1F) == rd and ((wk>>10)&0xFFF) == target_off:
                                code_refs.append(hex(pc))
        out.append(f"    code ADRP+ADD refs: {code_refs[:10]}")

with open(f"{OUT_DIR}\\q3_diffs_disasm.txt", "w") as f:
    f.write("\n".join(out))
print(f"Wrote q3_diffs_disasm.txt ({len(out)} lines)")
