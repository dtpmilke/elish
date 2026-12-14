import pefile
import struct
import hashlib
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

P2J = Path(r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys")
pe = pefile.PE(str(P2J))
dp = P2J.read_bytes()
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

# 1. Decode SQE from P2J RVA 0x19e580 (header 0x016dd093, then word 1 = 0x01001e63 -> jt=0x1e63)
off_sqe = pe.get_offset_from_rva(0x19e580)
# Wait: compare with a650_sqe.fw!
sqe_ref = Path(r"c:\elish-pc\work\dev\d6-gpu\a650_sqe.fw")
if sqe_ref.exists():
    b_ref = sqe_ref.read_bytes()
    print("a650_sqe.fw first 20 bytes:", b_ref[:20].hex())
print("P2J 0x19e580 first 20 bytes:", dp[off_sqe:off_sqe+20].hex())

# In P2J, word 0 = 0x016dd093, word 1 = 0x01001e63 (jt=0x1e63)
# Total words after word 0 = 0x1e63 + 128 = 0x1ee3 words = 31628 bytes; + 4 = 31632 bytes!
jt = struct.unpack('<I', dp[off_sqe+4:off_sqe+8])[0] & 0xffff
w = struct.unpack(f'<{jt+128}I', dp[off_sqe+4:off_sqe+4+(jt+128)*4])
print(f"jt=0x{jt:x}, len(w)={len(w)}, all_jt_valid={all(0<=v<jt for v in w[jt:jt+128])}")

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

op_names = {
    0x10: 'CP_NOP', 0x13: 'CP_WAIT_FOR_ME', 0x26: 'CP_WAIT_FOR_IDLE',
    0x3c: 'CP_WAIT_REG_MEM', 0x3d: 'CP_REG_TO_MEM', 0x3e: 'CP_MEM_WRITE',
    0x3f: 'CP_INDIRECT_BUFFER_PFE', 0x43: 'CP_SET_DRAW_STATE',
    0x46: 'CP_EVENT_WRITE', 0x53: 'CP_SMMU_TABLE_UPDATE',
    0x55: 'CP_WAIT_MEM_WRITES/55?', 0x5f: 'CP_SET_PREEMPT_MODE/5F?',
    0x70: 'CP_INDIRECT_BUFFER_PFD?'
}
print("\n=== Relevant SQE Opcode Dispatch PCs ===")
for op in sorted(op_names):
    pc = w[jt + op]
    print(f"  op 0x{op:02x} ({op_names[op]:28s}) -> PC 0x{pc:04x}")

for label, start, length in [
    ("0x46 CP_EVENT_WRITE", w[jt+0x46], 0x38),
    ("0x43 CP_SET_DRAW_STATE", w[jt+0x43], 0x30),
    ("0x5f", w[jt+0x5f], 0x18),
    ("0x55", w[jt+0x55], 0x20),
    ("0x3e CP_MEM_WRITE", w[jt+0x3e], 0x18),
    ("0x3d CP_REG_TO_MEM", w[jt+0x3d], 0x28),
    ("0x3f CP_INDIRECT_BUFFER_PFE", w[jt+0x3f], 0x38),
    ("Helper 0x09f1 (event emitter)", 0x09f1, 0x06),
    ("Helper 0x0280..0x02b5 (event_start/end)", 0x0280, 0x35),
]:
    print(f"\n--- {label} (PC 0x{start:04x}) ---")
    for pc in range(start, min(start + length, jt)):
        print(" ", dec(pc))

# 2. Disassemble 0x2af100..0x2af210 and check 0x195bf0..0x195e00
off = pe.get_offset_from_rva(0x2af100)
print("\n=== 0x2af100..0x2af210 ===")
for pos in range(0, 0x110, 4):
    w_arm = dp[off+pos:off+pos+4]
    ins = list(md.disasm(w_arm, 0x2af100 + pos))
    if ins:
        i = ins[0]
        print(f"  0x{i.address:06x}: {w_arm.hex():8s}  {i.mnemonic:8s} {i.op_str}")

# Check 0x2aeb00..0x2aeb80 or 0x195bf0..0x195e00 (vtables?)
print("\n=== 0x195bf0..0x195df0 pointers ===")
off_v = pe.get_offset_from_rva(0x195bf0)
for pos in range(0, 0x200, 8):
    val = struct.unpack('<Q', dp[off_v+pos:off_v+pos+8])[0]
    if val >= pe.OPTIONAL_HEADER.ImageBase and val < pe.OPTIONAL_HEADER.ImageBase + 0x360000:
        print(f"  0x{0x195bf0+pos:06x}: ptr 0x{val - pe.OPTIONAL_HEADER.ImageBase:06x}")
    else:
        print(f"  0x{0x195bf0+pos:06x}: 0x{val:016x}")
