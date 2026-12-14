from pathlib import Path
import pefile,hashlib,struct,shutil
R=Path(__file__).resolve().parents[4]
p=R/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys';b=p.read_bytes();pe=pefile.PE(data=b)
assert hashlib.sha256(b).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
f=R/'work/dev/d6-gpu/a650_sqe.fw';s=f.read_bytes();a=0x19e580;o=pe.get_offset_from_rva(a)
print('P1X',hashlib.sha256(b).hexdigest(),'SQE',len(s),hashlib.sha256(s).hexdigest(),'SHA1',hashlib.sha1(s).hexdigest())
print('EMBED_RVA',hex(a),'RAW',hex(o),'PE_SECTION',pe.get_section_by_rva(a).Name,'BODY_EQUALS_FW_OFFSET4',b[o:o+len(s)-4]==s[4:])
print('BODY_SHA256',hashlib.sha256(b[o:o+len(s)-4]).hexdigest())
for v in [0x19e580,0x19e588,0x19e58c,a+len(s)-4]:
 z=pe.get_offset_from_rva(v);print('WORDS',hex(v),' '.join(f'{q:08x}' for q in struct.unpack_from('<4I',b,z)))
head=struct.unpack_from('<4I',s)
print('FW_FIRST_WORDS',*[hex(v) for v in head]);print('VERSION_LOW',hex(head[1]&0xfff),'CODE_SEGMENT_WORDS',hex(head[2]&0xffffff))
print('SEGMENT_BYTES',hex((head[2]&0xffffff)*4),'BODY_BYTES',hex(len(s)-4),'TAIL_BYTES',(len(s)-4)-(head[2]&0xffffff)*4)
for n in ['afuc-disasm','afuc-asm','meson','ninja','clang']:print('TOOL',n,shutil.which(n))
k=R/'data/share/drv/linux-ref/v6.6/drivers/gpu/drm/msm/adreno/a6xx_gpu.c';print('KERNEL_FILE_SHA256',hashlib.sha256(k.read_bytes()).hexdigest())

from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
m=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
for a,n in [(0x2b57d0,0x40),(0x2b58dc,0x40)]:
 print('CURRENT_SELECTOR',hex(a));off=pe.get_offset_from_rva(a)
 for i in m.disasm(b[off:off+n],a):print(hex(i.address),i.mnemonic,i.op_str)

