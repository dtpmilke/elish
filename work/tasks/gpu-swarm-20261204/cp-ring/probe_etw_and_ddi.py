import pefile
import struct
import uuid
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

P2J = Path(r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys")
pe = pefile.PE(str(P2J))
dp = P2J.read_bytes()
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def disasm(rva_start, rva_end, label):
    off = pe.get_offset_from_rva(rva_start)
    size = rva_end - rva_start
    print(f"\n=== {label} (0x{rva_start:06x}..0x{rva_end:06x}) ===")
    for pos in range(0, size, 4):
        w = dp[off+pos:off+pos+4]
        ins = list(md.disasm(w, rva_start + pos))
        if ins:
            i = ins[0]
            print(f"  0x{i.address:06x}: {w.hex():8s}  {i.mnemonic:8s} {i.op_str}")
        else:
            print(f"  0x{rva_start+pos:06x}: {w.hex():8s}  .word 0x{struct.unpack('<I', w)[0]:08x}")

# ETW McGenEventRegister callers
disasm(0x08b100, 0x08b180, "McGenEventRegister caller 1 (0x08b154)")
disasm(0x291e30, 0x291ec0, "McGenEventRegister caller 2 (0x291e78)")
disasm(0x29a550, 0x29a5d0, "McGenEventRegister caller 3 (0x29a598)")
disasm(0x02f690, 0x02f740, "EtwRegister direct site 2 (0x02f6a8)")
disasm(0x293060, 0x293190, "WPP registration (0x293060..0x293190)")

# Check ADRP+ADD to 0x2b7210
def find_adrp_add(target_rva, label):
    print(f"\n=== ADRP+ADD to 0x{target_rva:06x} ({label}) ===")
    page_target = target_rva & ~0xfff
    for sec in pe.sections:
        sname = sec.Name.rstrip(b'\x00').decode('latin1', errors='replace')
        if sname not in ('.text', 'PAGE', 'INIT'):
            continue
        base = sec.PointerToRawData
        rva0 = sec.VirtualAddress
        for rel in range(0, sec.SizeOfRawData - 4, 4):
            ins1 = struct.unpack('<I', dp[base+rel:base+rel+4])[0]
            if (ins1 & 0x9f000000) == 0x90000000:
                pc = rva0 + rel
                rd = ins1 & 0x1f
                immlo = (ins1 >> 29) & 3
                immhi = (ins1 >> 5) & 0x7ffff
                imm = (immhi << 2) | immlo
                if imm & (1 << 20): imm -= (1 << 21)
                page = (pc & ~0xfff) + (imm << 12)
                if page == page_target:
                    ins2 = struct.unpack('<I', dp[base+rel+4:base+rel+8])[0]
                    if (ins2 & 0xffc00000) == 0x91000000 and ((ins2 >> 5) & 0x1f) == rd:
                        imm12 = (ins2 >> 10) & 0xfff
                        if page + imm12 == target_rva:
                            print(f"  RVA 0x{pc:06x} ({sname})")

find_adrp_add(0x2b7210, "DdiTableSetup")
find_adrp_add(0x2b73c0, "0x2b73c0")

# Also find all references to 0x14001cd10 or search for ResetEngine string in binary
for needle in [b'DxgkDdiResetEngine', b'ResetEngine', b'PreemptCommand', b'ResetFromTimeout', b'RestartFromTimeout', b'SubmitCommand']:
    idx = 0
    hits = []
    while True:
        idx = dp.find(needle, idx)
        if idx == -1: break
        hits.append(f"0x{pe.get_rva_from_offset(idx):06x}")
        idx += 1
        if len(hits) >= 10: break
    print(f"String {needle.decode()}: {hits}")
