"""Independent ready-artifact review: own PE mapper/checksum, no builder import."""
from pathlib import Path
import hashlib
import json
import struct
from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM

ROOT=Path(__file__).resolve().parents[4]
old=(ROOT/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys').read_bytes()
new=(ROOT/'work/tasks/gmu-fwt1-20261117/retention-candidate/qcdxkm8250.unsigned.sys').read_bytes()
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(old)=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
assert sha(new)=='3c010c9c48591a48c682d1e8101ef82c9cba2b989c04b5ede4211b7c897e5942'
assert len(old)==len(new)

def pe(data):
    assert data[:2]==b'MZ'
    nt=struct.unpack_from('<I',data,0x3c)[0]
    assert data[nt:nt+4]==b'PE\0\0'
    machine,nsections=struct.unpack_from('<HH',data,nt+4)
    optsize=struct.unpack_from('<H',data,nt+20)[0]
    opt=nt+24
    assert machine==0xaa64 and struct.unpack_from('<H',data,opt)[0]==0x20b
    checksum=opt+64
    cert=struct.unpack_from('<II',data,opt+112+4*8)
    assert cert==(0,0)
    sections=[]
    for i in range(nsections):
        p=opt+optsize+i*40
        name=data[p:p+8].split(b'\0')[0].decode('ascii')
        vsize,rva,rawsize,raw=struct.unpack_from('<IIII',data,p+8)
        sections.append((name,vsize,rva,rawsize,raw))
    return checksum,sections

checksum,sections=pe(old)
assert pe(new)==(checksum,sections)
def offset(rva,size=4):
    hits=[raw+rva-base for _,_,base,rawsize,raw in sections if base<=rva and rva+size<=base+rawsize]
    assert len(hits)==1
    return hits[0]
def word(data,rva):return struct.unpack_from('<I',data,offset(rva))[0]

sites=[(0x2bc6d0,0x54000081,0x14000004),(0x22360,0x3e100,0x1e730),(0x22000,0xb828693f,0xb8286938)]
allowed=set(range(checksum,checksum+4))
for rva,before,after in sites:
    assert word(old,rva)==before and word(new,rva)==after
    allowed.update(range(offset(rva),offset(rva)+4))
changed=[i for i,(a,b) in enumerate(zip(old,new)) if a!=b]
assert set(changed)<=allowed
assert len(changed)==8
for rva,_,_ in sites:
    assert any(offset(rva)<=p<offset(rva)+4 for p in changed)
assert struct.unpack_from('<Q',new,offset(0x22360,8))[0]==0x1e730
assert struct.unpack_from('<Q',new,offset(0x22358,8))[0]==0x1e730
slot=offset(0x171790,0x32ed*4)
assert old[slot:slot+0x32ed*4]==new[slot:slot+0x32ed*4]

def manual_checksum(data):
    total=0
    for i in range(0,len(data),2):
        value=0 if checksum<=i<checksum+4 else int.from_bytes(data[i:i+2],'little')
        total+=value
        total=(total&0xffff)+(total>>16)
    total=(total&0xffff)+(total>>16)
    return (total&0xffff)+len(data)
assert struct.unpack_from('<I',new,checksum)[0]==manual_checksum(new)

# Independently decode branch targets and unchanged register-offset addressing.
def sign(value,bits):return value-(1<<bits) if value&(1<<(bits-1)) else value
assert 0x2bc6d0+(sign((word(old,0x2bc6d0)>>5)&0x7ffff,19)<<2)==0x2bc6e0
assert 0x2bc6d0+(sign(word(new,0x2bc6d0)&0x3ffffff,26)<<2)==0x2bc6e0
assert word(old,0x22000)&~31==word(new,0x22000)&~31
assert ((word(new,0x22000)>>16)&31,(word(new,0x22000)>>5)&31,word(new,0x22000)&31)==(8,9,24)
assert word(new,0x21e50)==0x52800038 # mov w24,#1; dominance established in audit_retention.py
assert old[offset(0x2bc6bc):offset(0x2bc6c4)]==new[offset(0x2bc6bc):offset(0x2bc6c4)]
assert old[offset(0x21fb4):offset(0x22000)]==new[offset(0x21fb4):offset(0x22000)]
md=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
decoded={}
for rva in [0x2bc6d0,0x22000]:
    i=list(md.disasm(new[offset(rva):offset(rva)+4],rva))[0]
    decoded[hex(rva)]=i.mnemonic+' '+i.op_str
report={'verdict':'ACCEPT_UNSIGNED_ARTIFACT_OFFLINE','sha256':sha(new),'sha1':hashlib.sha1(new).hexdigest(),
        'machine':'AA64','certificate_directory':'zero/unsigned','changed_bytes':len(changed),
        'changed_file_offsets':[hex(i) for i in changed],'checksum_file_offset':hex(checksum),
        'manual_pe_checksum':hex(manual_checksum(new)),'firmware_slot_unchanged':True,'decoded':decoded,
        'scope':'three reviewed words plus checksum only; no runtime correctness or HFI-causality claim'}
print(json.dumps(report,indent=2))
