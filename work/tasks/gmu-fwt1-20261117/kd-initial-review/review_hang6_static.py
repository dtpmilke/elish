from pathlib import Path
import ast, hashlib, json
H=Path(__file__).resolve().parent.parent
read=lambda p:(H/p).read_text(encoding='utf-8-sig')
def funcs(s):
 out={}
 for n in ast.parse(s).body:
  if isinstance(n,ast.FunctionDef):out[n.name]=n
  elif isinstance(n,ast.ClassDef):
   for f in n.body:
    if isinstance(f,ast.FunctionDef):out[n.name+'.'+f.name]=f
 return out
a=funcs(read('buffer-review/HANG5/capture_ib_ram.py'));b=funcs(read('buffer-review/HANG6/capture_ib_ram.py'))
same=[n for n in a if n!='Broker.run']
for n in same:assert ast.dump(a[n])==ast.dump(b[n]),n
calls=[]
class RemoveControls(ast.NodeTransformer):
 def visit_Expr(self,node):
  if isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Name) and node.value.func.id=='capture_controls':
   calls.append(node);assert ast.unparse(node.value)=="capture_controls(self, d['root'], d['active']['ib'][0], Abort, Hold)";return None
  return self.generic_visit(node)
assert ast.dump(RemoveControls().visit(b['Broker.run']))==ast.dump(a['Broker.run'])
assert len(calls)==1 and set(a)==set(b)
jobs=[('capture-hang5-hang.ps1','capture-hang6-hang.ps1',[("'capture-hang1.ps1'","'capture-hang6-base.ps1'"),("'buffer-review/HANG5/capture_ib_ram.py'","'buffer-review/HANG6/capture_ib_ram.py'")]),('capture-hang5.ps1','capture-hang6.ps1',[("'capture-hang5-hang.ps1'","'capture-hang6-hang.ps1'"),("'buffer-review/HANG5/capture_ib_ram.py'","'buffer-review/HANG6/capture_ib_ram.py'")]),('observe-hang5.ps1','observe-hang6.ps1',[("'capture-hang5.ps1'","'capture-hang6.ps1'")]),('run-hang5.ps1','run-hang6.ps1',[("'observe-hang5.ps1'","'observe-hang6.ps1'")])]
for src,dst,changes in jobs:
 s=read(src)
 for old,new in changes:assert s.count(old)==1;s=s.replace(old,new)
 assert s==read(dst),dst
for n in ['depth1.py','ring_selector.py','transport.ps1']:
 assert (H/'buffer-review/HANG5'/n).read_bytes()==(H/'buffer-review/HANG6'/n).read_bytes(),n
tree=ast.parse(read('prepare_hang6.py'));extra=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='extra' for t in n.targets))
assert extra.count('.writemem ')==2
for token in ['dwo(@$t18+0x1b60) == 0','poi(@$t18+0x19e8) == (poi(@$t18+0x298)+0x18)','$vvalid(poi(@$t18+0x298),0x1c)','memstore-rptr.bin','L?0x1c','$vvalid(poi(@$t18+0x12c8),0x10)','dwo(poi(@$t18+0x12c8)) == 0x4000','ring-state.bin','L?0x10']:
 assert token in extra,token
base=read('capture-hang1.ps1').replace(" '.echo [HANG-CAPTURE-END]'",extra).replace("@{'gpuring'=0x10000;'mmu-readback'=0x18}","@{'gpuring'=0x10000;'mmu-readback'=0x18;'memstore-rptr'=0x1c;'ring-state'=0x10}")
assert base==read('capture-hang6-base.ps1') and '&&' not in base
paths=[d for _,d,_ in jobs]+['capture-hang6-base.ps1','prepare_hang6.py','preset-hang1.kd','capture-smmu3.ps1','write_smmu_epoch.py','write_capture_epoch.py','native-wddm-review/CP-POSITION-P1X.md','native-wddm-review/resource-adreno-pm4.xml']+['buffer-review/HANG6/'+n for n in ['capture_ib_ram.py','control_refs.py','depth1.py','ring_selector.py','transport.ps1','test_capture_ib_ram.py','test_control_refs.py','run_regression.py']]
result={'result':'PASS_STATIC_ONLY','unchanged_functions':same,'exact_wiring_transforms':4,'base_capture':'two optional bounded RAM captures and corresponding size entries only','sha256':{p:hashlib.sha256((H/p).read_bytes()).hexdigest() for p in paths}}
Path(__file__).with_name('HANG6-MANIFEST.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,indent=2))
