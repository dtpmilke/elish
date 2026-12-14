import pefile
import struct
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

def find_callers(target_rva, label):
    print(f"\n=== B/BL callers of 0x{target_rva:06x} ({label}) ===")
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
                if pc + (imm26 << 2) == target_rva:
                    print(f"  0x{pc:06x} ({sname})")

find_callers(0x2aebe0, "Engine/Node constructor 0x2aebe0")
find_callers(0x01df98, "get_ctx_switch_dwords 0x01df98")
find_callers(0x01dfb8, "p1w_ctx_switch 0x01dfb8")

disasm(0x296120, 0x296200, "STR +0x300 at 0x296178")
disasm(0x29a7f0, 0x29a8c0, "STR +0x300 at 0x29a844")
disasm(0x2c1570, 0x2c1660, "STR +0x300 at 0x2c15d0 (note 0x2c13a0..0x2c14f8 diff!)")

# Check literals 0x1ccf8..0x1cd0c and 0x01c978..0x01cd0c
disasm(0x01c978, 0x01cd10, "After p1w ctx switch (0x01c978..0x01cd10)")
disasm(0x01def8, 0x01df54, "0x01def8 (before p1w)")
disasm(0x01e098, 0x01e260, "0x01e098 (FlushTLBOnEverySubmit?)")
