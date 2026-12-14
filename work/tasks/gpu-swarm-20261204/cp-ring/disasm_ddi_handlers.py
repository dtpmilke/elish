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

# Inspect all the WDDM 1.2/2.0 DDI functions registered in 0x013d00..0x013db8:
# [sp+0x3f8]=0x2a0810, [sp+0x400]=0x2a0910, [sp+0x408]=0x28f450, [sp+0x410]=0x28ed40, [sp+0x418]=0x28f180
# [sp+0x420]=0x28f1e0, [sp+0x428]=0x28f240, [sp+0x430]=0x28e820, [sp+0x438]=0x28e9f0, [sp+0x440]=0x28ed10
# [sp+0x448]=0x28ebb0, [sp+0x450]=0x28ece0, [sp+0x460]=0x2a0a10, [sp+0x468]=0x2a0a10
# [sp+0x4a0]=0x2a14d0, [sp+0x4e8]=0x28f340, [sp+0x4f0]=0x284050, [sp+0x508]=0x2a0a20, [sp+0x518]=0x2a0d90
# Wait: [sp+0x50] is base of DRIVER_INITIALIZATION_DATA, so struct offset = sp_off - 0x50!

# Also check [sp+0x118..0x178] -> struct offsets 0xc8..0x128:
# [sp+0x118]=0x2978d0, [sp+0x120]=0x0150e0, [sp+0x128]=0x0153e0, [sp+0x130]=0x27b610, [sp+0x138]=0x294d80
# [sp+0x140]=0x297b20, [sp+0x148]=0x297d30, [sp+0x150]=0x297dd0, [sp+0x158]=0x294d80
# [sp+0x160]=0x298190, [sp+0x168]=0x0154d0, [sp+0x170]=0x298480

disasm(0x0150e0, 0x0155c0, "DxgkDdiSubmitCommand / PreemptCommand? (0x0150e0..0x0155c0)")
disasm(0x297b20, 0x297dd0, "0x297b20 & 0x297d30 (DxgkDdiQueryCurrentFence / ResetFromTimeout?)")
disasm(0x298190, 0x298520, "0x298190 (DxgkDdiRestartFromTimeout?) & 0x298480")
disasm(0x2a0810, 0x2a0f20, "0x2a0810..0x2a0f20 (ResetEngine / CancelCommand / etc.)")
