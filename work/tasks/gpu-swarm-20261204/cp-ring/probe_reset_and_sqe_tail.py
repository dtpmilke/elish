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
        w_arm = dp[off+pos:off+pos+4]
        ins = list(md.disasm(w_arm, rva_start + pos))
        if ins:
            i = ins[0]
            print(f"  0x{i.address:06x}: {w_arm.hex():8s}  {i.mnemonic:8s} {i.op_str}")
        else:
            print(f"  0x{rva_start+pos:06x}: {w_arm.hex():8s}  .word 0x{struct.unpack('<I', w_arm)[0]:08x}")

# Check 0x00c400..0x00c4a0, 0x00cbd0..0x00cc80, 0x0067b0..0x006820, and 0x00d300..0x00d520
disasm(0x00c400, 0x00c4a0, "STR +0x300 at 0x00c428")
disasm(0x00cbd0, 0x00cc80, "STR +0x300 at 0x00cbf8")
disasm(0x0067b0, 0x006850, "vtable +0x1a8 = 0x0067b0")
disasm(0x00d300, 0x00d480, "STR +0x1a8 at 0x00d314")

# Also decode SQE 0x0156..0x0190 and 0x0440..0x0490 and 0x09c0..0x09f0
off_sqe = pe.get_offset_from_rva(0x19e580)
w = struct.unpack(f'<{0x1e63+128}I', dp[off_sqe:off_sqe+(0x1e63+128)*4])
names = ['nop','add','addhi','sub','subhi','and','or','xor','not','shl','ushr','ishr','rot','mul8','min','max','cmp','movi']
def dec(pc):
    z = w[pc]; op = z >> 26; rep = op & 1 if op < 0x30 else 0; op = op >> 1 if op < 0x30 else op
    d = (z >> 16) & 31; s = (z >> 21) & 31; imm = z & 65535
    if op <= 0x11:
        text = f'{names[op]} ${d:02x}, ' + (f'0x{imm:04x}<<{s}' if op == 0x11 else f'${s:02x}, 0x{imm:04x}')
    elif op == 0x13:
        al = z & 31; dst = (z >> 11) & 31; s2 = (z >> 16) & 31; s1 = (z >> 21) & 31
        text = f'ALU.{names[al] if al < len(names) else hex(al)} ${dst:02x}, ${s1:02x}, ${s2:02x} xmov{(z>>9)&3}'
    elif op in [0x14, 0x15, 0x16, 0x17]:
        text = f'{ {0x14:"store",0x15:"cwrite",0x16:"load",0x17:"cread"}[op]} ${d:02x}, [${s:02x}+0x{z&4095:03x}], flags{(z>>12)&15:x}'
    elif op in [0x30, 0x31, 0x32, 0x33]:
        rel = imm if imm < 32768 else imm - 65536
        text = f'BR.{op:02x} ${s:02x}, {d:#x}, ->{pc+rel:04x}'
    elif op == 0x35: text = f'call {imm:04x}'
    elif op == 0x34: text = 'ret'
    elif op == 0x36: text = 'waitin'
    else: text = f'OP_{op:02x}'
    return f'{pc:04x} {z:08x} ' + ('(rep) ' if rep else '') + text

for label, start, end in [
    ("SQE 0x0156..0x0190 (EVENT_WRITE tail)", 0x0156, 0x0190),
    ("SQE 0x044e..0x0490 (CP_5F)", 0x044e, 0x0490),
    ("SQE 0x09c0..0x09f0 (helpers)", 0x09c0, 0x09f0),
]:
    print(f"\n--- {label} ---")
    for pc in range(start, end):
        print(" ", dec(pc))
