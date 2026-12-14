from pathlib import Path
import hashlib,struct
from capstone import Cs,CS_ARCH_ARM,CS_MODE_THUMB,CS_MODE_MCLASS
p=Path(__file__).resolve().parents[1]/'fwt4-journal-stub.bin';d=p.read_bytes()
print('SHA256',hashlib.sha256(d).hexdigest(),'SIZE',len(d))
md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS);md.detail=True
for i in md.disasm(d,0x9e00):print(f'{i.address:08x} {i.bytes.hex():10} {i.mnemonic:10} {i.op_str}')
print('BYTES',d.hex())
