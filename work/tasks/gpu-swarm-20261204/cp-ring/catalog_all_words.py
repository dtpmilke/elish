import pefile
import struct
import sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

sys.path.insert(0, r"c:\elish-pc\release\display")
import patch_adreno650

STOCK = Path(r"c:\elish-pc\data\xe\elish-windows\blobs\drivers-ref\gpu\qcdxkm8250.sys")
P2J = Path(r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys")

pe_s = pefile.PE(str(STOCK), fast_load=True)
ds = STOCK.read_bytes()
dp = P2J.read_bytes()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def disasm_word(data, off, rva):
    w = data[off:off+4]
    ins = list(md.disasm(w, rva))
    if ins:
        return f"{ins[0].mnemonic} {ins[0].op_str}".strip()
    return f".word 0x{struct.unpack('<I', w)[0]:08x}"

# Map patch_adreno650 offsets
patch_byte_map = {}
for p in patch_adreno650.PATCHES:
    for k in range(p['file_off'], p['file_off'] + len(p['new'])):
        patch_byte_map[k] = p['name']

# 1. Check 4-byte aligned word diffs in .text and PAGE
print("=== CODE SECTIONS (.text, PAGE, INIT, DxKmdAto) UNLISTED WORD DIFFS ===")
for sec in pe_s.sections:
    sname = sec.Name.rstrip(b'\x00').decode('latin1', errors='replace')
    if sname not in ('.text', 'PAGE', 'INIT', 'DxKmdAto'):
        continue
    base_off = sec.PointerToRawData
    size = sec.SizeOfRawData
    base_rva = sec.VirtualAddress
    words = []
    for rel in range(0, size, 4):
        off = base_off + rel
        if off + 4 > min(len(ds), len(dp)):
            break
        if ds[off:off+4] != dp[off:off+4]:
            # Check if all differing bytes are covered by patch_adreno650
            uncovered = [k for k in range(off, off+4) if ds[k] != dp[k] and k not in patch_byte_map]
            if uncovered:
                rva = base_rva + rel
                words.append((off, rva))
    print(f"\n[{sname}] unlisted differing 32-bit words: {len(words)}")
    for off, rva in words:
        s_str = disasm_word(ds, off, rva)
        p_str = disasm_word(dp, off, rva)
        print(f"  RVA 0x{rva:06x} (off 0x{off:06x}): {ds[off:off+4].hex()} -> {dp[off:off+4].hex()} | {s_str:32s} -> {p_str}")

# 2. Check .rdata and .data coalesced regions (gap <= 128 bytes)
for sec in pe_s.sections:
    sname = sec.Name.rstrip(b'\x00').decode('latin1', errors='replace')
    if sname not in ('.rdata', '.data', 'PAGEDATA', '.rsrc', '.reloc'):
        continue
    base_off = sec.PointerToRawData
    size = sec.SizeOfRawData
    base_rva = sec.VirtualAddress
    regions = []
    i = base_off
    end = min(base_off + size, len(ds), len(dp))
    while i < end:
        if ds[i] != dp[i]:
            if regions and i - regions[-1][1] <= 128:
                regions[-1][1] = i + 1
            else:
                regions.append([i, i + 1])
        i += 1
    print(f"\n[{sname}] coalesced diff regions (gap<=128B): {len(regions)}")
    for s, e in regions:
        rva_s = base_rva + (s - base_off)
        rva_e = base_rva + (e - base_off)
        diff_b = sum(1 for k in range(s, e) if ds[k] != dp[k])
        uncov_b = sum(1 for k in range(s, e) if ds[k] != dp[k] and k not in patch_byte_map)
        note = ""
        if e - s <= 16:
            note = f" stock={ds[s:e].hex()} p2j={dp[s:e].hex()}"
        print(f"  RVA 0x{rva_s:06x}..0x{rva_e:06x} (off 0x{s:06x}..0x{e:06x}, span={e-s:5d}B, diff={diff_b:5d}B, uncov={uncov_b:5d}B){note}")
