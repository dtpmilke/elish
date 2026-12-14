import pefile
import struct
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

P2J = Path(r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys")
pe = pefile.PE(str(P2J))
dp = P2J.read_bytes()
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

# 1. Search for 0x318 immediate (MOV xK, #0x318 -> 0xd2806300..0xd280631f)
print("=== MOV xK, #0x318 ===")
for sec in pe.sections:
    sname = sec.Name.rstrip(b'\x00').decode('latin1', errors='replace')
    if sname not in ('.text', 'PAGE', 'INIT'): continue
    base = sec.PointerToRawData
    rva0 = sec.VirtualAddress
    for rel in range(0, sec.SizeOfRawData, 4):
        ins = struct.unpack('<I', dp[base+rel:base+rel+4])[0]
        if (ins & 0xffffffe0) in (0xd2806300, 0x52806300):
            print(f"  0x{rva0+rel:06x} ({sname})")

# 2. Search for STR xM, [xN, #0xf10] (0xf9078800 mask 0xffc00000 -> imm12 = 0xf10>>3 = 0x1e2)
print("\n=== STR/LDR +0xf10 ===")
for sec in pe.sections:
    sname = sec.Name.rstrip(b'\x00').decode('latin1', errors='replace')
    if sname not in ('.text', 'PAGE', 'INIT'): continue
    base = sec.PointerToRawData
    rva0 = sec.VirtualAddress
    for rel in range(0, sec.SizeOfRawData, 4):
        ins = struct.unpack('<I', dp[base+rel:base+rel+4])[0]
        if (ins & 0xffc00000) == 0xf9000000:
            imm12 = ((ins >> 10) & 0xfff) << 3
            if imm12 == 0xf10:
                print(f"  0x{rva0+rel:06x} ({sname}): STR +0xf10")

# 3. Search for ALL vtable-like pointer arrays in .rdata with >= 10 entries (maybe vtables are separated by RTTI/0s!)
print("\n=== Vtables in .rdata with +0x78 == 0x018270 or +0x20 == 0x017ec0 or len>=20 ===")
sec_rdata = [s for s in pe.sections if s.Name.startswith(b'.rdata')][0]
rb = sec_rdata.PointerToRawData
rr = sec_rdata.VirtualAddress
rs = sec_rdata.SizeOfRawData
ib = pe.OPTIONAL_HEADER.ImageBase
pos = 0
while pos < rs - 8:
    cnt = 0
    while pos + cnt*8 + 8 <= rs:
        val = struct.unpack('<Q', dp[rb+pos+cnt*8:rb+pos+cnt*8+8])[0]
        r = val - ib
        if (0x2000 <= r < 0x149e00) or (0x25e000 <= r < 0x355800):
            cnt += 1
        else:
            break
    if cnt >= 40: # >= 0x140 bytes, check if +0x1a8 exists
        v_rva = rr + pos
        p0 = struct.unpack('<Q', dp[rb+pos:rb+pos+8])[0] - ib
        p78 = struct.unpack('<Q', dp[rb+pos+0x78:rb+pos+0x80])[0] - ib if cnt*8 > 0x78 else 0
        p1a8 = struct.unpack('<Q', dp[rb+pos+0x1a8:rb+pos+0x1b0])[0] - ib if cnt*8 > 0x1a8 else 0
        print(f"  0x{v_rva:06x} ({cnt} entries): +0x0=0x{p0:06x}, +0x78=0x{p78:06x}, +0x1a8=0x{p1a8:06x}")
    pos += max(1, cnt) * 8

# 4. Also check 0x01a910 (ring kick / WPTR write) and 0x01aa68 (ring alloc)
def disasm(rva_start, rva_end, label):
    off = pe.get_offset_from_rva(rva_start)
    size = rva_end - rva_start
    print(f"\n=== {label} (0x{rva_start:06x}..0x{rva_end:06x}) ===")
    for pos in range(0, size, 4):
        w_arm = dp[off+pos:off+pos+4]
        ins = list(md.disasm(w_arm, rva_start + pos))
        if ins:
            i = ins[0]
            print(f"  0x{i.address:06x}: {w_arm.hex():8s}  {i.mnemonic:8s} {i.op_str}")

disasm(0x01a910, 0x01aa68, "Ring kick / WPTR submit (0x01a910..0x01aa68)")
