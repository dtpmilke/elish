from pathlib import Path
import hashlib, struct, subprocess, json
import pefile
root=Path(__file__).resolve().parents[3]
out=Path(__file__).resolve().parent
p=root/'work/dev/signed/qcdxkm8250-s4a-p1h.sys'
b=p.read_bytes(); pe=pefile.PE(data=b)
assert hashlib.sha1(b).hexdigest()=='cd39bb9415ccad9a3c6b1b0f4606404f97870905'
base=pe.OPTIONAL_HEADER.ImageBase
ranges={'ddi-preempt':(0x153e0,0x154d0),'skip-block-loop':(0x29c5e4,0x29c690),
 'hw-preempt-wrapper':(0x17ec0,0x17f80),'hw-preempt':(0x1cd10,0x1d060),
 'hw-preempt-irq':(0x1aff0,0x1b2ac),'ring-fence-submit':(0x1cbdc,0x1cc58),
 'ring-wptr':(0x1a910,0x1ab60),'hw-vtable':(0x2b7210,0x2b73b8),
 'drivercaps':(0x296428,0x296750),'engine-vtable':(0x2aebe0,0x2aed20),
 'irq-mask':(0x2b6660,0x2b6800),'yield-emitter':(0x1d3e0,0x1d6a8),
 'restore-capture':(0x2b4290,0x2b44e0),
 'preempt-config':(0x2b703c,0x2b70dc),'config-path':(0x26c770,0x26c980),
 'config-read':(0x270058,0x270240),'config-registry':(0x286088,0x286240),
 'submit-preempt-state':(0x1c978,0x1ccf0),'smmu-save-emitter':(0x1e500,0x1e710)}
for name,(start,end) in ranges.items():
 r=subprocess.run(['llvm-objdump','-d',f'--start-address={base+start:#x}',f'--stop-address={base+end:#x}',str(p)],capture_output=True,text=True,check=True)
 (out/(name+'.asm')).write_text(r.stdout,encoding='utf-8')
refs={}
for target in [0x17ec0,0x153e0,0x1cd10]:
 needle=struct.pack('<Q',base+target); pos=0; hits=[]
 while (pos:=b.find(needle,pos))>=0:
  hits.append({'offset':hex(pos),'rva':hex(pe.get_rva_from_offset(pos))}); pos+=1
 refs[hex(target)]=hits
strings={hex(r):pe.get_data(r,160).split(b'\0')[0].decode('ascii') for r in [0x342858,0x3428b8,0x343ce0,0x343d58]}
metadata={'path':str(p),'sha1':hashlib.sha1(b).hexdigest(),'sha256':hashlib.sha256(b).hexdigest(),'base':hex(base),'literal_pointer_refs':refs,'strings':strings,'ranges':{k:list(map(hex,v)) for k,v in ranges.items()}}
(out/'evidence.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
print(json.dumps(metadata,indent=2))
