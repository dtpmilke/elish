from pathlib import Path
import sys,struct,hashlib,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from firmware_layout import parse_blocks,address_to_offset
from capstone import Cs,CS_ARCH_ARM,CS_MODE_THUMB,CS_MODE_MCLASS
P=Path(__file__).resolve().parents[4]/'work/dev/d6-gpu/a650_gmu.bin'
D=P.read_bytes(); B=parse_blocks(D)
assert hashlib.sha256(D).hexdigest()=='df79fa8482fcc7587bb239b9c9e2b24bce4729893b990fe3f82b30da8175b01c'
def data(a,n):
 o=address_to_offset(B,a,n);return D[o:o+n]
def word(a):return struct.unpack('<I',data(a,4))[0]
md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS);md.detail=True
print('HASH',hashlib.sha256(D).hexdigest())
for a,n in [(0x1de8,0xb0),(0x3258,0x78),(0x2110,0x34),(0x22a4,0xd8),(0x2330,0x54),(0x193c,0x20),(0x32a4,0x50),(0x207c,0x90),(0x3180,0x60),(0x3444,0x34),(0x1650,0x24),(0x357c,0xb0),(0x15e0,0x58),(0x1638,0x18),(0x25d0,0x30),(0x8120,0x20),(0x610e,0x12),(0x1f74,0x90)]:
 print('\nDIS',hex(a),hex(address_to_offset(B,a,n)))
 for i in md.disasm(data(a,n),a):print(f'{i.address:08x} {i.bytes.hex():10} {i.mnemonic:9} {i.op_str}')
print('\nWORDS flags likely table 10004014..10004110')
for n in range(63): print(f'{n:02x} {0x10004014+n*4:08x} {word(0x10004014+n*4):08x}')
for a in [0x1e5c,0x2318,0x231c,0x2320,0x2324,0x2328,0x232c,0x237c,0x2380,0x10004110,0x100042cc,0x10005e34,0x10004128+0x24*4]:
 try: print('WORD',hex(a),hex(word(a)))
 except ValueError as e: print('WORD',hex(a),'NO_INITIALIZED_PAYLOAD',str(e))
print('\nLOGGER CALLS preceding instructions (linear code decode; data regions may include false instructions)')
for b in B:
 if b.address not in (0x400,0x4000) or not b.size:continue
 ins=list(md.disasm(D[b.payload:b.payload+b.size],b.address))
 for j,i in enumerate(ins):
  if i.mnemonic=='bl' and i.op_str=='#0x22a4':
   print('CALL',hex(i.address))
   for x in ins[max(0,j-5):j+1]:print(f' {x.address:x} {x.mnemonic} {x.op_str}')
