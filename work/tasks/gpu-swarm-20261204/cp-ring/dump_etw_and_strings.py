import pefile
import struct
import uuid
from pathlib import Path

P2J = Path(r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys")
pe = pefile.PE(str(P2J))
dp = P2J.read_bytes()

print("=== ETW Provider GUIDs passed to McGenEventRegister ===")
for rva, name in [(0x1968e0, "Caller1 0x08b154"), (0x195a10, "Caller2 0x291e78"), (0x194ac8, "Caller3 0x29a598")]:
    off = pe.get_offset_from_rva(rva)
    g = uuid.UUID(bytes_le=dp[off:off+16])
    print(f"  0x{rva:06x} ({name}): {{{g}}}  raw={dp[off:off+16].hex()}")

# Check callers of 0x02f690 (EtwRegister wrapper 2)
print("\n=== Callers of 0x02f690 ===")
for sec in pe.sections:
    sname = sec.Name.rstrip(b'\x00').decode('latin1', errors='replace')
    if sname not in ('.text', 'PAGE', 'INIT'): continue
    base = sec.PointerToRawData
    rva0 = sec.VirtualAddress
    for rel in range(0, sec.SizeOfRawData, 4):
        ins = struct.unpack('<I', dp[base+rel:base+rel+4])[0]
        if (ins & 0xfc000000) in (0x94000000, 0x14000000):
            imm26 = ins & 0x3ffffff
            if imm26 & (1 << 25): imm26 -= (1 << 26)
            pc = rva0 + rel
            if pc + (imm26 << 2) == 0x02f690:
                print(f"  0x{pc:06x} ({sname})")

# Check references to 0x1402b7210 in data sections and ADR in code
pat = struct.pack('<Q', pe.OPTIONAL_HEADER.ImageBase + 0x2b7210)
idx = 0
while True:
    idx = dp.find(pat, idx)
    if idx == -1: break
    print(f"\n8-byte ptr to 0x2b7210 at off=0x{idx:06x} rva=0x{pe.get_rva_from_offset(idx):06x}")
    idx += 8

# Check strings around 0x138700..0x138f00
off_s = pe.get_offset_from_rva(0x138700)
chunk = dp[off_s:off_s+0x800]
print("\n=== Strings 0x138700..0x138f00 ===")
pos = 0
while pos < len(chunk):
    if 32 <= chunk[pos] < 127:
        end = chunk.find(b'\x00', pos)
        if end != -1 and end - pos >= 4:
            s = chunk[pos:end].decode('ascii', errors='replace')
            print(f"  0x{0x138700+pos:06x}: {s}")
            pos = end + 1
            continue
    pos += 1

# Also check WPP GUIDs (look for 16-byte GUID patterns or references from 0x292f00..0x293200 / 0x294c00..0x295000)
# Search for ADRP+ADD near 0x292f00..0x293200 or 0x294c00..0x295000 or 0x02f690 callers
print("\n=== References to 0x1c6cb0 (WPP_GLOBAL_Control) ===")
off_wpp = pe.get_offset_from_rva(0x1c6cb0) if 0x1c6cb0 < 0x1c6000 + 0x28800 else None
print("  0x1c6cb0 in file?", off_wpp is not None)
# Check all 8-byte pointers in .rdata/.data pointing to 0x1c6cb0..0x1c6e00
for target in range(0x1c6ca0, 0x1c6d40, 8):
    p = struct.pack('<Q', pe.OPTIONAL_HEADER.ImageBase + target)
    i = dp.find(p)
    if i != -1:
        print(f"  ptr to 0x{target:06x} at rva=0x{pe.get_rva_from_offset(i):06x}")
