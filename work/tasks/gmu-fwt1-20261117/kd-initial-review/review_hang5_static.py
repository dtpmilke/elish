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
a=funcs(read('buffer-review/HANG4/capture_ib_ram.py'));b=funcs(read('buffer-review/HANG5/capture_ib_ram.py'))
same=[n for n in a if n not in ('Broker.run',)]
for n in same:assert ast.dump(a[n])==ast.dump(b[n]),n
run=b['Broker.run'];calls=[]
class RemoveDepth1(ast.NodeTransformer):
 def visit_Expr(self,node):
  if isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Attribute) and isinstance(node.value.func.value,ast.Name) and node.value.func.value.id=='self' and node.value.func.attr=='capture_depth1':
   calls.append(node)
   assert ast.unparse(node.value)=="self.capture_depth1(d['root'], d['active']['ib'][0])"
   return None
  return self.generic_visit(node)
run=RemoveDepth1().visit(run)
assert len(calls)==1 and ast.dump(run)==ast.dump(a['Broker.run']),'Broker.run delta'
assert set(b)-set(a)=={'Broker.capture_depth1'},'new broker methods/functions'
jobs=[('capture-hang4-hang.ps1','capture-hang5-hang.ps1',[("'buffer-review/HANG4/capture_ib_ram.py'","'buffer-review/HANG5/capture_ib_ram.py'")]),('capture-hang4.ps1','capture-hang5.ps1',[("'capture-hang4-hang.ps1'","'capture-hang5-hang.ps1'"),("'buffer-review/HANG4/capture_ib_ram.py'","'buffer-review/HANG5/capture_ib_ram.py'")]),('observe-hang4.ps1','observe-hang5.ps1',[("'capture-hang4.ps1'","'capture-hang5.ps1'")]),('run-hang4.ps1','run-hang5.ps1',[("'observe-hang4.ps1'","'observe-hang5.ps1'")])]
for src,dst,changes in jobs:
 s=read(src)
 for old,new in changes:
  assert s.count(old)==1
  s=s.replace(old,new)
 assert s==read(dst),dst
for n in ['ring_selector.py','transport.ps1']:
 assert (H/'buffer-review/HANG4'/n).read_bytes()==(H/'buffer-review/HANG5'/n).read_bytes(),n
# Final manifest intentionally requires the new implementation and test artifacts.
paths=[d for _,d,_ in jobs]+['prepare_hang5.py','preset-hang1.kd','capture-smmu3.ps1','write_smmu_epoch.py','write_capture_epoch.py']+['buffer-review/HANG5/'+n for n in ['capture_ib_ram.py','ring_selector.py','transport.ps1','depth1.py','test_capture_ib_ram.py']]
result={'result':'PASS_STATIC_ONLY','unchanged_functions':same,'exact_wiring_transforms':4,'adapter_and_selector':'byte-identical HANG4','sha256':{p:hashlib.sha256((H/p).read_bytes()).hexdigest() for p in paths}}
Path(__file__).with_name('HANG5-MANIFEST.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,indent=2))
