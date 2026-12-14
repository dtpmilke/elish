from pathlib import Path
import hashlib, re, struct, uuid
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

here=Path(__file__).resolve().parent
root=here.parents[4]
qcdx=root/'work/dev/signed/qcdxkm8250-p2j.sys'
smmu=root/'work/dev/smmu-hupcf/qcsmmu8250-hupcf.signed.sys'

def image(path, expected):
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    assert digest==expected, (path,digest)
    return pefile.PE(path)

a=image(qcdx,'30d72e11dc727bf30cd55786f6908720338bcea988383e924cee0f9b446f26b6')
b=image(smmu,'9324e50e1a5980b27134da1c60dc4d4bd2add34fca1f8f2a5073a862fd8674ad')
c=Cs(CS_ARCH_ARM64,CS_MODE_LITTLE_ENDIAN)

def match(pe, rva, mnem, operand):
    i,=c.disasm(pe.get_data(rva,4),pe.OPTIONAL_HEADER.ImageBase+rva)
    assert i.mnemonic==mnem and i.op_str==operand, (hex(rva),i.mnemonic,i.op_str)

def guids(pe,rva):return str(uuid.UUID(bytes_le=bytes(pe.get_data(rva,16))))
v1='fbf4f730-5d06-4b12-a3e3-83bd94ed1a45'
v2='c178bd17-15dc-4145-a907-61327ec6284d'
assert guids(a,0x194be0)==v2 and guids(a,0x194bf0)==v1
assert guids(b,0x42e70)==v1
assert guids(b,0x42e50)=='9833c712-3292-4ffb-b0f4-2bd20e1f7f66'
assert uuid.UUID(v2).bytes_le not in bytes(b.__data__)
assert a.get_data(0x343020,14)==b'GraphicsGmuPT\0'
for rva,mnem,oper in [
 (0x265550,'mov','w8, #2'),(0x265560,'strh','w8, [x22, #0xd8]'),
 (0x2656b8,'ldr','x19, [x8, #0x588]'),(0x2656dc,'mov','w4, #0x1a0'),
 (0x26577c,'strh','w12, [x22, #0xd8]'),(0x265778,'mov','w12, #1'),
 (0x2657c4,'ldr','x19, [x8, #0x588]'),(0x2657e8,'mov','w4, #0x198'),
 (0x29b5ec,'str','x8, [x20, #0x4158]'),
]:
    # Capstone builds can choose hexadecimal display for small integers.
    if oper.endswith('#2') or oper.endswith('#1'):
        try: match(a,rva,mnem,oper)
        except AssertionError: match(a,rva,mnem,oper[:-1]+'0x'+oper[-1])
    else: match(a,rva,mnem,oper)
checks={
 0x7100:'e8f30379', 0x7108:'e8f70379', 0x711c:'e80701f9',
 0x7128:'e80b01f9', 0x7358:'02c13991', 0x7378:'5cf3ff97',
 0x4100:'08811c91',
}
for rva, word in checks.items():
    assert b.get_data(rva,4)==bytes.fromhex(word), hex(rva)
cap=root/'work/tasks/clean-install-20261206/gpu-ssh/live-dsdt.dsl'
aml=cap.read_text(encoding='utf-8',errors='replace')
assert re.search(r'Device \(MMU1\)\s*\{\s*Name \(_HID, "QCOM2509"\)[^\n]*\n\s*Name \(_UID, One\)',aml)
assert re.search(r'"GraphicsGmuPT",\s*0x03,\s*0x03030008',aml)
e=(here.parent/'windows-gmu/el-e190-live.txt').read_text(encoding='utf-8-sig')
assert re.search(r'"IortListed"\s*:\s*false',e)
print('PASS: pinned ARM64 binaries, separate class GUID/v1/v2 query, provider header/call, MMU1/GMU and Windows no-IORT report')


