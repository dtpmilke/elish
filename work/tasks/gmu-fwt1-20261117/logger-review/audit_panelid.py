from pathlib import Path
import pefile,struct,hashlib
from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
root=Path(__file__).resolve().parents[4]
md=Cs(CS_ARCH_ARM64,CS_MODE_ARM);md.detail=True
def inspect(path,needles):
 b=path.read_bytes();p=pefile.PE(data=b);base=p.OPTIONAL_HEADER.ImageBase
 if 'DisplayDxe' in path.name:assert hashlib.sha1(b).hexdigest()=='177db11876ad333ba70a59ac5e7893f82bda14d4'
 else:assert hashlib.sha256(b).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
 print('\nBINARY',path,'sha1',hashlib.sha1(b).hexdigest(),'base',hex(base))
 targets={}
 for text in needles:
  for enc in ('ascii','utf-16le'):
   n=text.encode(enc);pos=0
   while (o:=b.find(n,pos))>=0:
    pos=o+1;r=p.get_rva_from_offset(o);targets[r]=text+' '+enc
    print('STRING',text,enc,'file',hex(o),'rva',hex(r))
 def dis(a,n):
  o=p.get_offset_from_rva(a)
  for i in md.disasm(b[o:o+n],a):print(f'{i.address:08x} {i.bytes.hex():8} {i.mnemonic:8} {i.op_str}')
 refs=[]
 for s in p.sections:
  if not s.Characteristics&0x20000000:continue
  words=struct.unpack_from('<%dI'%(s.SizeOfRawData//4),b,s.PointerToRawData)
  for idx,w in enumerate(words):
   pc=s.VirtualAddress+4*idx
   if w&0x9f000000==0x90000000:
    reg=w&31;imm=(((w>>5)&0x7ffff)<<2)|((w>>29)&3)
    if imm&1<<20:imm-=1<<21
    page=(pc&~0xfff)+(imm<<12)
    for j in range(1,12):
     if idx+j>=len(words):break
     v=words[idx+j]
     if v&0x7f800000==0x11000000 and (v>>5)&31==reg:
      off=((v>>10)&0xfff)<<(12 if (v>>22)&1 else 0);target=page+off
      if target in targets:refs.append((pc+4*j,target))
      break
 for pc,t in refs:
  print('REF',hex(pc),hex(t),targets[t]);dis(pc-0x18,0x50)
 if 'qcdx' in path.name:
  for a,n in [(0x29ec8c,0x210),(0xd3e00,0xb0)]:print('QCDX_DISPLAYINFO',hex(a));dis(a,n)
 if 'DisplayDxe' in path.name:
  tag=p.get_offset_from_rva(0x40586)
  assert b[tag:tag+8]==b'PanelId\x00'
  assert struct.unpack_from('<I',b,tag+30)[0]==2
  assert struct.unpack_from('<Q',b,tag+34)[0]==0x4a18c
  assert struct.unpack_from('<I',b,tag+42)[0]==4
  for idx,enum,xmlptr in [(46,0x2e,0x3093e),(47,0x2f,0x3096a)]:
   off=p.get_offset_from_rva(0x3e580+idx*0x48)
   assert struct.unpack_from('<I',b,off)[0]==enum
   assert struct.unpack_from('<Q',b,off+16)[0]==xmlptr
  for target in (0x3093e,0x3096a):
   pos=0
   while (o:=b.find(struct.pack('<Q',target),pos))>=0:
    pos=o+1;r=p.get_rva_from_offset(o);print('XML_POINTER',hex(target),'at',hex(r),'words',[(hex(p.get_rva_from_offset(x)),hex(struct.unpack_from('<I',b,x)[0])) for x in range(max(0,o-24),o+24,4)])
  query6=struct.unpack_from('<Q',b,p.get_offset_from_rva(0x30328+6*8))[0]
  print('QUERY6_CASE',hex(query6))
  for idx in range(0x37):
   off=p.get_offset_from_rva(0x3e580+idx*0x48);vals=struct.unpack_from('<18I',b,off)
   if vals[0] in (0x25,0x26,0x2e,0x2f):print('PANELTABLE',idx,hex(0x3e580+idx*0x48),[hex(v) for v in vals])
  for a,n in [(query6,0x18),(0xa6e0,0x40),(0xac74,0x3c),(0xaeb0,0x30),(0xb700,0xc0)]:
   print('PLATFORM_DETAIL',hex(a));dis(a,n)
  o=p.get_offset_from_rva(0x9d50)
  allins=list(md.disasm(b[o:o+(0xb1d0-0x9d50)],0x9d50))
  for k,i in enumerate(allins):
   if '[x20, #0x98]' in i.op_str:
    print('PLATFORM_FALLBACK_PANEL_FIELD')
    for x in allins[max(0,k-10):k+8]:print(f'{x.address:08x} {x.mnemonic:8} {x.op_str}')
  print('UEFI direct access displacement5ec')
  for s in p.sections:
   if not s.Characteristics&0x20000000:continue
   code=b[s.PointerToRawData:s.PointerToRawData+s.SizeOfRawData]
   for i in md.disasm(code,s.VirtualAddress):
    if '#0x5ec]' in i.op_str:print(hex(i.address),i.mnemonic,i.op_str)
  for a,n in [(0x9d50,0x130),(0x1bfa4,0x4c),(0x40586,46)]:
   print('DETAIL',hex(a));dis(a,n)
inspect(root/'data/xe/elish-src/Binaries/elish/QcomPkg/Drivers/DisplayDxe/DisplayDxe.efi',['DisplayDxe: MDPPLATFORM_PANEL_K81_CSOT_NT36523_LCD_VIDEO','DisplayDxe: MDPPLATFORM_PANEL_K81','Panel_K81_42_02_0a_dualdsi_cphy_lcd_vid.xml','PanelId','UEFIDisplayInfo'])
inspect(root/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys',['PanelId','UEFIDisplayInfo'])
