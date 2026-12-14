"""Exact-p1x offline search for existing DTCM reads/copies. No device access."""
from pathlib import Path
import hashlib,struct,re
import pefile
from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
from capstone.arm64 import ARM64_OP_IMM
root=Path(__file__).resolve().parents[4]
path=root/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys'
b=path.read_bytes();assert hashlib.sha256(b).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
p=pefile.PE(data=b);md=Cs(CS_ARCH_ARM64,CS_MODE_ARM);md.detail=True
def show(a,n):
 print('\nDIS',hex(a));o=p.get_offset_from_rva(a)
 for i in md.disasm(b[o:o+n],a):print(f'{i.address:08x} {i.bytes.hex():8} {i.mnemonic:9} {i.op_str}')
for a,n in [(0x2bc680,0x180),(0x2bc980,0x1d0),(0x2bd0d0,0x128),(0x2bd230,0x160),(0x2b6808,0x210),(0x2bec20,0x80),(0x10920,0x48),(0x2bb2d0,0x110)]:show(a,n)
for a,n in [(0x2b4df0,0x50),(0x21ff0,0x50),(0x107d8,0x148)]:show(a,n)
print('\nSTRINGS')
for m in re.finditer(rb'[\x20-\x7e]{4,}',b):
 if re.search(rb'dtcm|itcm|breadcrumb|gmu.*crash|crash.*gmu',m.group(),re.I):print(hex(m.start()),m.group().decode())
targets={0x3fdc,0x14fdc,0x124a0,0x10007fdc,0x100054a0,0x54a0,0x14a0}
for s in p.sections:
 if not s.Characteristics&0x20000000:continue
 data=b[s.PointerToRawData:s.PointerToRawData+s.SizeOfRawData]
 words=struct.unpack_from('<%dI'%(len(data)//4),data)
 for idx,w in enumerate(words):
  if w in targets:print('RAW_WORD_CONSTANT',hex(s.VirtualAddress+4*idx),hex(w))
  # Decode aligned instruction independently to avoid stopping on literal pools.
  items=list(md.disasm(data[4*idx:4*idx+4],s.VirtualAddress+4*idx))
  if not items:continue
  i=items[0]
  if any(x.type==ARM64_OP_IMM and x.imm in targets for x in i.operands):print('IMM',hex(i.address),i.mnemonic,i.op_str)
  if '#0xfdc]' in i.op_str or '#0x4a0]' in i.op_str or '#0x3fdc]' in i.op_str:print('MEM_CANDIDATE',hex(i.address),i.mnemonic,i.op_str)
  if '#0x1970]' in i.op_str:print('HOST_START_COUNTER',hex(i.address),i.mnemonic,i.op_str)
  if i.mnemonic=='bl' and i.op_str=='#0x2bc680':print('BOOT_CALLER',hex(i.address))
