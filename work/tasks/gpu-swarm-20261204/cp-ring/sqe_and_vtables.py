import pefile
import struct
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

P2J = Path(r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys")
pe = pefile.PE(str(P2J))
dp = P2J.read_bytes()
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

# 1. Fix SQE offset: word 0 at 0x19e580 is header (0x016dd093), word 1 is 0x01001e63 -> w starts at off_sqe + 4, EXCEPT in a650_sqe.fw there was an extra 0x00000000 before 0x016dd093!
# So in P2J, w[0] = 0x01001e63, wait: in decode_sqe093_bounded.py jt=w[1]&0xffff because a650_sqe.fw had [0]=0, [4]=hdr, [8]=0x01001e63!
# No wait: if a650_sqe.fw had 00000000 93d06d01 631e0001..., then b[4:] had w[0]=0x016dd093, w[1]=0x01001e63!
# In P2J, dp[off_sqe:] starts with 93d06d01 631e0001..., so dp[off_sqe:] HAS w[0]=0x016dd093, w[1]=0x01001e63, w[2]=0x88020001!
# Wait: why did our previous script say jt=0x1e63, len(w)=7907, all_jt_valid=True, yet op 0x26 -> 0x00a8?!
# Let's check w[0..10] and w[jt:jt+128] in P2J!
off_sqe = pe.get_offset_from_rva(0x19e580)
w_test = struct.unpack('<10I', dp[off_sqe:off_sqe+40])
print("P2J 0x19e580 words:", [hex(x) for x in w_test])
# Compare with a650_sqe.fw
sqe_ref = Path(r"c:\elish-pc\work\dev\d6-gpu\a650_sqe.fw").read_bytes()
print("Matches a650_sqe.fw[4:]?", dp[off_sqe:off_sqe+len(sqe_ref)-4] == sqe_ref[4:])
#Aha! Look! w_test[0]=0x016dd093, w_test[1]=0x01001e63, w_test[2]=0x88020001!
# In our previous script, w = dp[off_sqe+4 : ...], so w[0] was 0x01001e63!
# And in decode_sqe093_bounded.py, b[4:] started at 0x016dd093, so w[0]=0x016dd093 and w[1]=0x01001e63 and w[2]=0x88020001 (PC=0 is w[0]? No, w[jt+i]!)
# So w MUST start at off_sqe (so w[0]=0x016dd093, w[1]=0x01001e63, ..., w[jt] is at word index jt = 0x1e63 from off_sqe)!
w = struct.unpack(f'<{0x1e63+128}I', dp[off_sqe:off_sqe+(0x1e63+128)*4])
jt = 0x1e63
print(f"With w starting at off_sqe: w[jt+0x26]=0x{w[jt+0x26]:04x}, w[jt+0x53]=0x{w[jt+0x53]:04x}")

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
    0x55: 'CP_55', 0x5f: 'CP_5F', 0x70: 'CP_INDIRECT_BUFFER_PFD'
}
print("\n=== Correct SQE Opcode Dispatch PCs ===")
for op in sorted(op_names):
    print(f"  op 0x{op:02x} ({op_names[op]:24s}) -> PC 0x{w[jt+op]:04x}")

for label, start, length in [
    ("0x46 CP_EVENT_WRITE", w[jt+0x46], 0x30),
    ("0x43 CP_SET_DRAW_STATE", w[jt+0x43], 0x30),
    ("0x5f CP_5F", w[jt+0x5f], 0x20),
    ("0x55 CP_55", w[jt+0x55], 0x20),
    ("0x3e CP_MEM_WRITE", w[jt+0x3e], 0x20),
    ("0x3f CP_INDIRECT_BUFFER_PFE", w[jt+0x3f], 0x30),
    ("0x70 CP_INDIRECT_BUFFER_PFD", w[jt+0x70], 0x30),
]:
    print(f"\n--- {label} (PC 0x{start:04x}) ---")
    for pc in range(start, min(start + length, jt)):
        print(" ", dec(pc))

# 2. Find STR/STP +0x300 in .text AND find C++ vtables in .rdata with +0x1a8/+0x1c0
print("\n=== STR/STP +0x300 in .text ===")
sec_text = [s for s in pe.sections if s.Name.startswith(b'.text')][0]
base = sec_text.PointerToRawData
rva0 = sec_text.VirtualAddress
for rel in range(0, sec_text.SizeOfRawData, 4):
    ins = struct.unpack('<I', dp[base+rel:base+rel+4])[0]
    if (ins & 0xffc00000) == 0xf9000000:
        imm12 = ((ins >> 10) & 0xfff) << 3
        if imm12 == 0x300:
            print(f"  0x{rva0+rel:06x}: STR +0x300")

# Search .rdata for vtable entries (runs of >=30 valid ImageBase+code pointers)
print("\n=== Large C++ vtables in .rdata (len >= 35 pointers) ===")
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
    if cnt >= 35:
        v_rva = rr + pos
        p_78 = struct.unpack('<Q', dp[rb+pos+0x78:rb+pos+0x80])[0] - ib
        p_1a8 = struct.unpack('<Q', dp[rb+pos+0x1a8:rb+pos+0x1b0])[0] - ib if cnt*8 > 0x1a8 else 0
        print(f"  vtable at 0x{v_rva:06x} ({cnt} entries, size=0x{cnt*8:x}): +0x78=0x{p_78:06x}, +0x1a8=0x{p_1a8:06x}")
        pos += cnt * 8
    else:
        pos += 8
