import pefile
import struct
import sys
from pathlib import Path

STOCK = Path(r"c:\elish-pc\data\xe\elish-windows\blobs\drivers-ref\gpu\qcdxkm8250.sys")
P2J = Path(r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys")

def pe_info(path, label):
    pe = pefile.PE(str(path), fast_load=True)
    print(f"=== {label}: {path} (size={path.stat().st_size}) ===")
    print(f"ImageBase=0x{pe.OPTIONAL_HEADER.ImageBase:x} EntryPoint=0x{pe.OPTIONAL_HEADER.AddressOfEntryPoint:x} CheckSum=0x{pe.OPTIONAL_HEADER.CheckSum:x}")
    for s in pe.sections:
        name = s.Name.rstrip(b'\x00').decode('latin1', errors='replace')
        print(f"  sec {name:8s}: VA=0x{s.VirtualAddress:06x} VSize=0x{s.Misc_VirtualSize:06x} Raw=0x{s.PointerToRawData:06x} RSize=0x{s.SizeOfRawData:06x} Chars=0x{s.Characteristics:08x}")
    return pe

pe_s = pe_info(STOCK, "STOCK")
pe_p = pe_info(P2J, "P2J")

ds = STOCK.read_bytes()
dp = P2J.read_bytes()
print(f"Lengths equal? {len(ds) == len(dp)} ({len(ds)} vs {len(dp)})")

diffs = []
i = 0
n = min(len(ds), len(dp))
while i < n:
    if ds[i] != dp[i]:
        start = i
        while i < n and ds[i] != dp[i]:
            i += 1
        diffs.append((start, i))
    else:
        i += 1

print(f"Total differing bytes: {sum(e-s for s,e in diffs)}, contiguous diff ranges: {len(diffs)}")
for idx, (s, e) in enumerate(diffs[:30]):
    rva = pe_s.get_rva_from_offset(s)
    sec = pe_s.get_section_by_rva(rva)
    sec_name = sec.Name.rstrip(b'\x00').decode('latin1', errors='replace') if sec else "?"
    print(f"  [{idx:3d}] off=0x{s:06x}..0x{e:06x} ({e-s:3d}B) rva=0x{rva:06x} ({sec_name:8s}) stock={ds[s:e].hex()[:32]} p2j={dp[s:e].hex()[:32]}")
