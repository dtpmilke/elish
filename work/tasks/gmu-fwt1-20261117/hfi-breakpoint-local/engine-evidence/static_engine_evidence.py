"""Offline disassembly only. Requires already installed pefile and capstone."""
from pathlib import Path
import pefile, capstone, hashlib, json, struct
base=Path(__file__).resolve().parent
source=Path(r'C:\Program Files\WindowsApps\Microsoft.WinDbg_1.2610.1001.0_x64__8wekyb3d8bbwe\amd64')
p=pefile.PE(str(base/'dbgeng.dll'))
imagebase=p.OPTIONAL_HEADER.ImageBase
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
ranges=[('IDebugBreakpoint::SetDataParameters',0x118b80,0x118c59),
        ('ARM64 breakpoint validation virtual (semantic name, no symbols)',0x119390,0x1194f5),
        ('IDebugBreakpoint::GetDataParameters',0x114800,0x1148f0)]
lines=[f'preferred image base: {imagebase:#x}',f'capstone {capstone.__version__}; pefile {pefile.__version__}']
for name,start,end in ranges:
    raw=p.get_data(start,end-start)
    lines += ['',name,f'RVA {start:#x}..{end:#x} exclusive; file offset {p.get_offset_from_rva(start):#x}; sha256 {hashlib.sha256(raw).hexdigest()}']
    for i in md.disasm(raw,imagebase+start):
        lines.append(f'RVA {i.address-imagebase:08x} VA {i.address:016x} {i.bytes.hex():32s} {i.mnemonic:8s} {i.op_str}')
lines += ['', 'ARM64 runtime breakpoint vtable at RVA0x770ff8; slot0x100:',f'raw pointer {struct.unpack("<Q",p.get_data(0x770ff8+0x100,8))[0]:#x}',
          'Error string at RVA0x7e94d0:',p.get_data(0x7e94d0,60).decode('utf-16le').split('\0')[0]]
(base/'static-disassembly.txt').write_text('\n'.join(lines))
manifest={'identity':{'machine':hex(p.FILE_HEADER.Machine),'image_base':hex(imagebase),'codeview':p.DIRECTORY_ENTRY_DEBUG[0].entry.PdbFileName.decode(),'pdb_guid_age':'184CC5042E4FE9A8F2156F677B1F47E21'},'files':[],'ranges':[]}
for name in ['dbgeng.dll','dbgmodel.dll','dbghelp.dll','dbgcore.dll']:
    b=(base/name).read_bytes(); orig=(source/name).read_bytes()
    manifest['files'].append({'name':name,'source':str(source/name),'length':len(b),'sha256':hashlib.sha256(b).hexdigest(),'source_equals_copy':b==orig})
for name,start,end in ranges:
    raw=p.get_data(start,end-start)
    manifest['ranges'].append({'semantic_name':name,'rva_start':hex(start),'rva_end_exclusive':hex(end),'file_offset':hex(p.get_offset_from_rva(start)),'sha256':hashlib.sha256(raw).hexdigest()})
manifest['synthetic_dump_sha256']=hashlib.sha256((base/'synthetic-arm64.dmp').read_bytes()).hexdigest()
(base/'binary-manifest.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps(manifest,indent=2))
