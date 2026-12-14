import pefile
import struct
from pathlib import Path
import sys

sys.path.insert(0, r"c:\elish-pc\release\display")
import patch_adreno650

STOCK = Path(r"c:\elish-pc\data\xe\elish-windows\blobs\drivers-ref\gpu\qcdxkm8250.sys")
P2J = Path(r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys")

pe_s = pefile.PE(str(STOCK), fast_load=True)
pe_p = pefile.PE(str(P2J), fast_load=True)
ds = STOCK.read_bytes()
dp = P2J.read_bytes()

# Map patch_adreno650 bytes
p2j_patch_offs = set()
for p in patch_adreno650.PATCHES:
    off = p['file_off']
    ln = len(p['new'])
    for k in range(off, off+ln):
        p2j_patch_offs.add((k, p['name']))
patch_byte_map = {k: name for k, name in p2j_patch_offs}

# Group diffs by section
n = min(len(ds), len(dp))
# Align to 4-byte words for code sections, or contiguous runs
runs = []
i = 0
while i < n:
    if ds[i] != dp[i]:
        s = i
        while i < n and ds[i] != dp[i]:
            i += 1
        runs.append((s, i))
    else:
        i += 1

by_sec = {}
for s, e in runs:
    rva = pe_s.get_rva_from_offset(s)
    sec = pe_s.get_section_by_rva(rva)
    sname = sec.Name.rstrip(b'\x00').decode('latin1', errors='replace') if sec else "HDR"
    by_sec.setdefault(sname, []).append((s, e, rva))

print("=== Diff summary by section ===")
for sname, items in by_sec.items():
    tot = sum(e-s for s,e,_ in items)
    print(f"  {sname:8s}: {len(items):5d} runs, {tot:6d} bytes (first off=0x{items[0][0]:06x}, last off=0x{items[-1][1]:06x})")

# For non-.data or small sections, print all runs; for .data, coalesce gaps <= 16 bytes
print("\n=== Detailed runs (excluding .data blobs > 256B, showing summary for .data) ===")
non_patch_runs = []
for sname, items in by_sec.items():
    if sname == ".data":
        # coalesce runs within 64 bytes
        coalesced = []
        for s, e, rva in items:
            if coalesced and s - coalesced[-1][1] <= 64:
                coalesced[-1] = (coalesced[-1][0], e, coalesced[-1][2])
            else:
                coalesced.append((s, e, rva))
        print(f"\n[.data coalesced (gap<=64B): {len(coalesced)} regions]")
        for s, e, rva in coalesced:
            diff_cnt = sum(1 for k in range(s, e) if ds[k] != dp[k])
            print(f"  off=0x{s:06x}..0x{e:06x} (span={e-s:5d}B, diff={diff_cnt:5d}B) rva=0x{rva:06x}..0x{rva+(e-s):06x}")
    else:
        print(f"\n[{sname}: {len(items)} runs]")
        for s, e, rva in items:
            matched = set(patch_byte_map.get(k) for k in range(s, e) if k in patch_byte_map)
            tag = ",".join(sorted(matched)) if matched else "UNLISTED"
            if tag == "UNLISTED":
                non_patch_runs.append((sname, s, e, rva))
            print(f"  off=0x{s:06x}..0x{e:06x} ({e-s:3d}B) rva=0x{rva:06x} [{tag}] stock={ds[s:e].hex()[:40]} p2j={dp[s:e].hex()[:40]}")

print(f"\nNon-patch_adreno650 runs outside .data: {len(non_patch_runs)}")
