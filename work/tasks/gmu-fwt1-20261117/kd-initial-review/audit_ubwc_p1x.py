from pathlib import Path
import hashlib,struct,json
import pefile
from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
R=Path(__file__).resolve().parents[4]
p=R/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys';b=p.read_bytes()
assert hashlib.sha256(b).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
pe=pefile.PE(data=b);cs=Cs(CS_ARCH_ARM64,CS_MODE_ARM);cs.skipdata=True
def dis(a,n):
 print('\nRANGE',hex(a),hex(n))
 off=pe.get_offset_from_rva(a)
 for i in cs.disasm(b[off:off+n],a):print(f'{i.address:08x} {i.bytes.hex()} {i.mnemonic} {i.op_str}')
for a,n in [(0x2aee70,0x170),(0x2b4be0,0x110),(0x2b4d50,0x180),(0x2b5060,0x220),(0x2b5270,0x170),(0x2b54f0,0x40),(0x2b58a0,0x180)]:dis(a,n)
print('\nPRE-UBWC W19/W20 DESTINATIONS (ordinary explicit instructions)')
off=pe.get_offset_from_rva(0x2b4be0)
for i in cs.disasm(b[off:off+(0x2b5090-0x2b4be0)],0x2b4be0):
 if i.op_str.split(',')[0] in ('w19','w20','x19','x20') and i.mnemonic not in ('stp','str'):print(hex(i.address),i.mnemonic,i.op_str)
print('\nSAVED H FIELDS (historical only)')
for name in ['hang1-20261118-H.bin','hang5-20261118-H.bin','hang6-20261118-H.bin','fwt4a-20261118-H.bin','fwt3c-20261118-H.bin']:
 f=R/'work/runs'/name
 if not f.exists():continue
 h=f.read_bytes();print(name,hashlib.sha256(h).hexdigest(),{hex(o):hex(struct.unpack_from('<I',h,o)[0]) for o in [0x1138,0x1154,0x1198,0x149c,0x1974,0x15c8]},'1158q',hex(struct.unpack_from('<Q',h,0x1158)[0]))
print('\nDONOR BYTE COMPARISON (not donor runtime selector proof)')
donor=R/'work/tasks/display-scout-20261114/prior-art/raw/nabu-qcdxkm8150.sys';db=donor.read_bytes();dp=pefile.PE(data=db)
print('DONOR',str(donor),hashlib.sha256(db).hexdigest())
for a,da,n in [(0x2b5090,0x2b4f20,0x19c),(0x2b5114,0x2b4fa4,0x6c)]:
 left=b[pe.get_offset_from_rva(a):pe.get_offset_from_rva(a)+n];right=db[dp.get_offset_from_rva(da):dp.get_offset_from_rva(da)+n]
 print('BYTE_EQUAL',hex(a),hex(da),hex(n),left==right)
 if left!=right:
  diffs=[off for off in range(0,n,4) if left[off:off+4]!=right[off:off+4]]
  assert diffs==[0x60]
  li=list(cs.disasm(left[0x60:0x64],a+0x60))[0];ri=list(cs.disasm(right[0x60:0x64],da+0x60))[0]
  assert li.mnemonic==ri.mnemonic=='bl' and li.op_str==ri.op_str=='#0x10920'
  print('SAME_INSTRUCTIONS_EXCEPT_REBASED_LOGGER_CALL',True)
  for off in range(0,n,4):
   if left[off:off+4]!=right[off:off+4]:
    print('DIFF',hex(a+off),hex(da+off),left[off:off+4].hex(),right[off:off+4].hex())
    for i in cs.disasm(right[off:off+4],da+off):print('DONOR_INSTRUCTION',i.mnemonic,i.op_str)
print('\nDERIVED STARTUP VALUES')
for hbb,mode in [(16,5),(15,5),(13,4)]:
 low=hbb-13;rgb=0x800 if mode==5 else 0;amsbc=0x10 if mode in (3,4,5) else 0
 print('WINDOWS hbb',hbb,'mode',mode,'model5002b2',{'RB':hex(rgb|amsbc|(low<<1)),'TP':hex(low<<1),'SP':hex(0x20|(low<<1)),'UCHE':hex(low<<21)})
for family,hbb,mode,mal in [('A650',16,4,32),('A650-DDR7',15,4,32),('A640',16,3,32)]:
 low=hbb-13;m=int(mal==64);rgb=int(mode==4);amsbc=int(mode in (3,4));inv=2 if family.startswith('A650') else 0
 print('KGSL',family,{'RB':hex((rgb<<11)|(amsbc<<4)|(m<<3)|(low<<1)),'TP':hex((m<<3)|(low<<1)),'SP':hex((m<<3)|(inv<<4)|(low<<1)),'UCHE':hex((m<<23)|(low<<21))})
print('DONOR_LITERALS_EQUAL',b[pe.get_offset_from_rva(0x2b54f8):pe.get_offset_from_rva(0x2b54f8)+0x28]==db[dp.get_offset_from_rva(0x2b5388):dp.get_offset_from_rva(0x2b5388)+0x28])
inputs=['work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys','work/tasks/display-scout-20261114/prior-art/raw/nabu-qcdxkm8150.sys','data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm/adreno_a6xx.c','data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm/adreno-gpulist.h','data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm/a6xx_reg.h','data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/of/fdt.c','data/xe/elish-gpu/work/mdp6-audit-20261103/agent-cphy/elish.dts','work/tasks/gmu-fwt1-20261117/android-revision-20261118.json']
manifest={'input_sha256':{s:hashlib.sha256((R/s).read_bytes()).hexdigest() for s in inputs},'observed_windows_tuple':{'model':'0x5002b2','family':'0x71','H149c':'0x4010','H1974':'0x5'},'derived_windows_writes':{'RB_NC_MODE_CNTL':'0x816','TPL1_NC_MODE_CNTL':'0x6','SP_NC_MODE_CNTL':'0x26','UCHE_MODE_CNTL':'0x600000'},'archived_DTS':{'memory_ddr_device_type':8,'gpu_highest_bank_bit':16,'gpu_min_access_length':32,'gpu_ubwc_mode':4},'fresh_platform_DDR_proven':False,'runtime_register_readback_proven':False}
Path(__file__).with_name('UBWC-P1X.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
print('\nDIRECT CONFIG REFERENCES (not exhaustive alias analysis)')
for sec in pe.sections:
 if not sec.Characteristics&0x20000000:continue
 for i in cs.disasm(sec.get_data(),sec.VirtualAddress):
  if '#0x149c' in i.op_str or '#0x1974' in i.op_str:print(f'{i.address:08x} {i.bytes.hex()} {i.mnemonic} {i.op_str}')
