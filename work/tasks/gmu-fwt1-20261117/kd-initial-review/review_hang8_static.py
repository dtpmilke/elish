from pathlib import Path
import ast,hashlib,json,shutil,subprocess,sys
H=Path(__file__).resolve().parent.parent
read=lambda p:(H/p).read_text(encoding='utf-8-sig')
def functions(s):
 out={}
 for n in ast.parse(s).body:
  if isinstance(n,ast.FunctionDef):out[n.name]=n
  elif isinstance(n,ast.ClassDef):
   for f in n.body:
    if isinstance(f,ast.FunctionDef):out[n.name+'.'+f.name]=f
 return out
a=functions(read('buffer-review/HANG7/capture_ib_ram.py'));b=functions(read('buffer-review/HANG8/capture_ib_ram.py'))
same=[n for n in a if n!='Broker.run']
for n in same:assert ast.dump(a[n])==ast.dump(b[n]),n
assert set(a)==set(b)
class RemoveCalls(ast.NodeTransformer):
 def __init__(self,names):self.names=names;self.seen=[]
 def visit_Expr(self,node):
  if isinstance(node.value,ast.Call):
   f=node.value.func;name=f.id if isinstance(f,ast.Name) else f.attr if isinstance(f,ast.Attribute) else None
   if name in self.names:self.seen.append(name);return None
  return self.generic_visit(node)
old=RemoveCalls({'capture_prefix_sizes'});new=RemoveCalls({'capture_depth1'})
assert ast.dump(old.visit(a['Broker.run']))==ast.dump(new.visit(b['Broker.run']))
assert old.seen==['capture_prefix_sizes'] and new.seen==['capture_depth1']
for name in ['depth1.py','ring_selector.py','transport.ps1']:
 assert (H/'buffer-review/HANG7'/name).read_bytes()==(H/'buffer-review/HANG8'/name).read_bytes()
assert (H/'capture-hang7-base.ps1').read_bytes()==(H/'capture-hang8-base.ps1').read_bytes()
assert read('write_capture_epoch8.py')==read('write_capture_epoch.py').replace("epoch={'tag':a.tag,'BootId':a.boot_id","epoch={'StopKind':'HANG','tag':a.tag,'BootId':a.boot_id")
cp7=read('native-wddm-review/driver-cp-snapshot.ps1');cp8=read('native-wddm-review/driver-cp-snapshot8.ps1')
assert cp7[cp7.index("$ErrorActionPreference='Stop'"):cp7.index("$log=Join-Path")]==cp8[cp8.index("$ErrorActionPreference='Stop'"):cp8.index("$log=Join-Path")],'CP sender/helper functions changed'
fixture=Path(__file__).with_name('hang8-generator-fixture');fixture.mkdir(exist_ok=True)
for name in ['prepare_hang8.py','write_capture_epoch.py','capture-hang7-base.ps1','capture-hang7-hang.ps1','capture-hang7.ps1','observe-hang7.ps1','run-hang7.ps1']:
 shutil.copyfile(H/name,fixture/name)
r=subprocess.run([sys.executable,str(fixture/'prepare_hang8.py')],capture_output=True,text=True);assert r.returncode==0,r.stderr
outputs=['capture-hang8-base.ps1','capture-hang8-hang.ps1','capture-hang8.ps1','observe-hang8.ps1','run-hang8.ps1','write_capture_epoch8.py']
for name in outputs:assert (fixture/name).read_bytes()==(H/name).read_bytes(),name
observer=read('observe-hang8.ps1')
assert '-SourceKind $event' in observer and 'DRIVER_CP_UNAVAILABLE_NO_SOURCE_EPOCH' in observer
assert observer.index('-Mode Install -SourceKind')<observer.index('-Command "bc 12; bc 15"')<observer.index('-Continue -TimeoutSeconds 10')
for token in ['@pc == qcdxkm8250+0x3bac','$vvalid(@x21,0x3c)','dwo(@x21+0x38) == 0','$vvalid(poi(@x21+0x20),0x640)','poi(poi(@x21+0x20)+0x638) == ']:assert token in cp8
paths=outputs+['prepare_hang8.py','preset-hang1.kd','capture-smmu3.ps1','write_smmu_epoch.py','native-wddm-review/driver-cp-snapshot8.ps1','native-wddm-review/test_driver_cp_snapshot8.py']+['buffer-review/HANG8/'+n for n in ['capture_ib_ram.py','adjacent_children.py','depth1.py','ring_selector.py','transport.ps1','test_adjacent_children.py']]
result={'result':'PASS_STATIC_ONLY','unchanged_engine_functions':same,'run_delta':'replace prefix_sizes with inherited depth1 using new pure selector','CP_transport_functions':'byte-identical accepted H7','isolated_generator_reproduces':outputs,'sha256':{p:hashlib.sha256((H/p).read_bytes()).hexdigest() for p in paths}}
Path(__file__).with_name('HANG8-MANIFEST.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,indent=2))
