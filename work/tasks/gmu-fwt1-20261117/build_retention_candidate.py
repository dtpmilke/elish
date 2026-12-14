"""Offline A650 retention-policy candidate. No signing/device access."""
from pathlib import Path
import hashlib
import json
import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

here=Path(__file__).resolve().parent
root=here.parents[2]
source=(root/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys').read_bytes()
assert hashlib.sha256(source).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
pe=pefile.PE(data=source)
assert pe.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size==0
patches=[
    (0x2bc6d0,bytes.fromhex('81000054'),bytes.fromhex('04000014'),'Start uses A650 GENERAL_7 path'),
    (0x22360,bytes.fromhex('00e10300'),bytes.fromhex('30e70100'),'Stop selector uses A650 GENERAL_7 offset 0x1e730'),
    (0x22000,bytes.fromhex('3f6928b8'),bytes.fromhex('386928b8'),'S/R stop keeps retention 1 via dominating W24=1'),
]
result=bytearray(source)
allowed=set()
changes=[]
md=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
for rva,before,after,reason in patches:
    offset=pe.get_offset_from_rva(rva)
    assert source[offset:offset+4]==before
    result[offset:offset+4]=after
    allowed.update(range(offset,offset+4))
    record={'rva':hex(rva),'file_offset':hex(offset),'before':before.hex(),'after':after.hex(),'reason':reason}
    if rva!=0x22360:
        old=list(md.disasm(before,rva));new=list(md.disasm(after,rva))
        assert len(old)==len(new)==1
        record['old_instruction']=old[0].mnemonic+' '+old[0].op_str
        record['new_instruction']=new[0].mnemonic+' '+new[0].op_str
    changes.append(record)
assert list(md.disasm(patches[0][2],0x2bc6d0))[0].op_str=='#0x2bc6e0'
assert list(md.disasm(patches[2][2],0x22000))[0].op_str=='w24, [x9, x8]'
checksum=pe.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum')
allowed.update(range(checksum,checksum+4))
struct.pack_into('<I',result,checksum,pefile.PE(data=result).generate_checksum())
assert pefile.PE(data=result).verify_checksum()
diff=[i for i,(a,b) in enumerate(zip(source,result)) if a!=b]
assert len(result)==len(source) and set(diff)<=allowed
slot=pe.get_offset_from_rva(0x171790)
assert source[slot:slot+0x32ed*4]==result[slot:slot+0x32ed*4]
out=here/'retention-candidate'
out.mkdir(exist_ok=True)
(out/'qcdxkm8250.unsigned.sys').write_bytes(result)
manifest={
    'status':'UNSIGNED OFFLINE CANDIDATE; independent artifact review pending',
    'source_sha256':hashlib.sha256(source).hexdigest(),
    'unsigned_sha256':hashlib.sha256(result).hexdigest(),
    'unsigned_sha1':hashlib.sha1(result).hexdigest(),
    'changed_bytes':len(diff),'patches':changes,
    'firmware_slot_unchanged':True,
    'limits':['Not a proven HFI fix.','State bit0 start gate retained; not identical to KGSL every-cold-boot flow.',
              'S/R persistence assumes CX register is retained; hardware verification required.',
              'Render/SMMU and physical panel require separate acceptance.'],
}
(out/'PATCH.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest,indent=2))
