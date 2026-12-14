import pefile
import struct
import hashlib
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

P2J = Path(r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys")
STOCK = Path(r"c:\elish-pc\data\xe\elish-windows\blobs\drivers-ref\gpu\qcdxkm8250.sys")
pe = pefile.PE(str(P2J))
dp = P2J.read_bytes()
ds = STOCK.read_bytes()
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

# 1. Check embedded SQE firmware at RVA 0x19e580
off_sqe = pe.get_offset_from_rva(0x19e580)
# First check size or header around 0x19e580..0x1a0ca0
# Remember a650_sqe.fw has 4-byte header (016dd093?) followed by instructions + 128-entry jump table
hdr_p2j = struct.unpack('<I', dp[off_sqe:off_sqe+4])[0]
hdr_stk = struct.unpack('<I', ds[off_sqe:off_sqe+4])[0]
print(f"SQE header at 0x19e580: P2J=0x{hdr_p2j:08x}, STOCK=0x{hdr_stk:08x}")

# Let's check against work/dev/d6-gpu/a650_sqe.fw if it exists, or decode directly from P2J
sqe_ref = Path(r"c:\elish-pc\work\dev\d6-gpu\a650_sqe.fw")
if sqe_ref.exists():
    b_ref = sqe_ref.read_bytes()
    print(f"a650_sqe.fw len={len(b_ref)}, sha256={hashlib.sha256(b_ref).hexdigest()}")
    b_p2j = dp[off_sqe:off_sqe+len(b_ref)]
    print(f"P2J matches a650_sqe.fw exactly? {b_p2j == b_ref}")
else:
    print("a650_sqe.fw ref not found, scanning P2J...")

# Decode AFUC from P2J (using 0x19e580, length up to 0x25e0? Let's find jt)
# Try finding jt from word[1] & 0xffff (with 4-byte offset)
w0 = struct.unpack('<10I', dp[off_sqe:off_sqe+40])
jt = w0[2] & 0xffff # word[1] after 4-byte header
print(f"w0[0..4]={[hex(x) for x in w0[:5]]}, jt={hex(jt)}")
total_bytes = 4 + (jt + 128) * 4
b = dp[off_sqe:off_sqe+total_bytes]
print(f"Embedded SQE blob total_bytes={total_bytes}, sha256={hashlib.sha256(b).hexdigest()}")
w = struct.unpack(f'<{len(b)//4 - 1}I', b[4:])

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

# Print dispatch targets for relevant opcodes
op_names = {
    0x10: 'CP_NOP', 0x13: 'CP_WAIT_FOR_ME', 0x26: 'CP_WAIT_FOR_IDLE',
    0x3c: 'CP_WAIT_REG_MEM', 0x3d: 'CP_REG_TO_MEM', 0x3e: 'CP_MEM_WRITE',
    0x3f: 'CP_INDIRECT_BUFFER_PFE', 0x43: 'CP_SET_DRAW_STATE',
    0x46: 'CP_EVENT_WRITE', 0x53: 'CP_SMMU_TABLE_UPDATE',
    0x55: 'CP_MEM_TO_MEM/WAIT_MEM_WRITES?', 0x5f: 'CP_PREEMPT_ENABLE_LOCAL?',
    0x70: 'CP_INDIRECT_BUFFER_PFD?'
}
print("\n=== Relevant SQE Opcode Dispatch PCs ===")
for op in sorted(op_names):
    pc = w[jt + op]
    print(f"  op 0x{op:02x} ({op_names[op]:30s}) -> PC 0x{pc:04x}")

# Disassemble handlers for 0x46 (EVENT_WRITE), 0x43 (SET_DRAW_STATE), 0x5f, 0x55, 0x3d, 0x3e, 0x3f, plus helper 0x09f1 and 0x0283..0x02b0
for label, start, length in [
    ("0x46 CP_EVENT_WRITE", w[jt+0x46], 0x40),
    ("0x43 CP_SET_DRAW_STATE", w[jt+0x43], 0x40),
    ("0x5f", w[jt+0x5f], 0x20),
    ("0x55", w[jt+0x55], 0x30),
    ("0x3e CP_MEM_WRITE", w[jt+0x3e], 0x20),
    ("0x3d", w[jt+0x3d], 0x30),
    ("0x3f CP_INDIRECT_BUFFER_PFE", w[jt+0x3f], 0x30),
    ("0x10", w[jt+0x10], 0x20),
    ("Helper 0x09f1 (event emitter)", 0x09f1, 0x0a),
    ("Helper 0x0280..0x0315 (event_start/end)", 0x0280, 0x35),
]:
    print(f"\n--- {label} (PC 0x{start:04x}) ---")
    for pc in range(start, min(start + length, jt)):
        print(" ", dec(pc))

# Also check 0x265a80..0x265b60 (STR +0x300 at 0x265ae4) and 0x2aef40..0x2af200
def disasm_arm(rva_start, rva_end, label):
    off = pe.get_offset_from_rva(rva_start)
    size = rva_end - rva_start
    print(f"\n=== {label} (0x{rva_start:06x}..0x{rva_end:06x}) ===")
    for pos in range(0, size, 4):
        w_arm = dp[off+pos:off+pos+4]
        ins = list(md.disasm(w_arm, rva_start + pos))
        if ins:
            i = ins[0]
            print(f"  0x{i.address:06x}: {w_arm.hex():8s}  {i.mnemonic:8s} {i.op_str}")

disasm_arm(0x265a80, 0x265b60, "STR +0x300 at 0x265ae4")
disasm_arm(0x2aef40, 0x2af100, "0x2aebe0 middle (0x2aef40..0x2af100)")
