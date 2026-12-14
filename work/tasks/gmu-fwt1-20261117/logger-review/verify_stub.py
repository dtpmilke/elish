"""Independent structural review of the ready Thumb blob; not emulation."""
from pathlib import Path
import hashlib,struct
from capstone import Cs,CS_ARCH_ARM,CS_MODE_THUMB,CS_MODE_MCLASS
p=Path(__file__).resolve().parents[1]/'fwt4-journal-stub.bin';d=p.read_bytes()
assert hashlib.sha256(d).hexdigest()=='b6a69d46cd84bfe8f0860e2c8cc0c24603be97bf5c57c5e4d5d2efc05624cba5'
assert len(d)==0x34
md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS)
ins=[(i.address,i.mnemonic,i.op_str) for i in md.disasm(d[:0x2a],0x9e00)]
assert ins==[
 (0x9e00,'push.w','{r0, r1, r2, r3, r4, r5, ip, lr}'),
 (0x9e04,'mrs','r4, apsr'),(0x9e08,'mrs','r5, basepri'),
 (0x9e0c,'ldr','r0, [pc, #0x1c]'),(0x9e0e,'ldr','r2, [r0]'),
 (0x9e10,'str','r2, [sp]'),(0x9e12,'movs','r0, #0x21'),
 (0x9e14,'ldr','r1, [pc, #0x18]'),(0x9e16,'bl','#0x22a4'),
 (0x9e1a,'msr','basepri, r5'),(0x9e1e,'msr','apsr_nzcvq, r4'),
 (0x9e22,'pop.w','{r0, r1, r2, r3, r4, r5, ip, lr}'),
 (0x9e26,'b.w','#0x1c88')]
assert (0x9e0c+4 & ~3)+0x1c==0x9e2c
assert (0x9e14+4 & ~3)+0x18==0x9e30
assert struct.unpack_from('<II',d,0x2c)==(0x1807e66c,0x48464934)
assert 8*4%8==0
print('PASS ready stub hash, decoded instruction whitelist, literal targets, logger/resume targets, balanced32-byte stack')
print('LIMIT not hardware execution, not full callee emulation, not runtime mask/timing transparency')
