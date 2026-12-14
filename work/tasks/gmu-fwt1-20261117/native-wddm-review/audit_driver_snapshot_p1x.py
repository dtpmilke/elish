"""Offline exact-p1x driver snapshot-route scout; no target I/O."""
from pathlib import Path
import hashlib,struct,re,sys
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64 import ARM64_OP_MEM, ARM64_OP_IMM
P=Path(__file__).parent;R=P.parents[3]
b=(R/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys').read_bytes()
assert hashlib.sha256(b).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
pe=pefile.PE(data=b);md=Cs(CS_ARCH_ARM64,CS_MODE_ARM);md.detail=True;md.skipdata=True
def dis(a,n):
 print('RANGE',hex(a),hex(n))
 o=pe.get_offset_from_rva(a)
 for i in md.disasm(b[o:o+n],a):print(f'{i.address:08x} {i.bytes.hex()} {i.mnemonic} {i.op_str}')
if len(sys.argv)>1 and sys.argv[1]=='imm':
 vals={int(a,16) for a in sys.argv[2:]}
 for s in pe.sections:
  if not s.Characteristics&0x20000000:continue
  for a,sz,mn,op in md.disasm_lite(s.get_data(),s.VirtualAddress):
   if mn=='mov' and any(op==f'w0, #{v:#x}' for v in vals):print(hex(a),mn,op)
elif len(sys.argv)>1 and sys.argv[1]=='addr':
 vals={int(a,16) for a in sys.argv[2:]}
 for s in pe.sections:
  if not s.Characteristics&0x20000000:continue
  ins=list(md.disasm_lite(s.get_data(),s.VirtualAddress))
  for j,(a,sz,mn,op) in enumerate(ins):
   if mn=='adrp' and any(op.endswith(f'#0x{v&~0xfff:x}') for v in vals):
    for k,row in enumerate(ins[j+1:j+20],j+1):
     if row[2]=='add' and any(row[3].endswith(f'#0x{v&0xfff:x}') for v in vals):
      print('ADDRESS_CANDIDATE',hex(a),hex(row[0]))
      for x in ins[j:min(k+6,len(ins))]:print(hex(x[0]),x[2],x[3])
elif len(sys.argv)>1 and sys.argv[1]=='field':
 vals={int(a,16) for a in sys.argv[2:]}
 for s in pe.sections:
  if not s.Characteristics&0x20000000:continue
  for i in md.disasm(s.get_data(),s.VirtualAddress):
   if i.id and any(o.type==ARM64_OP_MEM and o.mem.disp in vals for o in i.operands):print(hex(i.address),i.mnemonic,i.op_str)
elif len(sys.argv)>1 and sys.argv[1]=='vcall':
 offsets={int(a,16) for a in sys.argv[2:]}
 for s in pe.sections:
  if not s.Characteristics&0x20000000:continue
  ins=list(md.disasm_lite(s.get_data(),s.VirtualAddress))
  for j,(a,sz,mn,op) in enumerate(ins):
   if mn=='ldr' and any(op.endswith(f', #{v:#x}]') for v in offsets) and any(x[2]=='blr' for x in ins[j+1:j+6]):
    print('VCALL_CANDIDATE',hex(a))
    for row in ins[max(0,j-5):j+6]:print(hex(row[0]),row[2],row[3])
elif len(sys.argv)>1 and sys.argv[1]=='table':
 for arg in sys.argv[2:]:
  a,n=map(lambda x:int(x,16),arg.split(':'));o=pe.get_offset_from_rva(a)
  for j in range(0,n,8):print(hex(a+j),hex(struct.unpack_from('<Q',b,o+j)[0]))
elif len(sys.argv)>1 and sys.argv[1]=='xref':
 vals={int(a,16) for a in sys.argv[2:]}
 print('DIRECT CALL/TAILCALL AND ABSOLUTE POINTER XREFS',sorted(hex(v) for v in vals))
 for s in pe.sections:
  if s.Characteristics&0x20000000:
   for a,size,mn,op in md.disasm_lite(s.get_data(),s.VirtualAddress):
    if mn in ('bl','b') and op.startswith('#0x') and int(op[1:],16) in vals:print(hex(a),mn,op)
 for val in vals:
  for v in [val,val+pe.OPTIONAL_HEADER.ImageBase]:
   needle=struct.pack('<Q',v);start=0
   while True:
    j=b.find(needle,start)
    if j<0:break
    print('PTR',hex(val),hex(pe.get_rva_from_offset(j)));start=j+1
elif len(sys.argv)>1 and sys.argv[1]=='refs':
 print('EXACT CONSTANT/MEMORY REFERENCES: candidate only, not all are registers')
 vals={0x928,0x929,0x92a,0x92b,0x92c,0x92d,0x900,0x902,0x903,0x24a0,0x24a4,0x24a8,0x24ac,0x24b0,0x24b4,0x2400,0x2408,0x240c,0xd40}
 for s in pe.sections:
  if not s.Characteristics&0x20000000:continue
  for i in md.disasm(s.get_data(),s.VirtualAddress):
   if not i.id:continue
   if any((o.type==ARM64_OP_IMM and o.imm in vals) or (o.type==ARM64_OP_MEM and o.mem.disp in vals) for o in i.operands):print(hex(i.address),i.mnemonic,i.op_str)
elif len(sys.argv)>1:
 for arg in sys.argv[1:]:
  a,n=arg.split(':');dis(int(a,16),int(n,16))
else:
 print('P1X_SHA256',hashlib.sha256(b).hexdigest())
 for a,n in [(0x1b768,0x38),(0x1fc60,0xe0),(0x18ca0,0x78),(0x1fb70,0xa0),
             (0x19018,0xe0),(0x18330,0x130),(0x18520,0xdc),(0x21aa0,0x50),
             (0x21b70,0xb0),(0x2b61b0,0x130),(0x22648,0x3c),(0x2b6560,0x2c),
             (0x2aed44,0x14),(0x13a18,0x28),(0x15728,0x118),
             (0x29a038,0x20),(0x29a154,0x60)]:dis(a,n)
 print('VTABLE_14c270')
 for j in range(0,0xa0,8):print(hex(0x14c270+j),hex(struct.unpack_from('<Q',b,pe.get_offset_from_rva(0x14c270+j))[0]))
 print('REGISTER XML IDENTITY')
 xml=R/'work/scout/refs-a650-20261109/envytools-master/registers/adreno/a6xx.xml'
 print(str(xml),hashlib.sha256(xml.read_bytes()).hexdigest())
 for n,line in enumerate(xml.read_text(encoding='utf-8').splitlines(),1):
  if any(x in line for x in ['CP_IB1_BASE','CP_IB1_REM_SIZE','CP_IB2_BASE','CP_IB2_REM_SIZE','CP_RB_RPTR"','CP_RB_WPTR"','CP_RB_BASE_','CP_RB_CNTL"']):print(n,line.strip())
